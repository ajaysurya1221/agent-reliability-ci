"""V8 registration, replay, rollout and planning share the same centered policy."""

import json
import os
from contextlib import nullcontext
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from arci import centered_v2
from arci._change_history import InvalidCenteredV2Rule, decide_tuned, load_registered_rule
from arci.change_report import markdown
from arci.change_tuned import (
    CENTERED_V2_DECISION_SCHEMA,
    CENTERED_V2_SCHEMA,
    CENTERED_V2_WARNING,
    TunedState,
    build_rule,
)
from arci.cli import main as public_main
from arci.schema import Verdict
from bench.research import Campaign, Replay, build_report, main
from tests.unit.change.research_fixture import campaign, original, replay
from tests.unit.change.test_interval_campaign import arguments, calls
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Round, write

TASKS = tuple(f"t{i:03d}" for i in range(100))
OPTIONS = ("--rule", "centered-v2", "--margin", ".02", "--max-rounds", "20")
PLAN = ["plan", "change", "--tasks", "100", "--differ", ".02", "--simulations", "8"]
Capture = pytest.CaptureFixture[str]


def test_v8_replay_path_keeps_separators_and_escapes_controls(
    tmp_path: Path, capsys: Capture
) -> None:
    path = tmp_path / "rule.yaml"
    rule = build_rule("suite", TASKS, 20, margin=".02", centered_v2=True)
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    old, new = write(tmp_path, [dict.fromkeys(TASKS, GAIN)])
    args = ["verdict", str(path), "--baseline", str(old[0]), "--candidate", str(new[0])]
    output = str(tmp_path / "absent\nparent" / "report.json")
    assert main([*args, "--json", output]) == 3
    assert capsys.readouterr().err.splitlines() == [
        "error: the directory for " + output.replace("\n", "\\x0a") + " does not exist"
    ]


def test_row_order_partial_pairs_and_predecessor(tmp_path: Path) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered_v2=True)
    first: Round = dict.fromkeys(TASKS, TIE)
    first[TASKS[0]] = LOSS
    first[TASKS[1]] = GAIN
    first[TASKS[2]] = ("pass", None)
    first[TASKS[3]] = ("error", "pass")
    second = dict(reversed(list(first.items())))
    old, new = write(tmp_path, [first, second])
    prior = tmp_path / "previous.json"
    prefix = decide_tuned(rule, old[:1], new[:1])
    prior.write_text(prefix.model_dump_json())
    replayed = decide_tuned(rule, old, new, previous=prior)
    assert replayed.previous_sha256 == prefix.record_sha256 and replayed.validate_seal()
    pairs: list[tuple[int | None, int | None]] = [
        (1, 0),
        (0, 1),
        (1, None),
        (None, 1),
        *([(1, 1)] * 96),
    ]
    state = TunedState(rule)
    assert replayed.history == (state.advance_pairs(pairs), state.advance_pairs(pairs))
    assert replayed.history[-1].errored_arms == 4
    v7 = build_rule("suite", TASKS, 20, margin=".02", centered=True)
    prior.write_text(decide_tuned(v7, old[:1], new[:1]).model_dump_json())
    refused = decide_tuned(rule, old, new, previous=prior)
    assert refused.verdict is Verdict.ERROR and "invalid v8 predecessor" in refused.reasons[0]


def test_invalid_policy_still_returns_a_sealed_v8_error(tmp_path: Path) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered_v2=True)
    v7 = build_rule("suite", TASKS, 20, margin=".02", centered=True)
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(rule.rule_fields() | {"stake": v7.stake}))
    with pytest.raises(InvalidCenteredV2Rule, match=CENTERED_V2_SCHEMA):
        load_registered_rule(path)
    old, new = write(tmp_path, [dict.fromkeys(TASKS, LOSS)])
    dest = tmp_path / "decision.json"
    assert (
        main(
            [
                "verdict",
                str(path),
                "--baseline",
                str(old[0]),
                "--candidate",
                str(new[0]),
                "--json",
                str(dest),
            ]
        )
        == 3
    )
    result = Replay.checked(dest.read_bytes()).historical_decision
    assert result.validate_seal() and result.schema_version == "arci-change-decision/8"
    assert result.verdict is Verdict.ERROR and not result.inputs


