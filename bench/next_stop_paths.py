"""Accelerated complete-label scoring with independent integer path checks."""

from __future__ import annotations

from functools import cache
from importlib import import_module
from math import log
from typing import Any, NamedTuple

from arci import sparse
from arci.schema import Verdict
from bench.centered_worlds import Result
from bench.next_stop_model import AMP, Controller, L, StakeSpec, State, source
from bench.night_stop_model import FEATURES, HORIZON, LOOKS, WIDTH
from bench.night_stop_model import features as measures
from bench.night_stop_paths import Path as Outcomes
from bench.night_stop_paths import prune
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET
from bench.v21 import REGIMES


@cache
def banks(n: int, m: int) -> tuple[Any, Any]:
    np = import_module("numpy")
    early, late = source(n, m)
    first = np.frombuffer(early, np.uint8).reshape(HORIZON, 2, 2, WIDTH)
    second = np.frombuffer(late, np.uint8).reshape(HORIZON, 2, REGIMES, WIDTH)
    return first, second


class Support(NamedTuple):
    plus: Any
    minus: Any
    mode: Any
    amp: Any
    initial_level: Any


def support(n: int, m: int, t: int, first: Any, second: Any, k: int) -> Support:
    np = import_module("numpy")
    z = n * m // 100
    size = len(first)
    delta = second - first
    positive = (first == 0) & (second > 0)
    negative = (first == t) & (second < t)
    if t < 2:
        gains = positive.sum(1)
        losses = negative.sum(1)
        prescribed = gains + losses >= 2 * z
        medium = (np.minimum(gains, losses) >= z) & (gains + losses >= 4 * z)
        strong = (np.minimum(gains, losses) >= 2 * z) & (gains + losses >= 5 * z)
        initial_level = prescribed + medium.astype(int) + strong
        mode = np.where(prescribed, np.where(losses - gains >= z, 1, 2), 0)
        return Support(positive, negative, mode, np.ones(size, np.int8), initial_level)
    pos = delta == t
    neg = delta == -t
    gp = pos.sum(1)
    lp = neg.sum(1)
    strict = gp + lp >= 2 * z
    group = np.where(lp - gp >= z, 1, 2)
    if k == 0:
        return Support(pos, neg, strict * group, np.full(size, 4, np.int8), np.zeros(size, np.int8))
    q = positive.sum(1)
    w = negative.sum(1)
    q2 = (positive & (second >= 2)).sum(1)
    # Frequency of unilateral improvements and degradations on previously stable tasks.
    likely = (2 * np.minimum(q, w) >= 3 * z) & ((2 * q2 >= z) | ((q >= 2 * z) & (t <= 2)))
    if k in (5, 6):
        likely = (np.minimum(q, w) >= z) & ((q + w >= 3 * z) & ((2 * q2 >= z) | (t <= 2)))
    concentrated = strict & ((lp - gp >= z) | (2 * np.minimum(gp, lp) >= 3 * z))
    flex = likely & ~concentrated
    mode = np.where(flex, 3, strict * group)
    minrate = {
        1: max(2, (t + 4) // 5),
        2: max(1, (t + 4) // 5),
        3: max(2, (t + 2) // 3),
        4: max(1, (t + 2) // 3),
        5: max(2, (t + 4) // 5),
        6: max(1, (t + 4) // 5),
    }[k]
    plus = np.where(flex[:, None], positive & (delta >= minrate), pos)
    minus = np.where(flex[:, None], negative & (-delta >= minrate), neg)
    gain = (second * positive).sum(1)
    ratio = (12 * gain) // np.maximum(1, t * q)
    amplitude = 2 + (ratio >= 7).astype(np.int8) + (ratio >= 9) + (ratio >= 11)
    amp = np.where(flex, amplitude, 4)
    return Support(plus, minus, mode, amp, np.zeros(size, np.int8))


def aggregate(
    n: int,
    m: int,
    t: int,
    first: Any,
    second: Any,
    k: int,
    loss: Any,
    gain: Any,
    old: Any,
    new: Any,
    amplitude: int = 0,
) -> tuple[Any, ...]:
    np = import_module("numpy")
    delta = second - first
    plus, minus, mode, amp, initial_level = support(n, m, t, first, second, k)
    pos = plus.sum(1)
    neg = minus.sum(1)
    mass = (abs(delta) * (plus | minus)).sum(1)
    lo, hi = old & ~new, new & ~old
    obs = np.stack(
        (
            lo.sum(1),
            hi.sum(1),
            pos,
            neg,
            (plus & lo).sum(1),
            (plus & hi).sum(1),
            (minus & lo).sum(1),
            (minus & hi).sum(1),
        )
    )
    # Cut on forecast residual variation for each side.
    gp = (plus * delta).sum(1)
    residual = np.stack((loss + gain, 2 * gain))
    if t >= 2:
        a = AMP[amplitude] if amplitude else np.asarray(AMP)[amp]
        discounted = np.where(mode == 3, (mass * a + 6) // 12, mass)
        gains = np.where(mode == 3, (gp * a + 6) // 12, gp)
        residual[0] -= discounted * (mode > 0)
        residual[1] -= 2 * gains * (mode > 0)
    # v7 2% split, v8 anchor bins.
    flag = 100 * residual >= 2 * n * t
    if t >= 2:
        residual[1] = np.where(mode > 0, residual[0], residual[1])
    band = 200 * residual // max(1, n * t)
    group = np.minimum(mode, 2)
    index = np.where(
        (t >= 2) & (band >= 7) & (band < 11),
        9 + 4 * group + band - 7,
        3 * group + (400 * residual >= 5 * n * t) + (band >= 7),
    )
    if t == 0:
        index.fill(2)
    stats = None
    if t in LOOKS:
        before = (first * (t - first)).sum(1)
        after = (second * (t - second)).sum(1)
        u = (first == t).sum(1) - (second == t).sum(1)
        v = (first == 0).sum(1) - (second == 0).sum(1)
        low = t - max(1, t // 5)
        rare = ((first == t) & (second >= low)).sum(1) - ((second == t) & (first >= low)).sum(1)
        stats = measures(
            n,
            m,
            t,
            loss * 0,
            gain * 0,
            loss,
            gain,
            pos,
            neg,
            (delta == t).sum(1),
            (delta == -t).sum(1),
            mass,
            (delta * delta).sum(1),
            before + after,
            after - before,
            u + v,
            u - v,
            rare,
        )
    return obs, mode, amp, initial_level, flag, index, stats


def increments(n: int, m: int, sign: int, obs: Any, action: Any) -> Any:
    """Projected round factor in distance units, grouped by sign and outcome."""
    np = import_module("numpy")
    loss, gain, pos, neg, pl, pg, nl, ng = obs
    if sign < 0:
        pos, neg, pl, pg, nl, ng = neg, pos, nl, ng, pl, pg
    a = 1 + (action - 1) % 32
    base = 1 - sign * m / 100
    max_shift = base * (32 / a - 1)
    amplitude = np.asarray(AMP)[(action - 1) // 32] / L
    center = amplitude * (neg - pos) / n
    mid = np.minimum(
        max_shift,
        np.where(
            center + amplitude > max_shift,
            (amplitude * neg - max_shift * pos) / np.maximum(n - pos, 1),
            center,
        ),
    )
    plus = np.minimum(max_shift, center + amplitude)
    minus = -(pos * plus + (n - pos - neg) * mid) / np.maximum(neg, 1)
    minus = np.where(neg, minus, 0)
    q = a / (64 * base)

    def term(size: Any, lo: Any, hi: Any, x: Any) -> Any:
        z = q * (sign * m / 100 - x)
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


def full(design: Design, a: Any, b: Any, spec: StakeSpec) -> Outcomes:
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
    st = np.zeros((len(LOOKS), len(FEATURES) + 8, N), np.int16)
    first = np.zeros((N, n), np.int16)
    second = first.copy()
    joint = first.copy()
    loss = np.zeros(N, np.int32)
    gain = loss.copy()
    baseline = np.cumsum(a.sum(2, dtype=np.int32), axis=1)
    seen = np.zeros(N, bool)
    veto = seen.copy()
    edge = seen.copy()
    spent = np.full(N, 2 * HORIZON + 1, np.int16)
    result = np.zeros(N, np.int8)
    for t in range(HORIZON):
        ix = np.ceil(d).clip(0, WIDTH - 1).astype(np.int32)
        out = aggregate(n, m, t, first, second, sel, loss, gain, a[:, t], b[:, t], spec.amplitude)
        obs, group, amplitude, initial_level, flag, index, row = out
        if row is not None:
            j = LOOKS.index(t)
            st[j, : len(FEATURES)] = row
            st[j, :2] = ix
            st[j, 2] = np.minimum(ix[0], ix[1])
            diff = first - second
            shift = diff * (((first == t) | (second == t)) & (abs(diff) <= max(1, t // 2)))
            above = (first == t) & (second > 0) & (second < t)
            below = (second == t) & (first > 0) & (first < t)
            thin = (above.sum(1) - below.sum(1)) * 1000 // (n * t)
            a1 = diff * joint
            a2 = a1 * (joint - 1)
            z1 = 1000 * a1.sum(1) // (n * t * (t - 1))
            z2 = 1000 * a2.sum(1) // (n * t * (t - 1) * (t - 2))
            z3 = (
                1000
                * (a2.astype(np.int32) * (joint - 2)).sum(1)
                // (n * t * (t - 1) * (t - 2) * (t - 3))
                if t > 3
                else z2
            )
            affected = ((first + second > 0) & (first + second < 2 * t)).sum(1)
            st[j, len(FEATURES) :] = [
                group,
                1000 * shift.sum(1) // (n * t),
                thin,
                ((first > 0) & (first < t)).sum(1) * 500 // n,
                affected * 500 // n,
                z1,
                z2,
                z3,
            ]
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
            d[side] -= increments(n, m, 1 - 2 * side, obs.astype(np.int32), amp * 32 + stake)
            x = d[side]
            edge |= ~seen & (x <= WIDTH - 1 + EPS) & (x >= -EPS) & (abs(x - np.rint(x)) < EPS)
        first += a[:, t]
        second += b[:, t]
        joint += a[:, t] & b[:, t]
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


def mapped(path: Outcomes, m: int, variant: int, allowance: tuple[int, int] = (0, 0)) -> Outcomes:
    np = import_module("numpy")
    if not variant and not any(allowance):
        return path
    x = path.features.copy()
    mode = x[:, len(FEATURES)]
    if any(allowance):
        signal = x[:, len(FEATURES) + 6].astype(np.int32) + x[:, 18]
        plain = (mode == 0) & (x[:, 16] > 48)
        no_change = plain & (x[:, 3] < -12) & (x[:, 15] - x[:, 18] <= 55)
        shift = plain & (x[:, 3] >= 0)
        left = allowance[0] * no_change * np.clip((9 * m - signal) * 100 // (8 * m), 0, 100)
        right = allowance[1] * shift * np.clip((signal - 18 * m) * 100 // (10 * m), 0, 100)
        x[:, 2] = np.maximum(0, x[:, 2] - (left + right) // 100)
    if not variant:
        return path._replace(features=x)
    x[:, 9] = (mode > 0) * m * 10
    x[:, 13] = (mode != 3) * m * 10
    if variant == 2:
        x[:, 18] = x[:, len(FEATURES) + 1]
        x[:, 19] = x[:, len(FEATURES) + 2]
    if variant >= 3:
        x[:, 18] = x[:, len(FEATURES) + 6]
        x[:, 19] = x[:, len(FEATURES) + 5]
        x[:, 21] = x[:, len(FEATURES) + 7]
    if variant == 4:
        x[:, 17] = np.maximum(0, x[:, 17] - np.maximum(x[:, 18], 0))
        x[:, 3] = 2 * x[:, 3] + (x[:, 18].astype(np.int32) - m * 10) * 32 // (m * 10)
    if variant == 5:
        x[:, 17] = np.maximum(0, x[:, 17] - np.maximum(x[:, 18], 0))
        x[:, 3] = np.where(mode == 1, 1, x[:, 3])
    if variant >= 6:
        raw = path.features
        baseline = raw[:, 15] - raw[:, 18]
        stable = x[:, len(FEATURES) + 3]
        if variant == 6:
            x[:, 17] = baseline
        elif variant == 7:
            x[:, 17] = stable
        elif variant == 8:
            x[:, 17] = (baseline + stable) // 2
        elif variant == 9:
            x[:, 17] = (baseline + x[:, 17]) // 2
        elif variant == 10:
            x[:, 17] = x[:, len(FEATURES) + 4]
        elif variant == 11:
            x[:, 17] = (2 * baseline + stable + x[:, 17]) // 4
    return path._replace(features=x)


def score_with(d: Design, old: Any, new: Any, p: Controller, checks: int = 8) -> tuple[Result, int]:
    np = import_module("numpy")
    if (d.tasks, d.points) != (p.tasks, p.points) or type(checks) is not int or checks < 0:
        raise ValueError("invalid design or check count")
    path = mapped(full(d, old, new, p.profile), p.points, p.variant, p.allowance)
    answer = prune(path, p.trees)
    audit = path.edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for i in np.flatnonzero(audit):
        s = State(p)
        for left, right in zip(old[i], new[i], strict=True):
            s.step_pairs(
                list(zip(left.astype(int).tolist(), right.astype(int).tolist(), strict=True))
            )
            if s.verdict != Verdict.INCONCLUSIVE:
                break
            # Vetoed and simultaneous crossings terminate before another
            # forecast is computed, so there is no retirement row to compare.
            if s.round in LOOKS and not path.edge[i] and not any(s.crossings):
                row = path.features[LOOKS.index(s.round), : len(FEATURES), i]
                if s.stat() != tuple(row):
                    raise ArithmeticError("predictable feature mismatch")
            if s.held:
                break
        v = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[s.verdict]
        exact = v, 1 + 2 * s.round
        if not path.edge[i] and (answer.verdict[i], answer.launches[i]) != exact:
            raise ArithmeticError(f"scalar mismatch on {d.name}, path {i}")
        answer.verdict[i], answer.launches[i] = exact
    return answer, int(audit.sum())
