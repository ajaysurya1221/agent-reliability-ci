"""Two remaining rounds, one direction, known working law. No draws or refitting.

All action costs and capital transitions use integers, rounded against the
bettor. Floating probabilities only rank actions in this analytical exercise.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from fractions import Fraction
from itertools import groupby
from math import fsum

from bench import low_train
from bench.frontier import control, payoff
from bench.frontier.design import reserve

N = 200
M = 2
MEAN = N * M // 100
GRID = 1 << 24
GAPS = (2, 4, 8, 16, 32, 50, 72)
Point = tuple[int, int]
Mass = tuple[float, ...]
Curve = tuple[list[int], list[float]]


def cuts(side: str, b: int) -> reserve.Thresholds:
    if side == "pass":
        return tuple(min(N - g + 1, max(0, (b + 2 * g) // 3 + 1)) for g in range(N + 1))
    if side == "block":
        return tuple(min(N - g + 1, max(0, (4 * g - b + 2) // 3)) for g in range(N + 1))
    raise ValueError("invalid side")


def product(side: str, stake: int, loss: int, gain: int) -> Point:
    """Specialization of centered.factor with all-zero history."""
    if (
        side not in ("pass", "block")
        or not 0 <= stake < 64
        or min(loss, gain) < 0
        or loss + gain > N
    ):
        raise ValueError("invalid common product")
    sign = 1 if side == "pass" else -1
    base = 64 * (100 - sign * M)
    u = base + sign * stake * M
    value = (u - sign * stake * 100) ** loss
    value *= (u + sign * stake * 100) ** gain
    return value * u ** (N - loss - gain), base**N


def terminal_events(side: str, support: list[Point]) -> list[tuple[int, list[bool]]]:
    """Same final event opportunities as the registered reference, including loss-only PASS."""
    if side not in ("pass", "block"):
        raise ValueError("invalid side")
    return [
        (
            (GRID * factor.denominator + factor.numerator - 1) // factor.numerator,
            [u * loss + v * gain <= bound for loss, gain in support],
        )
        for u, v, bound, factor in control.final_menu(N, M, int(side == "block"), True)
    ]


def terminal_curve(
    products: Sequence[list[Point]], events: Sequence[tuple[int, list[bool]]], mass: Mass
) -> Curve:
    """Best terminal crossing probability for each affordable capital bin."""
    steps: list[tuple[int, float]] = [(0, 0.0), (GRID, 1.0)]
    for cost, mask in events:
        steps.append((cost, fsum(p for p, hit in zip(mass, mask, strict=True) if hit)))
    for values in products:
        pairs = sorted(
            ((GRID * v + u - 1) // u, p) for (u, v), p in zip(values, mass, strict=True) if u >= v
        )
        total = 0.0
        for cost, rows in groupby(pairs, key=lambda row: row[0]):
            total += fsum(p for _, p in rows)
            steps.append((cost, min(1.0, total)))
    keys: list[int] = []
    scores: list[float] = []
    for cost, value in sorted(steps):
        if not scores or value > scores[-1]:
            keys.append(cost)
            scores.append(value)
    return keys, scores


def continuation(curve: Curve, mass: Mass, capital: list[int]) -> float:
    keys, scores = curve
    return fsum(
        prob * scores[bisect_right(keys, entry) - 1]
        for prob, entry in zip(mass, capital, strict=True)
    )


def study(side: str) -> None:
    laws = [low_train.law(N, M, noisy, 3 if side == "pass" else 5) for noisy in (0, 1)]
    support = [
        (loss, g) for loss in range(56) for g in range(32) if max(a[loss, g] for a in laws) > 1e-17
    ]
    masses = [tuple(float(law[loss, g]) for loss, g in support) for law in laws]
    if any(abs(fsum(row) - 1) > 1e-12 for row in masses):
        raise ArithmeticError("working law truncation too large")
    actions = [[product(side, k, loss, g) for loss, g in support] for k in range(64)]
    menu = payoff.levels(N, M, side)
    events = terminal_events(side, support)
    curves = [terminal_curve(actions, events, mass) for mass in masses]
    baseline: dict[Point, float] = {}
    for gap in GAPS:
        for k, mass in enumerate(masses):
            baseline[gap, k] = max(
                continuation(curves[k], mass, [min(GRID, (GRID * u) // (gap * v)) for u, v in rows])
                for rows in actions
            )
    single = dict(baseline)
    tier = dict(baseline)
    for b, _ in menu:
        for amount in (0, 16, 8, 4, 2):
            table = reserve.certify(
                MEAN,
                side,
                cuts(side, b),
                keep=cuts(side, b + 6) if amount else None,
                reserve=Fraction(1, amount) if amount else Fraction(0),
            )
            for gap in GAPS:
                if table.normalizer > Fraction(1, gap):
                    continue
                t = reserve.floor(table, Fraction(1, gap))
                numerator, denominator = t.as_integer_ratio()
                capital = [
                    GRID
                    * (numerator * table.scale + (denominator - numerator) * table.rows[g][loss])
                    // (denominator * table.scale)
                    for loss, g in support
                ]
                for k, mass in enumerate(masses):
                    value = continuation(curves[k], mass, capital)
                    if not amount:
                        single[gap, k] = max(value, single[gap, k])
                    tier[gap, k] = max(value, tier[gap, k])
    for gap, k in sorted(baseline):
        values = (a[gap, k] for a in (baseline, single, tier))
        print(side, ("quiet", "noisy")[k], gap, *(f"{100 * v:.6f}" for v in values), flush=True)


if __name__ == "__main__":
    print("direction model gap product_pct plus_majorant_pct plus_tier_pct")
    for direction in ("pass", "block"):
        study(direction)
