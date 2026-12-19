"""Deterministic offline A/A fixture. Never reuse these public coins in a live run."""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from hashlib import sha256
from math import sqrt
from pathlib import Path
from random import Random
from statistics import mean
from typing import Any

from bench.paired_pilot import (
    BALANCED,
    CONNECT,
    MAXIMUM,
    ROUNDS,
    TASKS,
    VERSION,
    first_design,
    public_item,
    schedule,
)
from bench.tuned.archive import dump, write


def classify(prompt: str) -> str:
    """Local perfect grader to isolate assignment from model variation."""
    match = re.search(r"gives the (\w+) of [0-9]+ and [0-9]+\?$", prompt)
    if match is None:
        raise ValueError("unexpected pilot task")
    return {"product": "multiply", "difference": "subtract", "ratio": "divide", "sum": "add"}[
        match[1]
    ]


def run(*, balanced: bool = False) -> dict[str, Any]:
    # These streams are public, reproducible test fixtures. They cannot be used
    # as the hidden commitments required for real concurrent assignments.
    version = BALANCED if balanced else VERSION
    assignments = Random(version + "/fixture-assignment")
    shocks = Random(version + "/fixture-exposure")
    tape = [assignments.getrandbits(1) for _ in range((TASKS + 1) * (ROUNDS + 1))]
    panel = [public_item(i, balanced=balanced) for i in range(CONNECT + TASKS)]
    labels = {key: classify(prompt) == answer for key, prompt, answer in panel}
    if len(labels) != CONNECT + TASKS or not all(labels.values()):
        raise ValueError("public fixture failed to self-grade")
    totals: dict[tuple[int, str], Counter[str]] = defaultdict(Counter)
    digest = sha256()
    n = 0
    for call in schedule(MAXIMUM["connect"], MAXIMUM["aa"], balanced=balanced):
        raw = labels[call.task]
        grade = raw and not (call.exposed and shocks.randrange(5) < 2)
        coin = call.private_coin_index
        arm = "connect" if coin is None else "candidate" if tape[coin] == call.slot else "baseline"
        digest.update(dump((call, arm, raw, grade)) + b"\n")
        n += 1
        if arm != "connect":
            row = totals[call.round, call.design]
            row[arm] += int(grade)
            row[arm + "_raw"] += int(raw)
    rows: list[dict[str, Any]] = []
    for t in range(ROUNDS + 1):
        loss: dict[str, float] = {}
        for design in ("blocked", "paired"):
            row = totals[t, design]
            if row["baseline_raw"] != TASKS or row["candidate_raw"] != TASKS:
                raise ValueError("incomplete arm")
            loss[design] = 100 * (row["baseline"] - row["candidate"]) / TASKS
        rows.append(
            dict(
                round=t,
                first_design=first_design(t, balanced=balanced),
                baseline_minus_candidate_pp=loss,
            )
        )
    shocked = [x["baseline_minus_candidate_pp"] for x in rows[1:]]
    return dict(
        scope="Synthetic offline fixture only. Perfect local grades. "
        "No assessments of provider behavior, interference or live timing.",
        schedule=version,
        task_runs=n,
        spent_microusd=0,
        receipt_sha256=digest.hexdigest(),
        raw_correct=n,
        missing=0,
        rounds=rows,
        mean_absolute_imbalance_change_pp=mean(
            abs(x["paired"]) - abs(x["blocked"]) for x in shocked
        ),
        mean_paired_shift_pp=mean(x["paired"] for x in shocked),
        mean_abs_pp={d: mean(abs(x[d]) for x in shocked) for d in ("blocked", "paired")},
        theoretical_rms_pp=dict(
            blocked=100 * sqrt(0.4**2 + 0.4 * 0.6 / TASKS), paired=100 * sqrt(0.4 / TASKS)
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--v2", action="store_true", help="balanced pilot with four paired tasks per wave"
    )
    args = parser.parse_args()
    result = run(balanced=args.v2)
    write(args.out, result)
    print(
        result["task_runs"],
        "offline task runs, mean absolute imbalance (points)",
        result["mean_abs_pp"],
    )
