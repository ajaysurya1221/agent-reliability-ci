"""Tune a final, simple stopping frontier before a separate development comparison.

All 504 cells constrain mean launches on the calibration draws. The score
includes synthetic endpoint power to avoid making independent designs a
source of gratuitous early stops. It is only a development objective.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from bench.centered_dev import SETS
from bench.night_shrink import Config, candidate
from bench.night_shrink_paths import walk
from bench.night_shrink_search import sample
from bench.night_shrink_seek import angled, frontier, selective
from bench.tuned.archive import dump

DOMAIN = "night-shrink-calibration-v1"


def objective(row: dict[str, Any]) -> float:
    return (
        row["objective"]
        + row["primary"]
        + 0.6 * row["unchanged"]
        + 0.12 * row["half"]
        + 0.08 * row["threequarters"]
        + 0.22 * row["endpoints"]
    )


def nominees(n: int, m: int) -> list[Config]:
    a, b = selective(n, m), angled(n, m)
    if n * m == 200:
        return [
            a[8],
            a[6],
            b[9],
            b[10],
            b[6],
            replace(b[9], first_p=18, pass_scale=95, signal=0, ceiling=21, atom=75),
        ]
    if n * m == 300:
        return [a[8], b[7], b[6], b[10], b[11], replace(b[7], signal=10, ceiling=20, odds=4)]
    if n * m == 400:
        return [a[11], a[3], b[6], b[7], b[11], replace(b[7], signal=10, ceiling=19, odds=4)]
    return [a[9], a[3], b[6], b[7]]


def fit(arg: tuple[int, int, int, float]) -> list[dict[str, Any]]:
    n, m, reps, cost = arg
    data = sample(n, m, reps, DOMAIN, full=True)
    results = []
    for i, c in enumerate(nominees(n, m)):
        run = walk(data.design, data.frames, candidate(n, m, c))
        cfg, row = frontier(data, run, c, cost, criterion=objective)
        results.append(dict(n=n, m=m, config=asdict(cfg), metrics=row, score=objective(row)))
        print(
            (n, m),
            i,
            *(round(row[k], 4) for k in ("primary", "unchanged", "challenge", "endpoints", "peak")),
            flush=True,
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reps", type=int, default=600)
    parser.add_argument("--cost", type=float, default=18.9)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("new output needed")
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(fit, [(n, m, args.reps, args.cost) for n, m in SETS]))
    document = dict(
        domain=DOMAIN, reps=args.reps, cost=args.cost, results=rows, eligible_for_ci=False
    )
    with args.out.open("xb") as out:
        out.write(dump(document) + b"\n")


if __name__ == "__main__":
    main()
