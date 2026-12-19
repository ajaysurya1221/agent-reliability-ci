"""Vector evaluation of the ordinary forecasts and the new variance tilt.

This accelerator is restricted to complete Boolean inputs. At every
ambiguous floating comparison an independent integer replay determines
the result. Extra audit paths also compare all active prefix features.
"""

from __future__ import annotations

from importlib import import_module
from math import log
from typing import Any

from arci import sparse
from arci.schema import Verdict
from bench.centered_worlds import Result
from bench.edge_stop_features import (
    FEATURES,
    GROUPS,
    PARAMETERS,
    RADIUS,
    SIXTEENTHS,
    Encoding,
    encode,
)
from bench.edge_stop_model import (
    LOOKS,
    WIDTH,
    Exposure,
    Policy,
    State,
    build,
    observations,
)
from bench.edge_stop_model import SCALE as DENOM
from bench.next_stop_model import AMP, L
from bench.next_stop_paths import aggregate, banks, increments
from bench.night_stop_model import HORIZON
from bench.night_stop_paths import Path as Outcomes
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET


def two_groups(obs: Any, active: Any, stake: Any, sign: int, tilt: int) -> Any:
    """Two projected groups. Inactive tasks hit the positive cap first."""
    np = import_module("numpy")
    count, lost, won = active
    base = 1 - sign * 0.02
    scale = stake / (64 * base)
    maximum = base * (32 / stake - 1)
    high = np.minimum(maximum, tilt * stake * count / (DENOM * 100))
    low = -high * (100 - count) / np.maximum(count, 1)

    def term(size: Any, loss: Any, gain: Any, offset: Any) -> Any:
        x = scale * (sign * 0.02 - offset)
        return (
            size * np.log1p(x)
            + loss * np.log1p(-sign * scale / (1 + x))
            + gain * np.log1p(sign * scale / (1 + x))
        )

    return SCALE * (
        term(count, lost, won, low) + term(100 - count, obs[0] - lost, obs[1] - won, high)
    )


