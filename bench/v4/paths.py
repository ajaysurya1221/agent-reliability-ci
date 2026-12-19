"""Vectorized working paths with separate outcomes for every affordable deadline."""

from __future__ import annotations

from functools import cache
from importlib import import_module
from math import log2
from typing import Any

from bench import low_paths
from bench.frontier import control
from bench.ledger_policy import BLOCK, INC, PASS
from bench.v4.control import BASE, Variant, decide

EPS = 1e-7


@cache
def _events(n: int, m: int, side: int, extended: bool) -> Any:
    np = import_module("numpy")
    return np.array(
        [(u, v, k) for u, v, k, _ in control.final_menu(n, m, side, extended)], dtype=np.int32
    )


def paths(
    n: int,
    m: int,
    loss: Any,
    gain: Any,
    variant: Variant,
    initial: tuple[Any, Any] | None = None,
    baseline: Any = None,
    deadline: int = 20,
) -> tuple[Any, Any]:
    """Build prefix motions once where possible. Cannot be used on missing outcomes."""
    np = import_module("numpy")
    if type(deadline) is not int or not 9 <= deadline <= 20:
        raise ValueError("unsupported deadline")
    policy = BASE
    size = len(loss)
    first = 0 if initial is None else 2
    if initial is None:
        start = (1, 1) if n == 100 else (5 / 9, 4 / 5)
        distance = np.array([np.full(size, 32 * log2(40 / x)) for x in start])
        edge = np.zeros(size, bool)
    else:
        distance, edge = (x.copy() for x in initial)
        edge |= distance.min(0) <= EPS
    ordinary = np.full((size, 21), INC, np.uint8)
    final = ordinary.copy()
    scores = np.full((size, 21), 10001, np.int32)
    steps = low_paths.increments(n, m)
    active = np.ones(size, bool)
    veto = np.zeros(size, bool)
    loss_count = loss[:, :first].sum(1, dtype=np.int32)
    gain_count = gain[:, :first].sum(1, dtype=np.int32)
    for t in range(first, deadline):
        edge |= active & ((distance < 321) & (abs(distance - np.rint(distance)) < EPS)).any(0)
        bins = np.ceil(distance).clip(0, 320).astype(np.int32)
        if t < 2:
            stakes = tuple(np.full(size, s) for s in control.opening(n, m, policy))
        else:
            a, b, score = decide(
                n, m, t, loss_count, gain_count, bins[0], bins[1], variant, deadline
            )
            stakes = (a, b)
            scores[active, t] = score[active]
        down, up = loss[:, t], gain[:, t]
        ties = n - down - up
        u = t + 1
        if baseline is not None and u >= 4:
            h = u // 2
            veto |= 5 * abs(u * baseline[:, h - 1] - h * baseline[:, t]) >= n * h * (u - h)
        last = []
        for j, stake in enumerate(stakes):
            if u >= 9:
                flag = (1000 * gain_count > policy.noise * n * t).astype(np.int32)
                bet = control.final_table(n, m, j, policy.terminal)[flag, bins[j]]
                step = steps[j, np.maximum(bet, 1)]
                diff = distance[j] - step[:, 0] * down - step[:, 1] * ties - step[:, 2] * up
                edge |= active & (abs(diff) < EPS)
                hit = diff <= 0
                if (bet < 0).any():
                    x, y, k = _events(n, m, j, policy.terminal)[np.maximum(-bet - 1, 0)].T
                    hit = np.where(bet < 0, x * down + y * up <= k, hit)
                last.append(hit)
            inc = steps[j, stake]
            distance[j] -= inc[:, 0] * down + inc[:, 1] * ties + inc[:, 2] * up
        if u >= 9:
            p, b = last
            final[:, u] = np.where(b, np.where(p, INC, BLOCK), np.where(p & ~veto, PASS, INC))
        p, b = distance <= 0
        ordinary[:, u] = np.where(b, np.where(p, INC, BLOCK), np.where(p & ~veto, PASS, INC))
        edge |= active & (abs(distance) < EPS).any(0)
        scores[active & (p | b), u] = -1
        active &= ~(p | b)
        loss_count += down
        gain_count += up
    # Pack only the rounds actually available. No comparison across suffixes.
    idx = np.arange(size)
    # Unused columns remain invalid sentinel zeros until deadlines fills them.
    answer = np.zeros((size, 12), np.uint8)
    for cap in (deadline,):
        ended = np.where(scores < control.prices(policy)[cap], np.arange(21), 20).min(axis=1)
        stop = np.minimum(ended, cap)
        answer[:, cap - 9] = 5 * stop + np.where(stop == cap, final[:, cap], ordinary[idx, stop])
    return answer, edge


def deadlines(
    n: int,
    m: int,
    loss: Any,
    gain: Any,
    variant: Variant,
    initial: tuple[Any, Any] | None = None,
    baseline: Any = None,
) -> tuple[Any, Any]:
    data, edge = paths(n, m, loss, gain, variant, initial, baseline)
    for cap in range(9, 20):
        part, near = paths(n, m, loss, gain, variant, initial, baseline, cap)
        data[:, cap - 9] = part[:, cap - 9]
        edge |= near
    return data, edge
