"""Registration, scoring and replay of opt-in stakes in an arci-outcomes/1 campaign."""

import json
from pathlib import Path

import pytest

from arci.cli import main
from arci.outcome_schema import OutcomeDecision
from arci.outcomes import load_rule, rule_sha256
from tests.unit.change.test_cli import look, run

DEFAULT_STAKES = ("1/4", "1/2")
THREE_STAKES = (*DEFAULT_STAKES, "3/4")
MALFORMED_STAKES = (
    "1/2,1/4",
    "2/4",
    "0",
    "1",
    "1/2,1/2",
    "",
    "1/11,2/11,3/11,4/11,5/11,6/11,7/11,8/11,9/11",
)


def test_check_change_explicit_default_stakes(tmp_path: Path) -> None:
    implicit, explicit = tmp_path / "implicit", tmp_path / "explicit"
    assert run(implicit, "pass", "pass", "--plan-only") == 0
    assert run(explicit, "pass", "pass", "--plan-only", "--stakes", "1/4,1/2") == 0
    assert (
        load_rule(implicit / "rule.yaml").stakes
        == load_rule(explicit / "rule.yaml").stakes
        == DEFAULT_STAKES
    )


def test_three_stake_campaign_stops_and_replays(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    default, custom = tmp_path / "default", tmp_path / "custom"
    assert run(default, n=12) == 0
    default_final = look(default, 7)
    assert default_final.verdict == "PASS" and default_final.stopped_at_round == 7
    assert run(custom, "snapshot", "snapshot", "--stakes", ",".join(THREE_STAKES), n=12) == 0
    rule_path = custom / "rule.yaml"
    rule = load_rule(rule_path)
    assert rule.stakes == THREE_STAKES
    assert rule.max_rounds <= load_rule(default / "rule.yaml").max_rounds
    digest = rule_sha256(rule)
    assert (custom / "rule.sha256").read_text().strip() == digest
    for arm in ("baseline", "candidate"):
        registration = json.loads((custom / f"round-001/{arm}.stdout").read_text())
        assert registration["rule.yaml"] == rule_path.read_text()
        assert registration["rule.sha256"].strip() == digest
    report = (custom / "verdict.txt").read_text()
    assert "stakes" in report.lower() and all(stake in report for stake in THREE_STAKES)

    rounds = [custom / f"round-{r:03}" for r in range(1, 6)]
    assert sorted(custom.glob("round-*")) == rounds
    decisions = [look(custom, r) for r in range(1, 6)]
    assert all(d.rule_sha256 == digest for d in decisions)
    assert [d.previous_sha256 for d in decisions[1:]] == [d.record_sha256 for d in decisions[:-1]]
    final = decisions[-1]
    assert final.verdict == "PASS" and final.stopped_at_round == 5
    assert len(final.tasks) == 12
    assert all(t.baseline_successes == t.candidate_successes == 5 for t in final.tasks)

    inputs = [
        "--baseline",
        *(str(path / "baseline.snapshot.csv") for path in rounds),
        "--candidate",
        *(str(path / "candidate.snapshot.csv") for path in rounds),
        "--previous",
        str(rounds[-2] / "decision.json"),
    ]
    replay_path = tmp_path / "replay.json"
    assert main(["verdict", str(rule_path), *inputs, "--json", str(replay_path)]) == 0
    replay = OutcomeDecision.model_validate_json(replay_path.read_bytes())
    assert replay.validate_seal()
    assert (replay.verdict, replay.stopped_at_round, replay.history) == (
        final.verdict,
        5,
        final.history,
    )

    # Preserve even the cap and error allowance, so only the stakes change the rule digest.
    other = tmp_path / "default-stakes.yaml"
    other.write_text(
        rule.model_copy(update={"stakes": DEFAULT_STAKES}).model_dump_json(exclude_none=True)
    )
    capsys.readouterr()
    assert main(["verdict", str(other), *inputs]) != 0
    assert "another rule" in capsys.readouterr().err


def test_tight_margin_auto_cap_uses_stakes(tmp_path: Path) -> None:
    # At the usual margin the 400-pair minimum can mask a cap computed with the wrong stakes.
    default, custom = tmp_path / "default", tmp_path / "custom"
    options = ["--margin", "1/100", "--plan-only"]
    assert run(default, "pass", "pass", *options, n=12) == 0
    assert run(custom, "pass", "pass", *options, "--stakes", ",".join(THREE_STAKES), n=12) == 0
    assert load_rule(custom / "rule.yaml").max_rounds < load_rule(default / "rule.yaml").max_rounds


def assert_refused_before_launch(root: Path, code: int, capsys: pytest.CaptureFixture[str]) -> None:
    captured = capsys.readouterr()
    assert code != 0
    assert "stakes" in (captured.out + captured.err).lower()
    assert not (root.parent / "calls.jsonl").exists()
    assert not (root / "discovery/baseline.exit").exists()
    assert not list(root.glob("round-*"))


@pytest.mark.parametrize("value", MALFORMED_STAKES)
def test_check_change_refuses_malformed_stakes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    root = tmp_path / "campaign"
    code = run(root, "pass", "pass", "--stakes", value)
    assert_refused_before_launch(root, code, capsys)


@pytest.mark.parametrize(
    "options",
    [
        ("--cluster", "none"),
        ("--cluster", "round"),
        ("--floor", "0.8"),
        ("--critical", "task-0"),
        ("--critical-margin", "0"),
        ("--max-launches", "9"),
        ("--max-minutes", "1"),
        ("--max-cost-usd", "1"),
        ("--provenance",),
        ("--example",),
    ],
    ids=lambda options: "=".join(options),
)
def test_check_change_refuses_v2_with_stakes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], options: tuple[str, ...]
) -> None:
    root = tmp_path / "campaign"
    stakes = ["--stakes", ",".join(THREE_STAKES)]
    if options == ("--example",):
        code = main(["check-change", "--example", "--out-dir", str(root), *stakes])
    else:
        fmt = "claude-plugin-eval" if options[0] == "--max-cost-usd" else "csv"
        code = run(root, "pass", "pass", *options, *stakes, fmt=fmt)
    assert_refused_before_launch(root, code, capsys)
