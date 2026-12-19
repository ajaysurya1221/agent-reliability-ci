"""Independent cross-check of the fixed-sample oracle bounds in ``bench/low_limits.json``.

For population D (four fifths of tasks pass with probability 9969/10000, the rest never pass)
the oracle knows the baseline rate. With independent arms under both the alternative P and a
boundary null Q, the baseline labels carry no information about P versus Q, so the most powerful
test (Neyman-Pearson, randomised) uses the candidate's success count on the active tasks only:
Binomial(n_active * rounds, c). Because ARCI's certificate lets Q couple the arms (any feasible
boundary law must be controlled), its bound can only be lower than this one. Agreement in that
direction, with the same order of magnitude, is the check.

Run: ``python ceiling_check.py`` (needs numpy and scipy). Prints one line per cell.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[3]


def np_power(n: int, c0: float, c1: float, alpha: float) -> float:
    k = np.arange(n + 1)
    q = binom.pmf(k, n, c0)
    p = binom.pmf(k, n, c1)
    # c1 > c0: the likelihood ratio increases in k, so reject Q for large k.
    acc = power = 0.0
    for i in range(n, -1, -1):
        if acc + q[i] <= alpha:
            acc += q[i]
            power += p[i]
        else:
            power += (alpha - acc) / q[i] * p[i]
            break
    return float(power)


def main() -> int:
    cert = json.loads((ROOT / "bench" / "low_limits.json").read_text())["results"]
    base = 9969 / 10000
    mean_base = 0.8 * base
    rows = []
    for tasks in (100, 200):
        for margin in (2, 3):
            for quarters in (2, 3):  # PASS-side cells; the oracle's PASS power
                theta = margin / 100 * quarters / 4
                c1 = base * (1 - theta / mean_base)
                c0 = base * (1 - (margin / 100) / mean_base)
                alpha = 1 / 40 if tasks == 100 else 1 / 72
                for rounds in (10, 20):
                    n = int(0.8 * tasks) * rounds
                    mine = np_power(n, c0, c1, alpha)
                    _lo, hi = cert[f"D/{tasks}/{margin}/{quarters}"]["fixed"][str(rounds)]
                    rows.append((f"D/{tasks}/{margin}/{quarters}", rounds, mine, hi / 1e6))
                    print(
                        f"D/{tasks}/{margin}/{quarters} rounds={rounds}: independent-Q oracle "
                        f"{mine:.4f}, certificate upper {hi / 1e6:.4f}, "
                        f"consistent={mine >= hi / 1e6 - 1e-6}"
                    )
    print("all consistent:", all(m >= c - 1e-6 for _, _, m, c in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
