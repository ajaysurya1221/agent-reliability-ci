"""ADR 0022 items 5-7. Child commands copy files and never invoke Claude."""

from __future__ import annotations

import hashlib
import json
import shlex
import sys
from pathlib import Path
from typing import Any

import pytest

from arci.cli import main
from arci.outcome_schema import OutcomeDecision
from tests.unit.integrations.test_claude_plugin_eval import REAL, TASKS, convert, document

COPY = """\
import hashlib, os, shutil, signal, sys
from pathlib import Path
work, out = map(Path, sys.argv[1:3])
n, arm = int(os.environ["ARCI_CHANGE_ROUND"]), os.environ["ARCI_CHANGE_ARM"]
assert out.suffix == ".json"
label = f"{n}-{arm}"
plan = out.parent.parent / "plan.json"
digest = hashlib.sha256(plan.read_bytes()).hexdigest() if n else "discovery"
with (work / "launches").open("a") as f:
    print(label, digest, file=f)
shutil.copyfile(work / (label + ".json"), out)
status = int(sys.argv[3]) if arm == "candidate" else 0
if status < 0:
    os.kill(os.getpid(), -status)
sys.exit(status)
"""


def campaign(work: Path, *, status: int = 0, plan_only: bool = False) -> int:
    cmd = shlex.join([sys.executable, "-c", COPY, str(work), "{out}", str(status)])
    return main(
        [
            "check-change",
            "--format",
            "claude-plugin-eval",
            "--baseline",
            cmd,
            "--candidate",
            cmd,
            "--out-dir",
            str(work / "campaign"),
            "--max-rounds",
            "69",
            *(["--plan-only"] if plan_only else []),
        ]
    )


def fixture(work: Path, number: int, arm: str, version: int) -> None:
    # Discovery uses v1-r3. Keep the original first scored launches including
    # all three v3 failures. Later rounds are synthetic round copies of real
    # files, with fresh metadata. They supply no new empirical observations.
    r = (number - 1) % 3 + 1
    src = REAL / f"v{version}-r{r}.json"
    dst = work / f"{number}-{arm}.json"
    if number < 3 or (number == 3 and arm == "candidate"):
        dst.write_bytes(src.read_bytes())
        return
    doc = json.loads(src.read_bytes())
    index = 2 * number + int(arm == "candidate")
    doc["startedAt"] = f"2030-01-01T00:{index:02}:00Z"
    for i, case in enumerate(doc["cases"], 1):
        run = case["arms"]["with"][0]
        run["startedAt"] = f"2030-01-01T00:{index:02}:{i:02}Z"
        run["tracePath"] = f"/private/tmp/e-{index:04}{i:02}/out/trace.jsonl"
    dst.write_text(json.dumps(doc))


def prepare(work: Path, version: int, rounds: int) -> None:
    fixture(work, 0, "baseline", 1)
    for n in range(1, rounds + 1):
        fixture(work, n, "baseline", 1)
        fixture(work, n, "candidate", version)


def sealed(path: Path) -> OutcomeDecision:
    result = OutcomeDecision.model_validate_json(path.read_bytes())
    assert result.validate_seal()
    return result


