"""Calibrate monotone continuation values under per-cell launch constraints."""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from bench.night_stop_model import BINS, LOOKS, Tree
from bench.night_stop_train import Batch
from bench.night_stop_value import Slice, ValueSpec, design, extract, fit


class Tune(NamedTuple):
    price: float = 0.018
    synthetic: float = 0.026
    budget: float = 19.0
    stress_budget: float = 18.3
    steps: int = 33
    dual_step: float = 0.035
    grow: int = 18


def thresholds(d: Slice, trees: tuple[Tree, ...]) -> Any:
    np = import_module("numpy")
    return np.asarray([[t.threshold for t in row[-d.rows :]] for row in trees], dtype=np.int32)


def charge(b: Batch, d: Slice, limits: Any, *, exclude: int = -1) -> Any:
    np = import_module("numpy")
    cost = b.path.launches.copy()
    for j, t in enumerate(LOOKS):
        if j != exclude:
            retire = b.path.features[j, 2] > limits[j, d.group[j]]
            cost[retire] = np.minimum(cost[retire], 1 + 2 * t)
    return cost


def weight(b: Batch) -> Any:
    np = import_module("numpy")
    # Reward correct calls on four endpoints, guard unchanged transfer.
    return (
        np.array(
            [
                (
                    0.10
                    if j.stage in ("synthetic", "intermediate", "stress")
                    else 1.8
                    if j.stage == "primary" or j.shape == "identical"
                    else 0.70
                    if j.stage == "challenge"
                    else 0.50
                )
                for j in b.cells
            ]
        )
        / b.sizes
    )


def tighten(b: Batch, d: Slice, limits: Any, target: Any, *, accelerate: bool = False) -> int:
    np = import_module("numpy")
    credit = weight(b)[b.group]
    cost = charge(b, d, limits)
    reward = (b.path.verdict == b.truth) & (b.path.launches == cost)
    distance = b.path.features[:, 2]

    def gains(keys: Any, value: Any) -> Any:
        totals = np.bincount(keys, weights=value, minlength=d.total).reshape(d.rows, -1)
        return totals[:, ::-1].cumsum(1)[:, ::-1]

    for iteration in range(1200):
        shortage = np.maximum(0, np.add.reduceat(cost, b.starts) / b.sizes - target)
        gap = float(shortage.max())
        if gap < 1.0e-7:
            return iteration
        amount = (shortage / gap) / b.sizes
        # Reduce over-budget cell means with as little lost power as possible.
        demand = amount[b.group]
        best = 0.0
        selected = None
        moves: list[tuple[float, int, int, int, int, float]] = []
        for j, t in enumerate(LOOKS):
            now = 1 + 2 * t
            added = np.maximum(cost - now, 0)
            at = d.keys[j]
            saved = gains(at, demand * added)
            penalty = gains(at, credit * (reward & (added > 0)))
            total = gains(at, credit * added)
            delta = limits[j, :, None] - np.arange(BINS + 1) + 1
            valid = (delta > 0) & (delta <= 70)
            score = np.minimum(saved, 2 * gap) / (
                penalty + 0.002 * total + 0.0005 + 0.000004 * delta**2
            )
            score[~valid] = 0
            if accelerate:
                choices = score.argmax(1)
                priorities = score[np.arange(len(choices)), choices]
                for a in np.flatnonzero(priorities > 0):
                    cutoff = choices[a]
                    moves.append(
                        (float(priorities[a]), j, int(a), int(cutoff), now, float(saved[a, cutoff]))
                    )
            g, k = np.unravel_index(score.argmax(), score.shape)
            if score[g, k] > best:
                best = float(score[g, k])
                selected = (j, g, k, now)
        if accelerate and moves:
            # Only batch cuts which retain most of their original benefit
            # after earlier, higher-priority cuts on the same paths.
            slack = shortage.copy()
            for rank, j, g, k, now, predicted in sorted(moves, reverse=True):
                if rank < 0.69 * best:
                    break
                hold = (d.group[j] == g) & (distance[j] >= k) & (cost > now)
                affected = b.group[hold]
                delta = cost[hold] - now
                saving = np.bincount(affected, weights=delta, minlength=len(b.cells)) / b.sizes
                if float(saving @ slack) < 0.75 * predicted * gap:
                    continue
                slack = np.maximum(0, slack - saving)
                limits[j, g] = k - 1
                cost[hold] = now
                reward[hold] = False
            continue
        if selected is None:
            # The next empirical stopping point can be more than 70 bins
            # away in a sparse group. Select the weakest active path.
            cell = int(shortage.argmax())
            indices = np.arange(b.starts[cell], b.starts[cell] + b.sizes[cell])
            indices = indices[cost[indices] > 1 + 2 * LOOKS[0]]
            j = 0
            pick = indices[distance[0, indices].argmax()]
            selected = (j, d.group[0, pick], distance[0, pick], 1 + 2 * LOOKS[0])
        j, g, k, now = selected
        limits[j, g] = int(k) - 1
        hold = (d.group[j] == g) & (distance[j] >= k) & (cost > now)
        cost[hold] = now
        reward[hold] = False
    raise ArithmeticError("infeasible continuation limits")


