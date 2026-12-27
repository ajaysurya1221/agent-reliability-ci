"""Record 0049, acceptance item 6: the case history rule, written from its contract alone.

It follows docs/STATISTICS_CASE_HISTORY.md, sections "The centre", "The two wealths", "Errored
pairs" and "Verdicts", in exact fractions. It uses nothing from src/arci/change_case_history.py
and not the whole-number form of the section "Arithmetic".
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, prod
from typing import Literal

from arci.schema import Verdict

Side = Literal["pass", "block"]
Pair = int | None  # -1 loss, 0 tie, +1 gain, None errored pair

SIDES: tuple[Side, Side] = ("pass", "block")
SIGN: dict[Side, int] = {"pass": 1, "block": -1}
STARTS = (Fraction(1, 4), Fraction(1, 2))
SMALLEST = Fraction(1, 2)
CLAIM = 40


def centres(sums: Sequence[int], complete: int) -> list[Fraction]:
    """c_i from the sums S_i of the complete rounds before this one."""
    mean = Fraction(sum(sums), len(sums))
    return [(own - mean) / (complete + 2) for own in sums]


def stake(side: Side, start: Fraction, margin: Fraction, middle: Sequence[Fraction]) -> Fraction:
    """q: the start stake, lowered if a factor could fall below 1/2."""
    s = SIGN[side]
    room = 1 - s * margin
    return min(start, room / (2 * (room + max(s * c for c in middle))))


def factor(side: Side, q: Fraction, margin: Fraction, d: Fraction | int, c: Fraction) -> Fraction:
    """F_i for the difference d. It is linear in d, so d may also be a mean."""
    s = SIGN[side]
    return 1 + s * q * (d + margin - c) / (1 - s * margin)


def counted(side: Side, d: Pair) -> int:
    """The difference as this side counts it: an errored pair is the worst for its claim."""
    return -SIGN[side] if d is None else d


def round_product(
    side: Side, start: Fraction, margin: Fraction, middle: Sequence[Fraction], pairs: Sequence[Pair]
) -> Fraction:
    """What one round does to the wealth of one side with one start stake."""
    q = stake(side, start, margin, middle)
    return prod(
        (factor(side, q, margin, counted(side, d), c) for d, c in zip(pairs, middle, strict=True)),
        start=Fraction(1),
    )


@dataclass(frozen=True)
class OracleLook:
    """One round end. `crossed` means at this or an earlier round end."""

    round: int
    errored_pairs: int
    wealth: dict[Side, Fraction]
    crossed: dict[Side, bool]
    verdict: Verdict


def campaign(
    margin: Fraction, max_rounds: int, rounds: Iterable[Sequence[Pair]]
) -> list[OracleLook]:
    """Every round end. The first verdict stands, and the wealths go on after it."""
    looks: list[OracleLook] = []
    sums: list[int] = []
    wealths: dict[Side, list[Fraction]] = {side: [Fraction(1), Fraction(1)] for side in SIDES}
    crossed: dict[Side, bool] = {side: False for side in SIDES}
    errored = 0
    verdict = Verdict.INCONCLUSIVE
    for complete, pairs in enumerate(rounds):
        sums = sums or [0] * len(pairs)
        middle = centres(sums, complete)
        for side in SIDES:
            wealths[side] = [
                wealth * round_product(side, start, margin, middle, pairs)
                for wealth, start in zip(wealths[side], STARTS, strict=True)
            ]
        mean: dict[Side, Fraction] = {side: sum(wealths[side], Fraction(0)) / 2 for side in SIDES}
        crossed = {side: crossed[side] or mean[side] >= CLAIM for side in SIDES}
        sums = [own + (d or 0) for own, d in zip(sums, pairs, strict=True)]
        errored += sum(d is None for d in pairs)
        if verdict is Verdict.INCONCLUSIVE:
            if errored > ceil(Fraction(len(pairs) * max_rounds, 100)):
                verdict = Verdict.ERROR
            elif crossed["block"]:
                verdict = Verdict.BLOCK
            elif crossed["pass"]:
                verdict = Verdict.PASS
        looks.append(OracleLook(complete + 1, errored, mean, crossed, verdict))
    return looks
