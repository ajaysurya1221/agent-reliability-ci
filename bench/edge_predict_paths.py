"""Complete binary simulation with exact replay near ties.

Compute the first evidence crossing independently of futility. Each look
uses only its own prefix. A prior retirement cancels all later crossings.
The first crossing wins over retirement at the very same look.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from arci.schema import Verdict
from bench.centered_worlds import Result
from bench.next_predict import UNIT, table
from bench.next_predict_paths import Frame, augment, increment, prepare_both
from bench.night_stake import HORIZON, LOOKS
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, TARGET

from .edge_predict import Controller, bucket, features, policy, state


def extras(old: Any, new: Any) -> Any:
    np = import_module("numpy")
    x = np.zeros((len(old), old.shape[2]), np.int16)
    y = x.copy()
    result = []
    for t in range(1, LOOKS[-1] + 1):
        x += old[:, t - 1]
        y += new[:, t - 1]
        if t not in LOOKS:
            continue
        p = ((x == t) & (y == 0)).sum(1)
        q = ((x == 0) & (y == t)).sum(1)
        fixed = p - q
        down = (x == t).sum(1) - (y == t).sum(1) - fixed
        up = (x == 0).sum(1) - (y == 0).sum(1) + fixed
        unstable = ((x > 0) & (x < t) & (y > 0) & (y < t)).sum(1)
        result.append((p + q, fixed, down, up, unstable))
    return np.asarray(result, np.int32)


def aug(raw: Any, d: Any, extra: Any) -> Any:
    np = import_module("numpy")
    x = augment(100, 2, raw, d)
    aux = [
        features(t, z, d[t], row, np.minimum, np.maximum)
        for t, z, row in zip(LOOKS, extra, x, strict=True)
    ]
    return np.concatenate((x, np.asarray(aux, np.int32)), axis=1)


def roll(data: Any, frames: list[Frame], c: Controller) -> tuple[Any, Any, Any, Any]:
    np = import_module("numpy")
    table0 = table()
    reps = data.shape[2]
    dist = np.full((2, reps), TARGET)
    verdict = np.zeros(reps, np.int8)
    edge = np.zeros(reps, bool)
    times = np.full(reps, HORIZON, np.int32)
    ds = np.zeros((HORIZON, 2, reps), np.int32)
    for t, (row, f) in enumerate(zip(data, frames, strict=True)):
        idx = np.ceil(dist).clip(0, 320).astype(np.int32)
        ds[t] = idx
        count = row[2] + row[3]
        active = count >= 4
        if t < 2:
            kind = np.where(count >= 8, 3, 0)
        else:
            effect = (t - 1) * (row[9] + row[10]) - row[8]
            noise = np.maximum(0, row[13] - row[12])
            kind = np.where(3 * effect < 5 * noise, 1, np.where(effect < 6 * noise, 2, 3))
            kind = np.where(5 * effect < 4 * t * (t - 1), 0, kind)
        pred = np.asarray(table0[t], np.int32)[kind[f.row], f.col]
        tau = max(1, t * (t - 1))
        raw = (10 * row[8] + tau // 2) // tau
        strength = np.where(kind == 1, c.shrinkage, 100)
        if t == 1:
            strength = np.where(row[2] + row[3] < c.threshold, 60, 100)
        persistent = kind != 0
        for i in (0, 1):
            sign = 1 - 2 * i
            if t < 2:
                a = (
                    np.full(reps, c.k0 + c.delta * i)
                    if not t
                    else np.where(persistent, c.warm, c.k1)
                )
            else:
                prior = 50 + np.where(active, 0, 40 * i)
                shrink = np.where(persistent, c.sluggish, c.shrink)
                var = np.maximum(10, ((t - 1) * raw + shrink * prior) // (t - 1 + shrink))
                kelly = 1280 // var
                urgency = np.sqrt(1330 * idx[i] // (var * (HORIZON - t))).astype(np.int32)
                gain = np.where(
                    persistent,
                    c.boost - c.decel,
                    c.boost + c.active * i + (c.rise + i * c.slope) * (10 - t),
                )
                a = ((kelly * c.weight + urgency * (100 - c.weight)) * gain + 5000) // 10000
                if c.conserve:
                    a = np.minimum(a, np.where(active, c.conserve, c.cap))
                a = a.clip(2, c.cap)
            z = 64 * strength[f.row] * pred[:, 0] - sign * 100 * a[f.row] * pred[:, 1]
            dist[i] -= increment(100, 2, sign, f, z / UNIT, a, c.floor)
        if not np.isfinite(dist).all():
            raise ValueError("invalid growth")
        live = times == HORIZON
        edge |= live & (
            (dist >= -EPS) & (dist <= 320 + EPS) & (np.abs(dist - np.rint(dist)) < EPS)
        ).any(0)
        x, y = dist <= 0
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


def evaluate(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    np = import_module("numpy")
    if type(checks) is not int or checks < 0:
        raise ValueError("invalid exact check count")
    chosen = policy(d.tasks, d.points)
    data, frames = prepare_both(d, old, new)
    cuts = np.asarray(chosen.cuts, dtype=np.int32)
    verdict, first, ds, edge = roll(data, frames, chosen.config)
    x = aug(data, ds, extras(old, new))
    scores = (cuts[:, None, :] @ x)[:, 0]
    offsets = np.asarray(chosen.offsets, np.int32)
    scores += 16 * np.array([v[bucket(z)] for v, z in zip(offsets, x, strict=True)])
    retire = np.where(scores < 0, np.array(LOOKS)[:, None], HORIZON).min(0)
    verdict[retire < first] = 0
    result = Result(verdict, 1 + 2 * np.minimum(first, retire))
    audit = edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for j in np.flatnonzero(audit):
        value = exact(d, old[j], new[j])
        if not edge[j] and value != (result.verdict[j], result.launches[j]):
            raise ArithmeticError(f"exact path discrepancy for {d.name} draw {j}")
        result.verdict[j], result.launches[j] = value
    return result, int(audit.sum())