def check_plan(root: Path) -> dict[str, Any]:
    plan = json.loads((root / "plan.json").read_bytes())
    assert plan["reader"] == "claude-plugin-eval/1" and plan["scored_format"] == "jsonl"
    assert plan["tool_version"] == "2.1.322" and plan["model"] == plan["judge_model"] == "haiku"
    assert plan["baseline_plugin"] == ["verdict-explainer", "1.0.0"]
    assert "candidate_plugin" not in plan
    doc = json.loads((root / "discovery/baseline.json").read_bytes())
    assert plan["case_digests"] == {
        c["name"]: hashlib.sha256(
            json.dumps(
                {
                    k: c[k]
                    for k in ("name", "promptMarkdown", "timeoutSeconds", "maxTurns", "graders")
                },
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        for c in doc["cases"]
    }
    assert plan["tasks"] == list(TASKS)
    assert plan["arm_order"][0] == ["candidate", "baseline"]
    return plan


def test_plan_only(tmp_path: Path) -> None:
    prepare(tmp_path, 2, 0)
    assert campaign(tmp_path, plan_only=True) == 0
    root = tmp_path / "campaign"
    check_plan(root)
    assert (tmp_path / "launches").read_text().splitlines() == ["0-baseline discovery"]
    assert not list(root.glob("round-*"))


@pytest.mark.parametrize(("version", "code", "stop"), [(2, 0, 14), (3, 1, 7)])
def test_a5_campaign_and_manual_replay(tmp_path: Path, version: int, code: int, stop: int) -> None:
    # Stopping rounds were computed separately using the released 2.5.0 rule.
    prepare(tmp_path, version, stop)
    assert campaign(tmp_path) == code
    root = tmp_path / "campaign"
    result = sealed(root / f"round-{stop:03}/decision.json")
    assert result.exit_code == code and result.stopped_at_round == stop
    plan = check_plan(root)
    digest = hashlib.sha256((root / "plan.json").read_bytes()).hexdigest()
    log = (tmp_path / "launches").read_text().splitlines()
    assert log == [
        "0-baseline discovery",
        *(f"{i}-{a} {digest}" for i in range(1, stop + 1) for a in plan["arm_order"][i - 1]),
    ]
    report = (root / "verdict.txt").read_text()
    identity = json.dumps(document(f"v{version}-r1")["suite"]["plugins"][0]["version"])
    assert (
        f'round-001/candidate: success (exit 0), plugin ["verdict-explainer", {identity}]' in report
    )
    assert (
        "Results from claude plugin eval 2.1.322, read by claude-plugin-eval/1. "
        "To check one: arci convert --from claude-plugin-eval "
        "round-001/baseline.json --out check.jsonl"
    ) in report
    args = ["verdict", str(root / "rule.yaml")]
    for arm in ("baseline", "candidate"):
        paths = [root / f"round-{i:03}/{arm}.snapshot.jsonl" for i in range(1, stop + 1)]
        assert {item.path for item in result.inputs if item.arm == arm} == set(map(str, paths))
        args.extend([f"--{arm}", *map(str, paths)])
    for item in result.inputs:
        assert (
            item.format == "jsonl"
            and item.sha256 == hashlib.sha256(Path(item.path).read_bytes()).hexdigest()
        )
    target = tmp_path / "replayed.json"
    assert (
        main(
            [
                *args,
                "--previous",
                str(root / f"round-{stop - 1:03}/decision.json"),
                "--json",
                str(target),
            ]
        )
        == code
    )
    assert sealed(target) == result
    for snapshot in root.glob("*/*.snapshot.jsonl"):
        original = snapshot.with_suffix("").with_suffix(".json")
        out = tmp_path / f"{snapshot.parent.name}-{snapshot.name}"
        assert convert(original, out) == 0 and out.read_bytes() == snapshot.read_bytes()
    if version == 3:
        assert (root / "round-001/candidate.json").read_bytes() == (
            REAL / "v3-r1.json"
        ).read_bytes()
        assert (root / "round-001/candidate.exit").read_text() == "0\n"
        for task in result.tasks:
            if task.task_id.startswith("inconclusive-"):
                assert task.counts.minus == stop


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        ("threshold", "--threshold 0"),
        ("boolean", "threshold must be a number"),
        ("repeats", "--runs 1"),
        ("ablation", "--ablation none"),
        ("ablation flag", "--ablation none"),
        ("model null", "--model"),
        ("judge null", "--judge-model"),
        ("model empty", "--model"),
        ("judge empty", "--judge-model"),
        ("model changed", "differs from discovery"),
        ("judge changed", "differs from discovery"),
        ("version", "tool version differs"),
        ("criteria", "case definition differs"),
        ("removed grader", "case definition differs"),
        ("unknown", "case name absent"),
        ("baseline grader", "external reference"),
        ("identity baseline", "baseline plugin"),
        ("identity candidate", "candidate plugin"),
        ("time same arm", "repeated claude plugin eval startedAt"),
        ("time opposite arm", "repeated claude plugin eval startedAt"),
        ("reserialised", "repeated claude plugin eval startedAt"),
        ("run time", "repeated claude plugin eval startedAt"),
        ("cross level", "repeated claude plugin eval startedAt"),
        ("path", "repeated claude plugin eval tracePath"),
        ("bytes", "repeated claude plugin eval file bytes"),
        ("partial", "partial must be false"),
        *((f"exit {status}", f"exit {status}") for status in (1, 2, 130, 143, -15)),
    ],
)
def test_a6_fail_stops_at_offending_launch(tmp_path: Path, edit: str, reason: str) -> None:
    prepare(tmp_path, 2, 2)
    first = document("v1-r3")
    n = 2 if edit == "identity candidate" else 1
    arm = "baseline" if edit in ("time same arm", "identity baseline") else "candidate"
    path = tmp_path / f"{n}-{arm}.json"
    doc = json.loads(path.read_bytes())
    suite = doc["suite"]
    case = doc["cases"][0]
    status = 0
    # All edits are synthetic except direct copies of the named real exports.
    if edit in ("threshold", "repeats", "ablation", "bytes"):
        filename = {
            "threshold": "threshold-one",
            "repeats": "v1-runs3",
            "ablation": "v1-withwithout",
            "bytes": "v1-r3",
        }[edit]
        path.write_bytes((REAL / f"{filename}.json").read_bytes())
    else:
        match edit:
            case "boolean":
                suite["threshold"] = False
            case "ablation flag":
                suite["ablation"] = "other"
            case (
                "model null"
                | "model empty"
                | "model changed"
                | "judge null"
                | "judge empty"
                | "judge changed"
            ):
                which, kind = edit.split()
                suite["modelOverride" if which == "model" else "judgeModel"] = {
                    "null": None,
                    "empty": "",
                    "changed": "different",
                }[kind]
            case "version":
                doc["claudeVersion"] = "2.1.323"
            case "criteria":
                doc["cases"][4]["graders"][0]["config"]["criteria"] += "!"
            case "removed grader":
                case["graders"].pop()
                case["arms"]["with"][0]["graders"].pop()
            case "unknown":
                case["name"] = "new case"
            case "baseline grader":
                doc["cases"][4]["graders"][0]["type"] = "baseline"
            case "identity baseline":
                suite["plugins"][0]["version"] = "different"
            case "identity candidate":
                suite["plugins"][0]["name"] = "fork"
            case "time same arm" | "time opposite arm":
                doc["startedAt"] = first["startedAt"].replace("Z", "+00:00")
            case "reserialised":
                doc = first
            case "run time":
                case["arms"]["with"][0]["startedAt"] = first["cases"][2]["arms"]["with"][0][
                    "startedAt"
                ]
            case "cross level":
                doc["startedAt"] = first["cases"][2]["arms"]["with"][0]["startedAt"]
            case "path":
                case["arms"]["with"][0]["tracePath"] = first["cases"][5]["arms"]["with"][0][
                    "tracePath"
                ]
            case "partial":
                doc["partial"] = True
            case _:
                status = int(edit.split()[1])
        path.write_text(json.dumps(doc))
    assert campaign(tmp_path, status=status) == 3
    root = tmp_path / "campaign"
    plan = check_plan(root)
    ordered = ["0-baseline", *(f"{i}-{a}" for i in (1, 2) for a in plan["arm_order"][i - 1])]
    assert [
        line.split()[0] for line in (tmp_path / "launches").read_text().splitlines()
    ] == ordered[: ordered.index(f"{n}-{arm}") + 1]
    folder = root / f"round-{n:03}"
    assert (folder / f"{arm}.exit").read_text() == f"{status}\n"
    assert (folder / f"{arm}.json").read_bytes() == path.read_bytes()
    assert not (folder / "decision.json").exists()
    assert reason in (root / "verdict.txt").read_text()


