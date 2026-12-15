"""Complete-path development accelerator and checked batch scoring."""

from __future__ import annotations

from importlib import import_module
from math import log
from typing import Any, NamedTuple

from arci import sparse
from arci.schema import Verdict
from bench.centered_worlds import Result
from bench.edge_stop_features import FEATURES, GROUPS, PARAMETERS, RADIUS, SIXTEENTHS
from bench.edge_stop_paths import encode_rows
from bench.next_predict import UNIT
from bench.next_predict_paths import Frame, increment
from bench.night_stop_paths import Path as Outcomes
from bench.slack_stop_model import (
    HORIZON,
    LOOKS,
    WIDTH,
    Config,
    Observation,
    features,
    first_adjustment,
    observed,
    predictions,
    stake,
)
from bench.slack_stop_state import Policy, State, build
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET


class Capture(NamedTuple):
    grid: tuple[int, ...]
    obs: Any
    payoff: Any


def accumulate(
    d: Design,
    a: Any,
    b: Any,
    c: Config,
    capture: Capture | None = None,
    *,
    policy: Policy | None = None,
) -> Outcomes:
    """All-way paths for fitting, or shrink the active batch after each decision."""
    np = import_module("numpy")
    if capture is not None and policy is not None:
        raise ValueError("sizing requires uncensored trajectories")
    n, m = d.tasks, d.points
    count = len(a)
    if (
        not count
        or a.dtype.kind != "b"
        or b.dtype.kind != "b"
        or a.shape != b.shape
        or a.shape != (count, HORIZON, n)
    ):
        raise ValueError("expected complete Boolean old/new arrays")
    distance = np.array([np.full(count, TARGET - SCALE * log(u / v)) for u, v in sparse.INITIAL[n]])
    st = np.zeros((len(LOOKS), FEATURES, count), np.int16)
    x = np.zeros((count, n), np.int16)
    y = x.copy()
    joint = x.copy()
    loss = np.zeros(count, np.int32)
    gain = loss.copy()
    squared_net = loss.copy()
    baseline = np.cumsum(a.sum(2, dtype=np.int32), axis=1)
    seen = np.zeros(count, bool)
    veto = seen.copy()
    edge = seen.copy()
    spent = np.full(count, 2 * HORIZON + 1, np.int16)
    result = np.zeros(count, np.int8)
    row_id = np.arange(count, dtype=np.int32)[:, None]
    ids = np.arange(count, dtype=np.int32)
    if policy is not None:
        cuts = np.asarray(policy.cuts, np.int32)
        effects = np.asarray(policy.effects, np.int32)
    else:
        cuts = effects = None
    table = predictions()
    for t in range(HORIZON):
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
        if capture is not None:
            capture.obs[t] = obs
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
            if cuts is not None and effects is not None:
                group, nearest, terms = encode_rows(values, t)
                gap = cuts[index, group] - nearest
                change = np.zeros(len(ids), np.int32)
                for term in terms:
                    change += effects[term]
                retire = (gap + np.where(abs(gap) <= RADIUS, change // SIXTEENTHS, 0) < 0) & ~seen
                spent[ids[retire]] = 2 * t + 1
                seen |= retire
        if policy is not None and seen.any():
            keep = ~seen
            ids = ids[keep]
            count = len(ids)
            if not count:
                break
            x, y, joint, diff = x[keep], y[keep], joint[keep], diff[keep]
            loss, gain, squared_net = loss[keep], gain[keep], squared_net[keep]
            veto, seen = veto[keep], seen[keep]
            ix, distance = ix[:, keep], distance[:, keep]
            obs = Observation(*(z[keep] for z in obs))
        mixed = x + y
        key = np.where(
            ((x == 0) | (x == t)) & (diff != 0), -diff, t + 1 + np.minimum(mixed, 2 * t - mixed)
        )
        old_now, new_now = (a[ids, t], b[ids, t]) if policy is not None else (a[:, t], b[:, t])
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
        for i in (0, 1):
            sign = 1 - 2 * i
            if capture is not None:
                for j, action in enumerate(capture.grid):
                    raw = (6400 * pred[:, 0] - sign * c.tilt * action * pred[:, 1]) / UNIT
                    capture.payoff[t, i, :, j] = increment(
                        n, m, sign, frame, raw, np.full(count, action), c.floor
                    )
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
            edge[ids] |= ~seen & (w >= -EPS) & (w <= WIDTH - 1 + EPS) & (abs(w - np.rint(w)) < EPS)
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
        result[ids[~seen & left & ~right & ~veto]] = 1
        result[ids[~seen & right & ~left]] = -1
        spent[ids[~seen & (left | right)]] = 2 * t + 3
        seen |= left | right
        if seen.all() and capture is None:
            break
    return Outcomes(st, result, spent, edge)


def replay(
    path: Outcomes, a: Any, b: Any, index: int, p: Policy, *, replace: bool = False
) -> tuple[int, int]:
    s = State(p)
    for left, right in zip(a[index], b[index], strict=True):
        s.step_pairs(list(zip(left.astype(int).tolist(), right.astype(int).tolist(), strict=True)))
        if s.verdict != Verdict.INCONCLUSIVE:
            break
        if s.round in LOOKS and not any(s.crossings):
            row = path.features[LOOKS.index(s.round), :, index]
            if replace:
                row[:] = s.stat()
            elif not path.edge[index] and tuple(row) != s.stat():
                raise ArithmeticError(f"scalar prefix mismatch at {s.round}")
        if s.held:
            break
    v = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[s.verdict]
    return v, 2 * s.round + 1


def full(d: Design, a: Any, b: Any, c: Config) -> Outcomes:
    """Resolve borderline prefixes exactly before fitting a retirement rule."""
    np = import_module("numpy")
    path = accumulate(d, a, b, c)
    if path.edge.any():
        all_way = build(
            d.tasks, d.points, c, ((WIDTH - 1,) * GROUPS,) * len(LOOKS), (0,) * PARAMETERS
        )
        for i in np.flatnonzero(path.edge):
            path.verdict[i], path.launches[i] = replay(path, a, b, int(i), all_way, replace=True)
    return path


def score_with(d: Design, a: Any, b: Any, p: Policy, checks: int = 1) -> tuple[Result, int]:
    np = import_module("numpy")
    if type(checks) is not int or checks < 0:
        raise ValueError("expected a nonnegative replay count")
    if (d.tasks, d.points) != (p.tasks, p.points):
        raise ValueError("wrong design")
    path = accumulate(d, a, b, p.config, policy=p)
    result = Result(path.verdict, path.launches)
    audit = path.edge.copy()
    if checks:
        audit[np.linspace(0, len(a) - 1, min(checks, len(a)), dtype=int)] = True
    for i in np.flatnonzero(audit):
        exact = replay(path, a, b, int(i), p)
        if not path.edge[i] and (result.verdict[i], result.launches[i]) != exact:
            raise ArithmeticError(f"scalar decision mismatch for {d.name} path {i}")
        result.verdict[i], result.launches[i] = exact
    return result, int(audit.sum())
