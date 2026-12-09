"""Gate-0: how much do the pooled shares move from study to study under ideal conditions?

Each replicate is one synthetic study of the registered size: 12 setups of 10 independent
runs on 500 tasks, hand-made pass rates, compared at five runs per side on the registered
splits. Losses of 2 and 5 points are planted as registered (flip probability from the
observed ten-run pass rate), except that the flip draws come from a seeded generator.
Every gate and both intervals are counted with gate0.evaluate. No registered data is read.

    python study_noise.py OUT.json [--replicates N] [--workers N]
"""

from __future__ import annotations

import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import gate0
from boundary import PATTERN

N, K = 500, 5
LOSSES = (0, 2, 5)


def study(seed: int) -> dict[str, Any]:
    rng = random.Random(f"gate-0|study-noise|{seed}")
    rates = [PATTERN[i % len(PATTERN)] for i in range(N)]
    mask = (1 << N) - 1
    tallies = {loss: gate0.Tally() for loss in LOSSES}
    for s in range(12):
        runs = [sum((rng.random() < rate) << i for i, rate in enumerate(rates)) for _ in range(10)]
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
                tallies[loss].add(*gate0.evaluate(base, cand, mask, N), 2 * loss)
    return {str(loss): tally.row(n=N, k=K, loss=loss) for loss, tally in tallies.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--replicates", type=int, default=120)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with Pool(args.workers) as pool:
        found = pool.map(study, range(args.replicates), chunksize=1)
    args.out.write_text(json.dumps(found, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(found)} studies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
