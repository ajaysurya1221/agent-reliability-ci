"""Independent oracle safeguards on missing pairs and forecast limits."""

from fractions import Fraction
from random import Random

import pytest

from bench.centered_oracle import SEED, campaigns, product


@pytest.mark.parametrize("sign", [1, -1])
def test_missing_pair_uses_worst_completion(sign: int) -> None:
    q = Fraction(sign * 16 * 100, 64 * (100 - sign * 2))
    margin = Fraction(1, 50)
    for old, new in ((1, None), (None, 0), (None, None), (0, None), (None, 1)):
        actual = product([(old, new)], [0], 1, 16, 2, sign)
        expected = min(
            1 + q * (b - a + margin)
            for a in (0, 1)
            for b in (0, 1)
            if (old is None or old == a) and (new is None or new == b)
        )
        assert actual == expected
    with pytest.raises(ArithmeticError, match="predictable"):
        product([(1, 1)], [1], 1, 16, 2, sign)
    with pytest.raises(ArithmeticError, match="floor"):
        product([(1, 1), (1, 1)], [1, -1], 1, 32, 2, sign)


def test_short_oracle_runs_exercise_projected_shifts() -> None:
    for n in (100, 200):
        for points in (2, 3):
            completed, active = campaigns(Random(SEED), n, points, 4)
            assert 4 <= completed <= 4 * 20
            assert 0 < active <= 2 * completed
