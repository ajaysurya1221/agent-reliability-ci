"""Record 0030: arci change-report on a campaign of the interval rule."""

from __future__ import annotations

import dataclasses
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from arci.change_interval import (
    IntervalDecision,
    IntervalRule,
    assumptions,
    build_rule,
    points,
    rule_line,
)
from arci.change_manifest import write_manifest
from arci.change_report import (
    IntervalReport,
    IntervalRound,
    Report,
    Round,
    build_report,
    markdown,
)
from arci.change_rule import scope_line
from arci.cli import main
from arci.hashing import hash_bytes
from arci.outcomes import load_registered_rule
from tests.unit.change.test_interval_campaign import looks, run

Capture = pytest.CaptureFixture[str]
Campaigns = Callable[[str], Path]
MISMATCH = "campaign registration mismatch"


@pytest.fixture(scope="module")
def campaigns(tmp_path_factory: pytest.TempPathFactory) -> Campaigns:
    """Campaigns of 50 tasks and 5 planned rounds, one for each mode, run once."""
    made: dict[str, Path] = {}

    def campaign(mode: str) -> Path:
        if mode not in made:
            root = tmp_path_factory.mktemp(mode) / "campaign"
            extra = ("--max-launches", "3") if mode == "budget" else ()
            run(root, "pass" if mode == "budget" else mode, "--max-rounds", "5", *extra)
            made[mode] = root
        return made[mode]

    return campaign


def copy(source: Path, tmp_path: Path) -> Path:
    root = tmp_path / "copy"
    shutil.copytree(source, root)
    return root


def reseal(root: Path) -> None:
    """Write the manifest again after a change, as someone who edits a campaign could."""
    path = root / "manifest.json"
    raw = path.read_bytes()
    old = json.loads(raw)
    transcript = root / "verdict.txt"
    text = transcript.read_text()
    footer = hash_bytes(raw) + "\n"
    assert text.endswith(footer)
    transcript.write_text(text.removesuffix(footer))
    path.unlink()
    digest = write_manifest(root, verdict_line=old["verdict_line"], stop_reason=old["stop_reason"])
    with transcript.open("a") as stream:
        print(digest, file=stream)


def report_of(root: Path) -> IntervalReport:
    report = build_report(root)
    assert isinstance(report, IntervalReport)
    return report


def rule_of(root: Path) -> IntervalRule:
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, IntervalRule)
    return rule


def written(root: Path, tmp_path: Path, *options: str) -> tuple[int, dict[str, Any], str]:
    paths = tmp_path / "report.json", tmp_path / "report.md"
    code = main(
        ["change-report", str(root), "--json", str(paths[0]), "--markdown", str(paths[1]), *options]
    )
    return code, json.loads(paths[0].read_text()), paths[1].read_text()


def test_block_report_json_holds_the_margins_the_stake_and_four_limits(
    campaigns: Campaigns, tmp_path: Path
) -> None:
    root = campaigns("lose10")
    code, data, _ = written(root, tmp_path)
    last = looks(root)[-1]
    rule = rule_of(root)
    assert code == 1 == last.exit_code
    assert list(data) == [f.name for f in dataclasses.fields(IntervalReport)]
    history = data.pop("history")
    budget = data.pop("budget")
    assert budget["launches"] == 5 and budget["caps"] == {} and budget["reasons"] == []
    assert data.pop("provenance")["arci_version"]
    assert data.pop("coverage").startswith("Manifest sizes and digests verified.")
    assert data == {
        "schema": "arci-change-report/2",
        "verdict": "BLOCK",
        "exit_code": 1,
        "explanation": "Mean loss is above the registered block margin of 2.0 points: the "
        "lower limit reached 6.5 points.",
        "margin": None,
        "rule": "interval",
        "block_above": "1/50",
        "pass_below": "1/20",
        "grid": 200,
        "stake_64ths": 24,
        "tasks": 50,
        "interval": "6.5 to 32.5 points",
        "limits_crossed": False,
        "baseline_passes": 100,
        "candidate_passes": 80,
        "pairs": 100,
        "rounds": 2,
        "cap": 5,
        "stop_reason": "crossing",
        "cost_fields": {},
        "threshold": "40",
        "block_threshold": "40",
        "cluster": "none",
        "floor": None,
        "critical_margin": None,
        "critical_losses": {},
        "flags": [],
        "losses": {f"task-{n}": 2 for n in range(10)},
        "assumptions": assumptions(),
        "replay": "Run `arci verdict` with the registered rule and both arms' scored "
        "snapshots in round order. Exclude discovery.",
    }
    assert (data["block_above"], data["pass_below"], data["stake_64ths"]) == (
        rule.block_above,
        rule.pass_below,
        rule.stake_64ths,
    )
    # Every round end of the sealed record, with its four limits as grid indices.
    assert history == [
        {
            "round": look.round,
            "pairs": 50 * look.round,
            "losses": look.losses,
            "ties": look.ties,
            "gains": look.gains,
            "errored_pairs": look.errored_pairs,
            "lo_now": look.lo_now,
            "hi_now": look.hi_now,
            "lo": look.lo,
            "hi": look.hi,
            "lower_points_now": points(look.lo_now),
            "upper_points_now": points(look.hi_now),
            "lower_points": points(look.lo),
            "upper_points": points(look.hi),
            "verdict": look.verdict.value,
        }
        for look in last.history
    ]
    # The same limits in percentage points, as strings, next to the grid indices.
    assert [
        (h["lower_points_now"], h["upper_points_now"], h["lower_points"], h["upper_points"])
        for h in history
    ] == [("-2.5", "38.5", "-2.5", "38.5"), ("6.5", "32.5", "6.5", "32.5")]
    assert [(h["lo"], h["hi"], h["verdict"]) for h in history] == [
        (-5, 77, "INCONCLUSIVE"),
        (13, 65, "BLOCK"),
    ]


