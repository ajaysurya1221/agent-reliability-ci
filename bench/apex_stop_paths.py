"""Vectorized scoring of several Apex finalists on one shared pass, with exact replay.

All finalists share stakes, forecaster and shifts, so the two wealth paths of a campaign
are the same for every finalist until that finalist stops. One pass therefore carries a
campaign until it crosses or until every finalist has retired it, and records for each
finalist its own stop. The arithmetic of a round is copied from
bench.slack_stop_paths.accumulate. That module is not modified.

Distances are floats here. A campaign whose distance came within EPS of an integer
while a finalist was still running is flagged for that finalist and replayed with the
exact scalar state, whose answer replaces the float one. A sample of unflagged
campaigns is replayed as well, and any difference there raises ArithmeticError.
"""

from __future__ import annotations

from fractions import Fraction
from importlib import import_module
from math import log, nextafter
from typing import Any, NamedTuple

from arci import bellman, sparse
from arci.schema import Verdict
from bench.apex_stop_state import CLASSES, FUTILITY, OFF, Policy, State
from bench.centered_worlds import Result
from bench.edge_stop_features import FEATURES, RADIUS, SIXTEENTHS
from bench.edge_stop_paths import encode_rows
from bench.next_predict import UNIT
from bench.next_predict_paths import Frame, increment
from bench.slack_stop_model import (
    HORIZON,
    LOOKS,
    WIDTH,
    Observation,
    features,
    first_adjustment,
    observed,
    predictions,
    stake,
)
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET

ONE = ((1, 1), (1, 1))
CODES = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}


class Batch(NamedTuple):
    """One pass. The first axis of every per-candidate array is the candidate."""

    verdict: Any  # [K, N] int8
    launches: Any  # [K, N] int16
    edge: Any  # [K, N] bool
    features: Any  # [looks, FEATURES, N] int16, zero once every candidate has stopped
    distance: Any  # [K, 2, N] float64 at each candidate's stop, or None
    veto: Any  # [K, N] bool at each candidate's stop, or None


class Stop(NamedTuple):
    """Exact decision and capped wealth shares of one finalist at its stop."""

    verdict: Any
    launches: Any
    passing: Any  # min(1, PASS wealth / 40) before any veto
    blocking: Any  # min(1, BLOCK wealth / 40)
    veto: Any  # a monitor flag was set at the stop, which rules out PASS
    audits: int


def common(d: Design, a: Any, b: Any, rules: tuple[Policy, ...]) -> None:
    if not rules or len({p.name for p in rules}) != len(rules):
        raise ValueError("expected distinct candidates")
    first = rules[0]
    if any(
        (p.tasks, p.points) != (d.tasks, d.points) or p.base.config != first.base.config
        for p in rules
    ):
        raise ValueError("wrong design or stakes that differ between candidates")
    count = len(a)
    if (
        not count
        or a.dtype.kind != "b"
        or b.dtype.kind != "b"
        or a.shape != b.shape
        or a.shape != (count, HORIZON, d.tasks)
    ):
        raise ValueError("expected complete Boolean old/new arrays")


