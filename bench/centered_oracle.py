"""Independent rational checks of Centered v2.1 wealth and round-clustered laws.

No validation data or statistical promotion decision. Compute the product
directly using Fraction, without the runtime's integer update or its grid.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from random import Random

from arci.centered import Pair
from arci.schema import Verdict
from bench.centered_round import factors
from bench.v21 import State

SEED = 15122026


def product(
    rows: Sequence[Pair],
    shifts: Sequence[int],
    scale: int,
    stake: int,
    points: int,
    sign: int,
) -> Fraction:
    """Evaluate the worst supported completion of every observed pair."""
    if sign not in (-1, 1) or not 0 <= stake <= 32 or scale < 1 or sum(shifts):
        raise ArithmeticError("invalid predictable bet")
    q = Fraction(sign * stake * 100, 64 * (100 - sign * points))
    margin = Fraction(points, 100)
    result = Fraction(1)
    for (shift, (left, right)), count in Counter(zip(shifts, rows, strict=True)).items():
        old = int(sign > 0) if left is None else left
        new = int(sign < 0) if right is None else right
        center = Fraction(shift, scale)
        floor = 1 + q * (-sign + margin - center)
        if floor < Fraction(1, 2):
            raise ArithmeticError("factor floor broken on the support")
        result *= (1 + q * (new - old + margin - center)) ** count
    return result


def campaigns(rng: Random, n: int, points: int, repetitions: int) -> tuple[int, int]:
    completed = shifted = 0
    for rep in range(repetitions):
        st = State(n, points)
        expected = [Fraction(1), Fraction(1)] if n == 100 else [Fraction(5, 9), Fraction(4, 5)]
        while not st.held and st.verdict == Verdict.INCONCLUSIVE:
            if st.round >= 20:
                raise ArithmeticError("launch cap exceeded")
            bets = st.forecast(0), st.forecast(1)
            choices: list[Pair] = [(1, 1) for _ in range(96 - rep % 6)]
            choices.extend([(1, 0), (1, 0), (0, 1), (0, 1)])
            if rep % 15 == 0:
                choices.append((1, None))
            rows = rng.choices(choices, k=n)
            k = (2 * n * points) // 100
            if rep % 4 == 0:
                rows[: 2 * k] = [(1, 0)] * k + [(0, 1)] * k
            if rep % 4 == 1:
                rows[: k + 4] = [(1, 0)] * (k + 2) + [(0, 1)] * 2
            for i, (vec, scale, stake) in enumerate(bets):
                shifted += any(vec)
                expected[i] *= product(rows, vec, scale, stake, points, 1 - 2 * i)
            st.step_pairs(rows)
            if tuple(expected) != st.wealths() or st.crossings != tuple(x >= 40 for x in expected):
                raise ArithmeticError("wealth or crossing differs from Fraction oracle")
            completed += 1
    return completed, shifted


def laws() -> int:
    """Two-point laws straddling the conditional null, including both extrema."""
    count = 0
    for margin in (Fraction(2, 100), Fraction(3, 100)):
        for sign in (1, -1):
            values = {i: factors(Fraction(i, 100), margin, sign) for i in range(-100, 101)}
            for a in range(-100, 2):
                for b in range(3, 101):
                    x, y = Fraction(a, 100), Fraction(b, 100)
                    weight = (y - margin) / (y - x)
                    for u, v in zip(values[a], values[b], strict=True):
                        if u < 0 or v < 0 or weight * u + (1 - weight) * v != 1:
                            raise ArithmeticError("invalid round factor at the boundary")
                    count += 1
    return count


def run() -> dict[str, object]:
    repetitions = 128
    rng = Random(SEED)
    rows = {
        f"{n}:{points}": campaigns(rng, n, points, repetitions)
        for n in (100, 200)
        for points in (2, 3)
    }
    return dict(
        seed=SEED,
        campaigns=len(rows) * repetitions,
        completed_rounds=sum(r[0] for r in rows.values()),
        shifted_directions=sum(r[1] for r in rows.values()),
        rounds_and_shifts=rows,
        boundary_laws=laws(),
        eligible_for_ci=False,
    )


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
