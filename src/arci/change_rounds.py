"""Experimental "rounds differ" flag for the interval rule (record 0032).

The interval of rule arci-change/3 is proved for task pairs that vary independently within
a round, with the same mean loss in every round. This module asks one question of the rounds
a campaign ran: did the loss change from round to round by more than independent tasks
would give? It only adds a line of text. It changes no verdict, exit code or sealed field.

The statistic is the usual homogeneity statistic for the loss-minus-gain difference of each
round. Integers and fractions decide; no floating-point value is used.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Protocol

MIN_ROUNDS = 4
MAX_DEGREES = 199
# The flag is not evaluated with fewer differing pairs (losses plus gains) than this many
# for each round kept. Chosen from the null simulation of record 0032, before any look at
# how often the flag finds a real shift.
MIN_DIFFERING_PER_ROUND = 1

# 99th percentile of chi-square for 1 to 199 degrees of freedom, rounded to six decimals.
# Computed by bench/rounds_differ/critical_values.py; tests recompute every entry.
_TABLE = """
    6.634897 9.210340 11.344867 13.276704 15.086272 16.811894 18.475307 20.090235
    21.665994 23.209251 24.724970 26.216967 27.688250 29.141238 30.577914 31.999927
    33.408664 34.805306 36.190869 37.566235 38.932173 40.289360 41.638398 42.979820
    44.314105 45.641683 46.962942 48.278236 49.587884 50.892181 52.191395 53.485772
    54.775540 56.060909 57.342073 58.619215 59.892500 61.162087 62.428121 63.690740
    64.950071 66.206236 67.459348 68.709513 69.956832 71.201400 72.443307 73.682639
    74.919474 76.153891 77.385962 78.615756 79.843338 81.068772 82.292117 83.513430
    84.732766 85.950176 87.165711 88.379419 89.591344 90.801532 92.010024 93.216860
    94.422079 95.625719 96.827816 98.028403 99.227515 100.425184 101.621441 102.816314
    104.009834 105.202028 106.392923 107.582545 108.770919 109.958069 111.144019 112.328793
    113.512410 114.694895 115.876266 117.056544 118.235749 119.413900 120.591015 121.767111
    122.942207 124.116319 125.289463 126.461656 127.632913 128.803249 129.972679 131.141217
    132.308877 133.475672 134.641617 135.806723 136.971004 138.134471 139.297137 140.459013
    141.620111 142.780442 143.940016 145.098844 146.256938 147.414305 148.570958 149.726905
    150.882155 152.036719 153.190604 154.343821 155.496377 156.648281 157.799541 158.950166
    160.100163 161.249540 162.398305 163.546466 164.694028 165.841001 166.987390 168.133203
    169.278446 170.423127 171.567251 172.710824 173.853854 174.996347 176.138307 177.279742
    178.420656 179.561057 180.700949 181.840337 182.979228 184.117626 185.255537 186.392965
    187.529917 188.666396 189.802408 190.937957 192.073048 193.207686 194.341876 195.475620
    196.608925 197.741794 198.874232 200.006243 201.137830 202.268999 203.399752 204.530095
    205.660030 206.789561 207.918693 209.047428 210.175771 211.303725 212.431294 213.558481
    214.685289 215.811722 216.937783 218.063476 219.188803 220.313769 221.438375 222.562625
    223.686522 224.810069 225.933269 227.056125 228.178639 229.300816 230.422656 231.544164
    232.665341 233.786191 234.906717 236.026920 237.146803 238.266369 239.385621 240.504560
    241.623190 242.741512 243.859529 244.977244 246.094658 247.211775 248.328596
