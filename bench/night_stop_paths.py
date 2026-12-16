"""Complete-path development engine. The shipped source of truth is the integer scorer."""

from __future__ import annotations

from importlib import import_module
from math import log
from typing import Any, NamedTuple

from arci import sparse
from arci.schema import Verdict
from bench.centered_worlds import Result
from bench.night_stop_model import (
    BINS,
    FEATURES,
    HORIZON,
    LOOKS,
    WIDTH,
    Controller,
    Profile,
    State,
    Tree,
    features,
    table,
)
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET, increments
from bench.v21 import REGIMES, STEPS


class Path(NamedTuple):
    features: Any
    verdict: Any
    launches: Any
    edge: Any


class Capture(NamedTuple):
    counts: Any
    buckets: Any
    monitors: Any


def full(d: Design, old: Any, new: Any, profile: Profile, capture: Capture | None = None) -> Path:
    np = import_module("numpy")
    n, m = d.tasks, d.points
    size = len(old)
    if (
        not size
        or old.dtype.kind != "b"
        or new.dtype.kind != "b"
        or old.shape != new.shape
        or old.shape != (size, HORIZON, n)
    ):
        raise ValueError("expected complete boolean arrays")
    bank = np.frombuffer(table(n, m, profile).data, dtype=np.uint8).reshape(
        HORIZON, 2, REGIMES, WIDTH
    )
    distances = np.array([np.full(size, TARGET - log(a / b) * SCALE) for a, b in sparse.INITIAL[n]])
    status = np.zeros(size, np.int8)
    spent = np.full(size, 2 * HORIZON + 1, np.int16)
    edge = np.zeros(size, bool)
    active = np.ones(size, bool)
    loss = np.zeros(size, np.int32)
    gain = loss.copy()
    history = np.zeros((size, n), np.int16)
    oldpass = history.copy()
    newpass = history.copy()
    stats = np.zeros((len(LOOKS), len(FEATURES), size), np.int16)
    baseline = np.cumsum(old.sum(2, dtype=np.int32), axis=1)
    veto = np.zeros(size, bool)
    for t in range(HORIZON):
        index = np.ceil(distances).clip(0, BINS).astype(np.int32)
        plus, minus = (
            profile.denominator * history > profile.numerator * t,
            -profile.denominator * history > profile.numerator * t,
        )
        pos = plus.sum(1, dtype=np.int32)
        neg = minus.sum(1, dtype=np.int32)
        match = neg + pos
        mass = (np.abs(history) * (plus | minus)).sum(1, dtype=np.int32)
        if t in LOOKS:
            before = (oldpass * (t - oldpass)).sum(1, dtype=np.int32)
            after = (newpass * (t - newpass)).sum(1, dtype=np.int32)
            lost_passes = (oldpass == t).sum(1) - (newpass == t).sum(1)
            lost_fails = (oldpass == 0).sum(1) - (newpass == 0).sum(1)
            minimum = t - max(1, t // 5)
            rare = ((oldpass == t) & (newpass >= minimum)).sum(1) - (
                (newpass == t) & (oldpass >= minimum)
            ).sum(1)
            stats[LOOKS.index(t)] = features(
                n,
                m,
                t,
                index[0],
                index[1],
                loss,
                gain,
                pos,
                neg,
                (history == t).sum(1),
                (history == -t).sum(1),
                mass,
                (history * history).sum(1),
                before + after,
                after - before,
                lost_passes + lost_fails,
                lost_passes - lost_fails,
                rare,
            )
        persistent = 10000 * match >= profile.threshold * m * n
        kind = persistent * (1 + (100 * (neg - pos) < m * n))
        low = old[:, t] & ~new[:, t]
        high = new[:, t] & ~old[:, t]
        measured = np.stack(
            [
                low.sum(1),
                high.sum(1),
                pos,
                neg,
                (plus & low).sum(1),
                (plus & high).sum(1),
                (minus & low).sum(1),
                (minus & high).sum(1),
            ]
        ).astype(np.int32)
        if capture is not None:
            capture.counts[t] = measured
        for i in (0, 1):
            if t:
                noise = np.where(
                    persistent & (t >= 2), loss + gain - mass, 2 * gain if i else loss + gain
                )
                band = 200 * noise // (n * t)
                k = np.where(
                    (t >= 2) & (band >= 7) & (band < 11),
                    9 + STEPS * kind + band - 7,
                    3 * kind + (400 * noise >= 5 * n * t) + (band >= 7),
                )
            else:
                k = 2
            if capture is not None:
                capture.buckets[t, i] = k
            actions = bank[t, i, k, index[i]]
            distances[i] -= increments(n, m, 1 - 2 * i, measured, actions, t == 1)
            edge |= (
                active
                & (distances[i] <= BINS + EPS)
                & (distances[i] >= -EPS)
                & (abs(distances[i] - np.rint(distances[i])) < EPS)
            )
        loss += measured[0]
        gain += measured[1]
        oldpass += old[:, t]
        newpass += new[:, t]
        history = newpass - oldpass
        r = t + 1
        if r >= 4:
            half = r // 2
            veto |= 5 * abs(r * baseline[:, half - 1] - half * baseline[:, t]) >= n * half * (
                r - half
            )
        if capture is not None:
            capture.monitors[t] = veto
        p, b = distances <= 0
        status[active & p & ~b & ~veto] = 1
        status[active & b & ~p] = -1
        spent[active & (p | b)] = 2 * r + 1
        active &= ~(p | b)
        if capture is None and not active.any():
            break
    return Path(stats, status, spent, edge)


def continue_mask(tree: Tree, stats: Any) -> Any:
    np = import_module("numpy")

    def keep(i: int) -> Any:
        if i < 0:
            return i == -1
        node = tree[i]
        return np.where(stats[node.feature] <= node.threshold, keep(node.left), keep(node.right))

    return keep(0)


def prune(path: Path, trees: tuple[Tree, ...]) -> Result:
    np = import_module("numpy")
    cost = path.launches.copy()
    for i, t in enumerate(LOOKS):
        live = continue_mask(trees[i], path.features[i])
        cost[~live & (cost > 2 * t + 1)] = 2 * t + 1
    return Result(np.where(cost == path.launches, path.verdict, 0), cost)


def score_with(d: Design, old: Any, new: Any, p: Controller, checks: int = 8) -> tuple[Result, int]:
    np = import_module("numpy")
    if (d.tasks, d.points) != p.design or checks < 0:
        raise ValueError("design or audit size mismatch")
    path = full(d, old, new, p.spec)
    result = prune(path, p.trees)
    audit = path.edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for j in np.flatnonzero(audit):
        state = State(p)
        for a, b in zip(old[j], new[j], strict=True):
            state.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
            if (
                state.round in LOOKS
                and state.verdict == Verdict.INCONCLUSIVE
                and not path.edge[j]
                and state.stat() != tuple(path.features[LOOKS.index(state.round), :, j])
            ):
                raise ArithmeticError("prefix feature mismatch")
            if state.held or state.verdict != Verdict.INCONCLUSIVE:
                break
        v = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[state.verdict]
        pair = v, 1 + 2 * state.round
        if not path.edge[j] and (result.verdict[j], result.launches[j]) != pair:
            raise ArithmeticError(f"exact disagreement for {d.name}, path {j}")
        result.verdict[j], result.launches[j] = pair
    return result, int(audit.sum())
