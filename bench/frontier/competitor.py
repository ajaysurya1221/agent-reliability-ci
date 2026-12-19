"""Independent, untrained deadline-aware betting baseline for paired outcomes.

For D = candidate - baseline, margin d and sign s (+1 PASS, -1 BLOCK),
let Z = s*(D+d)/(1-s*d). A common predictable fraction q in [0,1) bets
1+q*Z on every task. Under the corresponding conditional null the average
conditional mean of Z is nonpositive. Factors are positive and, by task
independence and AM-GM, the expected product is at most one, even when the
task laws differ. Adverse missing completions only reduce it. Thus Ville
controls crossings at 40/40 (100 tasks) and 72/50 (200) from unit capital.

The policy combines the quadratic Kelly approximation and a finite-horizon
objective inspired by Taga et al. (arXiv 2603.19551). It estimates the
per-round sums of Z and Z^2 from the paid prefix and one pseudo-round at
the boundary with losses and ties only. Write a,v for these estimates.
Under a diffusion approximation, the final log wealth increment over r
rounds has mean r*(q*a-q^2*v/2) and SD q*sqrt(r*v). To maximize the
approximate chance of clearing a remaining log gap b, minimize
b/q + r*q*v/2, giving q=sqrt(2*b/(r*v)). Use 3/4 of that target and 1/4
of the growth-optimal a/v, each clipped and discretized to sixty-fourths.
Use 11/8 for 2*ln(2) with gaps in bits. These approximations choose stakes
only. They never decide a crossing. No fitted tables or early retirement.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from functools import cache
from importlib import import_module
from math import isqrt
from typing import Any

from arci.change_tuned import ERROR_DENOMINATOR
from bench.ledger_policy import BLOCK, ERROR, INC, PASS

_BITS = 32
_TICK = 1 << (_BITS - 8)
_SIGN = (1, -1)
Pair = tuple[int | None, int | None]


@cache
def log_ticks(num: int, den: int) -> int:
    """Exact floor of 2^32 log2(num/den) via outward-rounded binary squaring."""
    exponent = num.bit_length() - den.bit_length()
    if (num << max(-exponent, 0)) < (den << max(exponent, 0)):
        exponent -= 1
    unit = 1 << 128
    p, q = (unit * num) << max(-exponent, 0), den << max(exponent, 0)
    lo, hi = p // q, (p + q - 1) // q
    for _ in range(_BITS):
        lo, hi = (lo * lo) // unit, (hi * hi + unit - 1) // unit
        exponent *= 2
        if lo >= 2 * unit:
            lo, hi = lo // 2, (hi + 1) // 2
            exponent += 1
        elif hi >= 2 * unit:
            raise ArithmeticError("log interval straddles a bit")
    return exponent


def _factors(m: int, s: int, k: int) -> tuple[int, int, int, int]:
    den = 64 * (100 - s * m)
    tie = den + k * s * m
    return tie - 100 * k * s, tie, tie + 100 * k * s, den


@cache
def increments(m: int, s: int, k: int) -> tuple[int, int, int]:
    a, b, c, d = _factors(m, s, k)
    return log_ticks(a, d), log_ticks(b, d), log_ticks(c, d)


def _targets(n: int, m: int) -> tuple[int, int]:
    if type(n) is not int or n not in (100, 200) or type(m) is not int or m not in (2, 3):
        raise ValueError("expected 100 or 200 tasks and a 2- or 3-point margin")
    return (40, 40) if n == 100 else (72, 50)


def reference(n: int, m: int, cap: int, rows: Iterable[Sequence[Pair]]) -> int:
    """Exact scalar comparator. Return five times rounds plus the verdict code."""
    targets = _targets(n, m)
    if type(cap) is not int or not 9 <= cap <= 20:
        raise ValueError("invalid comparator deadline")
    remaining = [log_ticks(v, 1) for v in targets]
    numer = [1, 1]
    denom = [1, 1]
    linear = [0, 0]
    square = [n * m * (100 - m)] * 2
    baseline = [0]
    errors = 0
    veto = False
    stream = iter(rows)
    for t in range(cap):
        row = next(stream, None)
        if (
            row is None
            or len(row) != n
            or any(
                x is not None and (type(x) is not int or x not in (0, 1))
                for pair in row
                for x in pair
            )
        ):
            raise ValueError("incomplete or malformed round")
        for j, s in enumerate(_SIGN):
            v = square[j]
            gap = min(16384, max(1, (remaining[j] + _TICK - 1) // _TICK))
            deadline = 11 * 64**2 * gap * (t + 1) * (100 - s * m) ** 2 // (8 * 256 * (cap - t) * v)
            h = min(63, isqrt(deadline))
            k = min(63, max(0, (64 * linear[j] + v // 2) // v))
            stake = max(1, (3 * h + k + 2) // 4)
            bad = 1 if s == 1 else 0
            delta = [((1 - bad) if b is None else b) - (bad if a is None else a) for a, b in row]
            loss, gain = delta.count(-1), delta.count(1)
            ties = n - loss - gain
            linear[j] += s * (100 * (gain - loss) + n * m) * (100 - s * m)
            square[j] += (100 - m) ** 2 * loss + (100 + m) ** 2 * gain + m * m * ties
            x, y, z, base = _factors(m, s, stake)
            numer[j] *= x**loss * y**ties * z**gain
            denom[j] *= base**n
            i0, i1, i2 = increments(m, s, stake)
            remaining[j] -= i0 * loss + i1 * ties + i2 * gain
        u = t + 1
        mid = u // 2
        missing = sum(x is None for pair in row for x in pair)
        errors += missing
        baseline.append(baseline[-1] + sum(a == 1 for a, _ in row))
        veto |= missing * ERROR_DENOMINATOR > 2 * n or (
            u >= 4 and 5 * abs(u * baseline[mid] - mid * baseline[u]) >= n * mid * (u - mid)
        )
        passed = numer[0] >= targets[0] * denom[0]
        blocked = numer[1] >= targets[1] * denom[1]
        if errors * ERROR_DENOMINATOR > 2 * n * u:
            return 5 * u + ERROR
        if blocked:
            return 5 * u + (INC if passed else BLOCK)
        if passed:
            return 5 * u + (INC if veto else PASS)
    return 5 * cap + INC


def pack(n: int, m: int, old: Any, new: Any, masks: tuple[Any, Any] | None = None) -> Any:
    """Return uint8 [campaign, deadline 9..20] outcomes, with exact edge replay."""
    np = import_module("numpy")
    targets = _targets(n, m)
    if masks is not None and (type(masks) is not tuple or len(masks) != 2):
        raise ValueError("two missing masks required")
    for x in (old, new, *(masks or ())):
        if (
            type(x) is not np.ndarray
            or x.dtype != bool
            or x.ndim != 3
            or x.shape != (len(old), 20, n)
        ):
            raise ValueError("expected Boolean [batch,20,n] arrays")

    def count(mask: Any) -> Any:
        return mask.sum(2, dtype=np.int64)

    if masks is None:
        a = (count(old & ~new), count(~old & new))
        observed = (a, a)
        missing = np.zeros(old.shape[:2], np.int64)
        baseline = count(old)
    else:
        x, y = masks
        lo, hi = old & ~x, old | x
        low, high = new & ~y, new | y
        observed = ((count(hi & ~low), count(~hi & low)), (count(lo & ~high), count(~lo & high)))
        missing = count(x) + count(y)
        baseline = count(lo)
    baseline = baseline.cumsum(1)
    errors = missing.cumsum(1)
    caps = np.arange(9, 21, dtype=np.int64)[None, :]
    shape = (len(old), 12)
    active = np.ones(shape, bool)
    edge = np.zeros(shape, bool)
    veto = np.zeros(len(old), bool)
    result = np.broadcast_to(5 * caps + INC, shape).astype(np.uint8)
    distance = [np.full(shape, log_ticks(target, 1), dtype=np.int64) for target in targets]
    linear = np.zeros((2, len(old), 1), np.int64)
    square = np.full_like(linear, n * m * (100 - m))
    steps = np.array([[increments(m, s, k) for k in range(64)] for s in _SIGN], dtype=np.int64)
    squares = np.arange(64, dtype=np.int64) ** 2
    for t in range(20):
        u = t + 1
        mid = u // 2
        hit = []
        rounds = np.maximum(1, caps - t)
        for j, s in enumerate(_SIGN):
            # Every choice uses only observations from the first t completed rounds.
            v = square[j]
            gap = np.clip((distance[j] + _TICK - 1) // _TICK, 1, 16384)
            target = 11 * 64**2 * gap * (t + 1) * (100 - s * m) ** 2 // (8 * 256 * rounds * v)
            h = np.searchsorted(squares, target, side="right") - 1
            k = np.clip((64 * linear[j] + v // 2) // v, 0, 63)
            stake = np.maximum(1, (3 * h + k + 2) // 4)
            loss, gain = (a[:, t, None] for a in observed[j])
            ties = n - loss - gain
            linear[j] += s * (100 * (gain - loss) + n * m) * (100 - s * m)
            v += (100 - m) ** 2 * loss + (100 + m) ** 2 * gain + m * m * ties
            distance[j] -= (
                steps[j, stake, 0] * loss + steps[j, stake, 1] * ties + steps[j, stake, 2] * gain
            )
            # Each individual log increment was rounded down by <1 tick.
            # With one rounded threshold, crossings outside this band are exact.
            edge |= active & (distance[j] >= 0) & (distance[j] < n * u)
            hit.append(distance[j] < 0)
        passed, blocked = hit
        veto |= missing[:, t] * ERROR_DENOMINATOR > 2 * n
        if u >= 4:
            veto |= 5 * abs(u * baseline[:, mid - 1] - mid * baseline[:, t]) >= n * mid * (u - mid)
        failed = errors[:, t, None] * ERROR_DENOMINATOR > 2 * n * u
        stop = active & (failed | passed | blocked)
        label = np.where(
            failed,
            ERROR,
            np.where(blocked, np.where(passed, INC, BLOCK), np.where(veto[:, None], INC, PASS)),
        )
        result[stop] = 5 * u + label[stop]
        active &= ~stop & (caps > u)
        if not active.any():
            break
    for i, j in np.argwhere(edge):
        rows = [
            [
                (
                    None if masks and masks[0][i, t, r] else int(old[i, t, r]),
                    None if masks and masks[1][i, t, r] else int(new[i, t, r]),
                )
                for r in range(n)
            ]
            for t in range(int(j) + 9)
        ]
        result[i, j] = reference(n, m, int(j) + 9, rows)
    return result
