"""Record 0050: launches in which a version passed far fewer tasks than in its other rounds."""

from __future__ import annotations

import json
import random
import signal
import sys
from fractions import Fraction
from math import comb
from pathlib import Path

import pytest

import arci.change
import arci.change_report
import arci.low_launches
from arci import change
from arci.cli import main
from arci.crashes import CAVEAT
from arci.crashes import CAVEAT as CRASH_CAVEAT
from arci.low_launches import (
    ALLOWED,
    ALONE,
    COVERED,
    HALF,
    LOOK,
    RIGHT,
    UNCHECKED,
    low_rounds,
    warning_for,
)
from arci.schema import Verdict

Capture = pytest.CaptureFixture[str]
RULES = {
    "default": ("--margin", "1/20"),
    "rule-2": ("--margin", "1/20", "--cluster", "none"),
    "interval": ("--rule", "interval", "--max-rounds", "10"),
    "case-history": ("--rule", "case-history", "--margin", "1/20", "--max-rounds", "12"),
}
# Arguments: the launches that are down, such as "b2,c3" (b is the baseline), how they fail, the
# number of tasks the candidate always loses, and the format.
FAKE = """
import csv, os, sys
down, how, lost, fmt, path = sys.argv[1:]
r, old = os.environ["ARCI_CHANGE_ROUND"], os.environ["ARCI_CHANGE_ARM"] == "baseline"
me = "b" if old else "c"
hit = f"{me}{r}" in down.split(",") or f"{me}-never" in down.split(",")
rows = [(f"q{i:03d}", how if hit else "fail" if not old and i < int(lost) else "pass")
        for i in range(100)]
if fmt == "csv":
    with open(path, "w", newline="") as file:
        csv.writer(file).writerows([("task_id", "outcome"), *rows])
else:
    tags = {"pass": "", "fail": '<failure message="assert False">E   assert False</failure>',
            "raise": '<failure message="judge.Down: 503">E   judge.Down: 503</failure>',
            "error": '<skipped message="down"/>'}
    cases = "".join(f'<testcase classname="t" name="{t}">{tags[o]}</testcase>' for t, o in rows)
    stamp = f"2026-01-01T00:{int(r):02d}:0{int(old)}"
    head = f'<testsuites name="pytest tests"><testsuite timestamp="{stamp}">'
    open(path, "w").write(head + cases + "</testsuite></testsuites>")
"""


def campaign(
    root: Path, down: str, *options: str, lost: int = 6, how: str = "fail", fmt: str = "csv"
) -> int:
    fake = root.parent / "fake.py"
    fake.write_text(FAKE)
    command = f'"{sys.executable}" "{fake}" "{down}" {how} {lost} {fmt} {{out}}'
    sides = ["--baseline", command, "--candidate", command]
    kind = "csv" if fmt == "csv" else "junit"
    return main(["check-change", *sides, "--format", kind, "--out-dir", str(root), *options])


def last_decision(root: Path) -> dict[str, object]:
    return json.loads(sorted(root.glob("round-*/decision.json"))[-1].read_text())


def named(text: str) -> dict[str, list[int]]:
    """The launches that a printed or Markdown warning names."""
    found: dict[str, list[int]] = {}
    for arm in ("Baseline", "Candidate"):
        for part in text.split(f"{arm}: round ")[1:]:
            rounds = ("round " + part.split(". Its best round")[0]).split("round ")[1:]
            found[arm.lower()] = [int(item.split(" ")[0]) for item in rounds]
    return found


def nothing(*_: object, **__: object) -> None:
    """Stands for low_warning in an ARCI that does not know this warning."""


def reports(root: Path, folder: Path) -> tuple[int, str, str]:
    folder.mkdir()
    out = folder / "report.json", folder / "report.md"
    code = main(["change-report", str(root), "--json", str(out[0]), "--markdown", str(out[1])])
    return code, out[0].read_text(), out[1].read_text()