def full(design: Design, a: Any, b: Any, exposure: Exposure) -> Outcomes:
    spec = exposure.profile
    if (design.tasks, design.points) != (100, 2):
        raise ValueError("requires 100 tasks and 2 points")
    np = import_module("numpy")
    n, m, sel = design.tasks, design.points, spec.selector
    N = len(a)
    if (
        not N
        or a.dtype.kind != "b"
        or b.dtype.kind != "b"
        or a.shape != b.shape
        or a.shape != (N, HORIZON, n)
    ):
        raise ValueError("expected complete Boolean arrays")
    bank7, bank8 = banks(n, m)
    d = np.array([np.full(N, TARGET - log(u / v) * SCALE) for u, v in sparse.INITIAL[n]])
    st = np.zeros((len(LOOKS), FEATURES, N), np.int16)
    first = np.zeros((N, n), np.int16)
    second = first.copy()
    joint = first.copy()
    loss = np.zeros(N, np.int32)
    gain = loss.copy()
    squared_net = loss.copy()
    baseline = np.cumsum(a.sum(2, dtype=np.int32), axis=1)
    seen = np.zeros(N, bool)
    veto = seen.copy()
    edge = seen.copy()
    spent = np.full(N, 2 * HORIZON + 1, np.int16)
    result = np.zeros(N, np.int8)
    for t in range(HORIZON):
        ix = np.ceil(d).clip(0, WIDTH - 1).astype(np.int32)
        out = aggregate(n, m, t, first, second, sel, loss, gain, a[:, t], b[:, t], spec.amplitude)
        obs, group, amplitude, initial_level, flag, index, _ = out
        unstable = (first > 0) & (first < t)
        count = unstable.sum(1)
        if t in LOOKS:
            before = (first * (t - first)).sum(1)
            after = (second * (t - second)).sum(1)
            diff = first - second
            z = diff * joint * (joint - 1 if t > 2 else 1)
            pos = np.where(first == 0, second, 0)
            neg = np.where(first == t, t - second, 0)
            st[LOOKS.index(t)] = np.clip(
                observations(
                    t,
                    (ix[0], ix[1]),
                    group,
                    loss,
                    gain,
                    before,
                    after,
                    (diff * diff).sum(1),
                    (diff == -t).sum(1),
                    (diff == t).sum(1),
                    z.sum(1),
                    (pos >= 2).sum(1),
                    (neg >= 2).sum(1),
                    (pos == 1).sum(1),
                    (neg == 1).sum(1),
                    count,
                    t * squared_net - (loss - gain) ** 2,
                    first.sum(1),
                    ((first + second > 0) & (first + second < 2 * t)).sum(1),
                ),
                -32767,
                32767,
            )
        active = (
            count,
            (unstable & a[:, t] & ~b[:, t]).sum(1),
            (unstable & b[:, t] & ~a[:, t]).sum(1),
        )
        if t == 0:
            amp = np.zeros(N, np.int32)
        elif t == 1:
            amp = ((initial_level >= spec.min_level) & (initial_level > 0)).astype(np.int32)
        else:
            amp = np.where(
                group == 3,
                amplitude if not spec.amplitude else spec.amplitude,
                np.where(group > 0, spec.sustained, 0),
            ).astype(np.int32)
        level = np.asarray(AMP)[amp]
        p, nm = obs[2:4].astype(np.int32)
        for side in range(2):
            base = bank7[t, side, flag[side].astype(np.int8), ix[side]].astype(np.int32)
            alt = bank8[t, side, index[side], ix[side]]
            if t == 0:
                stake = spec.first_b if side else spec.first_p
                stake = base if not stake else np.full(N, stake, np.int32)
            else:
                normal = spec.blocking if side else spec.passing
                blend = (
                    normal
                    if t == 1
                    else np.where(group == 3, spec.sporadic, np.where(group, spec.strict, normal))
                )
                if t == 1:
                    scale = spec.second_b if side else spec.second_p
                else:
                    scale = np.where(
                        group == 3,
                        spec.flex_b if side else spec.flex_p,
                        np.where(
                            group,
                            spec.shifted_b if side else spec.shifted_p,
                            spec.usual_b if side else spec.usual_p,
                        ),
                    )
                scale = 100 if t >= 18 else scale
                stake = (
                    (base * (100 - blend) + alt.astype(np.int32) * blend) * scale + 5000
                ) // 10000
                pos, neg = (nm, p) if side else (p, nm)
                hi = (n * (pos > 0) + neg - pos) * level
                top = (100 + (m if side else -m)) * L * n
                cap = (32 * top) // (top + 100 * hi)
                stake = np.maximum(1, np.minimum(stake, np.minimum(32, cap * spec.cap // 100)))
            shift = increments(n, m, 1 - 2 * side, obs.astype(np.int32), amp * 32 + stake)
            tilt = exposure.right if side else exposure.left
            if t >= 2 and tilt:
                adjusted = two_groups(obs, active, stake, 1 - 2 * side, tilt)
                shift = np.where(group == 0, adjusted, shift)
            d[side] -= shift
            x = d[side]
            edge |= ~seen & (x <= WIDTH - 1 + EPS) & (x >= -EPS) & (abs(x - np.rint(x)) < EPS)
        first += a[:, t]
        second += b[:, t]
        joint += a[:, t] & b[:, t]
        squared_net += (obs[0] - obs[1]) ** 2
        loss += obs[0]
        gain += obs[1]
        if t >= 3:
            k = (t + 1) // 2
            veto |= 5 * abs((t + 1) * baseline[:, k - 1] - k * baseline[:, t]) >= n * k * (
                t + 1 - k
            )
        left, right = d <= 0
        result[~seen & left & ~right & ~veto] = 1
        result[~seen & right & ~left] = -1
        spent[~seen & (left | right)] = 2 * t + 3
        seen |= left | right
        if seen.all():
            break
    return Outcomes(st, result, spent, edge)


def encode_rows(data: Any, t: int) -> Encoding:
    np = import_module("numpy")

    def bucket(z: Any, bins: tuple[int, ...]) -> Any:
        return np.searchsorted(np.array(bins), z).astype(np.int16)

    return encode(tuple(data.astype(np.int32)), t, bucket, np.where)


def margins(path: Outcomes, cuts: Any, effects: Any) -> Any:
    np = import_module("numpy")
    result = []
    for i, t in enumerate(LOOKS):
        group, distance, features = encode_rows(path.features[i], t)
        diff = cuts[i, group] - distance
        change = np.zeros(len(group), np.int32)
        for j in features:
            change += effects[j]
        result.append(diff + np.where(abs(diff) <= RADIUS, change // SIXTEENTHS, 0))
    return np.stack(result)


def decisions(path: Outcomes, cuts: Any, effects: Any) -> Result:
    np = import_module("numpy")
    cost = path.launches.copy()
    offsets = margins(path, cuts, effects)
    for row, t in zip(offsets, LOOKS, strict=True):
        stop = (cost > 2 * t + 1) & (row < 0)
        cost[stop] = 2 * t + 1
    return Result(np.where(cost == path.launches, path.verdict, 0), cost)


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
                row[:] = s.snapshot()
            elif not path.edge[index] and tuple(row) != s.snapshot():
                raise ArithmeticError(f"scalar prefix mismatch at {s.round}")
        if s.held:
            break
    v = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[s.verdict]
    return v, 2 * s.round + 1


def repair_training(path: Outcomes, a: Any, b: Any, p: Exposure) -> None:
    """Replace any ambiguous trajectory before estimation of continuation values."""
    np = import_module("numpy")
    if path.edge.any():
        continue_all = build(p, ((WIDTH - 1,) * GROUPS,) * len(LOOKS), (0,) * PARAMETERS)
        for i in np.flatnonzero(path.edge):
            path.verdict[i], path.launches[i] = replay(
                path, a, b, int(i), continue_all, replace=True
            )


def score_with(d: Design, old: Any, new: Any, p: Policy, checks: int = 1) -> tuple[Result, int]:
    np = import_module("numpy")
    if type(checks) is not int or checks < 0:
        raise ValueError("invalid replay count")
    path = full(d, old, new, p.exposure)
    result = decisions(path, np.asarray(p.cuts, np.int16), np.asarray(p.effects, np.int16))
    audit = path.edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for i in np.flatnonzero(audit):
        exact = replay(path, old, new, int(i), p)
        if not path.edge[i] and (result.verdict[i], result.launches[i]) != exact:
            raise ArithmeticError(f"exact replay mismatch for {d.name}, path {i}")
        result.verdict[i], result.launches[i] = exact
    return result, int(audit.sum())