"""
CRITICAL_99: tuple[str, ...] = tuple(_TABLE.split())

# Losses, ties and gains of one round alone. Errored pairs are not counted.
RoundCounts = tuple[int, int, int]


class Totals(Protocol):
    """Counts through one round end, as a look of the interval rule holds them."""

    @property
    def losses(self) -> int: ...

    @property
    def ties(self) -> int: ...

    @property
    def gains(self) -> int: ...


@dataclass(frozen=True)
class RoundsDiffer:
    """The statistic, its degrees of freedom, the value it is compared with, and the answer."""

    statistic: Fraction
    degrees: int
    critical: Fraction
    fired: bool


def critical_value(degrees: int) -> Fraction:
    """The table entry for 1 to 199 degrees of freedom, as an exact fraction."""
    if type(degrees) is not int or not 1 <= degrees <= MAX_DEGREES:
        raise ValueError(f"degrees of freedom must be between 1 and {MAX_DEGREES}")
    return Fraction(CRITICAL_99[degrees - 1])


def per_round(looks: Iterable[Totals]) -> list[RoundCounts] | None:
    """The counts of each round alone, from the totals through each round end.

    None when a total falls from one look to the next. A campaign never does that; a
    hand-made history can, and then there is nothing to say about its rounds.
    """
    rounds: list[RoundCounts] = []
    before = (0, 0, 0)
    for look in looks:
        now = (look.losses, look.ties, look.gains)
        alone = (now[0] - before[0], now[1] - before[1], now[2] - before[2])
        if min(alone) < 0:
            return None
        rounds.append(alone)
        before = now
    return rounds


def rounds_differ(
    rounds: Sequence[RoundCounts],
    *,
    min_differing_per_round: int = MIN_DIFFERING_PER_ROUND,
) -> RoundsDiffer | None:
    """Did the loss change between rounds by more than independent pairs would give?

    Each round gives l losses, t ties and g gains. Rounds without a counted pair are left
    out. With R rounds kept, n = l + t + g and D = l - g for a round, and N, L, G the sums
    of n, l and g:

        Q = [ sum over rounds of (D N - n (L - G))^2 / n ] / ( N (L + G) - (L - G)^2 )

    With independent pairs of one kind Q is close to chi-square with R - 1 degrees of
    freedom. The answer is `fired` when Q is at least the 99th percentile in the table.

    None (not evaluated) with fewer than 4 rounds kept, with more than 200, with a zero
    denominator, or with fewer than `min_differing_per_round` differing pairs for each
    round kept (L + G < min_differing_per_round * R).
    """
    for counts in rounds:
        if len(counts) != 3 or any(type(c) is not int or c < 0 for c in counts):
            raise ValueError("a round is three non-negative integers: losses, ties, gains")
    if type(min_differing_per_round) is not int or min_differing_per_round < 0:
        raise ValueError("min_differing_per_round must be a non-negative integer")
    kept = [(lost + tied + won, lost, won) for lost, tied, won in rounds if lost + tied + won]
    degrees = len(kept) - 1
    if len(kept) < MIN_ROUNDS or degrees > MAX_DEGREES:
        return None
    pairs = sum(n for n, _, _ in kept)
    losses = sum(lost for _, lost, _ in kept)
    gains = sum(won for _, _, won in kept)
    if losses + gains < min_differing_per_round * len(kept):
        return None
    denominator = pairs * (losses + gains) - (losses - gains) ** 2
    if denominator == 0:
        return None
    numerator = sum(
        (Fraction(((lost - won) * pairs - n * (losses - gains)) ** 2, n) for n, lost, won in kept),
        Fraction(0),
    )
    statistic = numerator / denominator
    critical = critical_value(degrees)
    return RoundsDiffer(statistic, degrees, critical, statistic >= critical)


def _two_decimals(value: Fraction) -> str:
    """A non-negative fraction cut to two decimals, never rounded up."""
    hundredths = value.numerator * 100 // value.denominator
    return f"{hundredths // 100}.{hundredths % 100:02d}"


def flag_text(result: RoundsDiffer) -> str:
    return (
        "Rounds differ: the loss changed from round to round by more than independent tasks "
        f"would give (statistic {_two_decimals(result.statistic)} on {result.degrees} degrees "
        f"of freedom; chance alone passes {_two_decimals(result.critical)} one time in 100). "
        "If whole runs shift together, the campaign's error bound does not apply."
    )


def rounds_differ_flags(looks: Iterable[Totals]) -> list[str]:
    """No line, or the one line that says the rounds of a campaign differ."""
    rounds = per_round(looks)
    result = rounds_differ(rounds) if rounds is not None else None
    return [flag_text(result)] if result is not None and result.fired else []