def test_a6_missing_case_fork_and_notices(tmp_path: Path) -> None:
    prepare(tmp_path, 2, 16)
    for src in tmp_path.glob("*.json"):
        doc = json.loads(src.read_bytes())
        doc["claudeVersion"] = "untested"
        if "candidate" in src.name:
            doc["suite"]["plugins"][0].update(name="my-fork", problem="archive_not_probed")
        if src.name == "1-candidate.json":
            doc["cases"].pop()
            doc["aggregates"]["casesTotal"] -= 1
        src.write_text(json.dumps(doc))
    assert campaign(tmp_path) == 0
    root = tmp_path / "campaign"
    assert sealed(root / "round-001/decision.json").history[0].counts.errored == 1
    report = (root / "verdict.txt").read_text()
    assert "my-fork" in report and "archive_not_probed" in report
    assert report.count("was not tested") == 1


@pytest.mark.parametrize(
    ("fmt", "expected"),
    [
        ("promptfoo", "57983deb31a815e415d14556ac736c84195019dc6b59f0f44f3fcefeac7c81d3"),
        ("csv", "ccbd111fe02abe17a609c8a9e6ecd6884eec5de40e735dd01357685ebda8caf1"),
        ("jsonl", "9f74ed5b8aa07121c247991871707dd9a42f45a2fbc17cdb14fa0493b02b351b"),
        ("junit", "b46a64a05aa014af3726005604edc541a0506fb1f26ce73cd0d908b600a157aa"),
    ],
)
def test_a7_release_plan_bytes(
    fmt: str, expected: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Digests captured before changing the released check-change code.
    inputs = {
        "promptfoo": (REAL.parent / "promptfoo/e2e-discovery.json").read_bytes(),
        "csv": b"task_id,outcome\na,pass\n",
        "jsonl": b'{"task_id":"a","outcome":"pass"}\n',
        "junit": b'<testsuite><testcase classname="c" name="a"/></testsuite>',
    }
    monkeypatch.chdir(tmp_path)
    Path("export").write_bytes(inputs[fmt])
    assert (
        main(
            [
                "check-change",
                "--format",
                fmt,
                "--plan-only",
                "--baseline",
                "cp export {out}",
                "--candidate",
                "cp export {out}",
                "--out-dir",
                fmt,
            ]
        )
        == 0
    )
    assert hashlib.sha256(Path(fmt, "plan.json").read_bytes()).hexdigest() == expected


@pytest.mark.parametrize("field", ["startedAt", "tracePath", "threshold"])
def test_respelled_campaign_input(tmp_path: Path, field: str) -> None:
    first, second = document("v1-r3"), document("v2-r1")
    if field == "tracePath":
        first["cases"][0]["arms"]["with"][0][field] = "/private/tmp/e/out"
        second["cases"][0]["arms"]["with"][0][field] = "/tmp/./e/out"
    elif field == "startedAt":
        second[field] = first[field].replace("Z", "z")
    (tmp_path / "0-baseline.json").write_text(json.dumps(first))
    raw = json.dumps(second)
    if field == "threshold":
        raw = raw.replace('"threshold": 0', '"threshold": 1e-400')
    (tmp_path / "1-candidate.json").write_text(raw)
    assert campaign(tmp_path) == 3
    assert (
        field
        in (tmp_path / "campaign/verdict.txt")
        .read_text()
        .split("VERDICT: ERROR (exit 3)")[1]
        .splitlines()[1]
    )


@pytest.mark.parametrize("structured", [False, True])
def test_fx3_unknown_plugin_problem(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], structured: bool
) -> None:
    src = tmp_path / "0-baseline.json"
    private = "PRIVATE_PROBLEM_DETAIL"
    doc = document()
    doc["suite"]["plugins"][0]["problem"] = {"detail": private} if structured else private
    src.write_text(json.dumps(doc))
    assert convert(src, tmp_path / "converted.jsonl") == 0
    converted = capsys.readouterr().out
    assert campaign(tmp_path, plan_only=True) == 0
    root = tmp_path / "campaign"
    for output in (converted, capsys.readouterr().out, (root / "verdict.txt").read_text()):
        assert "plugin reported a problem ARCI does not recognise" in output
        assert private not in output
    for path in root.rglob("*"):
        if path.is_file() and path != root / "discovery/baseline.json":
            assert private.encode() not in path.read_bytes()
