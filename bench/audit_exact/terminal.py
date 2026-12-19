"""Exact fixed-horizon calculations for predeclared, independent observations."""

from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from math import comb

LEVEL = Fraction(1, 40)


def _rational(value: object) -> None:
    if not isinstance(value, Fraction):
        raise ValueError("expected an exact Fraction")


def _knots(n: int, p: Fraction, q: Fraction) -> tuple[int, Fraction, Fraction]:
    """k = lower 97.5% binomial quantile. Return k and two strict upper tails.

    Walk down from n in integer mass units. Under the tilt, the probability
    of each endpoint outcome equals its original mass times its wealth.
    """
    tilted = p + q * (1 - p)
    a, b = p.numerator, p.denominator
    u, v = tilted.numerator, tilted.denominator
    total, tilted_total = b**n, v**n
    mass, shifted = a**n, u**n
    tail = shifted_tail = 0
    for k in range(n, -1, -1):
        if (tail + mass) * LEVEL.denominator > total * LEVEL.numerator:
            return k, Fraction(tail, total), Fraction(shifted_tail, tilted_total)
        tail += mass
        shifted_tail += shifted
        mass = mass * k * (b - a) // ((n - k + 1) * a)
        shifted = shifted * k * (v - u) // ((n - k + 1) * u)
    raise ArithmeticError("binomial masses did not sum to one")


@lru_cache(maxsize=128, typed=True)
def hinge_threshold(n: int, p: Fraction, q: Fraction) -> Fraction:
    """Terminal *strict* threshold for product_i (1-q+q X_i/p).

    H0: independent X_i in [0,1] with mean averaged over i at most p.
    For any fixed c, (wealth-c)_+ is convex in each X_i. Replacing each
    with an independent Bernoulli of equal mean increases its expectation.
    On endpoints, the hinge is increasing and convex in the success count.
    Pairwise averaging Bernoulli rates thus increases its expectation again
    (the coefficient of the product of two rates is a second difference).
    The null bound follows by increasing the common success probability to p.

    For B~Bin(n,p), w(b)=(1-q)^(n-b)*(1-q+q/p)^b, this proves
      E[(wealth-c)_+] <= E[(w(B)-c)_+] = P_tilt(B>k) - c P_p(B>k)
    at c=w(k). Markov gives level 1/40 above c + 40 times this bound.
    The upper quantile minimizes the threshold over the hinge knots. If
    k=n, the threshold equals the maximum wealth and no outcome rejects.
    """
    _rational(p)
    _rational(q)
    if type(n) is not int or n < 1 or not (0 < p < 1 and 0 < q < 1):
        raise ValueError("need a positive sample size and interior p and q")
    k, tail, tilted_tail = _knots(n, p, q)
    c = (1 - q) ** (n - k) * (1 - q + q / p) ** k
    h = c + (tilted_tail - c * tail) / LEVEL
    if h < c or not 1 < h <= 1 / LEVEL:
        raise ArithmeticError("invalid hinge threshold")
    return h


def simplex_pvalue(values: tuple[Fraction, ...]) -> Fraction:
    """Vlassis & Thomas, Theorem 1 (arXiv:2607.08415), one terminal read.

    For independent nonnegative X_r with E[X_r] <= 1, the uniform-simplex
    volume P(sum D_r X_r <= 1 | X), D~Dirichlet(1,...,1) with an extra slack
    coordinate, is a p-value. The simplex CDF is the order-R divided
    difference of (1-t)_+^R on knots (0,X_1,...,X_R), times (-1)^R.
    Repeated knots use exact derivatives divided by factorials. A knot at
    one can repeat at most R times because of the slack zero, so the
    derivative of order R at the kink is never requested.
    """
    if not values:
        raise ValueError("empty merger")
    for value in values:
        _rational(value)
        if value < 0:
            raise ValueError("negative e-value")
    n = len(values)
    knots = [Fraction(0), *sorted(values)]
    diff = [max(Fraction(0), 1 - t) ** n for t in knots]
    for order in range(1, n + 1):
        for i in range(n + 1 - order):
            left, right = knots[i], knots[i + order]
            if left == right:
                diff[i] = comb(n, order) * (1 - left) ** (n - order) if left < 1 else Fraction(0)
            else:
                # Reverse the numerator to absorb one factor of (-1) per level.
                diff[i] = (diff[i] - diff[i + 1]) / (right - left)
    if not 0 <= diff[0] <= 1:
        raise ArithmeticError("invalid simplex probability")
    return diff[0]
