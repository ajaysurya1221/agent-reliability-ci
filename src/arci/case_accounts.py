"""Draws the cases of the random-cases rule and pays its bets.

docs/STATISTICS_RANDOM_CASES.md defines the rule. This file holds everything that its guarantee
needs. Each side, PASS and BLOCK, has three balances. Before a pair is drawn, case_bets.py proposes
tickets: whole numbers that say how likely each case is drawn and how the part of a balance that is
not at stake is spread over the cases. Whatever it proposes, the payment is fair, because `offer`
refuses tickets that are not positive and forms every sum itself. So a mistake in case_bets.py can
cost strength but never the error limit.

Only whole numbers are used, and every payment is rounded down. So every computer gets the same
balances.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from fractions import Fraction
from hashlib import sha256
from math import ceil, floor
from typing import NamedTuple

SCALE = 10**7  # a stake of b is the part b/SCALE of a balance
UNIT = 1 << 56  # the balance that every bet starts with
TARGET = 40  # a side has its verdict when its average balance is this many times the start
CAP = UNIT << 30  # a balance never grows beyond this

Pair = tuple[int, int] | None  # the old and the new result, 1 for a pass; None if lost


class Plan(NamedTuple):
    """The bets of one side, fixed before the first pair: the stakes and what each one weighs."""

    stakes: tuple[int, ...]
    weights: tuple[int, ...]


class Tickets(NamedTuple):
    """A proposal for the next pairs. All cases of one group get the same numbers.

    `cash` has one row for each bet, first those of PASS and then those of BLOCK.
    """

    group: tuple[int, ...]
    draw: tuple[int, ...]
    cash: tuple[tuple[int, ...], ...]


class IllegalTickets(RuntimeError):
    """The proof does not cover these numbers, so nothing is drawn. This is a mistake in ARCI."""


class Draws:
    """The random numbers of a campaign. They follow from the rule digest, which has the seed."""

    def __init__(self, rule_sha256: str) -> None:
        self._key = b"arci-cases/1" + bytes.fromhex(rule_sha256)

    def _bits(self, pair: int, attempt: int, count: int) -> int:
        """`count` bits, at most 224, that no other pair or attempt gets."""
        text = self._key + pair.to_bytes(4, "big") + attempt.to_bytes(4, "big")
        return int.from_bytes(sha256(text).digest()) & ((1 << count) - 1)

    def point(self, pair: int, below: int) -> int:
        """A whole number from 0 to below - 1, each with the same chance."""
        count = (below - 1).bit_length()
        attempt = 1
        while (found := self._bits(pair, attempt, count)) >= below:
            attempt += 1
        return found

    def old_first(self, pair: int) -> bool:
        """The coin: whether the old version runs first."""
        return self._bits(pair, 0, 1) == 0


class _Balances:
    """One side. `sign` is 1 for PASS and -1 for BLOCK."""

    def __init__(self, plan: Plan, margin: Fraction, sign: int) -> None:
        if len(plan.stakes) != len(plan.weights) or not plan.stakes:
            raise IllegalTickets("one weight for each stake")
        if not all(type(b) is int and 1 <= b < SCALE for b in plan.stakes):
            raise IllegalTickets("a stake must be a part of the balance")
        if not all(type(w) is int and w > 0 for w in plan.weights):
            raise IllegalTickets("a weight must be a positive whole number")
        self.plan = plan
        self.sign = sign
        # What one unit of stake must win back on average if the claim is false, rounded up.
        self.price = SCALE - floor(margin * SCALE) if sign > 0 else SCALE + ceil(margin * SCALE)
        self.values = [UNIT] * len(plan.stakes)

    @property
    def total(self) -> int:
        """The weighted sum of the balances. At the start it is UNIT times the weights."""
        return sum(w * v for w, v in zip(self.plan.weights, self.values, strict=True))

    @property
    def wealth(self) -> Fraction:
        return Fraction(self.total, UNIT * sum(self.plan.weights))

    @property
    def reached(self) -> bool:
        return self.total >= TARGET * UNIT * sum(self.plan.weights)


class Accounts:
    """The balances of both sides and the offer that the next pairs are drawn from."""

    def __init__(self, cases: int, margin: Fraction, plans: tuple[Plan, Plan]) -> None:
        if type(cases) is not int or cases < 1 or not 0 < margin < 1:
            raise ValueError("invalid number of cases or margin")
        self.cases = cases
        self.passing = _Balances(plans[0], margin, 1)
        self.blocking = _Balances(plans[1], margin, -1)
        self.chances = 0  # the sum of the draw tickets of all cases
        self._group: tuple[int, ...] = ()
        self._draw: tuple[int, ...] = ()
        self._cash: tuple[tuple[int, ...], ...] = ()
        self._sums: tuple[int, ...] = ()
        self._ends: list[int] = []
        self._members: list[list[int]] = []
        self._due: list[int] = []  # the cases that were drawn and not paid yet

    def offer(self, tickets: Tickets) -> None:
        """Take new tickets. Between a draw and its payment they are refused."""
        if self._due:
            raise IllegalTickets("the last pairs are not paid yet")
        group, draw, cash = tickets
        if len(group) != self.cases:
            raise IllegalTickets("one group for each case")
        members: list[list[int]] = [[] for _ in draw]
        for case, g in enumerate(group):
            if type(g) is not int or not 0 <= g < len(draw):
                raise IllegalTickets("a case is in no group")
            members[g].append(case)
        if len(cash) != len(self.passing.values) + len(self.blocking.values):
            raise IllegalTickets("one row of cash for each bet")
        for row in (draw, *cash):
            if len(row) != len(draw) or not all(type(v) is int and v > 0 for v in row):
                raise IllegalTickets("tickets must be positive whole numbers")

        def total(row: Sequence[int]) -> int:
            return sum(v * len(m) for v, m in zip(row, members, strict=True))

        ends: list[int] = []
        so_far = 0
        for v, m in zip(draw, members, strict=True):
            so_far += v * len(m)
            ends.append(so_far)
        self._group, self._draw, self._cash = tuple(group), tuple(draw), tuple(cash)
        self._sums = tuple(total(row) for row in cash)
        self._ends, self._members, self.chances = ends, members, so_far

    def pick(self, point: int) -> int:
        """Draw the case that owns this point. Each case owns as many points as it has tickets."""
        if not 0 <= point < self.chances:
            raise ValueError("no such point")
        g = bisect_right(self._ends, point)
        start = self._ends[g - 1] if g else 0
        case = self._members[g][(point - start) // self._draw[g]]
        self._due.append(case)
        return case

    def chance(self, case: int) -> Fraction:
        """The chance that a pair is this case, from the current offer."""
        return Fraction(self._draw[self._group[case]], self.chances)

    def pay(self, results: Sequence[Pair]) -> None:
        """Pay for all pairs that were drawn since the last payment, in the order of the draws."""
        if len(results) != len(self._due):
            raise ValueError("one result for each pair that was drawn")
        if not all(p is None or (len(p) == 2 and all(x in (0, 1) for x in p)) for p in results):
            raise ValueError("a pair must be two results of 0 or 1, or None")
        due, self._due = self._due, []
        for case, pair in zip(due, results, strict=True):
            g = self._group[case]
            row = 0
            for side in (self.passing, self.blocking):
                gain = 0 if pair is None else 1 + side.sign * (pair[1] - pair[0])
                for bet, stake in enumerate(side.plan.stakes):
                    kept = UNIT * (SCALE - stake) * self._cash[row][g] * self.chances
                    kept //= SCALE * self._sums[row] * self._draw[g]
                    won = UNIT * stake * gain * self.chances
                    won //= side.price * self.cases * self._draw[g]
                    side.values[bet] = min(CAP, side.values[bet] * (kept + won) // UNIT)
                    row += 1
