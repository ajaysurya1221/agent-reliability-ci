"""Fast simulation of the time-varying research stake, with exact edge replay."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from arci.schema import Verdict
from arci.sparse import INITIAL
from bench.centered_worlds import Result
from bench.night_stake import HORIZON, LOOKS, Config, policy, state
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET


def prepare(d: Design, old: Any, new: Any) -> Any:
    np = import_module("numpy")
    r, n = len(old), d.tasks
    if (
        not r
        or old.shape != (r, HORIZON, n)
        or old.shape != new.shape
        or old.dtype.kind != "b"
        or new.dtype.kind != "b"
    ):
        raise ValueError("complete binary panels required")
    h = np.zeros((r, n), np.int16)
    down = np.zeros(r, np.int32)
    up = down.copy()
    data = []
    monitor = np.zeros(r, bool)
    successes = old.sum(2).cumsum(1)
    control = np.zeros((r, n), np.int16)
    for t in range(HORIZON):
        k = (t + 1) // 2
        if t >= 3:
            monitor = monitor | (
                5 * abs((t + 1) * successes[:, k - 1] - k * successes[:, t]) >= n * k * (t + 1 - k)
            )
        u, v = 2 * h > t, 2 * h < -t
        lo, hi = old[:, t] & ~new[:, t], new[:, t] & ~old[:, t]
        loss, gain = lo.sum(1), hi.sum(1)
        var = t * (down + up) - np.square(h, dtype=np.int32).sum(1)
        variation = (control * (t - control)).sum(1)
        other = ((control + h) * (t - control - h)).sum(1)
        data.append(
            np.array(
                [
                    loss,
                    gain,
                    u.sum(1),
                    v.sum(1),
                    (u & lo).sum(1),
                    (u & hi).sum(1),
                    (v & lo).sum(1),
                    (v & hi).sum(1),
                    var,
                    down,
                    up,
                    monitor,
                    variation,
                    other,
                ],
                np.int32,
            )
        )
        control += old[:, t]
        h += hi.astype(np.int16) - lo
        down, up = down + loss, up + gain
    return np.array(data)


def increment(n: int, p: int, s: int, counts: Any, a: Any, amp: Any, floor: int) -> Any:
    np = import_module("numpy")
    loss, gain, pos, neg, pl, pg, nl, ng = counts[:8]
    if s < 0:
        pos, neg, pl, pg, nl, ng = neg, pos, nl, ng, pl, pg
    base = 1 - s * p / 100
    top = base * ((64 - floor) / a - 1)
    center = amp * (neg - pos) / n
    mid = np.minimum(
        top, np.where(center + amp > top, (amp * neg - top * pos) / np.maximum(n - pos, 1), center)
    )
    plus = np.minimum(top, center + amp)
    minus = np.where(neg, -(pos * plus + (n - pos - neg) * mid) / np.maximum(neg, 1), 0.0)
    q = a / (64 * base)

    def group(k: Any, down: Any, up: Any, x: Any) -> Any:
        z = q * (s * p / 100 - x)
        return down * np.log1p(z - s * q) + up * np.log1p(z + s * q) + (k - down - up) * np.log1p(z)

    return SCALE * (
        group(pos, pl, pg, plus)
        + group(neg, nl, ng, minus)
        + group(n - pos - neg, loss - pl - nl, gain - pg - ng, mid)
    )


def roll(n: int, p: int, data: Any, c: Config) -> tuple[Any, Any, Any, Any]:
    np = import_module("numpy")
    weight, floor, boost, k0, k1, amp, cap, shrink, conserve = (
        c.weight,
        c.floor,
        c.boost,
        c.k0,
        c.k1,
        c.amp,
        c.cap,
        c.shrink,
        c.conserve,
    )
    size = data.shape[-1]
    ds = np.array([np.full(size, TARGET - np.log(a / b) * SCALE) for a, b in INITIAL[n]])
    outcomes = np.zeros(size, np.int8)
    times = np.full(size, 20, np.int32)
    dist = []
    edge = np.zeros(size, bool)
    for t, row in enumerate(data):
        index = np.ceil(ds).clip(0, 320).astype(np.int32)
        dist.append(index)
        edge |= ((ds >= -EPS) & (ds <= 320 + EPS) & (abs(ds - np.rint(ds)) < EPS)).any(0)
        v = row[8]
        tau = max(1, t * (t - 1))
        raw = (1000 * v + tau * n // 2) // (tau * n)
        ct = row[2] + row[3]
        active = ct >= 2 * p * n // 100
        for i in [0, 1]:
            s = 1 - 2 * i
            prior = 50 + np.where(active, 0, 20 * p * i)
            var = np.maximum(10, ((t - 1) * raw + shrink * prior) // max(1, t - 1 + shrink))
            if t < 2:
                stake = np.full(size, (k0 if not t else k1) + (4 if i else 0))
                amplitude = 0 if not t else np.where(ct >= 4 * p * n / 100, 0.375, 0.0)
            else:
                kelly = 640 * p // var
                terminal = np.sqrt(
                    (133000 * index[i]) // (var * n * (HORIZON - t)).astype(np.int64)
                ).astype(int)
                stake = ((kelly * weight + terminal * (100 - weight)) * boost + 5000) // 10000
                if conserve:
                    stake = np.minimum(stake, np.where(active, conserve, cap))
                stake = stake.clip(2, cap)
                amplitude = np.where(active, amp / 100, 0)
            ds[i] -= increment(n, p, s, row, stake, amplitude, floor)
        if not np.isfinite(ds).all():
            raise ArithmeticError("nonfinite simulated wealth")
        # The terminal crossing has no subsequent action lookup. Include
        # both directions here even when the current round is the last.
        edge |= (abs(ds) <= EPS).any(0)
        upper, lower = ds <= 0
        live = times == 20
        outcomes[live & upper & ~lower & ~row[11].astype(bool)] = 1
        outcomes[live & lower & ~upper] = -1
        times[live & (upper | lower)] = t + 1
    return outcomes, times, np.array(dist), edge


def predictors(n: int, m: int, data: Any, dist: Any) -> Any:
    np = import_module("numpy")
    res = []
    for t in LOOKS:
        pos, neg = data[t, 2:4]
        v, loss, gain = data[t, 8:11]
        tau = t * (t - 1) * n
        raw = (1000 * v + tau // 2) // tau
        scale = t * m * n
        offset = abs((loss - gain) * 100 - scale)
        gap = np.minimum(32, 16 * offset // scale)
        noise = np.minimum(32, raw // 5)
        flips = np.minimum(32, 400 * (pos + neg) // (m * n))
        unbalanced = np.minimum(16, 400 * abs(pos - neg) // (m * n))
        d0, d1 = dist[t]
        lead = (d1 < d0).astype(np.int32)
        near = np.minimum(d0, d1)
        v0 = np.minimum(32, 400 * data[t, 12] // tau)
        low = np.maximum(0, 12 - noise)
        asymmetry = (400 * (data[t, 13] - data[t, 12]) // tau).clip(-16, 16)
        skew = (400 * (neg - pos) // (n * m)).clip(-16, 16)
        res.append(
            [
                np.full(len(raw), 16),
                (176 - near) // 4,
                gap - 12,
                noise - 12,
                flips,
                unbalanced,
                16 * lead,
                (noise - 12) * lead,
                np.minimum(32, 400 * gain // (n * t)) - 12,
                low,
                low * lead,
                np.minimum(16, v0) - 8,
                np.minimum(24, np.maximum(0, v0 - 16)),
                np.maximum(0, 10 - gap),
                (flips - unbalanced) * lead,
                np.maximum(0, 16 - flips),
                asymmetry,
                abs(asymmetry),
                skew,
                np.minimum(16, v0) * lead,
                np.maximum(0, 10 - gap) * lead,
                (noise - 12) * (flips < 8),
                (gap - 12) * (flips < 8),
                (gap - 12) * (noise < 10),
            ]
        )
    return np.array(res, np.int32)


def evaluate(d: Design, old: Any, new: Any, checks: int) -> tuple[Result, int]:
    if type(checks) is not int or checks < 0:
        raise ValueError("invalid audit size")
    np = import_module("numpy")
    n, m = d.tasks, d.points
    p = policy(n, m)
    data = prepare(d, old, new)
    verdict, times, dist, edge = roll(n, m, data, p.config)
    features = predictors(n, m, data, dist)
    cut = np.asarray(p.cuts, np.int32)[:, None, :] @ features
    stop = np.where(cut[:, 0] < 0, np.asarray(LOOKS)[:, None], HORIZON).min(0)
    verdict[stop < times] = 0
    launches = 1 + 2 * np.minimum(stop, times)
    audit = edge.copy()
    audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for j in np.flatnonzero(audit):
        st = state(n, m)
        for a, b in zip(old[j], new[j], strict=True):
            st.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
            if st.held or st.verdict != Verdict.INCONCLUSIVE:
                break
        actual = (
            {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[st.verdict],
            1 + 2 * st.round,
        )
        if not edge[j] and actual != (verdict[j], launches[j]):
            raise ArithmeticError(f"exact audit failed at draw {j}")
        verdict[j], launches[j] = actual
    return Result(verdict, launches), int(audit.sum())
