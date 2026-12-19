"""Complete paired binary trajectories with exact audits at numerical edges."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from arci.schema import Verdict
from arci.sparse import INITIAL
from bench.centered_worlds import Result
from bench.edge_predict import bucket, features
from bench.edge_predict_paths import extras
from bench.next_predict import UNIT
from bench.next_predict_paths import Frame, augment, increment, prepare_both
from bench.night_stake import HORIZON, LOOKS
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET

from .slack_predict import Controller, Table, policy, regime, stake, state


def prepare(d: Design, old: Any, new: Any) -> tuple[Any, list[Frame]]:
    """Count perfectly persistent differences strictly before each round."""
    np = import_module("numpy")
    data, frames = prepare_both(d, old, new)
    h = np.zeros((len(old), d.tasks), np.int16)
    fixed = np.empty((HORIZON, 2, len(old)), np.int32)
    for t in range(HORIZON):
        fixed[t, 0] = (h == -t).sum(1)
        fixed[t, 1] = (h == t).sum(1)
        h += new[:, t].astype(np.int16) - old[:, t]
    return np.concatenate((data, fixed), axis=1), frames


def groups(n: int, m: int, t: int, row: Any) -> Any:
    np = import_module("numpy")
    total = row[9] + row[10]
    lost, gained = row[14:16]
    return regime(
        t,
        n * m,
        total,
        (t - 1) * total - row[8],
        row[13] - row[12],
        lost + gained,
        lost - gained,
        np.minimum,
        np.maximum,
    )


def inputs(n: int, m: int, data: Any, d: Any, changes: Any) -> Any:
    np = import_module("numpy")
    x = augment(n, m, data, d)
    expanded = [
        features(t, q, d[t], r, np.minimum, np.maximum)
        for t, q, r in zip(LOOKS, changes, x, strict=True)
    ]
    return np.concatenate((x, np.asarray(expanded, np.int32)), axis=1)


def roll(
    n: int, m: int, data: Any, frames: list[Frame], c: Controller, table: Table
) -> tuple[Any, Any, Any, Any]:
    np = import_module("numpy")
    reps = data.shape[2]
    dist = np.array([np.full(reps, TARGET - SCALE * np.log(x / y)) for x, y in INITIAL[n]])
    verdict = np.zeros(reps, np.int8)
    times = np.full(reps, HORIZON, np.int32)
    ds = np.zeros((HORIZON, 2, reps), np.int32)
    edge = np.zeros(reps, bool)

    def root(value: Any) -> Any:
        return np.sqrt(value).astype(np.int32)

    for t, (row, f) in enumerate(zip(data, frames, strict=True)):
        index = np.ceil(dist).clip(0, 320).astype(np.int32)
        ds[t] = index
        kind = groups(n, m, t, row)
        pred = np.asarray(table[t], np.int32)[kind[f.row], f.col]
        tau = n * max(1, t * (t - 1))
        raw = (1000 * row[8] + tau // 2) // tau
        gap = 100 * (row[9] - row[10]) - t * n * m
        for i, sign in enumerate((1, -1)):
            a = stake(c, n, m, t, i, index[i], raw, kind, gap, np.minimum, np.maximum, root)
            z = 6400 * pred[:, 0] - sign * c.hedge * a[f.row] * pred[:, 1]
            dist[i] -= increment(n, m, sign, f, z / UNIT, a, c.floor)
        if not np.isfinite(dist).all():
            raise ValueError("invalid growth")
        x, y = dist <= 0
        live = times == HORIZON
        edge |= live & (
            (dist >= -EPS) & (dist <= 320 + EPS) & (np.abs(dist - np.rint(dist)) < EPS)
        ).any(0)
        verdict[live & x & ~y & ~row[11].astype(bool)] = 1
        verdict[live & y & ~x] = -1
        times[live & (x | y)] = t + 1
    return verdict, times, ds, edge


def exact(d: Design, a: Any, b: Any) -> tuple[int, int]:
    st = state(d.tasks, d.points)
    for x, y in zip(a, b, strict=True):
        st.step_pairs(list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True)))
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            break
    return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
        st.verdict
    ], 1 + 2 * st.round


def evaluate(d: Design, old: Any, new: Any, checks: int) -> tuple[Result, int]:
    if type(checks) is not int or checks < 0:
        raise ValueError("invalid audit size")
    np = import_module("numpy")
    n, m = d.tasks, d.points
    p = policy(n, m)
    data, frames = prepare(d, old, new)
    v, t, dist, edge = roll(n, m, data, frames, p.config, p.predictions)
    x = inputs(n, m, data, dist, extras(old, new))
    dots = (np.asarray(p.cuts, np.int32)[:, None, :] @ x)[:, 0]
    offsets = np.asarray(p.offsets, np.int32)
    dots += 16 * np.array([v[bucket(row)] for v, row in zip(offsets, x, strict=True)])
    stop = np.where(dots < 0, np.array(LOOKS)[:, None], HORIZON).min(0)
    v[stop < t] = 0
    result = Result(v, 1 + 2 * np.minimum(t, stop))
    audit = edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for j in np.flatnonzero(audit):
        value = exact(d, old[j], new[j])
        if not edge[j] and value != (result.verdict[j], result.launches[j]):
            raise ArithmeticError("exact path discrepancy")
        result.verdict[j], result.launches[j] = value
    return result, int(audit.sum())
