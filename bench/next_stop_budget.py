"""Development screening of additional continuation for clear prefixes.

Given historical paired draws, the single set of unpruned trajectories
supports a grid of previsible allowances in integer wealth-distance units.
These allowances can only prevent a retirement. No threshold for issuing
a decision changes. A budget observed here is a simulation diagnostic.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.next_stop_model import StakeSpec
from bench.next_stop_paths import mapped
from bench.next_stop_train import RECEIPT, batch
from bench.night_stop_model import LOOKS, Tree
from bench.night_stop_train import Batch
from bench.night_stop_value import ValueSpec, extract, strata
from bench.tuned.archive import read, write
from bench.v21_compare import Job

DOMAIN = "supplement-04"
ALLOWANCES = (
    (0, 0),
    (0, 10),
    (0, 20),
    (0, 30),
    (0, 50),
    (0, 80),
    (0, 120),
    (10, 0),
    (20, 0),
    (40, 0),
    (60, 0),
    (80, 0),
    (120, 0),
    (10, 10),
    (20, 10),
    (40, 10),
    (60, 10),
    (80, 10),
    (120, 10),
    (10, 20),
    (20, 20),
    (40, 20),
    (60, 20),
    (80, 20),
)


def cutoffs(x: Any, trees: tuple[Tree, ...]) -> Any:
    np = import_module("numpy")

    def cut(row: Any, tree: Tree, i: int) -> Any:
        node = tree[i]
        if node.left < 0:
            if (node.left, node.right, node.feature) != (-1, -2, 2):
                raise ValueError("unexpected distance branch")
            return node.threshold
        return np.where(
            row[node.feature] <= node.threshold,
            cut(row, tree, node.left),
            cut(row, tree, node.right),
        )

    return np.stack([cut(row, t, 0) for row, t in zip(x, trees, strict=True)])


def evaluate(b: Batch, params: list[Any], limits: list[list[int]]) -> list[dict[str, Any]]:
    np = import_module("numpy")
    m = b.cells[0].d.points
    variant, shift, thresholds, _ = params
    base, _ = strata(m, ValueSpec(shift=shift, thresholds=tuple(thresholds)))
    trees = tuple(extract(base, row) for row in limits)
    q = cutoffs(mapped(b.path, m, variant).features, trees)
    results = []
    for allowance in ALLOWANCES:
        candidate = mapped(b.path, m, variant, allowance)
        retire = candidate.features[:, 2] > q
        expense = b.path.launches.copy()
        for i, t in enumerate(LOOKS):
            hold = retire[i] & (expense > 2 * t + 1)
            expense[hold] = 2 * t + 1
        reward = (b.path.verdict == b.truth) & (expense == b.path.launches)
        power = np.add.reduceat(reward, b.starts) / b.sizes
        cost = np.add.reduceat(expense, b.starts) / b.sizes

        def mean(pred: Callable[[Job], bool], power: Any = power) -> float:
            return float(power[[i for i, j in enumerate(b.cells) if pred(j)]].mean())

        def peak(pred: Callable[[Job], bool], cost: Any = cost) -> float:
            return float(cost[[i for i, j in enumerate(b.cells) if pred(j)]].max())

        results.append(
            dict(
                allowance=allowance,
                primary=mean(lambda j: j.stage == "primary"),
                transfer=mean(lambda j: j.stage == "transfer"),
                challenge=mean(lambda j: j.stage == "challenge"),
                synthetic=mean(lambda j: j.stage == "synthetic" and j.target is not None),
                unchanged=mean(lambda j: j.stage == "transfer" and j.shape == "identical"),
                swap50=mean(lambda j: j.shape == "swap50"),
                peak_1084=peak(lambda j: j.stage != "intermediate"),
                coupling_peak=peak(lambda j: j.stage == "intermediate"),
                primary_cost=float(
                    cost[[i for i, j in enumerate(b.cells) if j.stage == "primary"]].mean()
                ),
                critical=[
                    (b.cells[i].d.cell, b.cells[i].shape, float(cost[i]))
                    for i in np.argsort(-cost)[:4]
                ],
            )
        )
    return results


def screen(
    item: dict[str, Any], runs: dict[str, Any], reps: int, synthetic: int, extra: int
) -> dict[str, Any]:
    n, m = item["n"], item["m"]
    p = StakeSpec(**item["profile"])
    b = batch(n, m, p, DOMAIN, reps, synthetic, extra, ("whole", "individual", "half"))
    output = {}
    for name, run in runs.items():
        rows = evaluate(b, run["params"], run["limits"])
        output[name] = rows
        feasible = [r for r in rows if r["peak_1084"] <= 19.65 and r["coupling_peak"] <= 19.85]
        if feasible:
            best = max(feasible, key=lambda z: z["primary"] + 0.35 * z["unchanged"])
            print(
                n,
                m,
                name,
                best["allowance"],
                [
                    round(best[k], 4)
                    for k in ("primary", "unchanged", "swap50", "peak_1084", "coupling_peak")
                ],
                flush=True,
            )
        else:
            print(n, m, name, "budget missed", rows[0]["peak_1084"], flush=True)
    return dict(
        domain=DOMAIN, n=n, m=m, reps=reps, synthetic=synthetic, extra=extra, results=output
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--recipe", type=Path, default=RECEIPT)
    cli.add_argument("--design", required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    item = read(args.recipe)["designs"][args.design]
    setup = item["supplement"]
    write(
        args.out,
        screen(
            item,
            {item["choice"]: item["selected"]},
            setup["reps"],
            setup["synthetic"],
            setup["extra"],
        ),
    )
