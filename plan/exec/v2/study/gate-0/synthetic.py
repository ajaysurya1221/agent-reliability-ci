"""Gate-0: a synthetic stand-in for the registered data, in the same file layout.

Hand-made pass rates; four of the twelve setups get a planted run-level drift and the
last one is weak enough for planted losses to be skipped. Used to
dry-run the whole count, and the independent recount, before any real outcome is read.

    python synthetic.py OUT_DIR      # writes OUT_DIR/<setup>/run-<N>.json and MANIFEST.sha256
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

import gate0


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    rng = random.Random("gate-0|synthetic-layout")
    tasks = [f"proj{i % 12}__proj{i % 12}-{1000 + 7 * i}" for i in range(500)]
    lines: list[str] = []
    for s, setup in enumerate(gate0.SETUPS):
        rates = [rng.choice([0, 0, 0, 0, 1, 1, 0.1, 0.3, 0.5, 0.7, 0.9]) for _ in tasks]
        if s == len(gate0.SETUPS) - 1:
            # One weak setup (about 8% passes), so the planted-loss skip rule is exercised.
            rates = [rate if i % 5 == 0 else 0 for i, rate in enumerate(rates)]
        # Every third setup drifts: each run shifts all its flaky tasks by one common amount.
        drift = [rng.gauss(0, 0.04 if s % 3 == 0 else 0) for _ in range(gate0.RUNS)]
        for run in range(gate0.RUNS):
            resolved = [
                task
                for task, rate in zip(tasks, rates, strict=True)
                if rng.random() < min(1, max(0, rate + (drift[run] if 0 < rate < 1 else 0)))
            ]
            rest = [task for task in tasks if task not in set(resolved)]
            report = {
                "schema_version": 2,
                "total_instances": 500,
                "resolved_ids": resolved,
                "unresolved_ids": rest[: len(rest) // 2],
                "empty_patch_ids": rest[len(rest) // 2 :],
                "error_ids": [],
            }
            body = json.dumps(report).encode()
            target = out / setup / f"run-{run}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            source = f"synthetic/{setup}/run_{run}/report.json"
            digest = hashlib.sha256(body).hexdigest()
            lines.append(f"{digest}  {setup}/run-{run}.json  {len(body)}  {source}")
    (out / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
