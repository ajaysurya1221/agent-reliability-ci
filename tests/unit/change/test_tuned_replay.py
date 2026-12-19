"""Replay and validation of v4 campaigns at the imported-outcomes boundary."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from arci._change_history import decide_tuned, invalid_tuned_decision, load_registered_rule
from arci.change_tuned import (
    BASELINE_FLAG,
    InvalidTunedRule,
    TunedDecision,
    TunedRule,
    TunedState,
    build_rule,
    render_replay,
)
from arci.schema import Verdict
from tests.unit.change.test_interval_replay import FAIL_TIE, GAIN, LOSS, TIE, Cell, Round, write


def registered(n: int = 20) -> TunedRule:
    return build_rule("tuned", [f"t{i:03d}" for i in range(n)], 20, margin=".10")


def uniform(rule: TunedRule, cell: Cell) -> Round:
    return dict.fromkeys(rule.tasks, cell)


def test_rule_file_and_refused_tuned_fields(tmp_path: Path) -> None:
    file = tmp_path / "rule.yaml"
    rule = registered(100)
    file.write_text(yaml.safe_dump(rule.rule_fields()))
    assert load_registered_rule(file) == rule
    changes: list[dict[str, Any]] = [
        {"cluster": "round"},
        {"max_rounds": 10},
        {"stake": "0.125"},
        {"stake": "1/2"},
        {"stake": None},
        {"margin": "0"},
        {"margin": "0.10"},
        {"margin": "3/500"},
        {"fixed_before_runs": 1},
        {"fixed_before_runs": False},
        {"max_error_rate": "1/10"},
        {"grid": 200.0},
        {"alpha": "1/10"},
        {"policy": "challenger"},
    ]
    for edit in changes:
        file.write_text(yaml.safe_dump(rule.rule_fields() | edit))
        with pytest.raises(InvalidTunedRule, match="arci-change/4"):
            load_registered_rule(file)
    file.write_text(yaml.safe_dump(build_rule("x", ["t"], 1, margin=".10").rule_fields()))
    with pytest.raises(InvalidTunedRule, match="cannot establish PASS"):
        load_registered_rule(file)
    failed = invalid_tuned_decision("refused")
    assert failed.validate_seal() and failed.exit_code == 3
    assert failed.schema_version == "arci-change-decision/4"
    assert render_replay(failed) == "VERDICT: ERROR (exit 3)\nrefused"


def test_partly_observed_pairs_preserve_known_constraints_and_successes(tmp_path: Path) -> None:
    rule = registered(100)
    cells = uniform(rule, TIE)
    cells.update(
        t000=(None, "fail"),
        t001=("pass", "error"),
        t002=(None, "pass"),
        t003=("fail", None),
        t004=("error", None),
        t005=(None, None),
        t006=LOSS,
        t007=GAIN,
    )
    result = decide_tuned(rule, *write(tmp_path, [cells]))
    expected = TunedState(rule).advance(
        1, 92, 1, known_losses=2, known_gains=2, missing_both=2, baseline_successes=94
    )
    assert result.validate_seal() and result.history == (expected,)
    assert (expected.errored_arms, expected.errored_pairs) == (8, 6)
    assert [t.counts.errored for t in result.tasks[:8]] == [1, 1, 1, 1, 1, 1, 0, 0]
    assert sum(t.baseline_successes for t in result.tasks) == 94
    assert sum(t.candidate_successes for t in result.tasks) == 94


def test_structural_refusal_beats_block_even_in_later_supplied_round(tmp_path: Path) -> None:
    rule = registered(100)
    old, new = write(tmp_path, [uniform(rule, LOSS), uniform(rule, GAIN)])
    blocked = decide_tuned(rule, old, new)
    assert blocked.validate_seal() and blocked.verdict is Verdict.BLOCK
    assert blocked.rounds_supplied == 2 and len(blocked.round_digests) == 2
    assert blocked.stopped_at_round == 1 and len(blocked.history) == 1
    with new[1].open("a") as stream:
        stream.write("2,t001,pass\n")
    result = decide_tuned(rule, old, new)
    assert result.verdict is Verdict.ERROR and result.history == () and result.validate_seal()


def test_previous_requires_exact_observations_rule_and_inference(tmp_path: Path) -> None:
    rule = registered()
    old, new = write(tmp_path, [uniform(rule, TIE), uniform(rule, GAIN)])
    prev = decide_tuned(rule, old[:1], new[:1])
    assert prev.validate_seal() and prev.verdict is Verdict.INCONCLUSIVE
    file = tmp_path / "previous.json"
    file.write_text(prev.model_dump_json())
    decision = decide_tuned(rule, old, new, previous=file)
    assert decision.validate_seal() and decision.previous_sha256 == prev.record_sha256
    assert decision.verdict is Verdict.PASS
    assert "Tuned rule" in render_replay(decision, markdown=True)
    other = build_rule("tuned", rule.tasks, 21, margin=".10")
    assert decide_tuned(other, old, new, previous=file).exit_code == 3
    other_paths = write(tmp_path / "changed", [uniform(rule, FAIL_TIE), uniform(rule, GAIN)])
    assert decide_tuned(rule, *other_paths, previous=file).exit_code == 3
    fields = prev.model_dump(exclude={"record_sha256"})
    tampered = prev.history[0].model_copy(update={"stake": "1/2", "held": True})
    wrong = TunedDecision.create(**(fields | {"history": [tampered]}))
    assert wrong.validate_seal()
    file.write_text(wrong.model_dump_json())
    refused = decide_tuned(rule, old, new, previous=file)
    assert refused.validate_seal() and refused.exit_code == 3
    assert "invalid v4 predecessor" in refused.reasons[0]


def test_monitor_hold_ends_replay_and_is_reproducible(tmp_path: Path) -> None:
    rule = registered()
    rounds = [uniform(rule, cell) for cell in (FAIL_TIE, FAIL_TIE, TIE, TIE, GAIN, LOSS)]
    old, new = write(tmp_path, rounds)
    result = decide_tuned(rule, old, new)
    assert result.held and result.exit_code == 2 and result.verdict is Verdict.INCONCLUSIVE
    assert result.history[-1].pass_crossed and result.history[-1].flags == (BASELINE_FLAG,)
    assert result.last_round_evaluated == result.stopped_at_round == 5
    assert result.rounds_supplied == 6 and len(result.round_digests) == 6
    assert "withheld" in render_replay(result)
    previous = tmp_path / "prior.json"
    previous.write_text(decide_tuned(rule, old[:5], new[:5]).model_dump_json())
    linked = decide_tuned(rule, old, new, previous=previous)
    assert linked.held and linked.history == result.history and linked.validate_seal()


def test_round_units_verify_and_stop_at_first_crossing(tmp_path: Path) -> None:
    rule = build_rule("small", ["a", "b"], 40, margin="1/10", cluster="round")
    result = decide_tuned(rule, *write(tmp_path, [uniform(rule, TIE)] * 40))
    assert result.validate_seal() and result.verdict is Verdict.PASS
    assert result.last_round_evaluated == 39 and result.history[-1].stake == "9/10"
    assert "Tasks in a round may be dependent" in render_replay(result)
