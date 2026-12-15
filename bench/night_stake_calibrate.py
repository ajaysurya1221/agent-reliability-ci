"""Offline development recipe after the broad hyperparameter screens.

Control and expanded budgets use exactly the same draws on common cells.
Each design has a fixed profile before fitting and separate evaluation draws.
This CLI cannot update policy constants or grant eligibility.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from statistics import fmean
from typing import Any

from bench.night_stake import Config
from bench.night_stake_soft import smooth
from bench.night_stake_train import sample, stats, trace
from bench.tuned.archive import dump, read, write

PROFILES = {
    (100, 2): Config(
        weight=20, floor=16, boost=140, k0=16, k1=18, cap=48, shrink=1, conserve=30, amp=65
    ),
    (100, 3): Config(
        weight=50, floor=8, boost=105, k0=12, k1=18, cap=32, shrink=1, conserve=28, amp=80
    ),
    (200, 2): Config(
        weight=20, floor=4, boost=125, k0=16, k1=10, cap=54, shrink=8, conserve=0, amp=80
    ),
    (200, 3): Config(
        weight=20, floor=16, boost=90, k0=12, k1=14, cap=48, shrink=2, conserve=0, amp=80
    ),
}


def train(design: tuple[int, int], *, guard: bool) -> dict[str, Any]:
    n, m = design
    c = PROFILES[design]
    b = sample(n, m, 1600, 900, "calibration-v1", guard=guard)
    data = trace(b, c)
    cuts = smooth(data, limit=19.2, steps=56, focus=3.25)
    correct, cost = stats(data, cuts)
    return dict(
        guard=guard,
        n=n,
        m=m,
        config=asdict(c),
        cut=cuts.tolist(),
        training_peak=float(cost.max()),
        training_accuracy=float(correct[:8].mean()),
    )


def compare(args: tuple[int, int]) -> dict[str, Any]:
    np = import_module("numpy")
    n, m = args
    choices = [train(args, guard=mode) for mode in (True, False)]
    b = sample(n, m, 4000, 2000, "screen-v1", guard=True)
    data = trace(b, PROFILES[args])
    for row in choices:
        power, cost = stats(data, np.asarray(row["cut"], np.int32))
        row.update(
            cost=cost.tolist(),
            score=[float(x) if j.target else None for x, j in zip(power, b.cases, strict=True)],
        )
        print(
            n,
            m,
            row["guard"],
            float(cost.max()),
            float(power[[j.stage in ("primary", "transfer", "challenge") for j in b.cases]].mean()),
            flush=True,
        )
    return dict(
        cases=[[j.stage, j.d.cell, j.shape, j.target, j.reps] for j in b.cases], models=choices
    )


def freeze(folder: Path) -> dict[str, Any]:
    profiles: dict[str, Any] = {}
    for n, m in PROFILES:
        doc = read(folder / f"stake-{n}-{m}.json")
        summaries = []
        for row in doc["models"]:
            scores = row["score"]
            cases = doc["cases"]
            groups = {
                s: [j for j, c in enumerate(cases) if c[0] == s]
                for s in ("primary", "transfer", "challenge", "synthetic", "cost")
            }
            groups["unchanged_transfer"] = [
                j for j in groups["transfer"] if cases[j][2] == "identical"
            ]
            summaries.append(
                dict(
                    guard=row["guard"],
                    peak=max(row["cost"]),
                    training_peak=row["training_peak"],
                    groups={
                        s: dict(
                            peak=max(row["cost"][j] for j in g),
                            accuracy=fmean(scores[j] for j in g if scores[j] is not None)
                            if s != "cost"
                            else None,
                        )
                        for s, g in groups.items()
                    },
                )
            )
        (guarded,) = [r for r in doc["models"] if r["guard"]]
        profiles[f"{n}:{m}"] = dict(config=guarded["config"], cut=guarded["cut"], screen=summaries)
    return dict(eligible_for_ci=False, profiles=profiles)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--freeze", type=Path)
    p.add_argument("--jobs", type=int, default=2, choices=range(1, 5))
    args = p.parse_args()
    if args.freeze is not None:
        doc = freeze(args.freeze)
        write(args.out, doc)
        print(sha256(dump(doc)).hexdigest())
        return
    args.out.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        for design, row in zip(PROFILES, pool.map(compare, PROFILES), strict=True):
            n, m = design
            write(args.out / f"stake-{n}-{m}.json", row)


if __name__ == "__main__":
    main()