def replay(root: Path, folder: Path) -> tuple[int, str, str]:
    """arci verdict on the files of a campaign: its exit status, JSON and Markdown."""
    folder.mkdir()
    out = folder / "verdict.json", folder / "verdict.md"
    old, new = (
        [str(path) for path in sorted(root.glob(f"round-*/{arm}.snapshot.*"))]
        for arm in ("baseline", "candidate")
    )
    sides = ["--baseline", *old, "--candidate", *new]
    code = main(
        [
            "verdict",
            str(root / "rule.yaml"),
            *sides,
            "--json",
            str(out[0]),
            "--markdown",
            str(out[1]),
        ]
    )
    return code, out[0].read_text(), out[1].read_text()


# --- which launches are low ---------------------------------------------------------------------


def launch(passes: int, tasks: int = 100, missing: int = 0) -> list[int | None]:
    """The first tasks pass, the last ones have no result and the others fail."""
    return [*[1] * passes, *[0] * (tasks - passes - missing), *[None] * missing]


@pytest.mark.parametrize(
    "launches, low",
    [
        ([launch(0)], []),  # nothing to compare it with
        ([launch(100), launch(0)], [1]),
        ([launch(100), launch(50), launch(100)], [1]),
        ([launch(100), launch(51), launch(100)], []),
        ([launch(100), launch(0), launch(0)], [1, 2]),
        # A task counts with half a pass and half a fail more, so a few launches need more tasks.
        ([launch(6, 6), launch(0, 6)], []),
        ([launch(7, 7), launch(0, 7)], [1]),
        ([launch(5, 5), launch(5, 5), launch(0, 5)], [2]),
        ([launch(4, 4)] * 9 + [launch(0, 4)], []),
        # A result that is missing counts as a pass, so labelled errors name nothing.
        ([launch(100), launch(100), launch(0, missing=100)], []),
        ([launch(100), launch(100), launch(0, missing=50)], [2]),
        ([launch(100), launch(100), launch(0, missing=51)], []),
        # More passes than the other rounds had on average, although the best round had 100.
        ([launch(100), *[launch(0)] * 9, launch(40)], []),
        # The last task has no other result, so its pass says nothing about the launch.
        ([[*launch(7, 7), None], [*launch(0, 7), 1]], [1]),
        # Half of the best round can be chance if the tasks pass now and then.
        ([[i % 2 for i in range(20)], [1 - i % 2 for i in range(20)], launch(5, 20)], []),
        ([], []),
    ],
)
def test_which_launches_are_low(launches: list[list[int | None]], low: list[int]) -> None:
    assert low_rounds(launches) == low


def test_the_criterion_against_a_plain_calculation() -> None:
    """The same three conditions, task by task and without groups."""
    rng = random.Random(50)
    hits = 0
    for _ in range(600):
        rounds, tasks = rng.randint(1, 9), rng.randint(1, 40)
        rates = [rng.choice((0.0, 0.1, 0.5, 0.9, 1.0)) for _ in range(tasks)]
        launches: list[list[int | None]] = []
        for _ in range(rounds):
            up, gone = rng.choice((1, 1, 1, 0, 0.4)), rng.choice((0, 0, 0.1, 0.5))
            launches.append(
                [None if rng.random() < gone else int(rng.random() < up * p) for p in rates]
            )
        best = max(sum(x == 1 for x in one) for one in launches)
        expected: list[int] = []
        for r, one in enumerate(launches):
            mean = variance = Fraction(0)
            got = 0
            for task, grade in enumerate(one):
                others = [o[task] for s, o in enumerate(launches) if s != r]
                graded = [x for x in others if x is not None]
                if grade is None or not graded:
                    continue
                got += grade
                mean += Fraction(sum(graded), len(graded))
                p = (sum(graded) + Fraction(1, 2)) / (len(graded) + 1)
                variance += p * (1 - p)
            most = sum(x != 0 for x in one)
            half = 2 * most <= best and best - most >= 5
            if half and mean > got and (mean - got) ** 2 >= 36 * variance:
                expected.append(r)
        assert low_rounds(launches) == expected
        hits += bool(expected)
    assert 30 < hits < 300


# --- which of them a verdict names --------------------------------------------------------------

