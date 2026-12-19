"""Research policy C. Precompute approximate finite-horizon crossing probabilities.

Only table construction uses floating point. Each lookup uses exact prior wealth
and returns a single rational stake for both directions for the whole next round.
No table can be selected by an ARCI rule or alter its crossing threshold.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import comb, floor, log2
from operator import mul

from arci.hashing import hash_record

_BINS = 64  # 1/4 bit bins, absorbing at target, clipped 16 bits below it
_Row = tuple[int, ...]
_Table = tuple[_Row, ...]
_Distribution = tuple[int, tuple[float, ...]]


def _binomial(n: int, p: float) -> list[tuple[int, float]]:
    return [
        (i, mass) for i in range(n + 1) if (mass := comb(n, i) * p**i * (1 - p) ** (n - i)) > 1e-15
    ]


@lru_cache(maxsize=64)
def _transitions(n: int, margin: F, differ: F, sign: int) -> tuple[_Distribution, ...]:
    """Integrate counts under no change (PASS) or twice the margin (BLOCK)."""
    loss = 0 if sign > 0 else 2 * margin
    changes = float(differ + loss)
    down = float((differ / 2 + loss) / (differ + loss))
    counts = [
        (minus, n - total, total - minus, prob * weight)
        for total, prob in _binomial(n, changes)
        for minus, weight in _binomial(total, down)
        if prob * weight > 1e-15
    ]
    kernels: list[_Distribution] = []
    for a in range(1, 33):
        lo, mid, hi = (
            4 * log2(1 + sign * (a / 64) * (d + float(margin)) / (1 - sign * float(margin)))
            for d in (-1, 0, 1)
        )
        weights = [0.0] * (2 * _BINS + 1)
        for minus, ties, plus, mass in counts:
            shift = min(_BINS, max(-_BINS, minus * lo + ties * mid + plus * hi))
            start = floor(shift)
            frac = shift - start
            weights[_BINS - start] += mass * (1 - frac)
            if frac:
                weights[_BINS - start - 1] += mass * frac
        first = next(i for i, x in enumerate(weights) if x)
        last = max(i for i, x in enumerate(weights) if x)
        kernels.append((first, tuple(weights[first : last + 1])))
    return tuple(kernels)


@lru_cache(maxsize=128)
def _solve(n: int, margin: F, differ: F, sign: int, left: int) -> tuple[_Table, tuple[float, ...]]:
    if not left:
        return (), (1.0,) + (0.0,) * _BINS
    table, values = _solve(n, margin, differ, sign, left - 1)
    padded = (1.0,) * _BINS + values + (values[-1],) * _BINS
    best = [1.0] + [-1.0] * _BINS
    row = [1] * (_BINS + 1)
    for a, (start, weights) in enumerate(_transitions(n, margin, differ, sign), 1):
        for x in range(1, _BINS + 1):
            i = x + start
            probability = sum(map(mul, weights, padded[i : i + len(weights)]))
            if probability > best[x] + 1e-14:
                best[x], row[x] = probability, a
    return (*table, tuple(row)), tuple(best)


def _bucket(num: int, den: int) -> int:
    # ceil(log2((40 / wealth)**4)) via integers, including exact powers of two.
    top, bottom = (40 * den) ** 4, num**4
    bits = max(0, top.bit_length() - bottom.bit_length())
    return min(_BINS, bits + (top > bottom << bits))


def _bounds(num: int, den: int) -> tuple[int, int, int, int]:
    shift = max(0, min(num.bit_length(), den.bit_length()) - 48)
    n, d = num >> shift, den >> shift
    return n, d + 1, n + 1, d


@dataclass(frozen=True)
class Policy:
    n: int
    margin: F
    differ: F
    passing: _Table
    blocking: _Table

    def digest(self) -> str:
        return hash_record(
            dict(
                policy="C/1",
                tasks=self.n,
                margin=str(self.margin),
                differ=str(self.differ),
                passing=self.passing,
                blocking=self.blocking,
            )
        )

    def __call__(self, r: int, pass_wealth: F, block_wealth: F) -> F:
        return self.from_ratios(r, pass_wealth.as_integer_ratio(), block_wealth.as_integer_ratio())

    def from_ratios(self, r: int, p: tuple[int, int], b: tuple[int, int]) -> F:
        if not 1 <= r <= len(self.passing) or min(*p, *b) <= 0:
            raise ValueError("invalid round or prior wealth")
        # Enclose both ratios cheaply. Only use an approximate comparison if
        # every point in the enclosure selects the same direction and bucket.
        pl, pd, ph, pe = _bounds(*p)
        bl, bd, bh, be = _bounds(*b)
        if pl * be >= bh * pd:
            passing = True
        elif bl * pe > ph * bd:
            passing = False
        else:
            passing = p[0] * b[1] >= b[0] * p[1]
        table = self.passing if passing else self.blocking
        low, high = (
            (_bucket(pl, pd), _bucket(ph, pe)) if passing else (_bucket(bl, bd), _bucket(bh, be))
        )
        x = low if low == high else _bucket(*(p if passing else b))
        return F(table[-r][x], 64)


def precompute(n: int, margin: F, k: int, differ: F = F(1, 5)) -> Policy:
    """Fix a reference model and both tables before observing any data."""
    if not (1 <= n <= 500 and 1 <= k <= 64 and margin > 0 and 0 < differ <= 1 - 2 * margin):
        raise ValueError("invalid policy grid or reference probabilities")
    return Policy(
        n, margin, differ, _solve(n, margin, differ, 1, k)[0], _solve(n, margin, differ, -1, k)[0]
    )
