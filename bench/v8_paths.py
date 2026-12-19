"""Complete-label fast path. The production implementation uses integer products."""

from __future__ import annotations

from importlib import import_module
from math import log
from typing import Any, NamedTuple

from arci import centered_v2 as kernel
from arci.change_tuned import TunedState, build_rule
from arci.schema import Verdict
from arci.sparse import INITIAL
from bench.centered_worlds import Result
from bench.sparse_arrays import Design

SCALE = 32 / log(2)
TARGET = log(40) * SCALE
EPS = 1e-7


class Frames(NamedTuple):
    # At t only the last element, the observed transition, uses round t+1.
    buckets: Any
    gaps: Any
    monitor: Any
    counts: Any


def frames(d: Design, old: Any, new: Any, *, split: bool = False) -> Frames:
    np = import_module("numpy")
    n, m = d.tasks, d.points
    reps = len(old)
    if old.shape != (reps, 20, n) or old.shape != new.shape:
        raise ValueError("invalid complete panel")
    totals = np.zeros((2, reps), np.int32)
    buckets = np.zeros((20, 2, reps), np.int8)
    gaps = np.zeros((20, reps), np.int32)
    monitor = np.zeros((20, reps), bool)
    counts = np.empty((20, 8, reps), np.int32)
    past = np.zeros((reps, n), bool)
    other = past.copy()
    successes = np.cumsum(old.sum(2, dtype=np.int32), axis=1)
    for t in range(20):
        r = t + 1
        pos = past.sum(1, dtype=np.int32)
        neg = other.sum(1, dtype=np.int32)
        if t:
            matched = pos + neg
            active = 100 * matched >= 2 * m * n
            offset = active * (3 + 3 * (400 * pos >= 2 * m * n))
            for i in (0, 1):
                noise = np.where(
                    active & (t >= 2),
                    totals[0] + totals[1] - matched * t,
                    2 * totals[1] if i else totals[0] + totals[1],
                )
                buckets[t, i] = offset + (400 * noise >= 5 * n * t) + (200 * noise >= 7 * n * t)
                if split and t >= 2:
                    middle = (200 * noise >= 7 * n * t) & (200 * noise < 11 * n * t)
                    buckets[t, i, middle] = 9 + offset[middle] // 3
            gap = abs(100 * (totals[0] - totals[1]) - m * n * t)
            gaps[t] = gap
        else:
            buckets[t] = 2
        if r >= 4:
            left = r // 2
            monitor[t] = monitor[t - 1] | (
                5 * abs(r * successes[:, left - 1] - left * successes[:, t])
                >= n * left * (r - left)
            )
        low = old[:, t] & ~new[:, t]
        high = new[:, t] & ~old[:, t]
        lcount = low.sum(1, dtype=np.int32)
        gcount = high.sum(1, dtype=np.int32)
        counts[t] = [
            lcount,
            gcount,
            pos,
            neg,
            (past & low).sum(1),
            (past & high).sum(1),
            (other & low).sum(1),
            (other & high).sum(1),
        ]
        totals[0] += lcount
        totals[1] += gcount
        past = past & high if t else high
        other = other & low if t else low
    return Frames(buckets, gaps, monitor, counts)


