"""Centered campaigns use stable task IDs from planning through replay."""

import json
import os
from contextlib import nullcontext
from fractions import Fraction
from pathlib import Path
from random import Random

import pytest
import yaml

from arci.change_report import TunedReport, build_report, markdown
from arci.change_tuned import (
    CENTERED_DECISION_SCHEMA,
    CENTERED_SCHEMA,
    CENTERED_WARNING,
    TunedDecision,
    TunedRule,
    TunedState,
    build_rule,
)
from arci.cli import main
from arci.outcomes import InvalidCenteredRule, decide_tuned, load_registered_rule
from arci.plan_change_tuned import CenteredRounds
from arci.schema import Verdict
from tests.unit.change.test_interval_campaign import arguments, calls, replay
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Round, write

TASKS = tuple(f"t{i:03d}" for i in range(100))
OPTIONS = ("--rule", "centered", "--margin", ".02", "--max-rounds", "20")
PLAN = ["plan", "change", "--tasks", "100", "--differ", ".02", "--simulations", "16"]


def test_replay_depends_on_task_identity_and_ignores_row_order(tmp_path: Path) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered=True)
    first: Round = dict.fromkeys(TASKS, TIE)
    moved: Round = dict.fromkeys(TASKS, TIE)
    for i in range(4):
        first[TASKS[i]], first[TASKS[i + 4]] = LOSS, GAIN
        moved[TASKS[-1 - i]], moved[TASKS[-5 - i]] = LOSS, GAIN
    old, new = write(tmp_path, [first, first])
    stable = decide_tuned(rule, old, new)
    old, new = write(tmp_path, [first, moved])
    changed = decide_tuned(rule, old, new)
    before, after = stable.history[-1], changed.history[-1]
    assert (before.losses, before.gains) == (after.losses, after.gains) == (8, 8)
    assert before.pass_wealth != after.pass_wealth
    for path in (old[0], new[1]):
        header, *rows = path.read_text().splitlines()
        path.write_text("\n".join([header, *reversed(rows)]) + "\n")
    shuffled = decide_tuned(rule, old, new)
    assert shuffled.round_digests == changed.round_digests
    assert shuffled.history == changed.history


def test_missing_and_errored_arms_match_the_exact_kernel(tmp_path: Path) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered=True)
    partial: Round = dict.fromkeys(TASKS, TIE)
    partial[TASKS[0]] = ("pass", None)
    partial[TASKS[1]] = ("error", "pass")
    partial[TASKS[2]] = (None, "error")
    old, new = write(tmp_path, [partial, partial])
    state = TunedState(rule)
    pairs: list[tuple[int | None, int | None]] = [
        (1, None),
        (None, 1),
        (None, None),
        *([(1, 1)] * 97),
    ]
    expected = (state.advance_pairs(pairs), state.advance_pairs(pairs))
    decision = decide_tuned(rule, old, new)
    assert decision.history == expected
    assert decision.history[-1].errored_arms == 8
    assert decision.history[-1].errored_pairs == 6
    for task in TASKS[:6]:
        partial[task] = (None, None)
    old, new = write(tmp_path, [partial])
    assert decide_tuned(rule, old, new).verdict is Verdict.ERROR


def test_replay_rejects_a_sparse_predecessor(tmp_path: Path) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered=True)
    sparse = build_rule("suite", TASKS, 20, margin=".02", sparse=True)
    old, new = write(tmp_path, [dict.fromkeys(TASKS, TIE), dict.fromkeys(TASKS, LOSS)])
    previous = tmp_path / "previous.json"
    prefix = decide_tuned(rule, old[:1], new[:1])
    previous.write_text(prefix.model_dump_json())
    result = decide_tuned(rule, old, new, previous=previous)
    assert result.previous_sha256 == prefix.record_sha256 and result.verdict is Verdict.BLOCK
    previous.write_text(decide_tuned(sparse, old[:1], new[:1]).model_dump_json())
    refused = decide_tuned(rule, old, new, previous=previous)
    assert refused.verdict is Verdict.ERROR and "invalid v7 predecessor" in refused.reasons[0]


def test_verdict_preserves_v7_on_invalid_policy(tmp_path: Path) -> None:
    rule = build_rule("suite", list(map(str, range(200))), 20, margin=".03", centered=True)
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    assert load_registered_rule(path) == rule
    old, new = write(tmp_path, [dict.fromkeys(rule.tasks, LOSS)])
    args = ["verdict", str(path), "--baseline", str(old[0]), "--candidate", str(new[0]), "--json"]
    output = tmp_path / "block.json"
    assert main([*args, str(output)]) == 1
    decision = TunedDecision.model_validate_json(output.read_bytes())
    assert decision.validate_seal() and decision.schema_version == CENTERED_DECISION_SCHEMA
    assert decision.rule == rule and decision.verdict is Verdict.BLOCK
    other = build_rule("suite", rule.tasks, 20, margin=".03", sparse=True)
    path.write_text(yaml.safe_dump(rule.rule_fields() | {"stake": other.stake}))
    with pytest.raises(InvalidCenteredRule, match=CENTERED_SCHEMA):
        load_registered_rule(path)
    output = tmp_path / "invalid.json"
    assert main([*args, str(output)]) == 3
    decision = TunedDecision.model_validate_json(output.read_bytes())
    assert decision.validate_seal() and decision.schema_version == CENTERED_DECISION_SCHEMA
    assert decision.verdict is Verdict.ERROR and not decision.inputs


