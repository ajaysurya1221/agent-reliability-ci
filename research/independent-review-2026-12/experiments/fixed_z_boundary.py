"""Boundary error check for the one-look paired z-test used as a comparator in ``oc_levers.py``.

For each of the nine real baselines, the candidate's per-task pass probability is scaled down
proportionally so that the mean loss equals the margin exactly (Delta = -delta). PASS is then
an error. The z-test's false-PASS rate is simulated (40,000 draws per law). ARCI's own
false-PASS probability is bounded by 1/40 by proof and is not recomputed here (its exact kernel
is slow on these rational laws). Output:
``results/fixed_z_boundary.json``.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oc_levers import fixed_z  # noqa: E402
from tb2_analysis import five_trial_submissions, load, matrices  # noqa: E402


def main() -> int:
    df = load(HERE.parent / "data" / "tb2_trials.csv.gz")
    subs = five_trial_submissions(df)
    tasks = sorted(df["task"].unique())
    k = {s: matrices(df, s, tasks)[0].sum(axis=1) for s in subs}
    mean = {s: float(k[s].mean() / 5) for s in subs}
    ranked = sorted(subs, key=lambda s: mean[s])
    bases = [ranked[int(np.rint(q * (len(ranked) - 1)))] for q in np.linspace(0.1, 0.9, 9)]
    rng = np.random.Generator(np.random.PCG64(20261224))
    rows = []
    for delta in (Fraction(1, 10), Fraction(1, 20)):
        for s in bases:
            pa = [Fraction(int(x), 5) for x in k[s]]
            m = sum(pa) / len(pa)
            scale = 1 - delta / m
            pb = [x * scale for x in pa]
            for rounds in (5, 10):
                z = fixed_z(
                    np.array([float(x) for x in pa]),
                    np.array([float(x) for x in pb]),
                    float(delta),
                    rounds,
                    False,
                    rng,
                    n_sim=40000,
                )
                rows.append(
                    {
                        "baseline": s,
                        "delta": str(delta),
                        "rounds": rounds,
                        "z_false_pass": z["pass"],
                    }
                )
                print(rows[-1], flush=True)
    out = {
        "rows": rows,
        "max_z_false_pass": max(r["z_false_pass"] for r in rows),
        "mean_z_false_pass": float(np.mean([r["z_false_pass"] for r in rows])),
        "target": 1 / 40,
    }
    (HERE.parent / "results" / "fixed_z_boundary.json").write_text(json.dumps(out, indent=1) + "\n")
    print({k2: v for k2, v in out.items() if k2 != "rows"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