CASES = {
    # rule, launches that are down, exit status, launches that are named
    "a PASS names the old version": ("default", "b2", 0, {"baseline": [2]}),
    "a BLOCK names the new version": ("default", "c2", 1, {"candidate": [2]}),
    "rule 2, PASS": ("rule-2", "b2", 0, {"baseline": [2]}),
    "rule 2, BLOCK": ("rule-2", "c2", 1, {"candidate": [2]}),
    "interval, PASS": ("interval", "b2", 0, {"baseline": [2]}),
    "interval, BLOCK": ("interval", "c2", 1, {"candidate": [2]}),
    "case history waits": ("case-history", "b3,c5", 2, {"baseline": [3], "candidate": [5]}),
    "both at once are no loss": ("case-history", "b4,c4", 2, {"baseline": [4], "candidate": [4]}),
}


@pytest.mark.parametrize("case", CASES)
def test_what_each_command_names(tmp_path: Path, capsys: Capture, case: str) -> None:
    rule, down, status, launches = CASES[case]
    root = tmp_path / "campaign"
    assert campaign(root, down, *RULES[rule]) == status
    transcript = (root / "verdict.txt").read_text()
    shown = capsys.readouterr().out
    for text in (transcript, shown):
        assert named(text) == launches and text.count(CAVEAT) == text.count(LOOK) == 1
    # No other file of the campaign holds the warning.
    for path in root.rglob("*"):
        if path.is_file() and path.name != "verdict.txt":
            assert CAVEAT.encode() not in path.read_bytes(), path
    # The report has it above the numbers, and arci verdict under its verdict.
    code, data, text = reports(root, tmp_path / "report")
    assert code == status and CAVEAT not in data
    (paragraph,) = [line for line in text.splitlines() if line.startswith("**Warning.** ")]
    assert named(paragraph) == launches and CAVEAT in paragraph and "q0" not in paragraph
    assert text.index(paragraph) < text.index("| Baseline passed |")
    capsys.readouterr()
    code, data, text = replay(root, tmp_path / "replay")
    assert code == status and CAVEAT not in data
    assert named(capsys.readouterr().out) == named(text) == launches


def test_a_launch_that_was_down_for_both_versions_does_not_question_a_block(
    tmp_path: Path, capsys: Capture
) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "b2,c2", *RULES["case-history"], lost=20) == 1
    assert len(list(root.glob("round-*"))) > 2 and CAVEAT not in capsys.readouterr().out
    # If the floor gave the BLOCK, the new version was judged alone, and such a launch counts.
    options = ("--max-rounds", "8", "--margin", "1/5", "--floor", "19/20")
    assert campaign(tmp_path / "floor", "b2,c2", *options, lost=5) == 1
    assert named(capsys.readouterr().out) == {"candidate": [2]}
    # Here the floor is far away, and the BLOCK comes from the loss.
    assert campaign(tmp_path / "two", "b2,c2,c4", *RULES["default"], "--max-rounds", "8") == 1
    out = capsys.readouterr().out
    assert named(out) == {"candidate": [4]} and "in at least 1 of the 4 rounds used, the" in out
    options = ("--max-rounds", "8", "--margin", "1/20", "--floor", "1/10")
    assert campaign(tmp_path / "far", "b2,c2", *options, lost=12) == 1
    assert len(list((tmp_path / "far").glob("round-*"))) > 2
    assert CAVEAT not in capsys.readouterr().out


@pytest.mark.parametrize("name", RULES)
def test_an_old_version_that_never_passes(tmp_path: Path, capsys: Capture, name: str) -> None:
    """It has no better round. The standard rule can stop after the first one."""
    root = tmp_path / "campaign"
    assert campaign(root, "b-never", *RULES[name]) == 0
    rounds = len(list(root.glob("round-*")))
    used = "the round" if rounds == 1 else f"any of the {rounds} rounds"
    headline = f"the baseline passed none of its 100 tasks in {used} used."
    effect = "A task that the baseline fails cannot count as a loss"
    out = capsys.readouterr().out
    assert f"\nWarning: {headline}\n{effect}" in out
    assert out.count(LOOK) == out.count(RIGHT) == out.count(CAVEAT) == 1
    text = reports(root, tmp_path / "report")[2]
    assert f"**Warning.** T{headline[1:]} {effect}" in text and CAVEAT in text
    replay(root, tmp_path / "replay")
    assert f"\nWarning: {headline}\n" in capsys.readouterr().out


