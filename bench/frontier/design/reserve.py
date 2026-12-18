"""Certify a target for normalized wealth after the next paid pair.

A hit needs wealth one. An optional larger event reserves a smaller amount
for a future wager. Inputs must be chosen before either arm is observed.
This is a mathematical design primitive, disconnected from the scored rule.
"""

from __future__ import annotations

from fractions import Fraction

from bench.frontier.payoff import Payoff

Thresholds = tuple[int, ...]


def _validate(cuts: Thresholds, n: int) -> None:
    if type(cuts) is not tuple or len(cuts) != n + 1:
        raise ValueError("one cutoff per gain count required")
    for g, cut in enumerate(cuts):
        if type(cut) is not int or not 0 <= cut <= n - g + 1:
            raise ValueError("cutoff outside support")
        if g and cut < min(cuts[g - 1], n - g + 1):
            raise ValueError("non-monotone cutoff")


def certify(
    mean: int,
    side: str,
    event: Thresholds,
    *,
    keep: Thresholds | None = None,
    reserve: Fraction = Fraction(0),
) -> Payoff:
    """PASS iff L < event[G], BLOCK iff L >= event[G]. Same encoding for keep.

    Return the least admissible majorant M and its exact price C. An
    affordable purchase requires C <= current normalized wealth w.
    """
    if type(event) is not tuple or not 3 <= len(event) <= 201:
        raise ValueError("unsupported suite")
    n = len(event) - 1
    if type(side) is not str or side not in ("pass", "block"):
        raise ValueError("unknown direction")
    if type(reserve) is not Fraction or not 0 <= reserve < 1 or (keep is None) != (reserve == 0):
        raise ValueError("invalid reserve or missing continuation region")
    broader = event if keep is None else keep
    _validate(event, n)
    _validate(broader, n)
    is_pass = side == "pass"
    if any((a > b if is_pass else a < b) for a, b in zip(event, broader, strict=True)):
        raise ValueError("events must be nested")
    unit = reserve.denominator << n
    residual = reserve.numerator << n
    rows = [[0] * (n - g + 1) for g in range(n + 1)]
    for g in range(n, -1, -1):
        row = rows[g]
        for loss in range(n - g, -1, -1):
            hit = (loss < event[g]) == is_pass
            retain = (loss < broader[g]) == is_pass
            value = unit if hit else residual if retain else 0
            if loss + g < n:
                average, remainder = divmod(row[loss + 1] + rows[g + 1][loss], 2)
                if remainder:
                    raise ArithmeticError("inexact majorant")
                value = max(value, average)
            if loss + g + 2 <= n:
                value = max(value, rows[g + 1][loss + 1])
            row[loss] = value
    return Payoff(tuple(map(tuple, rows)), mean, side, unit)


def floor(table: Payoff, wealth: Fraction) -> Fraction:
    """Largest constant t under the affine purchase t + (1-t)M <= 1.

    The e-factor is the purchased normalized wealth divided by opening
    wealth. Use one independently certified purchase per direction.
    """
    if (
        type(wealth) is not Fraction
        or not table.normalizer <= wealth < 1
        or any(max(row) > table.scale for row in table.rows)
    ):
        raise ValueError("unaffordable or unbounded purchase")
    return (wealth - table.normalizer) / (1 - table.normalizer)


def factor(table: Payoff, wealth: Fraction, loss: int, gain: int) -> Fraction:
    """Exact round factor for one precommitted table and opening wealth."""
    t = floor(table, wealth)
    value = table.factor(loss, gain) * table.normalizer
    return (t + (1 - t) * value) / wealth
