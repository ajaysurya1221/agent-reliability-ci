"""End-to-end check-change, replay and reporting on the v4 rule."""

import json
import os
from contextlib import nullcontext
from pathlib import Path

import pytest

from arci._change_history import load_registered_rule
from arci.change_manifest import verify_manifest
from arci.change_report import TunedReport, TunedRound, markdown
from arci.change_tuned import TunedDecision, render_tuned
from bench.research import build_report, main, verified_report
from tests.unit.change.research_fixture import campaign, original, replay
from tests.unit.change.test_interval_campaign import arguments, calls

POSIX = pytest.mark.skipif(os.name != "posix", reason="campaign launch observer needs POSIX")
OPTIONS = ("--rule", "tuned", "--margin", ".10", "--max-rounds", "8")


@pytest.mark.parametrize(
    "opts",
    [
        ("--rule", "tuned", "--max-rounds", "8"),
        ("--rule", "tuned", "--margin", ".10"),
        ("--rule", "tuned", "--margin", ".013", "--max-rounds", "8"),
        (*OPTIONS, "--pass-below", "1/10"),
        (*OPTIONS, "--block-above", "1/20"),
        (*OPTIONS, "--floor", ".75"),
        (*OPTIONS, "--critical", "task-1"),
    ],
)
def test_invalid_tuned_options_fail_before_discovery(
    tmp_path: Path, opts: tuple[str, ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    if os.name != "posix":
        # Invalid combinations must fail before POSIX observation is needed.
        monkeypatch.setattr("arci.change._Cancellation.listen_v2", nullcontext)
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "pass", *opts)) == 3
    assert not calls(root) and not root.exists()


@POSIX
def test_tuned_campaign_replays_and_moves(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(arguments(root, "pass", *OPTIONS)) == 0
    rule = load_registered_rule(root / "rule.yaml")
    assert rule.name == "tuned"
    plan = json.loads((root / "plan.json").read_bytes())
    assert plan["rule"] == "tuned" and plan["rule_sha256"] == rule.digest()
    assert plan["margin"] == rule.margin == "1/10"
    assert plan["stake"] == rule.stake == "19/64"
    assert plan["max_error_rate"] == "1/20" and "pass_below" not in plan
    assert len(calls(root)) == 7
    paths = sorted(root.glob("round-*/decision.json"))
    assert len(paths) == 3
    for i, path in enumerate(paths):
        decision = TunedDecision.model_validate_json(path.read_bytes())
        assert decision.validate_seal() and decision.rule == rule
        dest = tmp_path / f"replayed-{i}.json"
        previous = ["--previous", str(paths[i - 1])] if i else []
        assert replay(root, dest, i + 1, *previous) == 2
        assert original(dest) == path.read_bytes()
    last = TunedDecision.model_validate_json(paths[-1].read_bytes())
    assert render_tuned(last) in (root / "verdict.txt").read_text()
    moved = root.rename(tmp_path / "download")
    report, rows = verified_report(moved, redact_task_ids=True)
    assert report.schema == "arci-change-report/3"
    assert report.verdict == "PASS" and report.stop_reason == "crossing"
    assert report.budget and report.budget.launches == 7
    assert "Tuned rule with margin 1/10" in markdown(report, rows)
    assert report.history and all(isinstance(x, TunedRound) for x in report.history)
    (moved / "round-001" / "candidate.snapshot.csv").write_text("altered")
    assert main(["change-report", str(moved)]) == 3


@POSIX
@pytest.mark.parametrize(
    ("mode", "code", "reason", "errors"),
    [
        ("fail", 1, "crossing", 0),
        ("errors1", 0, "crossing", 1),
        ("errors6", 3, "error", 6),
        ("late-errors", 2, "monitor", 6),
    ],
)
def test_tuned_direction_and_partial_labels(
    tmp_path: Path, mode: str, code: int, reason: str, errors: int
) -> None:
    root = tmp_path / "campaign"
    assert campaign(arguments(root, mode, *OPTIONS)) == code
    report = build_report(root)
    assert isinstance(report, TunedReport)
    assert report.exit_code == code and verify_manifest(root).stop_reason == reason
    row = report.history[-1]
    assert isinstance(row, TunedRound)
    assert row.errored_pairs == row.errored_arms == errors
    if mode == "late-errors":
        assert row.held and row.flags and row.crossed == "PASS"
        assert report.rounds < 8 and len(calls(root)) == 1 + 2 * report.rounds
        assert "PASS was withheld" in markdown(report)


@POSIX
def test_tuned_round_mode_stops_at_budget(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert (
        campaign(
            arguments(
                root,
                "pass",
                "--rule",
                "tuned",
                "--margin",
                "1/10",
                "--max-rounds",
                "39",
                "--cluster",
                "round",
                "--max-launches",
                "3",
            )
        )
        == 2
    )
    report = build_report(root)
    assert isinstance(report, TunedReport)
    assert report.rounds == 1 and len(calls(root)) == 3
    assert report.cluster == "round" and report.stake == "9/10"
    assert report.stop_reason.startswith("stopped by budget (")
