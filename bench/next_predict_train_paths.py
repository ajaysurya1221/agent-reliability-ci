"""Replay the exploratory priors and collect histories before retirement.

Keep each full trajectory to the first crossing or round 20. Reusing that
trajectory for different continuation rules is valid only because retirement
does not otherwise alter the stakes or forecasts.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from typing import Any

from arci.sparse import INITIAL
from bench import night_stress
from bench.centered_confirmation import boundary
from bench.centered_worlds import panel_array
from bench.next_predict import UNIT, Q, beta
from bench.next_predict_paths import Frame, augment, increment, prepare_both
from bench.night_eval_cells import cells
from bench.night_stake import HORIZON, Config
from bench.night_stake_train import Bank, Trace
from bench.sparse_arrays import Design
from bench.tuned.archive import dump
from bench.v8_paths import SCALE, TARGET
from bench.v21_compare import Job, sources
from bench.v21_worlds import generate

Row = dict[str, Any]


@dataclass(frozen=True)
class Model:
    mode: int = 2
    odds: int = 6
    atom: int = 80
    hedge: int = 100
    strength: int = 100
    threshold: int = 40
    first: int = 38
    radius: int = 0
    concentration: int = 10
    # Inert fields retained for matching the original per-trial records.
    correction: int = 0
    slope: int = 100


@lru_cache(maxsize=512)
def table(odds: int, atom: int, concentration: int, first: int) -> tuple[Any, ...]:
    """Map completed data keys to directional mean and variance in Q units."""
    rows = []
    for t in range(HORIZON):
        bands = []
        for kind in range(4):
            vals = []
            for key in range(-t, 2 * t + 2):
                directional = abs(key) <= t and key != 0
                k = abs(key) if abs(key) <= t else key - t - 1
                mu = F(0)
                v = (
                    F((2 * k + 1) * (4 * t - 2 * k + 1), 2 * (2 * t + 1) * (2 * t + 2))
                    if k
                    else F(0)
                )
                if directional and kind:
                    center = (2, 3, 4)[kind - 1]
                    fixed = atom if kind == 3 else 0
                    a = concentration * center // 2 if kind < 3 else 8
                    b = 2 * concentration - a if kind < 3 else 2
                    w0 = 100 * odds * beta(1, 1, k, 2 * t - k)
                    w1 = (100 - fixed) * beta(a, b, k, t - k)
                    w2 = F(fixed * int(k == t))
                    den = w0 + w1 + w2
                    mu = (w1 * F(2 * k + a, 2 * t + a + b) + w2) / den
                    if t == 1:
                        mu = F(first, 100)
                    v = mu * (1 - mu) + v * w0 / den
                vals.append((round(Q * mu) * (1 if key >= 0 else -1), round(Q * v)))
            bands.append(tuple(vals))
        rows.append(tuple(bands))
    return tuple(rows)


def regimes(n: int, m: int, t: int, row: Any, c: Model) -> tuple[Any, Any]:
    np = import_module("numpy")
    count = row[2] + row[3]
    active = 100 * count >= 2 * m * n
    if t < 2:
        return np.where(100 * count >= 4 * m * n, 3, 0), active
    effect = (t - 1) * (row[9] + row[10]) - row[8]
    evidence = 10000 * effect >= c.threshold * n * m * t * (t - 1)
    excess = np.maximum(row[13] - row[12], 0)
    # Estimate a common flip probability from repeat counts and excess
    # candidate variation. Low values favor an intermittent alternative.
    kind = np.where(3 * effect < 5 * excess, 1, np.where(effect < 6 * excess, 2, 3))
    if c.mode == 0:
        kind = np.full_like(kind, 3)
    elif c.mode == 1:
        kind = np.where(evidence, 3, 0)
    elif c.mode == 2:
        kind = np.where(evidence, kind, 0)
    elif c.mode == 3:
        kind = np.where(active, 3, 0)
    elif c.mode == 4:
        kind = np.where(active, kind, 0)
    elif c.mode == 5:
        kind = np.where(evidence, 1, 0)
    elif c.mode == 6:
        kind = np.where(evidence, kind, 1)
    return kind, evidence if c.radius else active


def roll(
    n: int, m: int, data: Any, frames: list[Frame], rule: Config, c: Model
) -> tuple[Any, Any, Any]:
    np = import_module("numpy")
    table0 = table(c.odds, c.atom, c.concentration, c.first)
    reps = data.shape[2]
    dist = np.array([np.full(reps, TARGET - np.log(x / y) * SCALE) for x, y in INITIAL[n]])
    verdict = np.zeros(reps, np.int8)
    times = np.full(reps, HORIZON, np.int32)
    ds = np.zeros((HORIZON, 2, reps), np.int32)
    for t, (row, f) in enumerate(zip(data, frames, strict=True)):
        idx = np.ceil(dist).clip(0, 320).astype(np.int32)
        ds[t] = idx
        kind, active = regimes(n, m, t, row, c)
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
            z = 64 * c.strength * pred[:, 0] - sign * c.hedge * a[f.row] * pred[:, 1]
            dist[i] -= increment(n, m, sign, f, z / UNIT, a, rule.floor)
        if not np.isfinite(dist).all():
            raise ValueError("invalid growth")
        live = times == HORIZON
        x, y = dist <= 0
        verdict[live & x & ~y & ~row[11].astype(bool)] = 1
        verdict[live & y & ~x] = -1
        times[live & (x | y)] = t + 1
    return verdict, times, ds


def suite(
    n: int, m: int, reps: int, synth: int = 0, stress: int = 0, mixed: bool = True
) -> list[Row]:
    rows = cells(reps, max(2, synth))
    extra = night_stress.grid(dict(cells=rows), stress) if stress else []
    return [
        row
        for row in rows
        if (row["n"], row["m"]) == (n, m)
        and (synth or row["stage"] not in ("synthetic", "heterogeneous"))
    ] + [
        dict(row, stage="stress", target=None)
        for row in extra
        if (row["n"], row["m"]) == (n, m) and (mixed or row["layout"] != "mixture50")
    ]


def paired(r: dict[str, Any], domain: str) -> tuple[Job, Any, Any]:
    np = import_module("numpy")
    if not domain.startswith("next-predict-dev-"):
        raise ValueError("development seeds only")
    d = Design(r["source"], r["n"], r["m"])
    stage, layout, shape, reps = r["stage"], r["layout"], r["shape"], r["reps"]
    key = dump([domain, stage, layout, d.name, shape])
    rng = np.random.default_rng(int.from_bytes(sha256(key).digest(), "big"))
    if stage == "stress":
        a, b = night_stress.draw(r, night_stress.panel(d.cell, d.tasks), rng, reps)
        shape = layout + "/" + shape
    elif stage == "heterogeneous":
        a, b = boundary(d, rng, reps)
    else:
        src = None if stage == "synthetic" else panel_array(sources()[d.cell].subset(d.tasks))
        a, b = generate(d, shape, src, rng, reps)
    a.flags.writeable = b.flags.writeable = False
    return Job(stage, d, shape, r["target"], reps), a, b


def packed(n: int, m: int, domain: str, rows: list[dict[str, Any]]) -> tuple[Bank, list[Frame]]:
    np = import_module("numpy")
    summary = []
    parts = []
    count = 0
    jobs = []
    for row in rows:
        j, a, b = paired(row, domain)
        jobs.append(j)
        block, f = prepare_both(j.d, a, b)
        summary.append(block)
        for frame in f:
            frame.row[:] += count
        count += j.reps
        parts.append(f)
    sizes = np.array([j.reps for j in jobs])
    origin = np.repeat(np.arange(len(jobs)), sizes)
    targets = np.repeat([j.target or 2 for j in jobs], sizes)
    bank = Bank((n, m), jobs, sizes, origin, targets, np.concatenate(summary, axis=2))
    frames = [
        Frame(*(np.concatenate([f[t][k] for f in parts]) for k in range(3))) for t in range(20)
    ]
    return bank, frames


def build(n: int, m: int, c: Model, rule: Config, domain: str, cells: list[Row]) -> Trace:
    np = import_module("numpy")
    jobs = []
    features = []
    times = []
    correct = []
    batch = []
    count = 0
    for idx, row in enumerate(cells):
        count += row["reps"]
        batch.append(row)
        if count < 10000 and idx + 1 < len(cells):
            continue
        b, frames = packed(n, m, domain, batch)
        out, tm, d = roll(n, m, b.raw, frames, rule, c)
        jobs.extend(b.cases)
        features.append(augment(n, m, b.raw, d))
        times.append(tm)
        correct.append(out == b.targets)
        print((n, m), "training sample", idx + 1, len(cells), flush=True)
        batch = []
        count = 0
    sizes = np.array([j.reps for j in jobs])
    origin = np.repeat(np.arange(len(jobs)), sizes)
    target = np.repeat([j.target or 2 for j in jobs], sizes)
    bank = Bank((n, m), jobs, sizes, origin, target, None)
    return Trace(
        bank, np.concatenate(features, axis=2), np.concatenate(times), np.concatenate(correct)
    )
