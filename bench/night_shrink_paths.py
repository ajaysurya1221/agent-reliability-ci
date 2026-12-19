"""Compressed complete-label simulation with replay through the rational kernel."""

from __future__ import annotations

from importlib import import_module
from math import log
from typing import Any, NamedTuple

from arci.schema import Verdict
from arci.sparse import INITIAL
from bench.centered_worlds import Result
from bench.night_shrink import Config, Policy, Q, State, weights
from bench.sparse_arrays import Design
from bench.v8_paths import EPS, SCALE, TARGET


class Frame(NamedTuple):
    rows: Any
    index: Any
    counts: Any
    variance: Any
    signal: Any
    gap: Any
    veto: Any
    flicker: Any


class Walk(NamedTuple):
    verdict: Any
    launches: Any
    edge: Any
    distance: Any
    left: Any
    right: Any


def prepare(d: Design, old: Any, new: Any) -> list[Frame]:
    np = import_module("numpy")
    reps, n = len(old), d.tasks
    if (
        not reps
        or old.shape != (reps, 20, n)
        or old.shape != new.shape
        or old.dtype.kind != "b"
        or new.dtype.kind != "b"
    ):
        raise ValueError("expected complete Boolean panels")
    # At each look compress tasks with the same signed past statistic.
    # Outcome counts in each bucket are used only after the stakes are chosen.
    rep = np.arange(reps, dtype=np.int32)[:, None]
    hist = np.zeros((reps, n), np.int16)
    baseline = np.zeros_like(hist)
    seen = np.zeros(reps, np.int32)
    losses, gains = [np.zeros_like(seen) for _ in range(2)]
    old_total = old.sum(2, dtype=np.int32).cumsum(axis=1, dtype=np.int32)
    flag = np.zeros(reps, bool)
    frames = []
    for t in range(20):
        r = t + 1
        total = losses + gains
        residual = total
        if t > 1:
            residual = total - np.maximum(0, (hist * hist).sum(1, dtype=np.int32) - total) // (
                t - 1
            )
        gap = np.abs(100 * (losses - gains) - n * t * d.points)
        yes = old[:, t]
        delta = new[:, t].astype(np.int16) - yes
        key = np.where((baseline == 0) | (baseline == t), hist, t + 1)
        m = 2 * t + 2
        groups = ((m * rep + key + t) * 3 + delta + 1).ravel()
        counts = np.bincount(groups, minlength=reps * m * 3).reshape(reps, m, 3)
        rows, idx = np.nonzero(counts.any(2))
        if r >= 4:
            left = r // 2
            flag = flag | (
                5 * np.abs(r * old_total[:, left - 1] - left * old_total[:, t])
                >= n * left * (r - left)
            )
        frames.append(
            Frame(
                rows.astype(np.int32),
                (idx - t).astype(np.int16),
                counts[rows, idx].astype(np.int32),
                residual,
                total - residual,
                gap,
                flag,
                (baseline * (t - baseline)).sum(1, dtype=np.int32),
            )
        )
        losses += (delta < 0).sum(1, dtype=np.int32)
        gains += (delta > 0).sum(1, dtype=np.int32)
        baseline += yes
        hist += delta
    return frames


def increment(n: int, points: int, sign: int, frame: Frame, scores: Any, stake: Any) -> Any:
    np = import_module("numpy")
    reps = len(stake)
    base = 1 - sign * points / 100
    x = scores * sign
    rows = frame.rows
    count = frame.counts
    size = count[:, 0] + count[:, 1] + count[:, 2]

    def grouped(a: Any) -> Any:
        return np.bincount(rows, weights=a, minlength=reps)

    # Projection in signed units. Recompute the shift among coordinates
    # whose upper bound isn't active yet until no further coordinate pins.
    top = base * (32 / np.maximum(1, stake) - 1)
    x = np.where(stake[rows] == 32, 0.0, x)
    shift = grouped(size * x) / n
    limit = top[rows]
    for _ in range(42):
        pin = x - shift[rows] > limit + 1e-13
        if not np.any(pin):
            break
        bound = grouped(pin * size)
        nxt = (grouped(np.where(pin, 0, size * x)) + bound * top) / (n - bound)
        if np.max(np.abs(shift - nxt)) < 1e-13:
            shift = nxt
            break
        shift = nxt
    else:
        raise ArithmeticError("projection failed")
    y = np.minimum(limit, x - shift[rows])
    a = stake[rows] / (64 * base)
    shared = a * (sign * points / 100 - y)
    return (
        grouped(
            count[:, 0] * np.log1p(shared - sign * a)
            + count[:, 1] * np.log1p(shared)
            + count[:, 2] * np.log1p(shared + sign * a)
        )
        * SCALE
    )


