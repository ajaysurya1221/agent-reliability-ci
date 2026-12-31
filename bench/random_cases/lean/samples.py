"""Made-up inputs for compare.py: margins, stakes, tickets, balances and results.

The answers are not here. The numbers come from fixed seeds, so every run compares the same inputs.
Only `randrange`, `random` and `choice` are used, because they give the same numbers in every
supported version of Python.
"""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction
from random import Random
from typing import NamedTuple

from arci.case_accounts import CAP, SCALE, UNIT, Pair, Plan, Tickets

PAYMENT_SEED = 0xCA5E_0001
MADE_SEED = 0xCA5E_0002
LOST_SEED = 0xCA5E_0003
OWN_SEED = 0xCA5E_0004
MOST_CASES = 40
RESULTS: tuple[Pair, ...] = ((0, 0), (0, 1), (1, 0), (1, 1), None)
# Half of these are whole numbers of ten-millionths, and the others are not.
MARGINS = ("1/2", "1/3", "2/7", "1/5", "1/10", "1/13", "1/20", "1/30")


def margin(rng: Random) -> Fraction:
    """Any fraction between 0 and 1, also very close to both ends."""
    below = rng.choice((10, 100, SCALE, 3 * SCALE + 1, 10**9 + 7, 10**24 + 7))
    return rng.choice(
        (
            Fraction(rng.randrange(1, below), below),
            Fraction(rng.randrange(1, SCALE), SCALE),
            Fraction(1, below),
            Fraction(below - 1, below),
        )
    )


def margin_text(rng: Random) -> str:
    """A margin that a rule file can have: both numbers have at most 7 digits."""
    if rng.randrange(3):
        return rng.choice(MARGINS)
    below = rng.choice((10, 997, 1_000_000, 9_999_991, 9_999_999))
    m = Fraction(rng.choice((1, below - 1, rng.randrange(1, below))), below)
    return f"{m.numerator}/{m.denominator}"


def stake(rng: Random) -> int:
    return rng.choice((1, SCALE - 1, SCALE // 2, rng.randrange(1, SCALE), rng.randrange(1, SCALE)))


def plan(rng: Random) -> Plan:
    count = rng.randrange(1, 6)
    return Plan(
        tuple(stake(rng) for _ in range(count)),
        tuple(rng.choice((1, rng.randrange(1, 100), 10**9)) for _ in range(count)),
    )


def tickets(rng: Random, cases: int, bets: int, most: tuple[int, ...]) -> Tickets:
    """Any groups of cases, and for each group and row a number up to one of `most`."""
    groups = rng.randrange(1, cases + 1)
    group = [*range(groups), *(rng.randrange(groups) for _ in range(cases - groups))]
    for i in range(cases - 1, 0, -1):
        j = rng.randrange(i + 1)
        group[i], group[j] = group[j], group[i]

    def row() -> tuple[int, ...]:
        limit = rng.choice(most)
        return tuple(rng.choice((1, rng.randrange(1, limit + 1))) for _ in range(groups))

    return Tickets(tuple(group), row(), tuple(row() for _ in range(bets)))


def balance(rng: Random) -> int:
    return rng.choice(
        (
            UNIT,
            0,
            1,
            CAP,
            CAP - 1,
            rng.randrange(UNIT),
            rng.randrange(100 * UNIT),
            rng.randrange(CAP),
        )
    )


class Made:
    """Takes the place of ARCI's way to choose the bets: any stakes, any weights, any tickets."""

    def __init__(self, rng: Random, cases: int) -> None:
        self._rng = rng
        self._cases = cases
        # With small numbers a campaign lives longer. With large ones it reaches the cap and 0. In
        # between, one pair can bring both sides to 40.
        self._most = rng.choice(((1,), (2, 3), (300,), (1, 300), (1, 10**6, 10**17)))
        self.plans = (plan(rng), plan(rng))
        self.new: Tickets | None = None

    def propose(self) -> Tickets:
        bets = sum(len(p.stakes) for p in self.plans)
        self.new = tickets(self._rng, self._cases, bets, self._most)
        return self.new

    def observe(self, case: int, pair: Pair) -> None:
        """It learns nothing."""


class Same:
    """One account of half the money on each side, and always the same tickets."""

    def __init__(
        self, draw: tuple[int, ...], cash: tuple[tuple[int, ...], ...] | None = None
    ) -> None:
        self.plans = (Plan((SCALE // 2,), (1,)), Plan((3 * SCALE // 4,), (1,)))
        even = (1,) * len(draw)
        self._tickets = Tickets(tuple(range(len(draw))), draw, cash or (even, even))
        self.new: Tickets | None = None

    def propose(self) -> Tickets:
        self.new = self._tickets
        return self.new

    def observe(self, case: int, pair: Pair) -> None:
        """It learns nothing."""


Result = Callable[[int, int], Pair]  # from the number of the pair and the case


class Kind(NamedTuple):
    """How the pairs of a campaign come out. The chances of one case are those of `case % 7`."""

    worse: float = 0.0  # only the old version passes
    better: float = 0.0  # only the new version passes
    failed: float = 0.0  # both fail
    lost: float = 0.0
    broken: int = 0  # so many of 7 cases fail with the new version for sure
    first_lost: bool = False
    down_from: int = 10**9  # after this pair everything fails

    def result(self, rng: Random) -> Result:
        def one(pair: int, case: int) -> Pair:
            point = rng.random()
            if self.first_lost and pair == 1:
                return None
            for chance, found in (
                (self.lost, None),
                (1.0 if pair > self.down_from else self.failed, (0, 0)),
                (1.0 if case % 7 < self.broken else self.worse, (1, 0)),
                (self.better, (0, 1)),
            ):
                if point < chance:
                    return found
                point = rng.random()
            return 1, 1

        return one


KINDS = (
    Kind(),
    Kind(failed=0.05),
    Kind(worse=0.03, better=0.03, failed=0.1),
    Kind(better=0.4),
    Kind(better=0.1, worse=0.02, lost=0.002),
    Kind(worse=0.15, better=0.05, failed=0.2),
    Kind(worse=0.5),
    Kind(worse=1.0),
    Kind(broken=1),
    Kind(broken=3, failed=0.1, lost=0.005),
    Kind(broken=7),
    Kind(lost=0.03),
    Kind(lost=0.3),
    Kind(lost=0.6, worse=0.3),
    Kind(first_lost=True),
    Kind(failed=0.6),
    Kind(down_from=1),
    Kind(down_from=20, worse=0.02),
    Kind(down_from=60, better=0.02, failed=0.1),
    Kind(worse=0.25, better=0.25, failed=0.25),
)
