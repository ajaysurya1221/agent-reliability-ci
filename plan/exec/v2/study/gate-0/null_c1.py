"""Gate-0: how noisy is criterion C1 when the proof's conditions hold exactly?

Each replicate builds 12 synthetic setups of 10 independent runs on 500 tasks with
hand-made pass rates, then counts class A exactly as gate0.py does on the real data.
No registered data is read.

With --drift SD, every run of every setup also moves as a whole: its flaky tasks all
shift by one common amount, drawn so that the run's pass rate moves by about SD points
(standard deviation). That breaks the proof's independence condition on purpose, to
show how much drift criterion C1 can detect.

    python null_c1.py OUT.json [--replicates N] [--workers N] [--drift SD]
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

FIELDS = (
    ("says_loss", "shipped", "claims_more"),
    ("says_gain", "shipped", "claims_less"),
    ("says_loss_wide", "wide", "claims_more"),
    ("says_gain_wide", "wide", "claims_less"),
)
GATES = ("arci_2_5", "sign", "sign_peek", "tost", "tost_peek")


FLAKY = sum(0 < rate < 1 for rate in PATTERN) / len(PATTERN)  # share of flaky tasks


def one_run(rng: random.Random, rates: list[float], drift: float) -> int:
    shift = rng.gauss(0, drift / 100 / FLAKY) if drift else 0
    return sum(
        (rng.random() < (rate + shift if 0 < rate < 1 else rate)) << i
        for i, rate in enumerate(rates)
    )


def replicate(job: tuple[int, float]) -> dict[str, Any]:
    seed, drift = job
    rng = random.Random(f"gate-0|null-c1|{seed}" + (f"|drift={drift}" if drift else ""))
    names = tuple(f"task-{i:03d}" for i in range(500))
    rates = [PATTERN[i % len(PATTERN)] for i in range(500)]
    runs = {
        f"setup-{s}": tuple(one_run(rng, rates, drift) for _ in range(gate0.RUNS))
        for s in range(12)
    }
    data = gate0.Data(names, runs)
    out: dict[str, Any] = {}
    for setup in runs:
        for row in gate0.rows_same(data, gate0.Params(), setup, "real"):
            cell = out.setdefault(f"{row['n']}|{row['k']}", {"comparisons": 0})
            cell["comparisons"] += row["splits"]
            for name, stakes, field in FIELDS:
                cell[name] = cell.get(name, 0) + row["interval"][stakes][field]
            for gate in GATES:
                cell[f"block_{gate}"] = cell.get(f"block_{gate}", 0) + row["gates"][gate][0]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--replicates", type=int, default=48)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--drift", type=float, default=0.0)
    args = parser.parse_args()
    with Pool(args.workers) as pool:
        todo = [(seed, args.drift) for seed in range(args.replicates)]
        found = pool.map(replicate, todo, chunksize=1)
    args.out.write_text(json.dumps(found, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(found)} replicates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