def increments(n: int, points: int, sign: int, counts: Any, action: Any, first: Any) -> Any:
    """Distance units gained for the three distinct projected forecasts."""
    np = import_module("numpy")
    loss, gain, pos, neg, pl, pg, nl, ng = counts
    if sign < 0:
        pos, neg, pl, pg, nl, ng = neg, pos, nl, ng, pl, pg
    a = np.where(action > 0, 1 + (action - 1) % 32, 0)
    base = 1 - sign * points / 100
    ceiling = base * (32 / np.maximum(a, 1) - 1)
    amplitude = np.where(action > 64, 1.0, np.where(action > 32, np.where(first, 1 / 3, 0.75), 0.0))
    center = amplitude * (neg - pos) / n
    mid = np.minimum(
        ceiling,
        np.where(
            center + amplitude > ceiling,
            (amplitude * neg - ceiling * pos) / np.maximum(n - pos, 1),
            center,
        ),
    )
    plus = np.minimum(ceiling, center + amplitude)
    minus = -(pos * plus + (n - pos - neg) * mid) / np.maximum(neg, 1)
    # If no small group exists its multiplier is irrelevant. Roundoff can
    # move the unobserved value outside the support, so set it to zero.
    minus = np.where(neg, minus, 0.0)
    q = a / (64 * base)

    def term(size: Any, lo: Any, hi: Any, x: Any) -> Any:
        z = q * (sign * points / 100 - x)
        return (
            lo * np.log1p(z - sign * q)
            + hi * np.log1p(z + sign * q)
            + (size - lo - hi) * np.log1p(z)
        )

    return SCALE * (
        term(pos, pl, pg, plus)
        + term(neg, nl, ng, minus)
        + term(n - pos - neg, loss - pl - nl, gain - pg - ng, mid)
    )


def run(d: Design, data: Frames, table: Any, band: int, lookup: Any = None) -> tuple[Result, Any]:
    np = import_module("numpy")
    size = data.gaps.shape[1]
    distances = np.array([np.full(size, TARGET - log(a / b) * SCALE) for a, b in INITIAL[d.tasks]])
    prior = np.ones((2, size), bool)
    verdict = np.zeros(size, np.int8)
    launches = np.ones(size, np.int16)
    uncertain = np.zeros(size, bool)
    active = np.ones(size, bool)
    for t, row in enumerate(table):
        index = np.ceil(distances).clip(0, 320).astype(np.int32)
        actions = np.stack([row[i, data.buckets[t, i], index[i]] for i in (0, 1)]) * prior
        prior = actions > 0
        if t >= 6 and band:
            den, num = (4, 1) if t >= 8 else (20, 3)
            active &= 100 * den * data.gaps[t] > band * num * d.points * d.tasks * t
        active &= prior.any(0)
        active &= (prior[0] | (index[1] < 320)) & (prior[1] | (index[0] < 320))
        if not active.any():
            break
        launches += 2 * active
        for i in (0, 1):
            if lookup is not None:
                delta = lookup[i][data.counts[t], actions[i]]
            else:
                delta = increments(d.tasks, d.points, 1 - 2 * i, data.counts[t], actions[i], t == 1)
            distances[i] -= delta
            uncertain |= (
                active
                & (distances[i] <= 320 + EPS)
                & (distances[i] >= -EPS)
                & (abs(distances[i] - np.rint(distances[i])) < EPS)
            )
        p, b = distances <= 0
        verdict[active & p & ~b & ~data.monitor[t]] = 1
        verdict[active & b & ~p] = -1
        active &= ~(p | b)
    return Result(verdict, launches), uncertain


def exact(d: Design, old: Any, new: Any) -> tuple[int, int]:
    rule = build_rule(
        "v8-audit",
        [f"t{i:03d}" for i in range(d.tasks)],
        20,
        margin=str(d.margin),
        centered_v2=True,
    )
    state = TunedState(rule)
    for a, b in zip(old, new, strict=True):
        state.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
        if state.held or state.verdict != Verdict.INCONCLUSIVE:
            break
    return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
        state.verdict
    ], 1 + 2 * state.round


def score(d: Design, old: Any, new: Any, policy: dict[str, Any]) -> Result:
    np = import_module("numpy")
    reg = kernel.tables(d.tasks, d.points)
    if reg.digest != policy["digest"] or reg.limit != policy["limit"] or reg.band != policy["band"]:
        raise ValueError("v8 simulation and runtime disagree about registration")
    tables = np.frombuffer(reg.data, dtype=np.uint8).reshape(reg.limit, 2, kernel.REGIMES, 321)
    if tables.max() > 96:
        raise ValueError("unsupported forecast in vectorized evaluator")
    result, edge = run(d, frames(d, old, new, split=True), tables, reg.band)
    for i in np.flatnonzero(edge):
        result.verdict[i], result.launches[i] = exact(d, old[i], new[i])
    return result
