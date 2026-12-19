"""Reproduce the broad preliminary stake sweep on spent panels.

The proxy cheats by choosing a different early budget cutoff per *known* cell
and ranking counterfactual paths. It is neither a policy nor an estimate of
attainable accuracy. Only the later common controller is scored.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.centered_worlds import panel_array, seed
from bench.night_stake import Config
from bench.night_stake_calibrate import PROFILES
from bench.night_stake_paths import prepare, roll
from bench.tuned.archive import write
from bench.v21_compare import jobs, sources
from bench.v21_worlds import generate

REPS = 400


def candidates(n: int, m: int) -> list[Config]:
    np = import_module("numpy")
    rng = np.random.default_rng(100 + n + m)
    result = []
    for i in range(180):
        w, f, b, a, d, c, h, k, lvl = (
            int(rng.choice(x))
            for x in (
                [20, 50, 70, 90],
                [4, 8, 16],
                [90, 105, 115, 125, 140],
                [8, 12, 16, 20],
                [10, 14, 18, 22],
                [32, 40, 48, 54],
                [0, 1, 2, 4, 8],
                [0, 26, 28, 30, 32],
                [65, 80, 95, 100],
            )
        )
        result.append(Config(w, f, b, a, d, min(c, 64 - f), h, k, lvl) if i else Config(floor=6))
    return result


def screen(design: tuple[int, int]) -> dict[str, Any]:
    np = import_module("numpy")
    n, m = design
    panels = [
        j for j in jobs(REPS, REPS) if j.stage != "synthetic" and (j.d.tasks, j.d.points) == design
    ]
    paths = []
    for j in panels:
        rng = np.random.default_rng(seed(j.d, j.shape, "stake-tune"))
        panel = panel_array(sources()[j.d.cell].subset(n))
        paths.append(prepare(j.d, *generate(j.d, j.shape, panel, rng, REPS)))
    data = np.concatenate(paths, axis=2)
    truth = np.array([j.target for j in panels])[:, None]
    unchanged = [i for i, j in enumerate(panels) if j.shape == "identical"]
    scores = []
    chosen = []
    for i, c in enumerate(candidates(n, m)):
        if c == PROFILES[design]:
            chosen.append(i)
        outcome, t, dist, _ = roll(n, m, data, c)
        ok = outcome.reshape(-1, REPS) == truth
        best = np.zeros(len(panels))
        for k in (3, 4, 5, 7):
            index = np.where(t <= k, -1, dist[k].min(0)).reshape(-1, REPS)
            rank = np.argsort(index, axis=1, kind="stable")
            end = np.take_along_axis(t.reshape(-1, REPS), rank, axis=1)
            cost = 1 + 2 * (
                np.minimum(end, k).mean(1)[:, None]
                + np.cumsum(np.maximum(end - k, 0), axis=1) / REPS
            )
            keep = (cost <= 19.45) | (end <= k)
            acc = (np.take_along_axis(ok, rank, axis=1) & keep).mean(1)
            best = np.maximum(best, acc)
        objective = 0.6 * best.mean() + 0.2 * best[:10].mean() + 0.2 * best[unchanged].mean()
        # Match the original exploratory worksheet, rounded to three
        # decimal points in percent before conversion to integer units.
        scores.append(round(float(np.round(objective * 100, 3)) * 1000))
    if not chosen:
        raise ArithmeticError("selected profile missing from exploration")
    return dict(n=n, m=m, chosen=chosen, proxy_units=100000, proxy=scores)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.jobs) as pool:
        data = list(pool.map(screen, PROFILES))
    write(args.out, dict(eligible_for_ci=False, scope="Optimistic search proxy only", rows=data))


if __name__ == "__main__":
    main()
