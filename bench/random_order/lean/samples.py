"""Deterministic inputs for the executable comparison. No Lean answers are used."""

from __future__ import annotations

from collections.abc import Iterator
from fractions import Fraction
from random import Random

from arci.random_order_bets import Side
from arci.random_order_offers import (
    SCALE,
    UNIT,
    Bet,
    Boundary,
    CaseList,
    CountBet,
    Order,
    OrderBet,
    Signs,
    SlackBet,
    Total,
    ceiling_of,
    gap_of,
    offsets,
)

BET_SEED = 0xC01_2026
CAMPAIGN_SEED = 0xC05_2026
FAMILIES = ("A", "W", "LL", "LT", "TL", "TT", "A", "W", "S", "S", "LT", "LL")
MARGINS = ("1/100", "1/20", "1/10", "1/5", "1/3", "1/2", "3/4", "19/20")


def margin(rng: Random, n: int) -> Fraction:
    den = rng.choice((17, 101, 65537, 10**25 + 9))
    return rng.choice(
        (
            Fraction(1, 3 * n * SCALE),
            Fraction(1, 4 * n + 1),
            Fraction(1, 2),
            Fraction(SCALE - 1, SCALE),
            Fraction(1, 10),
            Fraction(rng.randrange(1, den), den),
        )
    )


def subset(rng: Random, pool: int) -> int:
    return rng.choice(
        (
            0,
            pool,
            rng.getrandbits(pool.bit_length()) & pool,
            rng.getrandbits(pool.bit_length()) & pool,
        )
    )


def limits(rng: Random, c: int, required: bool) -> Boundary:
    # Include straight lines as well as cases where B causes padding.
    if rng.randrange(4) == 0:
        return 0, max(2 if required else 1, c) + rng.randrange(3)
    a = rng.randrange(0, 12)
    b = rng.randrange(1, 15)
    return a, (a + 1 + b if required else b)


def count_bet(rng: Random, n: int, required: bool, damage: bool) -> CountBet:
    all_cases = (1 << n) - 1
    use = subset(rng, all_cases)
    rest = all_cases ^ use
    need = (subset(rng, rest), subset(rng, rest)) if required else None
    a, b = limits(rng, use.bit_count(), required)
    c, d = limits(rng, use.bit_count(), required)
    if damage:
        match rng.randrange(4 if required else 2):
            case 0:
                a = -1
            case 1:
                d = 0
            case 2:
                b = a + 1
            case _:
                use |= 1
                need = 0, 1
    return CountBet(use, need, ((a, b), (c, d)))


def signs(rng: Random, n: int) -> Signs:
    up = subset(rng, (1 << n) - 1)
    free = subset(rng, ((1 << n) - 1) ^ up)
    return up, free


def prediction(rng: Random, n: int, tag: str, strongest: bool) -> CaseList | Total:
    all_cases = (1 << n) - 1
    if tag == "L":
        up, free = (all_cases, 0) if strongest else signs(rng, n)
        return CaseList(up, free, 0)
    if strongest:
        return Total(all_cases, n, 0)
    h = subset(rng, all_cases) or 1 << rng.randrange(n)
    return Total(h, rng.randint(1, h.bit_count()), 0)