def test_a_new_version_that_never_passes_is_what_a_block_is_for(
    tmp_path: Path, capsys: Capture
) -> None:
    for name, options in RULES.items():
        assert campaign(tmp_path / name, "c-never", *options) == 1
    out = capsys.readouterr().out
    assert out.count("New version passed 0 of ") == len(RULES) and CAVEAT not in out


def test_when_an_old_version_without_a_pass_is_named() -> None:
    dead, good = launch(0, 10), launch(10, 10)
    for verdict, old, new, comes in (
        ("PASS", dead, dead, True),
        ("PASS", dead, good, True),
        ("PASS", launch(0, 10, missing=5), good, True),
        ("PASS", launch(0, 10, missing=6), good, False),  # four fails can be chance
        ("PASS", good, dead, False),
        ("BLOCK", dead, dead, False),
        ("INCONCLUSIVE", dead, dead, False),
    ):
        warning = warning_for(Verdict(verdict), [old, old], [new, new])
        assert (warning is not None) == comes and not (warning and warning.named)


def test_which_low_launches_are_named() -> None:
    good, dead, few = launch(100), launch(0), launch(4)
    # The old version failed almost everything as well, so this launch gave almost no loss.
    assert warning_for(Verdict.BLOCK, [good, few], [good, dead]) is None
    assert warning_for(Verdict.BLOCK, [good, launch(5)], [good, dead])
    # A version that passed its tasks in one round is not one that never passes.
    assert warning_for(Verdict.PASS, [launch(6, 6), launch(0, 6)], [launch(6, 6)] * 2) is None
    # A missing result is not counted among the results of a launch.
    warning = warning_for(Verdict.PASS, [good, launch(3, missing=20)], [good, good])
    assert warning and warning.named[0].launches == ((2, 3, 80),)


WRONG = "A task that the baseline fails cannot count as a loss, so the PASS can be wrong."
HIDES = "Such launches can hide a PASS or a BLOCK."
AGAIN = ", and start one new comparison."


def eight(**low: int) -> list[list[int | None]]:
    """Eight launches with 20 tasks. All tasks pass, apart from the rounds in low: r3=0."""
    return [launch(low.get(f"r{number}", 20), 20) for number in range(1, 9)]


@pytest.mark.parametrize(
    ("verdict", "old", "new", "effect", "halved", "again"),
    [
        # One launch was bad, and the other one passed more than half of its best round.
        ("PASS", eight(r3=5), eight(r3=11), [ALLOWED, ALONE], 0, False),
        ("INCONCLUSIVE", eight(), eight(r3=5), [ALLOWED, ALONE], 0, False),
        ("BLOCK", eight(), eight(r3=0), [COVERED, ALONE], 0, False),
        # Nothing passed in it. PASS names no launch of the new version, but such a round counts.
        ("PASS", eight(r3=0), eight(), [ALLOWED, ALONE], 1, False),
        ("PASS", eight(), eight(r3=0), [ALLOWED, ALONE], 1, False),
        ("INCONCLUSIVE", eight(r3=0), eight(r5=0), [ALLOWED, ALONE], 2, False),
        # Both were bad, so the text is that of the other rules.
        ("PASS", eight(r3=0), eight(r3=9), [WRONG], 0, True),
        ("INCONCLUSIVE", eight(r3=0), eight(r3=0), [HIDES], 0, True),
        # One round of each kind.
        (
            "INCONCLUSIVE",
            eight(r3=0),
            eight(r3=5, r6=0),
            [ALLOWED, ALONE, f"In 1 of these rounds, both launches were bad. {HIDES}"],
            1,
            True,
        ),
        # An old version that never passes hides every loss, not half of it.
        ("PASS", [launch(0, 20)] * 8, eight(), [WRONG], 0, True),
    ],
)
def test_the_random_order_rule_allows_one_bad_launch_in_a_round(
    verdict: str,
    old: list[list[int | None]],
    new: list[list[int | None]],
    effect: list[str],
    halved: int,
    again: bool,
) -> None:
    """Record 0052. The other rules need equal launches, so their text stays as it was."""
    more = verdict == "INCONCLUSIVE"
    warning = warning_for(Verdict(verdict), old, new, more=more, drawn=True)
    assert warning and warning.halved == halved
    *first, look, repair, right = warning.advice()
    assert (look, right) == (LOOK, RIGHT)
    assert first[: len(effect)] == effect and len(first) == len(effect) + (halved > 0)
    assert first[-1].endswith(HALF) == (halved > 0)
    assert (AGAIN in repair, "Do not continue this one." in repair) == (again, again and more)
    other = warning_for(Verdict(verdict), old, new, more=more)
    assert (other is None) == (not warning.named and any(1 in launch for launch in old))
    if other:
        assert len(other.advice()) == 4 and AGAIN in other.advice()[2]
        assert not {ALLOWED, ALONE, COVERED, HALF} & set(other.advice())


