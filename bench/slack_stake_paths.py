"""Aggregate unilateral histories for the small-effect hedge."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from arci.sparse import INITIAL
from bench.next_predict_paths import augment
from bench.night_stake import HORIZON, LOOKS
from bench.night_stake_paths import increment
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET


def encode(d: Design, old: Any, new: Any) -> Any:
    np = import_module("numpy")
    size, n = len(old), d.tasks
    if (
        not size
        or n not in (100, 200)
        or old.shape != (size, HORIZON, n)
        or new.shape != old.shape
        or new.dtype.kind != "b"
        or old.dtype.kind != "b"
    ):
        raise ValueError("complete binary panels required")
    data = np.zeros((HORIZON, 25, size), np.int32)
    x = np.zeros((size, n), np.int8)
    y = x.copy()
    losses = np.zeros(size, np.int32)
    gains = losses.copy()
    monitor = np.zeros(size, bool)
    control = old.sum(2, dtype=np.int16).cumsum(1, dtype=np.int32)

    def total(values: Any) -> Any:
        # Counts and within-arm variation are at most 200 * 10 * 10.
        return values.sum(1, dtype=np.int16)

    for t, row in enumerate(data):
        a, b = old[:, t], new[:, t]
        up = ~a & b
        down = a & ~b
        row[0], row[1] = total(down), total(up)
        if t >= 3:
            k = (t + 1) // 2
            monitor |= 5 * abs((t + 1) * control[:, k - 1] - k * control[:, t]) >= n * k * (
                t + 1 - k
            )
        row[11] = monitor
        if t:
            threshold = (t + 1) // 2 if t > 2 else t
            x0, xt, y0, yt = x == 0, x == t, y == 0, y == t
            gain = x0 & (y >= threshold)
            loss = xt & (y <= t - threshold)
            row[2:8] = [
                total(j) for j in (gain, loss, gain & down, gain & up, loss & down, loss & up)
            ]
            # The variance sum can reach 200 * 19^2, so widen before reducing.
            row[8] = t * (losses + gains) - np.square(x - y, dtype=np.int16).sum(1, dtype=np.int32)
            row[9], row[10] = losses, gains
            row[12] = total(x * (t - x))
            row[13] = total(y * (t - y))
            fixed_up = total(x0 & yt)
            fixed_down = total(xt & y0)
            net = fixed_down - fixed_up
            row[14:] = [
                fixed_up,
                fixed_down,
                total(gain * y),
                total(loss * (t - y)),
                total(xt) - total(yt) - net,
                total(x0) - total(y0) + net,
                total(~(x0 | xt | y0 | yt)),
                total(abs(x - y)),
                total(xt & (y == t - 1)),
                total((x == t - 1) & yt),
                total(xt & (2 * y >= t) & ~yt) - total(yt & (2 * x >= t) & ~xt),
            ]
        x += a
        y += b
        losses += row[0]
        gains += row[1]
    return data


def roll(n: int, m: int, data: Any, c: Any) -> tuple[Any, Any, Any, Any]:
    np = import_module("numpy")
    size = data.shape[-1]
    ds = np.array([np.full(size, TARGET - np.log(x / y) * SCALE) for x, y in INITIAL[n]])
    idxs = np.zeros((HORIZON, 2, size), np.int32)
    verdict = np.zeros(size, np.int8)
    times = np.full(size, HORIZON, np.int32)
    edge = np.zeros(size, bool)
    h = m * n // 100
    for t, row in enumerate(data):
        idx = np.ceil(ds).clip(0, 320).astype(np.int64)
        idxs[t] = idx
        active = times == HORIZON
        edge |= active & ((ds >= -EPS) & (ds <= 320 + EPS) & (abs(ds - np.rint(ds)) < EPS)).any(0)
        count = row[2] + row[3]
        certain = row[14] + row[15]
        repeat = (t - 1) * (row[9] + row[10]) - row[8]
        signal = (count >= h) & (2 * repeat >= t * (t - 1) * h)
        stable = certain >= h
        if t < 2:
            amp = np.where(count >= c.trigger * h, c.warm, 0)
        else:
            freq = (100 * (row[16] + row[17])) // np.maximum(1, t * count)
            amp = np.where(signal, np.minimum(100, freq + np.where(stable, c.adjust, -8)), 0)
        tau = n * max(1, t * (t - 1))
        raw = (1000 * row[8] + tau // 2) // tau
        control = (2000 * row[12] + tau // 2) // tau
        for i in (0, 1):
            if t == 0:
                a = np.full(size, c.first + c.plus * i)
            elif t == 1:
                a = np.where(count >= c.trigger * h, c.second, c.plain + i * c.plus)
            else:
                prior = c.prior + 10 * m * i
                var = np.maximum(10, ((t - 1) * raw + c.shrink * prior) // (t - 1 + c.shrink))
                var = np.maximum(
                    10, (var * (100 - c.pool) + c.pool * (control + 5 * m + 10 * m * i)) // 100
                )
                z = idx[i]
                scale = 177446 * z * z // ((z + c.tail) * n * var * (HORIZON - t))
                hedge = np.sqrt(scale).astype(np.int64)
                growth = 640 * m // var
                boost = c.boost + (c.block if i else 0) + c.slope * (10 - t)
                s = ((hedge * (100 - c.mix) + growth * c.mix) * boost + 5000) // 10000
                a = np.minimum(np.where(amp > 50, c.guarded, c.cap), np.maximum(s, 1))
            ds[i] -= increment(n, m, 1 - 2 * i, row, a, amp / 100, c.floor)
        if not np.isfinite(ds).all():
            raise ArithmeticError("invalid hedge")
        edge |= active & (abs(ds) <= EPS).any(0)
        left, right = ds <= 0
        verdict[active & left & ~right & ~row[11].astype(bool)] = 1
        verdict[active & right & ~left] = -1
        times[active & (left | right)] = t + 1
    return verdict, times, idxs, edge


def features(n: int, m: int, data: Any, idx: Any) -> Any:
    np = import_module("numpy")
    xs = augment(n, m, data, idx)
    result = []
    for j, t in enumerate(LOOKS):
        row = data[t]
        r = xs[j]
        z = t * n * m
        fixed = (100 * (row[14] + row[15]) // (n * m)).clip(0, 8)
        down = (400 * row[18] // z).clip(-16, 32)
        up = (400 * row[19] // z).clip(-16, 32)
        net = (4 * (100 * (row[9] - row[10]) - z) // z).clip(-24, 24)
        slack = idx[t, 1] - idx[t, 0]
        closer = np.minimum(*idx[t])
        lead = r[6] // 16
        both = np.maximum(0, np.minimum(idx[t, 0], idx[t, 1]) - 150) // 5
        var = r[3] + 12
        shift = (r[24] >= 12).astype(np.int32)
        rare = np.minimum(32, 600 * row[22] // z)
        contrast = (600 * (row[22] - row[23]) // z).clip(-16, 32)
        sparse_change = (600 * row[24] // z).clip(-16, 32)
        result.append(
            [
                fixed * 4,
                down,
                up,
                np.abs(up),
                np.abs(down),
                np.minimum(32, 400 * row[20] // z),
                net,
                abs(net),
                np.maximum(-net, 0),
                np.minimum(24, abs(slack) // 8),
                both,
                (closer - 160) * lead // 4,
                np.maximum(0, 12 - var) * np.maximum(0, 4 - abs(net)) // 2,
                (var - 12) * np.maximum(0, 4 - abs(net)) // 2,
                np.minimum(32, (100 * row[21] // z)),
                (var - 12) * shift,
                net * shift,
                np.maximum(0, 24 - abs(slack) // 4),
                np.clip(idx[t, 0] // 5 - 32, -24, 24),
                np.clip(idx[t, 1] // 5 - 32, -24, 24),
                rare,
                contrast,
                abs(contrast),
                contrast * lead,
                np.maximum(0, 8 - rare),
                (row[22] == 0) * 16,
                sparse_change,
                abs(sparse_change),
                abs(sparse_change - 8),
                np.maximum(0, 12 - abs(sparse_change)) * (fixed < 2),
            ]
        )
    return np.concatenate((xs, np.array(result, np.int32)), axis=1)
