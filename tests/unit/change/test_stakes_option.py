"""Registration, scoring and replay of opt-in stakes in an arci-outcomes/1 campaign."""

import json
from pathlib import Path

import pytest

from arci.cli import main
from arci.outcome_schema import OutcomeDecision
from arci.outcomes import load_rule, rule_sha256
from tests.unit.change.test_cli import calls, look, run

DEFAULT_STAKES = ("1/4", "1/2")
THREE_STAKES = (*DEFAULT_STAKES, "3/4")
MALFORMED_STAKES = (
    ("1/2,1/4", "stakes must be strictly increasing"),
    ("2/4", "rational must be in lowest terms"),
    ("0", "expected a positive rational n/d"),
    ("1", "expected a positive rational n/d"),
    ("1/1", "stakes must be strictly between 0 and 1"),
    ("1/2,1/2", "stakes must be strictly increasing"),
    ("", "expected a positive rational n/d"),
    ("1/4,,1/2", "expected a positive rational n/d"),
    (" 1/4, 1/2", "expected a positive rational n/d"),
    ("10000001/10000003", "expected a positive rational n/d"),
    ("1/11,2/11,3/11,4/11,5/11,6/11,7/11,8/11,9/11", "expected one to eight fractions"),
)


def test_check_change_explicit_default_stakes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "campaign"
    md, js = tmp_path / "report.md", tmp_path / "report.json"

    def snapshot(*options: str) -> tuple[tuple[str, str], dict[Path, bytes], bytes, bytes]:
        assert run(root, "pass", "pass", *options) == 0
        assert main(["change-report", str(root), "--markdown", str(md), "--json", str(js)]) == 0
        assert "Stakes:" not in md.read_text()
        assert "stakes" not in json.loads(js.read_bytes())
        files = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        return capsys.readouterr(), files, md.read_bytes(), js.read_bytes()

    implicit = snapshot()
    root.rename(tmp_path / "implicit")
    assert snapshot("--stakes", "1/4,1/2") == implicit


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
    assert rule.max_rounds == load_rule(default / "rule.yaml").max_rounds == 34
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
    assert main(["verdict", str(other), *inputs]) == 3
    assert "another rule" in capsys.readouterr().err


def test_tight_margin_auto_cap_uses_stakes(tmp_path: Path) -> None:
    # At the usual margin the 400-pair minimum can mask a cap computed with the wrong stakes.
    default, custom = tmp_path / "default", tmp_path / "custom"
    options = ["--margin", "1/100", "--plan-only"]
    assert run(default, "pass", "pass", *options, n=12) == 0
    assert run(custom, "pass", "pass", *options, "--stakes", ",".join(THREE_STAKES), n=12) == 0
    assert load_rule(custom / "rule.yaml").max_rounds == 51
    assert load_rule(default / "rule.yaml").max_rounds > 51


def test_verified_exports_name_registered_stakes(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "pass", "--stakes", ",".join(THREE_STAKES), n=12) == 0
    md, js = tmp_path / "report.md", tmp_path / "report.json"
    assert main(["change-report", str(root), "--markdown", str(md), "--json", str(js)]) == 0
    assert "Stakes: 1/4, 1/2, 3/4." in md.read_text().splitlines()
    assert json.loads(js.read_bytes())["stakes"] == list(THREE_STAKES)


def assert_refused_before_launch(
    root: Path, code: int, capsys: pytest.CaptureFixture[str], reason: str
) -> None:
    assert code == 3
    assert capsys.readouterr().err.rstrip().endswith(reason)
    assert not (root.parent / "calls.jsonl").exists()
    assert not root.exists()


@pytest.mark.parametrize(("value", "reason"), MALFORMED_STAKES)
def test_check_change_refuses_malformed_stakes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: str, reason: str
) -> None:
    root = tmp_path / "campaign"
    code = run(root, "pass", "pass", "--stakes", value)
    assert_refused_before_launch(root, code, capsys, f"argument --stakes: {reason}")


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
        ("--same",),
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
    assert_refused_before_launch(
        root, code, capsys, f"--stakes cannot be combined with {options[0]}"
    )


def test_check_change_requires_full_spelling_and_last_stakes_win(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "campaign"
    for prefix in ("--s", "--st", "--sta", "--stak", "--stake"):
        short = f"{prefix}=2/3"
        for flags in [(short,), ("--stakes=1/3", short), (short, "--stakes=1/3")]:
            code = run(root, "pass", "pass", "--plan-only", *flags)
            assert_refused_before_launch(root, code, capsys, f"unrecognized arguments: {short}")
    assert run(root, "pass", "pass", "--plan-only", "--stakes=1/3", "--stakes=2/3") == 0
    assert load_rule(root / "rule.yaml").stakes == ("2/3",)


@pytest.mark.parametrize(
    ("stake", "margin"), [("1/3012", "1/10"), ("1/9999", "1/10"), ("1/4,1/2", "1/99999")]
)
def test_check_change_refuses_unreachable_automatic_cap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], stake: str, margin: str
) -> None:
    root = tmp_path / "campaign"
    assert (
        run(root, "pass", "pass", "--stakes", stake, "--margin", margin, "--plan-only", n=13) == 3
    )
    output = capsys.readouterr().out
    assert (
        "no cap within 100000 pairs lets an all-ties candidate pass "
        f"with stakes {stake} at margin {margin}" in output
    )
    if stake == "1/3012":
        assert "100000 pairs required" in output
        assert "last legal complete round is 7692 (99996 pairs)" in output
        assert calls(root) == [[0, "baseline"]]
    else:
        assert not (root.parent / "calls.jsonl").exists()
    assert not (root / "rule.yaml").exists()