def test_rounds_in_which_one_launch_alone_passed_nothing() -> None:
    dead, good = launch(0, 10), launch(10, 10)

    def halved(old: list[int | None], new: list[int | None], rounds: int = 3) -> int:
        warning = warning_for(Verdict.INCONCLUSIVE, [old] * rounds, [new] * rounds, drawn=True)
        return warning.halved if warning else 0

    assert halved(dead, good) == halved(good, dead) == 3
    assert (halved(dead, dead), halved(launch(1, 10), good)) == (0, 0)
    assert (halved(dead, launch(5, 10)), halved(dead, launch(4, 10))) == (3, 0)
    # Four fails can be chance, and a missing result is no fail.
    assert (halved(launch(0, 4), launch(4, 4)), halved(launch(0, 5), launch(5, 5))) == (0, 3)
    assert halved(launch(0, 10, missing=5), good) == 3
    assert halved(launch(0, 10, missing=6), good) == 0
    warning = warning_for(Verdict.INCONCLUSIVE, [dead], [good], drawn=True)
    assert warning and warning.headline().startswith("in the round used, no task passed in one of ")
    # Half of the tasks is too much to ask of a suite in which most tasks fail. Ten are enough.
    assert (halved(launch(0, 50), launch(10, 50)), halved(launch(0, 50), launch(9, 50))) == (3, 0)
    for tasks, enough in ((5, 3), (20, 10), (21, 10), (50, 10)):
        few = warning_for(Verdict.PASS, [launch(tasks, tasks)], [launch(0, tasks)], drawn=True)
        text = f", but at least {enough} of the {tasks} tasks passed in the other one."
        assert few and few.headline().endswith(text)


def test_how_often_chance_alone_gives_such_a_round() -> None:
    """Independent tasks that all pass with the same chance, no outage, and 40 rounds."""

    def shown(tasks: int, chance: float) -> float:
        def passes(k: int) -> float:
            return comb(tasks, k) * chance**k * (1 - chance) ** (tasks - k)

        enough = [k for k in range(1, tasks + 1) if warned(tasks, k)]
        return 1 - (1 - 2 * passes(0) * sum(map(passes, enough))) ** 40

    def warned(tasks: int, k: int) -> bool:
        pair = [launch(0, tasks)], [launch(k, tasks)]
        return warning_for(Verdict.INCONCLUSIVE, *pair, drawn=True) is not None

    for tasks in (21, 30, 50, 100, 200, 400):
        assert max(shown(tasks, i / 200) for i in range(1, 60)) < 0.02
    # The recipe names this one.
    assert round(shown(10, 0.3), 2) == 0.29


def rule_file(tmp_path: Path, **options: object) -> tuple[Path, list[str]]:
    names = [f"q{i:03d}" for i in range(100)]
    rule = {"schema_version": "arci-outcomes/1", "suite_id": "s", "tasks": names}
    path = tmp_path / "rule.yaml"
    path.write_text(
        json.dumps({**rule, "margin": "1/5", "max_rounds": 4, "fixed_before_runs": True, **options})
    )
    return path, names


