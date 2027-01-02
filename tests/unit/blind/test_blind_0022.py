"""Black-box checks for ADR 0022. All altered exports are synthetic test inputs."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, cast

import pytest

ROOT = Path(__file__).resolve().parents[3]
REAL = ROOT / "tests/unit/integrations/real/claude_plugin_eval"
READER = "claude-plugin-eval/1"
NAMES = (
    "block-big-drop",
    "block-close",
    "inconclusive-cap",
    "inconclusive-few",
    "pass-equal",
    "pass-small-gap",
)
EXISTING = (
    "These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; "
    "the error bound needs fresh runs (arci check-change)."
)
Doc = dict[str, Any]


def cli_bytes(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-m", "arci", *map(str, args)],
        cwd=cwd,
        capture_output=True,
        timeout=90,
        check=False,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def cli(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    result = cli_bytes(cwd, *args)
    return subprocess.CompletedProcess(
        result.args, result.returncode, result.stdout.decode(), result.stderr.decode()
    )


def status(result: subprocess.CompletedProcess[str], expected: int) -> str:
    output = result.stdout + result.stderr
    assert result.returncode == expected, output
    assert "Traceback" not in output
    return output


def read_doc(path: Path) -> Doc:
    return cast(Doc, json.loads(path.read_bytes()))


def put(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=True), encoding="utf-8")


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def convert(source: Path, out: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return cli(
        out.parent if out.parent.exists() else source.parent,
        "convert",
        "--from",
        "claude-plugin-eval",
        source,
        "--out",
        out,
        *extra,
    )


def expected_rows(source: Path, arm: str) -> bytes:
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    lines: list[bytes] = []
    for case in read_doc(source)["cases"]:
        runs = case["arms"][arm]
        for position, run in enumerate(runs, 1):
            scored = [g for g in run["graders"] if g["scored"]]
            assert scored and not run["skippedPaidGraders"] and run["error"] is None
            row: Doc = dict(
                reader=READER,
                source_sha256=digest,
                task_id=case["name"],
                outcome="pass" if all(g["passed"] for g in scored) else "fail",
            )
            if len(runs) > 1:
                row["round"] = position
            lines.append(canonical(row) + b"\n")
    return b"".join(lines)


@pytest.mark.parametrize(
    ("stem", "arm", "bits"),
    [
        *[(f"v{v}-r{r}", "with", "111111") for v in (1, 2) for r in (1, 2, 3)],
        ("v3-r1", "with", "110011"),
        ("v3-r2", "with", "110011"),
        ("v3-r3", "with", "110001"),
        ("threshold-one", "with", "111101"),
        ("v1-runs3", "with", "1" * 18),
        ("v1-withwithout", "with", "111111"),
        ("v1-withwithout", "without", "000000"),
    ],
)
def test_real_export(tmp_path: Path, stem: str, arm: str, bits: str) -> None:
    source = REAL / f"{stem}.json"
    extra = ["--arm", arm] if stem == "v1-withwithout" else []
    out = tmp_path / "out.jsonl"
    output = status(convert(source, out, *extra), 0)
    assert EXISTING in output.replace("`", "")
    if extra:
        assert "one run" in output and "position" in output and "case" in output
    assert out.read_bytes() == expected_rows(source, arm)
    rows: list[Doc] = [json.loads(line) for line in out.read_bytes().splitlines()]
    count = len(bits) // 6
    assert [(r["task_id"], r.get("round"), r["outcome"]) for r in rows] == [
        (name, i + 1 if count > 1 else None, "pass" if bits[j * count + i] == "1" else "fail")
        for j, name in enumerate(NAMES)
        for i in range(count)
    ]


def test_golden_bytes_and_repeatability(tmp_path: Path) -> None:
    digest = "274054f0bdcde397175ff1c075b3630a0a50ae8e09874fb4beae345cc30e7f3d"
    golden = "".join(
        f'{{"outcome":"pass","reader":"claude-plugin-eval/1","source_sha256":"{digest}","task_id":"{name}"}}\n'
        for name in NAMES
    ).encode()
    for index in range(2):
        out = tmp_path / f"{index}.jsonl"
        status(convert(REAL / "v1-r1.json", out), 0)
        assert out.read_bytes() == golden


def edit(doc: Doc, path: str, value: object) -> None:
    """Set one dotted path in a freshly loaded export; ellipsis removes a field."""
    node: Any = doc
    for step in path.split(".")[:-1]:
        node = node[int(step) if step.isdecimal() else step]
    last = path.split(".")[-1]
    key = int(last) if last.isdecimal() else last
    if value is ...:
        del node[key]
    else:
        node[key] = value


CASE = "cases.4."
RUN = CASE + "arms.with.0."
GRADER = RUN + "graders.0."
BAD_FIELDS: list[tuple[str, object]] = [
    ("schemaVersion", 2),
    ("schemaVersion", True),
    ("schemaVersion", 1.0),
    ("partial", True),
    ("partial", 0),
    ("claudeVersion", ""),
    ("claudeVersion", 2),
    ("startedAt", ""),
    ("startedAt", 1),
    ("suite", []),
    ("cases", []),
    ("cases", {}),
    ("suite.plugins", []),
    ("suite.plugins", {}),
    ("suite.plugins.0", None),
    ("suite.plugins.0.name", ""),
    ("suite.plugins.0.name", 42),
    *[
        ("suite.plugins.0.problem", s)
        for s in ("manifest_invalid", "disabled_by_default", "will_not_load")
    ],
    ("suite.threshold", False),
    ("suite.threshold", "0"),
    ("aggregates.casesTotal", 7),
    (CASE + "name", ""),
    (CASE + "name", 3),
    (CASE + "name", NAMES[0]),
    (CASE + "arms.with", ...),
    (CASE + "arms.with", []),
    (CASE + "arms.with.0", []),
    *[
        (key, ...)
        for key in ("schemaVersion", "partial", "claudeVersion", "startedAt", "suite", "cases")
    ],
    *[(RUN + key, ...) for key in ("error", "passed", "skippedPaidGraders", "graders")],
    (RUN + "error", False),
    (RUN + "skippedPaidGraders", 0),
    (RUN + "passed", 1),
    (RUN + "aborted", None),
    (RUN + "aborted", "yes"),
    *[
        (RUN + "aborted", {**dict(server="s", tool="t", reason="r"), k: 1})
        for k in ("server", "tool", "reason")
    ],
    (RUN + "graders", {}),
    (RUN + "graders.0", None),
    (GRADER + "name", 2),
    (GRADER + "passed", "true"),
    (GRADER + "scored", 1),
    (GRADER + "explanation", None),
    (GRADER + "judgeVotes", True),
    (GRADER + "judgeVotes", [True, 1, False]),
    (GRADER + "judgeVotes", [True, True]),
    (GRADER + "judgeVotes", ...),
    (GRADER + "scored", False),
    (GRADER + "weight", True),
    (GRADER + "weight", 2),
    (GRADER + "name", "unknown"),
    (GRADER + "name", "verdict-first"),
    (RUN + "graders.0", ...),
    (RUN + "passed", False),
]


@pytest.mark.parametrize(("path", "value"), BAD_FIELDS)
def test_refuse_field(tmp_path: Path, path: str, value: object) -> None:
    doc = read_doc(REAL / "v1-r1.json")
    edit(doc, path, value)
    assert_refusal(tmp_path, json.dumps(doc).encode())


class AcceptedInvalidExport(AssertionError):
    """The CLI returned success for an input the record refuses."""


def assert_refusal(tmp: Path, data: bytes, *args: str) -> None:
    source = tmp / "source.json"
    source.write_bytes(data)
    out = tmp / "refused.jsonl"
    result = convert(source, out, *args)
    if result.returncode == 0:
        raise AcceptedInvalidExport(result.stdout)
    assert status(result, 3).strip()
    assert set(tmp.iterdir()) == {source}
    assert source.read_bytes() == data


@pytest.mark.parametrize(
    "kind",
    [
        "malformed",
        "invalid-utf8",
        "non-object",
        "duplicate-key",
        "surrogate",
        "overflow",
        "two-plugins",
        "unequal-runs",
        "implicit-arm",
        "prompt",
        "provider",
    ],
)
def test_refuse_export(tmp_path: Path, kind: str) -> None:
    data = (REAL / ("v1-withwithout.json" if kind == "implicit-arm" else "v1-r1.json")).read_bytes()
    doc: Doc = json.loads(data)
    if kind == "two-plugins":
        doc["suite"]["plugins"] *= 2
    if kind == "unequal-runs":
        doc["cases"][1]["arms"]["with"] *= 2
    data = json.dumps(doc).encode()
    if kind in {"duplicate-key", "surrogate", "overflow"}:
        prefix = {
            "duplicate-key": b'"partial":false,',
            "surrogate": rb'"extra":"\ud800",',
            "overflow": b'"extra":1e999,',
        }[kind]
        data = b"{" + prefix + data[1:]
    elif kind == "non-object":
        data = b"[]"
    elif kind == "malformed":
        data = data[:-1]
    elif kind == "invalid-utf8":
        data = data.replace(b"block-big-drop", b"\xff", 1)
    args = ["--" + kind, "0"] if kind in {"prompt", "provider"} else []
    assert_refusal(tmp_path, data, *args)


@pytest.mark.parametrize(
    "kind", ["existing", "suffix", "no-parent", "same", "missing", "promptfoo-arm"]
)
def test_convert_path_and_option_refusals(tmp_path: Path, kind: str) -> None:
    source = tmp_path / "source.jsonl"
    original = (REAL / "v1-r1.json").read_bytes()
    source.write_bytes(original)
    out = tmp_path / "out.jsonl"
    if kind == "existing":
        out.write_bytes(b"preserve")
    elif kind == "suffix":
        out = out.with_suffix(".json")
    elif kind == "no-parent":
        out = tmp_path / "absent" / "out.jsonl"
    elif kind == "same":
        out = source
    elif kind == "missing":
        source.unlink()
    if kind == "promptfoo-arm":
        result = cli(
            tmp_path, "convert", "--from", "promptfoo", source, "--out", out, "--arm", "with"
        )
        assert "arm" in status(result, 3)
    else:
        status(convert(source, out), 3)
    if kind != "missing":
        assert source.read_bytes() == original
    if kind == "existing":
        assert out.read_bytes() == b"preserve"
    elif kind != "same":
        assert not out.exists()


@pytest.mark.parametrize(
    ("kind", "outcome"),
    [
        ("run-error", "error"),
        ("abort", "error"),
        ("skip", "error"),
        ("threw", "error"),
        ("other-grader-threw", "error"),
        ("majority-disagrees", "error"),
        ("majority-fail", "fail"),
        ("majority-pass", "pass"),
        ("no-scored", "error"),
        ("one-unscored", "pass"),
        ("baseline", "pass"),
        ("score-ignored", "pass"),
    ],
)
def test_outcome_order(tmp_path: Path, kind: str, outcome: str) -> None:
    doc = read_doc(REAL / "v1-withwithout.json")
    case = doc["cases"][4]
    arm = "without" if kind in {"no-scored", "one-unscored"} else "with"
    run = case["arms"][arm][0]
    judge, regex = run["graders"]
    if kind in {"run-error", "abort", "skip", "threw", "other-grader-threw"}:
        del judge["judgeVotes"]
        run["passed"] = False
        if kind == "run-error":
            run["error"] = ""  # any non-null string
        elif kind == "abort":
            run["aborted"] = dict(server="a", tool="b", reason="c")
        elif kind == "skip":
            run["skippedPaidGraders"] = True
        else:
            throwing = judge if kind == "threw" else regex
            throwing.update(passed=False, explanation="grader threw: offline")
    elif kind.startswith("majority"):
        judge["judgeVotes"] = [False, True, kind == "majority-pass"]
        if kind == "majority-fail":
            judge["passed"] = run["passed"] = False
    elif kind in {"no-scored", "one-unscored"}:
        for definition, result, with_result in zip(
            case["graders"], run["graders"], case["arms"]["with"][0]["graders"], strict=True
        ):
            if result is judge or kind == "no-scored":
                # Record 0056: if every check is set apart, Claude Code scores them all. Checks of
                # mocked calls are the one kind that can leave a run without a scored check.
                if kind == "no-scored":
                    definition["config"] = {"focus": "mock_calls", "target": "mock_calls"}
                else:
                    definition["arm"] = "with-only"
                with_result.update(withOnly=True, scored=False)
                result.update(withOnly=True, scored=False)
                result.pop("judgeVotes", None)
        if kind == "one-unscored":
            regex["passed"] = run["passed"] = True
    elif kind == "baseline":
        case["graders"][0].update(type="baseline", config={"baseline_file": "never-opened.txt"})
    else:
        run["score"] = "ignored"
    source = tmp_path / "synthetic.json"
    put(source, doc)
    out = tmp_path / "out.jsonl"
    status(convert(source, out, "--arm", arm), 0)
    assert json.loads(out.read_bytes().splitlines()[4])["outcome"] == outcome


@pytest.mark.parametrize("problem", ["identity_unverified", "archive_not_probed", "future"])
def test_notices_and_additive_fields(tmp_path: Path, problem: str) -> None:
    doc = read_doc(REAL / "v1-r1.json")
    doc.update(claudeVersion="99.0.0", future={"ok": True})
    doc["suite"]["plugins"][0]["problem"] = problem
    source = tmp_path / "synthetic.json"
    put(source, doc)
    output = status(convert(source, tmp_path / "out.jsonl"), 0)
    # Updated by the orchestrator after record 0022 changed (fix round 3): only the two
    # recognised codes are printed; any other value prints a fixed notice instead.
    if problem in ("identity_unverified", "archive_not_probed"):
        assert problem in output
    else:
        assert problem not in output and "ARCI does not recognise" in output
    assert "99.0.0" in output
    assert any("version" in line.lower() and "test" in line.lower() for line in output.splitlines())


# The script has no evaluator. Its only inputs are prepared files, exit statuses
# and the arm/round assigned by the campaign. Record registration as the child saw it.
STUB = """from pathlib import Path
import os, shutil, signal, sys
root = Path(__file__).parent
arm = os.environ["ARCI_CHANGE_ARM"]
number = int(os.environ["ARCI_CHANGE_ROUND"])
key = f"{number}-{arm}"
out = Path(sys.argv[1])
with (root / "launches").open("a") as log:
    print(key, out.suffix, file=log)