def test_block_report_markdown_shows_the_interval_for_each_round(
    campaigns: Campaigns, tmp_path: Path, capsys: Capture
) -> None:
    root = campaigns("lose10")
    _, _, text = written(root, tmp_path)
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 1
    assert capsys.readouterr().out == text
    lines = text.splitlines()
    assert lines[:5] == [
        "## VERDICT: BLOCK (exit 1)",
        "",
        scope_line(50),
        "",
        "Mean loss is above the registered block margin of 2.0 points: the lower limit reached "
        "6.5 points.",
    ]
    assert "| 100 | 80 | 100 | 2 / 5 | crossing |" in lines
    at = lines.index(
        "95% interval for the mean pass-rate loss (old minus new): 6.5 to 32.5 points."
    )
    assert lines[at + 1] == rule_line(rule_of(root))
    assert "experimental" not in lines[at + 1].lower()
    table = lines.index("### Evidence by round") + 2
    assert lines[table : table + 4] == [
        "| Round | Pairs | Losses | Ties | Gains | Errored | Lower limit | Upper limit "
        "| Lower, this round | Upper, this round | Verdict |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        "| 1 | 50 | 10 | 40 | 0 | 0 | -2.5 | 38.5 | -2.5 | 38.5 | INCONCLUSIVE |",
        "| 2 | 100 | 20 | 80 | 0 | 0 | 6.5 | 32.5 | 6.5 | 32.5 | BLOCK |",
    ]
    assert "- task-0 (2 losses)" in lines
    assert assumptions() in text
    # Nothing of rules 1 and 2 that has no meaning here.
    for absent in ("Main margin", "wealth", "Wealth", "Crossing", "Critical"):
        assert absent not in text


def test_pass_report_lists_every_round_end(campaigns: Campaigns, tmp_path: Path) -> None:
    root = campaigns("pass")
    code, data, text = written(root, tmp_path)
    assert code == 0
    assert (data["verdict"], data["rounds"], data["stop_reason"]) == ("PASS", 4, "crossing")
    assert data["interval"] == "-5.0 to 5.0 points"
    assert data["explanation"] == (
        "Mean loss is below the registered pass margin of 5.0 points: the upper limit reached "
        "5.0 points."
    )
    assert [h["verdict"] for h in data["history"]] == [*["INCONCLUSIVE"] * 3, "PASS"]
    assert [(h["lo"], h["hi"]) for h in data["history"]][-1] == (-10, 10)
    for look in looks(root)[-1].history:
        assert (
            f"| {look.round} | {50 * look.round} | 0 | {50 * look.round} | 0 | 0 | "
            f"{points(look.lo)} | {points(look.hi)} | {points(look.lo_now)} | "
            f"{points(look.hi_now)} | {look.verdict} |"
        ) in text.splitlines()


def test_inconclusive_at_the_cap(campaigns: Campaigns, tmp_path: Path) -> None:
    code, data, text = written(campaigns("lose2"), tmp_path)
    assert code == 2
    assert (data["verdict"], data["rounds"], data["cap"], data["stop_reason"]) == (
        "INCONCLUSIVE",
        5,
        5,
        "cap",
    )
    assert data["interval"] == "-1.0 to 9.0 points"
    assert data["explanation"] == (
        "No decision: the lower limit has not reached 2.0 points and the upper limit has not "
        "reached 5.0 points."
    )
    assert len(data["history"]) == 5 and "| 250 | 240 | 250 | 5 / 5 | cap |" in text


