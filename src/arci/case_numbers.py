"""Exponential and logarithm that give the same bits everywhere, for the random-cases rule.

arci change-report plays a campaign again, often on another computer, and it must propose the same
bets. The functions of the math module may differ there in the last digit. These two use only
operations whose result IEEE 754 fixes: + - * / on doubles, frexp and ldexp. math.sqrt and math.fsum
are fixed as well. sum() is not used for floats, because Python 3.12 changed it.
"""

from __future__ import annotations

import sys
from math import factorial, floor, frexp, ldexp

_LN2 = 0.6931471805599453
_LN2_HIGH = 0.693147180369123816490  # its last 21 bits are zero, so its product with k is exact
_LN2_LOW = 1.90821492927058770002e-10
_SQRT_HALF = 0.7071067811865476
_EXP = tuple(1 / factorial(n) for n in range(13, -1, -1))
_LOG = tuple(2 / n for n in range(23, 1, -2))


def exact_floats(
    big: float = 1e16, bit: float = 2.9999, least: float = 2.2250738585072014e-308
) -> bool:
    """Whether this computer rounds floats as IEEE 754 says. Call it without arguments.

    A 32-bit build that rounds twice gives 1e16 + 4 here, and one that drops tiny numbers gives 0.
    They are arguments so that Python cannot work out the sums beforehand.
    """
    info = sys.float_info
    shape = info.radix == 2 and info.mant_dig == 53 and info.max_exp == 1024
    return shape and big + bit == 1e16 + 2.0 and least / 2.0 * 2.0 == least


def exp(x: float) -> float:
    """e to the power x. Zero below -708, where a result has fewer digits and ldexp may differ."""
    if x < -708.0:
        return 0.0
    k = floor(x / _LN2 + 0.5)
    r = (x - k * _LN2_HIGH) - k * _LN2_LOW
    total = 0.0
    for c in _EXP:
        total = total * r + c
    return ldexp(total, k)


def log(x: float) -> float:
    """The natural logarithm of x > 0."""
    m, k = frexp(x)
    if m < _SQRT_HALF:
        m *= 2.0
        k -= 1
    f = m - 1.0
    s = f / (2.0 + f)
    z = s * s
    tail = 0.0
    for c in _LOG:
        tail = (tail + c) * z
    half = 0.5 * f * f
    return k * _LN2_HIGH - ((half - (s * (half + tail) + k * _LN2_LOW)) - f)


def log1p(x: float) -> float:
    """log(1 + x) for x > -1, also exact for a tiny x."""
    u = 1.0 + x
    return x if u == 1.0 else log(u) * x / (u - 1.0)


def power(x: float, n: int) -> float:
    """x to the power of a small whole number n >= 0."""
    result = 1.0
    for _ in range(n):
        result *= x
    return result