def test_rounds_after_the_verdict_do_not_count(tmp_path: Path, capsys: Capture) -> None:
    """And a file without an extension is read in the format that was given."""
    rule, names = rule_file(tmp_path)
    files: dict[str, str] = {}
    for arm, down in (("--baseline", 4), ("--candidate", 0)):
        rows = [
            f"{name},{r},{'fail' if r == down else 'pass'}\n" for r in range(1, 5) for name in names
        ]
        (tmp_path / arm[2:]).write_text("task_id,round,outcome\n" + "".join(rows))
        files[arm] = str(tmp_path / arm[2:])
    sides = [part for pair in files.items() for part in pair]
    data = tmp_path / "verdict.json"
    assert main(["verdict", str(rule), *sides, "--format", "csv", "--json", str(data)]) == 0
    assert json.loads(data.read_text())["last_round_evaluated"] < 4
    out = capsys.readouterr().out
    assert "Warning: " not in out  # neither this one nor the line about a fault


def test_scores_of_an_inspect_log(tmp_path: Path, capsys: Capture) -> None:
    rule, names = rule_file(tmp_path, margin="1/20", score="match", pass_at_least="1/2")
    sides: list[str] = []
    for arm, down, lost in (("baseline", 2, 0), ("candidate", 0, 6)):
        samples = [
            {
                "id": name,
                "epoch": r,
                "scores": {
                    "match": {"value": 0.2 if r == down or i < lost else 0.7},
                    "other": {"value": "C"},
                },
            }
            for r in range(1, 5)
            for i, name in enumerate(names)
        ]
        head = {
            "config": {"epochs": 4},
            "dataset": {"sample_ids": names},
            "scorers": [{"name": "match"}, {"name": "other"}],
        }
        path = tmp_path / f"{arm}.json"
        path.write_text(json.dumps({"status": "success", "eval": head, "samples": samples}))
        sides += [f"--{arm}", str(path)]
    assert main(["verdict", str(rule), *sides]) == 0
    assert named(capsys.readouterr().out) == {"baseline": [2]}


def test_ordinary_campaigns_have_no_warning(tmp_path: Path, capsys: Capture) -> None:
    for number, (name, options) in enumerate(RULES.items()):
        for lost in (0, 40):
            root = tmp_path / f"{number}-{lost}"
            assert campaign(root, "", *options, lost=lost) == (1 if lost else 0), name
            assert "**Warning.**" not in reports(root, tmp_path / f"r{number}-{lost}")[2]
    assert CAVEAT not in capsys.readouterr().out


def test_results_labelled_as_errors_have_no_warning(tmp_path: Path, capsys: Capture) -> None:
    """Who follows the advice does not get the warning again, and no verdict comes of it."""
    for fmt in ("csv", "junit"):
        root = tmp_path / fmt
        assert campaign(root, "b2", *RULES["default"], how="error", fmt=fmt) == 3
        assert CAVEAT not in capsys.readouterr().out + (root / "verdict.txt").read_text()
        assert "**Warning.**" not in reports(root, tmp_path / f"r-{fmt}")[2]


def test_both_warnings_can_stand_together(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "b2", *RULES["default"], how="raise", fmt="junit") == 0
    text = (root / "verdict.txt").read_text()
    assert text.count("Warning: ") == 2 and "ended in an exception" in text
    assert named(text) == {"baseline": [2]} and CRASH_CAVEAT == CAVEAT
    report = reports(root, tmp_path / "report")[2]
    capsys.readouterr()
    markdown = replay(root, tmp_path / "replay")[2]
    for text in (report, markdown):
        lines = text.splitlines()
        first, second = (i for i, line in enumerate(lines) if line.startswith("**Warning.** "))
        assert second == first + 2 and lines[first + 1] == lines[first - 1] == lines[second + 1]
        assert "ended in an exception" in lines[first] and named(lines[second])
    assert capsys.readouterr().out.count(CAVEAT) == 2


