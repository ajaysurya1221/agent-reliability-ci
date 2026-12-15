"""Stake schedule screen on empirical panels using an optimistic power frontier.

For each cell, estimate correct decisions at a common mean exposure by
interpolating adjacent cutoffs of an identical distance schedule. Its
cell-specific oracle intercept is a selection surrogate. It is never used
when scoring a deployment path. Actual continuation uses prefix features.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
from importlib import import_module
from math import log
from pathlib import Path
from random import Random
from typing import Any, NamedTuple

from arci import sparse
from bench.centered_worlds import panel_array, seed
from bench.night_stop_model import BINS, FEATURES, HORIZON, LOOKS, WIDTH, Profile, table
from bench.night_stop_paths import Capture, full
from bench.night_stop_paths import Path as Trajectory
from bench.night_stop_train import Batch
from bench.tuned.archive import write
from bench.v8_paths import SCALE, TARGET, increments
from bench.v21 import REGIMES
from bench.v21_compare import Job, jobs, sources
from bench.v21_worlds import generate

BASE = Profile()
RATES = (70, 80, 90, 100, 110, 120, 130, 140)


class Pack(NamedTuple):
    cells: list[Job]
    spec: Profile
    capt: Capture
    stats: Any
    shifts: tuple[Any, Any]
    counts: Any
    launch_base: Any
    truth: Any
    starts: Any
    sizes: Any
    groups: Any


def sample(n: int, m: int, spec: Profile, domain: str, reps: int, synth: int = 0) -> Pack:
    np = import_module("numpy")
    work = [
        j
        for j in jobs(reps, max(1, synth))
        if (j.d.tasks, j.d.points) == (n, m) and (synth or j.stage != "synthetic")
    ]
    size = sum(j.reps for j in work)
    capt = Capture(
        np.empty((HORIZON, 8, size), np.uint8),
        np.empty((HORIZON, 2, size), np.uint8),
        np.empty((HORIZON, size), bool),
    )
    stats = np.empty((len(LOOKS), len(FEATURES), size), np.int16)
    cursor = 0
    for j in work:
        d = j.d
        p = None if j.stage == "synthetic" else panel_array(sources()[d.cell].subset(n))
        rng = np.random.default_rng(seed(d, j.shape, "night-stop-" + domain))
        for k in range(0, j.reps, 1000):
            count = min(1000, j.reps - k)
            part = slice(cursor, cursor + count)
            cut = Capture(*(v[..., part] for v in capt))
            a, b = generate(d, j.shape, p, rng, count)
            stats[..., part] = full(d, a, b, spec, cut).features
            cursor += count
    code = np.zeros(capt.monitors.shape, np.uint64)
    for group in range(8):
        code = (code << 8) + capt.counts[:, group]
    values, idx = np.unique(code, return_inverse=True)
    ids = idx.reshape(code.shape)
    second, ids[1] = np.unique(code[1], return_inverse=True)
    ids[1] += len(values)
    encoded = np.concatenate((values, second))
    c = np.stack([(encoded >> (8 * (7 - j))) & 255 for j in range(8)]).astype(np.int32)

    def effects(sign: int) -> Any:
        result = np.empty((len(encoded), 97))
        for i in range(0, len(encoded), 2048):
            sub = slice(i, i + 2048)
            result[sub] = increments(
                n,
                m,
                sign,
                c[:, sub, None],
                np.arange(97)[None, :],
                (np.arange(i, min(i + 2048, len(encoded))) >= len(values))[:, None],
            )
        return result

    launch_base = np.array(
        [np.full(size, TARGET - log(a / b) * SCALE) for a, b in sparse.INITIAL[n]]
    )
    sizes = np.array([j.reps for j in work])
    starts = np.cumsum(sizes) - sizes
    groups = np.repeat(np.arange(len(sizes)), sizes)
    truth = np.repeat(np.array([j.target or 2 for j in work]), sizes)
    return Pack(
        work,
        spec,
        capt,
        stats,
        (effects(1), effects(-1)),
        ids.astype(np.int32),
        launch_base,
        truth,
        starts,
        sizes,
        groups,
    )


@lru_cache(maxsize=16)
def base_table(n: int, m: int, mode: int) -> Any:
    np = import_module("numpy")
    raw = table(n, m, Profile(interpolate=mode)).data
    return np.frombuffer(raw, dtype=np.uint8).reshape(HORIZON, 2, REGIMES, WIDTH)


@lru_cache(maxsize=64)
def transform(scale: int, kind: int) -> Any:
    np = import_module("numpy")
    raw = np.arange(97)
    group = kind if kind else (raw - 1) // 32
    stake = np.clip((((raw - 1) % 32 + 1) * scale + 50) // 100, 1, 32)
    return (32 * group + stake).astype(np.uint8)


def stakes(n: int, m: int, spec: Profile) -> Any:
    bank = base_table(n, m, spec.interpolate).copy()
    for i in (0, 1):
        start = spec.start_block if i else spec.start_pass
        normal = spec.blocking if i else spec.passing
        repeated = spec.persistent_block if i else spec.persistent_pass
        if start:
            bank[0, i] = start
        for cols, factor, kind in (
            ([0, 1, 2, 9, 10, 11, 12], normal, 0),
            ([3, 4, 5, 6, 7, 8, 13, 14, 15, 16, 17, 18, 19, 20], repeated, spec.amplitude),
        ):
            bank[2:-2, i, cols] = transform(factor, kind)[bank[2:-2, i, cols]]
            if kind:
                bank[-2:, i, cols] = transform(100, kind)[bank[-2:, i, cols]]
    return bank


def project(data: Pack, profile: Profile, *, copy: bool = False) -> Batch:
    np = import_module("numpy")
    d = data.cells[0].d
    if profile[:2] != data.spec[:2] or profile.threshold != data.spec.threshold:
        raise ValueError("forecast grid mismatch")
    bank = stakes(d.tasks, d.points, profile)
    dist = data.launch_base.copy()
    size = dist.shape[1]
    verdict = np.zeros(size, np.int8)
    spent = np.full(size, 2 * HORIZON + 1, np.int16)
    active = np.ones(size, bool)
    stats = data.stats.copy() if copy else data.stats
    for t in range(HORIZON):
        index = np.ceil(dist).clip(0, BINS).astype(np.int32)
        if t in LOOKS:
            j = LOOKS.index(t)
            stats[j, :2] = index
            stats[j, 2] = np.minimum(index[0], index[1])
        for i in (0, 1):
            actions = bank[t, i, data.capt.buckets[t, i], index[i]]
            dist[i] -= data.shifts[i][data.counts[t], actions]
        p, b = dist <= 0
        verdict[active & p & ~b & ~data.capt.monitors[t]] = 1
        verdict[active & b & ~p] = -1
        spent[active & (p | b)] = 2 * (t + 1) + 1
        active &= ~(p | b)
    path = Trajectory(stats, verdict, spent, None)
    return Batch(path, data.cells, data.truth, data.groups, data.starts, data.sizes)


def frontier(batch: Batch, budget: float = 19.05) -> Any:
    np = import_module("numpy")
    stage = batch.path
    cells = len(batch.cells)
    cost = stage.launches
    D = 450
    bases = D * batch.group

    def group(z: Any, value: Any) -> Any:
        return np.bincount(bases + z, weights=value, minlength=D * cells).reshape(cells, D)

    result = []
    for offset in ((0, 0, 0, -10, -25, -50),):
        direct = np.maximum(0, stage.features[:, 2] - np.array(offset, dtype=np.int16)[:, None])
        need = np.maximum.accumulate(direct, axis=0)
        hist = np.zeros((cells, D))
        finish = np.zeros_like(cost)
        for i, t in enumerate(LOOKS):
            spend = 1 + 2 * t
            until = 1 + 2 * (LOOKS[i + 1] if i + 1 < len(LOOKS) else HORIZON)
            more = np.maximum(0, np.minimum(cost, until) - spend)
            hist += group(need[i], more)
            finish = np.where(cost > spend, need[i], finish)
        crossing = group(finish, stage.verdict == batch.truth).cumsum(1)
        mean = (
            hist.cumsum(1)
            + np.add.reduceat(np.minimum(cost, 1 + 2 * LOOKS[0]), batch.starts)[:, None]
        )
        target = budget * batch.sizes
        index = (mean <= target[:, None]).sum(1).clip(1, D - 1)
        axis = np.arange(cells)
        residual = (target - mean[axis, index - 1]) / np.maximum(1, hist[axis, index])
        correction = (crossing[axis, index] - crossing[axis, index - 1]) * np.clip(residual, 0, 1)
        result.append((crossing[axis, index - 1] + correction) / batch.sizes)
    return np.mean(result, axis=0)


def quality(data: Pack, spec: Profile) -> dict[str, Any]:
    np = import_module("numpy")
    b = project(data, spec)
    rates = frontier(b)
    unchanged = float(
        rates[
            [i for i, j in enumerate(b.cells) if j.stage == "transfer" and j.shape == "identical"]
        ].mean()
    )
    primary = float(rates[[i for i, j in enumerate(b.cells) if j.stage == "primary"]].mean())
    intermittent = float(rates[[i for i, j in enumerate(b.cells) if j.stage == "challenge"]].mean())
    transfer = float(rates[[i for i, j in enumerate(b.cells) if j.stage == "transfer"]].mean())
    objective = (
        primary
        + 0.30 * unchanged
        + 0.15 * transfer
        + 0.20 * intermittent
        + 0.05 * float(np.min(rates))
    )
    return dict(
        objective=objective,
        profile=spec._asdict(),
        primary=primary,
        unchanged=unchanged,
        challenge=intermittent,
        transfer=transfer,
        oa=rates[:10].tolist(),
    )


def trial(n: int, m: int, spec: Profile, reps: int, steps: int) -> list[dict[str, Any]]:
    data = sample(n, m, spec, "stake", reps)
    rng = Random(f"controller/{n}/{m}/{spec}")
    scores: dict[Profile, dict[str, Any]] = {}

    def consider(p: Profile) -> None:
        if p not in scores:
            scores[p] = quality(data, p)

    consider(spec)
    for mult in (70, 85, 100, 115, 130):
        for mode in range(3):
            consider(
                spec._replace(
                    passing=mult,
                    blocking=mult,
                    persistent_pass=mult,
                    persistent_block=mult,
                    amplitude=mode,
                )
            )
    for _ in range(steps):
        rank = sorted(scores, key=lambda p: -scores[p]["objective"])
        gene = list(rng.choice(rank[: rng.choice((1, 3, 5, 9, 15))]))
        for _ in range(rng.choice((1, 1, 2, 3, 4))):
            j = rng.randrange(2, 10)
            gene[j] = (
                rng.randrange(3)
                if j < 4
                else rng.choice(RATES)
                if j not in (6, 7)
                else rng.choice((0, *range(6, 33, 2)))
            )
        consider(Profile(*gene))
    return sorted(scores.values(), key=lambda x: -x["objective"])


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--n", type=int, default=100)
    arg.add_argument("--m", type=int, default=2)
    arg.add_argument("--reps", type=int, default=650)
    arg.add_argument("--steps", type=int, default=100)
    arg.add_argument("--out", type=Path, required=True)
    args = arg.parse_args()
    data = {}
    for key in ((1, 2, 200), (2, 3, 200), (1, 2, 100), (2, 5, 200), (3, 4, 150)):
        p = Profile(numerator=key[0], denominator=key[1], threshold=key[2])
        rows = trial(args.n, args.m, p, args.reps, args.steps)
        data[str(key)] = dict(tried=len(rows), profiles=rows[:10])
        print(key, rows[0], flush=True)
    write(args.out, dict(n=args.n, m=args.m, steps=args.steps, reps=args.reps, domains=data))
