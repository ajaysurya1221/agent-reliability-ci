"""The answer: better, worse or cannot tell, why, and what to do next.

Every sentence is built here, so the terminal, the Markdown, the JSON and the website say the same.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from arci.compare.bounds import TOUCH, lower, upper
from arci.compare.grades import UNDELIVERED, WHYS, Pair, Table, Why

Word = Literal["better", "worse", "cannot tell"]
Reason = Literal[
    "too few tests", "planned runs unknown", "no test changed", "missing grades", "luck"
]
FEWEST_TESTS = 6
"""With fewer, even a change from 0 to 1 on every test leaves zero inside the range."""
SAME = Fraction(1, 10**12)
"""Files write 1/3 as 0.3333333333333333, so equal averages can differ by less than this."""


@dataclass(frozen=True)
class Reading:
    """One way of counting missing runs, and what follows from it."""

    word: Word
    reason: Reason | None
    # The average change, at its worst and at its best for NEW. Equal when nothing is missing.
    change: tuple[Fraction, Fraction]
    # The same with luck included. None when the planned runs are unknown.
    range: tuple[float, float] | None


@dataclass(frozen=True)
class Line:
    name: Literal["alone", "shared", "undelivered"]
    label: str
    old: Fraction | None
    new: Fraction | None
    # Passes and runs, where a count says more than an average.
    counts: tuple[tuple[int, int], tuple[int, int]] | None

    @property
    def change(self) -> Fraction | None:
        return self.new - self.old if self.old is not None and self.new is not None else None


@dataclass(frozen=True)
class Answer:
    lines: tuple[Line, ...]
    main: Reading
    # Crashed and absent runs counted as fails. None when there are none.
    second: Reading | None
    up: int
    down: int
    sentence: str
    second_sentence: str | None
    next: tuple[str, ...]
    limits: tuple[str, ...]


def _reading(pairs: Sequence[Pair], *, known: bool, undelivered_fail: bool) -> Reading:
    worst: list[Fraction] = []
    best: list[Fraction] = []
    for pair in pairs:
        old = pair.old.ends(undelivered_fail=undelivered_fail)
        new = pair.new.ends(undelivered_fail=undelivered_fail)
        worst.append(new[0] - old[1])
        best.append(new[1] - old[0])
    count = len(pairs)
    change = (sum(worst, Fraction(0)) / count, sum(best, Fraction(0)) / count)
    if not known:
        few = count < FEWEST_TESTS
        return Reading(
            "cannot tell", "too few tests" if few else "planned runs unknown", change, None
        )
    low, high = [float(value) for value in worst], [float(value) for value in best]
    ends = (lower(low), upper(high))
    if ends[0] > TOUCH:
        return Reading("better", None, change, ends)
    if ends[1] < -TOUCH:
        return Reading("worse", None, change, ends)
    reason: Reason
    if count < FEWEST_TESTS:
        reason = "too few tests"
    elif all(abs(value) < SAME for value in (*worst, *best)):
        reason = "no test changed"
    elif low != high and (lower(high) > TOUCH or upper(low) < -TOUCH):
        reason = "missing grades"
    else:
        reason = "luck"
    return Reading("cannot tell", reason, change, ends)


# --- numbers as text. The website has the same few lines, so both round alike.


def tenths(value: float) -> str:
    """A size with one decimal, rounded half up."""
    units = math.floor(abs(value) * 10 + 0.5 + 1e-9)
    return f"{units // 10}.{units % 10}"


def signed(value: float) -> str:
    text = tenths(value)
    return text if text == "0.0" else ("+" if value > 0 else "-") + text


def _outward(value: float, *, up: bool, digits: int) -> str:
    scale = 10**digits
    units = math.ceil(value * scale - 1e-7) if up else math.floor(value * scale + 1e-7)
    text = f"{abs(units) // scale}.{abs(units) % scale:0{digits}d}"
    return text if units == 0 else ("+" if units > 0 else "-") + text


def range_text(ends: tuple[float, float], word: Word) -> str:
    """The range in points, rounded outward, with enough digits to show a settled sign."""
    low, high = ends[0] * 100, ends[1] * 100
    digits = 1
    while digits < 6 and (
        (word == "better" and math.floor(low * 10**digits + 1e-7) <= 0)
        or (word == "worse" and math.ceil(high * 10**digits - 1e-7) >= 0)
    ):
        digits += 1
    return f"{_outward(low, up=False, digits=digits)} to {_outward(high, up=True, digits=digits)}"


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _points(change: tuple[Fraction, Fraction], word: Word) -> str:
    near, far = change if word == "better" else (change[1], change[0])
    low, high = tenths(float(near * 100)), tenths(float(far * 100))
    size = low if low == high else f"{low} to {high}"
    return f"NEW is {size} points {'ahead' if word == 'better' else 'behind'}"


def _place(value: Fraction) -> str:
    text = tenths(float(value * 100))
    if text == "0.0":
        return "level"
    return f"{text} points {'ahead' if value > 0 else 'behind'}"


# --- sentences


def _unit(table: Table) -> str:
    """Whether to speak of tests or of runs: with one run each they are the same."""
    return "test" if table.runs == (1, 1) else "run"


def missing_sentences(table: Table) -> tuple[str, ...]:
    """What is missing, by side and cause: "30 of 60 tests crashed in NEW."."""
    counts = table.missing()
    unit = _unit(table)
    found: list[str] = []
    for side in ("old", "new"):
        total = sum((pair.old if side == "old" else pair.new).planned for pair in table.tests)
        label = side.upper()
        for why in WHYS[:3]:
            number = counts[side, why]
            if not number:
                continue
            share = f"{number} of {_count(total, unit)}"
            verb = "has" if number == 1 else "have"
            found.append(
                {
                    "crashed": f"{share} crashed in {label}.",
                    "absent": f"{share} {verb} no result in {label}.",
                    "no grade": f"{share} ran in {label} but {verb} no grade.",
                }[why]
            )
    regraded = sum(
        "different check" in {*pair.old.missing, *pair.new.missing} for pair in table.tests
    )
    if regraded:
        verb = "has" if regraded == 1 else "have"
        found.append(f"{_count(regraded, 'test')} {verb} runs with a different task or check.")
    return tuple(found)


def _runs_seen(ends: tuple[int, int]) -> str:
    low, high = ends
    return f"{low} to {high} runs per test" if low != high else f"{_count(low, 'run')} per test"


def _sentence(table: Table, reading: Reading, up: int, down: int) -> str:
    count = len(table.tests)
    missing = " ".join(missing_sentences(table))
    lost = reading.change[0] != reading.change[1]
    ends = "" if reading.range is None else range_text(reading.range, reading.word)
    if reading.word != "cannot tell":
        whatever = ", whatever the missing grades would have been" if lost else ""
        return (
            f"{reading.word} on these {_count(count, 'test')}{whatever}. "
            f"{_points(reading.change, reading.word)}; range {ends} (95%)."
        ) + (f" {missing}" if missing else "")
    if reading.reason == "too few tests":
        few = "1 test is" if count == 1 else f"{count} tests are"
        text = (
            f"cannot tell. {few} too few. At least {FEWEST_TESTS} are needed, however often each "
            "is run."
        )
        return text + (f" Range {ends} (95%)." if ends else "")
    if reading.reason == "planned runs unknown":
        old, new = (_runs_seen(ends) for ends in table.seen)
        return (
            f"cannot tell yet. OLD has {old}, NEW has {new}, and nothing says how many were "
            "planned. Reruns of failed tests could be hiding there. Give the planned number with "
            "--runs."
        )
    if reading.reason == "no test changed":
        return f"cannot tell. No test changed. Range {ends} (95%)."
    if reading.reason == "missing grades":
        worst, best = (_place(end) for end in reading.change)
        if "level" not in (worst, best) and reading.change[0] * reading.change[1] > 0:
            # Ahead whatever the gaps hold is still not settled, so say why in words.
            direction: Word = "better" if reading.change[0] > 0 else "worse"
            place = (
                f"{_points(reading.change, direction)}, and luck can still explain the smaller gap"
            )
        else:
            place = f"NEW is anywhere from {worst} to {best}"
        return (
            f"cannot tell. {missing} Depending on how those would have gone, {place}. "
            f"With luck included: {ends} (95%)."
        )
    rose = _count(up, "test") if up else "No test"
    moved = (
        f"{rose} went up and {down or 'none'} went down, which luck can explain"
        if up or down
        else "No test that was graded on both sides changed"
    )
    gaps = f" {missing} Even with those grades, these tests could not settle it." if missing else ""
    return f"cannot tell. {moved}.{gaps} Range {ends} (95%)."


def _lost_noun(table: Table) -> str:
    counts = table.missing()
    crashed = any(counts[side, "crashed"] for side in ("old", "new"))
    absent = any(counts[side, "absent"] for side in ("old", "new"))
    noun = _unit(table) + "s"
    if crashed and absent:
        return f"the crashed and absent {noun}"
    return "the crashes" if crashed else f"the absent {noun}"


def _second_sentence(table: Table, main: Reading, second: Reading) -> str:
    assert second.range is not None
    ends = range_text(second.range, second.word)
    either = " either" if second.word == main.word == "cannot tell" else ""
    return f"If {_lost_noun(table)} count as fails: {second.word}{either}. Range {ends} (95%)."


def _planned_example(table: Table) -> str:
    """The number to suggest for --runs. Reruns make counts uneven, so an even side shows it."""
    even = [
        side.planned or (low if low == high else None)
        for side, (low, high) in zip((table.old, table.new), table.seen, strict=True)
    ]
    counts = [count for count in even if count is not None]
    if not counts or (len(counts) == 2 and counts[0] == counts[1]):
        return "Say how many runs per test were planned, with --runs."
    runs = ",".join(map(str, counts))
    return (
        f"Say how many runs per test were planned, for example --runs {runs} if that was the plan."
    )


def _next(table: Table, main: Reading) -> tuple[str, ...]:
    if main.word != "cannot tell":
        return ("To decide on a release, test the change with fresh runs: arci check-change.",)
    if main.reason == "planned runs unknown":
        return (_planned_example(table),)
    if main.reason == "too few tests":
        return (f"Use at least {FEWEST_TESTS} tests. Repeating these cannot settle it.",)
    if main.reason == "luck" and not table.missing():
        return (
            "Plan a new comparison with more tests. If you add tests to this one until the answer "
            "changes, the 95% range no longer holds.",
        )
    if main.reason == "no test changed":
        return (
            "Both sides did the same on every test. That does not prove that they are equal. More "
            "tests would narrow the range.",
        )
    counts = table.missing()
    steps: list[str] = []
    crashed = [side.upper() for side in ("old", "new") if counts[side, "crashed"]]
    unit = _unit(table)
    if crashed:
        number = sum(counts[side, "crashed"] for side in ("old", "new"))
        runs = f"that {unit}" if number == 1 else f"those {number} {unit}s"
        cause = "the versions" if len(crashed) == 2 else crashed[0]
        steps.append(
            f"Find out why they crashed. If {cause} caused it, use the second answer, which counts "
            "them as fails. If an "
            f"outage hit them at random, rerun {runs}. If you cannot tell, run both versions "
            "again."
        )
    unknown = whole = fewer = False
    for side, cells in (
        (table.old, [(pair.name, pair.old) for pair in table.tests]),
        (table.new, [(pair.name, pair.new) for pair in table.tests]),
    ):
        for name, cell in cells:
            lost = cell.missing.get("absent", 0)
            if 0 < lost < cell.planned:
                fewer = True
            elif lost and (table.source == "plan" or name in side.listed):
                whole = True
            elif lost:
                unknown = True
    if unknown:
        steps.append(
            "Check that the test names match. If tests were left out on purpose, name the planned "
            "ones with --plan."
        )
    if whole or fewer:
        decide_what = (
            "Some tests have fewer runs than planned. If that number is right, decide what a "
            "planned run"
            if fewer
            else "Decide what a planned test"
        )
        steps.append(
            f"{decide_what} without a result means. If it counts as a fail, use the second answer. "
            "If it was lost for a reason that has nothing to do with the result, run it."
        )
    if any(counts[side, "no grade"] for side in ("old", "new")):
        steps.append("Grade the saved outputs that have no grade, with the same check.")
    if counts["old", "different check"] or counts["new", "different check"]:
        steps.append(
            "Give all runs of a test the same task and the same check. If only the check changed, "
            "grade the saved outputs again."
        )
    if main.reason == "luck":
        steps.append("These tests cannot settle it. Plan a new comparison with more tests.")
    return tuple(steps)


def _limits(table: Table, main: Reading, second: Reading | None) -> tuple[str, ...]:
    limits: list[str] = []
    if main.range is not None:
        cause = "One outage or a changed judge breaks that."
        if second is not None:
            counts = table.missing()
            crashed = sum(counts[side, "crashed"] for side in ("old", "new"))
            crashes = "both crashes" if crashed == 2 else f"all {crashed} crashes"
            cause = (
                f"One bug behind {crashes} can make the second range too narrow."
                if crashed > 1
                else "One cause behind several missing runs can make the second range too narrow."
            )
        limits.append(
            f"{'The range assumes' if second is None else 'Both ranges assume'} that tests fail "
            "independently and that nothing was chosen after seeing the results. " + cause
        )
        limits.append("A failed run that was overwritten by its rerun cannot be seen.")
    if table.source == "seen":
        limits.append(
            "No list of planned tests was given, so a test missing from both files would not show "
            "here."
        )
    return tuple(limits)


def _lines(table: Table) -> tuple[Line, ...]:
    def alone(runs: Sequence[Fraction]) -> tuple[Fraction | None, tuple[int, int]]:
        total = sum(runs, Fraction(0))
        whole = total.numerator if total.denominator == 1 else 0
        return (total / len(runs) if runs else None), (whole, len(runs))

    passes = table.old.grade == "pass"
    single = table.runs == (1, 1)
    old, old_count = alone([run.grade for run in table.old.runs if run.grade is not None])
    new, new_count = alone([run.grade for run in table.new.runs if run.grade is not None])
    lines = [
        Line(
            "alone",
            "Each file alone, graded runs",
            old,
            new,
            (old_count, new_count) if passes else None,
        )
    ]

    def averaged(
        name: Literal["shared", "undelivered"],
        label: str,
        values: Sequence[tuple[Fraction, Fraction]],
    ) -> Line:
        count = len(values)
        sums = [sum(side, Fraction(0)) for side in zip(*values, strict=True)] if values else []
        counted = passes and single and count
        return Line(
            name,
            label,
            sums[0] / count if values else None,
            sums[1] / count if values else None,
            ((sums[0].numerator, count), (sums[1].numerator, count)) if counted else None,
        )

    shared = [
        (first, second)
        for pair in table.tests
        if (first := pair.old.average) is not None and (second := pair.new.average) is not None
    ]
    noun = "test" if len(shared) == 1 else "tests"
    line = averaged("shared", f"Same {len(shared)} {noun}, graded in both", shared)
    counts = table.missing()
    moved = any(
        first is not None and second is not None and abs(first - second) >= SAME
        for first, second in ((line.old, old), (line.new, new))
    )
    if counts or moved:
        lines.append(line)
    if table.runs and any(counts[side, why] for side in ("old", "new") for why in UNDELIVERED):
        delivered = [
            (first, second)
            for pair in table.tests
            if (first := pair.old.delivered()) is not None
            and (second := pair.new.delivered()) is not None
        ]
        lines.append(averaged("undelivered", "Crashed or absent counts as fail", delivered))
    return tuple(lines)


def decide(table: Table) -> Answer:
    """Read the table both ways and put the answer into words."""
    known = table.runs is not None
    main = _reading(table.tests, known=known, undelivered_fail=False)
    counts = table.missing()
    lost: list[Why] = [
        why for why in UNDELIVERED if any(counts[side, why] for side in ("old", "new"))
    ]
    second = _reading(table.tests, known=known, undelivered_fail=True) if known and lost else None
    up = down = 0
    for pair in table.tests:
        old, new = pair.old.average, pair.new.average
        if old is not None and new is not None:
            up += new - old >= SAME
            down += old - new >= SAME
    # Said only when it adds a word. Every sentence then speaks of the ranges that are shown.
    settled_twice = second is not None and second.word == main.word != "cannot tell"
    said = None if settled_twice else second
    return Answer(
        lines=_lines(table),
        main=main,
        second=second,
        up=up,
        down=down,
        sentence="Answer: " + _sentence(table, main, up, down),
        second_sentence=None if said is None else _second_sentence(table, main, said),
        next=_next(table, main),
        limits=_limits(table, main, said),
    )
