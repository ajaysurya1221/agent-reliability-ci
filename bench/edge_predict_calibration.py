"""Retain common development paths while adjusting two stopping intercepts.

A forecast with few certain flips, a high residual variance and a leading
PASS side can indicate either an intermittent or an unchanged alternative.
Early continuation helps both. Later checks can recover that cost. All
three stages below are tuning data, including the final calibration.
"""

from __future__ import annotations

from importlib import import_module
from itertools import product
from typing import Any, NamedTuple

from bench.edge_predict import bucket
from bench.night_stake import LOOKS
from bench.night_stake_train import Trace


class Paths(NamedTuple):
    scores: Any
    affected: Any
    times: Any
    correct: Any
    reference: Any
    sizes: Any


def compress(tr: Trace, k10: Any, dots: Any) -> Paths:
    np = import_module("numpy")
    affected = np.array([((bucket(z) & 13) == 4) for z in tr.inputs])
    return Paths(dots, affected, tr.times, tr.correct, k10, tr.bank.sizes)


def outcomes(p: Paths, change: tuple[int, ...]) -> tuple[Any, Any]:
    np = import_module("numpy")
    t = p.times.copy()
    for v, x, b, a in zip(LOOKS, p.scores, p.affected, change, strict=True):
        t = np.minimum(t, np.where(x + 16 * b * a < 0, v, 20))
    idx = np.repeat(np.arange(len(p.sizes)), p.sizes)
    a = np.bincount(idx, p.correct & (p.times == t)) / p.sizes
    c = 1 + 2 * np.bincount(idx, t) / p.sizes
    return a, c


def focus(p: Paths) -> Paths:
    # oa-tool identical, fixed swaps, diffuse loss, swaps at 50 and 75%.
    # Then oa-tool-from201 identical, fixed swaps and diffuse loss.
    np = import_module("numpy")
    ids = np.asarray([0, 1, 2, 6, 7, 24, 25, 26])
    ix = np.flatnonzero(np.isin(np.repeat(np.arange(len(p.sizes)), p.sizes), ids))
    return Paths(
        p.scores[:, ix],
        p.affected[:, ix],
        p.times[ix],
        p.correct[ix],
        p.reference[ids],
        p.sizes[ids],
    )


def choose(stages: list[Paths]) -> tuple[int, ...]:
    """Local sensitivity sweep after the manually chosen 16-bin rule."""
    np = import_module("numpy")
    if len(stages) != 3:
        raise ValueError("three development stages required")
    samples = [focus(p) for p in stages]
    candidates: list[tuple[float, tuple[int, ...]]] = []
    for first, second, damping in product(
        (10, 11, 12, 13, 14, 15, 16, 18), range(-3, 4), range(3, 9)
    ):
        adjustment = (first, second - damping, -damping, -damping, 0, 0)
        diffs = []
        peak = 0.0
        for s in samples:
            rate, cost = outcomes(s, adjustment)
            peak = max(peak, float(cost.max()))
            diffs.append((rate - s.reference)[[5, 7, 3, 0]])
        values = np.array(diffs)
        pooled = np.average(values, axis=0, weights=[0.2, 0.3, 0.5])
        merit = float(pooled.min() + 0.8 * values.min() - 0.12 * max(0, peak - 19.475))
        candidates.append((merit, adjustment))
    for _, change in sorted(candidates, reverse=True, key=lambda x: x[0]):
        if all(outcomes(p, change)[1].max() <= 19.53 for p in stages):
            return change
    raise ValueError("no eligible calibration")


def audit(paths: Paths, change: tuple[int, ...]) -> dict[str, Any]:
    np = import_module("numpy")
    rates, cost = outcomes(paths, change)
    rows = np.flatnonzero(paths.reference > 0)
    if len(rows) != 40:
        raise ValueError("historical cell order has changed")
    delta = rates[rows] - paths.reference[rows]
    return dict(
        trajectories=int(paths.sizes.sum()),
        historical=float(rates[rows].mean()),
        k10=float(paths.reference[rows].mean()),
        peak=float(cost.max()),
        wins=int((delta > 0).sum()),
        ties=int((delta == 0).sum()),
        behind=int((delta < 0).sum()),
        worst_difference=float(delta.min()),
        worst_index=int(rows[delta.argmin()]),
        historical_means=cost[rows].tolist(),
        historical_differences=delta.tolist(),
    )
