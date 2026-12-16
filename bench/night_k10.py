"""K10 accelerator with the installed gate's six-decimal interval semantics.

Keep older studies' hashed implementations intact. Delegate ties, rare events
and zero-predicted-variance arms to the actual agentstats 0.14.0 package.
"""

from __future__ import annotations

from functools import cache
from importlib import import_module
from typing import Any

from bench.centered_worlds import Result
from bench.sparse_arrays import Design
from bench.tuned.competitor import Gate
from bench.tuned.fast_validator import reference


@cache
def _constants() -> tuple[Any, Any, float, float]:
    stats = import_module("scipy.stats")
    return (
        import_module("numpy"),
        stats,
        float(stats.norm.ppf(0.975)),
        float(stats.chi2.isf(0.05, 9)),
    )


def _arm(x: Any, np: Any, critical: float) -> tuple[Any, Any, Any, Any, Any]:
    if x.dtype.kind not in "biu" or x.min() < 0 or x.max() > 1:
        raise ValueError("incomplete binary arm")
    tasks = x.sum(axis=1, dtype=np.int32)
    runs = x.sum(axis=2, dtype=np.int64)
    total = runs.sum(axis=1)
    observed = 10 * (runs * runs).sum(axis=1) - total**2
    predicted = (tasks * (10 - tasks)).sum(axis=1)
    gap = 9 * observed - critical * predicted
    # At zero predicted variance, the package can detect a shock due to
    # rounding of constant run rates. Its own Welch implementation decides.
    delegate = (predicted == 0) | (np.abs(gap) <= 1e-10 * predicted)
    return tasks, total, observed, gap > 0, delegate


def score(d: Design, old: Any, new: Any, gate: Gate, *, full: bool = False) -> Result:
    np, stats, normal, critical = _constants()
    a, b = old[:, :10], new[:, :10]
    if (
        d.tasks not in (100, 200)
        or d.points not in (2, 3)
        or not len(a)
        or a.shape != b.shape
        or a.shape != (len(a), 10, d.tasks)
    ):
        raise ValueError("expected two complete K10 arms")
    ca, ta, va, hit_a, near_a = _arm(a, np, critical)
    cb, tb, vb, hit_b, near_b = _arm(b, np, critical)
    units = 10 * d.tasks
    distance = tb - ta + int(d.margin * units)
    pooled = ca + cb
    half = normal * np.sqrt((pooled * (20 - pooled)).sum(axis=1) / 19)
    shock = hit_a | hit_b
    if np.any(shock):
        x, y = va[shock], vb[shock]
        df = 9 * (x + y) ** 2 / (x**2 + y**2)
        half[shock] = stats.t.ppf(0.975, df) * np.sqrt((x + y) / 9)

    verdict = np.where(distance >= half, 1, np.where(distance < -half, -1, 0)).astype(np.int8)
    # The package compares the *serialized* endpoints to the margin. The
    # two inequalities differ at equality. Delegate the entire half-unit
    # rounding band plus a floating-point guard, including Welch intervals.
    close = np.abs(np.abs(distance) - half) <= (0.5e-6 + 1e-10) * units
    rare = np.minimum(ta + tb, 2 * units - ta - tb) < 10
    for i in np.flatnonzero(close | rare | near_a | near_b):
        verdict[i] = reference(gate, a[i], b[i], d.margin)
    if reference(gate, a[0], b[0], d.margin, full=full) != verdict[0]:
        raise ValueError(f"agentstats disagreement at {d.name}, K=10, draw 0")
    return Result(verdict, np.full(len(a), 20, dtype=np.int16))
