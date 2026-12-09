"""Gate-1: how often would part T's pooled wrong shares pass 2.5% by luck alone?

Each replicate is one synthetic study shaped like the tau-bench reruns: two setups of
4 runs and two of 8, on 50 and 115 tasks, with independent tasks and hand-made pass
rates. It is counted with gate1.rows_tau. No real data is read.

    python sim_tau.py OUT.json [--replicates N] [--workers N]
"""

from __future__ import annotations

import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import gate1

SHAPES = (("a-50-4", 50, 4), ("b-115-4", 115, 4), ("c-50-8", 50, 8), ("d-115-8", 115, 8))
RATES = (0, 0, 0.1, 0.3, 0.5, 0.5, 0.7, 0.9, 1, 1)


def study(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(f"gate-1|sim-tau|{seed}")
    rows: list[dict[str, Any]] = []
    for name, n, count in SHAPES:
        rates = [RATES[i % len(RATES)] for i in range(n)]
        runs = tuple(
            sum((rng.random() < rate) << i for i, rate in enumerate(rates)) for _ in range(count)
        )
        suite = gate1.Suite(f"{name}-{seed}", tuple(range(n)), runs)
        rows += [
            {key: row[key] for key in ("setup", "loss", "n", "k", "splits", "interval", "gates")}
            for row in gate1.rows_tau(suite)
        ]
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--replicates", type=int, default=200)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with Pool(args.workers) as pool:
        found = pool.map(study, range(args.replicates), chunksize=1)
    args.out.write_text(json.dumps(found, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(found)} studies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
