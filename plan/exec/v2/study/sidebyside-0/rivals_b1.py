"""Rival rules of benchmark B1, copied line for line from b1-gate-benchmark/gates.py.

Source: commit 4618a26, git blob 0ffa12609cabb8b7121a411d9fb7c09405c9dca2, file SHA-256
99c0bce24f414f578971f70104712a113adb0838980788f3327d16a2f276de66.
Left out: the lines that need the arci package (the ARCI gate and the B1 rule object), the gates
that do not test a margin, and the B1 driver. Nothing else is changed.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from fractions import Fraction
from functools import lru_cache
from random import Random
from statistics import NormalDist
from typing import NamedTuple

RESAMPLES = 2_000
Z = NormalDist().inv_cdf(0.975)


class Counts(NamedTuple):
    neither: int
    plus: int  # candidate alone passed
    minus: int  # baseline alone passed
    both: int


class Decision(NamedTuple):
    verdict: str
    pairs: int


def classify(lower: float | Fraction, upper: float | Fraction, target: float | Fraction) -> str:
    if lower > target:
        return "PASS"
    if upper < target:
        return "BLOCK"
    return "INCONCLUSIVE"



def bootstrap_interval(plus: int, minus: int, n: int, rng: Random) -> tuple[Fraction, Fraction]:
    """2,000 iid bootstrap means via the exact multinomial resampling law."""
    if plus + minus == 0 or plus == n or minus == n:
        value = Fraction(plus - minus, n)
        return value, value
    binomial = rng.binomialvariate
    if plus == 0 or minus == 0:
        sign = 1 if plus else -1
        p = (plus + minus) / n
        values = sorted(sign * binomial(n, p) for _ in range(RESAMPLES))
    else:
        p = plus / n
        conditional_minus = minus / (n - plus)
        values = []
        for _ in range(RESAMPLES):
            pos = binomial(n, p)
            neg = binomial(n - pos, conditional_minus)
            values.append(pos - neg)
        values.sort()

    def percentile(numerator: int) -> Fraction:
        index, remainder = divmod((RESAMPLES - 1) * numerator, 40)
        return Fraction(values[index] * (40 - remainder) + values[index + 1] * remainder, 40 * n)

    return percentile(1), percentile(39)



@lru_cache(maxsize=64)
def cs_width(n: int) -> float:
    # Howard et al. (2021), two-sided normal mixture. Range 2 gives V_n=n.
    rho = 20
    return math.sqrt((n + rho) * math.log((n + rho) / (rho * 0.05**2))) / n


def cs_gate(rounds: Sequence[Counts], target: float) -> Decision:
    total = n = 0
    for counts in rounds:
        n += sum(counts)
        total += counts.plus - counts.minus
        width = cs_width(n)
        verdict = classify(total / n - width, total / n + width, target)
        if verdict != "INCONCLUSIVE":
            return Decision(verdict, n)
    return Decision("INCONCLUSIVE", n)


@lru_cache(maxsize=8192)
def tango_interval(plus: int, minus: int, n: int) -> tuple[float, float]:
    """Invert Tango's uncorrected paired score test (1998), including boundary MLEs."""
    difference = (plus - minus) / n
    discordance = (plus + minus) / n

    def accepted(d: float) -> bool:
        # Under D=d the nuisance s=P(discordant) is in [|d|,1].
        # The larger likelihood root includes the endpoint when a cell is empty.
        b = discordance + difference * d
        c = difference * d - (1 - discordance) * d * d
        s = (b + math.sqrt(max(0.0, b * b - 4 * c))) / 2
        s = min(1.0, max(abs(d), s))
        return n * (difference - d) ** 2 <= Z**2 * (s - d * d)

    def endpoint(outside: float) -> float:
        inside = difference
        for _ in range(54):
            mid = (inside + outside) / 2
            if accepted(mid):
                inside = mid
            else:
                outside = mid
        return (inside + outside) / 2

    return endpoint(-1.0), endpoint(1.0)
