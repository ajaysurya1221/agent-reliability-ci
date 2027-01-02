"""One table from two results: which runs were planned, which have a grade, and why not."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Grade = Literal["pass", "score"]
Why = Literal["crashed", "absent", "no grade", "different check"]
WHYS: tuple[Why, ...] = ("crashed", "absent", "no grade", "different check")
UNDELIVERED: tuple[Why, ...] = ("crashed", "absent")
"""Runs that gave nothing to grade. The second answer counts them as fails."""


class CompareError(ValueError):
    """A one-line reason why two results cannot be compared."""


@dataclass(frozen=True)
class Run:
    test: str
    number: int
    grade: Fraction | None
    why: Literal["crashed", "no grade"] | None = None
    # A digest of what graded the run, when the file says so.
    check: str | None = None
    # A digest of the task, when it can be known without the check.
    task: str | None = None


@dataclass(frozen=True)
class Side:
    """One side as its reader saw it."""

    tool: str
    digest: str
    grade: Grade
    unit: str
    runs: tuple[Run, ...]
    # The side's name inside a file that holds several.
    name: str | None = None
    # The planned tests that the file names itself, and whether it names all of them.
    listed: frozenset[str] = frozenset()
    lists_all: bool = False
    # The runs per test that the tool itself recorded as its setting.
    planned: int | None = None
    version: str | None = None
    # Remarks of the reader. They reach the Markdown, so they never quote the file.
    notices: tuple[str, ...] = ()


@dataclass(frozen=True)
class Cell:
    """One test on one side: the grades that count, and the planned runs without one."""

    grades: tuple[Fraction, ...]
    missing: Mapping[Why, int]
    planned: int

    @property
    def average(self) -> Fraction | None:
        return sum(self.grades, Fraction(0)) / len(self.grades) if self.grades else None

    def ends(self, *, undelivered_fail: bool) -> tuple[Fraction, Fraction]:
        """The lowest and highest average, over every way of filling in what is missing."""
        total = sum(self.grades, Fraction(0))
        unknown = sum(
            count
            for why, count in self.missing.items()
            if not (undelivered_fail and why in UNDELIVERED)
        )
        return total / self.planned, (total + unknown) / self.planned

    def delivered(self) -> Fraction | None:
        """The average with crashed and absent runs as fails, over the runs whose grade is known."""
        failed = sum(self.missing.get(why, 0) for why in UNDELIVERED)
        known = len(self.grades) + failed
        return sum(self.grades, Fraction(0)) / known if known else None


@dataclass(frozen=True)
class Pair:
    name: str
    old: Cell
    new: Cell


@dataclass(frozen=True)
class LeftOut:
    """Tests that a file holds and the plan does not."""

    tests: int
    old: Fraction | None
    new: Fraction | None


@dataclass(frozen=True)
class Table:
    old: Side
    new: Side
    tests: tuple[Pair, ...]
    # None when nothing states how many runs were planned.
    runs: tuple[int, int] | None
    # The run numbers seen, when nothing states the plan: smallest and largest count per side.
    seen: tuple[tuple[int, int], tuple[int, int]]
    source: Literal["plan", "files", "seen"]
    extra: tuple[int, int]
    left_out: LeftOut | None

    def missing(self) -> Counter[tuple[Literal["old", "new"], Why]]:
        counts: Counter[tuple[Literal["old", "new"], Why]] = Counter()
        for test in self.tests:
            for why, count in test.old.missing.items():
                counts["old", why] += count
            for why, count in test.new.missing.items():
                counts["new", why] += count
        return counts


def _by_test(side: Side) -> dict[str, dict[int, Run]]:
    tests: dict[str, dict[int, Run]] = {}
    for run in side.runs:
        numbered = tests.setdefault(run.test, {})
        if run.number in numbered:
            raise CompareError(f"run {run.number} of the test {run.test!r} appears twice")
        numbered[run.number] = run
    return tests


def _uniform(tests: Mapping[str, Mapping[int, Run]]) -> int | None:
    """The number of runs, if every test has the runs 1 to that number."""
    counts = {len(numbered) for numbered in tests.values()}
    if len(counts) != 1:
        return None
    count = counts.pop()
    wanted = set(range(1, count + 1))
    return count if all(set(numbered) == wanted for numbered in tests.values()) else None


def _planned_runs(
    old: Side,
    new: Side,
    tests: tuple[Mapping[str, Mapping[int, Run]], Mapping[str, Mapping[int, Run]]],
    given: tuple[int, int] | None,
) -> tuple[int, int] | None:
    own = (old.planned, new.planned)
    if given is not None:
        for label, setting, runs in zip(("OLD", "NEW"), own, given, strict=True):
            if setting is not None and setting != runs:
                planned = "1 run per test was" if setting == 1 else f"{setting} runs per test were"
                raise CompareError(
                    f"{label} itself says that {planned} planned, so --runs cannot say {runs}"
                )
        return given
    if own[0] is not None and own[1] is not None:
        return own[0], own[1]
    # Reruns can give one file more runs than the other. So a count is only read off the files when
    # every test in both has the same one, and it agrees with what a file says about itself.
    counts = {_uniform(tests[0]), _uniform(tests[1]), *(runs for runs in own if runs is not None)}
    count = counts.pop()
    return None if counts or count is None else (count, count)


def _kept(numbered: Mapping[int, Run], planned: int | None) -> list[Run]:
    return [run for number, run in sorted(numbered.items()) if planned is None or number <= planned]


def _regraded(old: Sequence[Run], new: Sequence[Run]) -> bool:
    """Whether the runs that count had more than one task or check."""
    runs = (*old, *new)
    known = ({run.task for run in runs} - {None}, {run.check for run in runs} - {None})
    return any(len(held) > 1 for held in known)


def _cell(numbered: Mapping[int, Run], planned: int | None, regraded: bool) -> Cell:
    # Without a stated plan, a gap in the numbers still shows that a run is missing.
    runs = planned if planned is not None else max(numbered, default=1)
    kept = _kept(numbered, planned)
    grades = tuple(run.grade for run in kept if run.grade is not None)
    missing: Counter[Why] = Counter()
    for run in kept:
        if run.grade is None:
            missing[run.why or "no grade"] += 1
    if runs > len(kept):
        missing["absent"] += runs - len(kept)
    if regraded and grades:
        # A run that crashed or never ran keeps its own cause.
        missing["different check"] = len(grades)
        grades = ()
    return Cell(grades, missing, runs)


def _mean(runs: list[Run]) -> Fraction | None:
    grades = [run.grade for run in runs if run.grade is not None]
    return sum(grades, Fraction(0)) / len(grades) if grades else None


def align(
    old: Side, new: Side, *, plan: Sequence[str] | None, runs: tuple[int, int] | None
) -> Table:
    """Match two sides test by test, by the rules of record 0044."""
    if old.grade != new.grade:
        raise CompareError(
            "one side has pass or fail and the other has scores; choose one grade that both "
            "files hold with --grade"
        )
    seen = (_by_test(old), _by_test(new))
    listed = old.listed | new.listed
    if plan is None:
        shared = (seen[0].keys() | old.listed) & (seen[1].keys() | new.listed)
        if not shared:
            first, second = (min(tests, default="none") for tests in seen)
            raise CompareError(
                f"no test name is in both files. OLD has {first!r}, NEW has {second!r}"
            )
        names = sorted(seen[0].keys() | seen[1].keys() | listed)
    else:
        names = list(dict.fromkeys(plan))
        if not any(name in seen[0] or name in seen[1] or name in listed for name in names):
            raise CompareError(
                f"no planned test is in the files. The plan has {names[0]!r}, "
                f"OLD has {min(seen[0], default='none')!r}"
            )
    planned = _planned_runs(old, new, seen, runs)
    # What one side states about itself holds, even when the other side leaves the plan open.
    each = planned or (old.planned, new.planned)
    both = [name for name in names if name in seen[0] and name in seen[1]]
    regraded = {
        name
        for name in names
        if _regraded(_kept(seen[0].get(name, {}), each[0]), _kept(seen[1].get(name, {}), each[1]))
    }
    if both and regraded.issuperset(both):
        raise CompareError(
            "every test in both files has runs with a different task or check, so the grades "
            "cannot be compared"
        )
    tests = tuple(
        Pair(
            name,
            _cell(seen[0].get(name, {}), each[0], name in regraded),
            _cell(seen[1].get(name, {}), each[1], name in regraded),
        )
        for name in names
    )
    wanted = set(names)
    extra = tuple(
        sum(
            count is not None and number > count
            for name, numbered in tests.items()
            if name in wanted
            for number in numbered
        )
        for tests, count in zip(seen, each, strict=True)
    )
    outside = (seen[0].keys() | seen[1].keys() | listed) - wanted
    left_out = (
        LeftOut(
            len(outside),
            _mean([run for run in old.runs if run.test in outside]),
            _mean([run for run in new.runs if run.test in outside]),
        )
        if outside
        else None
    )
    ranges = tuple(
        (min(map(len, tests.values()), default=0), max(map(len, tests.values()), default=0))
        for tests in seen
    )
    known = old.lists_all or new.lists_all
    return Table(
        old,
        new,
        tests,
        planned,
        (ranges[0], ranges[1]),
        "plan" if plan is not None else "files" if known else "seen",
        (extra[0], extra[1]),
        left_out,
    )
