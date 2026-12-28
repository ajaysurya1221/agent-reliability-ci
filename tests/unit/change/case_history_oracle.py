"""Record 0049, acceptance item 6: the case history rule, written from its contract alone.

It follows docs/STATISTICS_CASE_HISTORY.md from "Notation" to "Verdicts", in exact fractions. It
uses nothing from src/arci/change_case_history.py and not the whole-number form of the section
"Arithmetic", so both can be tested against it. Only the two accounts are carried from round to
round. Everything else is counted again from all earlier results.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor, isqrt, prod
from typing import Literal

from arci.schema import Verdict

Side = Literal["pass", "block"]
Hold = Literal["round", "lead", "spread"]
Graded = tuple[int, int]  # the old and the new result of a case, each 1 or 0
Pair = Graded | None  # None is an errored pair

SIDES: tuple[Side, Side] = ("pass", "block")
SIGN: dict[Side, int] = {"pass": 1, "block": -1}
WORST: dict[Side, Graded] = {"pass": (1, 0), "block": (0, 1)}
SHARES = (Fraction(1, 4), Fraction(3, 4))  # accounts A and B
SMALLEST = (Fraction(3, 10), Fraction(1, 20))  # no factor of A and B is below these
CLAIM = 40
STEP = Fraction(1, 4096)  # slopes are multiples of this
UNIT = Fraction(1, 10**120)  # accounts are multiples of this
LEAST = Fraction(1, 10**100)  # for h, a wealth below this counts as this
FIRST_VERDICT = 6


def rounded_down(value: Fraction, step: Fraction) -> Fraction:
    return floor(value / step) * step


def graded(side: Side, pairs: Sequence[Pair]) -> list[Graded]:
    """A round as one side counts it: an errored pair is the worst pair for its claim."""
    return [WORST[side] if pair is None else pair for pair in pairs]


def case_sums(past: Sequence[Sequence[Graded]], cases: int) -> list[int]:
    """S_i of every case."""
    return [sum(row[i][1] - row[i][0] for row in past) for i in range(cases)]


def centres(sums: Sequence[int], complete: int) -> list[Fraction]:
    """c_i of every case, `complete` being t."""
    mean = Fraction(sum(sums), len(sums))
    return [(own - mean) / (complete + 2) for own in sums]


def chance(sums: Sequence[int], differing: int, complete: int) -> Fraction:
    """v, how much one difference varies by chance. `differing` is D and `complete` is t."""
    first, share = Fraction(1, 10), Fraction(differing, len(sums))
    if complete == 0:
        return first
    if complete == 1:
        return (first + share) / 2
    own = Fraction(sum(total**2 for total in sums), len(sums) * complete)
    return (first + share - own) / complete


def missing(wealth: Fraction) -> int:
    """h, how much is missing to 40."""
    return floor((CLAIM / max(wealth, LEAST)) ** 64).bit_length()


def slopes(
    side: Side, margin: Fraction, middle: Sequence[Fraction], v: Fraction, left: int, h: int
) -> tuple[Fraction, Fraction]:
    """q_A and q_B. `middle` holds the centres and `left` is L."""
    s = SIGN[side]
    w = 1 - s * margin + max(s * c for c in middle)
    most_a, most_b = ((1 - smallest) / w for smallest in SMALLEST)
    # floor(sqrt(x) / STEP) is the same as isqrt(floor(x / STEP^2))
    root = isqrt(floor(13 * h / (600 * len(middle) * left * v) / STEP**2)) * STEP
    return rounded_down(min(1 / (20 * v), most_a), STEP), min(root, rounded_down(most_b, STEP))


def factor(side: Side, q: Fraction, margin: Fraction, d: Fraction | int, c: Fraction) -> Fraction:
    """F_i for the difference d. It is linear in d, so d may also be a mean."""
    return 1 + SIGN[side] * q * (d + margin - c)


def spread(totals: Sequence[int]) -> int:
    """Q(z) for the numbers z_1 to z_t."""
    return len(totals) * sum(z * z for z in totals) - sum(totals) ** 2


def waits(
    side: Side, margin: Fraction, max_rounds: int, past: Sequence[Sequence[Graded]]
) -> Hold | None:
    """Why a side that has crossed still has to wait after the rounds in `past`, or None."""
    t, cases = len(past), len(past[0])
    if t < FIRST_VERDICT:
        return "round"
    lead = SIGN[side] * (sum(case_sums(past, cases)) + cases * t * margin)
    if lead <= 0:
        return "lead"
    x = [sum(old for old, _ in row) for row in past]
    y = [sum(new for _, new in row) for row in past]
    seen = spread([new - old for old, new in zip(x, y, strict=True)])
    if t < max_rounds - t:
        seen = max(seen, spread(x) + spread(y))
    passes = [sum(row[i][version] for row in past) for i in range(cases) for version in (0, 1)]
    expected = sum(k * (t - k) for k in passes)
    if 3 * seen > 4 * expected and lead**2 * (t - 3) < 10 * seen:
        return "spread"
    return None


@dataclass(frozen=True)
class OracleLook:
    """One round end. `crossed` means at this or an earlier round end.

    `hold` says why a side that has crossed waits. It is None for a side that has not crossed.
    """

    round: int
    errored_pairs: int
    accounts: dict[Side, tuple[Fraction, Fraction]]
    wealth: dict[Side, Fraction]
    crossed: dict[Side, bool]
    hold: dict[Side, Hold | None]
    verdict: Verdict


def total(accounts: tuple[Fraction, Fraction]) -> Fraction:
    """W."""
    return sum((share * own for share, own in zip(SHARES, accounts, strict=True)), Fraction(0))


def after_round(
    side: Side,
    margin: Fraction,
    max_rounds: int,
    past: Sequence[Sequence[Graded]],
    accounts: tuple[Fraction, Fraction],
    now: Sequence[Graded],
) -> tuple[Fraction, Fraction]:
    """The two accounts of one side after the round `now`, which follows the rounds in `past`."""
    sums = case_sums(past, len(now))
    middle = centres(sums, len(past))
    differing = sum(old != new for row in past for old, new in row)
    v = chance(sums, differing, len(past))
    chosen = slopes(side, margin, middle, v, max_rounds - len(past), missing(total(accounts)))
    grown = [
        account
        * prod(
            (
                factor(side, q, margin, new - old, c)
                for (old, new), c in zip(now, middle, strict=True)
            ),
            start=Fraction(1),
        )
        for account, q in zip(accounts, chosen, strict=True)
    ]
    return rounded_down(grown[0], UNIT), rounded_down(grown[1], UNIT)


def campaign(
    margin: Fraction, max_rounds: int, rounds: Iterable[Sequence[Pair]]
) -> list[OracleLook]:
    """Every round end. The first verdict stands, and the accounts go on after it."""
    looks: list[OracleLook] = []
    past: dict[Side, list[list[Graded]]] = {side: [] for side in SIDES}
    accounts: dict[Side, tuple[Fraction, Fraction]] = dict.fromkeys(
        SIDES, (Fraction(1), Fraction(1))
    )
    crossed: dict[Side, bool] = dict.fromkeys(SIDES, False)
    errored = 0
    verdict = Verdict.INCONCLUSIVE
    for pairs in rounds:
        for side in SIDES:
            now = graded(side, pairs)
            accounts[side] = after_round(side, margin, max_rounds, past[side], accounts[side], now)
            past[side].append(now)
        wealth: dict[Side, Fraction] = {side: total(accounts[side]) for side in SIDES}
        crossed = {side: crossed[side] or wealth[side] >= CLAIM for side in SIDES}
        hold: dict[Side, Hold | None] = {
            side: waits(side, margin, max_rounds, past[side]) if crossed[side] else None
            for side in SIDES
        }
        errored += sum(pair is None for pair in pairs)
        if verdict is Verdict.INCONCLUSIVE:
            if errored > ceil(Fraction(len(pairs) * max_rounds, 100)):
                verdict = Verdict.ERROR
            elif crossed["block"] and hold["block"] is None:
                verdict = Verdict.BLOCK
            elif crossed["pass"] and hold["pass"] is None:
                verdict = Verdict.PASS
        looks.append(
            OracleLook(len(looks) + 1, errored, dict(accounts), wealth, crossed, hold, verdict)
        )
    return looks