def offer_bet(rng: Random, n: int, r: int, tag: str, damage: bool) -> Bet:
    if tag in ("A", "W"):
        return count_bet(rng, n, tag == "W", damage)
    if tag == "S":
        lists = signs(rng, n), signs(rng, n)
        if damage:
            if rng.getrandbits(1):
                return SlackBet((lists[0], (1, 1)))
            free = 0, (1 << n) - 1
            return SlackBet((free, free))
        if gap_of(r, lists) <= 0:
            up = (1 << n) - 1, 0
            lists = up, up
        return SlackBet(lists)

    p = prediction(rng, n, tag[0], False)
    q = prediction(rng, n, tag[1], False)
    gap = gap_of(r, (p, q))
    if damage and gap <= 0 and rng.getrandbits(1):
        return OrderBet((p, q))
    if gap <= 0:
        p = prediction(rng, n, tag[0], True)
        q = prediction(rng, n, tag[1], True)
        gap = gap_of(r, (p, q))
    if gap <= 0:
        # The negative offset may round to -N S. No positive gap is then possible.
        return OrderBet((p, q))
    x, y = ceiling_of(n, p, gap), ceiling_of(n, q, gap)
    u = rng.choice((0, UNIT, 2 * UNIT, rng.randrange(2 * UNIT + 1)))
    top = 2 * UNIT * UNIT
    largest = (top - x * u) // UNIT
    if y:
        largest = min(largest, (top - UNIT * u) // y)
    v = rng.choice((largest, max(0, largest - 1), rng.randrange(largest + 1)))
    if damage:
        match rng.randrange(4):
            case 0:
                u = -1
            case 1:
                if isinstance(q, CaseList):
                    q = CaseList(1, 1, 0)
                else:
                    q = q._replace(half=rng.choice((0, q.mask.bit_count() + 1)))
            case _:
                # One unit past the feasible frontier, with both other tests intact.
                v = largest + 1
    return OrderBet((p._replace(pay=u), q._replace(pay=v)))


def trials(rng: Random, repetitions: int) -> Iterator[tuple[int, int, Fraction, Side, Bet]]:
    # Zero sum of the lower bounds, with a positive raw payoff on a tie.
    yield 1, 6, Fraction(16383, 16384), 0, CountBet(1, None, ((48, 1), (49, 2)))
    for n in range(1, 31):
        for j in range(repetitions):
            for tag in FAMILIES:
                m = margin(rng, n)
                side: Side = 0 if rng.getrandbits(1) else 1
                r = offsets(n, m)[side]
                bet = offer_bet(rng, n, r, tag, j % 5 == 0)
                yield n, rng.randint(6, 40), m, side, bet


def observations(
    rng: Random, n: int, side: Side, bet: Bet, order: Order, witness: bool
) -> tuple[list[int], list[int]]:
    """The very same truth once visible and once with at least one pair lost."""
    if isinstance(bet, CountBet):
        aim = bet.use if bet.need is None else bet.need[order]
    elif isinstance(bet, SlackBet):
        aim = bet.lists[order][0]
    else:
        aim = bet.forecasts[order][0]
    good, bad = 1 + side, 2 - side
    mode = 0 if witness else rng.randrange(6)
    row: list[int] = []
    for i in range(n):
        tie = rng.choice((0, 3))
        match mode:
            case 0:
                code = tie
            case 1:
                code = good
            case 2:
                code = bad
            case 3:
                code = good if aim >> i & 1 else tie
            case 4:
                code = rng.choice((good, tie))
            case _:
                code = rng.randrange(4)
        row.append(code)
    lost = rng.choice((1 << rng.randrange(n), rng.getrandbits(n) or 1, (1 << n) - 1))
    return row, [c | (4 if lost >> i & 1 else 0) for i, c in enumerate(row)]


def campaign_row(rng: Random, n: int, j: int, t: int, old: bool, limit: int) -> list[int]:
    """Complete round, including unreported true grades. Rounds start at 1."""
    row: list[int] = []
    flip = 2 if old else 1
    for i in range(n):
        match j % 10:
            case 0:
                code = 1
            case 1:
                code = 2
            case 2:
                code = 3 if i % 2 else 0
            case 3:
                code = flip
            case 4:
                code = flip if 3 * i < 2 * n else rng.randrange(4)
            case 5:
                code = rng.randrange(4) if i < 1 + (j + n) % 7 else 3
            case 6:
                code = 2 if 2 * i < n else rng.randrange(4)
            case 7:
                code = flip if t <= 5 else 3
            case 8:
                code = (1 if i % 5 == 0 else 2) if t < 7 else rng.randrange(4)
            case _:
                code = rng.randrange(4)
        row.append(code)
    if j % 8 == 5 and t in (2, 3):
        return [c | 4 for c in row]
    if j % 8 == 6 and t in (3, 9):
        row[rng.randrange(n)] |= 4
    if j % 8 == 7:
        if t == 1:
            for i in rng.sample(range(n), limit):
                row[i] |= 4
        elif t == 6:
            row[rng.randrange(n)] |= 4
    return row
