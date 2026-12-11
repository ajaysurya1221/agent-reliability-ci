"""Offline child for the "rounds differ" tests (record 0032): outcomes that depend on the round.

Arguments: MODE SIZE --junitxml=PATH. It writes a CSV of SIZE tasks to PATH.

- ``steady``: in every round the new version loses the first six tasks and gains the next
  six. Every round has the same counts.
- ``swing``: in odd rounds the new version loses the first six tasks; in even rounds it
  gains them. The loss swings by 24 points from round to round.
- ``swing-error``: as ``swing``, and in round 3 the new version reports an error for the
  last three tasks. Three, so that the statistic printed with two decimals differs from the
  one of ``swing``: 48.02 when the errored pairs are left out, 48.00 if they were counted.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SHARE = 6
ERRORED = 3


def outcome(mode: str, arm: str, round_number: int, task: int, size: int) -> str:
    if round_number == 0:
        return "pass"
    if mode == "steady":
        failing = range(SHARE) if arm == "candidate" else range(SHARE, 2 * SHARE)
        return "fail" if task in failing else "pass"
    errors = mode == "swing-error" and arm == "candidate" and round_number == 3
    if errors and task >= size - ERRORED:
        return "error"
    loser = "candidate" if round_number % 2 else "baseline"
    return "fail" if arm == loser and task < SHARE else "pass"


def main() -> int:
    mode, size, output = sys.argv[1:]
    path = Path(output.removeprefix("--junitxml="))
    arm = os.environ["ARCI_CHANGE_ARM"]
    round_number = int(os.environ["ARCI_CHANGE_ROUND"])
    rows = [
        f"task-{n:02d},{outcome(mode, arm, round_number, n, int(size))},{round_number}\n"
        for n in range(int(size))
    ]
    path.write_text("task_id,outcome,round\n" + "".join(rows))
    return int(any(",pass," not in row for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
