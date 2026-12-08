"""A threshold gate against ARCI on the same synthetic regression.

Fifty tasks. The old version passes each task with probability 99/100. The new version breaks
ten of them: those pass with probability 14/100, the rest stay at 99/100. The true mean loss is
17 points, more than ARCI's 10-point margin, yet the new version's true pass rate, 82%, is above
a common 80% threshold.

The script first simulates 1,000 single runs of the new version and counts how often an
"80% or more" threshold gate lets it ship. It then writes 12 rounds of paired labels for both
versions from one fixed seed (not chosen for its result) and prints the ARCI commands for them.
Nothing here calls a model; the labels are synthetic.
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

TASKS = 50
BROKEN = 10
ROUNDS = 12
OLD, NEW_BROKEN = 0.99, 0.14
TRIALS = 1000
THRESHOLD = 0.80
SEED = 2026


def main(out: Path) -> int:
    rng = random.Random(SEED)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [f"task-{i:02d}" for i in range(TASKS)]
    rows: dict[str, list[tuple[str, str, int]]] = {"baseline": [], "candidate": []}
    for round_ in range(1, ROUNDS + 1):
        for index, task in enumerate(tasks):
            old = rng.random() < OLD
            new = rng.random() < (NEW_BROKEN if index < BROKEN else OLD)
            rows["baseline"].append((task, "pass" if old else "fail", round_))
            rows["candidate"].append((task, "pass" if new else "fail", round_))
    for arm, records in rows.items():
        with (out / f"{arm}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(("task_id", "outcome", "round"))
            writer.writerows(records)
    shipped = 0
    for _ in range(TRIALS):
        passed = sum(
            rng.random() < (NEW_BROKEN if index < BROKEN else OLD) for index in range(TASKS)
        )
        shipped += passed / TASKS >= THRESHOLD
    print(
        f"Threshold gate ({THRESHOLD:.0%} or more on one run): the 17-point regression ships "
        f"in {shipped} of {TRIALS} simulated runs."
    )
    print("ARCI on the same labels:")
    rule, baseline, candidate = out / "rule.yaml", out / "baseline.csv", out / "candidate.csv"
    print(f"  arci verdict-rule --tasks {baseline} --max-rounds {ROUNDS} --out {rule}")
    print(f"  arci verdict {rule} --baseline {baseline} --candidate {candidate}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "naive-gate-labels")))
