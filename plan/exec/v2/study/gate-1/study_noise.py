"""Gate-1: the headline's pooled shares across whole synthetic studies, with or without drift.

Each replicate is one synthetic study shaped like part K at 500 tasks: 12 setups of 10
runs, hand-made pass rates, five runs per side on gate-0's splits, losses of 0, 2 and 5
points planted as registered except that the flip draws come from a seeded generator.
With --drift D every run shifts its flaky tasks by one common amount, as in gate-0's
null_c1.py (D is the standard deviation of a run's pass rate, in points). No real data
is read.

    python study_noise.py OUT.json [--replicates N] [--drift D] [--workers N]
"""

from __future__ import annotations

import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import core
import gate0
from boundary import PATTERN

N, K = 500, 5
LOSSES = (0, 2, 5)
HEADLINE = "scaled_1"
FLAKY = sum(0 < rate < 1 for rate in PATTERN) / len(PATTERN)


def one_run(rng: random.Random, rates: list[float], drift: float) -> int:
    shift = rng.gauss(0, drift / 100 / FLAKY) if drift else 0
    return sum(
        (rng.random() < (rate + shift if 0 < rate < 1 else rate)) << i
        for i, rate in enumerate(rates)
    )


def study(job: tuple[int, float]) -> dict[str, Any]:
    seed, drift = job
    rng = random.Random(f"gate-1|study-noise|{seed}" + (f"|drift={drift}" if drift else ""))
    rates = [PATTERN[i % len(PATTERN)] for i in range(N)]
    mask = (1 << N) - 1
    stakes = {"shipped": core.SHIPPED, HEADLINE: core.stake_set(HEADLINE, N, K)}
    tallies = {loss: core.Tally() for loss in LOSSES}
    for s in range(12):
        runs = [one_run(rng, rates, drift) for _ in range(10)]
        rate = sum(run.bit_count() for run in runs) / (10 * N)
        for old, new in gate0.splits_same(f"noise-{seed}-{s}", K, gate0.Params()):
            base = [runs[r] for r in old]
            draws = [[rng.random() for _ in range(N)] for _ in new]
            for loss in LOSSES:
                flip = loss / 100 / rate
                cand = [
                    runs[r] & ~sum(1 << i for i, u in enumerate(draw) if u < flip)
                    for r, draw in zip(new, draws, strict=True)
                ]
                tallies[loss].add(*core.evaluate(base, cand, mask, N, stakes), 2 * loss)
    return {str(loss): tally.row(n=N, k=K, loss=loss) for loss, tally in tallies.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--replicates", type=int, default=100)
    parser.add_argument("--drift", type=float, default=0.0)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    jobs = [(seed, args.drift) for seed in range(args.replicates)]
    with Pool(args.workers) as pool:
        found = pool.map(study, jobs, chunksize=1)
    args.out.write_text(json.dumps(found, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(found)} studies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
