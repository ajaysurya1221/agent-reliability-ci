"""Expected log-growth of ARCI's PASS wealth per pair, for the default stakes and the best one.

For an unchanged agent with independent arms that each pass a task with probability p, a pair
differs by -1 or +1 with probability p(1-p) each and ties otherwise. ARCI's PASS factor at stake q
and margin delta is 1 + q (d + delta) / (1 - delta) (docs/STATISTICS_SUITE.md). A component's
wealth grows only if its expected log-factor is positive. The script prints, for each p and
delta, the expected log-growth at q = 1/4 and q = 1/2 (ARCI's default mixture components), the
growth-optimal constant stake and its growth, and the information floor for an all-tie run:
the smallest n with (1 - delta)^n <= alpha/2, below which no valid test can PASS on ties alone.

Exact arithmetic is not needed here; this is a closed-form expectation. Run:
``python stake_growth.py`` (standard library only). Output: ``results/stake_growth.txt``.
"""

from __future__ import annotations

import math
from pathlib import Path


def growth(q: float, delta: float, p: float) -> float:
    disc = p * (1 - p)
    tie = 1 - 2 * disc

    def term(d: int) -> float:
        return math.log(1 + q * (d + delta) / (1 - delta))

    return disc * term(-1) + tie * term(0) + disc * term(1)


def best(delta: float, p: float) -> tuple[float, float]:
    grid = [i / 1000 for i in range(1, 1000)]
    q = max(grid, key=lambda x: growth(x, delta, p))
    return q, growth(q, delta, p)


def main() -> int:
    alpha = 1 / 20
    lines = [
        "p      delta  disc   g(q=1/4)    g(q=1/2)    best q  g(best)    all-tie floor (pairs)",
    ]
    for delta in (1 / 10, 1 / 20, 1 / 50):
        floor = math.ceil(math.log(alpha / 2) / math.log(1 - delta))
        for p in (0.95, 0.9, 0.8, 0.7, 0.5):
            q, g = best(delta, p)
            lines.append(
                f"{p:<6} {delta:<6.3f} {2 * p * (1 - p):<6.3f} {growth(0.25, delta, p):+.6f}  "
                f"{growth(0.5, delta, p):+.6f}  {q:<6.3f}  {g:+.6f}  {floor}"
            )
    text = "\n".join(lines) + "\n"
    print(text, end="")
    out = Path(__file__).resolve().parent.parent / "results" / "stake_growth.txt"
    out.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