@pytest.mark.parametrize(
    "opts",
    [
        ("--max-rounds", "20"),
        ("--margin", ".02"),
        ("--max-rounds", "19", "--margin", ".02"),
        ("--max-rounds", "20", "--margin", ".025"),
        (*OPTIONS[2:], "--cluster", "round"),
        (*OPTIONS[2:], "--floor", ".75"),
    ],
)
def test_bad_design_refused_before_discovery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    opts: tuple[str, ...],
    capsys: pytest.CaptureFixture[str],
) -> None:
    if os.name != "posix":
        monkeypatch.setattr("arci.change._Cancellation.listen_v2", nullcontext)
    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", "--rule", "centered", *opts, n=100)) == 3
    assert "--rule centered" in capsys.readouterr().out
    assert not calls(root) and not root.exists()


def test_planner_repeats_the_same_swaps_and_masks_arms() -> None:
    law = (Fraction(1, 25), Fraction(23, 25), Fraction(1, 25))
    sampler = CenteredRounds(100, law, Fraction(0), 4)
    rng = Random(25)
    for _ in range(4):
        pairs = sampler.draw(rng)
        assert len(pairs) == 100
        assert pairs[:8] == [(1, 0)] * 4 + [(0, 1)] * 4
        assert all(old == new for old, new in pairs[8:])
    masked = CenteredRounds(100, law, Fraction(1), 4)
    assert masked.draw(rng) == [(None, None)] * 100


def test_planner_prices_swaps_and_discovery(capsys: pytest.CaptureFixture[str]) -> None:
    args = [*PLAN, *OPTIONS, "--swaps", "4", "--loss", ".04"]
    assert main([*args, "--format", "json"]) == 0
    text = capsys.readouterr().out
    assert main([*args, "--format", "json"]) == 0 and capsys.readouterr().out == text
    plan = json.loads(text)
    assert plan["schema"] == "arci.plan.change.v7"
    assert plan["rule"]["schema_version"] == CENTERED_SCHEMA and plan["rule"]["swaps"] == 4
    assert plan["scenarios"][0]["law"] == ["1/20", "9/10", "1/20"]
    assert plan["scenarios"][1]["law"] == ["9/100", "43/50", "1/20"]
    for scenario in plan["scenarios"]:
        row = scenario["rows"][0]
        assert 3 <= row["median_launches"] <= row["p95_launches"] <= row["max_launches"] == 41
        assert Fraction(row["mean_launches"]) == 1 + 2 * Fraction(row["mean_rounds"])
        assert Fraction(row["mean_task_runs"]) == 100 * Fraction(row["mean_launches"])
        assert row["mean_limit_met"] == (Fraction(row["mean_launches"]) <= 20)
        assert 0 <= Fraction(row["probability_above_20"]) <= 1
    assert main(args) == 0
    report = capsys.readouterr().out
    assert "Median launches" in report and "41 launches" in report and CENTERED_WARNING in report


def test_planner_supports_all_fixed_and_prices_errors(capsys: pytest.CaptureFixture[str]) -> None:
    args = [*PLAN, *OPTIONS, "--differ", "0", "--swaps", "50", "--error-rate", ".99"]
    assert main([*args, "--format", "json"]) == 0
    row = json.loads(capsys.readouterr().out)["scenarios"][0]["rows"][0]
    assert row["ERROR"] == "1" and row["median_launches"] == row["p95_launches"] == 3
    assert row["mean_task_runs"] == "300" and row["probability_above_20"] == "0"


@pytest.mark.parametrize(("n", "stop"), [(100, 16), (200, 19)])
def test_planner_reports_the_policy_stop_within_registration(
    n: int,
    stop: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = [*PLAN, *OPTIONS, "--tasks", str(n), "--margin", ".03", "--format", "json"]
    assert main(args) == 0
    row = json.loads(capsys.readouterr().out)["scenarios"][0]["rows"][0]
    assert row["cap"] == 20 and row["policy_stop_round"] == stop
    assert row["p95_launches"] <= row["max_launches"] == 1 + 2 * stop


def test_planner_rejects_impossible_swaps_or_unsupported_designs() -> None:
    for extra in (
        ["--tasks", "50"],
        ["--cluster", "round"],
        ["--max-rounds", "12"],
        ["--margin", ".05"],
        ["--swaps", "-1"],
        ["--swaps", "50"],
        ["--swaps", "49", "--loss", ".01"],
    ):
        assert main([*PLAN, *OPTIONS, *extra]) == 3
    assert main([*PLAN, "--rule", "sparse", *OPTIONS[2:], "--swaps", "0"]) == 2


@pytest.mark.skipif(os.name != "posix", reason="campaign launch observer needs POSIX")
def test_campaign_replays_and_reports_the_registered_rule(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "fail", *OPTIONS, n=100)) == 1
    assert len(calls(root)) == 3
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, TunedRule) and rule.centered
    plan = json.loads((root / "plan.json").read_bytes())
    assert plan["rule"] == "centered" and plan["stake"] == rule.stake
    assert plan["rule_sha256"] == rule.digest()
    dest = tmp_path / "replay.json"
    assert replay(root, dest, 1) == 1
    assert dest.read_bytes() == (root / "round-001" / "decision.json").read_bytes()
    report = build_report(root)
    assert isinstance(report, TunedReport) and report.schema == "arci-change-report/6"
    assert report.rule == "centered" and report.stop_reason == "crossing"
    assert CENTERED_WARNING in report.assumptions
    assert "Centered rule" in markdown(report) and rule.stake in markdown(report)
