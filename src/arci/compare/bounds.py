"""The range for an average change over tests that differ from each other.

Each test gives one change between -1 and +1. For independent tests, the range built here holds
the average of their true changes in at least 95 of 100 comparisons, for any number of tests and
without the tests being alike. It is Theorem 5.2 of arXiv 2603.10329v4, in the form of its
equations (74) to (77). Record 0044 has the formula, a short proof and the checks.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

SIDE = 0.025
"""The chance of a miss that each end of the range may have."""

TOUCH = 1e-9
"""An end this close to zero counts as touching it, so rounding never names a winner."""

WORK = 25_000_000
"""Steps allowed per end. Every group size gives a valid end, so leaving large ones out is safe."""


def _balanced(values: Sequence[float], mean: float) -> list[float]:
    """The values, taken from whichever end of the sorted list keeps the running mean in place.

    The order of the tests cannot matter, and a long run of large values cannot overflow.
    """
    ordered = sorted(values)
    low, high = 0, len(ordered) - 1
    result: list[float] = []
    total = 0.0
    while low <= high:
        if total >= len(result) * mean:
            value = ordered[low]
            low += 1
        else:
            value = ordered[high]
            high -= 1
        result.append(value)
        total += value
    return result


def _largest_group(n: int, mean: float, spread: float) -> int:
    """How large the groups need to be: the best size is near mean / spread * sqrt(2n ln 40)."""
    wanted = n
    if spread > 0:
        wanted = min(n, int(3 * mean / spread * math.sqrt(2 * n * math.log(1 / SIDE))) + 60)
    return max(1, min(wanted, WORK // n))


def lower_mean(values: Sequence[float], side: float = SIDE) -> float:
    """The lower end for the average of independent values between 0 and 1.

    With ``A_k`` the average product over all groups of ``k`` values, it is the largest
    ``(side * A_k) ** (1 / k)``. Values are divided by their mean first and multiplied back after.
    """
    n = len(values)
    mean = math.fsum(values) / n
    if mean <= 0:
        return 0.0
    if all(value == values[0] for value in values):
        return float(mean * side ** (1 / n))
    spread = math.sqrt(math.fsum((value - mean) ** 2 for value in values) / n)
    size = _largest_group(n, mean, spread)
    products = [1.0] + [0.0] * size
    for count, value in enumerate(_balanced(values, mean), 1):
        scaled = value / mean
        for k in range(min(count, size), 0, -1):
            products[k] = ((count - k) * products[k] + k * scaled * products[k - 1]) / count
    log_side = math.log(side)
    best = max((log_side + math.log(a)) / k for k, a in enumerate(products) if k and a > 0)
    return mean * math.exp(best)


def lower(changes: Sequence[float]) -> float:
    """The lower end for the average of changes between -1 and +1."""
    return 2 * lower_mean([(1 + change) / 2 for change in changes]) - 1


def upper(changes: Sequence[float]) -> float:
    """The upper end: the lower end of the mirrored changes."""
    return -lower([-change for change in changes])
