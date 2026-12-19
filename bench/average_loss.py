"""Offline fixed-mixture test of running conditional mean loss.

This experiment has no decision or CLI integration. See STATISTICS_CENTERED.md
for the compensator argument and the weaker claim it permits.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from math import prod

from arci.centered import Pair

# Uniform prior. Each component keeps the same stake at every look.
STAKES = (4, 8, 12, 16, 20, 24, 28)


def scale(history: Sequence[int], points: int, completed: int) -> int:
    """Shrink the entire prediction vector, never a component's stake."""
    n = len(history)
    total = sum(history)
    a = max(STAKES)
    ceiling = completed + 4
    for sign, x in ((1, n * max(history) - total), (-1, total - n * min(history))):
        y = n * (32 - a) * (100 - sign * points)
        ceiling = max(ceiling, (100 * a * x + y - 1) // y)
    return ceiling


class _Side:
    def __init__(self, sign: int) -> None:
        self.sign = sign
        self.numerators = [1] * len(STAKES)
        self.denominator = 1

    def update(self, scores: Sequence[int], d: int, points: int, values: Sequence[int]) -> None:
        q = len(scores) * d
        total = sum(scores)
        base = 64 * (100 - self.sign * points) * q
        deviations = Counter(
            self.sign * (100 * (v * q - len(scores) * s + total) + points * q)
            for s, v in zip(scores, values, strict=True)
        )
        for j, stake in enumerate(STAKES):
            self.numerators[j] *= prod(
                (base + stake * x) ** count for x, count in deviations.items()
            )
        self.denominator *= base ** len(scores)

    @property
    def crossed(self) -> bool:
        return sum(self.numerators) >= 40 * len(STAKES) * self.denominator

    def value(self) -> Fraction:
        return Fraction(sum(self.numerators), len(STAKES) * self.denominator)


class RunningMean:
    """A complete-round research trace. Inspect each prefix, never restart."""

    def __init__(self, tasks: int, points: int) -> None:
        if type(tasks) is not int or tasks < 1 or type(points) is not int or not 0 < points < 100:
            raise ValueError("expected positive tasks and an integer margin in [1, 99]")
        self.points = points
        self.scores = [0] * tasks
        self.round = 0
        self.passing, self.blocking = _Side(1), _Side(-1)

    def step(self, pairs: Sequence[Pair]) -> tuple[bool, bool]:
        if len(pairs) != len(self.scores):
            raise ValueError("one pair per task required")
        d = scale(self.scores, self.points, self.round)
        lower: list[int] = []
        upper: list[int] = []
        next_scores = self.scores.copy()
        for i, (a, b) in enumerate(pairs):
            if any(x is not None and (type(x) is not int or x not in (0, 1)) for x in (a, b)):
                raise ValueError("expected 0, 1 or None")
            lower.append((b or 0) - (1 if a is None else a))
            upper.append((1 if b is None else b) - (a or 0))
            if a is not None and b is not None:
                next_scores[i] += b - a
        self.passing.update(self.scores, d, self.points, lower)
        self.blocking.update(self.scores, d, self.points, upper)
        self.scores = next_scores
        self.round += 1
        return self.passing.crossed, self.blocking.crossed