if number:
    shutil.copyfile(root / "campaign/plan.json", root / (key + ".plan"))
shutil.copyfile(root / key, out)
tamper = root / (key + ".tamper")
if tamper.exists():
    with (root / "campaign" / tamper.read_text()).open("ab") as earlier:
        earlier.write(b" ")
status = root / (key + ".exit")
code = int(status.read_text()) if status.exists() else 0
if code < 0:
    os.kill(os.getpid(), -code)
sys.exit(code)
"""


def prepare(tmp: Path, name: str, source: str) -> None:
    (tmp / name).write_bytes((REAL / (source + ".json")).read_bytes())


def plugin_inputs(tmp: Path) -> None:
    for key, source in [
        ("0-baseline", "v1-r1"),
        ("1-baseline", "v1-r2"),
        ("2-baseline", "v1-r3"),
        ("1-candidate", "v3-r1"),
        ("2-candidate", "v3-r2"),
    ]:
        prepare(tmp, key, source)


def campaign(
    tmp: Path, *args: str, fmt: str = "claude-plugin-eval"
) -> subprocess.CompletedProcess[str]:
    script = tmp / "copy_input.py"
    script.write_text(STUB, encoding="utf-8")
    cmd = shlex.join([sys.executable, str(script), "{out}"])
    return cli(
        tmp,
        "check-change",
        "--format",
        fmt,
        "--baseline",
        cmd,
        "--candidate",
        cmd,
        "--out-dir",
        tmp / "campaign",
        *args,
    )


def launches(tmp: Path) -> list[str]:
    return (tmp / "launches").read_text().splitlines()


def digest_cases(doc: Doc) -> dict[str, str]:
    fields = ("name", "promptMarkdown", "timeoutSeconds", "maxTurns", "graders")
    return {
        c["name"]: hashlib.sha256(canonical({key: c[key] for key in fields})).hexdigest()
        for c in doc["cases"]
    }


def test_plan_only(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    status(campaign(tmp_path, "--plan-only"), 0)
    assert launches(tmp_path) == ["0-baseline .json"]
    plan = read_doc(tmp_path / "campaign/plan.json")
    assert plan["reader"] == READER and plan["scored_format"] == "jsonl"
    assert plan["tool_version"] == "2.1.322" and plan["model"] == plan["judge_model"] == "haiku"
    assert plan["case_digests"] == digest_cases(read_doc(tmp_path / "0-baseline"))
    assert plan["baseline_plugin"] == ["verdict-explainer", "1.0.0"]
    assert "candidate_plugin" not in plan
    assert plan["max_rounds"] == 67


def test_campaign_snapshots_and_replay(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    output = status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 2)
    directory = tmp_path / "campaign"
    plan = read_doc(directory / "plan.json")
    assert "Results from claude plugin eval 2.1.322, read by claude-plugin-eval/1." in output
    assert (
        "arci convert --from claude-plugin-eval round-001/baseline.json --out check.jsonl" in output
    )
    order = launches(tmp_path)
    assert len(order) == 5 and order[0] == "0-baseline .json"
    for path in tmp_path.glob("*.plan"):
        assert path.read_bytes() == (directory / "plan.json").read_bytes()
    for line in order:
        entry, suffix = line.split()
        number, arm = entry.split("-")
        folder = directory / ("discovery" if number == "0" else f"round-{int(number):03d}")
        assert suffix == ".json"
        raw = folder / (arm + suffix)
        assert raw.read_bytes() == (tmp_path / entry).read_bytes()
        new = tmp_path / f"{entry}.jsonl"
        status(convert(raw, new), 0)
        assert (
            new.read_bytes()
            == (folder / f"{arm}.snapshot.jsonl").read_bytes()
            == expected_rows(raw, "with")
        )
    for n in (1, 2):
        folder = directory / f"round-{n:03d}"
        saved = read_doc(folder / "decision.json")
        replay = tmp_path / f"replay{n}.json"
        paths = [directory / f"round-{i:03d}" for i in range(1, n + 1)]
        args: list[str | Path] = ["verdict", directory / "rule.yaml"]
        for arm in ("baseline", "candidate"):
            args.extend(["--" + arm, *(p / f"{arm}.snapshot.jsonl" for p in paths)])
        if n > 1:
            args.extend(["--previous", paths[-2] / "decision.json"])
        status(cli(tmp_path, *args, "--format", "jsonl", "--json", replay), 2)
        actual = read_doc(replay)
        for key in ("tasks", "stopped_at_round", "verdict", "last_round_evaluated"):
            assert actual[key] == saved[key]
        assert sum(t["counts"]["minus"] for t in saved["tasks"]) == 2 * n
        for item in saved["inputs"]:
            assert item["format"] == "jsonl" and item["path"].endswith(".snapshot.jsonl")
    assert plan["case_digests"] == digest_cases(read_doc(tmp_path / "0-baseline"))


@pytest.mark.parametrize(
    "kind",
    [
        "threshold",
        "boolean-threshold",
        "repeats",
        "ablation",
        "baseline-grader",
        "model-null",
        "model-empty",
        "judge-null",
        "judge-empty",
        "model-changed",
        "judge-changed",
        "tool-version",
        "criteria",
        "definition-removed",
        "new-case",
        "prompt",
        "weight",
        "turn-limit",
        "timeout",
        "plugin-name-baseline",
        "plugin-version-candidate",
        "same-side-instant",
        "cross-side-instant",
        "run-instant",
        "trace-path",
        "trace-path-dot",
        "file-time-as-run",
        "run-time-as-file",
        "reserialized",
        "identical",
        "reader-refusal",
        "exit-1",
        "exit-2",
        "exit-100",
        "exit-130",
        "exit-143",
        "signal",
    ],
)
def test_campaign_stops_on_error(tmp_path: Path, kind: str) -> None:
    plugin_inputs(tmp_path)
    target = {
        "plugin-version-candidate": "2-candidate",
        "same-side-instant": "1-baseline",
        "plugin-name-baseline": "1-baseline",
    }.get(kind, "1-candidate")
    path = tmp_path / target
    doc = read_doc(path)
    discovery = read_doc(tmp_path / "0-baseline")
    case = doc["cases"][4]
    suite = doc["suite"]
    if kind == "threshold":
        prepare(tmp_path, target, "threshold-one")
    elif kind == "repeats":
        prepare(tmp_path, target, "v1-runs3")
    elif kind in {"identical", "reserialized"}:
        path.write_bytes(
            (tmp_path / "0-baseline").read_bytes()
            if kind == "identical"
            else json.dumps(discovery, indent=4).encode()
        )
    elif kind.startswith("exit-") or kind == "signal":
        path.with_suffix(".exit").write_text("-15" if kind == "signal" else kind.split("-")[1])
    else:
        if kind in {
            "model-null",
            "model-empty",
            "judge-null",
            "judge-empty",
            "model-changed",
            "judge-changed",
        }:
            field = "modelOverride" if kind.startswith("model") else "judgeModel"
            suite[field] = {"null": None, "empty": "", "changed": "different"}[kind.split("-")[1]]
        elif kind == "boolean-threshold":
            suite["threshold"] = False
        elif kind == "ablation":
            suite["ablation"] = "with-without"
        elif kind == "tool-version":
            doc["claudeVersion"] = "2.1.323"
        elif kind == "baseline-grader":
            case["graders"][0].update(type="baseline", config={"baseline_file": "answer.txt"})
            # Both discovery and the evaluated file have this grader. A changed digest
            # must not be the reason the campaign refuses it.
            discovery["cases"][4]["graders"][0] = case["graders"][0]
            put(tmp_path / "0-baseline", discovery)
            target = "0-baseline"
        elif kind == "criteria":
            case["graders"][0]["config"]["criteria"] += " changed"
        elif kind == "definition-removed":
            case["graders"].pop()
            case["arms"]["with"][0]["graders"].pop()
        elif kind == "new-case":
            case["name"] = "unregistered"
        elif kind == "prompt":
            case["promptMarkdown"] += "?"
        elif kind == "weight":
            case["graders"][0]["weight"] = case["arms"]["with"][0]["graders"][0]["weight"] = 2
        elif kind in {"turn-limit", "timeout"}:
            case["maxTurns" if kind == "turn-limit" else "timeoutSeconds"] += 1
        elif kind.startswith("plugin-"):
            suite["plugins"][0][kind.split("-")[1]] = "changed"
        elif kind in {"same-side-instant", "cross-side-instant", "run-instant"}:
            source = (
                discovery["cases"][0]["arms"]["with"][0] if kind == "run-instant" else discovery
            )
            dest = case["arms"]["with"][0] if kind == "run-instant" else doc
            instant = datetime.fromisoformat(source["startedAt"].replace("Z", "+00:00"))
            dest["startedAt"] = instant.astimezone(timezone(timedelta(hours=1))).isoformat()
        elif kind in {"trace-path", "trace-path-dot"}:
            earlier = discovery["cases"][0]["arms"]["with"][0]
            if kind == "trace-path-dot":
                earlier["tracePath"] = "/private/tmp/e-abcdef/out/trace.jsonl"
                put(tmp_path / "0-baseline", discovery)
                case["arms"]["with"][0]["tracePath"] = "/tmp/e-abcdef/./out/trace.jsonl"
            else:
                case["arms"]["with"][0]["tracePath"] = earlier["tracePath"]
        elif kind == "file-time-as-run":
            case["arms"]["with"][0]["startedAt"] = discovery["startedAt"]
        elif kind == "run-time-as-file":
            doc["startedAt"] = discovery["cases"][0]["arms"]["with"][0]["startedAt"]
        elif kind == "reader-refusal":
            doc["partial"] = True
        put(path, doc)
    output = status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 3)
    assert "ERROR" in output and "ERROR" in (tmp_path / "campaign/verdict.txt").read_text()
    log = launches(tmp_path)
    assert log[-1] == target + " .json" and len(set(log)) == len(log)
    if kind == "threshold":
        assert "--threshold 0" in output
    if kind.startswith("exit-") or kind == "signal":
        number, arm = target.split("-")
        folder = tmp_path / f"campaign/round-{int(number):03d}"
        assert (folder / f"{arm}.exit").read_text().strip() == (
            "-15" if kind == "signal" else kind.split("-")[1]
        )


def test_missing_registered_case_is_errored_pair(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    path = tmp_path / "1-candidate"
    doc = read_doc(path)
    doc["cases"].pop()
    doc["aggregates"]["casesTotal"] -= 1
    put(path, doc)
    status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 2)
    saved = read_doc(tmp_path / "campaign/round-001/decision.json")
    assert next(t for t in saved["tasks"] if t["task_id"] == NAMES[-1])["counts"]["errored"] == 1


def test_grader_eligibility_is_fixed_by_definition(tmp_path: Path) -> None:
    doc = read_doc(REAL / "v1-withwithout.json")
    for i, case in enumerate(doc["cases"]):
        runs = case["arms"]["without"]
        repeat = {
            **runs[0],
            "startedAt": f"2026-11-30T00:00:{i:02d}Z",
            "tracePath": f"trace://repeat-{i}",
        }
        runs.append(json.loads(json.dumps(repeat)))
    # Same arm, case definition, grader and weight in both repeats. A result
    # cannot declare itself ineligible in only the second repeat.
    doc["cases"][4]["arms"]["without"][1]["graders"][0].update(withOnly=True, scored=False)
    assert_refusal(tmp_path, json.dumps(doc).encode(), "--arm", "without")


@pytest.mark.parametrize("judge_type", ["llm", "baseline"])
def test_three_votes_required_for_each_paid_grader(tmp_path: Path, judge_type: str) -> None:
    doc = read_doc(REAL / "v1-r1.json")
    case = doc["cases"][4]
    case["graders"][0]["type"] = judge_type
    case["arms"]["with"][0]["graders"][0]["judgeVotes"] = [True] * 4
    assert_refusal(tmp_path, json.dumps(doc).encode())


def test_candidate_first_registered_order_and_fork(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    for n in (1, 2):
        doc = read_doc(REAL / f"v2-r{n}.json")
        doc["suite"]["plugins"][0]["name"] = "fork"
        put(tmp_path / f"{n}-candidate", doc)
    output = status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "3"), 0)
    plan = read_doc(tmp_path / "campaign/plan.json")
    reached = plan["arm_order"][:2]
    assert any(arms[0] == "candidate" for arms in reached)
    assert launches(tmp_path) == [
        "0-baseline .json",
        *[f"{n}-{arm} .json" for n, arms in enumerate(reached, 1) for arm in arms],
    ]
    assert all(
        (tmp_path / f"{n}-{arm}.plan").read_bytes()
        == (tmp_path / "campaign/plan.json").read_bytes()
        for n, arms in enumerate(reached, 1)
        for arm in arms
    )
    assert any(
        "round-001/candidate" in line and '"fork"' in line and '"1.1.0"' in line
        for line in output.splitlines()
    )
    assert "VERDICT: PASS (exit 0)" in output


def test_block_stops_even_with_budget_remaining(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    # A third fresh baseline is needed after discovery and two evaluated rounds.
    doc = read_doc(REAL / "v2-r3.json")
    doc["suite"]["plugins"][0]["version"] = "1.0.0"
    put(tmp_path / "3-baseline", doc)
    for n in (1, 2, 3):
        doc = read_doc(REAL / f"v3-r{n}.json")
        for case in doc["cases"]:
            run = case["arms"]["with"][0]
            run["graders"][-1]["passed"] = False
            run["passed"] = False
        put(tmp_path / f"{n}-candidate", doc)
    output = status(campaign(tmp_path), 1)
    assert "VERDICT: BLOCK (exit 1)" in output
    assert len(launches(tmp_path)) == 7
    decision = read_doc(tmp_path / "campaign/round-003/decision.json")
    assert (
        decision["stopped_at_round"] == 3
        and sum(t["counts"]["minus"] for t in decision["tasks"]) == 18
    )


@pytest.mark.parametrize(
    "prior",
    [
        "discovery/baseline.json",
        "discovery/baseline.snapshot.jsonl",
        "rule.yaml",
        "rule.sha256",
        "plan.json",
        "round-001/decision.json",
    ],
)
def test_prior_evidence_checked_after_launch(tmp_path: Path, prior: str) -> None:
    plugin_inputs(tmp_path)
    # Ask the stub to append whitespace to one prior artifact after copying a
    # valid new export. Even semantically equivalent replacements must stop here.
    marker = tmp_path / "2-baseline.tamper"
    marker.write_text(prior)
    status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 3)
    assert launches(tmp_path)[-1] == "2-baseline .json"
    assert "ERROR" in (tmp_path / "campaign/verdict.txt").read_text()


def test_campaign_prints_one_untested_version_notice(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    for path in tmp_path.iterdir():
        doc = read_doc(path)
        doc["claudeVersion"] = "99.0.0"
        put(path, doc)
    output = status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 2)
    notices = [line for line in output.splitlines() if "99.0.0" in line and "test" in line.lower()]
    assert len(notices) == 1
    assert "Results from claude plugin eval 99.0.0, read by claude-plugin-eval/1." in output


def test_error_rows_exceed_campaign_tolerance(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    doc = read_doc(tmp_path / "1-candidate")
    for case in doc["cases"][:2]:
        case["arms"]["with"][0]["error"] = "offline"
    put(tmp_path / "1-candidate", doc)
    status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 3)
    directory = tmp_path / "campaign"
    d = read_doc(directory / "round-001/decision.json")
    assert d["verdict"] == "ERROR" and sum(t["counts"]["errored"] for t in d["tasks"]) == 2
    assert len(launches(tmp_path)) == 3


@pytest.mark.parametrize("mismatch_first", [True, False])
def test_malformed_second_judge_is_refused_even_with_a_vote_mismatch(
    tmp_path: Path, mismatch_first: bool
) -> None:
    doc = read_doc(REAL / "v1-r1.json")
    case = doc["cases"][4]
    results = case["arms"]["with"][0]["graders"]
    for idx, (definition, result) in enumerate(zip(case["graders"], results, strict=True)):
        definition["type"] = "llm"
        if (idx == 0) == mismatch_first:
            result["judgeVotes"] = [False, False, True]
        else:
            result.pop("judgeVotes", None)
    assert_refusal(tmp_path, json.dumps(doc).encode())


@pytest.mark.parametrize("source", sorted(REAL.glob("*.json")), ids=lambda p: p.stem)
def test_scrubbed_exports_only_contain_archived_prompts_and_opaque_trace_ids(
    source: Path,
) -> None:
    raw = source.read_text(encoding="utf-8")
    assert not any(s in raw for s in ("/Users/", "-Users-", "/home/", "/tmp/e-", "/trace.jsonl"))
    assert re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", raw) is None
    doc = read_doc(source)
    folder = REAL / "plugins" / doc["suite"]["root"]
    for case in doc["cases"]:
        prompt = (folder / "evals" / case["name"] / "prompt.md").read_text()
        assert case["promptMarkdown"].strip() == prompt.split("---", 2)[-1].strip()
        for runs in case["arms"].values():
            for run in runs:
                assert re.fullmatch(r"trace://[0-9a-f]{16}", run["tracePath"])


@pytest.mark.parametrize(
    ("fault", "action"),
    [
        ("no-file", "pass"),
        ("empty", "out.write_bytes(b'')"),
        ("directory", "out.mkdir()"),
        ("symlink", "out.symlink_to(source)"),
        ("timeout", "time.sleep(60)"),
        ("cannot-start", ""),
    ],
    ids=["missing-output", "empty-output", "directory", "symlink", "timeout", "cannot-start"],
)
def test_discovery_launch_errors(tmp_path: Path, fault: str, action: str) -> None:
    source = REAL / "v1-r1.json"
    script = tmp_path / "discovery.py"
    script.write_text(
        "from pathlib import Path\nimport sys, time\n"
        "out, source, log = map(Path, sys.argv[1:])\n"
        "with log.open('a') as stream: print('launch', file=stream)\n" + action + "\n"
    )
    log = tmp_path / "launches"
    cmd = shlex.join([sys.executable, str(script), "{out}", str(source), str(log)])
    if fault == "cannot-start":
        cmd = shlex.join([str(tmp_path / "missing-executable"), "{out}"])
    directory = tmp_path / "campaign"
    output = status(
        cli(
            tmp_path,
            "check-change",
            "--format",
            "claude-plugin-eval",
            "--baseline",
            cmd,
            "--candidate",
            cmd,
            "--timeout-seconds",
            "1",
            "--out-dir",
            directory,
        ),
        3,
    )
    assert "ERROR" in output and "ERROR" in (directory / "verdict.txt").read_text()
    assert not (directory / "round-001").exists()
    if fault == "cannot-start":
        assert not log.exists()
    else:
        assert log.read_text().splitlines() == ["launch"]


@pytest.mark.parametrize("field", ["startedAt", RUN + "startedAt"])
@pytest.mark.parametrize(
    "invalid",
    [
        "2026-11-30",
        "2026-11-30T12:00:00",
        "2026-11-31T12:00:00Z",
        "2026-11-30T12:00:00+25:00",
        # FINDING 0022 (UTC offset minutes of 60 accepted) fixed in src/arci/timestamps.py.
        "2026-11-30T12:00:00+05:60",
    ],
)
def test_started_at_requires_an_instant_with_offset(
    tmp_path: Path, field: str, invalid: str
) -> None:
    doc = read_doc(REAL / "v1-r1.json")
    edit(doc, field, invalid)
    assert_refusal(tmp_path, json.dumps(doc).encode())


@pytest.mark.parametrize(
    ("field", "first", "second", "duplicate"),
    [
        (
            "startedAt",
            "2026-11-30T00:30:00.123456789Z",
            "2026-11-29T19:30:00.1234567890-05:00",
            False,  # Updated after record 0057: with `-j`, runs of one export can start together.
        ),
        (
            "startedAt",
            "2026-11-30T00:30:00.123456789Z",
            "2026-11-30T06:00:00.123456788+05:30",
            False,
        ),
        ("tracePath", "/private/tmp/a/b/trace", "/tmp/a/./b/tmp/../trace", True),
        ("tracePath", "/private/var/a/trace", "/var//a/trace", True),
        ("tracePath", "/private/tmp-extra/a", "/tmp-extra/a", False),
        ("tracePath", "./runs/a/../b", "./runs/b", True),
        ("tracePath", "trace://a/b", "trace://a/b", True),
        ("tracePath", "trace://a/b", "trace://a/x/../b", False),
        ("tracePath", "trace://a/b", "trace://A/b", False),
        ("tracePath", "urn:arci:Example", "urn:arci:example", False),
    ],
)
@pytest.mark.parametrize("second_arm", ["with", "without"])
def test_run_identity_across_cases_and_arms(
    tmp_path: Path, field: str, first: str, second: str, duplicate: bool, second_arm: str
) -> None:
    doc = read_doc(REAL / "v1-withwithout.json")
    doc["cases"][0]["arms"]["with"][0][field] = first
    doc["cases"][1]["arms"][second_arm][0][field] = second
    # Select "without" so uniqueness must include runs outside the selected arm.
    if duplicate:
        assert_refusal(tmp_path, json.dumps(doc).encode(), "--arm", "without")
    else:
        source = tmp_path / "synthetic.json"
        put(source, doc)
        out = tmp_path / "accepted.jsonl"
        status(convert(source, out, "--arm", "without"), 0)
        assert out.read_bytes() == expected_rows(source, "without")


@pytest.mark.parametrize("declaration", ["explicit", "skill", "other-tool"])
@pytest.mark.parametrize(
    "mode,arm",
    [("none", "with"), ("none", "without"), ("with-without", "with"), ("with-without", "without")],
)
def test_grader_scoring_by_export_and_arm(
    tmp_path: Path, mode: str, arm: str, declaration: str
) -> None:
    source = REAL / ("v1-r1.json" if mode == "none" else "v1-withwithout.json")
    doc = read_doc(source)
    if mode == "none" and arm == "without":
        for entry in doc["cases"]:
            entry["arms"] = {"without": entry["arms"]["with"]}
    case = doc["cases"][0]
    definition = case["graders"][0]
    if declaration == "explicit":
        definition["arm"] = "with-only"
    else:
        definition.update(
            type="tool_used", config={"tool": "Skill" if declaration == "skill" else "Read"}
        )
    for runs in case["arms"].values():
        for run in runs:
            grader = run["graders"][0]
            grader.pop("withOnly", None)
            # Updated after record 0056: the arm with the plugin leaves the check out, too.
            grader["scored"] = mode == "none" or declaration == "other-tool"
            run["passed"] = all(g["passed"] for g in run["graders"] if g["scored"])
    path = tmp_path / "synthetic.json"
    put(path, doc)
    if mode == "none" and arm == "without":
        # Updated by the orchestrator after record 0022 changed (fix round 3):
        # `suite.ablation` must agree with the arms present, so an export declared
        # `none` that holds only a `without` arm is refused.
        refused = tmp_path / "refusal"
        refused.mkdir()
        assert_refusal(refused, json.dumps(doc).encode(), "--arm", arm)
        return
    out = tmp_path / "accepted.jsonl"
    status(convert(path, out, "--arm", arm), 0)
    assert out.read_bytes() == expected_rows(path, arm)
    # Flip only eligibility. Keep the summary and grader results consistent so
    # an unrelated pass/fail mismatch cannot account for the refusal.
    run = case["arms"][arm][0]
    grader = run["graders"][0]
    grader["scored"] = not grader["scored"]
    run["passed"] = all(g["passed"] for g in run["graders"] if g["scored"])
    refused = tmp_path / "refusal"
    refused.mkdir()
    assert_refusal(refused, json.dumps(doc).encode(), "--arm", arm)


@pytest.mark.parametrize("with_only", [True, False])
@pytest.mark.parametrize("export", ["v1-r1", "v1-withwithout"])
def test_optional_with_only_agrees_with_definition(
    tmp_path: Path, with_only: bool, export: str
) -> None:
    doc = read_doc(REAL / f"{export}.json")
    case = doc["cases"][0]
    if with_only:
        case["graders"][0]["arm"] = "with-only"
    # Updated after record 0056: `withOnly` says that the check is left out of this export's score.
    # With one arm Claude Code leaves nothing out.
    with_only = with_only and export == "v1-withwithout"
    for runs in case["arms"].values():
        for run in runs:
            run["graders"][0].update(withOnly=with_only, scored=not with_only)
            run["passed"] = all(g["passed"] for g in run["graders"] if g["scored"])
    path = tmp_path / "synthetic.json"
    put(path, doc)
    status(convert(path, tmp_path / "valid.jsonl", "--arm", "with"), 0)
    case["arms"]["with"][0]["graders"][0]["withOnly"] = not with_only
    refused = tmp_path / "refusal"
    refused.mkdir()
    assert_refusal(refused, json.dumps(doc).encode(), "--arm", "with")


def weighted_export(doc: Doc, definition_weight: str, result_weight: str) -> bytes:
    # Insert JSON number tokens without passing through Python's binary float.
    case = doc["cases"][0]
    case["graders"][0]["weight"] = "DEFINITION_TOKEN"
    case["arms"]["with"][0]["graders"][0]["weight"] = "RESULT_TOKEN"
    return (
        json.dumps(doc)
        .encode()
        .replace(b'"DEFINITION_TOKEN"', definition_weight.encode())
        .replace(b'"RESULT_TOKEN"', result_weight.encode())
    )


@pytest.mark.parametrize("equal", [True, False])
def test_exact_decimal_result_weight(tmp_path: Path, equal: bool) -> None:
    doc = read_doc(REAL / "v1-r1.json")
    weight = "0.5000000000000000000000000000000000001"
    data = weighted_export(
        doc, weight, weight + "0" if equal else "0.5000000000000000000000000000000000002"
    )
    if equal:
        source = tmp_path / "synthetic.json"
        source.write_bytes(data)
        status(convert(source, tmp_path / "valid.jsonl"), 0)
    else:
        assert_refusal(tmp_path, data)


@pytest.mark.parametrize("threshold,accepted", [("0e-400", True), ("1e-400", False)])
def test_campaign_compares_threshold_to_exact_zero(
    tmp_path: Path, threshold: str, accepted: bool
) -> None:
    plugin_inputs(tmp_path)
    path = tmp_path / "0-baseline"
    doc = read_doc(path)
    doc["suite"]["threshold"] = "THRESHOLD_TOKEN"
    path.write_bytes(json.dumps(doc).encode().replace(b'"THRESHOLD_TOKEN"', threshold.encode()))
    output = status(campaign(tmp_path, "--plan-only"), 0 if accepted else 3)
    if not accepted:
        assert "--threshold 0" in output
    assert launches(tmp_path) == ["0-baseline .json"]


def test_case_digest_includes_exact_json_weight_and_arm(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    path = tmp_path / "0-baseline"
    doc = read_doc(path)
    case = doc["cases"][0]
    case["graders"][0]["arm"] = "with-only"
    case["arms"]["with"][0]["graders"][0].pop("withOnly", None)
    weight = "0.5000000000000000000000000000000000001"
    path.write_bytes(weighted_export(doc, weight, weight))
    payload = {
        k: case[k] for k in ("name", "promptMarkdown", "timeoutSeconds", "maxTurns", "graders")
    }
    expected = hashlib.sha256(
        canonical(payload).replace(b'"DEFINITION_TOKEN"', weight.encode())
    ).hexdigest()
    status(campaign(tmp_path, "--plan-only"), 0)
    assert read_doc(tmp_path / "campaign/plan.json")["case_digests"][case["name"]] == expected


@pytest.mark.parametrize("field", ["startedAt", RUN + "startedAt", RUN + "tracePath"])
@pytest.mark.parametrize("reused", [True, False])
def test_campaign_reuse_compares_exact_identities(tmp_path: Path, field: str, reused: bool) -> None:
    plugin_inputs(tmp_path)
    if field.endswith("tracePath"):
        before = "trace://batch/item"
        after = before if reused else "trace://batch/./item"
    else:
        before = "2026-11-30T00:30:00.0000000001Z"
        after = (
            "2026-11-29T19:30:00.00000000010-05:00"
            if reused
            else "2026-11-29T19:30:00.00000000011-05:00"
        )
    for name, value in [("0-baseline", before), ("1-candidate", after)]:
        path = tmp_path / name
        doc = read_doc(path)
        edit(doc, field, value)
        put(path, doc)
    result = campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2")
    status(result, 3 if reused else 2)
    if reused:
        assert launches(tmp_path)[-1] == "1-candidate .json"
    else:
        assert len(launches(tmp_path)) == 5
