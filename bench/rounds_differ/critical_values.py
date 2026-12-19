"""The 99th percentiles of chi-square held in `src/arci/change_rounds.py` (record 0032).

Run with ``python -m bench.rounds_differ.critical_values``. It prints the table for 1 to
199 degrees of freedom, six decimals each, and ``--check`` compares it with the source.

Method, in decimal arithmetic with 60 significant digits. The chance that chi-square with
`df` degrees is at most `x` is the regularized lower incomplete gamma function
`P(df/2, x/2)`, summed as the series `e^-t t^a / Gamma(a+1) * sum of t^n / ((a+1)...(a+n))`.
`Gamma` is a factorial for an even `df` and a product of half-integers times the square root
of pi for an odd one. Pi comes from Machin's formula. Newton's method finds the `x` with
`P = 0.99`, and the result is rounded to the nearest sixth decimal. The script then confirms
that 0.99 lies between `P` at half a unit of the sixth decimal below and above the entry.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

DIGITS = 60
MAX_DEGREES = 199
LEVEL = Decimal("0.99")
STEP = Decimal("0.000001")


def _arctan_inverse(n: int) -> Decimal:
    """arctan(1/n) by its power series."""
    x = Decimal(1) / n
    square = x * x
    term, total, k = x, x, 0
    while abs(term) > Decimal(10) ** -(DIGITS + 5):
        k += 1
        term = -term * square
        total += term / (2 * k + 1)
    return total


def _pi() -> Decimal:
    return 16 * _arctan_inverse(5) - 4 * _arctan_inverse(239)


def _gamma_plus_one(df: int, pi: Decimal) -> Decimal:
    """Gamma(df/2 + 1)."""
    if df % 2 == 0:
        result = Decimal(1)
        for k in range(2, df // 2 + 1):
            result *= k
        return result
    result = pi.sqrt()
    for k in range(1, df + 1, 2):
        result *= Decimal(k) / 2
    return result


def cdf(df: int, x: Decimal, pi: Decimal) -> Decimal:
    """P(chi-square with df degrees <= x), for x > 0."""
    a, t = Decimal(df) / 2, x / 2
    term = Decimal(1)
    total = Decimal(1)
    n = 0
    while term > total * Decimal(10) ** -(DIGITS - 5):
        n += 1
        term *= t / (a + n)
        total += term
    return (a * t.ln() - t).exp() / _gamma_plus_one(df, pi) * total


def density(df: int, x: Decimal, pi: Decimal) -> Decimal:
    a, t = Decimal(df) / 2, x / 2
    return ((a - 1) * t.ln() - t).exp() * a / _gamma_plus_one(df, pi) / 2


def percentile(df: int, pi: Decimal) -> Decimal:
    """The x with cdf(df, x) = 0.99, to far more than six decimals."""
    # Start above the answer (Wilson and Hilferty, plus a margin): the cdf is concave
    # there for df >= 2, so Newton's steps come down to the root without overshooting.
    z = Decimal("2.3263478740408408")
    spread = Decimal(2) / (9 * df)
    x = df * (1 - spread + z * spread.sqrt()) ** 3 + 1
    for _ in range(200):
        step = (cdf(df, x, pi) - LEVEL) / density(df, x, pi)
        x -= step
        if abs(step) < Decimal(10) ** -30:
            return x
    raise ArithmeticError(f"no convergence for {df} degrees of freedom")


def table() -> tuple[str, ...]:
    with localcontext() as context:
        context.prec = DIGITS
        pi = _pi()
        entries: list[str] = []
        for df in range(1, MAX_DEGREES + 1):
            entry = percentile(df, pi).quantize(STEP, rounding=ROUND_HALF_EVEN)
            if not cdf(df, entry - STEP / 2, pi) < LEVEL < cdf(df, entry + STEP / 2, pi):
                raise ArithmeticError(f"entry for {df} degrees of freedom is not the nearest")
            entries.append(str(entry))
        return tuple(entries)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="compare with the table in src/arci/change_rounds.py"
    )
    args = parser.parse_args(argv)
    entries = table()
    if args.check:
        from arci.change_rounds import CRITICAL_99

        same = entries == CRITICAL_99
        print("table matches the source" if same else "table DIFFERS from the source")
        return 0 if same else 1
    for start in range(0, len(entries), 8):
        print("    " + " ".join(entries[start : start + 8]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