def test_error_report_names_the_errored_pairs(campaigns: Campaigns, tmp_path: Path) -> None:
    code, data, text = written(campaigns("errors10"), tmp_path)
    assert code == 3
    assert (data["verdict"], data["exit_code"], data["stop_reason"]) == ("ERROR", 3, "error")
    assert data["explanation"] == (
        "At round 1, 10 errored pairs exceeded the registered tolerance of 3."
    )
    assert [(h["errored_pairs"], h["verdict"]) for h in data["history"]] == [(10, "ERROR")]
    assert "## VERDICT: ERROR (exit 3)" in text and "| 1 | 50 | 0 | 40 | 0 | 10 |" in text


def test_errored_pairs_within_the_limit_are_reported_and_flagged(
    campaigns: Campaigns, tmp_path: Path
) -> None:
    code, data, text = written(campaigns("errors3"), tmp_path)
    assert code == 2
    # Three errored pairs in round 1 only. The counts in the report are cumulative.
    assert [h["errored_pairs"] for h in data["history"]] == [3] * 5
    assert [h["losses"] + h["ties"] + h["gains"] + h["errored_pairs"] for h in data["history"]] == [
        50 * n for n in range(1, 6)
    ]
    assert data["flags"] == [
        "Round 1 had 3 errored pairs, more than three times the campaign median. If these "
        "errors reflect dependence across rounds, the campaign's error bound does not apply."
    ]
    assert data["flags"][0] in text.splitlines()


def test_budget_stop_report(campaigns: Campaigns, tmp_path: Path) -> None:
    code, data, text = written(campaigns("budget"), tmp_path)
    assert code == 2
    assert (data["verdict"], data["rounds"], data["cap"]) == ("INCONCLUSIVE", 1, 5)
    assert data["stop_reason"] == "stopped by budget (launches)"
    assert data["budget"]["caps"] == {"max_launches": "3"}
    assert len(data["history"]) == 1 and "Exhausted: launches." in text


def test_budget_stop_before_any_round(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "5", "--max-launches", "1") == 2
    code, data, text = written(root, tmp_path)
    assert code == 2
    assert (data["schema"], data["rounds"], data["pairs"]) == ("arci-change-report/2", 0, 0)
    assert data["history"] == [] and data["interval"] is None
    assert data["explanation"] == "Stopped by budget before any evaluated round."
    assert data["stop_reason"] == "stopped by budget before any evaluated round (launches)"
    assert data["replay"].startswith("From the campaign directory, run `arci change-report .`")
    # The rule is still named, without an interval.
    assert rule_line(rule_of(root)) in text.splitlines() and "95% interval" not in text


def test_failed_launch_report(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "exit7", "--max-rounds", "5") == 3
    code, data, _ = written(root, tmp_path)
    assert code == 3
    assert (data["schema"], data["verdict"], data["rounds"]) == ("arci-change-report/2", "ERROR", 1)
    assert data["explanation"].startswith("Round 2 ") and "unexpected exit 7" in data["explanation"]
    assert len(data["history"]) == 1 and data["stop_reason"] == "error"


def test_redaction_and_a_moved_campaign(campaigns: Campaigns, tmp_path: Path) -> None:
    moved = tmp_path / "elsewhere" / "artifact"
    moved.parent.mkdir()
    shutil.copytree(campaigns("lose10"), moved)
    code, data, text = written(moved, tmp_path, "--redact-task-ids")
    assert code == 1
    assert len(data["losses"]) == 10 and all(
        key.startswith("task-0") and len(key) == 8 for key in data["losses"]
    )
    assert "task-9 " not in text and "(2 losses)" in text


ABSENT = object()


