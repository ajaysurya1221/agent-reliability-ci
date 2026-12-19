"""Offline small-suite interval for a gain-aware event. Never price a live wager here.

Use rational arithmetic throughout. Even an interrupted branch-and-bound run
returns an enclosure. No claim of attaining the supremum at a searched law.
"""

from __future__ import annotations

from fractions import Fraction as F
from functools import lru_cache
from heapq import heappop, heappush
from itertools import combinations_with_replacement
from math import comb
from typing import NamedTuple

from bench.v4.reserve import Tier, staircase

Triple = tuple[F, F, F]
ZERO: Triple = F(0), F(0), F(0)


class Shape(NamedTuple):
    loss: int
    gain: int
    lt: int
    gt: int
    lg: int

    def weights(self) -> Triple:
        return F(self.lt), F(self.gt), F(2 * self.lg)

    def target(self, mean: int, side: str) -> int:
        net = self.loss - self.gain
        if side == "pass":
            return mean - net + self.gt + self.lg
        return net + self.lt + self.lg - mean


class Interval(NamedTuple):
    lower: F
    upper: F
    splits: int


@lru_cache(maxsize=2048)
def _binomial(count: int, prob: F) -> tuple[tuple[int, ...], int]:
    x, den = prob.as_integer_ratio()
    return (
        tuple(comb(count, k) * x**k * (den - x) ** (count - k) for k in range(count + 1)),
        den**count,
    )


def probability(shape: Shape, probs: Triple, side: str, cutoff: int) -> F:
    """Probability of the score event at a fixed product law, unused tasks tied.

    probs = (P(loss on LT), P(gain on GT), P(loss on LG)).
    """
    if (
        side not in ("pass", "block")
        or type(cutoff) is not int
        or any(type(n) is not int or n < 0 for n in shape)
        or sum(shape) > 200
        or any(type(x) is not F or not 0 <= x <= 1 for x in probs)
    ):
        raise ValueError("invalid edge law")
    lt, d1 = _binomial(shape.lt, probs[0])
    gt, d2 = _binomial(shape.gt, probs[1])
    lg, d3 = _binomial(shape.lg, probs[2])
    total = 0
    for i, x in enumerate(lt):
        for j, y in enumerate(gt):
            for k, z in enumerate(lg):
                loss = shape.loss + i + k
                gain = shape.gain + j + shape.lg - k
                score = 3 * loss - 2 * gain if side == "pass" else 4 * gain - 3 * loss
                if score <= cutoff:
                    total += x * y * z
    return F(total, d1 * d2 * d3)


def _evaluate(shape: Shape, z: Triple, side: str, cutoff: int) -> F:
    a, b, c = (v / w if w else F(0) for v, w in zip(z, shape.weights(), strict=True))
    probs = (a, 1 - b, c) if side == "pass" else (1 - a, b, 1 - c)
    return probability(shape, probs, side, cutoff)


def _replace(x: Triple, i: int, value: F) -> Triple:
    result = list(x)
    result[i] = value
    return result[0], result[1], result[2]


def enclose(
    n: int,
    mean: int,
    side: str,
    cutoff: int,
    *,
    tolerance: F = F(1, 1000),
    max_splits: int = 20_000,
) -> Interval:
    """Enclose the independent-task supremum over the complete edge family for n<=8."""
    if (
        type(n) is not int
        or type(mean) is not int
        or not 0 < mean < n <= 8
        or side not in ("pass", "block")
        or type(cutoff) is not int
        or type(tolerance) is not F
        or not 0 < tolerance < 1
        or type(max_splits) is not int
        or max_splits < 0
    ):
        raise ValueError("unsupported pricing request")
    lower = F(0)
    queue: list[tuple[F, Shape, Triple, Triple]] = []

    def add(shape: Shape, lo: Triple, hi: Triple) -> None:
        nonlocal lower
        # z is a vector of adverse contributions in expected task units.
        # Every feasible point lies on sum(z)=h. Project to each axis.
        h = shape.target(mean, side)
        top, bottom = sum(hi), sum(lo)
        if top < h or h < bottom:
            return
        for i in range(3):
            a, b = lo[i], hi[i]
            lo = _replace(lo, i, max(a, h - top + b))
            hi = _replace(hi, i, min(b, h - bottom + a))
        # Event probability decreases with every coordinate. The favorable
        # corner is an upper bound, generally outside the equality plane.
        upper = _evaluate(shape, lo, side, cutoff)
        if upper <= lower:
            return
        if lo == hi:
            lower = upper
            return
        ratio = F(h - sum(lo), sum(hi) - sum(lo))
        witness = lo
        for i in range(3):
            witness = _replace(witness, i, lo[i] + ratio * (hi[i] - lo[i]))
        if sum(witness) != h:
            raise ArithmeticError("invalid equality witness")
        lower = max(lower, _evaluate(shape, witness, side, cutoff))
        if upper > lower:
            heappush(queue, (-upper, shape, lo, hi))

    # Enumerate every weak composition into L, G, LT, GT, LG and tie.
    for a, b, c, d, e in combinations_with_replacement(range(n + 1), 5):
        shape = Shape(a, b - a, c - b, d - c, e - d)
        add(shape, ZERO, shape.weights())
    count = 0
    while queue and -queue[0][0] > lower + tolerance and count < max_splits:
        _, shape, lo, hi = heappop(queue)
        axis = max(range(3), key=lambda i: hi[i] - lo[i])
        mid = (lo[axis] + hi[axis]) / 2
        add(shape, lo, _replace(hi, axis, mid))
        add(shape, _replace(lo, axis, mid), hi)
        count += 1
    return Interval(lower, max(lower, -queue[0][0]) if queue else lower, count)


def counterexamples() -> list[tuple[str, int, F, F]]:
    """Verify four 200/2 boundary witnesses. Old estimates are archived decimal strings."""
    results: list[tuple[str, int, F, F]] = []
    for side, cutoff, fixed, k, price in (
        ("pass", 0, 1, 24, "0.04600354227550164"),
        ("pass", -4, 0, 22, "0.02097022348784036"),
        ("pass", -16, 0, 53, "0.002227218322387764"),
        ("block", -28, 3, 39, "0.06976147045621753"),
    ):
        # Fixed losses, k loss/gain tasks, all remaining tasks ties.
        p = F(k + 4 - fixed, 2 * k)
        prob = probability(Shape(fixed, 0, 0, 0, k), (F(0), F(0), p), side, cutoff)
        if fixed + k * (2 * p - 1) != 4 or not F(price) < prob:
            raise ArithmeticError("witness failed")
        results.append((side, cutoff, prob, F(price)))
    return results


if __name__ == "__main__":
    for side, cutoff, prob, price in counterexamples():
        print("200/2", side, cutoff, "null expectation", float(prob / price))
    for side, cutoff in (("pass", 0), ("block", -9)):
        for n in (4, 6, 8):
            interval = enclose(n, 2, side, cutoff)
            tier = Tier(3, 2 if side == "pass" else 4, cutoff, F(1))
            cost = staircase(n, 2, side, (tier,)).normalizer
            print(n, side, cutoff, interval, "cone cost", cost, flush=True)
