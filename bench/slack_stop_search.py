"""Screening only. Rank stake schedules before a full cost-constrained fit.

We approximate log returns on a coarse stake grid to screen profiles. The
objective prices additional launches by the weakest qualifying threshold
within each condition. This *optimistic* per-condition interpolation cannot
be used for runtime or as an estimate of performance. Subsequent training
recomputes full precision trajectories, fitting one policy for the design.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from importlib import import_module
from math import log
from random import Random
from typing import Any, NamedTuple

from arci.sparse import INITIAL
from bench.night_stop_train import Batch
from bench.slack_stop_draw import Sizes, combine, design, plan, stream
from bench.slack_stop_model import HORIZON, LOOKS, Config, Observation, stake
from bench.slack_stop_paths import Capture, accumulate
from bench.v8_paths import SCALE, TARGET

GRID = tuple(range(3, 49, 3))
SCREEN = Sizes("sizing/1", 110, 8, 80)


class Survey(NamedTuple):
    n: int
    m: int
    b: Batch
    guards: Any
    tape: Capture


def gather(n: int, m: int, c: Config, definition: Sizes = SCREEN) -> Survey:
    np = import_module("numpy")
    rows = [r for r in plan(n, m, definition) if r["target"] and r["layout"] != "independent"]
    count = sum(r["reps"] for r in rows)
    frozen = np.empty((HORIZON, 4, count), np.int32)
    payoff = np.empty((HORIZON, 2, count, len(GRID)), np.float32)
    prices = Capture(GRID, frozen, payoff)
    guards = np.zeros((HORIZON, count), bool)
    at = 0
    parts = []
    for a, b in stream(rows, definition):
        ids = slice(at, at + len(a))
        cap = Capture(GRID, frozen[:, :, ids], payoff[:, :, ids])
        parts.append(accumulate(design(rows[0]), a, b, c, cap))
        old = np.cumsum(a.sum(2, dtype=np.int32), 1)
        for t in range(4, HORIZON + 1):
            k = t // 2
            guards[t - 1, ids] = guards[t - 2, ids] | (
                5 * abs(t * old[:, k - 1] - k * old[:, t - 1]) >= n * k * (t - k)
            )
        at += len(a)
    return Survey(n, m, combine(rows, parts), guards, prices)


def estimate(data: Survey, c: Config, budget: float = 19.0) -> Any:
    np = import_module("numpy")
    n, m, b, guards, tape = data
    axis = np.arange(len(b.truth), dtype=np.int32)
    d = np.array([np.full(len(axis), TARGET - SCALE * log(u / v)) for u, v in INITIAL[n]])
    active = np.ones(len(axis), bool)
    result = np.zeros(len(axis), np.int8)
    cost = np.full(len(axis), 41, np.int16)
    distances = []
    for t in range(HORIZON):
        ix = np.ceil(d).clip(0, 320).astype(np.int32)
        if t in LOOKS:
            distances.append(np.minimum(ix[0], ix[1]))
        obs = Observation(*tape.obs[t])
        for i in (0, 1):
            act = stake(
                c,
                n,
                m,
                t,
                1 - 2 * i,
                ix[i],
                obs,
                np.where,
                np.minimum,
                np.maximum,
                lambda z: np.sqrt(z).astype(np.int32),
            )
            a = act.clip(3, 48) - 3
            lo = np.minimum(len(GRID) - 2, a // 3)
            base = tape.payoff[t, i, axis, lo]
            hi = tape.payoff[t, i, axis, lo + 1]
            d[i] -= base + (hi - base) * (a - 3 * lo) / 3
        left, right = d <= 0
        result[active & left & ~right & ~guards[t]] = 1
        result[active & right & ~left] = -1
        cost[active & (left | right)] = 2 * t + 3
        active &= ~(left | right)
    levels = 400
    start = levels * b.group

    def count(z: Any, w: Any) -> Any:
        return np.bincount(start + z, weights=w, minlength=levels * len(b.cells)).reshape(
            len(b.cells), levels
        )

    need = np.maximum.accumulate(
        np.stack(distances) + np.array([0, 0, 0, 0, 0, 8, 18, 35])[:, None], 0
    )
    finish = np.zeros(len(axis), np.int16)
    hist = np.zeros((len(b.cells), levels))
    for i, t in enumerate(LOOKS):
        now = 2 * t + 1
        later = 2 * LOOKS[i + 1] + 1 if i + 1 < len(LOOKS) else 41
        hist += count(need[i], np.maximum(0, np.minimum(cost, later) - now))
        finish = np.where(cost > now, need[i], finish)
    crossing = count(finish, result == b.truth).cumsum(1)
    total = hist.cumsum(1) + np.add.reduceat(np.minimum(cost, 5), b.starts)[:, None]
    target = budget * b.sizes
    k = (total <= target[:, None]).sum(1).clip(1, levels - 1)
    g = np.arange(len(k))
    rem = (target - total[g, k - 1]) / np.maximum(1, hist[g, k])
    frac = (crossing[g, k] - crossing[g, k - 1]) * np.clip(rem, 0, 1)
    return (crossing[g, k - 1] + frac) / b.sizes


def initial(n: int, m: int) -> Config:
    return Config(
        opening=12 if n == 100 else 8,
        opening_block=14 if n == 100 else 10,
        early=14 if n == 100 else 10,
        early_swap=12 if n == 100 else 8,
        strength=475 if n == 100 else 490,
        kelly=12 if n == 100 else 4,
        forecast=4,
        cap=44,
        plateau=32,
    )


def seek(data: Survey, steps: int) -> list[dict[str, Any]]:
    n, m, b = data[:3]
    rng = Random(f"slack-stop-sizing/{n}/{m}/1")
    results: dict[Config, dict[str, Any]] = {}

    def evaluate(c: Config) -> dict[str, Any]:
        if c not in results:
            scores = estimate(data, c)
            p = {
                stage: float(scores[[j.stage == stage for j in b.cells]].mean())
                for stage in ("primary", "challenge", "transfer", "stress")
            }
            unchanged = float(
                scores[[j.stage == "transfer" and j.shape == "identical" for j in b.cells]].mean()
            )
            mean = 0.35 * p["primary"] + 0.25 * p["challenge"] + 0.4 * p["transfer"]
            objective = p["stress"] + 0.28 * mean + 0.08 * unchanged
            results[c] = dict(objective=objective, rule=asdict(c), unchanged=unchanged, **p)
        return results[c]

    bounds = {
        "opening": (4, 21),
        "opening_block": (4, 25),
        "early": (5, 26),
        "early_swap": (5, 23),
        "strength": (340, 710),
        "block": (-110, 125),
        "swap": (-110, 110),
        "ramp": (-11, 19),
        "shift": (-40, 55),
        "shrink": (0, 9),
        "prior": (28, 89),
        "kelly": (0, 28),
        "cap": (28, 48),
        "plateau": (23, 39),
        "early_block": (-4, 6),
        "stable": (-150, 175),
        "extra": (-90, 105),
    }
    base = initial(n, m)
    evaluate(base)
    for h in (365, 420, 480, 540, 600, 660):
        evaluate(replace(base, strength=h, kelly=0))
        evaluate(replace(base, strength=h, kelly=18))
    for i in range(steps):
        elites = sorted(results, key=lambda r: results[r]["objective"], reverse=True)[:10]
        origin = elites[0] if i % 3 == 0 else rng.choice(elites)
        delta = {}
        for name in rng.sample(list(bounds), rng.choice((1, 2, 3, 5, 8))):
            lo, hi = bounds[name]
            if i % 5 == 0:
                shifted = rng.randint(lo, hi)
            else:
                x = getattr(origin, name)
                shifted = round(x + rng.gauss(0, (hi - lo) * (0.25 - 0.15 * i / steps)))
            delta[name] = min(hi, max(lo, shifted))
        candidate = replace(origin, **delta)
        if min(candidate.early, candidate.early_swap) + candidate.early_block >= 3:
            evaluate(candidate)
    return sorted(results.values(), key=lambda x: x["objective"], reverse=True)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from bench.tuned.archive import dump

    Path("runs/slack_stop").mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[1:]:
        tasks, points = map(int, arg.split(":"))
        survey = gather(tasks, points, initial(tasks, points))
        print(arg, "prepared", flush=True)
        report = seek(survey, 320)
        Path(f"runs/slack_stop/screen-{tasks}-{points}.json").write_bytes(dump(report))
        print(arg, report[0], flush=True)
        del survey
