"""Evidence boundaries for the precomputed, two-stake policy."""

from pathlib import Path

import pytest
import yaml

from arci._change_history import InvalidBellmanRule, decide_tuned, load_registered_rule
from arci.change_tuned import (
    BELLMAN_DECISION_SCHEMA,
    BELLMAN_SCHEMA,
    DECISION_SCHEMA,
    RULE_SCHEMA,
    TunedDecision,
    TunedRule,
    build_rule,
)
from arci.schema import Verdict
from bench.research import Replay, main
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Round, write


def registered(n: int = 100, margin: str = ".02", *, bellman: bool = True) -> TunedRule:
    return build_rule("suite", [f"t{i:03d}" for i in range(n)], 20, margin=margin, bellman=bellman)


def at_margin(rule: TunedRule) -> Round:
    # 45 losses, 43 gains and 12 ties give exactly the registered two-point loss.
    return {t: LOSS if i < 45 else GAIN if i < 88 else TIE for i, t in enumerate(rule.tasks)}


@pytest.mark.parametrize(("n", "margin"), [(100, ".02"), (100, ".03"), (200, ".02"), (200, ".03")])
def test_round_trip_and_policy_commitment(tmp_path: Path, n: int, margin: str) -> None:
    rule = registered(n, margin)
    assert rule.schema_version == BELLMAN_SCHEMA and rule.bellman
    assert rule.stake.startswith("bellman/1:")
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    assert load_registered_rule(path) == rule
    assert registered(n, margin, bellman=False).digest() != rule.digest()
    path.write_text(yaml.safe_dump(rule.rule_fields() | {"stake": "bellman/1:" + "0" * 64}))
    with pytest.raises(InvalidBellmanRule, match=BELLMAN_SCHEMA):
        load_registered_rule(path)


def test_cli_malformed_rule_keeps_v5_error_schema(tmp_path: Path) -> None:
    rule = registered()
    path, output = tmp_path / "rule.yaml", tmp_path / "error.json"
    path.write_text(yaml.safe_dump(rule.rule_fields() | {"cluster": "round"}))
    assert (
        main(
            [
                "verdict",
                str(path),
                "--baseline",
                "a.csv",
                "--candidate",
                "b.csv",
                "--json",
                str(output),
            ]
        )
        == 3
    )
    decision = Replay.checked(output.read_bytes()).historical_decision
    assert decision.validate_seal() and decision.schema_version == BELLMAN_DECISION_SCHEMA
    assert decision.verdict is Verdict.ERROR and not decision.inputs
    assert BELLMAN_SCHEMA in decision.reasons[0]


def test_futility_ends_scoring_but_not_structural_validation(tmp_path: Path) -> None:
    rule = registered()
    old, new = write(tmp_path, [at_margin(rule)] * 4 + [dict.fromkeys(rule.tasks, GAIN)])
    decision = decide_tuned(rule, old, new)
    assert decision.validate_seal() and decision.schema_version == BELLMAN_DECISION_SCHEMA
    assert decision.held and decision.stop_reason == "futility"
    assert decision.verdict is Verdict.INCONCLUSIVE and decision.exit_code == 2
    assert decision.last_round_evaluated == decision.stopped_at_round < len(old)
    assert decision.rounds_supplied == len(decision.round_digests) == len(old)
    assert "futility" in decision.reasons[0]
    assert all(
        look.stake.startswith("PASS ") and ", BLOCK " in look.stake for look in decision.history
    )
    assert not any(look.pass_crossed or look.block_crossed for look in decision.history)
    with new[-1].open("a") as stream:
        stream.write("5,t001,fail\n")
    refused = decide_tuned(rule, old, new)
    assert refused.schema_version == BELLMAN_DECISION_SCHEMA and refused.validate_seal()
    assert refused.verdict is Verdict.ERROR and not refused.history


def test_cannot_swap_stakes_or_predecessor_schema(tmp_path: Path) -> None:
    rule = registered()
    old, new = write(tmp_path, [dict.fromkeys(rule.tasks, TIE), dict.fromkeys(rule.tasks, LOSS)])
    first = decide_tuned(rule, old[:1], new[:1])
    path = tmp_path / "previous.json"
    path.write_text(first.model_dump_json())
    current = decide_tuned(rule, old, new, previous=path)
    assert current.verdict is Verdict.BLOCK and current.previous_sha256 == first.record_sha256
    assert current.stop_reason is None
    v4 = registered(bellman=False)
    assert v4.schema_version == RULE_SCHEMA
    assert decide_tuned(v4, old, new, previous=path).verdict is Verdict.ERROR
    path.write_text(decide_tuned(v4, old[:1], new[:1]).model_dump_json())
    assert decide_tuned(rule, old, new, previous=path).verdict is Verdict.ERROR

    fields = first.model_dump(exclude={"record_sha256"})
    fake = first.history[0].model_copy(update={"stake": "PASS 0, BLOCK 0"})
    for changed in ({"history": [fake]}, {"schema_version": DECISION_SCHEMA}):
        tampered = TunedDecision.create(**(fields | changed))
        assert tampered.validate_seal()
        path.write_text(tampered.model_dump_json())
        refused = decide_tuned(rule, old, new, previous=path)
        assert refused.verdict is Verdict.ERROR
        assert "invalid v5 predecessor" in refused.reasons[0]


def test_v5_preserves_directional_completion_and_error_priority(tmp_path: Path) -> None:
    rule = registered()
    partial = {t: ("pass", "error") if i < 11 else LOSS for i, t in enumerate(rule.tasks)}
    blocked = decide_tuned(rule, *write(tmp_path / "blocked", [partial]))
    assert blocked.verdict is Verdict.BLOCK and blocked.history[0].errored_arms == 11
    partial = {t: ("error", "pass") if i < 11 else GAIN for i, t in enumerate(rule.tasks)}
    refused = decide_tuned(rule, *write(tmp_path / "refused", [partial]))
    assert refused.verdict is Verdict.ERROR and refused.history[0].pass_crossed
    assert refused.stopped_at_round == 0 and refused.stop_reason is None
