"""Offline released check-change v2 comparator on paired 20-round paths.

Only main evidence in pair mode is used. Each launch ceiling truncates the
same registered plan. The matched arm changes only the two thresholds.
"""

from __future__ import annotations

from fractions import Fraction
from functools import cache
from importlib import import_module
from typing import Any

from arci.change_rule import Design, FactorGrid, multiplier
from arci.suite_stats import default_max_errored_pairs
from bench.ledger_policy import BLOCK, ERROR, INC, PASS


@cache
def _powers(num: int, den: int, limit: int) -> tuple[Any, Any]:
    """Enclose (num/den)^k by [a,a+1) * 2^(e-19) for 2^19 <= a < 2^20."""
    np = import_module("numpy")
    mantissas = np.empty(limit + 1, np.int64)
    exponents = np.empty(limit + 1, np.int64)
    u = v = 1
    for k in range(limit + 1):
        e = u.bit_length() - v.bit_length()
        if (u << max(-e, 0)) < (v << max(e, 0)):
            e -= 1
        mantissas[k] = (u << max(19 - e, 0)) // (v << max(e - 19, 0))
        exponents[k] = e
        u *= num
        v *= den
    mantissas.setflags(write=False)
    exponents.setflags(write=False)
    return mantissas, exponents


def _cross(grid: FactorGrid, threshold: int, n: int, down: Any, ties: Any, up: Any) -> Any:
    """Gate a mixture of two whole products, resolving every uncertain bit exactly."""
    np = import_module("numpy")
    if not 0 < threshold <= 128:
        raise ValueError("threshold outside integer fast path")
    lower = np.zeros(down.shape, np.int64)
    upper = np.zeros_like(lower)
    for a, s in zip(grid.intercepts, grid.slopes, strict=True):
        x, xe = _powers(a - s, grid.base, 20 * n)
        y, ye = _powers(a, grid.base, 20 * n)
        z, ze = _powers(a + s, grid.base, 20 * n)
        # Products fit in 60 bits. Convert each into units of 2^-49.
        # If the exponent sum exceeds 8, the lower bound already reaches
        # 256 even with shift zero, enough to pass the largest comparison.
        shift = np.clip(8 - xe[down] - ye[ties] - ze[up], 0, 62)
        u, v, w = x[down], y[ties], z[up]
        lower += (u * v * w) >> shift
        upper += ((u + 1) * (v + 1) * (w + 1)) >> shift
    goal = (2 * threshold) << 49
    crossed = lower >= goal
    # Each right shift loses less than one unit. The true sum is strictly
    # less than upper+2 wherever the lower sum has not already crossed.
    for i, t in np.argwhere(~crossed & (upper + 2 > goal)):
        counts = ((-1, int(down[i, t])), (0, int(ties[i, t])), (1, int(up[i, t])))
        x0, y0, base = multiplier(grid, counts)
        crossed[i, t] = x0 + y0 >= 2 * threshold * base
    return crossed


def pack(
    n: int,
    m: int,
    old: Any,
    new: Any,
    masks: tuple[Any, Any] | None = None,
    *,
    matched: bool = False,
) -> Any:
    """Return uint8 [campaign, deadline 9..20] values 5*stopped_round + code."""
    np = import_module("numpy")
    if (
        type(n) is not int
        or type(m) is not int
        or n not in (100, 200)
        or m not in (2, 3)
        or type(matched) is not bool
    ):
        raise ValueError("unsupported comparator design")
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

    def counts(a: Any) -> Any:
        return a.sum(2, dtype=np.int32).cumsum(1, dtype=np.int32)

    # One errored pair counts once even if both arms are missing. Native
    # v2 overrides any known arm of that pair for directional evidence.
    if masks is None:
        errors = np.zeros(old.shape[:2], np.int32)
        losses, gains = counts(old & ~new), counts(~old & new)
    else:
        missing = masks[0] | masks[1]
        errors = counts(missing)
        losses, gains = counts(old & ~new & ~missing), counts(~old & new & ~missing)
    ties = n * np.arange(1, 21, dtype=np.int32) - losses - gains - errors
    p, b, *_ = Design(n, Fraction(m, 100), "none").grids
    pt, bt = (72, 50) if matched and n == 200 else (p.threshold, b.threshold)
    passed = _cross(p, pt, n, losses + errors, ties, gains)
    blocked = _cross(b, bt, n, losses, ties, gains + errors)
    failed = errors > default_max_errored_pairs(n, 20)
    verdict = np.where(failed, ERROR, np.where(blocked, BLOCK, np.where(passed, PASS, INC)))
    # A cap never censors a decision made at its own last complete pair.
    first = np.where(verdict != INC, np.arange(1, 21), 20).min(axis=1)
    stop = np.minimum(first[:, None], np.arange(9, 21))
    return (5 * stop + np.take_along_axis(verdict, stop - 1, axis=1)).astype(np.uint8)