def test_research_gate_preserves_verified_pass_without_green_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered_v2=True)
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    assert load_registered_rule(path) == rule
    old, new = write(tmp_path, [dict.fromkeys(TASKS, GAIN)])
    args = ["verdict", str(path), "--baseline", str(old[0]), "--candidate", str(new[0]), "--json"]
    preview = tmp_path / "preview.json"
    research = tmp_path / "research.json"
    monkeypatch.setattr(centered_v2, "PREVIEW", False)
    assert main([*args, str(research)]) == 2
    assert "Research only" in capsys.readouterr().out
    result = Replay.checked(research.read_bytes()).historical_decision
    assert result.validate_seal() and result.schema_version == CENTERED_V2_DECISION_SCHEMA
    assert result.rule == rule and result.verdict is Verdict.PASS and result.exit_code == 0
    monkeypatch.setattr(centered_v2, "PREVIEW", True)
    assert main([*args, str(preview)]) == 2
    assert preview.read_bytes() == research.read_bytes()


def test_research_gate_rejects_real_campaign_before_discovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    monkeypatch.setattr(centered_v2, "PREVIEW", False)
    root = tmp_path / "campaign"
    assert public_main(arguments(root, "pass", *OPTIONS, n=100)) == 3
    assert "centered-v2" in capsys.readouterr().err
    assert not calls(root) and not root.exists()


@pytest.mark.parametrize(
    "extra", [("--cluster", "round"), ("--max-rounds", "19"), ("--margin", ".05")]
)
def test_preview_checks_design_before_discovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture, extra: tuple[str, str]
) -> None:
    monkeypatch.setattr(centered_v2, "PREVIEW", True)
    if os.name != "posix":
        monkeypatch.setattr("arci.change._Cancellation.listen_v2", nullcontext)
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "pass", *OPTIONS, *extra, n=100)) == 3
    assert "--rule centered-v2" in capsys.readouterr().out
    assert not calls(root) and not root.exists()