@pytest.mark.parametrize(
    "key,value",
    [
        ("rule", ABSENT),
        ("rule", "v2"),
        ("block_above", ABSENT),
        ("block_above", "1/100"),
        ("block_above", 0.02),
        ("pass_below", ABSENT),
        ("pass_below", "1/10"),
        ("stake_64ths", ABSENT),
        ("stake_64ths", 23),
        ("stake_64ths", "24"),
        ("stake_64ths", 24.0),
        ("margin", "1/20"),
        ("margin", None),
        ("max_rounds", 4),
        ("tasks", ["task-0"]),
        ("rule_sha256", "0" * 64),
    ],
)
def test_each_plan_key_is_checked_against_the_rule(
    campaigns: Campaigns, tmp_path: Path, key: str, value: object
) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    plan = json.loads((root / "plan.json").read_text())
    if value is ABSENT:
        del plan[key]
    else:
        plan[key] = value
    (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    reseal(root)
    with pytest.raises(ValueError, match=MISMATCH):
        build_report(root)
    assert main(["change-report", str(root)]) == 3


def test_reseal_alone_keeps_the_report(campaigns: Campaigns, tmp_path: Path) -> None:
    """The control for the test above: the helper itself does not break a campaign."""
    root = copy(campaigns("lose10"), tmp_path)
    reseal(root)
    assert report_of(root) == report_of(campaigns("lose10"))


def test_a_stake_of_one_is_not_the_boolean_true(tmp_path: Path) -> None:
    # 50 tasks and 1000 planned rounds give the stake 1/64, and True == 1 in Python.
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "1000", "--max-launches", "3") == 2
    assert rule_of(root).stake_64ths == 1
    assert report_of(root).stake_64ths == 1
    plan = json.loads((root / "plan.json").read_text())
    plan["stake_64ths"] = True
    (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    reseal(root)
    with pytest.raises(ValueError, match=MISMATCH):
        build_report(root)


def rewrite_rule(root: Path, **changes: object) -> None:
    raw = yaml.safe_load((root / "rule.yaml").read_text())
    (root / "rule.yaml").write_text(yaml.safe_dump({**raw, **changes}, sort_keys=False))


def test_a_changed_rule_is_refused(campaigns: Campaigns, tmp_path: Path) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    # A valid rule with other margins: its digest no longer matches the registration.
    rewrite_rule(root, pass_below="3/50")
    reseal(root)
    with pytest.raises(ValueError, match=MISMATCH):
        build_report(root)


def test_a_consistently_changed_rule_fails_the_replay(campaigns: Campaigns, tmp_path: Path) -> None:
    # Rule, digest and plan all changed together: the sealed decisions name the old rule.
    root = copy(campaigns("lose10"), tmp_path)
    rewrite_rule(root, pass_below="3/50")
    rule = rule_of(root)
    (root / "rule.sha256").write_text(rule.digest() + "\n")
    plan = json.loads((root / "plan.json").read_text())
    plan.update(pass_below="3/50", rule_sha256=rule.digest())
    (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    reseal(root)
    with pytest.raises(ValueError):
        build_report(root)
    assert main(["change-report", str(root)]) == 3


@pytest.mark.parametrize(
    "changes",
    [
        {"stake_64ths": 23},
        {"max_errored_pairs": 4},
        {"margin": "1/10"},
        {"stakes": ["1/4", "1/2"]},
        {"fixed_before_runs": False},
        {"schema_version": "arci-change/2"},
        {"schema_version": "arci-outcomes/1"},
    ],
)
def test_an_invalid_or_relabelled_rule_file_is_refused(
    campaigns: Campaigns, tmp_path: Path, changes: dict[str, object], capsys: Capture
) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    rewrite_rule(root, **changes)
    reseal(root)
    assert main(["change-report", str(root)]) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ("change-report: verification failed or report destination is invalid\n")


@pytest.mark.parametrize("fault", ["history", "limit", "verdict", "extra-round", "rule-2"])
def test_a_forged_decision_is_refused(campaigns: Campaigns, tmp_path: Path, fault: str) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    path = root / "round-002/decision.json"
    raw = json.loads(path.read_text())
    if fault == "history":
        raw["history"][0].update(losses=9, ties=41)
    elif fault == "limit":
        raw["history"][1].update(lo=14)
    elif fault == "verdict":
        raw.update(verdict="INCONCLUSIVE", exit_code=2)
        raw["history"][1].update(verdict="INCONCLUSIVE")
    elif fault == "extra-round":
        # A round after the decision: copy round 2 as round 3.
        shutil.copytree(root / "round-002", root / "round-003")
    else:
        raw["schema_version"] = "arci-change-decision/2"
    if fault == "rule-2":
        path.write_text(json.dumps(raw))
    elif fault != "extra-round":
        raw.pop("record_sha256")
        forged = IntervalDecision.create(**raw)
        assert forged.validate_seal()
        path.write_text(forged.model_dump_json(indent=2) + "\n")
    reseal(root)
    with pytest.raises(ValueError):
        build_report(root)
    assert main(["change-report", str(root)]) == 3


def test_a_campaign_without_manifest_is_refused(campaigns: Campaigns, tmp_path: Path) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    (root / "manifest.json").unlink()
    assert main(["change-report", str(root)]) == 3
    # Also when everything that points at the manifest is gone: this rule has no version 1.
    (root / "provenance.json").unlink()
    transcript = root / "verdict.txt"
    transcript.write_text("".join(transcript.read_text().splitlines(keepends=True)[:-1]))
    with pytest.raises(ValueError, match="incomplete version-2 campaign"):
        build_report(root)


def handmade(**changes: Any) -> IntervalReport:
    rule = build_rule("suite", [f"t{n}" for n in range(50)], 5)
    base = IntervalReport(
        schema="arci-change-report/2",
        verdict="INCONCLUSIVE",
        exit_code=2,
        explanation="x",
        margin=None,
        rule="interval",
        block_above=rule.block_above,
        pass_below=rule.pass_below,
        grid=200,
        stake_64ths=rule.stake_64ths,
        tasks=50,
        interval=None,
        limits_crossed=False,
        baseline_passes=0,
        candidate_passes=0,
        pairs=0,
        rounds=0,
        cap=5,
        stop_reason="cap",
        budget=None,
        cost_fields={},
        threshold="40",
        block_threshold="40",
        cluster="none",
        floor=None,
        critical_margin=None,
        critical_losses={},
        flags=[],
        history=[],
        losses={},
        assumptions=assumptions(),
        coverage="c",
        provenance={},
        replay="r",
    )
    return dataclasses.replace(base, **changes)


def test_markdown_of_one_sided_limits_and_other_margins() -> None:
    rows = [
        IntervalRound(
            1, 50, 0, 50, 0, 0, -200, 200, -200, 200, None, None, None, None, "INCONCLUSIVE"
        ),
        IntervalRound(
            2, 100, 9, 91, 0, 0, 3, 200, 3, 200, "1.5", None, "1.5", None, "INCONCLUSIVE"
        ),
        IntervalRound(
            3, 150, 9, 141, 0, 0, -200, 21, 3, 21, None, "10.5", "1.5", "10.5", "INCONCLUSIVE"
        ),
    ]
    text = markdown(
        handmade(
            history=rows,
            interval="1.5 to 10.5 points",
            block_above="0",
            pass_below="1/8",
            flags=["A flag."],
        )
    )
    lines = text.splitlines()
    assert (
        "| 1 | 50 | 0 | 50 | 0 | 0 | none yet | none yet | none yet | none yet | INCONCLUSIVE |"
        in (lines)
    )
    assert "| 2 | 100 | 9 | 91 | 0 | 0 | 1.5 | none yet | 1.5 | none yet | INCONCLUSIVE |" in lines
    assert "| 3 | 150 | 9 | 141 | 0 | 0 | 1.5 | 10.5 | none yet | 10.5 | INCONCLUSIVE |" in lines
    assert (
        "Interval rule (arci-change/3): block above 0.0 points, pass below 12.5 "
        "points, stake 24/64, 50 tasks, 5 planned rounds."
    ) in lines
    assert "A flag." in lines and "None." in lines


def test_crossed_limits_are_flagged(
    campaigns: Campaigns, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Limits that crossed in the sealed record reach the report as a flag."""
    from arci import change_interval, change_report, outcomes

    root = campaigns("lose2")
    honest = change_interval.IntervalState.advance

    def crossing(
        self: change_interval.IntervalState, losses: int, ties: int, gains: int, errored: int
    ) -> change_interval.IntervalLook:
        look = honest(self, losses, ties, gains, errored)
        # Round 5 of this campaign ends with the limits -1.0 and 9.0 points. Make the
        # running limits differ from those of the round end, and cross.
        if look.round != 5:
            return look
        return look.model_copy(update={"lo": look.hi, "hi_now": look.hi + 2})

    # The campaign is replayed, so a record with crossed limits needs the same kernel on
    # both sides: write the sealed decisions again under the altered kernel.
    monkeypatch.setattr(change_interval.IntervalState, "advance", crossing)
    copy_root = copy(root, tmp_path)
    rule = rule_of(copy_root)
    previous: Path | None = None
    for number in range(1, 6):
        path = copy_root / f"round-{number:03d}/decision.json"
        decision = outcomes.decide_interval(
            rule,
            [root / f"round-{n:03d}/baseline.snapshot.csv" for n in range(1, number + 1)],
            [root / f"round-{n:03d}/candidate.snapshot.csv" for n in range(1, number + 1)],
            fmt="csv",
            previous=previous,
        )
        path.write_text(decision.model_dump_json(indent=2) + "\n")
        previous = path
    reseal(copy_root)
    # The records name the snapshots of the first campaign; the copy holds the same bytes.
    report = change_report.build_report(copy_root)
    assert isinstance(report, IntervalReport)
    assert report.limits_crossed
    last = report.history[-1]
    assert (last.lo_now, last.hi_now, last.lo, last.hi) == (-2, 20, 18, 18)
    assert "| 5 | 250 | 10 | 240 | 0 | 0 | 9.0 | 9.0 | -1.0 | 10.0 | INCONCLUSIVE |" in (
        markdown(report).splitlines()
    )
    assert report.flags == [
        "The two limits have crossed (lower 9.0, upper 9.0 points). The conditions for "
        "the bound probably do not hold."
    ]
    assert report.flags[0] in markdown(report).splitlines()


def test_version_1_model_is_unchanged(tmp_path: Path) -> None:
    """arci-change-report/1 keeps its fields, and a campaign without --rule keeps its schema."""
    assert [f.name for f in dataclasses.fields(Report)] == [
        "schema",
        "verdict",
        "exit_code",
        "explanation",
        "margin",
        "baseline_passes",
        "candidate_passes",
        "pairs",
        "rounds",
        "cap",
        "stop_reason",
        "budget",
        "cost_fields",
        "threshold",
        "block_threshold",
        "cluster",
        "floor",
        "critical_margin",
        "critical_losses",
        "flags",
        "history",
        "losses",
        "assumptions",
        "coverage",
        "provenance",
        "replay",
    ]
    assert [f.name for f in dataclasses.fields(Round)] == [
        "round",
        "pairs",
        "losses",
        "gains",
        "pass_wealth",
        "block_wealth",
        "crossed",
        "verdict",
        "components",
        "critical_block",
    ]
    from tests.unit.change.test_interval_campaign import arguments

    for name, extra in (("v1", ()), ("v2", ("--cluster", "none"))):
        root = tmp_path / name / "campaign"
        assert main(arguments(root, "pass", "--max-rounds", "5", *extra)) == 0
        report = build_report(root)
        assert type(report) is Report
        assert (report.schema, report.margin) == ("arci-change-report/1", "1/10")
        out = tmp_path / f"{name}.json"
        assert main(["change-report", str(root), "--json", str(out)]) == 0
        data = json.loads(out.read_text())
        assert list(data) == [f.name for f in dataclasses.fields(Report)]
        assert not {"rule", "block_above", "pass_below", "stake_64ths"} & set(data)


def test_discovery_snapshot_must_hold_the_registered_tasks(
    campaigns: Campaigns, tmp_path: Path
) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    path = root / "discovery/baseline.snapshot.csv"
    lines = path.read_text().splitlines(keepends=True)
    path.write_text("".join(lines[:-1]))
    reseal(root)
    with pytest.raises(ValueError, match="discovery snapshot differs"):
        build_report(root)


# --- other readers of a rule file, a decision or a campaign (audit of record 0030) -----


def test_staged_evidence_gives_the_same_report(campaigns: Campaigns, tmp_path: Path) -> None:
    """The Action uploads staged evidence. Staging does not depend on the rule."""
    from arci.change_manifest import stage_evidence

    root = campaigns("lose10")
    staged = tmp_path / "evidence"
    stage_evidence(root, staged, include_launch_output=False)
    assert not (staged / "round-001/baseline.stdout").exists()
    assert report_of(staged) == report_of(root)


def test_a_plan_only_campaign_has_no_report(tmp_path: Path, capsys: Capture) -> None:
    # As for rule 2: a registered plan has an inventory and no evaluated verdict.
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "5", "--plan-only") == 0
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 3
    assert capsys.readouterr().out == ""


def test_a_campaign_refused_by_the_plan_check_has_no_report(
    tmp_path: Path, capsys: Capture
) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "2") == 3
    assert not (root / "rule.yaml").exists() and not (root / "plan.json").exists()
    assert "the smallest --max-rounds that can is 3" in (root / "verdict.txt").read_text()
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 3
    assert capsys.readouterr().out == ""


def test_check_attacks_refuses_an_interval_rule(
    campaigns: Campaigns, tmp_path: Path, capsys: Capture
) -> None:
    root = campaigns("lose10")
    runs = str(root / "round-001/candidate.snapshot.csv")
    out = tmp_path / "attacks"
    assert main(["check-attacks", str(root / "rule.yaml"), "--runs", runs, "--out", str(out)]) == 3
    captured = capsys.readouterr()
    assert "check-attacks needs an arci-outcomes/1 rule" in captured.out + captured.err
    # The sealed record of the refusal is the ERROR record of rule 1, with no rule.
    record = json.loads((out / "decision.json").read_text())
    assert (record["verdict"], record["exit_code"], record["rule"]) == ("ERROR", 3, None)
    assert record["schema_version"] == "arci-outcomes/1" and record["history"] == []


def test_the_version_1_loader_refuses_an_interval_rule(campaigns: Campaigns) -> None:
    from arci.importers import OutcomeError
    from arci.outcomes import decide_outcomes, load_rule

    root = campaigns("lose10")
    with pytest.raises(OutcomeError, match="not a valid arci-outcomes/1 rule"):
        load_rule(root / "rule.yaml")
    # decide_outcomes loads through it, and gives the sealed ERROR record of rule 1.
    decision = decide_outcomes(
        root / "rule.yaml",
        [root / "round-001/baseline.snapshot.csv"],
        [root / "round-001/candidate.snapshot.csv"],
    )
    assert (decision.verdict.value, decision.exit_code, decision.rule) == ("ERROR", 3, None)
    assert decision.schema_version == "arci-outcomes/1"


@pytest.mark.parametrize("extra", [(), ("--cluster", "none")])
def test_rules_1_and_2_refuse_an_interval_decision_as_predecessor(
    campaigns: Campaigns, tmp_path: Path, extra: tuple[str, ...]
) -> None:
    from tests.unit.change.test_interval_campaign import arguments

    root = tmp_path / "campaign"
    assert main(arguments(root, "lose2", "--max-rounds", "5", *extra)) in (0, 1, 2)

    def replay(k: int, *options: str) -> int:
        return main(
            [
                "verdict",
                str(root / "rule.yaml"),
                "--baseline",
                *(str(root / f"round-{i:03d}/baseline.snapshot.csv") for i in range(1, k + 1)),
                "--candidate",
                *(str(root / f"round-{i:03d}/candidate.snapshot.csv") for i in range(1, k + 1)),
                "--json",
                str(tmp_path / "out.json"),
                *options,
            ]
        )

    # The interval campaign ran the same commands, so its first round holds the same
    # outcomes. Only the kind of record differs.
    own = root / "round-001/decision.json"
    other = campaigns("lose2") / "round-001/decision.json"
    assert json.loads(other.read_text())["schema_version"] == "arci-change-decision/3"
    assert replay(2, "--previous", str(own)) != 3
    assert replay(2, "--previous", str(other)) == 3
    record = json.loads((tmp_path / "out.json").read_text())
    assert record["verdict"] == "ERROR" and record["schema_version"] != "arci-change-decision/3"


# --- wording of the refusal of an invalid arci-change/3 rule file ------------------


def test_one_planned_round_is_singular_in_the_report() -> None:
    lines = markdown(handmade(cap=1, tasks=150, stake_64ths=31)).splitlines()
    rule = build_rule("suite", [f"t{n}" for n in range(150)], 1)
    assert rule_line(rule) in lines
    assert rule_line(rule).endswith("stake 31/64, 150 tasks, 1 planned round.")


@pytest.mark.parametrize(
    "block_above,pass_below,cap,tasks",
    [("1/50", "1/20", 5, 50), ("0", "1/8", 1, 150), ("1/200", "199/200", 2, 7)],
)
def test_report_and_transcript_share_the_rule_sentence(
    block_above: str, pass_below: str, cap: int, tasks: int
) -> None:
    rule = build_rule(
        "suite",
        [f"t{n}" for n in range(tasks)],
        cap,
        block_above=block_above,
        pass_below=pass_below,
    )
    report = handmade(
        block_above=rule.block_above,
        pass_below=rule.pass_below,
        stake_64ths=rule.stake_64ths,
        tasks=tasks,
        cap=cap,
    )
    assert rule_line(rule) in markdown(report).splitlines()


def test_the_report_has_null_points_where_there_is_no_limit_yet(tmp_path: Path) -> None:
    # One tied pair at the stake 8/64 crosses nothing at the first round end.
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "2000", "--max-launches", "3", n=1) == 2
    _, data, text = written(root, tmp_path)
    (row,) = data["history"]
    assert (row["lo"], row["hi"], row["lo_now"], row["hi_now"]) == (-200, 200, -200, 200)
    assert [
        row[name]
        for name in ("lower_points_now", "upper_points_now", "lower_points", "upper_points")
    ] == [None] * 4
    assert list(row) == [
        "round",
        "pairs",
        "losses",
        "ties",
        "gains",
        "errored_pairs",
        "lo_now",
        "hi_now",
        "lo",
        "hi",
        "lower_points_now",
        "upper_points_now",
        "lower_points",
        "upper_points",
        "verdict",
    ]
    assert "| 1 | 1 | 0 | 1 | 0 | 0 | none yet | none yet | none yet | none yet |" in text


def test_report_points_follow_the_grid_indices(campaigns: Campaigns) -> None:
    for mode in ("lose10", "pass", "lose2"):
        for row in report_of(campaigns(mode)).history:
            for index, shown in (
                (row.lo_now, row.lower_points_now),
                (row.hi_now, row.upper_points_now),
                (row.lo, row.lower_points),
                (row.hi, row.upper_points),
            ):
                assert shown == (None if abs(index) == 200 else points(index))
                assert shown is None or float(shown) * 2 == index


V3_REFUSAL = "the rule file is not a valid arci-change/3 rule: "
INVALID_V3 = [
    ({"foo": 1}, "unknown rule fields: foo"),
    ({"stake_64ths": 23}, "stake_64ths must be 24 for 50 tasks and 5 rounds"),
    ({"block_above": "1/20"}, "block_above must be below pass_below"),
    ({"grid": 100}, "grid: Input should be 200"),
]


def snapshots(root: Path) -> list[str]:
    return [
        "--baseline",
        str(root / "round-001/baseline.snapshot.csv"),
        "--candidate",
        str(root / "round-001/candidate.snapshot.csv"),
    ]


@pytest.mark.parametrize("changes,reason", INVALID_V3)
def test_verdict_names_the_schema_an_invalid_interval_rule_declared(
    campaigns: Campaigns, tmp_path: Path, capsys: Capture, changes: dict[str, object], reason: str
) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    rewrite_rule(root, **changes)
    out = tmp_path / "out.json"
    assert main(["verdict", str(root / "rule.yaml"), *snapshots(root), "--json", str(out)]) == 3
    captured = capsys.readouterr()
    assert captured.err == f"error: {V3_REFUSAL}{reason}\n"
    assert "arci-outcomes/1" not in captured.out + captured.err
    record = json.loads(out.read_text())
    assert record["schema_version"] == "arci-change-decision/3" and record["rule"] is None
    assert (record["verdict"], record["exit_code"]) == ("ERROR", 3)
    assert record["reasons"] == [V3_REFUSAL + reason]
    assert IntervalDecision.model_validate(record).validate_seal()


@pytest.mark.parametrize("changes,reason", INVALID_V3)
def test_the_loader_names_the_schema_an_invalid_interval_rule_declared(
    campaigns: Campaigns, tmp_path: Path, changes: dict[str, object], reason: str
) -> None:
    from arci.change_interval import InvalidIntervalRule, invalid_rule_text

    root = copy(campaigns("lose10"), tmp_path)
    rewrite_rule(root, **changes)
    with pytest.raises(InvalidIntervalRule) as refused:
        load_registered_rule(root / "rule.yaml")
    assert refused.value.reason == V3_REFUSAL + reason == invalid_rule_text(reason)


def test_a_rule_that_fails_the_plan_check_names_the_interval_schema(tmp_path: Path) -> None:
    from arci.change_interval import InvalidIntervalRule

    # Valid fields, but two rounds of 50 tasks cannot reach PASS: check-change never wrote it.
    rule = build_rule("suite", [f"t{n}" for n in range(50)], 2)
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(rule.rule_fields(), sort_keys=False))
    with pytest.raises(InvalidIntervalRule) as refused:
        load_registered_rule(path)
    assert refused.value.reason.startswith(
        V3_REFUSAL + "--max-rounds 2 cannot establish PASS below 5.0 points"
    )


def test_check_attacks_names_the_schema_an_invalid_interval_rule_declared(
    campaigns: Campaigns, tmp_path: Path, capsys: Capture
) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    rewrite_rule(root, foo=1)
    runs = str(root / "round-001/candidate.snapshot.csv")
    out = tmp_path / "attacks"
    assert main(["check-attacks", str(root / "rule.yaml"), "--runs", runs, "--out", str(out)]) == 3
    captured = capsys.readouterr()
    reason = V3_REFUSAL + "unknown rule fields: foo"
    assert reason in captured.out + captured.err
    assert "arci-outcomes/1 rule" not in captured.out + captured.err
    # check-attacks writes the ERROR record of rule 1, whatever the file declared.
    record = json.loads((out / "decision.json").read_text())
    assert (record["verdict"], record["exit_code"], record["rule"]) == ("ERROR", 3, None)
    assert record["schema_version"] == "arci-outcomes/1" and record["reasons"] == [reason]


@pytest.mark.parametrize(
    ("changes", "where"),
    [
        ({"foo": 1}, "rule.<extra field>: unknown rule field"),
        ({"stake_64ths": 23}, "rule.stake_64ths: invalid campaign rule"),
        ({"max_rounds": 6}, "rule.stake_64ths: invalid campaign rule"),
    ],
)
def test_pilot_projection_refuses_an_invalid_interval_rule(
    campaigns: Campaigns,
    tmp_path: Path,
    capsys: Capture,
    changes: dict[str, object],
    where: str,
) -> None:
    root = copy(campaigns("lose10"), tmp_path)
    rewrite_rule(root, **changes)
    capsys.readouterr()
    assert main(["plan", "change", "--pilot", str(root), "--max-rounds", "5"]) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    # plan change prints schema-owned names only, and never the reason of the loader.
    assert captured.err == f"error: {where}\n"


@pytest.mark.parametrize("extra", [(), ("--cluster", "none")])
def test_rules_1_and_2_keep_the_wording_of_their_refusal(
    tmp_path: Path, capsys: Capture, extra: tuple[str, ...]
) -> None:
    from tests.unit.change.test_interval_campaign import arguments

    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", *extra, "--plan-only", n=20)) == 0
    declared = yaml.safe_load((root / "rule.yaml").read_text())["schema_version"]
    assert declared == ("arci-change/2" if extra else "arci-outcomes/1")
    rewrite_rule(root, foo=1)
    rows = tmp_path / "rows.csv"
    rows.write_text("task_id,outcome\n")
    capsys.readouterr()
    out = tmp_path / "out.json"
    code = main(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            str(rows),
            "--candidate",
            str(rows),
            "--json",
            str(out),
        ]
    )
    assert code == 3
    refusal = "the rule file is not a valid arci-outcomes/1 rule: unknown rule fields: foo"
    assert capsys.readouterr().err == f"error: {refusal}\n"
    record = json.loads(out.read_text())
    assert record["reasons"] == [refusal]
    assert record["schema_version"] == ("arci-change-decision/2" if extra else "arci-outcomes/1")
    assert main(["plan", "change", "--pilot", str(root), "--max-rounds", "5"]) == 3
    assert capsys.readouterr().err == "error: rule.<extra field>: unknown rule field\n"
