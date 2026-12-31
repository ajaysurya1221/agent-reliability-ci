"""The settings of this study, and how a single run of one case turns out in each of them.

Most settings are those of bench/random_order, with the same names, margins and right verdicts.
There a campaign is made of whole launches. Here it is made of pairs: one case, run once with each
version.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from random import Random
from typing import Any, cast

from arci.case_accounts import Pair
from arci.change_random_cases import Drawn
from bench.random_order import campaigns
from bench.random_order.campaigns import (
    BLOCK,
    PASS,
    SUITES,
    TURNS,
    Cell,
    Ground,
    Suite,
    Truth,
    chances,
    log_odds,
    made_up,
)

Results = Callable[[Sequence[Drawn]], list[Pair]]


class Course:
    """Gives the results of the pairs of one campaign, and old results for each case."""

    cases: int

    def old(self, case: int, chance: Random) -> int:
        """One result of the old version from before the campaign."""
        raise NotImplementedError

    def group(self, group: Sequence[Drawn], chance: Random) -> list[Pair]:
        """The results of pairs that run at the same time."""
        raise NotImplementedError


class Recorded(Course):
    """Results from recorded launches. A pair gets the result that its case had in one of them."""

    def __init__(self, old: Sequence[str], new: Sequence[str], together: bool) -> None:
        self._old, self._new = old, new
        self._together = together  # both results of a pair come from one recorded round
        self.cases = len(old[0])

    def old(self, case: int, chance: Random) -> int:
        return int(chance.choice(self._old)[case] == "P")

    def group(self, group: Sequence[Drawn], chance: Random) -> list[Pair]:
        found: list[Pair] = []
        for drawn in group:
            at = chance.randrange(len(self._old))
            other = at if self._together else chance.randrange(len(self._new))
            old, new = self._old[at][drawn.case], self._new[other][drawn.case]
            found.append((int(old == "P"), int(new == "P")))
        return found


@dataclass(frozen=True)
class Failing:
    """From some pair on, a service that both versions use is down until the end."""

    working: float  # the share of right answers that still come
    both: bool = True  # both runs of a pair, or only one of them


WITHIN = 100  # an outage begins before one of the first so many pairs


class MadeUp(Course):
    """Cases with known chances. Good and bad moments move them, and a service can fail.

    Runs that start at the same time have the same moment. A stretch lasts as long as with whole
    launches: about ten times the runs of one launch.
    """

    def __init__(self, truth: Truth, ground: Ground, failing: Failing | None = None) -> None:
        self._truth, self._ground, self._failing = truth, ground, failing
        self.cases = truth.suite.cases
        self._now = 0.0
        self._begins = 0

    def start(self, chance: Random) -> None:
        self._now = chance.choice((-self._ground.size, self._ground.size))
        self._begins = chance.randrange(WITHIN) if self._failing else 0

    def _chance(self, side: int, case: int, moment: float) -> float:
        moved = chances(self._truth, side, moment)
        if case < len(moved):
            return moved[case]
        return float(case < self.cases - self._truth.suite.always_wrong)

    def old(self, case: int, chance: Random) -> int:
        return int(chance.random() < self._chance(0, case, 0.0))

    def _moment(self, runs: int, chance: Random) -> float:
        ground, now = self._ground, self._now
        if ground.kind == "fresh":
            self._now = chance.choice((-ground.size, ground.size))
        elif ground.kind == "lasting" and chance.random() < TURNS * runs / self.cases:
            self._now = -now
        return now

    def group(self, group: Sequence[Drawn], chance: Random) -> list[Pair]:
        if self._ground.kind == "still":
            moments = (0.0, 0.0)
        elif self._ground.kind == "second":
            moments = (0.0, -self._ground.size)
        else:
            moments = (self._moment(len(group), chance), self._moment(len(group), chance))
        found: list[Pair] = []
        for drawn in group:
            only = None
            down = self._failing if drawn.pair > self._begins else None
            if down and not down.both:
                only = chance.randrange(2)
            results = [0, 0]
            for step, moment in enumerate(moments):
                side = step if drawn.old_first else 1 - step
                works = down.working if down and only in (None, step) else 1.0
                results[side] = int(
                    chance.random() < works * self._chance(side, drawn.case, moment)
                )
            found.append((results[0], results[1]))
        return found


def _args(draw: object) -> tuple[Any, ...]:
    return cast("partial[object]", draw).args


def course(cell: Cell) -> Course:
    """The single runs that belong to a setting of bench/random_order."""
    draw = cast("partial[object]", cell.draw)
    if draw.func is campaigns.real_rounds:
        old, new, _ = draw.args
        return Recorded(old, new, together=True)
    if draw.func is campaigns.with_coins:
        old, new, _ = _args(draw.args[0])
        return Recorded(old, new, together=False)
    if draw.func is made_up:
        return MadeUp(*draw.args)
    raise ValueError(f"no single runs for {cell.name}")


# ---- kinds of suites ---------------------------------------------------------------------------

_FIFTY = Suite(50, Fraction(1, 10), ())
KINDS: dict[str, tuple[tuple[float, ...], int]] = {  # the chances of open cases, and always wrong
    "all 50 always pass": ((), 0),
    "40 always pass, 10 can go either way (70%)": ((0.7,) * 10, 0),
    "25 always pass, 5 always fail, 20 can go either way (70%)": ((0.7,) * 20, 5),
    "all 50 can go either way, mostly right (90%)": ((0.9,) * 50, 0),
    "all 50 can go either way (70%)": ((0.7,) * 50, 0),
    "all 50 can go either way (50%)": ((0.5,) * 50, 0),
}


def _kind(name: str, loss: Fraction) -> Truth:
    """Loses first by cases that always passed and are always lost now, and then evenly."""
    each, wrong = KINDS[name]
    suite = Suite(_FIFTY.cases, _FIFTY.margin, each, always_wrong=wrong)
    steady = suite.cases - len(each) - wrong
    lost = loss * suite.cases
    broken = min(steady, int(lost))
    fixed = ((1.0, 0.0),) * broken
    rest = float(lost - broken) / len(each) if each else 0.0
    return Truth(suite, tuple((log_odds(p), log_odds(p - rest)) for p in each), fixed)


def kind_cells() -> list[Cell]:
    """50 cases and a margin of 10 points. The loss is zero or 20 points, and nothing moves."""
    return [
        Cell(
            f"{name}; loss {float(loss):.0%}",
            _FIFTY.cases,
            _FIFTY.margin,
            partial(made_up, _kind(name, loss), Ground("still")),
            name,
            name,
            right,
        )
        for name in KINDS
        for loss, right in ((Fraction(0), PASS), (Fraction(1, 5), BLOCK))
    ]


# ---- outages -----------------------------------------------------------------------------------

OUTAGES: dict[str, Failing | None] = {
    "no outage": None,
    "nothing works any more": Failing(0.0),
    "20% of the right answers still come": Failing(0.2),
    "40% of the right answers still come": Failing(0.4),
    "60% of the right answers still come": Failing(0.6),
    "80% of the right answers still come": Failing(0.8),
    "nothing works any more in one run of each pair": Failing(0.0, both=False),
}


@dataclass(frozen=True)
class OutageCell:
    name: str
    line: str
    suite: str
    right: str
    truth: Truth
    failing: Failing | None


def outage_cells() -> list[OutageCell]:
    """The suites of bench/random_order, with no loss and with twice the margin."""
    return [
        OutageCell(f"{right}; {name}; {line}", line, name, right, truth(name), failing)
        for line, failing in OUTAGES.items()
        for truth, right in ((campaigns.nothing_changed, PASS), (campaigns.real_loss, BLOCK))
        for name in SUITES
    ]