def test_v8_sensitivity_repeats_the_seed_and_prices_stops(
    capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(centered_v2, "PREVIEW", False)
    args = [*PLAN, *OPTIONS, "--swaps", "4", "--loss", ".04", "--sensitivity"]
    assert main([*args, "--format", "json"]) == 0
    text = capsys.readouterr().out
    assert main([*args, "--format", "json"]) == 0 and capsys.readouterr().out == text
    plan = json.loads(text)
    assert (
        plan["schema"] == "arci.plan.change.v8"
        and plan["rule"]["schema_version"] == "arci-change/8"
    )
    assert plan["rule"]["sensitivity"] and not plan["rule"]["preview_enabled"]
    assert plan["scenarios"][0]["law"] == ["1/20", "9/10", "1/20"]
    assert plan["scenarios"][1]["law"] == ["9/100", "43/50", "1/20"]
    for scenario in plan["scenarios"]:
        row = scenario["rows"][0]
        assert row["policy_stop_round"] == centered_v2.stop_limit(100, 2)
        assert 3 <= row["median_launches"] <= row["p95_launches"] <= row["max_launches"]
        assert row["max_launches"] == 1 + 2 * row["policy_stop_round"] <= 41
        assert Fraction(row["mean_launches"]) == 1 + 2 * Fraction(row["mean_rounds"])
        assert Fraction(row["mean_task_runs"]) == 100 * Fraction(row["mean_launches"])
        assert row["mean_limit_met"] == (Fraction(row["mean_launches"]) <= 20)
        assert 0 <= Fraction(row["probability_above_20"]) <= 1
        assert sum(row["inconclusive_counts"].values()) == 8 * Fraction(row["INCONCLUSIVE"])
        changes = row["sensitivity"]
        assert [(item["differ"], item["swaps"]) for item in changes] == [("3/100", 4), ("1/10", 0)]
        for variant in changes:
            assert sum(map(Fraction, variant["probabilities"].values())) == 1
            assert 0 <= Fraction(variant["probability_above_20"]) <= 1
    assert main(args) == 0
    report = capsys.readouterr().out
    assert "Research only" in report and CENTERED_V2_WARNING in report
    assert "INCONCLUSIVE counts" in report and "Sensitivity projections" in report


@pytest.mark.parametrize(
    ("n", "points", "stop"), [(100, 2, 19), (100, 3, 20), (200, 2, 20), (200, 3, 19)]
)
def test_v8_plan_prices_the_locked_horizon(n: int, points: int, stop: int, capsys: Capture) -> None:
    args = [
        *PLAN,
        *OPTIONS,
        "--tasks",
        str(n),
        "--margin",
        f".0{points}",
        "--differ",
        "0",
        "--format",
        "json",
    ]
    assert main(args) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["rule"]["caps"] == [20]
    row = document["scenarios"][0]["rows"][0]
    assert row["policy_stop_round"] == stop and row["max_launches"] == 1 + 2 * stop
    assert row["stake"].startswith("centered/2:")
    assert row["sensitivity"] == [] and row["PASS"] == "1"


def test_extreme_errors_and_infeasible_variants(capsys: Capture) -> None:
    args = [
        *PLAN,
        "--rule=centered-v2",
        *OPTIONS[2:],
        "--differ",
        "0",
        "--error-rate",
        ".99",
        "--sensitivity",
        "--format",
        "json",
    ]
    assert main(args) == 0
    row = json.loads(capsys.readouterr().out)["scenarios"][0]["rows"][0]
    assert row["ERROR"] == "1" and row["mean_launches"] == "3"
    assert row["mean_task_runs"] == "300" and row["probability_above_20"] == "0"
    assert sum(row["inconclusive_counts"].values()) == 0 and len(row["sensitivity"]) == 1
    assert main([*args, "--swaps", "50"]) == 0
    row = json.loads(capsys.readouterr().out)["scenarios"][0]["rows"][0]
    assert [item["differ"] for item in row["sensitivity"]] == ["1"]


def test_v8_scope_and_v7_compatibility(capsys: Capture) -> None:
    for extra in (("--tasks", "20"), ("--tasks", "50"), ("--swaps", "50"), ("--cluster", "round")):
        assert main([*PLAN, *OPTIONS, *extra]) == 3
    assert main([*PLAN, "--rule", "centered", *OPTIONS[2:], "--sensitivity"]) == 2
    capsys.readouterr()
    assert main([*PLAN, "--rule", "centered", *OPTIONS[2:], "--format", "json"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["schema"] == "arci.plan.change.v7" and "preview_enabled" not in plan["rule"]
    assert "inconclusive_counts" not in plan["scenarios"][0]["rows"][0]


@pytest.mark.skipif(os.name != "posix", reason="the campaign observer requires POSIX")
def test_v8_campaign_replay_and_report(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "pass", *OPTIONS, n=100)) == 0
    rule = load_registered_rule(root / "rule.yaml")
    assert rule.centered_v2
    plan = json.loads((root / "plan.json").read_bytes())
    assert plan["rule"] == "centered-v2" and plan["stake"] == rule.stake
    assert plan["rule_sha256"] == rule.digest()
    report = build_report(root)
    assert report.schema == "arci-change-report/7"
    assert report.rule == "centered-v2" and report.stop_reason == "crossing"
    assert CENTERED_V2_WARNING in report.assumptions and rule.stake in markdown(report)
    assert len(calls(root)) == 1 + 2 * report.rounds
    dest = tmp_path / "replay.json"
    previous = (
        ["--previous", str(root / f"round-{report.rounds - 1:03d}" / "decision.json")]
        if report.rounds > 1
        else []
    )
    assert replay(root, dest, report.rounds, *previous) == 2
    assert original(dest) == (root / f"round-{report.rounds:03d}" / "decision.json").read_bytes()
    path = tmp_path / "report.json"
    assert main(["change-report", str(root), "--json", str(path)]) == 2
    wrapped = Campaign.checked(path.read_bytes(), root)
    assert wrapped.process_exit == 2 and not wrapped.eligible_for_ci
    assert wrapped.statistical_verdict is Verdict.PASS
    forged = Campaign.create(
        **(wrapped.model_dump(exclude={"record_sha256"}) | {"process_exit": 0})
    )
    with pytest.raises(ValueError, match="differs"):
        Campaign.checked(forged.model_dump_json().encode(), root)
    assert public_main(["change-report", str(root)]) == 3
    other = tmp_path / "other"
    assert campaign(arguments(other, "fail", *OPTIONS, n=100)) == 1
    with pytest.raises(ValueError, match="differs"):
        Campaign.checked(path.read_bytes(), other)
    assert main(["change-report", str(other)]) == 2
