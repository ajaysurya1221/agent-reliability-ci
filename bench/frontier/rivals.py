"""Recreate the three primary development rosters for the independent betting baseline.

Only a raw K10 position is comparable for rows with validated alternative labels.
Replaying the full outside stream preserves the actual admissions for those rows.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import low_k10, low_replay
from bench.frontier import competitor, draw, report, study
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design

LEGS = ("K10", "uniform_law", "contract_law", "both_law")


def sample(job: tuple[Row, int, int]) -> Any:
    spec, seed, count = job
    np = import_module("numpy")
    n, m = spec["n"], spec["m"]
    d = Design("oof-" + spec["population"], n, m)
    a, b, missing = draw.sample(spec, d, np.random.default_rng(seed), count)
    outcomes = np.zeros((count, 16), np.uint8)
    outcomes[:, :12] = competitor.pack(n, m, a, b, missing)
    if (
        spec["family"] == "loss_curve"
        and spec["population"] in ("D", "B")
        and spec["quarters"] in (2, 3, 5)
    ):
        legs = low_k10.score_all(spec, a, b)
        outcomes[:, 12:] = np.column_stack([legs[k] + 1 for k in LEGS])
    return outcomes


def compare(pool: ProcessPoolExecutor, section: str, count: int, index: int, evidence: Row) -> Row:
    np = import_module("numpy")
    grid, reps, banks = study.roster(section)
    width = len(grid)
    jobs = [
        (spec, study.seed(index, section, i, start), min(2000, count * reps - start))
        for i, spec in enumerate(grid)
        for start in range(0, count * reps, 2000)
    ]
    array = np.concatenate(list(pool.map(sample, jobs))).reshape(width, count * reps, 16)
    tape = array.transpose(1, 0, 2).reshape(count, -1, 16)
    correct = np.zeros((4, 5), np.int64)
    totals = np.zeros(4, np.int64)
    launches = 0
    for i, (cols, order) in enumerate(
        study.chronologies(section, index, count, reps, banks, width)
    ):
        records = tape[:, cols, :]
        cost, code, _ = low_replay.project(records[:, :, :12], order)
        charges = np.take_along_axis(cost, order, axis=1).astype(np.int64)
        excess = (charges - 20).cumsum(1)
        if (excess > 0).any() or (
            excess - np.minimum(0, np.minimum.accumulate(excess, axis=1)) > 60
        ).any():
            raise ArithmeticError("baseline over budget")
        launches += int(cost.sum())
        for j, pos in enumerate(evidence["panels"][i]["positions"]):
            spec = grid[i * (width // banks) + j]
            if (
                spec["family"] != "loss_curve"
                or spec["population"] not in ("D", "B")
                or spec["quarters"] not in (2, 3, 5)
            ):
                continue
            ix = np.arange(j, len(cols), width // banks)
            legs = records[:, ix, 12:]
            raw = legs[:, :, 0]
            if pos["key"] != spec["key"] or pos["counts"]["K10"] != [
                20 * raw.size,
                int((raw == 2).sum()),
                int((raw == 0).sum()),
                int((raw == 3).sum()),
            ]:
                raise ArithmeticError("raw K10 replay failed")
            target = spec["target"] + 1
            right = [int((code[:, ix] == target).sum()), *((legs == target).sum((0, 1)).tolist())]
            for row in (0, {2: 1, 3: 2, 5: 3}[spec["quarters"]]):
                totals[row] += raw.size
                correct[row] += right
    if int(totals[0]) != 24 * reps * count or not (totals[1:] == 8 * reps * count).all():
        raise ArithmeticError("unbalanced study")
    return dict(
        charged=launches,
        campaigns=width * reps * count,
        tape=evidence["tape_sha256"],
        scores={
            key: dict(
                draws=int(totals[i]),
                correct=dict(zip(("predictable", *LEGS), correct[i].tolist(), strict=True)),
            )
            for i, key in enumerate(("all", "q2", "q3", "q5"))
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verified = report.summarize(args.files)
    if args.output.exists() or any(k not in verified["sections"] for k in report.PRIMARY):
        parser.error("supply all three primary panels and a fresh destination")
    rows: Row = {}
    with ProcessPoolExecutor(args.workers) as pool:
        for path in args.files:
            doc = json.loads(path.read_bytes())
            for section, evidence in doc["studies"].items():
                if section in report.PRIMARY:
                    if section in rows:
                        raise ValueError("one index per primary required")
                    row = compare(pool, section, evidence["streams"], doc["index"], evidence)
                    rows[section] = row
                    print(section, row["scores"]["all"], flush=True)
    with args.output.open("x", encoding="ascii", newline="\n") as stream:
        json.dump(
            dict(stage="development only", qualified=False, sections=rows),
            stream,
            indent=2,
            sort_keys=True,
        )
        stream.write("\n")


if __name__ == "__main__":
    main()