def accumulate(
    d: Design,
    a: Any,
    b: Any,
    rules: tuple[Policy, ...],
    *,
    unit_capital: bool = False,
    wealth: bool = False,
) -> Batch:
    """Carry each campaign until it crosses or every candidate has retired it."""
    np = import_module("numpy")
    common(d, a, b, rules)
    n, m, c = d.tasks, d.points, rules[0].base.config
    total = count = len(a)
    size = len(rules)
    initial = ONE if unit_capital else sparse.INITIAL[n]
    distance = np.array([np.full(count, TARGET - SCALE * log(u / v)) for u, v in initial])
    st = np.zeros((len(LOOKS), FEATURES, total), np.int16)
    x = np.zeros((count, n), np.int16)
    y = x.copy()
    joint = x.copy()
    loss = np.zeros(count, np.int32)
    gain = loss.copy()
    squared_net = loss.copy()
    baseline = np.cumsum(a.sum(2, dtype=np.int32), axis=1)
    veto = np.zeros(count, bool)
    running = np.ones((size, count), bool)
    first_edge = np.full(total, HORIZON, np.int16)
    spent = np.full((size, total), 2 * HORIZON + 1, np.int16)
    result = np.zeros((size, total), np.int8)
    final = np.zeros((size, 2, total)) if wealth else None
    flagged = np.zeros((size, total), bool) if wealth else None
    row_id = np.arange(total, dtype=np.int32)[:, None]
    ids = np.arange(total, dtype=np.int32)
    cuts = [np.asarray(p.base.cuts, np.int32) for p in rules]
    # Candidates of one family share their effects, so each sum is formed once.
    distinct: list[tuple[int, ...]] = []
    which: list[int] = []
    for p in rules:
        if p.base.effects not in distinct:
            distinct.append(p.base.effects)
        which.append(distinct.index(p.base.effects))
    effects = [np.asarray(v, np.int32) for v in distinct]
    limits = np.full((size, len(FUTILITY), CLASSES), OFF, np.int32)
    for k, p in enumerate(rules):
        if p.futility:
            limits[k] = np.asarray(p.futility, np.int32)
    table = predictions()

    def retire(k: int, mask: Any, t: int) -> None:
        mask &= running[k]
        if not mask.any():
            return
        where = ids[mask]
        spent[k, where] = 2 * t + 1
        if final is not None and flagged is not None:
            final[k][:, where] = distance[:, mask]
            flagged[k, where] = veto[mask]
        running[k, mask] = False

    for t in range(HORIZON):
        keep = running.any(0)
        if not keep.all():
            ids = ids[keep]
            count = len(ids)
            if not count:
                break
            x, y, joint = x[keep], y[keep], joint[keep]
            loss, gain, squared_net = loss[keep], gain[keep], squared_net[keep]
            veto, running, distance = veto[keep], running[:, keep], distance[:, keep]
        ix = np.ceil(distance).clip(0, WIDTH - 1).astype(np.int64)
        old = (x * (t - x)).sum(1, dtype=np.int32)
        new = (y * (t - y)).sum(1, dtype=np.int32)
        diff = x - y
        sq = (diff * diff).sum(1, dtype=np.int32)
        strict_pos = (diff == -t).sum(1, dtype=np.int32)
        strict_neg = (diff == t).sum(1, dtype=np.int32)
        plausible = (
            ((x == 0) & (3 * y >= 2 * t)).sum(1, dtype=np.int32)
            if t >= 3 and c.forecast >= 4
            else strict_pos
        )
        obs = observed(
            n,
            m,
            t,
            loss,
            gain,
            sq,
            new - old,
            plausible,
            strict_neg,
            c.forecast,
            np.where,
            np.maximum,
        )
        stopped = False
        if t in LOOKS:
            z = diff * joint * (joint - 1 if t > 2 else 1)
            pos = np.where(x == 0, y, 0)
            neg = np.where(x == t, t - y, 0)
            values = np.clip(
                features(
                    n,
                    t,
                    (ix[0], ix[1]),
                    obs,
                    loss,
                    gain,
                    old,
                    new,
                    sq,
                    strict_pos,
                    strict_neg,
                    z.sum(1),
                    (pos >= 2).sum(1),
                    (neg >= 2).sum(1),
                    (pos == 1).sum(1),
                    (neg == 1).sum(1),
                    ((x > 0) & (x < t)).sum(1),
                    t * squared_net - (loss - gain) ** 2,
                    x.sum(1),
                    ((x + y > 0) & (x + y < 2 * t)).sum(1),
                ),
                -32767,
                32767,
            )
            index = LOOKS.index(t)
            st[index][:, ids] = values
            group, nearest, terms = encode_rows(values, t)
            changes: list[Any] = []
            for vector in effects:
                change = np.zeros(count, np.int32)
                for term in terms:
                    change += vector[term]
                changes.append(change // SIXTEENTHS)
            for k in range(size):
                gap = cuts[k][index, group] - nearest
                retire(k, gap + np.where(abs(gap) <= RADIUS, changes[which[k]], 0) < 0, t)
            stopped = True
        elif t in FUTILITY:
            index = FUTILITY.index(t)
            smaller = np.minimum(ix[0], ix[1])
            kind = np.where(obs.mode > 0, 2, 0) + (ix[1] < ix[0])
            for k, p in enumerate(rules):
                if p.futility:
                    retire(k, smaller > limits[k, index][kind], t)
                    stopped = True
        if stopped:
            keep = running.any(0)
            if not keep.all():
                ids = ids[keep]
                count = len(ids)
                if not count:
                    break
                x, y, joint, diff = x[keep], y[keep], joint[keep], diff[keep]
                loss, gain, squared_net = loss[keep], gain[keep], squared_net[keep]
                veto, running = veto[keep], running[:, keep]
                ix, distance = ix[:, keep], distance[:, keep]
                obs = Observation(*(z[keep] for z in obs))
        mixed = x + y
        key = np.where(
            ((x == 0) | (x == t)) & (diff != 0), -diff, t + 1 + np.minimum(mixed, 2 * t - mixed)
        )
        old_now, new_now = a[ids, t], b[ids, t]
        delta = new_now.astype(np.int16) - old_now
        width = 3 * t + 2
        code = (width * row_id[:count] + key + t) * 3 + delta + 1
        matrix = np.bincount(code.ravel(), minlength=3 * width * count).reshape(count, width, 3)
        row, col = np.nonzero(matrix.any(2))
        frame = Frame(row, col, matrix[row, col])
        pred = np.asarray(table[t], np.int32)[obs.kind[row], col]
        if t == 1 and c.forecast >= 4:
            pred[:, 0], pred[:, 1] = first_adjustment(
                n,
                m,
                loss[row],
                gain[row],
                obs.kind[row],
                pred[:, 0],
                pred[:, 1],
                np.where,
                np.minimum,
                np.maximum,
            )
        near = np.zeros(count, bool)
        for i in (0, 1):
            sign = 1 - 2 * i
            act = stake(
                c,
                n,
                m,
                t,
                sign,
                ix[i],
                obs,
                np.where,
                np.minimum,
                np.maximum,
                lambda z: np.sqrt(z).astype(np.int32),
            )
            values = (6400 * pred[:, 0] - sign * c.tilt * act[row] * pred[:, 1]) / UNIT
            distance[i] -= increment(n, m, sign, frame, values, act, c.floor)
            w = distance[i]
            if not np.isfinite(w).all():
                raise ArithmeticError("nonfinite projected return")
            near |= (w >= -EPS) & (w <= WIDTH - 1 + EPS) & (abs(w - np.rint(w)) < EPS)
        first_edge[ids[near]] = np.minimum(first_edge[ids[near]], t)
        x += old_now
        y += new_now
        joint += old_now & new_now
        signed = -delta.sum(1, dtype=np.int32)
        squared_net += signed**2
        loss += (delta < 0).sum(1, dtype=np.int32)
        gain += (delta > 0).sum(1, dtype=np.int32)
        if t >= 3:
            k = (t + 1) // 2
            veto |= 5 * abs((t + 1) * baseline[ids, k - 1] - k * baseline[ids, t]) >= n * k * (
                t + 1 - k
            )
        left, right = distance <= 0
        crossed = left | right
        if crossed.any() or t == HORIZON - 1:
            answer = np.where(left & ~right & ~veto, 1, np.where(right & ~left, -1, 0))
            done = crossed if t < HORIZON - 1 else np.ones(count, bool)
            for k in range(size):
                mask = done & running[k]
                where = ids[mask]
                result[k, where] = answer[mask]
                spent[k, where] = 2 * t + 3
                if final is not None and flagged is not None:
                    final[k][:, where] = distance[:, mask]
                    flagged[k, where] = veto[mask]
            running[:, done] = False
    # A candidate saw the rounds before its stop only.
    edge = first_edge[None, :] < (spent - 1) // 2
    return Batch(result, spent, edge, st, final, flagged)


def replay(
    batch: Batch, a: Any, b: Any, index: int, p: Policy, k: int, *, unit_capital: bool = False
) -> State:
    """Exact campaign of one candidate, checked against the stored look features."""
    s = State(p, unit_capital=unit_capital)
    for left, right in zip(a[index], b[index], strict=True):
        s.step_pairs(list(zip(left.astype(int).tolist(), right.astype(int).tolist(), strict=True)))
        if s.verdict != Verdict.INCONCLUSIVE:
            break
        if s.round in LOOKS and not any(s.crossings):
            row = batch.features[LOOKS.index(s.round), :, index]
            if not batch.edge[k, index] and tuple(row) != s.stat():
                raise ArithmeticError(f"scalar prefix mismatch at {s.round}")
        if s.held:
            break
    else:
        raise ArithmeticError("scalar path exceeded horizon")
    return s


def decision(s: State) -> tuple[int, int]:
    return CODES[s.verdict], 2 * s.round + 1


def share(ratio: tuple[int, int]) -> float:
    """min(1, wealth / 40) as a float that equals one only at a crossing."""
    num, den = ratio
    if num >= bellman.TARGET * den:
        return 1.0
    return min(float(Fraction(num, bellman.TARGET * den)), nextafter(1.0, 0.0))


def audit(
    d: Design,
    a: Any,
    b: Any,
    rules: tuple[Policy, ...],
    batch: Batch,
    checks: int,
    unit_capital: bool,
) -> list[tuple[Result, int]]:
    np = import_module("numpy")
    if type(checks) is not int or checks < 0:
        raise ValueError("expected a nonnegative replay count")
    sample = np.zeros(len(a), bool)
    if checks:
        sample[np.linspace(0, len(a) - 1, min(checks, len(a)), dtype=int)] = True
    out: list[tuple[Result, int]] = []
    for k, p in enumerate(rules):
        verdict, launches = batch.verdict[k].copy(), batch.launches[k].copy()
        chosen = batch.edge[k] | sample
        for i in np.flatnonzero(chosen):
            exact = decision(replay(batch, a, b, int(i), p, k, unit_capital=unit_capital))
            if not batch.edge[k, i] and (verdict[i], launches[i]) != exact:
                raise ArithmeticError(f"scalar decision mismatch for {d.name} path {i} {p.name}")
            verdict[i], launches[i] = exact
        out.append((Result(verdict, launches), int(chosen.sum())))
    return out


def score_with(
    d: Design, a: Any, b: Any, p: Policy, checks: int = 1, *, unit_capital: bool = False
) -> tuple[Result, int]:
    batch = accumulate(d, a, b, (p,), unit_capital=unit_capital)
    return audit(d, a, b, (p,), batch, checks, unit_capital)[0]


def score_many(
    d: Design,
    a: Any,
    b: Any,
    rules: tuple[Policy, ...],
    checks: int = 1,
    *,
    unit_capital: bool = False,
) -> list[tuple[Result, int]]:
    """Every candidate on the same arms from one pass, in the order given."""
    batch = accumulate(d, a, b, rules, unit_capital=unit_capital)
    return audit(d, a, b, rules, batch, checks, unit_capital)


def stops(
    d: Design, a: Any, b: Any, p: Policy, checks: int = 1, *, unit_capital: bool = False
) -> Stop:
    """Decision, both capped wealth shares and the monitor veto at the candidate's stop."""
    np = import_module("numpy")
    if type(checks) is not int or checks < 0:
        raise ValueError("expected a nonnegative replay count")
    batch = accumulate(d, a, b, (p,), unit_capital=unit_capital, wealth=True)
    verdict, launches = batch.verdict[0].copy(), batch.launches[0].copy()
    veto = batch.veto[0].copy()
    # Unflagged distances are at least EPS away from zero, so the share is below one
    # exactly when the campaign did not cross on that side.
    with np.errstate(over="ignore"):
        shares = np.where(
            batch.distance[0] <= 0,
            1.0,
            np.minimum(np.exp(-batch.distance[0] / SCALE), nextafter(1.0, 0.0)),
        )
    chosen = batch.edge[0].copy()
    if checks:
        chosen[np.linspace(0, len(a) - 1, min(checks, len(a)), dtype=int)] = True
    for i in np.flatnonzero(chosen):
        s = replay(batch, a, b, int(i), p, 0, unit_capital=unit_capital)
        exact = decision(s)
        pair = tuple(share(w) for w in s.wealth_ratios())
        if not batch.edge[0, i] and (
            (verdict[i], launches[i], bool(veto[i])) != (*exact, bool(s.flags))
            or any(abs(u - v) > 1e-9 for u, v in zip(pair, shares[:, i], strict=True))
        ):
            raise ArithmeticError(f"scalar stop mismatch for {d.name} path {i} {p.name}")
        verdict[i], launches[i] = exact
        veto[i] = bool(s.flags)
        shares[:, i] = pair
    return Stop(verdict, launches, shares[0], shares[1], veto, int(chosen.sum()))
