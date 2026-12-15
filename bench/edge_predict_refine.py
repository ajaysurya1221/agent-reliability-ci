"""Offline, bounded coordinate adjustments to the stopping intercepts."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bench.edge_predict import bucket
from bench.night_stake import LOOKS
from bench.night_stake_train import Trace


def bins(x: Any, mode: int) -> Any:
    k = x[3] + 12
    v = x[11] + x[12] + 8
    loss = x[33]
    gain = x[34]
    static = x[30]
    if mode == 0:
        branch = (static >= 9) * 2 + (abs(loss) + abs(gain) >= 10)
        return 4 * ((k >= 7) * 1 + (k >= 11) + (k >= 15) + (k >= 19)) + branch
    if mode == 1:
        branch = (static >= 9) * 2 + (abs(loss - gain) >= 12)
        return 4 * ((v >= 5) * 1 + (v >= 9) + (v >= 12) + (v >= 15)) + branch
    if mode == 2:
        branch = (static >= 9) * 2 + (abs(loss - gain) >= 10)
        return 4 * ((v >= 7) * 1 + (v >= 11) + (v >= 14) + (v >= 17)) + branch
    if mode == 3:
        branch = (static >= 9) * 2 + (abs(loss - gain) >= 10)
        return 4 * ((k >= 6) * 1 + (k >= 10) + (k >= 14) + (k >= 18)) + branch
    if mode == 4:
        return bucket(x)
    raise ValueError()


def refine(
    tr: Trace,
    k: Any,
    dots: Any,
    mode: int,
    penalty: float = 0.000005,
    limit: float = 19.0,
    target: float = 0.02,
    cycles: int = 3,
) -> tuple[Any, Any]:
    """Tune an intercept per look and coarse instability band.

    With all other bands fixed, changing this intercept can move a path
    from retirement to continuation at most once. Sum costs and correct
    decisions at those thresholds per cell using integer histograms.
    """
    np = import_module("numpy")
    rng = np.random.default_rng(79)
    ix = np.array([bins(x, mode) for x in tr.inputs])
    adj = np.zeros((len(LOOKS), 20), np.int32)
    b = tr.bank
    weights = np.array(
        [0.09 if j.target and j.stage == "synthetic" else 1.0 if j.target else 0.0 for j in b.cases]
    )
    weights /= weights.sum()
    goals = np.where(k > 0, np.minimum(0.9998, k + target), 0)
    tt = np.array(LOOKS)[:, None]
    radius = 24
    options = np.arange(-radius, radius + 1)
    width = len(options) + 1
    tune = dots.copy()
    for cycle in range(cycles):
        mu = (0.001, 0.006, 0.014, 0.03)[min(cycle, 3)]
        for i in rng.permutation(len(LOOKS)):
            t = LOOKS[i]
            tune[i] = 1
            stop = np.minimum(tr.times, np.where(tune < 0, tt, 20).min(0))
            eligible = stop > t
            yes = tr.correct & (stop == tr.times)
            origin = b.origin[eligible]
            value = (stop - t)[eligible]
            good = yes[eligible]
            labels = ix[i, eligible]
            x = dots[i, eligible]
            threshold = -(x // 16)
            keep = threshold <= adj[i, labels]
            cost0 = np.bincount(b.origin, np.minimum(stop, t)) + np.bincount(
                origin, value * keep, minlength=len(k)
            )
            power0 = np.bincount(b.origin, yes & ~eligible) + np.bincount(
                origin, good * keep, minlength=len(k)
            )
            for j in rng.permutation(20):
                idx = labels == j
                if idx.sum() < 15:
                    continue
                q = origin[idx] * width + (threshold[idx] + radius).clip(0, width - 1)

                def increments(y: Any, q: Any = q, idx: Any = idx, i: int = i, j: int = j) -> Any:
                    mass = (
                        np.bincount(q, weights=y[idx], minlength=width * len(k))
                        .reshape(-1, width)[:, :-1]
                        .cumsum(1)
                    )
                    return mass - mass[:, [radius + adj[i, j]]]

                dc, dp = increments(value), increments(good)
                costs = 1 + 2 * (cost0[:, None] + dc) / b.sizes[:, None]
                acc = (power0[:, None] + dp) / b.sizes[:, None]
                lack = np.maximum(0, goals[:, None] - acc)
                capped = np.minimum(lack, 0.025)
                excess = np.maximum(0, costs - limit)
                objective = weights @ acc - 3 * (capped * (lack - 0.5 * capped)).sum(0)
                objective -= mu * (np.square(excess).sum(0) + excess.max(0))
                objective -= penalty * (abs(options) + 0.05 * options**2)
                choice = int(objective.argmax())
                cost0 += dc[:, choice]
                power0 += dp[:, choice]
                adj[i, j] = choice - radius
            tune[i] = dots[i] + 16 * adj[i, ix[i]]
    return adj, tune


def linear(tr: Trace, w: Any) -> Any:
    np = import_module("numpy")
    return np.einsum("ijk,ij->ik", tr.inputs, np.array(w, dtype=np.int32))


def adjust(tr: Trace, dots: Any, mode: int, adj: Any) -> Any:
    np = import_module("numpy")
    return dots + 16 * np.array([v[bins(x, mode)] for v, x in zip(adj, tr.inputs, strict=True)])