def walk(d: Design, frames: list[Frame], p: Policy) -> Walk:
    np = import_module("numpy")
    n, m, reps = d.tasks, d.points, len(frames[0].gap)
    if (n, m) != p.design:
        raise ValueError("wrong simulation design")
    c = p.config
    distances = np.array([np.full(reps, TARGET - log(a / b) * SCALE) for a, b in INITIAL[n]])
    edge = np.zeros(reps, bool)
    verdict = np.zeros(reps, np.int8)
    launches = np.ones(reps, np.int16)
    active = np.ones(reps, bool)
    trace = np.zeros((p.limit, 2, reps), np.int16)
    for t, f in enumerate(frames):
        if not active.any():
            break
        index = np.ceil(distances).clip(0, 320).astype(np.int32)
        trace[t] = index
        flicker = f.index == t + 1
        ix = np.where(flicker, 0, np.abs(f.index))
        prediction = np.asarray(p.shifts[t])[ix]
        if c.selective:
            strong = 10000 * f.signal >= c.selective * n * m * t
            prediction = np.where(
                strong[f.rows], prediction, np.asarray(weights(512, c.atom)[t])[ix]
            )
        scores = prediction * np.sign(f.index) / Q
        for i, scale in enumerate((c.pass_scale, c.block_scale)):
            units = 100 * f.variance + c.prior * n * (6 + i * m)
            suggested = (64 * m * n * (t + c.prior) * scale + 50 * units) // (100 * units)
            needed = 7 * c.boost * index[i] // (5 * n * m * (p.limit - t))
            cap = np.where(10000 * f.signal >= c.signal * n * m * t, c.ceiling, 32)
            if c.taper:
                close = np.sqrt(17745 * index[i] * (t + c.prior) // (units * (p.limit - t))).astype(
                    np.int32
                )
                suggested = ((100 - c.taper) * suggested + c.taper * close + 50) // 100
            stake = np.minimum(np.maximum(suggested, needed).clip(1, 32), cap)
            if not t:
                stake[:] = c.first_b if i else c.first_p
            if c.warm and t == 1:
                stake[:] = c.warm + 3 * i
            offsets = (1 - 2 * i) * c.hedge * flicker
            if c.uncertain:
                offsets = offsets + np.where(
                    ix != 0, (1 - 2 * i) * c.hedge * (Q - prediction) // Q, 0
                )
            distances[i] -= increment(n, m, 1 - 2 * i, f, scores - offsets / Q, stake)
            edge |= (
                active
                & (distances[i] <= 320 + EPS)
                & (distances[i] >= -EPS)
                & (abs(distances[i] - np.rint(distances[i])) < EPS)
            )
        launches += 2 * active
        a, b = distances <= 0
        verdict[active & a & ~b & ~f.veto] = 1
        verdict[active & b & ~a] = -1
        active &= ~(a | b)
    return Walk(verdict, launches, edge, trace.min(1), trace[:, 0], trace[:, 1])


class Features(NamedTuple):
    volatility: Any
    quiet: Any
    risk: Any
    signal: Any
    separation: Any


def features(d: Design, frames: list[Frame]) -> Features:
    np = import_module("numpy")
    t = np.arange(20, dtype=np.int32)[:, None]
    pairs = np.maximum(1, d.tasks * t)
    volatility = (
        100 * np.stack([f.flicker for f in frames]) // np.maximum(1, pairs * (t - 1)) - 5
    ).clip(0, 10)
    quiet = np.maximum(
        0, 10 - 400 * np.stack([f.flicker for f in frames]) // np.maximum(1, pairs * (t - 1))
    )
    risk = np.minimum(15, 100 * np.stack([f.variance for f in frames]) // pairs) - 5
    signal = np.minimum(8, 200 * np.stack([f.signal for f in frames]) // (pairs * d.points))
    separation = np.minimum(20, 10 * np.stack([f.gap for f in frames]) // (pairs * d.points)) - 10
    return Features(*(a.astype(np.int16) for a in (volatility, quiet, risk, signal, separation)))


def priority(run: Walk, x: Features, c: Config) -> Any:
    np = import_module("numpy")
    t = np.arange(20, dtype=np.int16)[:, None]
    distance = np.minimum(run.left, run.right + c.bias)
    value = (
        distance
        + c.decay * (t - c.start)
        + c.instability * x.volatility
        + c.risk * x.risk
        + c.persistence * x.signal
        - c.separation * x.separation
        + c.interior * np.maximum(0, c.knot - 10 - x.separation)
        + c.stability * x.quiet
        + c.guard * x.quiet * np.maximum(0, -2 - x.separation)
    )
    return np.where(t >= c.start, value, -10000)


def stopped(d: Design, frames: list[Frame], run: Walk, c: Config) -> Result:
    np = import_module("numpy")
    times = np.arange(20, dtype=np.int32)[:, None]
    stop = (times >= c.start) & (run.distance > c.threshold - c.decay * (times - c.start))
    if c.dynamic:
        stop = priority(run, features(d, frames), c) > c.threshold
    if c.gap:
        gaps = np.stack([f.gap for f in frames])
        stop |= (times >= c.gate) & (100 * gaps <= d.tasks * d.points * times * c.gap)
    last = np.minimum(run.launches, np.where(stop, 2 * times + 1, 41).min(0)).astype(np.int16)
    verdict = np.where(last == run.launches, run.verdict, 0).astype(np.int8)
    return Result(verdict, last)


def exact(d: Design, old: Any, new: Any, c: Config) -> tuple[int, int]:
    s = State(d.tasks, d.points, c)
    for a, b in zip(old, new, strict=True):
        s.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
        if s.held or s.verdict != Verdict.INCONCLUSIVE:
            break
    return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[s.verdict], 1 + 2 * s.round


def evaluate(d: Design, old: Any, new: Any, p: Policy, checks: int = 8) -> tuple[Result, int]:
    if type(checks) is not int or checks < 0:
        raise ValueError("invalid audit count")
    np = import_module("numpy")
    frames = prepare(d, old, new)
    run = walk(d, frames, p)
    result = stopped(d, frames, run, p.config)
    audit = run.edge.copy()
    if checks:
        audit[np.linspace(0, len(old) - 1, min(checks, len(old)), dtype=int)] = True
    for i in np.flatnonzero(audit):
        value = exact(d, old[i], new[i], p.config)
        if not run.edge[i] and value != (result.verdict[i], result.launches[i]):
            raise ArithmeticError(f"night-shrink scalar disagreement at {d.name} draw {i}")
        result.verdict[i], result.launches[i] = value
    return result, int(audit.sum())
