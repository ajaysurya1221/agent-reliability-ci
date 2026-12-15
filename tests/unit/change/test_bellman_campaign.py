"""Opt-in Bellman registration, boundaries and verified campaign reports."""

import json
import os
import shlex
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

from arci.change_manifest import verify_manifest
from arci.change_report import TunedReport, TunedRound, build_report, markdown
from arci.change_tuned import BELLMAN_DECISION_SCHEMA, TunedDecision, TunedRule
from arci.cli import main
from arci.outcomes import load_registered_rule
from tests.unit.change.test_interval_campaign import arguments, calls, replay
from tests.unit.change.test_interval_report import reseal

POSIX = pytest.mark.skipif(os.name != "posix", reason="campaign launch observer needs POSIX")
OPTIONS = ("--rule", "bellman", "--margin", ".02", "--max-rounds", "20")


@pytest.mark.parametrize(
    "opts",
    [
        ("--max-rounds", "20"),
        ("--margin", ".02"),
        ("--max-rounds", "19", "--margin", ".02"),
        ("--max-rounds", "20", "--margin", ".025"),
        ("--max-rounds", "20", "--margin", "1/10"),
        (*OPTIONS[2:], "--cluster", "round"),
        (*OPTIONS[2:], "--floor", ".75"),
        (*OPTIONS[2:], "--critical", "task-1"),
        (*OPTIONS[2:], "--pass-below", ".02"),
        (*OPTIONS[2:], "--block-above", ".01"),
        (*OPTIONS[2:], "--example"),
        (*OPTIONS[2:], "--same"),
    ],
)
def test_incompatible_options_precede_discovery(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    opts: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if os.name != "posix":
        # The POSIX signal handler wraps argument checks even when nothing launches.
        monkeypatch.setattr("arci.change._Cancellation.listen_v2", nullcontext)
    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", "--rule", "bellman", *opts, n=100)) == 3
    assert "--rule bellman" in capsys.readouterr().out
    assert not calls(root) and not root.exists()


@POSIX
def test_wrong_task_count_discovery_only(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", *OPTIONS, n=50)) == 3
    assert calls(root) == [[0, "baseline"]]
    assert not (root / "rule.yaml").exists()


@POSIX
def test_registration_replay_and_policy_tampering(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "fail", *OPTIONS, n=100)) == 1
    assert len(calls(root)) == 3
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, TunedRule) and rule.bellman
    plan_path = root / "plan.json"
    plan = json.loads(plan_path.read_bytes())
    assert plan["rule"] == "bellman" and plan["stake"] == rule.stake
    assert plan["margin"] == "1/50" and plan["cluster"] == "none"
    assert plan["rule_sha256"] == rule.digest() and len(plan["arm_order"]) == 20
    path = root / "round-001" / "decision.json"
    decision = TunedDecision.model_validate_json(path.read_bytes())
    assert decision.validate_seal() and decision.schema_version == BELLMAN_DECISION_SCHEMA
    dest = tmp_path / "decision.json"
    assert replay(root, dest, 1) == 1 and dest.read_bytes() == path.read_bytes()
    report = build_report(root)
    assert isinstance(report, TunedReport) and report.schema == "arci-change-report/4"
    assert report.rule == "bellman" and report.stop_reason == "crossing"
    assert report.stake == rule.stake and report.stake in markdown(report)
    assert isinstance(report.history[0], TunedRound)
    assert report.history[0].stake == decision.history[0].stake
    assert "Bellman rule" in markdown(report) and report.history[0].stake in markdown(report)

    # Even a manifest that correctly covers the modified plan must fail replay.
    plan_path.write_text(json.dumps(plan | {"rule": "tuned"}) + "\n")
    reseal(root)
    with pytest.raises(ValueError, match="registration mismatch"):
        build_report(root)


# A fresh CSV per arm. Every round has 45 losses, 43 gains and 12 ties.
AT_MARGIN = """
import os
import sys
r = os.environ["ARCI_CHANGE_ROUND"]
old = os.environ["ARCI_CHANGE_ARM"] == "baseline"
with open(sys.argv[1], "x") as stream:
    print("task_id,outcome,round", file=stream)
    for i in range(100):
        passed = i >= 88 or (i < 45) == old
        print(i, "pass" if passed else "fail", r, sep=",", file=stream)
"""


@POSIX
def test_inconclusive_futility_is_a_verified_terminal_stop(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    cmd = shlex.join([sys.executable, "-c", AT_MARGIN, "{out}"])
    args = [
        "check-change",
        "--baseline",
        cmd,
        "--candidate",
        cmd,
        "--out-dir",
        str(root),
        "--format",
        "csv",
        *OPTIONS,
    ]
    assert main(args) == 2
    assert verify_manifest(root).stop_reason == "futility"
    report = build_report(root.rename(tmp_path / "download"))
    assert isinstance(report, TunedReport) and report.verdict == "INCONCLUSIVE"
    assert report.stop_reason == "futility" and "futility" in report.explanation
    assert report.rounds < 20
    assert report.budget and report.budget.launches == 1 + 2 * report.rounds
    assert isinstance(report.history[-1], TunedRound) and report.history[-1].held
    assert report.history[-1].crossed == "none"


@POSIX
def test_budget_stop_remains_distinct(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", *OPTIONS, "--max-launches", "3", n=200)) == 2
    report = build_report(root)
    assert isinstance(report, TunedReport) and report.rule == "bellman"
    assert report.rounds == 1 and report.stop_reason.startswith("stopped by budget (")
