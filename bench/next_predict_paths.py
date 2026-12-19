"""Fast complete-binary development scorer with exact edge fallback."""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from arci.schema import Verdict
from arci.sparse import INITIAL
from bench.centered_worlds import Result
from bench.night_stake import HORIZON, LOOKS, Config
from bench.night_stake_paths import predictors, prepare
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET

from .next_predict import UNIT, policy, state, table


class Frame(NamedTuple):
    row: Any
    col: Any
    counts: Any


def prepare_both(d: Design, a: Any, b: Any) -> tuple[Any, list[Frame]]:
    np = import_module("numpy")
    n, reps = d.tasks, len(a)
    summary = prepare(d, a, b)
    rows = np.arange(reps, dtype=np.int32)[:, None]
    x = np.zeros((reps, n), np.int16)
    h = x.copy()
    buckets = []
    for t in range(HORIZON):
        mixed = 2 * x + h
        key = np.where(
            ((x == 0) | (x == t)) & (h != 0), h, t + 1 + np.minimum(mixed, 2 * t - mixed)
        )
        delta = b[:, t].astype(np.int16) - a[:, t]
        width = 3 * t + 2
        codes = (width * rows + key + t) * 3 + delta + 1
        grouped = np.bincount(codes.ravel(), minlength=3 * width * reps).reshape(reps, width, 3)
        row, col = np.nonzero(grouped.any(2))
        buckets.append(
            Frame(row.astype(np.int32), col.astype(np.int16), grouped[row, col].astype(np.int16))
        )
        x += a[:, t]
        h += delta
    return summary, buckets


def increment(n: int, m: int, s: int, f: Frame, score: Any, a: Any, floor: int) -> Any:
    np = import_module("numpy")
    base = 1 - s * m / 100
    top = base * ((64 - floor) / a - 1)
    bound = top[f.row]
    val = np.where(bound > 0, s * score, 0)
    c = f.counts
    size = c[:, 0] + c[:, 1] + c[:, 2]

    def group(z: Any) -> Any:
        return np.bincount(f.row, weights=z, minlength=len(a))

    offset = group(val * size) / n
    for _ in range(64):
        pin = val - offset[f.row] > bound + 1e-13
        if not pin.any():
            break
        count = group(pin * size)
        nxt = (group(np.where(pin, 0, size * val)) + count * top) / (n - count)
        if np.max(np.abs(nxt - offset)) < 1e-13:
            offset = nxt
            break
        offset = nxt
    else:
        raise ValueError("projection did not converge")
    shifted = np.minimum(bound, val - offset[f.row])
    stake = a[f.row] / (64 * base)
    z = stake * (s * m / 100 - shifted)
    return SCALE * group(
        c[:, 0] * np.log1p(z - s * stake)
        + c[:, 1] * np.log1p(z)
        + c[:, 2] * np.log1p(z + s * stake)
    )


def augment(n: int, m: int, data: Any, d: Any) -> Any:
    np = import_module("numpy")
    inputs = predictors(n, m, data, d)
    steps = []
    for i, t in enumerate(LOOKS):
        tau = n * m * t * (t - 1)
        v, loss, gain = data[t, 8:11]
        repeat = (800 * ((t - 1) * (loss + gain) - v) // tau).clip(0, 32)
        excess = (800 * (data[t, 13] - data[t, 12]) // tau).clip(0, 24)
        mixed = np.maximum(0, np.minimum(np.minimum(repeat, excess), 24 - repeat))
        balance = np.maximum(0, mixed - inputs[i, 5])
        unchanged = np.maximum(0, 12 - excess - repeat)
        lead = inputs[i, 6] // 16
        steps.append([repeat, excess, mixed, balance, unchanged, unchanged * lead])
    return np.concatenate((inputs, np.asarray(steps, dtype=np.int32)), axis=1)


def roll(
    n: int, m: int, data: Any, frames: list[Frame], rule: Config, cuts: Any
) -> tuple[Result, Any]:
    np = import_module("numpy")
    table0 = table()
    reps = data.shape[2]
    dist = np.array([np.full(reps, TARGET - np.log(x / y) * SCALE) for x, y in INITIAL[n]])
    verdict = np.zeros(reps, np.int8)
    times = np.full(reps, HORIZON, np.int32)
    ds = np.zeros((HORIZON, 2, reps), np.int32)
    edge = np.zeros(reps, bool)
    for t, (row, f) in enumerate(zip(data, frames, strict=True)):
        idx = np.ceil(dist).clip(0, 320).astype(np.int32)
        ds[t] = idx
        if t in LOOKS:
            i = LOOKS.index(t)
            continuation = cuts[i] @ augment(n, m, data, ds)[i]
            times[(times == HORIZON) & (continuation < 0)] = t
        live = times == HORIZON
        if not live.any():
            break
        # Remove retired paths from the expensive projection only.
        if not live.all():
            retain = live[f.row]
            f = Frame(f.row[retain], f.col[retain], f.counts[retain])
        count = row[2] + row[3]
        active = 100 * count >= 2 * m * n
        if t < 2:
            kind = np.where(100 * count >= 4 * m * n, 3, 0)
        else:
            effect = (t - 1) * (row[9] + row[10]) - row[8]
            excess = np.maximum(row[13] - row[12], 0)
            kind = np.where(3 * effect < 5 * excess, 1, np.where(effect < 6 * excess, 2, 3))
            kind = np.where(10000 * effect >= 40 * n * m * t * (t - 1), kind, 0)

        pred = np.asarray(table0[t], np.int32)[kind[f.row], f.col]
        tau = max(1, t * (t - 1))
        raw = (1000 * row[8] + tau * n // 2) // (tau * n)
        for i in (0, 1):
            sign = 1 - 2 * i
            if t < 2:
                a = np.full(reps, (rule.k0 if not t else rule.k1) + 4 * i)
            else:
                prior = 50 + np.where(active, 0, 20 * m * i)
                var = np.maximum(10, ((t - 1) * raw + rule.shrink * prior) // (t - 1 + rule.shrink))
                kelly = 640 * m // var
                urgency = np.sqrt(133000 * idx[i] // (var * n * (HORIZON - t))).astype(np.int32)
                a = (
                    (kelly * rule.weight + urgency * (100 - rule.weight)) * rule.boost + 5000
                ) // 10000
                if rule.conserve:
                    a = np.minimum(a, np.where(active, rule.conserve, rule.cap))
                a = a.clip(2, rule.cap)
            z = 6400 * pred[:, 0] - sign * 100 * a[f.row] * pred[:, 1]
            dist[i] -= increment(n, m, sign, f, z / UNIT, a, rule.floor)
        if not np.isfinite(dist).all():
            raise ValueError("invalid growth")
        edge |= live & (
            (dist >= -EPS) & (dist <= 320 + EPS) & (np.abs(dist - np.rint(dist)) < EPS)
        ).any(0)
        x, y = dist <= 0
        verdict[live & x & ~y & ~row[11].astype(bool)] = 1
        verdict[live & y & ~x] = -1
        times[live & (x | y)] = t + 1
    return Result(verdict, 1 + 2 * times), edge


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
    result, edge = roll(d.tasks, d.points, data, frames, chosen.config, cuts)
    audit = edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for j in np.flatnonzero(audit):
        value = exact(d, old[j], new[j])
        if not edge[j] and value != (result.verdict[j], result.launches[j]):
            raise ArithmeticError(f"exact path discrepancy for {d.name} draw {j}")
        result.verdict[j], result.launches[j] = value
    return result, int(audit.sum())
