"""ADR 0023 through the CLI, including replay of campaigns made by the released checker."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from arci import plan_change
from arci.change import check_change
from arci.cli import main
from arci.outcome_schema import OutcomeDecision
from arci.outcomes import load_rule, rule_sha256
from arci.suite_stats import SuiteRule, default_max_errored_pairs, operating_characteristics
from tests.acceptance.suite_helpers import suite_manifest

Capture = pytest.CaptureFixture[str]
BASE = ["--tasks", "6", "--baseline-rate", "1", "--candidate-rate", "1"]


def document(capture: Capture, *args: str) -> dict[str, Any]:
    assert main(["plan", "change", *args, "--format", "json"]) == 0
    return json.loads(capture.readouterr().out)


def campaign(
    root: Path,
    *,
    n: int = 3,
    cap: int | None = 5,
    margin: str = "1/2",
    mode: str = "mixed",
    plan_only: bool = False,
) -> int:
    script = root.parent / "stub.py"
    script.write_text(
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "path, size, mode = sys.argv[1:]\n"
        'arm = os.environ["ARCI_CHANGE_ARM"]\n'
        'r = int(os.environ["ARCI_CHANGE_ROUND"])\n'
        "rows = []\n"
        "for i in range(int(size)):\n"
        '    outcome = "pass"\n'
        '    if mode == "mixed":\n'
        '        lost = i == 1 and arm == "candidate" and r % 2\n'
        '        if (i == 0 and arm == "baseline" and r == 1) or lost:\n'
        '            outcome = "fail"\n'
        '        if i == 2 and arm == "candidate" and r == 1:\n'
        '            outcome = "error"\n'
        '    if mode == "unobserved":\n'
        '        outcome = "error" if i == 0 else ("fail" if arm == "baseline" else "pass")\n'
        '    if mode == "error" and r == 2:\n'
        '        outcome = "error"\n'
        '    rows.append(json.dumps(dict(task_id=f"task-{i}", outcome=outcome, round=r)))\n'
        'Path(path).write_text("\\n".join(rows) + "\\n")\n'
    )
    command = shlex.join([sys.executable, str(script), "{out}", str(n), mode])
    return check_change(
        baseline=command,
        candidate=command,
        fmt="jsonl",
        margin=margin,
        max_rounds=cap,
        timeout_seconds=10,
        out_dir=str(root),
        plan_only=plan_only,
    )


@pytest.fixture
def pilot(tmp_path: Path, capsys: Capture) -> Path:
    root = tmp_path / "pilot"
    assert campaign(root) in (0, 2)
    capsys.readouterr()
    return root


@pytest.mark.parametrize(
    "n,cap,expected",
    [
        (50, 3, (0.504, 0.292)),
        (50, 8, (0.962, 0.800)),
        (100, 1, (0.263, 0.138)),
        (200, 2, (0.954, 0.767)),
    ],
)
def test_operating_table(capsys: Capture, n: int, cap: int, expected: tuple[float, float]) -> None:
    caps = f"1,{cap}" if n == 50 else str(cap)
    doc = document(
        capsys,
        "--tasks",
        str(n),
        "--baseline-rate",
        ".9",
        "--candidate-rate",
        "9/10",
        "--candidate-rate",
        ".7",
        "--max-rounds",
        caps,
    )
    assert doc["schema"] == "arci.plan.change.v1"
    assert doc["rule"] == dict(
        alpha="1/20",
        stakes=["1/4", "1/2"],
        margin="1/10",
        n_tasks=n,
        caps=[int(k) for k in caps.split(",")],
    )
    if n == 50:
        assert doc["refused_caps"] == [
            {"cap": 1, "message": "budget cannot establish PASS for a candidate that never differs"}
        ]
    for i, candidate in enumerate((9, 7)):
        p, q = Fraction(9, 10), Fraction(candidate, 10)
        minus, plus = p * (1 - q), (1 - p) * q
        rule = SuiteRule(
            Fraction(1, 20),
            Fraction(1, 10),
            (Fraction(1, 4), Fraction(1, 2)),
            n,
            cap,
            default_max_errored_pairs(n, cap),
        )
        oc = operating_characteristics([(minus, 1 - minus - plus, plus)] * n, rule)
        (row,) = doc["scenarios"][i]["rows"]
        assert tuple(
            Fraction(row[v]) for v in ("PASS", "BLOCK", "INCONCLUSIVE", "expected_launches")
        ) == (oc.p_pass, oc.p_block, oc.p_inconclusive, 1 + 2 * oc.expected_pairs / n)
        assert round(float(Fraction(row[("PASS", "BLOCK")[i]])), 3) == expected[i]


def test_pilot_laws(pilot: Path, capsys: Capture) -> None:
    decision = OutcomeDecision.model_validate_json(
        sorted(pilot.glob("round-*/decision.json"))[-1].read_bytes()
    )
    doc = document(capsys, "--pilot", str(pilot), "--margin", "1/2", "--max-rounds", "5")
    plugin, smooth, pooled = doc["scenarios"]
    assert [s["label"] for s in doc["scenarios"]] == ["plug-in", "add-one", "pooled"]
    totals = [0, 0, 0]
    for i, task in enumerate(decision.tasks):
        # Recount paired snapshots independently of the sealed per-task counts.
        observed = [0, 0, 0]
        for directory in sorted(pilot.glob("round-*")):
            a, b = (
                next(
                    row["outcome"]
                    for line in (directory / f"{arm}.snapshot.jsonl").read_text().splitlines()
                    if (row := json.loads(line))["task_id"] == task.task_id
                )
                for arm in ("baseline", "candidate")
            )
            if "error" not in (a, b):
                observed[1 + int(b == "pass") - int(a == "pass")] += 1
        assert observed == [task.counts.minus, task.counts.zero, task.counts.plus]
        s = sum(observed)
        assert doc["pilot_counts"][i] == dict(task_id=task.task_id, s=s, errored=task.pairs - s)
        assert plugin["laws"][i] == [str(Fraction(c, s)) for c in observed]
        assert smooth["laws"][i] == [str(Fraction(c + 1, s + 3)) for c in observed]
        totals = [a + b for a, b in zip(totals, observed, strict=True)]
    assert pooled["description"] == "observed-pair-weighted homogeneous scenario"
    assert pooled["laws"] == [[str(Fraction(c, sum(totals))) for c in totals]]
    assert doc["pilot_note"] == plan_change.PILOT_NOTE
    assert (
        main(["plan", "change", "--pilot", str(pilot), "--margin", "1/2", "--max-rounds", "5"]) == 0
    )
    markdown = capsys.readouterr().out
    assert doc["pilot_note"] in markdown and doc["margin_line"] in markdown
    assert "task-2: s=4, errored=1" in markdown


def test_relative_pilot_path(pilot: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture) -> None:
    sibling = pilot.with_name("sibling")
    sibling.mkdir()
    monkeypatch.chdir(sibling)
    doc = document(capsys, "--pilot", "../pilot", "--margin", "1/2", "--max-rounds", "5")
    assert doc["mode"] == "pilot"


def test_unobserved_task(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "unobserved"
    assert campaign(root, cap=500, mode="unobserved") == 0
    capsys.readouterr()
    doc = document(capsys, "--pilot", str(root), "--margin", "1/2", "--max-rounds", "5")
    plugin, smooth, pooled = doc["scenarios"]
    assert plugin["rows"] == [] and "s = 0" in plugin["refusal"]
    assert smooth["laws"][0] == ["1/3"] * 3
    assert pooled["laws"] == [["0", "0", "1"]]
    assert smooth["rows"] and pooled["rows"]


def test_targets(capsys: Capture, monkeypatch: pytest.MonkeyPatch) -> None:
    args = [
        "--tasks",
        "10",
        "--baseline-rate",
        "1/2",
        "--candidate-rate",
        "1/2",
        "--margin",
        "1/2",
        "--target-verdict",
        "PASS",
    ]
    (scenario,) = document(capsys, *args, "--max-rounds", "2")["scenarios"]
    p = Fraction(scenario["rows"][0]["PASS"])
    assert 0 < p < 1

    def target(caps: str, probability: Fraction) -> dict[str, Any]:
        (scenario,) = document(
            capsys, *args, "--max-rounds", caps, "--target-probability", str(probability)
        )["scenarios"]
        return scenario["target"]

    assert target("3,1,2", p)["cap"] == 2
    missed = target("2", p + Fraction(1, 10**30))
    assert missed["status"] == "not reached"
    assert missed["message"] == (
        f"No listed cap reaches P(PASS) >= {p + Fraction(1, 10**30)} "
        "under this scenario; the largest tried needs at most 5 launches."
    )

    # Put a hole before a reaching cap to exercise the target logic independently of
    # today's monotone work estimate.
    def skip_two(laws: object, rule: SuiteRule) -> str | None:
        return "work limit" if rule.max_rounds == 2 else None

    monkeypatch.setattr(plan_change, "projection_work_limit", skip_two)
    assert target("3,2", p)["status"] == "undetermined"
    assert target("2", p)["status"] == "undetermined"
    assert target("3,4", p)["status"] == "reached"


@pytest.mark.parametrize(
    "n,cap,p,q,message",
    [
        (6, 2000, ".9", ".9", "denominator bits"),
        (50, 20, ".9", ".9", "packed bit-operations"),
        (1, 1000, "1", "1", "boundary states"),
    ],
)
def test_work_limits(
    capsys: Capture, monkeypatch: pytest.MonkeyPatch, n: int, cap: int, p: str, q: str, message: str
) -> None:
    def forbidden(*args: object) -> None:
        pytest.fail("enumerated a refused projection")

    monkeypatch.setattr(plan_change, "operating_characteristics", forbidden)
    doc = document(
        capsys,
        "--tasks",
        str(n),
        "--baseline-rate",
        p,
        "--candidate-rate",
        q,
        "--max-rounds",
        str(cap),
        "--target-verdict",
        "BLOCK",
    )
    (scenario,) = doc["scenarios"]
    (row,) = scenario["rows"]
    assert message in row["status"]
    assert all(row[k] is None for k in ("PASS", "BLOCK", "INCONCLUSIVE", "expected_launches"))
    assert all(row["floors"].values()) and row["max_launches"] == 1 + 2 * cap
    assert scenario["target"]["status"] == "undetermined"


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--tasks", "6"],
        ["--baseline-rate", "1", "--candidate-rate", "1"],
        [*BASE, "--tasks", "0"],
        [*BASE, "--baseline-rate", "1.01"],
        [*BASE, "--candidate-rate", "-1/2"],
        [*BASE, "--baseline-rate", "nan"],
        [*BASE, "--agreement", "0"],
        [*BASE, "--agreement", "2"],
        [*BASE, "--pilot", "missing"],
        ["--pilot", "missing", "--agreement", "0"],
        [*BASE, "--max-rounds", "0"],
        [*BASE, "--max-rounds", "1,2,3,4,5,6,7,8,9"],
        [*BASE, *(["--candidate-rate", "1"] * 4)],
        [*BASE, "--target-verdict", "PASS", "--target-probability", "0"],
        [*BASE, "--target-verdict", "BLOCK", "--target-probability", "1.01"],
        [*BASE, "--margin", "1/1"],
        [*BASE, "--margin", "0/1"],
        [*BASE, "--margin", "2/20"],
        [*BASE, "--margin", "1/100000"],
        ["--pilot", "missing"],
    ],
)
def test_refusals(args: list[str], capsys: Capture) -> None:
    assert main(["plan", "change", *args]) == 3
    assert capsys.readouterr().err


def test_dispatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["plan", "change", "--help"]) == 0
    assert "--pilot" in capsys.readouterr().out
    assert main(["plan", "change", "--unknown"]) == 2
    capsys.readouterr()
    with pytest.raises(SystemExit, match="0"):
        main(["plan", "--help"])
    assert "--pilot" not in capsys.readouterr().out
    Path("change").write_text(suite_manifest(max_rounds=4).model_dump_json())
    assert main(["plan", "--format", "json", "change"]) == 0
    expected = capsys.readouterr().out
    for argv in (
        ["change", "--format", "json"],
        ["./change", "--format", "json"],
        ["--format", "json", "--", "change"],
    ):
        assert main(["plan", *argv]) == 0
        assert capsys.readouterr().out == expected
    assert main(["plan", "--", "change"]) == 0
    markdown = capsys.readouterr().out
    assert markdown.startswith("# Suite plan")
    assert main(["plan", "--baseline-rate", "change"]) == 3
    assert "--pilot" not in capsys.readouterr().err


def test_margin_and_launches(capsys: Capture) -> None:
    args = [*BASE, "--agreement", "1", "--max-rounds", "67"]
    doc = document(capsys, *args)
    (row,) = doc["scenarios"][0]["rows"]
    assert row["expected_launches"] == "29" and row["max_launches"] == 135
    assert row["floors"]["never_differs_pass_round"] * 6 == 84
    assert main(["plan", "change", *args]) == 0
    message = (
        "PASS under this rule supports a mean loss in pass probability strictly below 10 "
        "percentage points across the registered tasks, at the stated error rate. A loss of "
        "exactly 10 or more counts as a wrong PASS. A smaller loss can end in PASS."
    )
    assert message == doc["margin_line"] and message in capsys.readouterr().out
    large = document(capsys, *BASE, "--max-rounds", "67,99999")
    assert large["refused_caps"] == [{"cap": 99999, "message": "registered pairs exceed 100000"}]


@pytest.mark.parametrize(
    "kind,reason",
    [
        ("altered", "invalid decision seal"),
        ("chain", "wrong predecessor"),
        ("snapshot", "local snapshot replay"),
        ("transplant", "local snapshot replay"),
        ("later", "decision.json"),
        ("gap", "contiguous"),
        ("digest", "registration files disagree"),
        ("plan", "registration files disagree"),
        ("rule", "fixed_before_runs"),
        ("cancel", "transcript"),
        ("wrong-verdict", "transcript"),
        ("error-line", "transcript"),
        ("unfinished", "registered stop"),
    ],
)
def test_pilot_integrity(pilot: Path, capsys: Capture, kind: str, reason: str) -> None:
    # Preserve the genuine original and put the test copy at its sealed absolute path.
    original = pilot.rename(pilot.with_name("original"))
    shutil.copytree(original, pilot)
    path = pilot / "round-002/decision.json"
    decision = OutcomeDecision.model_validate_json(path.read_bytes())
    if kind == "altered":
        path.write_text(decision.model_copy(update={"reasons": ("changed",)}).model_dump_json())
    elif kind == "chain":
        data = decision.model_dump(exclude={"record_sha256"})
        data["previous_sha256"] = None
        path.write_text(OutcomeDecision.create(**data).model_dump_json())
    elif kind == "snapshot":
        with (pilot / "round-002/candidate.snapshot.jsonl").open("a") as out:
            out.write("\n")
    elif kind == "transplant":
        donor = pilot.with_name("donor")
        assert campaign(donor) in (0, 2)
        shutil.copyfile(donor / "round-001/decision.json", pilot / "round-001/decision.json")
    elif kind == "later":
        # Leave a partial next round after an inconclusive prefix.
        shutil.rmtree(pilot / "round-005")
        (pilot / "round-005").mkdir()
    elif kind == "gap":
        shutil.rmtree(pilot / "round-002")
    elif kind == "unfinished":
        shutil.rmtree(pilot / "round-005")
    elif kind == "digest":
        (pilot / "rule.sha256").write_text("0" * 64)
    elif kind == "plan":
        registration = json.loads((pilot / "plan.json").read_bytes())
        registration["rule_sha256"] = "0" * 64
        (pilot / "plan.json").write_text(json.dumps(registration))
    elif kind == "rule":
        rule = load_rule(pilot / "rule.yaml").model_copy(update={"fixed_before_runs": False})
        (pilot / "rule.yaml").write_text(rule.model_dump_json(exclude_none=True))
        digest = rule_sha256(rule)
        (pilot / "rule.sha256").write_text(digest)
        registration = json.loads((pilot / "plan.json").read_bytes())
        registration["rule_sha256"] = digest
        from arci.suite_schedule import arm_order

        registration["arm_order"] = [arm_order(digest, 0, r) for r in range(1, 6)]
        (pilot / "plan.json").write_text(json.dumps(registration))
    else:
        transcript = pilot / "verdict.txt"
        text = transcript.read_text()
        if kind == "wrong-verdict":
            text = text.replace("VERDICT: INCONCLUSIVE (exit 2)", "VERDICT: PASS (exit 0)")
        else:
            text += "the campaign was cancelled" if kind == "cancel" else "VERDICT: ERROR"
        transcript.write_text(text)
    assert main(["plan", "change", "--pilot", str(pilot)]) == 3
    assert reason in capsys.readouterr().err


@pytest.mark.parametrize(
    "mode,n,cap,plan_only,code",
    [
        ("mixed", 3, 5, True, 0),
        ("error", 3, 5, False, 3),
        ("ties", 100, 1, False, 0),
    ],
)
def test_pilot_stops(
    tmp_path: Path, capsys: Capture, mode: str, n: int, cap: int, plan_only: bool, code: int
) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, n=n, cap=cap, mode=mode, plan_only=plan_only) == code
    capsys.readouterr()
    assert main(["plan", "change", "--pilot", str(root)]) == 3
    assert capsys.readouterr().err


def test_pilot_task_mismatch(pilot: Path, capsys: Capture) -> None:
    assert main(["plan", "change", "--pilot", str(pilot), "--tasks", "4"]) == 3
    assert "inventory" in capsys.readouterr().err


@pytest.mark.parametrize("margin,expected", [("1/10", 67), ("1/100", 142)])
def test_default_cap(tmp_path: Path, capsys: Capture, margin: str, expected: int) -> None:
    root = tmp_path / "discovery"
    assert campaign(root, n=6, cap=None, margin=margin, plan_only=True) == 0
    capsys.readouterr()
    doc = document(capsys, *BASE, "--margin", margin)
    assert (
        doc["rule"]["caps"]
        == [json.loads((root / "plan.json").read_bytes())["max_rounds"]]
        == [expected]
    )


@pytest.mark.parametrize("cut", ["verdict", "assumptions", "index"])
def test_interrupted_transcript(pilot: Path, capsys: Capture, cut: str) -> None:
    # Include an additional file at the released writer's sorted position.
    (pilot / "z-extra.log").touch()
    with (pilot / "verdict.txt").open("a") as out:
        out.write("  z-extra.log\n")
    assert (
        main(["plan", "change", "--pilot", str(pilot), "--margin", "1/2", "--max-rounds", "5"]) == 0
    )
    capsys.readouterr()
    path = pilot / "verdict.txt"
    text = path.read_text()
    if cut == "index":
        text = text.rsplit("\n", 2)[0] + "\n"
    elif cut == "assumptions":
        text = text.replace("Label infrastructure failures as errors.\n", "")
    else:
        text = next(line for line in text.splitlines() if line.startswith("VERDICT:")) + "\n"
    path.write_text(text)
    assert main(["plan", "change", "--pilot", str(pilot)]) == 3
    assert "transcript" in capsys.readouterr().err


def test_private_decision_value(pilot: Path, capsys: Capture) -> None:
    path = pilot / "round-002/decision.json"
    data = json.loads(path.read_bytes())
    data["verdict"] = "PRIVATE_TRANSCRIPT_SENTINEL"
    path.write_text(json.dumps(data))
    assert main(["plan", "change", "--pilot", str(pilot)]) == 3
    err = capsys.readouterr().err
    assert "PRIVATE_TRANSCRIPT_SENTINEL" not in err
    assert "round 2" in err and "verdict" in err


@pytest.mark.parametrize("agreement", [[], ["--agreement", "1e-5000"]])
def test_oversized_rate(capsys: Capture, agreement: list[str]) -> None:
    doc = document(capsys, *BASE, "--baseline-rate", "1e-5000", "--max-rounds", "67", *agreement)
    assert len(json.dumps(doc)) < 4000
    scenario = doc["scenarios"][0]
    assert "1e-5000" in scenario["label"].lower()
    row = scenario["rows"][0]
    assert row["max_launches"] == 135 and all(row["floors"].values())
    assert row["PASS"] is None and "denominator bits" in row["status"]


def test_recipe_plans_before_launch(capsys: Capture) -> None:
    recipe = (Path(__file__).resolve().parents[3] / "docs/recipes/check-change.md").read_text()
    first = recipe.split("```sh\n", 1)[1].split("\n```", 1)[0]
    args = shlex.split(first.replace("\\\n", " "))
    assert args[:3] == ["arci", "plan", "change"]
    assert main(args[1:]) == 0
    assert capsys.readouterr().out.rstrip() in recipe
    launch = recipe.split("arci check-change \\", 1)[1].split("```", 1)[0]
    cap = args[args.index("--max-rounds") + 1]
    assert f"--max-rounds {cap}" in launch


@pytest.mark.parametrize("damage", ["unlisted", "absent", "misordered", "duplicate"])
def test_fx2_exact_pilot_index(pilot: Path, capsys: Capture, damage: str) -> None:
    path = pilot / "verdict.txt"
    entry = "  z-extra.log\n"
    if damage != "absent":
        (pilot / "z-extra.log").touch()
    original = path.read_text()
    if damage == "misordered":
        path.write_text(original.replace("  verdict.txt\n", entry + "  verdict.txt\n"))
    elif damage == "duplicate":
        path.write_text(original + entry * 2)
    elif damage == "absent":
        path.write_text(original + entry)
    assert main(["plan", "change", "--pilot", str(pilot)]) == 3
    assert "transcript" in capsys.readouterr().err


def test_fx2_footer_interrupt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    import io
    import signal

    class InterruptFooter(io.StringIO):
        def write(self, value: str) -> int:
            if value == "  verdict.txt":
                signal.raise_signal(signal.SIGINT)
            return super().write(value)

    root = tmp_path / "interrupted"
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", InterruptFooter())
        try:
            code = campaign(root)
        except KeyboardInterrupt:
            code = 130
    assert code == 130
    assert main(["plan", "change", "--pilot", str(root)]) == 3
    assert "transcript" in capsys.readouterr().err


@pytest.mark.parametrize("fault", ["unknown", "margin", "yaml"])
def test_fx2_private_rule(pilot: Path, capsys: Capture, fault: str) -> None:
    path = pilot / "rule.yaml"
    private = "PRIVATE_PROMPT_SENTINEL"
    text = path.read_text()
    if fault == "margin":
        text = re.sub(r"(?m)^margin:.*$", f"margin: {private}", text)
    elif fault == "yaml":
        text += f"\n{private}: ["
    else:
        text += f"\n{private}: 123"
    path.write_text(text)
    assert main(["plan", "change", "--pilot", str(pilot)]) == 3
    err = capsys.readouterr().err
    assert private not in err
    assert {"unknown": "rule.<extra field>", "margin": "rule.margin", "yaml": "rule.<root>"}[
        fault
    ] in err


def test_fx2_law_lcm(capsys: Capture) -> None:
    a = 2**2800
    u, v, w = (Fraction(1, k) for k in (a - 1, a, a + 1))
    p, q = Fraction(1, 3) + u - v, Fraction(1, 3) + w - u
    plan = document(
        capsys,
        "--tasks",
        "6",
        "--margin",
        "1/2",
        "--max-rounds",
        "2",
        "--baseline-rate",
        str(p),
        "--candidate-rate",
        str(q),
        "--agreement",
        str(1 - p - q),
    )
    scenario = plan["scenarios"][0]
    assert "denominator bits" in scenario["rows"][0]["status"]
    assert scenario["laws"] is None


@pytest.mark.parametrize(
    "file,key", [("plan.json", "max_rounds"), ("round-005/decision.json", "verdict")]
)
def test_fx3_duplicate_pilot_keys(pilot: Path, capsys: Capture, file: str, key: str) -> None:
    path = pilot / file
    path.write_text(path.read_text().replace("{", '{"' + key + '":null,', 1))
    assert main(["plan", "change", "--pilot", str(pilot), "--max-rounds", "5"]) == 3
    assert "duplicate JSON key" in capsys.readouterr().err


def test_fx3_exact_cancellation_line(pilot: Path, capsys: Capture) -> None:
    path = pilot / "verdict.txt"
    transcript = path.read_text()
    line = "ERROR: the campaign was cancelled, so there is no verdict."
    for prefix, code in [("  ", 0), ("", 3)]:
        path.write_text(transcript.replace("VERDICT:", prefix + line + "\nVERDICT:", 1))
        assert main(["plan", "change", "--pilot", str(pilot), "--max-rounds", "5"]) == code
        capsys.readouterr()


@pytest.mark.parametrize(
    "option", ["--baseline-rate", "--candidate-rate", "--agreement", "--target-probability"]
)
def test_fx3_rate_length(capsys: Capture, option: str) -> None:
    for value in [
        "0." + "9" * 3999,
        "1/" + "1" * 3999,
        "9e-" + "0" * 3997 + "1",
        "x" * 4001,
        "-" + "x" * 4000,
    ]:
        args = [*BASE, "--target-verdict", "PASS", "--max-rounds", "67", option, value]
        assert main(["plan", "change", *args]) == 3
        assert capsys.readouterr().err.strip() == "error: rate spelling exceeds 4000 characters"
    args = [*BASE, "--target-verdict", "PASS", option, "0" * 4001, option, "1"]
    assert main(["plan", "change", *args]) == 3
    assert capsys.readouterr().err.strip() == "error: rate spelling exceeds 4000 characters"
    rows = [
        document(capsys, *BASE, "--max-rounds", "67", "--baseline-rate", value)["scenarios"][0][
            "rows"
        ]
        for value in ("1e-3997", "0." + "0" * 3996 + "1", "1/1" + "0" * 3997)
    ]
    assert rows[0] == rows[1] == rows[2] and rows[0][0]["max_launches"] == 135


def test_fx3_ascii_planner() -> None:
    import os
    import subprocess

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "arci.cli",
            "plan",
            "change",
            *BASE,
            "--margin",
            "1/2",
            "--max-rounds",
            "2",
        ],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "ascii"},
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "n/a" in result.stdout.decode("ascii")
    usage = subprocess.run(
        [sys.executable, "-m", "arci.cli", "plan", "change", "--format", "café"],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    assert usage.returncode == 2
    assert usage.stderr.isascii()


@pytest.mark.parametrize(
    "point", ["final-return", "last-index-written", "footer", "closed-terminal"]
)
def test_fx3_late_signal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, point: str) -> None:
    import io
    import linecache
    import signal
    from types import FrameType

    from arci import change

    root = tmp_path / "cancel"
    marker = "ERROR: the campaign was cancelled, so there is no verdict."
    sig = signal.SIGTERM if point == "last-index-written" else signal.SIGINT
    fired = False

    class Terminal(io.StringIO):
        def write(self, value: str) -> int:
            nonlocal fired
            if point in ("footer", "closed-terminal") and value == change.ASSUMPTIONS and not fired:
                fired = True
                signal.raise_signal(sig)
            if value == marker:
                assert marker in (root / "verdict.txt").read_text().splitlines()
                if point == "closed-terminal":
                    raise BrokenPipeError
            return super().write(value)

    def trace(frame: FrameType, event: str, arg: object) -> Any:
        nonlocal fired
        if not fired and frame.f_code.co_filename == change.__file__:
            if point == "last-index-written":
                hit = (
                    event == "return"
                    and frame.f_code.co_name == "emit"
                    and frame.f_locals["line"] == "  verdict.txt"
                )
            else:
                hit = (
                    point == "final-return"
                    and event == "line"
                    and linecache.getline(frame.f_code.co_filename, frame.f_lineno).strip()
                    == "return code"
                )
            if hit:
                fired = True
                signal.raise_signal(sig)
        return trace

    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", Terminal())
        old = sys.gettrace()
        try:
            sys.settrace(trace)
            code = campaign(root, n=40, cap=2, margin="1/10", mode="ties")
        finally:
            sys.settrace(old)
    assert fired and code == 128 + sig
    assert marker in (root / "verdict.txt").read_text().splitlines()
    assert main(["plan", "change", "--pilot", str(root)]) == 3
