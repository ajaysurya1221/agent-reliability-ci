"""Low-disagreement registration, planner, evidence and replay through the CLI."""

import json
import os
from contextlib import nullcontext
from pathlib import Path

import pytest
import yaml

from arci._change_history import InvalidSparseRule, decide_tuned, load_registered_rule
from arci.change_report import TunedRound, markdown
from arci.change_tuned import (
    SPARSE_DECISION_SCHEMA,
    SPARSE_SCHEMA,
    TunedDecision,
    build_rule,
)
from arci.schema import Verdict
from bench.research import Replay, build_report, main
from tests.unit.change.research_fixture import campaign, original, replay
from tests.unit.change.test_interval_campaign import arguments, calls
from tests.unit.change.test_interval_replay import LOSS, TIE, write
from tests.unit.change.test_interval_report import reseal

OPTIONS = ("--rule", "sparse", "--margin", ".02", "--max-rounds", "20")
POSIX = pytest.mark.skipif(os.name != "posix", reason="campaign launch observer needs POSIX")


@pytest.mark.parametrize(
    "opts",
    [
        ("--max-rounds", "20"),
        ("--margin", ".02"),
        ("--max-rounds", "19", "--margin", ".02"),
        ("--max-rounds", "20", "--margin", ".025"),
        (*OPTIONS[2:], "--cluster", "round"),
        (*OPTIONS[2:], "--floor", ".75"),
        (*OPTIONS[2:], "--critical", "task-1"),
        (*OPTIONS[2:], "--pass-below", ".02"),
        (*OPTIONS[2:], "--example"),
        (*OPTIONS[2:], "--same"),
    ],
)
def test_refuse_before_discovery(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    opts: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if os.name != "posix":
        monkeypatch.setattr("arci.change._Cancellation.listen_v2", nullcontext)
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "pass", "--rule", "sparse", *opts, n=100)) == 3
    assert "--rule sparse" in capsys.readouterr().out
    assert not calls(root) and not root.exists()


def test_planner_accepts_only_registered_sparse_designs(capsys: pytest.CaptureFixture[str]) -> None:
    base = ["plan", "change", "--tasks", "100", "--differ", ".05", "--simulations", "40"]
    assert main([*base, *OPTIONS, "--format", "json"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["schema"] == "arci.plan.change.v6"
    assert "Shared incidents" in plan["assumptions"]
    assert plan["rule"]["schema_version"] == SPARSE_SCHEMA
    row = plan["scenarios"][0]["rows"][0]
    rule = build_rule("suite", list(map(str, range(100))), 20, margin=".02", sparse=True)
    assert row["stake"] == rule.stake and row["max_launches"] == 41
    assert main([*base, "--rule=sparse", *OPTIONS[2:]]) == 0
    markdown_plan = capsys.readouterr().out
    assert "# Sparse change plan" in markdown_plan and "41 launches" in markdown_plan
    for extra in (
        ["--cluster", "round"],
        ["--tasks", "50"],
        ["--margin", ".1"],
        ["--max-rounds", "10"],
    ):
        assert main([*base, *OPTIONS, *extra]) == 3
    assert main(["plan", "change", "--rule=sparse", "--help"]) == 0
    assert "futility" in capsys.readouterr().out


def test_verdict_and_invalid_policy_keep_sparse_schema(tmp_path: Path) -> None:
    rule = build_rule("suite", list(map(str, range(200))), 20, margin=".03", sparse=True)
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    assert load_registered_rule(path) == rule
    old, new = write(tmp_path, [dict.fromkeys(rule.tasks, LOSS)])
    args = ["verdict", str(path), "--baseline", str(old[0]), "--candidate", str(new[0]), "--json"]
    output = tmp_path / "block.json"
    assert main([*args, str(output)]) == 2
    decision = Replay.checked(output.read_bytes()).historical_decision
    assert decision.validate_seal() and decision.schema_version == SPARSE_DECISION_SCHEMA
    assert decision.rule == rule and decision.verdict is Verdict.BLOCK
    other = build_rule("suite", rule.tasks, 20, margin=".03", bellman=True)
    path.write_text(yaml.safe_dump(rule.rule_fields() | {"stake": other.stake}))
    with pytest.raises(InvalidSparseRule, match=SPARSE_SCHEMA):
        load_registered_rule(path)
    output = tmp_path / "invalid.json"
    assert main([*args, str(output)]) == 3
    decision = Replay.checked(output.read_bytes()).historical_decision
    assert decision.validate_seal() and decision.schema_version == SPARSE_DECISION_SCHEMA
    assert decision.verdict is Verdict.ERROR and not decision.inputs
    assert SPARSE_SCHEMA in decision.reasons[0]


def test_replay_refuses_a_resealed_predecessor_from_another_policy(tmp_path: Path) -> None:
    tasks = tuple(map(str, range(100)))
    rule = build_rule("suite", tasks, 20, margin=".02", sparse=True)
    other = build_rule("suite", tasks, 20, margin=".02", bellman=True)
    old, new = write(tmp_path, [dict.fromkeys(tasks, TIE), dict.fromkeys(tasks, LOSS)])
    path = tmp_path / "previous.json"
    first = decide_tuned(rule, old[:1], new[:1])
    path.write_text(first.model_dump_json())
    current = decide_tuned(rule, old, new, previous=path)
    assert current.previous_sha256 == first.record_sha256
    assert current.verdict is Verdict.BLOCK
    earlier = decide_tuned(other, old[:1], new[:1])
    fields = first.model_dump(exclude={"record_sha256"})
    forged_look = first.history[0].model_copy(update={"stake": "PASS 0, BLOCK 0"})
    for change in ({"schema_version": earlier.schema_version}, {"history": [forged_look]}):
        forged = TunedDecision.create(**(fields | change))
        assert forged.validate_seal()
        path.write_text(forged.model_dump_json())
        refused = decide_tuned(rule, old, new, previous=path)
        assert refused.verdict is Verdict.ERROR
        assert "invalid v6 predecessor" in refused.reasons[0]


@POSIX
def test_unsupported_count_only_spends_discovery(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "pass", *OPTIONS, n=50)) == 3
    assert calls(root) == [[0, "baseline"]]
    assert not (root / "rule.yaml").exists()


@POSIX
def test_campaign_replays_and_rejects_relabeling(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "fail", *OPTIONS, n=100)) == 1
    assert len(calls(root)) == 3
    rule = load_registered_rule(root / "rule.yaml")
    assert rule.sparse
    plan_path = root / "plan.json"
    plan = json.loads(plan_path.read_bytes())
    assert plan["rule"] == "sparse" and plan["stake"] == rule.stake
    assert plan["rule_sha256"] == rule.digest() and len(plan["arm_order"]) == 20
    path = root / "round-001" / "decision.json"
    dest = tmp_path / "decision.json"
    assert replay(root, dest, 1) == 2 and original(dest) == path.read_bytes()
    report = build_report(root)
    assert report.schema == "arci-change-report/5"
    assert report.rule == "sparse" and report.stop_reason == "crossing"
    assert "Shared incidents" in report.assumptions
    assert report.stake == rule.stake and report.stake in markdown(report)
    assert isinstance(report.history[0], TunedRound)
    assert "Sparse rule" in markdown(report) and report.history[0].stake in markdown(report)
    plan_path.write_text(json.dumps(plan | {"rule": "bellman"}) + "\n")
    reseal(root)
    with pytest.raises(ValueError, match="registration mismatch"):
        build_report(root)
