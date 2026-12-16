"""Complete-label development simulator with exact rational audits."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from arci.schema import Verdict
from bench.centered_worlds import Result
from bench.sparse_arrays import Design
from bench.v8_paths import Frames, frames, run
from bench.v21 import REGIMES, STEPS, Policy, State, initial_policy, policy


def prepare(d: Design, old: Any, new: Any) -> Frames:
    np = import_module("numpy")
    if old.dtype.kind != "b" or new.dtype.kind != "b":
        raise ValueError("binary arrays required")
    rows = frames(d, old, new)
    n, m = d.tasks, d.points
    history = np.zeros((len(old), n), np.int16)
    persistent_mass = np.zeros_like(rows.gaps)
    for r in range(1, 20):
        history += new[:, r - 1].astype(np.int16) - old[:, r - 1]
        pos_mask, neg_mask = 2 * history > r, -2 * history > r
        persistent_mass[r] = (np.abs(history) * (pos_mask | neg_mask)).sum(1)
        low = old[:, r] & ~new[:, r]
        high = new[:, r] & ~old[:, r]
        rows.counts[r, 2:] = [
            pos_mask.sum(1),
            neg_mask.sum(1),
            (pos_mask & low).sum(1),
            (pos_mask & high).sum(1),
            (neg_mask & low).sum(1),
            (neg_mask & high).sum(1),
        ]
    pos, neg = rows.counts[:, 2], rows.counts[:, 3]
    matched = pos + neg
    active = 100 * matched >= 2 * m * n
    kind = active * (1 + (100 * (neg - pos) < m * n))
    loss, gain = rows.counts[:, :2].cumsum(0, dtype=np.int32)[:-1].transpose(1, 0, 2)
    t = np.arange(1, 20)[:, None]
    pairs = n * t
    for i in (0, 1):
        noise = np.where(
            active[1:] & (t >= 2), loss + gain - persistent_mass[1:], 2 * gain if i else loss + gain
        )
        bins = (200 * noise) // pairs
        rows.buckets[1:, i] = np.where(
            (t >= 2) & (bins >= 7) & (bins < 11),
            9 + STEPS * kind[1:] + bins - 7,
            3 * kind[1:] + (400 * noise >= 5 * pairs) + (bins >= 7),
        )
    return rows


def fast(d: Design, data: Frames, p: Policy, old: Any, new: Any) -> tuple[Result, Any]:
    np = import_module("numpy")
    if (d.tasks, d.points) != p.design:
        raise ValueError("design mismatch")
    table = np.frombuffer(p.data, dtype=np.uint8).reshape(p.limit, 2, REGIMES, 321)
    # Encode the variable futility threshold as a continue/retire mask
    # for the historical simulator. The mask uses completed rounds only.
    gaps = data.gaps.copy()
    high = new & ~old
    gains = high.sum(2).cumsum(1)
    fixed = np.logical_and.accumulate(high, axis=1).sum(2)
    for t in range(6, p.limit):
        m = d.points * d.tasks * t
        k = (t - 6) // 2
        pct: Any = p.schedule[min(k, len(p.schedule) - 1)]
        if p.band:
            boost = 200 * (gains[:, t - 1] - t * fixed[:, t - 1]) >= p.band * d.tasks * t
            pct = np.where(boost, p.noisy[min(k, 3)], pct)
        gaps[t] = np.where(100 * data.gaps[t] > pct * m, m, 0)
    return run(d, data._replace(gaps=gaps), table, 100)


def exact(d: Design, old: Any, new: Any, *, initial: bool = False) -> tuple[int, int]:
    current = State(d.tasks, d.points, initial=initial)
    for left, right in zip(old, new, strict=True):
        current.step_pairs(
            list(zip(left.astype(int).tolist(), right.astype(int).tolist(), strict=True))
        )
        if current.held or current.verdict != Verdict.INCONCLUSIVE:
            break
    return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
        current.verdict
    ], 1 + 2 * current.round


def score(
    d: Design, old: Any, new: Any, checks: int = 8, *, initial: bool = False
) -> tuple[Result, int]:
    np = import_module("numpy")
    rows = prepare(d, old, new)
    p = initial_policy(d.tasks, d.points) if initial else policy(d.tasks, d.points)
    result, edge = fast(d, rows, p, old, new)
    audit = edge.copy()
    if checks < 0:
        raise ValueError("invalid audit count")
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for i in np.flatnonzero(audit):
        pair = exact(d, old[i], new[i], initial=initial)
        if not edge[i] and pair != (result.verdict[i], result.launches[i]):
            raise ArithmeticError(f"scalar disagreement at {d.name} draw {i}")
        result.verdict[i], result.launches[i] = pair
    return result, int(audit.sum())
