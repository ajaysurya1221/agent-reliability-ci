"""Record 0038: the warning list of tasks that got worse on their own, across all tasks."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from arci.change_interval import IntervalDecision
from arci.change_interval import render_replay as render_interval_replay
from arci.change_manifest import verify_manifest
from arci.change_report import build_report, markdown, verified_report
from arci.change_rule import (
    ChangeDecision,
    ChangeRule,
    digest,
    markdown_label,
    render_change,
    render_replay,
    task_warning,
)
from arci.change_rule import from_mapping as change_from_mapping
from arci.cli import main
from arci.outcome_report import escape_terminal
from arci.outcome_schema import OutcomeTaskCounts
from arci.outcomes import decide_change, decide_interval
from arci.per_task import CAVEAT, losses_to_flag, warning_lines, warning_markdown
from arci.schema import Verdict
from arci.suite_schema import SuiteCounts
from tests.unit.change.test_cli import run as run_default
from tests.unit.change.test_interval_campaign import run as run_interval
from tests.unit.change.test_interval_replay import LOSS, TIE, Round, rule_for, write
from tests.unit.change.test_interval_report import reseal

ROOT = Path(__file__).resolve().parents[3]
Capture = pytest.CaptureFixture[str]
HEADING = "Tasks that got worse on their own ("
MARKDOWN_HEADING = "### Tasks that got worse on their own"
NONE = "  None flagged."


def counts(task: str, losses: int, gains: int, ties: int = 0) -> OutcomeTaskCounts:
    return OutcomeTaskCounts(
        task_id=task,
        pairs=losses + gains + ties,
        baseline_successes=losses + ties,
        candidate_successes=gains + ties,
        counts=SuiteCounts(minus=losses, zero=ties, plus=gains, errored=0),
    )


def block(text: str) -> list[str]:
    """The warning lines of a transcript, from its heading through the caveat."""
    lines = text.splitlines()
    (start,) = [i for i, line in enumerate(lines) if line.startswith(HEADING)]
    end = lines.index(CAVEAT, start)
    return lines[start : end + 1]


# --- the lines -------------------------------------------------------------------------


def test_the_lines_say_what_was_flagged_and_what_could_be() -> None:
    # One win costs a lot: 13 losses and a win give e = 155.6, where 13 losses alone give 1170.
    six = [("a", 14, 0), ("b", 13, 1), ("c", 1, 1), ("d", 0, 0), ("e", 0, 3), ("f", 0, 0)]
    assert warning_lines(six, 14) == [
        "Tasks that got worse on their own (checked across all 6 tasks, false discovery "
        "rate at most 1 in 40):",
        "  a: 14 losses, 0 wins",
        "  b: 13 losses, 1 win",
        "One task alone needs at least 11 losses and no win to be flagged among 6 tasks; "
        "14 rounds were evaluated.",
        CAVEAT,
    ]
    ninety_six = [(f"t{i:03d}", 5 if i < 3 else 0, 0) for i in range(96)]
    assert warning_lines(ninety_six, 5) == [
        "Tasks that got worse on their own (checked across all 96 tasks, false discovery "
        "rate at most 1 in 40):",
        NONE,
        "One task alone needs at least 15 losses and no win to be flagged among 96 tasks; "
        "5 rounds were evaluated, so no task could have been flagged in this run.",
        CAVEAT,
    ]
    one = warning_lines([("only-task", 1, 0)], 1)
    assert one[0].startswith("Tasks that got worse on their own (checked across the 1 task,")
    assert one[2] == (
        "One task alone needs at least 8 losses and no win to be flagged among 1 task; "
        "1 round was evaluated, so no task could have been flagged in this run."
    )
    assert NONE in warning_lines([("a", 11, 1), *six[1:]], 14)
    for lines in (warning_lines(six, 14), warning_lines(ninety_six, 5), one):
        assert 4 <= len(lines) <= 6
        assert all(line.isascii() and "\n" not in line for line in lines)
        # Never a verdict, a budget summary or a refusal: the readers of a transcript
        # look for those by their first words.
        assert not any(
            line.startswith(("VERDICT:", "Budget summary: ", "ERROR", "--")) for line in lines
        )


def test_two_tasks_that_lose_together_need_fewer_losses_each() -> None:
    def two(losses: int) -> list[tuple[str, int, int]]:
        return [("a", losses, 0), ("b", losses, 0), *((f"t{i}", 0, 0) for i in range(4))]

    # Among 6 tasks, two need 10 losses each (bar 6 * 40 / 2 = 120); one alone needs 11.
    alone = "One task alone needs at least 11 losses and no win to be flagged among 6 tasks; "
    assert warning_lines(two(9), 9)[1:3] == [
        NONE,
        alone + "9 rounds were evaluated, so in this run a task could be flagged only as one "
        "of at least 3 flagged tasks.",
    ]
    # e(10, 0) = 2047/11 clears 120 but not 240: two can be flagged together, one cannot.
    assert warning_lines(two(10), 10)[1:4] == [
        "  a: 10 losses, 0 wins",
        "  b: 10 losses, 0 wins",
        alone + "10 rounds were evaluated, so in this run a task could be flagged only as one "
        "of at least 2 flagged tasks.",
    ]
    assert NONE in warning_lines([("a", 10, 0), *((f"t{i}", 0, 0) for i in range(5))], 10)
    assert warning_lines(two(7), 7)[1:3] == [
        NONE,
        alone + "7 rounds were evaluated, so no task could have been flagged in this run.",
    ]


@pytest.mark.parametrize("tasks", [1, 2, 6, 20, 96])
def test_the_power_line_never_contradicts_the_list(tasks: int) -> None:
    # Below 8 rounds no e-value reaches 40, the bar for flagging all K tasks together, so
    # nothing can be flagged for any K. Between 8 rounds and the number one task alone needs,
    # e-BH can still flag a group, and the line gives the smallest group the run allowed.
    assert losses_to_flag(1) == 8
    needed = losses_to_flag(tasks)
    for rounds in range(1, needed + 3):
        sizes: set[int] = set()
        powers: set[str] = set()
        for losing in range(tasks + 1):
            rows = [(f"t{i}", rounds if i < losing else 0, 0) for i in range(tasks)]
            lines = warning_lines(rows, rounds)
            items = lines[1:-2]
            sizes.add(0 if items == [NONE] else len(items))
            powers.add(lines[-2])
            if items != [NONE]:
                assert "no task could" not in lines[-2]
        # The line depends on the rounds and the number of tasks alone.
        (power,) = powers
        if rounds < 8:
            assert power.endswith(", so no task could have been flagged in this run.")
            assert sizes == {0}
        elif rounds < needed:
            assert power.endswith(" flagged tasks.") and "could have been" not in power
            # The stated smallest group is exactly the smallest list the run produces.
            group = int(power.rsplit(" at least ", 1)[1].split()[0])
            assert min(sizes - {0}) == group > 1
        else:
            assert power.endswith(f"{rounds} rounds were evaluated.")
            assert 1 in sizes
    # A campaign has one pair per task and round. A count above the rounds, which no campaign
    # writes, is never called impossible next to the task it flags.
    assert warning_lines([("a", 20, 0)], 5)[1:3] == [
        "  a: 20 losses, 0 wins",
        "One task alone needs at least 8 losses and no win to be flagged among 1 task; "
        "5 rounds were evaluated.",
    ]


def test_task_ids_are_escaped_where_they_are_printed() -> None:
    hostile = "-x|<b>`y\x1b[2J\\z"
    tasks = (counts(hostile, 12, 0), *(counts(f"t{i}", 0, 0, 12) for i in range(5)))
    terminal = task_warning(tasks, 12, Verdict.PASS)
    assert terminal[1] == f"  {escape_terminal(hostile)}: 12 losses, 0 wins"
    assert "\x1b" not in "\n".join(terminal)
    md = task_warning(tasks, 12, Verdict.PASS, markdown_label)
    assert md[1] == f"  {markdown_label(hostile)}: 12 losses, 0 wins"
    assert not re.search(r"[|<>`\x1b]", md[1]) and md[1].startswith("  &#45;x")
    section = warning_markdown(
        [(t.task_id, t.counts.minus, t.counts.plus) for t in tasks], 12, label=markdown_label
    )
    assert section[:4] == [
        MARKDOWN_HEADING,
        "",
        "Checked across all 6 tasks, false discovery rate at most 1 in 40.",
        "",
    ]
    assert section[4] == f"- {markdown_label(hostile)} (12 losses, 0 wins)"
    assert section[-1] == CAVEAT


def test_nothing_for_error_or_before_a_round() -> None:
    tasks = (counts("a", 12, 0), counts("b", 0, 0))
    assert task_warning(tasks, 12, Verdict.ERROR) == []
    assert task_warning(tasks, 0, Verdict.INCONCLUSIVE) == []
    assert task_warning((), 3, Verdict.BLOCK) == []
    for verdict in (Verdict.PASS, Verdict.BLOCK, Verdict.INCONCLUSIVE):
        assert task_warning(tasks, 12, verdict)[0].startswith(HEADING)


# --- replays: arci verdict on arci-change/2 and arci-change/3 ---------------------------


HOSTILE = "-x|<b>y"


def two_of_six(rounds: int) -> list[Round]:
    """Six tasks, two of them lost in every round and the other four tied."""
    cell: Round = {f"t{i:03d}": TIE for i in range(5)} | {"t000": LOSS, HOSTILE: LOSS}
    return [dict(cell) for _ in range(rounds)]


def six_rule() -> ChangeRule:
    return change_from_mapping(
        dict(
            schema_version="arci-change/2",
            suite_id="suite",
            tasks=[HOSTILE, *(f"t{i:03d}" for i in range(5))],
            margin="1/2",
            fixed_before_runs=True,
            max_rounds=30,
            cluster="none",
            critical=[],
            floor=None,
            critical_margin="0",
        )
    )


def test_rule_2_replay_prints_the_warning_before_the_conditions(tmp_path: Path) -> None:
    rule = six_rule()
    baseline, candidate = write(tmp_path, two_of_six(13))
    decision = decide_change(rule, baseline, candidate)
    assert decision.verdict is Verdict.PASS and decision.last_round_evaluated == 13
    text = render_replay(decision)
    lines = block(text)
    assert lines[1:3] == [f"  {HOSTILE}: 13 losses, 0 wins", "  t000: 13 losses, 0 wins"]
    assert text.index(CAVEAT) < text.index("Conditions for the campaign bound:")
    # render_change itself is the block check-change prints before its launch record.
    assert HEADING not in render_change(decision)
    md = render_replay(decision, markdown=True)
    assert f"  {markdown_label(HOSTILE)}: 13 losses, 0 wins" in md.splitlines()
    # Printed, never sealed.
    assert decision.validate_seal()
    assert "worse on their own" not in decision.model_dump_json()


def test_rule_2_replay_without_a_round_or_with_an_error_prints_nothing(tmp_path: Path) -> None:
    rule = six_rule()
    early = ChangeDecision.create(
        rule=rule,
        rule_sha256=digest(rule),
        rounds_registered=30,
        verdict=Verdict.INCONCLUSIVE,
        exit_code=2,
        reasons=("no rounds",),
    )
    errored: Round = {task: ("pass", "error") for task in rule.tasks}
    baseline, candidate = write(tmp_path, [errored] * (rule.max_errored_pairs // 6 + 2))
    failed = decide_change(rule, baseline, candidate)
    assert failed.verdict is Verdict.ERROR and failed.history
    for decision in (early, failed):
        for md in (False, True):
            assert HEADING not in render_replay(decision, markdown=md)


def test_rule_3_replay_prints_the_warning(tmp_path: Path) -> None:
    rule = rule_for(50, 14)
    tasks = rule.tasks
    cells: list[Round] = [
        {task: TIE for task in tasks} | {tasks[0]: LOSS, tasks[1]: LOSS} for _ in range(14)
    ]
    baseline, candidate = write(tmp_path, cells)
    decision = decide_interval(rule, baseline, candidate)
    assert decision.verdict is Verdict.INCONCLUSIVE and decision.last_round_evaluated == 14
    lines = block(render_interval_replay(decision))
    assert lines[1:3] == [f"  {tasks[0]}: 14 losses, 0 wins", f"  {tasks[1]}: 14 losses, 0 wins"]
    errored = IntervalDecision.create(
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=14,
        verdict=Verdict.ERROR,
        exit_code=3,
        reasons=("bad",),
    )
    assert HEADING not in render_interval_replay(errored)
    assert "worse on their own" not in decision.model_dump_json()


# --- real campaigns --------------------------------------------------------------------

# name: (how to run it, its exit code, its rounds, the tasks it flags)
FLAG = ("task-0", "task-1")
RUNS: dict[str, tuple[Callable[[Path], int], int, int, tuple[str, ...]]] = {
    # Two of six tasks lose every round. The mean loss is 1/3, under a margin of 1/2, so
    # the default rule passes at round 13: the warning still names both tasks.
    "default": (
        lambda root: run_default(
            root, "pass", "lose2", "--margin", "1/2", "--max-rounds", "30", n=6
        ),
        0,
        13,
        FLAG,
    ),
    "rule-2": (
        lambda root: run_default(
            root, "pass", "lose2", "--margin", "1/2", "--max-rounds", "30", "--cluster", "none", n=6
        ),
        0,
        13,
        FLAG,
    ),
    "interval": (lambda root: run_interval(root, "lose2", "--max-rounds", "14"), 2, 14, FLAG),
    "default-pass": (lambda root: run_default(root, "pass", "pass", n=6), 0, 14, ()),
    "default-short": (
        lambda root: run_default(root, "pass", "lose2", "--max-rounds", "30", n=6),
        1,
        9,
        (),
    ),
    "interval-error": (lambda root: run_interval(root, "errors10", "--max-rounds", "5"), 3, 1, ()),
}
DECIDED = ("default", "rule-2", "interval", "default-pass", "default-short")
Campaigns = Callable[[str], Path]


@pytest.fixture(scope="module")
def campaigns(tmp_path_factory: pytest.TempPathFactory) -> Campaigns:
    made: dict[str, Path] = {}

    def campaign(name: str) -> Path:
        if name not in made:
            how, code, _, _ = RUNS[name]
            root = tmp_path_factory.mktemp(name) / "campaign"
            assert how(root) == code
            made[name] = root
        return made[name]

    return campaign


def report(root: Path, folder: Path, *options: str) -> tuple[int, str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = folder / "report.json", folder / "report.md"
    code = main(
        ["change-report", str(root), "--json", str(paths[0]), "--markdown", str(paths[1]), *options]
    )
    return code, paths[0].read_text(), paths[1].read_text()


def section(text: str) -> list[str]:
    lines = text.splitlines()
    start = lines.index(MARKDOWN_HEADING)
    end = lines.index(CAVEAT, start)
    return lines[start : end + 1]


@pytest.mark.parametrize("name", DECIDED)
def test_a_campaign_prints_the_warning_after_the_lost_tasks(
    campaigns: Campaigns, name: str, tmp_path: Path
) -> None:
    root = campaigns(name)
    _, code, rounds, flagged = RUNS[name]
    transcript = (root / "verdict.txt").read_text()
    lines = block(transcript)
    tasks = 50 if name.startswith("interval") else 6
    items = [f"  {task}: {rounds} losses, 0 wins" for task in flagged] or [NONE]
    assert lines[1:-2] == items
    needed = losses_to_flag(tasks)
    assert lines[-2].startswith(f"One task alone needs at least {needed} losses ")
    # 13 and 14 rounds reach what one task alone needs; 9 rounds among 6 tasks allow a
    # group of 3 at the smallest (e(9, 0) = 1023/10, and 6 * 40 / 102.3 is above 2).
    clause = (
        "."
        if rounds >= needed
        else ", so in this run a task could be flagged only as one of at least 3 flagged tasks."
    )
    assert rounds >= needed or (name, tasks, rounds) == ("default-short", 6, 9)
    assert lines[-2].endswith(f"{rounds} rounds were evaluated{clause}")
    assert transcript.count(HEADING) == 1
    all_lines = transcript.splitlines()
    at = all_lines.index(lines[0])
    if "Tasks lost in two or more rounds:" in all_lines:
        lost = all_lines.index("Tasks lost in two or more rounds:")
        assert at > lost and all(line.startswith("  ") for line in all_lines[lost + 1 : at])
    # The verdict does not change, and nothing stored holds the warning.
    assert f"VERDICT: {('PASS', 'BLOCK', 'INCONCLUSIVE')[code]} (exit {code})" in all_lines
    for path in root.rglob("*"):
        if path.is_file() and path.name != "verdict.txt":
            assert b"worse on their own" not in path.read_bytes(), path
    if (root / "manifest.json").exists():
        assert verify_manifest(root).verdict_line.startswith("VERDICT: ")
    # The change report gives it as its own section, never in the JSON.
    got, data, text = report(root, tmp_path / "report")
    assert got == code
    assert "worse on their own" not in data and "flagged" not in data
    found = section(text)
    items = [f"- {task} ({rounds} losses, 0 wins)" for task in flagged] or ["None flagged."]
    assert found[4:-3] == items
    assert found[-2] == lines[-2]
    md = text.splitlines()
    assert md.index("### Tasks lost in two or more rounds") < md.index(MARKDOWN_HEADING)
    assert text.count(MARKDOWN_HEADING) == 1
    # Redacted task IDs stay redacted in the warning too.
    _, _, redacted = report(root, tmp_path / "redacted", "--redact-task-ids")
    assert "- task-0 (" not in redacted
    if flagged:
        assert section(redacted)[4:6] == [
            f"- task-001 ({rounds} losses, 0 wins)",
            f"- task-002 ({rounds} losses, 0 wins)",
        ]
    # build_report alone, and the Markdown without the counts, are as before.
    built, tasks_counts = verified_report(root)
    assert built == build_report(root)
    assert MARKDOWN_HEADING not in markdown(built)
    assert markdown(built, tasks_counts) == text


def test_stdout_and_the_transcript_agree(campaigns: Campaigns, capsys: Capture) -> None:
    root = campaigns("rule-2")
    capsys.readouterr()
    again = root.parent / "again"
    assert RUNS["rule-2"][0](again) == 0
    out = capsys.readouterr().out
    assert block(out) == block((again / "verdict.txt").read_text())


def test_no_warning_for_an_error(campaigns: Campaigns, tmp_path: Path) -> None:
    root = campaigns("interval-error")
    transcript = (root / "verdict.txt").read_text()
    assert "VERDICT: ERROR (exit 3)" in transcript
    assert HEADING not in transcript
    got, data, text = report(root, tmp_path / "report")
    assert got == 3
    assert MARKDOWN_HEADING not in text and "worse on their own" not in data


def test_no_warning_before_an_evaluated_round(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run_interval(root, "pass", "--max-rounds", "5", "--max-launches", "1") == 2
    assert HEADING not in (root / "verdict.txt").read_text()
    got, _, text = report(root, tmp_path / "report")
    assert got == 2 and MARKDOWN_HEADING not in text


@pytest.mark.parametrize("name", ["rule-2", "interval"])
def test_arci_verdict_prints_the_warning_on_replay(
    campaigns: Campaigns, name: str, tmp_path: Path, capsys: Capture
) -> None:
    root = campaigns(name)
    _, code, rounds, flagged = RUNS[name]
    k = len(list(root.glob("round-*/decision.json")))
    capsys.readouterr()
    md = tmp_path / "replay.md"
    got = main(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            *(str(root / f"round-{i:03d}/baseline.snapshot.csv") for i in range(1, k + 1)),
            "--candidate",
            *(str(root / f"round-{i:03d}/candidate.snapshot.csv") for i in range(1, k + 1)),
            "--json",
            str(tmp_path / "replay.json"),
            "--markdown",
            str(md),
        ]
    )
    assert got == code
    expected = block((root / "verdict.txt").read_text())
    assert block(capsys.readouterr().out) == expected
    assert block(md.read_text()) == expected
    assert "worse on their own" not in (tmp_path / "replay.json").read_text()
    assert [f"  {task}: {rounds} losses, 0 wins" for task in flagged] == expected[1:3]


def test_check_change_example_prints_the_warning_twice(tmp_path: Path, capsys: Capture) -> None:
    capsys.readouterr()
    assert main(["check-change", "--example", "--out-dir", str(tmp_path / "example")]) == 1
    out = capsys.readouterr().out
    assert block(out) == [
        "Tasks that got worse on their own (checked across all 20 tasks, false discovery "
        "rate at most 1 in 40):",
        NONE,
        "One task alone needs at least 13 losses and no win to be flagged among 20 tasks; "
        "1 round was evaluated, so no task could have been flagged in this run.",
        CAVEAT,
    ]
    assert section(out)[4] == "None flagged."


# --- campaigns written by 3.9.0 -----------------------------------------------------------


def strip_warning(root: Path) -> None:
    """Make the transcript 3.9.0 would have written: no warning lines."""
    transcript = root / "verdict.txt"
    text = transcript.read_text()
    lines = block(text)
    assert text.count("\n".join(lines) + "\n") == 1
    transcript.write_text(text.replace("\n".join(lines) + "\n", ""))


@pytest.mark.parametrize("name", ["default", "rule-2", "interval", "default-pass"])
def test_a_campaign_without_the_warning_still_verifies(
    campaigns: Campaigns, name: str, tmp_path: Path
) -> None:
    old = tmp_path / "old"
    shutil.copytree(campaigns(name), old)
    expected = report(old, tmp_path / "new-report")
    strip_warning(old)
    if (old / "manifest.json").exists():
        reseal(old)
        assert verify_manifest(old).verdict_line.startswith("VERDICT: ")
    assert "worse on their own" not in (old / "verdict.txt").read_text()
    # Same exit status, same JSON, same Markdown: nothing reads the lines back.
    assert report(old, tmp_path / "old-report") == expected
    assert expected[0] == RUNS[name][1]


# --- the stored plugin comparisons of 30 Nov 2026 ----------------------------------------

PLUGIN = ROOT / "docs/results/plugin-eval-2026-11-30"


def plugin_counts(name: str) -> tuple[int, list[tuple[str, int, int]]]:
    """(rounds, per-task counts) from a printed report's task table.

    The table lists the tasks the new version lost at least once or that errored. The
    other cases of the suite had no loss; a win there would lower its e-value, so they are
    counted with none, which cannot change what is flagged.
    """
    text = (PLUGIN / name).read_text()
    rounds = int(re.findall(r"^\| (\d+) \| \d+ \|", text, re.M)[-1])
    rows = re.findall(
        r"^\| ([a-z-]+) \| \d+ \| \d+ \| \d+ \| (\d+) \| \d+ \| (\d+) \| 0 \|$", text, re.M
    )
    listed = {task: (int(minus), int(plus)) for task, minus, plus in rows}
    cases = sorted(
        p.name for p in (ROOT / "examples/plugin_eval/verdict-explainer-v1/evals").iterdir()
    )
    assert len(cases) == 6 and set(listed) <= set(cases)
    return rounds, [(case, *listed.get(case, (0, 0))) for case in cases]


def test_the_stored_plugin_comparisons() -> None:
    # v1 against v3: BLOCK at round 11, with two cases lost in all 11 rounds.
    rounds, tasks = plugin_counts("v1-v3-report.txt")
    assert rounds == 11
    assert warning_lines(tasks, rounds)[1:4] == [
        "  inconclusive-cap: 11 losses, 0 wins",
        "  inconclusive-few: 11 losses, 0 wins",
        "One task alone needs at least 11 losses and no win to be flagged among 6 tasks; "
        "11 rounds were evaluated.",
    ]
    # Those two cases lost every round, and no other case lost before round 8, so the
    # counts after round r are r losses each. They are first flagged together at round 10.
    early = {
        r: warning_lines(
            [(t, r if t.startswith("inconclusive-") else 0, 0) for t, _, _ in tasks], r
        )[1]
        for r in range(1, 12)
    }
    assert [r for r, line in early.items() if line != NONE] == [10, 11]
    # v1 against v2: INCONCLUSIVE after 20 rounds; nothing is flagged.
    rounds, tasks = plugin_counts("v1-v2-report.txt")
    assert rounds == 20
    assert dict((t, (a, b)) for t, a, b in tasks if a) == {
        "block-close": (2, 0),
        "pass-equal": (3, 2),
    }
    assert warning_lines(tasks, rounds)[1] == NONE


# --- the docs ---------------------------------------------------------------------------


def recipe_section() -> str:
    recipe = (ROOT / "docs/recipes/check-change.md").read_text()
    start = recipe.index("\n## Tasks that got worse on their own\n")
    return recipe[start : recipe.index("\n## ", start + 1)]


def test_the_recipe_sample_is_the_printed_warning(campaigns: Campaigns) -> None:
    text = recipe_section()
    (sample,) = re.findall(r"^```text\n(.*?)\n```$", text, re.M | re.S)
    assert sample.splitlines() == block((campaigns("default") / "verdict.txt").read_text())
    rows = re.findall(r"^\| (\d+) \| (\d+) \|$", text, re.M)
    assert {int(k): int(m) for k, m in rows} == {
        k: losses_to_flag(k) for k in (6, 20, 50, 96, 200, 500)
    }
    flat = " ".join(text.split())
    short = warning_lines([(f"t{i}", 0, 0) for i in range(96)], 5)[2]
    assert short.endswith(" " + flat.split("the line reads `... ", 1)[1].split("`", 1)[0])
    two = warning_lines([("a", 10, 0), ("b", 10, 0), *((f"t{i}", 0, 0) for i in range(4))], 10)
    assert two[3].endswith(" " + flat.split("10 rounds it ends `... ", 1)[1].split("`", 1)[0])
    assert "fewer than 8 rounds cannot flag any task" in flat and losses_to_flag(1) == 8
    assert "(../design/0038-per-task-warning.md)" in text and "`--critical`" in text


def recheck_section() -> str:
    text = recipe_section()
    return text[text.index("\n### Recheck only some tasks\n") :]


EVERY = ("--critical", "task-0", "--critical", "task-1", "--critical", "task-2")


@pytest.mark.parametrize(
    ("name", "lose", "options", "stop", "named"),
    [
        ("all", "lose3", (), 5, ()),
        ("one", "lose1", (), 17, ("task-0",)),
        ("one-critical", "lose1", EVERY, 15, ("task-0",)),
        ("all-critical", "lose3", EVERY, 6, ()),
    ],
)
def test_the_recheck_campaigns_of_the_recipe(
    tmp_path: Path,
    capsys: Capture,
    name: str,
    lose: str,
    options: tuple[str, ...],
    stop: int,
    named: tuple[str, ...],
) -> None:
    root = tmp_path / name
    assert run_default(root, "pass", lose, *options, n=3) == 1
    capsys.readouterr()
    text = (root / "verdict.txt").read_text()
    assert "VERDICT: BLOCK (exit 1)" in text
    assert sorted(p.name for p in root.glob("round-*"))[-1] == f"round-{stop:03d}"
    lines = block(text)
    assert [line.split(":")[0].strip() for line in lines[1:-2]] == list(named or ["None flagged."])
    critical = [line for line in text.splitlines() if line.startswith("Critical BLOCK ")]
    if options:
        crossed = [line.split()[2] for line in critical if line.endswith("crossed True.")]
        assert crossed == list(named)
    else:
        assert not critical
    flat = " ".join(recheck_section().split())
    phrase = {
        "all": "3 tasks that lose every round, the verdict is BLOCK at round 5",
        "one": "the verdict is BLOCK at round 17 and the list names that task",
        "one-critical": "that task's own test blocks at round 15",
        "all-critical": "the main BLOCK still comes first, at round 6",
    }[name]
    assert phrase in flat


def test_the_recheck_counts_only_the_chosen_tasks() -> None:
    flat = " ".join(recheck_section().split())
    assert f"{losses_to_flag(3)} among 3 tasks, {losses_to_flag(5)} among 5" in flat
    assert "`None flagged.`" in flat and NONE.strip() == "None flagged."
    assert "five tries can have up to five times the chance of one" in flat


def test_the_front_page_and_the_changelog_name_the_warning() -> None:
    readme = (ROOT / "README.md").read_text()
    (bullet,) = [line for line in readme.splitlines() if "PASS never means better" in line]
    assert "the tasks that got worse on their own" in bullet
    # The entry sits above 3.9.0, under Unreleased or under the release that shipped it.
    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert "0038-per-task-warning.md" in changelog[: changelog.index("\n## v3.9.0 ")]
    compatibility = (ROOT / "docs/COMPATIBILITY.md").read_text()
    assert "0038-per-task-warning.md" in compatibility[: compatibility.index("\n## 3.9.0\n")]
