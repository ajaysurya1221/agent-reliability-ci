"""Which levers move ARCI's power? Exact operating characteristics on real task laws.

Every probability below comes from ARCI's own exact kernel, ``arci.suite_stats.
operating_characteristics`` (independent cells, identical across rounds, complete-round looks),
so nothing is simulated except the fixed-sample comparator in section 3.

Task laws are taken from the public Terminal-Bench 2.0 leaderboard (``data/tb2_trials.csv.gz``):
a submission's per-task pass probability is its observed k/5. These are plausible real
heterogeneous laws, not estimates of any agent's true rates.

Designs compared, all with the released rule (alpha 1/20, stakes {1/4, 1/2}, threshold 40):

* ``independent``: the two arms of a pair are independent (ARCI's usual situation).
* ``coupled``: the two arms share randomness so that a pair differs only when it must
  (maximal coupling: P(minus) = max(0, pA - pB), P(plus) = max(0, pB - pA)). ARCI's proof allows
  any within-pair dependence, so this is the same rule with the same guarantee.
* ``stakes8``: independent arms, the eight-stake set {1/32,...,15/16} (allowed by the schema).

Section 3 compares with a fixed-sample, one-look paired z-test on the same budget, by simulation.

Scenario choice was fixed before any result was computed: nine baselines at the 10th..90th
percentiles of the 72 five-trial submissions' pass rates; for regressions, every real pair whose
gap lies in [1.5, 2.5] x margin, thinned to at most 9 pairs by taking every k-th in gap order.
"""

from __future__ import annotations

import json
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

from tb2_analysis import five_trial_submissions, load, matrices  # noqa: E402

from arci.suite_stats import SuiteRule, operating_characteristics  # noqa: E402

DEFAULT = (Fraction(1, 4), Fraction(1, 2))
STAKES8 = tuple(
    Fraction(n, d) for n, d in ((1, 32), (1, 16), (1, 8), (1, 4), (1, 2), (3, 4), (7, 8), (15, 16))
)
Law = tuple[Fraction, Fraction, Fraction]


def law_independent(pa: Fraction, pb: Fraction) -> Law:
    m, p = pa * (1 - pb), (1 - pa) * pb
    return (m, 1 - m - p, p)


def law_coupled(pa: Fraction, pb: Fraction) -> Law:
    m, p = max(Fraction(0), pa - pb), max(Fraction(0), pb - pa)
    return (m, 1 - m - p, p)


def oc(
    laws: list[Law], delta: Fraction, stakes: tuple[Fraction, ...], rounds: int
) -> dict[str, float]:
    rule = SuiteRule(Fraction(1, 20), delta, stakes, len(laws), rounds, 0)
    r = operating_characteristics(laws, rule)
    return {
        "pass": float(r.p_pass),
        "block": float(r.p_block),
        "inconclusive": float(r.p_inconclusive),
        "expected_pairs": float(r.expected_pairs),
    }


def fixed_z(
    pa: np.ndarray,
    pb: np.ndarray,
    delta: float,
    rounds: int,
    coupled: bool,
    rng: np.random.Generator,
    n_sim: int = 20000,
) -> dict[str, float]:
    """One look after all rounds: PASS if the 97.5% lower bound of the mean difference > -delta,
    BLOCK if the 97.5% upper bound < -delta. Fixed-suite variance from per-task sample variances."""
    n = len(pa)
    u = rng.random((n_sim, n, rounds))
    if coupled:
        a = u < pa[None, :, None]
        b = u < pb[None, :, None]
    else:
        a = u < pa[None, :, None]
        b = rng.random((n_sim, n, rounds)) < pb[None, :, None]
    d = b.astype(np.int8) - a.astype(np.int8)
    mean_c = d.mean(axis=2)
    var_c = d.var(axis=2, ddof=1) / rounds
    est = mean_c.mean(axis=1)
    se = np.sqrt(var_c.sum(axis=1)) / n
    lo, hi = est - 1.96 * se, est + 1.96 * se
    passed = lo > -delta
    blocked = (hi < -delta) & ~passed
    return {"pass": float(passed.mean()), "block": float(blocked.mean())}


def main() -> int:
    t0 = time.time()
    df = load(ROOT / "research" / "independent-review-2026-12" / "data" / "tb2_trials.csv.gz")
    subs = five_trial_submissions(df)
    tasks = sorted(df["task"].unique())
    rates = {s: matrices(df, s, tasks)[0] for s in subs}
    k = {s: rates[s].sum(axis=1) for s in subs}
    mean = {s: float(rates[s].mean()) for s in subs}
    ranked = sorted(subs, key=lambda s: mean[s])
    bases = [ranked[int(np.rint(q * (len(ranked) - 1)))] for q in np.linspace(0.1, 0.9, 9)]
    rng = np.random.Generator(np.random.PCG64(20261222))
    out: dict[str, Any] = {"unchanged": [], "regression": []}

    def fr(s: str) -> list[Fraction]:
        return [Fraction(int(x), 5) for x in k[s]]

    for delta in (Fraction(1, 10), Fraction(1, 20)):
        for s in bases:
            p = fr(s)
            row: dict[str, Any] = {"baseline": s, "rate": mean[s], "delta": str(delta)}
            for rounds in (5, 10):
                ind = [law_independent(x, x) for x in p]
                cpl = [law_coupled(x, x) for x in p]
                row[f"R{rounds}"] = {
                    "independent": oc(ind, delta, DEFAULT, rounds),
                    "coupled": oc(cpl, delta, DEFAULT, rounds),
                    "stakes8": oc(ind, delta, STAKES8, rounds),
                    "fixed_z_independent": fixed_z(
                        np.array([float(x) for x in p]),
                        np.array([float(x) for x in p]),
                        float(delta),
                        rounds,
                        False,
                        rng,
                    ),
                }
            out["unchanged"].append(row)
            print("unchanged", delta, s, f"{time.time() - t0:.0f}s", flush=True)
        # Real regressions with gap in [1.5, 2.5] x margin.
        pairs = []
        for a in subs:
            for b in subs:
                gap = mean[a] - mean[b]
                if 1.5 * float(delta) <= gap <= 2.5 * float(delta):
                    pairs.append((gap, a, b))
        pairs.sort()
        step = max(1, len(pairs) // 9)
        chosen = pairs[::step][:9]
        for gap, a, b in chosen:
            pa, pb = fr(a), fr(b)
            row = {
                "baseline": a,
                "candidate": b,
                "gap": gap,
                "delta": str(delta),
                "eligible_pairs": len(pairs),
            }
            for rounds in (5, 10):
                row[f"R{rounds}"] = {
                    "independent": oc(
                        [law_independent(x, y) for x, y in zip(pa, pb, strict=True)],
                        delta,
                        DEFAULT,
                        rounds,
                    ),
                    "coupled": oc(
                        [law_coupled(x, y) for x, y in zip(pa, pb, strict=True)],
                        delta,
                        DEFAULT,
                        rounds,
                    ),
                    "stakes8": oc(
                        [law_independent(x, y) for x, y in zip(pa, pb, strict=True)],
                        delta,
                        STAKES8,
                        rounds,
                    ),
                    "fixed_z_independent": fixed_z(
                        np.array([float(x) for x in pa]),
                        np.array([float(x) for x in pb]),
                        float(delta),
                        rounds,
                        False,
                        rng,
                    ),
                }
            out["regression"].append(row)
            print("regression", delta, a, b, f"{time.time() - t0:.0f}s", flush=True)
    res = HERE.parent / "results"
    res.mkdir(exist_ok=True)
    (res / "oc_levers.json").write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
