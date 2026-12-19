"""Verify the portable CLINC150 chronology and separately resample it offline."""

from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from statistics import mean
from typing import Any

from bench.sparse_arrays import Design
from bench.sparse_disjoint import REPS, TARGETS, score
from bench.sparse_live_replay import BENCH, CLINC, compare
from bench.tuned.archive import read, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.worlds import Round
from bench.tuned_history import History

PANEL = BENCH / "sparse_clinc_panel.json"
SHA = "a31e5ab15f78df8a22f1411d3de7f510806fd390c7746031504784e809ac586a"


def load_panel(path: Path = PANEL) -> History:
    if sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != SHA:
        raise ValueError("unregistered CLINC panel")
    data = read(path)
    result = read(BENCH / "sparse_clinc_results.json")
    if (
        data["protocol_sha256"] != CLINC.protocol
        or data["rows_sha256"] != result["study"]["rows_sha256"]
        or result["status"] != "complete"
    ):
        raise ValueError("inconsistent source receipts")
    panel = History(data["task_ids"], [Round(*r) for r in data["rounds"]])
    replay = compare(tuple(panel.rounds), panel.tasks, CLINC)
    if any(value != result[key] for key, value in replay.items()):
        raise ValueError("chronological decision or launch mismatch")
    return panel


def resample(panel: History) -> dict[str, Any]:
    locks = read(BENCH / "sparse_lock.json")
    rows: dict[str, Any] = {}
    for n, m in product((100, 200), (2, 3)):
        design = Design("clinc150", n, m)
        part = score((design, panel.subset(n), locks[f"{n}:{m}"]))
        for key, row in part.items():
            row["task_ranks"] = [1, n]
            rows[key] = row
    summary: dict[str, Any] = {}
    for target in TARGETS.values():
        cells = [r for r in rows.values() if r["target"] == target]
        summary[target] = dict(
            power={
                k: mean(r[k]["verdicts"][target] / REPS for r in cells)
                for k in ("sparse", "agentstats")
            },
            gain=mean(r["gain"] for r in cells),
            mean_launches=mean(r["sparse"]["mean_launches"] for r in cells),
            max_mean_launches=max(r["sparse"]["mean_launches"] for r in cells),
            ahead=sum(r["gain"] > 0 for r in cells),
            tied=sum(r["gain"] == 0 for r in cells),
            behind=sum(r["gain"] < 0 for r in cells),
            mean_limit_misses=sum(not r["mean_limit_met"] for r in cells),
        )
    return dict(
        scope="Post hoc sensitivity analysis conditional on 20 paired CLINC150 rounds. "
        "Whole round resampling, random arm swaps, candidate thinning with expected loss "
        "of twice the margin. Do not pool with the original chronology or archival comparison.",
        comparator=COMPARATOR,
        paired_draws=len(rows) * REPS,
        panel_sha256_lf=SHA,
        original_chronology_verified=True,
        endpoints=summary,
        scenarios=rows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="also write an exploratory resampling analysis")
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        parser.error("--out must be new")
    panel = load_panel()
    print("All 12 CLINC comparisons reproduced")
    if args.out:
        result = resample(panel)
        write(args.out, result)
        print(result["paired_draws"], result["endpoints"])


if __name__ == "__main__":
    main()
