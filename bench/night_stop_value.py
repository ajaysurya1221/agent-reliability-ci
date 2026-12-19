"""Constrained finite-horizon continuation via monotone action values."""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from bench.night_stop_model import BINS, FEATURES, LOOKS, Node, Tree
from bench.night_stop_train import Batch, stats


class ValueSpec(NamedTuple):
    # Frozen quantile-independent splits. Per-mille variance and persistence.
    coupling: int = 48
    rates: tuple[int, ...] = (30, 50, 70, 100)
    shrink: int = 45
    pool: int = 10
    window: int = 8
    stability: bool = True
    direction: bool = True
    step: float = 0.025
    cost: float = 19.05
    stable_cost: float = 0.005
    flexible_cost: float = 0.02
    shift: str = ""
    thresholds: tuple[int, ...] = (3, 12)
    split_flexible: bool = True


class Slice(NamedTuple):
    tree: Tree
    group: Any
    keys: Any
    weight: Any
    mass: Any
    kernel: Any
    total: int
    rows: int


def strata(m: int, spec: ValueSpec) -> tuple[Tree, int]:
    """Tier volatility reduction, imperfect recurrence and residual variance."""
    nodes: list[Node] = []
    leaves = 0

    def split(j: int, k: int, left: Any, right: Any) -> int:
        index = len(nodes)
        nodes.append(Node(0, 0, 0, 0))
        nodes[index] = Node(j, k, left(), right())
        return index

    def leaf() -> int:
        nonlocal leaves
        leaves += 1
        return -leaves

    def rate(i: int = 0) -> int:
        if i >= len(spec.rates):
            return leaf()
        return split(FEATURES.index("paired_volatility"), spec.rates[i], leaf, lambda: rate(i + 1))

    def side() -> int:
        if not spec.direction:
            return rate()
        return split(FEATURES.index("gap"), 0, rate, rate)

    def changed(i: int = 0) -> int:
        if not spec.shift or i == len(spec.thresholds):
            return side()
        return split(
            FEATURES.index(spec.shift), m * spec.thresholds[i], side, lambda: changed(i + 1)
        )

    def flexible() -> int:
        one = changed if spec.split_flexible else side
        if not spec.stability:
            return one()
        return split(FEATURES.index("stable_mass"), m * 10 - 1, one, changed)

    def both() -> int:
        return split(FEATURES.index("persistent_mass"), m * 10 - 1, changed, flexible)

    if spec.coupling:
        split(FEATURES.index("pair_ratio"), spec.coupling, side, both)
    else:
        both()
    return tuple(nodes), leaves


def design(b: Batch, spec: ValueSpec) -> Slice:
    np = import_module("numpy")
    tree, groups = strata(b.cells[0].d.points, spec)
    x = b.path.features
    labels = np.zeros_like(x[:, 0], dtype=np.int32)
    for i, node in enumerate(tree):
        sel = labels == i
        labels[sel] = np.where(x[:, node.feature][sel] <= node.threshold, node.left, node.right)
    labels = -1 - labels
    keys = (BINS + 1) * labels + x[:, 2]
    weight = np.array([1000 / j.reps for j in b.cells])[b.group]
    volume = groups * (BINS + 1)
    mass = []
    for i, t in enumerate(LOOKS):
        alive = b.path.launches > 1 + 2 * t
        n = np.bincount(keys[i], weights=weight * alive, minlength=volume)
        mass.append(n.reshape(groups, -1))
    # Symmetric triangular smoothing on integer distance. Cumulative maximization
    # produces an in-prefix threshold and avoids discontinuous disjoint tails.
    points = np.arange(BINS + 1)
    kernel = np.maximum(0, spec.window + 1 - np.abs(points[:, None] - points[None, :])).astype(
        float
    )
    kernel /= kernel.sum(1, keepdims=True)
    return Slice(tree, labels, keys, weight, np.asarray(mass), kernel, volume, groups)


def extract(tree: Tree, thresholds: Any) -> Tree:
    nodes = list(tree)

    def remap(k: int) -> int:
        if k >= 0:
            return k
        return len(tree) - k - 1

    for i, node in enumerate(tree):
        nodes[i] = Node(node.feature, node.threshold, remap(node.left), remap(node.right))
    for threshold in thresholds:
        nodes.append(Node(2, int(threshold), -1, -2))
    return tuple(nodes)


def fit(b: Batch, d: Slice, price: Any, spec: ValueSpec, utility: Any = None) -> tuple[Tree, ...]:
    np = import_module("numpy")
    known = b.path.verdict == b.truth
    c = b.path.launches.copy()
    penalty = price[b.group]
    rev = []
    for i in reversed(range(len(LOOKS))):
        now = 1 + 2 * LOOKS[i]
        live = b.path.launches > now
        payoff = known & (c == b.path.launches)
        reward = payoff if utility is None else payoff * utility
        value = d.weight * live * (reward - penalty * (c - now))
        advantage = np.bincount(d.keys[i], weights=value, minlength=d.total).reshape(d.rows, -1)
        mass = d.mass[i]
        n = mass.sum(1, keepdims=True)
        p = advantage.sum(0, keepdims=True)
        pooled = p * (spec.shrink / max(float(n.sum()), 1.0))
        # Class-conditional borrowing across adjacent residual variance tiers.
        shape = (d.rows // (len(spec.rates) + 1), len(spec.rates) + 1, BINS + 1)
        pooled_value = advantage.reshape(shape).sum(1, keepdims=True)
        pooled_count = n.reshape(shape[0], shape[1], 1).sum(1, keepdims=True)
        base = pooled_value * (spec.pool / np.maximum(1.0, pooled_count))
        smoothed = (advantage + pooled + np.repeat(base[:, 0], shape[1], axis=0)) @ d.kernel
        cumulative = smoothed.cumsum(1)
        # Boundaries that leave exactly zero reward are ties, resolved by cost.
        thresholds = np.where(cumulative.max(1) > 0, cumulative.argmax(1), -1)
        stay = b.path.features[i, 2] <= thresholds[d.group[i]]
        c[~stay & live] = now
        rev.append(extract(d.tree, thresholds))
    return tuple(reversed(rev))


def methods(b: Batch, conf: ValueSpec, steps: int) -> list[tuple[Tree, ...]]:
    np = import_module("numpy")
    d = design(b, conf)
    prices = np.array(
        [conf.flexible_cost if j.stage == "synthetic" else conf.stable_cost for j in b.cells]
    )
    policies = []
    for _ in range(steps):
        trees = fit(b, d, prices, conf)
        policies.append(trees)
        _, cost = stats(b, trees)
        prices = np.clip(
            prices * np.exp(conf.step * np.maximum(-6.0, cost - conf.cost)), 0.0001, 0.15
        )
    return policies
