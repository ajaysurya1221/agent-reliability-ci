"""Offline challenger C has reproducible, precomputed, bounded stakes."""

from fractions import Fraction as F

import pytest

from bench.tuned_policy import precompute


@pytest.mark.parametrize("differ", [F(1, 20), F(1, 5), F(2, 5)])
def test_table_selection_uses_whole_previous_rounds(differ: F) -> None:
    plan = precompute(100, F(1, 50), 9, differ)
    assert plan.digest() == precompute(100, F(1, 50), 9, differ).digest()
    assert plan.digest() != precompute(100, F(1, 50), 8, differ).digest()
    for r in range(1, 10):
        for p, b in [(F(1), F(1)), (F(5), F(1)), (F(1), F(20)), (F(1, 10**50), F(1, 10**51))]:
            q = plan(r, p, b)
            assert 1 <= q * 64 <= 32 and (q * 64).denominator == 1
            distance = (40 / max(p, b)) ** 4
            bucket = min(64, ((distance.numerator - 1) // distance.denominator).bit_length())
            table = plan.passing if p >= b else plan.blocking
            assert q == F(table[9 - r][bucket], 64)
    with pytest.raises(ValueError):
        plan(10, F(1), F(1))
    with pytest.raises(ValueError):
        plan(1, F(0), F(1))


def test_large_unreduced_ratios_agree_at_direction_and_bucket_boundaries() -> None:
    policy = precompute(100, F(1, 50), 9)
    scale = 10**4500
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            p = (5 * scale + a, scale)
            q = (10 * scale + b, 2 * scale)
            for r in (1, 5, 9):
                table = policy.passing if 2 * a >= b else policy.blocking
                # At wealth 5 the distance is exactly 12 quarter bits.
                x = 13 if max(a, b) < 0 else 12
                assert policy.from_ratios(r, p, q) == F(table[-r][x], 64)


def test_table_rejects_impossible_or_oversized_models() -> None:
    for n, margin, k in [(0, F(1, 10), 12), (100, F(41, 100), 9), (501, F(1, 50), 10)]:
        with pytest.raises(ValueError):
            precompute(n, margin, k)


def test_nine_round_policy_can_pass_identical_outcomes() -> None:
    m = F(1, 50)
    policy = precompute(100, m, 9)
    p = b = F(1)
    for r in range(1, 10):
        q = policy(r, p, b)
        p *= (1 + q * m / (1 - m)) ** 100
        b *= (1 - q * m / (1 + m)) ** 100
        if p >= 40:
            break
    assert p >= 40 and b < 1
