"""Precommit two certified RESERVE purchases. Capital is normalized to a barrier of one."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import lcm

from bench.frontier.design.reserve import floor
from bench.frontier.payoff import Payoff, Rows


def _validate(n: int, mean: int, side: str) -> None:
    if (
        type(n) is not int
        or type(mean) is not int
        or not 0 < mean < n <= 200
        or type(side) is not str
        or side not in ("pass", "block")
    ):
        raise ValueError("invalid cone design")


def envelope(mean: int, side: str, targets: Rows, scale: int) -> Payoff:
    """Least admissible majorant of a directionally monotone bounded target.

    Input and output are indexed [gain][loss]. The extra n bits make
    each backward average exact. Payoff independently checks the result.
    """
    n = len(targets) - 1
    _validate(n, mean, side)
    if type(scale) is not int or scale <= 0:
        raise ValueError("invalid target scale")
    sign = 1 if side == "pass" else -1
    rows: list[list[int]] = []
    for g, src in enumerate(targets):
        if len(src) != n - g + 1 or any(type(x) is not int or not 0 <= x <= scale for x in src):
            raise ValueError("invalid target lattice")
        row = [x << n for x in src]
        for j, x in enumerate(row):
            if (j and sign * (row[j - 1] - x) < 0) or (g and sign * (x - rows[g - 1][j]) < 0):
                raise ValueError("nonmonotone target")
        rows.append(row)
    for g in range(n - 1, -1, -1):
        row, up = rows[g], rows[g + 1]
        for j in range(n - g - 1, -1, -1):
            half, rem = divmod(row[j + 1] + up[j], 2)
            if rem:
                raise ArithmeticError("inexact majorant")
            row[j] = max(row[j], half, up[j + 1] if j + 1 < len(up) else 0)
    return Payoff(tuple(map(tuple, rows)), mean, side, scale << n)


@dataclass(frozen=True, slots=True)
class Tier:
    """Pay amount for aL-bG <= cutoff (PASS), or bG-aL <= cutoff (BLOCK)."""

    a: int
    b: int
    cutoff: int
    amount: Fraction

    def __post_init__(self) -> None:
        if (
            any(type(v) is not int for v in (self.a, self.b, self.cutoff))
            or self.a < 1
            or self.b < 0
            or type(self.amount) is not Fraction
            or not 0 < self.amount <= 1
        ):
            raise ValueError("invalid tier")


def staircase(n: int, mean: int, side: str, tiers: tuple[Tier, ...]) -> Payoff:
    """Multiple slopes, overlapping regions allowed. Pay the largest eligible amount."""
    _validate(n, mean, side)
    if not tiers:
        raise ValueError("missing tiers")
    sign = 1 if side == "pass" else -1
    scale = lcm(*(t.amount.denominator for t in tiers))
    levels = [(t, int(t.amount * scale)) for t in tiers]

    def target(loss: int, gain: int) -> int:
        return max(
            (v for t, v in levels if sign * (t.a * loss - t.b * gain) <= t.cutoff),
            default=0,
        )

    rows = tuple(tuple(target(j, g) for j in range(n - g + 1)) for g in range(n + 1))
    return envelope(mean, side, rows, scale)


def capped_product(
    n: int, mean: int, side: str, stake: int, cash: Fraction, slope: Fraction
) -> Payoff:
    """Certify min(1, cash + slope * common product) with one common denominator."""
    _validate(n, mean, side)
    if (
        type(stake) is not int
        or not 1 <= stake <= 63
        or type(cash) is not Fraction
        or type(slope) is not Fraction
        or not 0 <= cash < 1
        or slope <= 0
    ):
        raise ValueError("invalid product")
    sign = 1 if side == "pass" else -1
    base = 64 * (n - sign * mean)
    tie = base + sign * stake * mean
    common = lcm(cash.denominator, slope.denominator)
    den = common * base**n
    intercept, weight = int(cash * den), int(slope * common)
    loss = [(tie - sign * stake * n) ** k for k in range(n + 1)]
    gain = [(tie + sign * stake * n) ** k for k in range(n + 1)]
    equal = [tie**k for k in range(n + 1)]
    rows = tuple(
        tuple(
            min(den, intercept + weight * loss[j] * gain[g] * equal[n - j - g])
            for j in range(n - g + 1)
        )
        for g in range(n + 1)
    )
    return Payoff(rows, mean, side, den)


@dataclass(frozen=True, slots=True)
class Purchase:
    """A None table holds wealth unchanged, including exhausted capital."""

    wealth: Fraction
    table: Payoff | None

    def __post_init__(self) -> None:
        if type(self.wealth) is not Fraction or not 0 <= self.wealth < 1:
            raise ValueError("opening wealth must be an exact pre-crossing amount")
        if self.table is not None:
            floor(self.table, self.wealth)

    def value(self, loss: int, gain: int) -> Fraction:
        if self.table is None:
            return self.wealth
        t = floor(self.table, self.wealth)
        amount = self.table.factor(loss, gain) * self.table.normalizer
        return t + (1 - t) * amount


@dataclass(frozen=True, slots=True)
class Plan:
    """Fix both purchases from the prior prefix. Outer stopping and veto rules still apply."""

    n: int
    mean: int
    passing: Purchase
    blocking: Purchase

    def __post_init__(self) -> None:
        _validate(self.n, self.mean, "pass")
        for side, action in (("pass", self.passing), ("block", self.blocking)):
            table = action.table
            if table is not None and (
                table.direction != side or table.mean != self.mean or len(table.rows) != self.n + 1
            ):
                raise ValueError("mismatched purchase")

    def settle(self, pairs: Sequence[tuple[int | None, int | None]]) -> tuple[Fraction, Fraction]:
        """Exact next capitals. Missing observations are adverse for each direction."""
        if len(pairs) != self.n:
            raise ValueError("incomplete inventory")
        pl = pg = bl = bg = 0
        for old, new in pairs:
            if any(x is not None and (type(x) is not int or x not in (0, 1)) for x in (old, new)):
                raise ValueError("malformed paired outcome")
            worst = (new or 0) - (1 if old is None else old)
            best = (1 if new is None else new) - (old or 0)
            pl += worst < 0
            pg += worst > 0
            bl += best < 0
            bg += best > 0
        return self.passing.value(pl, pg), self.blocking.value(bl, bg)