def test_a_long_list_is_cut(tmp_path: Path, capsys: Capture) -> None:
    root, odd = tmp_path / "campaign", ",".join(f"b{r},c{r}" for r in range(2, 13, 2))
    assert campaign(root, odd, *RULES["default"], "--max-rounds", "12", lost=10) == 2
    out = capsys.readouterr().out
    assert (
        "in at least 6 of the 12 rounds used, the baseline or the candidate passed at most half"
        in out
    )
    shown = ", ".join(f"round {r} (0 of 100)" for r in (2, 4, 6, 8, 10))
    assert f"\n  Baseline: {shown} and 1 more round. Its best round had 100.\n" in out
    assert f"\n  Candidate: {shown} and 1 more round. Its best round had 90.\n" in out
    assert "and start one new comparison.\n" in out  # no round is left to continue with


def test_a_continued_campaign_names_the_launches_of_its_first_part(
    tmp_path: Path, capsys: Capture
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    options = (*RULES["case-history"], "--pause-after", "9")
    assert campaign(first, "b2,c6", *options, lost=0) == 2
    out = capsys.readouterr().out
    assert named(out) == {"baseline": [2], "candidate": [6]}
    assert "and start one new comparison. Do not continue this one.\n" in out
    assert main(["check-change", "--resume", str(first), "--out-dir", str(second)]) in (0, 1, 2)
    verdict = last_decision(second)["verdict"]
    expected = {
        "PASS": {"baseline": [2]},
        "BLOCK": {"candidate": [6]},
        "INCONCLUSIVE": {"baseline": [2], "candidate": [6]},
    }[str(verdict)]
    assert named(capsys.readouterr().out) == expected
    assert named(reports(second, tmp_path / "report")[2]) == expected


# --- nothing depends on it ----------------------------------------------------------------------


def test_a_campaign_without_the_text_still_verifies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.14.0 and earlier wrote no such lines. The report adds what the files show."""
    root = tmp_path / "campaign"
    with monkeypatch.context() as patch:
        patch.setattr(change, "low_warning", nothing)
        assert campaign(root, "b2", *RULES["default"]) == 0
    assert CAVEAT not in (root / "verdict.txt").read_text()
    code, _, text = reports(root, tmp_path / "report")
    assert code == 0 and named(text) == {"baseline": [2]}


@pytest.mark.parametrize("name", RULES)
def test_a_fault_leaves_the_verdict_alone(
    tmp_path: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    whole, broken = tmp_path / "whole", tmp_path / "broken"
    status = campaign(whole, "b2", *RULES[name])
    healthy = [reports(whole, tmp_path / "report")[:2], replay(whole, tmp_path / "replay")[:2]]
    capsys.readouterr()

    def fault(*_: object, **__: object) -> None:
        raise RuntimeError("broken")

    for module in (arci.change, arci.change_report, arci.low_launches):
        monkeypatch.setattr(module, "low_warning", fault)
    assert campaign(broken, "b2", *RULES[name]) == status
    out = capsys.readouterr().out
    assert out.count(UNCHECKED) == 1 and CAVEAT not in out
    assert "**Warning.**" not in reports(broken, tmp_path / "broken-report")[2]
    assert [
        reports(whole, tmp_path / "report-2")[:2],
        replay(whole, tmp_path / "replay-2")[:2],
    ] == healthy
    assert capsys.readouterr().out.count(UNCHECKED) == 1


@pytest.mark.parametrize("name", RULES)
def test_a_cancel_during_the_warning_is_not_a_fault(
    tmp_path: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """There must be no verdict then, as with a cancel at any other moment."""

    def cancel(*_: object, **__: object) -> None:
        signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(change, "low_warning", cancel)
    root = tmp_path / "campaign"
    assert campaign(root, "", *RULES[name], lost=0) == 128 + signal.SIGINT
    for text in (capsys.readouterr().out, (root / "verdict.txt").read_text()):
        assert "VERDICT: PASS" not in text and UNCHECKED not in text


def test_no_line_can_be_taken_for_a_verdict(tmp_path: Path, capsys: Capture) -> None:
    """Other readers look for these beginnings in the transcript."""
    root = tmp_path / "campaign"
    campaign(root, "b3,c5", *RULES["case-history"])
    lines = capsys.readouterr().out.splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("Warning: in "))
    for line in (*lines[at : lines.index(CAVEAT) + 1], UNCHECKED):
        assert not line.startswith(("VERDICT:", "Budget summary: ", "ERROR", "--"))
