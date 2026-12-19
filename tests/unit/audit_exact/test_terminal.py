"""Independent finite-law oracles for the two terminal comparisons."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, combinations_with_replacement, product
from math import comb, prod

import pytest

from bench.audit_exact.terminal import LEVEL, hinge_threshold, simplex_pvalue


def _same_quantile(n: int, p: F, q: F) -> F:
    # Exhaust all hinge knots, with the original binomial masses. No tilt or recurrence.
    masses = [comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]
    values = [(1 - q) ** (n - k) * (1 - q + q / p) ** k for k in range(n + 1)]
    return min(
        c + sum(pi * max(F(0), w - c) for pi, w in zip(masses, values, strict=True)) * 40
        for c in [F(0), *values]
    )


def test_optimized_threshold_matches_direct_minimum() -> None:
    for n, p, q in product(range(1, 11), (F(1, 40), F(2, 5), F(3, 5)), (F(1, 4), F(63, 64))):
        assert hinge_threshold(n, p, q) == _same_quantile(n, p, q)
    assert float(hinge_threshold(445, F(19, 40), F(1, 10))) == pytest.approx(24.02471368907177)
    assert float(hinge_threshold(445, F(21, 40), F(1, 10))) == pytest.approx(20.811739045943597)


def test_strict_cutoff_when_every_success_is_too_common() -> None:
    p, q, n = F(3, 5), F(1, 4), 6
    assert p**n > LEVEL
    assert hinge_threshold(n, p, q) == (1 - q + q / p) ** n
    with pytest.raises(ValueError):
        hinge_threshold(True, p, q)
    with pytest.raises(ValueError):
        hinge_threshold(n, p, F(1))


def test_exact_heterogeneous_ternary_nulls() -> None:
    # Every independent multiset of ternary half-grid laws up to permutation
    # for n=6,8, with mean X at most p. Arithmetic in integer half-masses.
    laws = [(a, 2 - a - b, b) for a in range(3) for b in range(3 - a)]
    count = 0
    for n, p in product((6, 8), (F(2, 5), F(3, 5))):
        q = F(1, 4)
        h = hinge_threshold(n, p, q)
        factors = [1 - q + q * F(j, 2) / p for j in range(3)]
        for sample in combinations_with_replacement(laws, n):
            if sum(z + 2 * b for _, z, b in sample) > 4 * n * p:
                continue
            count += 1
            mass: dict[F, int] = {F(1): 1}
            for law in sample:
                ahead: dict[F, int] = defaultdict(int)
                for w, weight in mass.items():
                    for j, numerator in enumerate(law):
                        if numerator:
                            ahead[w * factors[j]] += weight * numerator
                mass = ahead
            assert sum(mass.values()) == 2**n
            assert 40 * sum(v for w, v in mass.items() if w > h) <= 2**n
    assert count == 1749


def test_merger_matches_independent_simplex_volume_formulas() -> None:
    for n in range(1, 11):
        # Unit-simplex corner cut by one nonzero coordinate.
        assert simplex_pvalue((F(0),) * (n - 1) + (F(3),)) == 1 - F(2, 3) ** n
        # The other corner, with all coordinates >= 1, is a scaled simplex.
        assert simplex_pvalue((F(2),) * n) == F(1, 2) ** n
        assert simplex_pvalue((F(1),) * n) == 1
        assert simplex_pvalue((F(0),) * n) == 1
    assert simplex_pvalue((F(1, 2), F(2))) == F(2, 3)
    assert simplex_pvalue((F(10), F(4))) == LEVEL
    for xs in combinations((F(1, 4), F(1, 2), F(1), F(3, 2), F(4), F(7)), 4):
        # Distinct-knot Lagrange formula, independently of the recurrence.
        t = (F(0), *xs)
        direct = sum((1 - x) ** 4 / prod(y - x for y in t if y != x) for x in t if x < 1)
        assert simplex_pvalue(xs) == simplex_pvalue(tuple(reversed(xs))) == direct
    with pytest.raises(ValueError):
        simplex_pvalue(())
    with pytest.raises(ValueError):
        simplex_pvalue((F(-1),))


def test_merger_superuniform_at_every_atom_of_independent_e_laws() -> None:
    # Each two-point distribution has mean exactly one. The selected laws
    # need not coincide. Check the entire discrete CDF, including ties.
    laws = []
    for low, high in product((F(0), F(1, 3), F(3, 4)), (F(2), F(10), F(80))):
        high_mass = (1 - low) / (high - low)
        laws.append(((low, 1 - high_mass), (high, high_mass)))
    for sample in combinations_with_replacement(laws, 3):
        mass: dict[F, F] = defaultdict(F)
        for outcomes in product(*sample):
            point = simplex_pvalue(tuple(x for x, _ in outcomes))
            mass[point] += prod(weight for _, weight in outcomes)
        cumulative = F(0)
        for point in sorted(mass):
            cumulative += mass[point]
            assert cumulative <= point
        assert cumulative == 1
