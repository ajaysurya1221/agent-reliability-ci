"""A/A test of ARCI's default rule on 72 real third-party agents (Terminal-Bench 2.0 leaderboard).

Each five-trial submission is compared with itself: two of its rounds play the baseline and two
play the candidate. The candidate is the same agent, so the true mean difference is zero and,
at any margin delta > 0, BLOCK is a wrong decision. Under ARCI's assumptions (independent rounds,
the same law in every round) each campaign's false-BLOCK probability is at most 1/40.

Two splits were fixed before running:

* ``sequential``: baseline rounds (1, 2), candidate rounds (3, 4). The candidate ran later in
  time, as when a saved run is compared with a newer run (``arci verdict`` on imported files).
* ``interleaved``: baseline rounds (1, 3), candidate rounds (2, 4). Both arms span the same time,
  closer to ``check-change``, which runs the arms adjacently in every round.

Round r is the r-th trial of a task by start time, as in ``tb2_analysis.py``. Errored pairs are
scored adversarially (no ERROR verdict) and, separately, under ARCI's default tolerance.
Output: ``results/tb2_aa.json``.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from tb2_analysis import _counts, arci_replay, five_trial_submissions, load, matrices  # noqa: E402

SPLITS = {"sequential": ((0, 1), (2, 3)), "interleaved": ((0, 2), (1, 3))}
MARGINS = {"10pt": Fraction(1, 10), "5pt": Fraction(1, 20), "2pt": Fraction(1, 50)}


def main() -> int:
    df = load(HERE.parent / "data" / "tb2_trials.csv.gz")
    subs = five_trial_submissions(df)
    tasks = sorted(df["task"].unique())
    out: dict[str, Any] = {"submissions": len(subs), "results": {}, "rows": []}
    tallies: dict[str, dict[str, dict[str, int]]] = {}
    for s in subs:
        y, e = matrices(df, s, tasks)
        row: dict[str, Any] = {"submission": s}
        for split, (base, cand) in SPLITS.items():
            ya, ea = y[:, list(base)], e[:, list(base)]
            yb, eb = y[:, list(cand)], e[:, list(cand)]
            cnt = _counts(ya, yb, ea, eb)
            row[split] = {
                "baseline_rate": float(ya.mean()),
                "candidate_rate": float(yb.mean()),
            }
            for name, delta in MARGINS.items():
                for tol, label in ((False, "adversarial"), (True, "default_tolerance")):
                    v, r = arci_replay(cnt, delta, len(tasks), tol)
                    key = f"{split}/{name}/{label}"
                    tallies.setdefault(key, {}).setdefault(v, 0)
                    tallies[key][v] += 1
                    row[split][f"{name}/{label}"] = [v, r]
        out["rows"].append(row)
    n = len(subs)
    for key, t in sorted(tallies.items()):
        blocks = t.get("BLOCK", 0)
        out["results"][key] = {
            "verdicts": t,
            "false_block_share": blocks / n,
            "bound": 1 / 40,
            "expected_false_blocks_at_bound": n / 40,
        }
    diffs = {
        split: [r[split]["candidate_rate"] - r[split]["baseline_rate"] for r in out["rows"]]
        for split in SPLITS
    }
    out["mean_candidate_minus_baseline_points"] = {
        k: float(100 * np.mean(v)) for k, v in diffs.items()
    }
    out["share_candidate_worse_by_5pt_or_more"] = {
        k: float(np.mean([d <= -0.05 for d in v])) for k, v in diffs.items()
    }
    res = HERE.parent / "results"
    res.mkdir(exist_ok=True)
    (res / "tb2_aa.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    blocked = [
        (r["submission"], r["sequential"]["baseline_rate"], r["sequential"]["candidate_rate"])
        for r in out["rows"]
        if r["sequential"]["5pt/adversarial"][0] == "BLOCK"
    ]
    print("sequential 5pt false BLOCKs:", blocked)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
