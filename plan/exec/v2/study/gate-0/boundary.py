"""Gate-0 boundary simulation on hand-made task pass rates. No registered data is read.

Every comparison draws ten fresh, independent runs from fixed per-task pass rates, so
the assumptions in PROOF.md hold exactly. The planted loss sits exactly on a boundary
(0, 2, 5 or 10 points). The output shows how often each gate is wrong when nothing but
chance is at work, and how often it decides.

    python boundary.py OUT.json [--reps N] [--workers N]
"""

from __future__ import annotations

import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import gate0

# Twenty tasks' worth of pass rates, repeated: 7 never pass, 5 always pass, 8 are flaky.
# The mean is 0.45 over 500 tasks and 0.42 over 50 (two and a half patterns).
PATTERN = (0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 0.9)
ROUNDS = 5


def cell(job: tuple[int, int, int, int]) -> dict[str, Any]:
    n, points, reps, seed = job
    rng = random.Random(f"gate-0|boundary|{n}|{points}|{seed}")
    rates = [PATTERN[i % len(PATTERN)] for i in range(n)]
    flip = points / 100 / (sum(rates) / n)  # the tasks simulated, not the whole pattern
    mask = (1 << n) - 1
    tally = gate0.Tally()
    for _ in range(reps):
        old = [
            sum((rng.random() < rate) << i for i, rate in enumerate(rates)) for _ in range(ROUNDS)
        ]
        new = [
            sum((rng.random() < rate and rng.random() >= flip) << i for i, rate in enumerate(rates))
            for _ in range(ROUNDS)
        ]
        tally.add(*gate0.evaluate(old, new, mask, n), 2 * points)
    return tally.row(n=n, loss=points, rounds=ROUNDS)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--reps", type=int, default=4000)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    chunk = args.reps // args.workers
    jobs = [
        (n, points, chunk, seed)
        for n in (500, 50)
        for points in (0, 2, 5, 10)
        for seed in range(args.workers)
    ]
    with Pool(args.workers) as pool:
        parts = pool.map(cell, jobs, chunksize=1)
    merged: dict[tuple[int, int], dict[str, Any]] = {}
    for part in parts:
        into = merged.setdefault((part["n"], part["loss"]), part)
        if into is part:
            continue
        into["splits"] += part["splits"]
        into["drop_sum"] += part["drop_sum"]
        for gate, counts in part["gates"].items():
            into["gates"][gate] = [a + b for a, b in zip(into["gates"][gate], counts, strict=True)]
        for name, stats in part["interval"].items():
            mine = into["interval"][name]
            for field in ("claims_more", "claims_less", "lo_sum", "hi_sum"):
                mine[field] += stats[field]
            widths = dict(mine["width"])
            for width, count in stats["width"]:
                widths[width] = widths.get(width, 0) + count
            mine["width"] = sorted(widths.items())
    rows = [merged[key] for key in sorted(merged)]
    args.out.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    for row in rows:
        print(row["n"], row["loss"], row["splits"], row["gates"]["arci_2_5"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
