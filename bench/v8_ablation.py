"""Exact complete-label intervention on the v8 forecasting step only.

Each policy sees its own wealth and can retire at a different time. The
mixture averages *round products*, separately per side, before updating
either wealth. The results cannot change the registered selection.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any, NamedTuple

from arci import bellman as dp
from arci import centered as v7
from arci import centered_v2 as v8
from arci.sparse import INITIAL
from bench.centered_dev import panels
from bench.centered_worlds import POWER, draw, panel_array, seed
from bench.sparse_arrays import DESIGNS, Design
from bench.tuned.archive import dump, read, write
from bench.tuned_history import History
from bench.v8_paths import exact

VARIANTS = ("locked", "zero", "delayed", "v7_forecast", "full", "shrink2", "half_plain")
STREAM = "v8-forecast-ablation/1"
LOCK = Path(__file__).with_name("v8_lock.json")
Ratio = tuple[int, int]


class Observation(NamedTuple):
    differences: list[int]
    baseline: int
    losses: int
    gains: int


def multiplier(
    variant: str, history: list[int], t: int, d: Design, action: int, sign: int, diff: list[int]
) -> Ratio:
    if variant not in VARIANTS:
        raise ValueError("unknown intervention")
    if not action:
        return 1, 1
    stake = (action - 1) % 32 + 1
    if variant == "v7_forecast":
        shift, k = v7.prediction(history, t, d.points, "stable")
        a = v7.capped(shift, k, d.points, (stake, stake))[int(sign < 0)]
        return v7.factor(shift, k, d.points, a, sign, diff)
    if variant == "zero" or (variant == "delayed" and t < 2):
        code = stake
    elif variant == "shrink2":
        code = 96 + stake
    elif variant == "full":
        code = 64 + stake
    else:
        code = action
    vec, den, a = v8.forecast(history, t, d.points, code, sign)
    num, scale = v7.factor(vec, den, d.points, a, sign, diff)
    if variant != "half_plain" or code <= 32:
        return num, scale
    basic, base = v7.factor([0] * d.tasks, 1, d.points, a, sign, diff)
    return num * base + basic * scale, 2 * scale * base


def replay(d: Design, rows: list[Observation], variant: str) -> tuple[int, int]:
    policy = v8.tables(d.tasks, d.points)
    wealth = list(INITIAL[d.tasks])
    history = [0] * d.tasks
    losses = gains = 0
    prior: tuple[int, int] | None = None
    totals = [0]
    flagged = False
    for t, row in enumerate(rows):
        actions = policy.actions(
            history=history,
            points=d.points,
            completed=t,
            losses=losses,
            gains=gains,
            prior=prior,
            distances=(dp.distance(*wealth[0]), dp.distance(*wealth[1])),
        )
        if not any(actions):
            return 0, 1 + 2 * t
        for i, code in enumerate(actions):
            top, bottom = multiplier(variant, history, t, d, code, 1 - 2 * i, row.differences)
            x, y = wealth[i]
            wealth[i] = x * top, y * bottom
        prior = actions
        losses += row.losses
        gains += row.gains
        history = [u + v for u, v in zip(history, row.differences, strict=True)]
        totals.append(totals[-1] + row.baseline)
        r = t + 1
        if r >= 4:
            left = r // 2
            flagged |= 5 * abs(r * totals[left] - left * totals[-1]) >= d.tasks * left * (r - left)
        passed, blocked = (u >= 40 * v for u, v in wealth)
        if passed or blocked:
            decision = 0 if (passed and (blocked or flagged)) else (-1 if blocked else 1)
            return decision, 1 + 2 * r
    return 0, 1 + 2 * len(rows)


def worker(item: tuple[Design, History, int]) -> tuple[str, dict[str, Any]]:
    d, source, reps = item
    np = import_module("numpy")
    panel = panel_array(source)
    results: dict[str, Any] = {}
    for shape, target in POWER.items():
        rng = np.random.default_rng(seed(d, shape, STREAM))
        a, b = draw(d, shape, panel, rng, reps)
        data = {v: dict(correct=0, wrong=0, inconclusive=0, launch_sum=0) for v in VARIANTS}
        for old, new in zip(a, b, strict=True):
            obs = [
                Observation(diff, int(x), diff.count(-1), diff.count(1))
                for diff, x in zip((new.astype(int) - old).tolist(), old.sum(1), strict=True)
            ]
            for v in VARIANTS:
                verdict, cost = replay(d, obs, v)
                if v == "locked" and (verdict, cost) != exact(d, old, new):
                    raise ValueError("native replay mismatch")
                name = "correct" if verdict == target else "wrong" if verdict else "inconclusive"
                data[v][name] += 1
                data[v]["launch_sum"] += cost
        results[shape] = data
    return d.name, results


def experiment(reps: int, jobs: int) -> dict[str, Any]:
    if reps < 1:
        raise ValueError("reps must be positive")
    sources = panels()
    tasks = [(d, sources[d.cell].subset(d.tasks), reps) for d in DESIGNS]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        cells = dict(pool.map(worker, tasks))
    pooled: dict[str, Any] = {}
    for v in VARIANTS:
        total = len(cells) * len(POWER) * reps
        rows = [value[shape][v] for value in cells.values() for shape in POWER]
        pooled[v] = dict(
            correct=sum(x["correct"] for x in rows) / total,
            mean=sum(x["launch_sum"] for x in rows) / total,
            by_shape={
                s: sum(c[s][v]["correct"] for c in cells.values()) / (len(cells) * reps)
                for s in POWER
            },
        )
    return dict(
        stream=STREAM,
        reps=reps,
        scope="descriptive, post-lock, policies share draws but follow their own wealth",
        lock=sha256(dump(read(LOCK))).hexdigest(),
        pooled=pooled,
        cells=cells,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, default=2)
    cli.add_argument("--reps", type=int, default=128)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("use a fresh output")
    receipt = experiment(args.reps, args.jobs)
    write(args.out, receipt)
    print(receipt["pooled"])
