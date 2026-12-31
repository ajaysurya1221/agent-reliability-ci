"""Record 0030 on the command line: registration, campaign, replay and every refusal."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path

import pytest
import yaml

from arci import change
from arci.change_interval import (
    IntervalDecision,
    IntervalRule,
    IntervalState,
    assumptions,
    render_interval,
    smallest_rounds,
)
from arci.change_manifest import verify_manifest
from arci.change_rule import scope_line
from arci.cli import main
from arci.outcomes import load_registered_rule
from arci.schema import Verdict
from arci.suite_schedule import arm_order

SCRIPT = Path(__file__).with_name("fake_command.py").resolve()
Capture = pytest.CaptureFixture[str]

PLAN_50_5 = [
    "arci check-change plan: 50 tasks, 5 rounds, at most 11 launches including discovery.",
    "Interval rule (arci-change/3): block above 2.0 points, pass below 5.0 "
    "points, stake 24/64, 50 tasks, 5 planned rounds.",
    "Earliest BLOCK: round 1 (all losses).",
    "Earliest PASS: round 1 (all gains).",
    "PASS with all ties: round 4. These are extremes, not estimates.",
    "Errored pairs: with all other pairs tied, PASS is still reached by round 5 with at most "
    "2 errored pairs. More than 3 errored pairs end the campaign in ERROR.",
]


def command(mode: str, n: int) -> str:
    return shlex.join([sys.executable, str(SCRIPT), mode, str(n), "--junitxml={out}"])


def arguments(
    root: Path, mode: str = "pass", *extra: str, fmt: str = "csv", n: int = 50
) -> list[str]:
    return [
        "check-change",
        "--baseline",
        command("pass", n),
        "--candidate",
        command(mode, n),
        "--out-dir",
        str(root),
        "--format",
        fmt,
        *extra,
    ]


def run(root: Path, mode: str = "pass", *extra: str, fmt: str = "csv", n: int = 50) -> int:
    return main(arguments(root, mode, "--rule", "interval", *extra, fmt=fmt, n=n))


def calls(root: Path) -> list[list[str | int]]:
    path = root.parent / "calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def looks(root: Path) -> list[IntervalDecision]:
    result: list[IntervalDecision] = []
    for path in sorted(root.glob("round-*/decision.json")):
        decision = IntervalDecision.model_validate_json(path.read_bytes())
        assert decision.validate_seal()
        result.append(decision)
    return result


def replay(root: Path, dest: Path, k: int, *options: str, ext: str = "csv") -> int:
    return main(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            *(str(root / f"round-{i:03d}/baseline.snapshot.{ext}") for i in range(1, k + 1)),
            "--candidate",
            *(str(root / f"round-{i:03d}/candidate.snapshot.{ext}") for i in range(1, k + 1)),
            "--json",
            str(dest),
            *options,
        ]
    )


def assert_replays(root: Path, tmp_path: Path, ext: str = "csv") -> None:
    """Acceptance item 9: arci verdict gives the sealed record of every round end."""
    paths = sorted(root.glob("round-*/decision.json"))
    assert paths
    for i, path in enumerate(paths):
        sealed = IntervalDecision.model_validate_json(path.read_bytes())
        # Without the predecessor only the seal and the link to it may differ.
        alone = tmp_path / f"alone-{i}.json"
        assert replay(root, alone, i + 1, ext=ext) == sealed.exit_code
        drop = {"record_sha256", "previous_sha256"}
        assert IntervalDecision.model_validate_json(alone.read_bytes()).model_dump(
            exclude=drop
        ) == sealed.model_dump(exclude=drop)
        # With it, and the same snapshot paths, the record is the same bytes.
        chained = tmp_path / f"chained-{i}.json"
        previous = ["--previous", str(paths[i - 1])] if i else []
        assert replay(root, chained, i + 1, *previous, ext=ext) == sealed.exit_code
        assert chained.read_bytes() == path.read_bytes()


def verdict_section(root: Path) -> list[str]:
    lines = (root / "verdict.txt").read_text().splitlines()
    return lines[lines.index("arci check-change verdict") :]


def test_block_campaign_registration_output_and_replay(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, "lose10", "--max-rounds", "5") == 1
    out = capsys.readouterr().out
    assert out.splitlines()[: len(PLAN_50_5)] == PLAN_50_5

    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, IntervalRule)
    assert rule.fixed_before_runs and rule.suite_id == "imported-outcomes"
    assert (rule.block_above, rule.pass_below, rule.stake_64ths) == ("1/50", "1/20", 24)
    assert (rule.max_rounds, rule.max_errored_pairs, len(rule.tasks)) == (5, 3, 50)
    assert yaml.safe_load((root / "rule.yaml").read_text()) == rule.rule_fields()
    digest = rule.digest()
    assert (root / "rule.sha256").read_text() == digest + "\n"
    assert json.loads((root / "plan.json").read_text()) == {
        "baseline": command("pass", 50),
        "candidate": command("lose10", 50),
        "format": "csv",
        "rule": "interval",
        "block_above": "1/50",
        "pass_below": "1/20",
        "stake_64ths": 24,
        "max_rounds": 5,
        "timeout_seconds": 600.0,
        "tasks": list(rule.tasks),
        "rule_sha256": digest,
        "arm_order": [list(arm_order(digest, 0, r)) for r in range(1, 6)],
        "budget": {},
    }

    history = looks(root)
    assert [d.verdict for d in history] == [Verdict.INCONCLUSIVE, Verdict.BLOCK]
    last = history[-1]
    assert last.rule == rule and last.rule_sha256 == digest
    assert last.previous_sha256 == history[0].record_sha256
    state = IntervalState(rule)
    assert last.history == (state.advance(10, 40, 0, 0), state.advance(10, 40, 0, 0))
    assert (last.stopped_at_round, last.last_round_evaluated, last.exit_code) == (2, 2, 1)
    # Discovery is not scored, and no launch follows the decision.
    assert sorted(calls(root)) == sorted(
        [[0, "baseline"], *([r, arm] for r in (1, 2) for arm in ("baseline", "candidate"))]
    )
    assert all(Path(i.path).parent.name != "discovery" for i in last.inputs)

    section = verdict_section(root)
    rendered = render_interval(last).splitlines()
    assert section[1 : 1 + len(rendered)] == rendered
    assert section[1:8] == [
        "VERDICT: BLOCK (exit 1)",
        scope_line(50),
        "95% interval for the mean pass-rate loss (old minus new): 6.5 to 32.5 points.",
        PLAN_50_5[1],
        "Mean loss is above the registered block margin of 2.0 points: the lower limit reached "
        "6.5 points.",
        f"Rule SHA-256: {digest}",
        "Evaluated through round 2 of 5. Limits include earlier complete round ends.",
    ]
    assert "Old version passed 100 of 100 task runs. New version passed 80 of 100." in section
    assert "Absolute passes: baseline 100, candidate 80." in section
    assert "  task-9: 2 losses" in section and "  task-10: 2 losses" not in section
    assert "\n".join(section).count("VERDICT:") == 1
    text = "\n".join(section)
    assert assumptions() + f"\nFiles in {root}:\n" in text
    assert "allowed loss" not in text and "margin 1/10" not in text
    assert out.endswith((root / "verdict.txt").read_text())
    # The version-2 campaign format: provenance, budget summary and the sealed inventory.
    assert (root / "provenance.json").is_file() and "Budget summary: " in text
    manifest = verify_manifest(root)
    assert (manifest.verdict_line, manifest.stop_reason) == ("VERDICT: BLOCK (exit 1)", "crossing")

    assert_replays(root, tmp_path)


def test_pass_campaign_and_replay(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "5") == 0
    history = looks(root)
    assert [d.verdict for d in history] == [*[Verdict.INCONCLUSIVE] * 3, Verdict.PASS]
    assert history[-1].stopped_at_round == 4 and len(calls(root)) == 9
    section = verdict_section(root)
    assert section[1:6] == [
        "VERDICT: PASS (exit 0)",
        scope_line(50),
        "95% interval for the mean pass-rate loss (old minus new): -5.0 to 5.0 points.",
        PLAN_50_5[1],
        "Mean loss is below the registered pass margin of 5.0 points: the upper limit reached "
        "5.0 points.",
    ]
    assert any(line.startswith("Warning: identical outcomes") for line in section)
    assert verify_manifest(root).stop_reason == "crossing"
    assert_replays(root, tmp_path)


def test_inconclusive_at_the_cap_and_replay(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "lose2", "--max-rounds", "5") == 2
    history = looks(root)
    assert [d.verdict for d in history] == [Verdict.INCONCLUSIVE] * 5
    assert len(calls(root)) == 11
    section = verdict_section(root)
    assert section[1:4] == [
        "VERDICT: INCONCLUSIVE (exit 2)",
        scope_line(50),
        "95% interval for the mean pass-rate loss (old minus new): -1.0 to 9.0 points.",
    ]
    assert section[5] == (
        "No decision: the lower limit has not reached 2.0 points and the upper limit has not "
        "reached 5.0 points."
    )
    assert verify_manifest(root).stop_reason == "cap"
    assert_replays(root, tmp_path)


def test_error_campaign_and_replay(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    # Round 1 of the candidate: one task missing and nine errored, above the 3 allowed.
    assert run(root, "errors10", "--max-rounds", "5") == 3
    (decision,) = looks(root)
    assert decision.verdict is Verdict.ERROR and decision.stopped_at_round == 0
    assert decision.history[0].errored_pairs == 10
    assert len(calls(root)) == 3
    section = verdict_section(root)
    assert section[1] == "VERDICT: ERROR (exit 3)"
    assert section[4] == "errored pairs exceed max_errored_pairs"
    manifest = verify_manifest(root)
    assert (manifest.verdict_line, manifest.stop_reason) == ("VERDICT: ERROR (exit 3)", "error")
    assert_replays(root, tmp_path)


def test_errored_pairs_within_the_limit_only_widen(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "errors3", "--max-rounds", "5") == 2
    history = looks(root)
    assert [look.errored_pairs for look in history[-1].history] == [3] * 5
    clean = IntervalState(history[-1].rule or pytest.fail("no rule"))
    for look in history[-1].history:
        other = clean.advance(0, 50, 0, 0)
        assert look.lo <= other.lo and look.hi >= other.hi
    assert_replays(root, tmp_path)


def test_a_changed_rule_or_history_is_refused_on_replay(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "lose10", "--max-rounds", "5") == 1
    first = root / "round-001/decision.json"
    raw = json.loads(first.read_bytes())
    raw["history"][0]["losses"] = 9
    raw["history"][0]["ties"] = 41
    forged = tmp_path / "forged.json"
    forged.write_text(IntervalDecision.create(**raw).model_dump_json())
    assert replay(root, tmp_path / "a.json", 2, "--previous", str(forged)) == 3
    rule = yaml.safe_load((root / "rule.yaml").read_text())
    for name, value in (("stake_64ths", 23), ("max_errored_pairs", 4), ("margin", "1/10")):
        (root / "rule.yaml").write_text(yaml.safe_dump({**rule, name: value}, sort_keys=False))
        assert replay(root, tmp_path / f"{name}.json", 2) == 3
        record = IntervalDecision.model_validate_json((tmp_path / f"{name}.json").read_bytes())
        assert record.verdict is Verdict.ERROR and record.rule is None
    (root / "rule.yaml").write_text(yaml.safe_dump({**rule, "pass_below": "3/50"}, sort_keys=False))
    assert replay(root, tmp_path / "b.json", 2, "--previous", str(first)) == 3


def test_replay_prints_the_interval_and_writes_markdown(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, "lose10", "--max-rounds", "5") == 1
    capsys.readouterr()
    markdown = tmp_path / "report.md"
    assert replay(root, tmp_path / "r.json", 2, "--markdown", str(markdown)) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        "VERDICT: BLOCK (exit 1)\n"
        f"{scope_line(50)}\n"
        "95% interval for the mean pass-rate loss (old minus new): 6.5 to 32.5 points.\n"
    )
    assert assumptions() in out and assumptions() in markdown.read_text()


def test_plan_only_stops_after_the_plan_check(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "5", "--plan-only") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[: len(PLAN_50_5)] == PLAN_50_5
    assert lines[len(PLAN_50_5)] == "Launch record (discovery excluded from scoring):"
    assert not any(line.startswith("VERDICT") for line in lines)
    assert calls(root) == [[0, "baseline"]]
    assert not list(root.glob("round-*"))
    assert isinstance(load_registered_rule(root / "rule.yaml"), IntervalRule)
    assert "margin" not in json.loads((root / "plan.json").read_text())
    manifest = verify_manifest(root)
    assert (manifest.verdict_line, manifest.stop_reason) == ("", "plan only")


def test_plan_printout_follows_the_margins_and_the_suite(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    options = ("--block-above", "0", "--pass-below", "0.03", "--max-rounds", "9")
    assert run(root, "pass", *options, "--plan-only") == 0
    lines = capsys.readouterr().out.splitlines()
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, IntervalRule)
    assert (rule.block_above, rule.pass_below, rule.stake_64ths) == ("0", "3/100", 18)
    floors = rule.floors()
    assert lines[1] == (
        "Interval rule (arci-change/3): block above 0.0 points, pass below 3.0 "
        "points, stake 18/64, 50 tasks, 9 planned rounds."
    )
    assert lines[4] == (
        f"PASS with all ties: round {floors['never_differs_pass_round']}. "
        "These are extremes, not estimates."
    )
    assert f"at most {floors['errored_headroom']} errored pairs" in lines[5]
    plan = json.loads((root / "plan.json").read_text())
    assert (plan["block_above"], plan["pass_below"], plan["stake_64ths"]) == ("0", "3/100", 18)


PRE_DISCOVERY = [
    # Refusal 1: options of rules 1 and 2.
    (["--max-rounds", "5", "--margin", "1/10"], "--rule interval cannot be combined with --margin"),
    (["--max-rounds", "5", "--floor", "1/2"], "--rule interval cannot be combined with --floor"),
    (
        ["--max-rounds", "5", "--critical", "task-0"],
        "--rule interval cannot be combined with --critical",
    ),
    (
        ["--max-rounds", "5", "--critical-margin", "1/10"],
        "--rule interval cannot be combined with --critical-margin",
    ),
    (
        ["--max-rounds", "5", "--cluster", "round"],
        "--rule interval cannot be combined with --cluster round",
    ),
    (
        ["--margin", "1/10", "--floor", "1/2", "--cluster", "round"],
        "--rule interval cannot be combined with --margin, --floor, --cluster round",
    ),
    # Refusal 3.
    ([], "--rule interval requires --max-rounds"),
    (["--block-above", "1/300"], "--rule interval requires --max-rounds"),
    # Refusal 4.
    (["--max-rounds", "5", "--block-above", "1/300"], "--block-above must be a whole multiple"),
    (["--max-rounds", "5", "--pass-below", "0.0333"], "--pass-below must be a whole multiple"),
    # Given alone, a margin that conflicts with the default of the other names that default.
    (
        ["--max-rounds", "5", "--block-above", "1/20"],
        "--block-above must be below the default --pass-below 1/20",
    ),
    (
        ["--max-rounds", "5", "--pass-below", "1/200"],
        "--pass-below must be above the default --block-above 1/50",
    ),
    (
        ["--max-rounds", "5", "--pass-below", "1/50"],
        "--pass-below must be above the default --block-above 1/50",
    ),
    (
        ["--max-rounds", "5", "--block-above", "1/20", "--pass-below", "1/20"],
        "--block-above must be below --pass-below",
    ),
    # An empty value is refused. It is never replaced by the default.
    (["--max-rounds", "5", "--block-above", ""], "--block-above must be a rational or decimal"),
    (["--max-rounds", "5", "--pass-below", ""], "--pass-below must be a rational or decimal"),
    (
        ["--max-rounds", "5", "--block-above", "", "--pass-below", ""],
        "--block-above must be a rational or decimal",
    ),
    (
        ["--max-rounds", "5", "--block-above", "1/100", "--pass-below", ""],
        "--pass-below must be a rational or decimal",
    ),
    (
        ["--max-rounds", "5", "--block-above", "0.06", "--pass-below", "0.05"],
        "--block-above must be below --pass-below",
    ),
    (["--max-rounds", "5", "--block-above=-1/50"], "--block-above must be in [0, 1)"),
    (["--max-rounds", "5", "--pass-below", "1"], "--pass-below must be in [0, 1)"),
    (["--max-rounds", "5", "--pass-below", "five"], "--pass-below must be a rational or decimal"),
    (["--max-rounds", "5", "--block-above", "1/0"], "--block-above has zero denominator"),
    (["--max-rounds", "0", "--block-above", "1/300"], "--block-above must be a whole multiple"),
    # Refusal 5, before discovery.
    (["--max-rounds", "0"], "--max-rounds must be between 1 and 100000"),
    (["--max-rounds", "100001"], "--max-rounds must be between 1 and 100000"),
    # Refusal 8, checked right after refusal 1 and so before refusals 3, 4 and 5.
    (["--example"], "--rule interval cannot be combined with --example"),
    (["--same"], "--rule interval cannot be combined with --same"),
    (
        ["--max-rounds", "0", "--block-above", "1/300", "--example", "--same"],
        "--rule interval cannot be combined with --example or --same",
    ),
    (
        ["--margin", "1/10", "--example"],
        "--rule interval cannot be combined with --margin",
    ),
    (["--max-rounds", "8", "--example"], "--rule interval cannot be combined with --example"),
    (["--max-rounds", "8", "--same"], "--rule interval cannot be combined with --same"),
    (
        ["--max-rounds", "8", "--example", "--same"],
        "--rule interval cannot be combined with --example or --same",
    ),
]


@pytest.mark.parametrize("options,message", PRE_DISCOVERY)
def test_refusals_before_discovery(
    tmp_path: Path, capsys: Capture, options: list[str], message: str
) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", *options) == 3
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == ["arci check-change verdict", change.ERROR_SENTENCE]
    assert len(lines) == 3 and lines[2].startswith(message)
    assert not root.exists() and not calls(root)


@pytest.mark.parametrize(
    "options,message",
    [
        (["--block-above", "1/50"], "--block-above requires --rule interval"),
        (["--pass-below", "1/20"], "--pass-below requires --rule interval"),
        (
            ["--block-above", "1/50", "--pass-below", "1/20", "--max-rounds", "5"],
            "--block-above and --pass-below require --rule interval",
        ),
        (["--pass-below", "1/20", "--floor", "1/2"], "--pass-below requires --rule interval"),
        # An empty value is a given value.
        (["--block-above", ""], "--block-above requires --rule interval"),
        (["--pass-below", ""], "--pass-below requires --rule interval"),
    ],
)
def test_refusal_2_margins_without_the_rule(
    tmp_path: Path, capsys: Capture, options: list[str], message: str
) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", *options)) == 3
    assert capsys.readouterr().out.splitlines() == [
        "arci check-change verdict",
        change.ERROR_SENTENCE,
        message,
    ]
    assert not root.exists() and not calls(root)


def test_refusal_5_pair_budget_after_discovery(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "2001") == 3
    report = (root / "verdict.txt").read_text()
    assert (
        "--max-rounds 2001 on 50 tasks exceeds 100000 registered pairs (at most 2000 rounds)"
        in report
    )
    assert calls(root) == [[0, "baseline"]]
    assert not (root / "rule.yaml").exists() and not list(root.glob("round-*"))


@pytest.mark.parametrize(
    "n,options,smallest,stake",
    [
        (20, ["--max-rounds", "7"], 8, 32),
        (50, ["--max-rounds", "2"], 3, 32),
        (50, ["--max-rounds", "5", "--pass-below", "0.02", "--block-above", "0"], 20, 24),
    ],
)
def test_refusal_6_plan_check_names_the_smallest_cap(
    tmp_path: Path, capsys: Capture, n: int, options: list[str], smallest: int, stake: int
) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", *options, n=n) == 3
    lines = capsys.readouterr().out.splitlines()
    cap = options[1]
    assert lines[0].startswith(f"arci check-change plan: {n} tasks, {cap} rounds")
    assert f"stake {stake}/64" in lines[1]
    assert lines[4] == (
        "PASS with all ties: unreachable within cap. These are extremes, not estimates."
    )
    assert lines[5].startswith("Errored pairs: with all ties, PASS is not reached")
    assert lines[6:9] == [
        "arci check-change verdict",
        change.ERROR_SENTENCE,
        "VERDICT: ERROR (exit 3)",
    ]
    assert lines[9].startswith(f"--max-rounds {cap} cannot establish PASS below")
    assert lines[9].endswith(f"the smallest --max-rounds that can is {smallest}")
    assert smallest == smallest_rounds(n, 4 if "--pass-below" in options else 10)
    assert calls(root) == [[0, "baseline"]]
    assert not (root / "rule.yaml").exists() and not (root / "plan.json").exists()
    assert not list(root.glob("round-*"))


def test_smallest_cap_of_the_plan_check_is_accepted(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "8", "--plan-only", n=20) == 0
    assert "PASS with all ties: round 8." in (root / "verdict.txt").read_text()


def test_refusals_come_before_the_judge_check(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    labels = ["--judge-check", *(str(tmp_path / f"missing-{i}.jsonl") for i in range(3))]
    for options, message in (
        (["--margin", "1/10", "--max-rounds", "5"], "cannot be combined with --margin"),
        ([], "--rule interval requires --max-rounds"),
        (["--max-rounds", "5", "--block-above", "1/300"], "--block-above must be a whole"),
    ):
        assert run(root, "pass", *options, *labels) == 3
        out = capsys.readouterr().out
        assert message in out and "judge check" not in out
    assert main(arguments(root, "pass", "--block-above", "0", *labels)) == 3
    out = capsys.readouterr().out
    assert "--block-above requires --rule interval" in out and "judge check" not in out
    # Valid interval options: the judge check runs, refuses and no command starts.
    assert run(root, "pass", "--max-rounds", "5", *labels) == 3
    assert "the judge check could not be completed" in capsys.readouterr().out
    assert not root.exists() and not calls(root)


def test_launch_budget_stops_an_interval_campaign(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "5", "--max-launches", "3", "--provenance") == 2
    report = (root / "verdict.txt").read_text()
    assert "stopped by budget: launches" in report
    assert len(looks(root)) == 1 and len(calls(root)) == 3
    assert json.loads((root / "plan.json").read_text())["budget"] == {"max_launches": "3"}
    assert verify_manifest(root).stop_reason == "stopped by budget"
    assert_replays(root, tmp_path)


@pytest.mark.parametrize("fmt,ext", [("jsonl", "jsonl"), ("junit", "xml")])
def test_other_formats_and_cluster_none(tmp_path: Path, fmt: str, ext: str) -> None:
    root = tmp_path / "campaign"
    options = ("--max-rounds", "5", "--cluster", "none", "--timeout-seconds", "60")
    assert run(root, "lose10", *options, fmt=fmt) == 1
    plan = json.loads((root / "plan.json").read_text())
    assert (plan["format"], plan["timeout_seconds"], plan["rule"]) == (fmt, 60.0, "interval")
    assert_replays(root, tmp_path, ext=ext)


def test_default_out_dir_is_created_under_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    args = arguments(tmp_path, "pass", "--rule", "interval", "--max-rounds", "5", "--plan-only")
    position = args.index("--out-dir")
    del args[position : position + 2]
    assert main(args) == 0
    (root,) = (p for p in (tmp_path / "arci-changes").iterdir() if p.is_dir())
    assert isinstance(load_registered_rule(root / "rule.yaml"), IntervalRule)


def test_pilot_projection_is_refused_for_an_interval_campaign(
    tmp_path: Path, capsys: Capture
) -> None:
    root = tmp_path / "campaign"
    assert run(root, "lose2", "--max-rounds", "5") == 2
    capsys.readouterr()
    assert main(["plan", "change", "--pilot", str(root), "--max-rounds", "5"]) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "error: pilot projection is not available for the interval rule\n"


def test_without_the_rule_an_absent_margin_is_one_tenth(tmp_path: Path, capsys: Capture) -> None:
    """Refusal 1 needs an unset parser default; 1/10 still applies when --rule is absent."""
    outputs: list[str] = []
    for name, options in (("absent", ()), ("explicit", ("--margin", "1/10"))):
        root = tmp_path / name / "campaign"
        root.parent.mkdir()
        assert main(arguments(root, "pass", *options, n=20)) == 0
        outputs.append(capsys.readouterr().out.replace(str(root), "ROOT"))
        assert yaml.safe_load((root / "rule.yaml").read_text())["margin"] == "1/10"
        assert json.loads((root / "plan.json").read_text())["margin"] == "1/10"
    assert outputs[0] == outputs[1]
    files = [
        {
            str(p.relative_to(tmp_path / name)): p.read_bytes().replace(
                str(tmp_path / name).encode(), b"ROOT"
            )
            for p in (tmp_path / name / "campaign").rglob("*")
            # A launch prints its paths, and a decision seals the paths of its inputs.
            if p.is_file() and p.suffix != ".stdout" and p.name != "decision.json"
        }
        for name in ("absent", "explicit")
    ]
    assert files[0] == files[1] and "campaign/rule.yaml" in files[0]
    decisions = [
        [
            {
                key: value
                for key, value in json.loads(p.read_bytes()).items()
                if key not in ("record_sha256", "previous_sha256", "inputs")
            }
            for p in sorted((tmp_path / name / "campaign").glob("round-*/decision.json"))
        ]
        for name in ("absent", "explicit")
    ]
    assert decisions[0] == decisions[1] and len(decisions[0]) == 4
    # The function default is the same for callers that pass no margin.
    root = tmp_path / "direct"
    code = change.check_change(
        baseline=command("pass", 20),
        candidate=command("pass", 20),
        fmt="csv",
        margin=None,
        max_rounds=None,
        timeout_seconds=600,
        out_dir=str(root),
        plan_only=True,
    )
    assert code == 0
    assert yaml.safe_load((root / "rule.yaml").read_text())["margin"] == "1/10"


def test_help_lists_both_opt_in_rules_and_interval_options(capsys: Capture) -> None:
    with pytest.raises(SystemExit) as stopped:
        main(["check-change", "--help"])
    assert stopped.value.code == 0
    text = capsys.readouterr().out
    assert "--margin MARGIN       allowed mean loss as a rational\n" in text
    for option in (
        "--rule {interval,case-history,random-order,random-cases,low-disagreement}",
        "--block-above BLOCK_ABOVE",
        "--pass-below PASS_BELOW",
    ):
        assert option in text
    assert "1/10" not in text


def test_one_planned_round_is_singular(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "1", "--plan-only", n=150) == 0
    lines = capsys.readouterr().out.splitlines()
    # The first plan line is the released wording and keeps it.
    assert lines[0] == (
        "arci check-change plan: 150 tasks, 1 rounds, at most 3 launches including discovery."
    )
    assert lines[1] == (
        "Interval rule (arci-change/3): block above 2.0 points, pass below 5.0 "
        "points, stake 31/64, 150 tasks, 1 planned round."
    )


@pytest.mark.parametrize("option", ["--block-above", "--pass-below"])
def test_an_empty_margin_never_registers_the_default(tmp_path: Path, option: str) -> None:
    root = tmp_path / "campaign"
    assert run(root, "pass", "--max-rounds", "5", "--plan-only", option, "") == 3
    assert run(root, "pass", "--max-rounds", "5", "--plan-only", f"{option}=") == 3
    assert not root.exists() and not calls(root)


@pytest.mark.parametrize(
    "block,passed,block_reason,pass_reason",
    [
        ("0", "0.03", "block margin of 0.0 points", "pass margin of 3.0 points"),
        ("3/200", "1/8", "block margin of 1.5 points", "pass margin of 12.5 points"),
    ],
)
def test_reasons_give_the_margins_in_points(
    tmp_path: Path, block: str, passed: str, block_reason: str, pass_reason: str
) -> None:
    for mode, verdict, reason in (
        ("lose10", Verdict.BLOCK, f"Mean loss is above the registered {block_reason}: "),
        ("pass", Verdict.PASS, f"Mean loss is below the registered {pass_reason}: "),
    ):
        root = tmp_path / mode / "campaign"
        root.parent.mkdir()
        options = ("--max-rounds", "9", "--block-above", block, "--pass-below", passed)
        assert run(root, mode, *options) == (1 if verdict is Verdict.BLOCK else 0)
        last = looks(root)[-1]
        assert last.verdict is verdict and len(last.reasons) == 1
        assert last.reasons[0].startswith(reason) and last.reasons[0].endswith(" points.")
        assert last.reasons[0] in verdict_section(root)
        assert "1/" not in last.reasons[0] and "3/200" not in last.reasons[0]


def test_plan_and_rule_do_not_depend_on_how_the_default_margin_is_given(tmp_path: Path) -> None:
    """Without --rule, an absent --margin and --margin 1/10 register the same bytes."""
    written: list[tuple[bytes, bytes, bytes]] = []
    for name, options in (("absent", ()), ("explicit", ("--margin", "1/10"))):
        root = tmp_path / name / "campaign"
        root.parent.mkdir()
        assert main(arguments(root, "pass", *options, "--plan-only", n=20)) == 0
        written.append(
            (
                (root / "plan.json").read_bytes(),
                (root / "rule.yaml").read_bytes(),
                (root / "rule.sha256").read_bytes(),
            )
        )
        plan = json.loads(written[-1][0])
        assert plan["margin"] == "1/10" and "rule" not in plan and "block_above" not in plan
        assert yaml.safe_load(written[-1][1])["margin"] == "1/10"
    # The out-dir is not part of either file, so the bytes are compared as they are.
    assert written[0] == written[1]
    assert str(tmp_path).encode() not in written[0][0] + written[0][1]