def expand(b: Batch, d: Slice, limits: Any, target: Any, growth: int) -> None:
    np = import_module("numpy")
    if not growth:
        return
    cost = charge(b, d, limits)
    slack = target * b.sizes - np.add.reduceat(cost, b.starts)
    score = b.path.verdict == b.truth
    for j in reversed(range(len(LOOKS))):
        now = 1 + 2 * LOOKS[j]
        future = charge(b, d, limits, exclude=j)
        distances = b.path.features[j, 2]
        group = d.group[j]
        threshold = limits[j]
        candidates = np.flatnonzero(
            (cost == now) & (future > now) & (distances <= threshold[group] + growth)
        )
        for key in np.unique(group[candidates]):
            idx = candidates[group[candidates] == key]
            if not idx.size:
                continue
            labels = b.group[idx]
            offset = distances[idx] - threshold[key] - 1
            more = future[idx] - now
            bins = labels * growth + offset
            size = len(b.cells) * growth
            gain = score[idx] & (future[idx] == b.path.launches[idx])
            change = np.bincount(bins, weights=more, minlength=size).reshape(-1, growth).cumsum(1)
            possible = (change <= slack[:, None] + 1.0e-6).all(0)
            valid = possible[offset] & gain
            if not valid.any():
                continue
            chosen = int(offset[valid].max())
            threshold[key] += chosen + 1
            slack -= change[:, chosen]
            take = idx[offset <= chosen]
            cost[take] = future[take]


def solve(
    b: Batch, spec: ValueSpec, proposal: Tune, *, market: str = "base"
) -> tuple[tuple[Tree, ...], int]:
    np = import_module("numpy")
    d = design(b, spec)
    synthetic = np.array([j.stage in ("synthetic", "intermediate", "stress") for j in b.cells])
    target = np.where(synthetic, proposal.stress_budget, proposal.budget)
    prices = np.where(synthetic, proposal.synthetic, proposal.price)
    utility = None
    rate: Any = proposal.dual_step
    if market in ("focus", "light", "priority"):
        # Explicit priority for the unchanged guard and primary endpoint.
        # Give every stress constraint its own dual variable without letting
        # a large number of nearby copies swamp the target distribution.
        stress = np.array([j.stage == "stress" for j in b.cells])
        rewards = np.where(synthetic, 0.35, weight(b) * b.sizes)
        if market == "priority":
            main = np.asarray([j.stage == "primary" or j.shape == "identical" for j in b.cells])
            rewards = np.where(main, 3.0, np.where(synthetic, 0.15, rewards))
        utility = rewards[b.group]
        prices = np.where(synthetic, proposal.synthetic * 0.34, proposal.price)
        prices[stress] = 0.001 if market != "focus" else 0.004
        rate = np.where(synthetic, 0.065, 0.045)
    elif market != "base":
        raise ValueError("unknown training weights")
    tail = []
    for i in range(proposal.steps):
        trees = fit(b, d, prices, spec, utility)
        limits = thresholds(d, trees)
        cost = charge(b, d, limits)
        average = np.add.reduceat(cost, b.starts) / b.sizes
        residual = average - target
        prices = np.clip(prices * np.exp(rate * np.maximum(-6.0, residual)), 0.00005, 0.15)
        if i + 5 >= proposal.steps:
            tail.append(limits)
    # Smooth the last few nearby dual iterates, then tighten any remaining
    # overruns and restore slack only where development budgets permit it.
    limits = np.rint(np.mean(tail, 0)).astype(np.int32)
    passes = tighten(b, d, limits, target, accelerate=market != "base")
    expand(b, d, limits, target, proposal.grow)
    if np.any(np.add.reduceat(charge(b, d, limits), b.starts) > target * b.sizes + 1.0e-6):
        raise ArithmeticError("invalid budget repair")
    return tuple(extract(d.tree, row) for row in limits), passes
