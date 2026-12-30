"""The payments of the random-order rule against the definitions and against the model.

- The payoff, the limits and the payments are equal to a second implementation in exact fractions.
- No legal bet is unfair: for random legal bets, and for the bets that a campaign really makes, the
  mean payment is at most the stake for every law in quarters with a false claim. The laws of the
  two orders are chosen separately, and an opponent loses pairs after seeing the results.
- A bet that the proof does not cover is refused, and nothing is paid.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from fractions import Fraction
from functools import cache
from itertools import product
from random import Random

import pytest

from arci import random_order_offers as offers
from arci.random_order_bets import Play
from arci.random_order_offers import (
    SCALE,
    TARGET,
    UNIT,
    Bet,
    Boundary,
    CaseList,
    Choice,
    CountBet,
    IllegalBet,
    Order,
    OrderBet,
    Pair,
    SlackBet,
    Total,
)
from tests.unit.change.random_order_oracle import (
    WIDTH,
    Interval,
    count_factor,
    limit,
    match_chance,
    most_on_average,
    results,
    walk,
)

EIGHTHS = Fraction(1, 8)


def random_boundary(rng: Random, cases: int, apart: int = 1) -> Boundary:
    a = rng.randint(0, cases + 2)
    return a, max(1, a + rng.randint(apart if apart > 1 else -a, cases + 3))


def agree(low: int, high: int, true: Interval, close: Fraction = WIDTH) -> None:
    """The two enclosures of one number overlap, and that of the module is not a wide one."""
    assert low <= high <= low + UNIT // 512
    assert Fraction(low, UNIT) <= true[1] + close
    assert Fraction(high, UNIT) >= true[0]
    assert Fraction(high, UNIT) <= true[1] + close
    assert Fraction(low, UNIT) >= true[0] - close


# --- the same numbers as the definitions --------------------------------------


def test_the_payoff_is_the_random_walk() -> None:
    for a in range(-3, 41):
        for b in range(-3, 41):
            assert offers.race(a, b) == walk(a, b) * UNIT // 1


def test_limits_are_the_maximum_over_all_splits_of_a_shortfall() -> None:
    rng = Random(1)
    split = 0
    for _ in range(500):
        n, depth = rng.randint(1, 5), rng.choice((1, 2))
        boundary = random_boundary(rng, n, apart=depth)
        omitted = rng.choice((0, 1, 1, 2, 3, 5))
        most = max(n, boundary[1])
        y = Fraction(rng.randint(-8 * (most + depth * omitted) - 8, 8 * most + 8), 8)
        true = limit(n, y, boundary, depth, omitted)
        low, high = offers.bound(n, int(y * SCALE), boundary, depth, omitted)
        agree(low, high, true)
        split += limit(most, y, boundary, depth, 0)[1] < true[0]
    assert split > 50  # in these, some of the shortfall is best put into the other cases


def test_offers_are_the_best_fair_payments() -> None:
    rng = Random(2)
    capped = 0
    for _ in range(250):
        n, depth = rng.randint(1, 4), rng.choice((1, 2))
        now, other = random_boundary(rng, n, depth), random_boundary(rng, n, depth)
        omitted = rng.choice(((0, 0), (1, 1), (2, 2)) if depth == 1 else ((1, 1), (2, 0), (1, 2)))
        # The thresholds and the margin together never move the balance point out of the range.
        offset = Fraction(rng.randint(-8 * n + 1, 8 * n - 1), 8)
        wins = rng.randint(0, n)
        losses, halvings = rng.randint(0, n - wins), rng.choice((0, 0, 1, 2))
        payoff = walk(now[0] - wins, now[1] - losses) / 2**halvings
        paid = offers.offer(
            n, int(offset * SCALE), now, other, depth, omitted, wins, losses, halvings
        )
        if not payoff:
            assert paid == 0
            continue
        low, high = count_factor(n, offset, now, other, depth, omitted, payoff)
        # The distance on the other side is approached from below in 10 steps, which can cost some
        # strength for a flat payoff. It is never too much.
        assert Fraction(paid, UNIT) <= high
        assert Fraction(paid, UNIT) >= low * Fraction(24, 25)
        capped += Fraction(paid, UNIT) >= low - 4 * WIDTH
    assert capped > 150


@pytest.mark.parametrize("cases", [1, 2, 7, 40, 106, 400])
def test_a_straight_payoff_has_a_closed_form(cases: int) -> None:
    """With A = 0 and B at least the number of cases, the payment is 1 + min(X + r, n - r)/(B - r).

    X is wins minus losses and r is the margin as a sum over the cases.
    """
    rng = Random(cases)
    for _ in range(60):
        offset = rng.randint(-cases * SCALE, cases * SCALE - 1)
        r, b = Fraction(offset, SCALE), cases + rng.randint(0, 12)
        wins = rng.randint(0, cases)
        losses = rng.randint(0, cases - wins)
        paid = offers.offer(cases, offset, (0, b), (0, b), 1, (0, 0), wins, losses)
        assert paid == UNIT * (1 + min(wins - losses + r, cases - r) / (b - r)) // 1


def test_the_chance_of_a_full_match() -> None:
    for ties, wins in product(range(5), repeat=2):
        for eighths in range(1, 8 * (ties + 2 * wins) + 3):
            ceiling = offers.pattern_bound(ties, wins, eighths * SCALE // 8)
            low, high = match_chance(ties, wins, eighths * EIGHTHS)
            assert low <= Fraction(ceiling, UNIT) <= high + Fraction(1, UNIT)


def test_the_room_for_misses() -> None:
    """The largest number of halvings r with 2**r * U(L/4) <= 1, and the limit 2**r * U(3L/4)."""
    for cases in (1, 2, 3, 12, 106):
        for step in range(1, 17):
            asked = Fraction(step * 4 * cases - 1, 16)  # L, which is below 4 * cases
            misses, ceiling, paid = offers.tolerance(cases, int(asked * SCALE))
            near = (1 - 3 * asked / 4 / (8 * cases)) ** cases
            far = max(Fraction(0), 1 - 9 * asked / 4 / (8 * cases)) ** cases
            assert 2**misses * near <= 1 < 2 ** (misses + 1) * near
            assert 0 <= ceiling - UNIT * 2**misses * far < 1
            assert paid == 2 * UNIT**2 // (UNIT + ceiling)


# --- legal bets are fair ------------------------------------------------------


def bits(flags: Sequence[bool]) -> int:
    return sum(1 << i for i, flag in enumerate(flags) if flag)


def worst_reports(cases: int, paid: Callable[[int, int], int]) -> dict[tuple[int, ...], int]:
    """What each result gives if an opponent who has seen it may lose pairs to raise the payment."""
    values: dict[tuple[int, ...], int] = {}
    paid = cache(paid)
    for signs in results(cases):
        values[signs] = max(
            paid(
                bits([x == 1 and not gone for x, gone in zip(signs, lost, strict=True)]),
                bits([x == -1 or gone for x, gone in zip(signs, lost, strict=True)]),
            )
            for lost in product((False, True), repeat=cases)
        )
    return values


def mean_payment(cases: int, eighths: int, choice: Choice) -> Fraction:
    """The largest mean payment for one unit of stake while the claim is false.

    The margin of a side is eighths / 8 cases, so that the sums of the means of both orders are at
    most -2 * eighths / 8: whole quarters, and the hardest laws are among those that are tried.
    """
    offset = eighths * SCALE // 8

    def values(order: Order) -> dict[tuple[int, ...], int]:
        return worst_reports(
            cases, lambda good, bad: offers.pay(cases, offset, choice, order, good, bad)
        )

    first, second = values(0), values(1)
    return most_on_average(cases, first, second, -eighths) / UNIT


def random_signs(rng: Random, cases: int, up: float, free: float) -> tuple[int, int]:
    marks = [rng.random() for _ in range(cases)]
    return bits([x < up for x in marks]), bits([up <= x < up + free for x in marks])


def random_count_bet(rng: Random, cases: int) -> CountBet:
    everyone = (1 << cases) - 1
    use = everyone if rng.random() < 0.3 else rng.randint(0, everyone)
    if rng.random() < 0.4:
        return CountBet(use, None, (random_boundary(rng, cases), random_boundary(rng, cases)))
    need = rng.randint(0, everyone) & ~use, rng.randint(0, everyone) & ~use
    return CountBet(use, need, (random_boundary(rng, cases, 2), random_boundary(rng, cases, 2)))


def random_forecast(rng: Random, cases: int) -> CaseList | Total:
    if rng.random() < 0.3:
        mask = rng.randint(1, (1 << cases) - 1)
        return Total(mask, rng.randint(1, mask.bit_count()), 0)
    return CaseList(*random_signs(rng, cases, 0.5, 0.2), 0)


def legal(cases: int, offset: int, bet: Bet) -> bool:
    try:
        offers.check(cases, offset, bet)
    except IllegalBet:
        return False
    return True


def largest_payments(rng: Random, cases: int, offset: int, bet: OrderBet) -> OrderBet | None:
    """The same forecasts with payments that the check just allows."""
    first, second = bet.forecasts

    def paying(u: int, v: int) -> OrderBet:
        return OrderBet((first._replace(pay=u), second._replace(pay=v)))

    if not legal(cases, offset, paying(0, 0)):
        return None
    u = 0
    share = rng.choice((0, UNIT // 2, UNIT, UNIT + UNIT // 3))
    for bit in range(49, -1, -1):
        if legal(cases, offset, paying(u + (1 << bit), min(share, 2 * UNIT))):
            u += 1 << bit
    v = share if legal(cases, offset, paying(u, share)) else 0
    for bit in range(49, -1, -1):
        if legal(cases, offset, paying(u, v + (1 << bit))):
            v += 1 << bit
    assert not legal(cases, offset, paying(u, v + 1))
    return paying(u, v)


def random_bets(rng: Random, kind: str, number: int) -> Iterator[tuple[int, int, Bet]]:
    """Legal bets for 1 to 4 cases, with a margin in eighths of a case, for PASS or for BLOCK."""
    while number:
        cases = rng.choice((1, 1, 2, 2, 2, 3, 3, 3, 4))
        eighths = rng.randint(1, 8 * cases - 1) * rng.choice((1, -1))
        offset = eighths * SCALE // 8
        bet: Bet | None
        if kind == "count":
            bet = random_count_bet(rng, cases)
        elif kind == "forecast":
            forecasts = random_forecast(rng, cases), random_forecast(rng, cases)
            bet = largest_payments(rng, cases, offset, OrderBet(forecasts))
        else:
            lists = random_signs(rng, cases, 0.8, 0.1), random_signs(rng, cases, 0.8, 0.1)
            bet = SlackBet(lists)
        if bet is not None and legal(cases, offset, bet):
            yield cases, eighths, bet
            number -= 1


@pytest.mark.parametrize(("kind", "sharp"), [("count", 0.05), ("forecast", 0.3), ("slack", 0.0)])
def test_no_legal_bet_gains_while_the_claim_is_false(kind: str, sharp: float) -> None:
    """At most the stake, whichever laws the two launches of a round follow.

    `sharp` is the share of bets that some law in quarters brings within 1% of the stake. If the
    limits were too low by more than that, this test would see it.
    """
    rng = Random(kind)
    means = [
        mean_payment(cases, eighths, Choice(0, bet))
        for cases, eighths, bet in random_bets(rng, kind, 220)
    ]
    assert max(means) <= 1
    assert sum(mean > Fraction(99, 100) for mean in means) >= sharp * len(means)


@pytest.mark.parametrize(
    ("eighths", "use", "need", "limits"),
    [
        (11, 0b010, (0b000, 0b101), ((1, 5), (0, 2))),
        (9, 0b001, (0b000, 0b110), ((2, 6), (0, 2))),
        (4, 0b010, (0b100, 0b101), ((1, 5), (0, 2))),
        (4, 0b101, (0b000, 0b010), ((0, 4), (0, 2))),
        (2, 0b010, (0b000, 0b101), ((0, 4), (0, 2))),
        (1, 0b010, (0b101, 0b100), ((0, 2), (0, 4))),
        (-3, 0b101, (0b010, 0b000), ((0, 2), (0, 4))),
        (-3, 0b110, (0b000, 0b001), ((1, 5), (0, 2))),
        (-1, 0b100, (0b010, 0b011), ((0, 2), (0, 2))),
    ],
)
def test_a_tie_where_one_order_needs_a_win(
    eighths: int, use: int, need: tuple[int, int], limits: tuple[Boundary, Boundary]
) -> None:
    """Such a tie still pays a part, and the other order pays less at most in return.

    Random bets rarely come close to what is allowed here. Each of these would gain on average if
    the other order did not pay less, or if the tie cost only half of the payoff.
    """
    bet = CountBet(use, need, limits)
    assert Fraction(97, 100) < mean_payment(3, eighths, Choice(0, bet)) <= 1


def test_the_margin_is_rounded_against_both_claims() -> None:
    for cases in (1, 7, 106, 400):
        for margin in ("1/9999999", "1/50", "3/7", "9999998/9999999"):
            exact = Fraction(margin) * cases * SCALE
            for offset, total in zip(
                offers.offsets(cases, Fraction(margin)), (exact, -exact), strict=True
            ):
                assert 0 <= total - offset < 1


def test_a_mixture_of_legal_bets_is_fair() -> None:
    rng = Random(5)
    for cases, eighths, bet in random_bets(rng, "count", 25):
        all_win = (1 << cases) - 1, 0
        other = SlackBet((all_win, all_win))
        if eighths <= -8 * cases or not legal(cases, eighths * SCALE // 8, other):
            continue
        choice = Choice(rng.randint(0, UNIT), bet, rng.randint(1, UNIT), other)
        assert mean_payment(cases, eighths, choice) <= 1


# --- campaigns are fair -------------------------------------------------------

REPORTS: tuple[Pair, ...] = ((1, 0), (0, 0), (1, 1), (0, 1), None)


def played(margin: Fraction, rounds: Sequence[tuple[bool, Sequence[Pair]]]) -> Play:
    play = Play(len(rounds[0][1]), 8, margin)
    for old_first, pairs in rounds:
        play.advance(old_first, pairs)
    return play


def next_balances(
    margin: Fraction, past: Sequence[tuple[bool, Sequence[Pair]]], old_first: bool, cases: int
) -> dict[tuple[Pair, ...], list[int]]:
    """Both balances after each possible next round, only through the public interface."""
    return {
        pairs: played(margin, [*past, (old_first, pairs)]).wealth
        for pairs in product(REPORTS, repeat=cases)
    }


def worst_balance(
    side: int, balances: dict[tuple[Pair, ...], list[int]], cases: int
) -> dict[tuple[int, ...], int]:
    """The largest next balance of a side for each true result, over both kinds of tie and over all
    sets of pairs that an opponent may lose."""
    values: dict[tuple[int, ...], int] = {}
    for signs in results(cases):
        possible = [
            {1: ((0, 1), None), 0: ((0, 0), (1, 1), None), -1: ((1, 0), None)}[
                x if side == 0 else -x
            ]
            for x in signs
        ]
        values[signs] = max(balances[pairs][side] for pairs in product(*possible))
    return values


def test_no_balance_grows_on_average_while_the_claim_is_false() -> None:
    """Every possible next round, at many points of campaigns with 1 to 3 cases."""
    rng = Random(3)
    closest = Fraction(0)
    for number in range(75):
        cases = (1, 2, 2, 3)[number % 4]
        eighths = rng.randint(1, 8 * cases - 1)
        margin = Fraction(eighths, 8 * cases)
        # Results that repeat, results that follow the order, and results that do neither.
        steady = {first: rng.choices(REPORTS[:4], k=cases) for first in (True, False)}
        wild = rng.choice((0, 0, 0.2, 1))
        past: list[tuple[bool, Sequence[Pair]]] = []
        for _ in range(rng.randint(0, 6)):
            first = rng.random() < 0.5
            row = [rng.choice(REPORTS) if rng.random() < wild else x for x in steady[first]]
            past.append((first, row))
            if max(played(margin, past).wealth) >= TARGET:
                past.pop()
                break
        before = played(margin, past).wealth if past else [UNIT, UNIT]
        after = [next_balances(margin, past, first, cases) for first in (True, False)]
        for side, allowed in ((0, -eighths), (1, eighths)):
            first, second = (worst_balance(side, balances, cases) for balances in after)
            mean = most_on_average(cases, first, second, allowed)
            assert mean <= before[side]
            if before[side]:
                closest = max(closest, mean / before[side])
    assert closest > Fraction(999, 1000)


# --- bets that are refused ----------------------------------------------------

WIDE = (0, 4), (1, 4)
UP = CaseList(0b11, 0, UNIT)
QUARTER = -SCALE // 4  # an offset, for the claim that the loss is above 1/8


@pytest.mark.parametrize(
    ("bet", "reason"),
    [
        (CountBet(0b100, None, WIDE), "counts a case that does not exist"),
        (CountBet(0b11, None, ((-1, 4), (0, 4))), "out of range"),
        (CountBet(0b11, None, ((0, 4), (0, 0))), "out of range"),
        (CountBet(0b01, (0b100, 0), WIDE), "needs a case that does not exist"),
        (CountBet(0b01, (0, 0b01), WIDE), "counted and needed"),
        (CountBet(0b01, (0b10, 0), ((0, 4), (3, 4))), "too close"),
        (OrderBet((CaseList(0b100, 0, UNIT), UP)), "forecasts a case that does not exist"),
        (OrderBet((UP, CaseList(0, 0b100, UNIT))), "forecasts a case that does not exist"),
        (OrderBet((UP, CaseList(0b11, 0b01, UNIT))), "expected to win and free to lose"),
        (OrderBet((UP, Total(0b101, 1, UNIT))), "forecasts a case that does not exist"),
        (OrderBet((UP, Total(0b11, 0, UNIT))), "total is out of range"),
        (OrderBet((UP, Total(0b11, 3, UNIT))), "total is out of range"),
        (OrderBet((CaseList(0, 0, 0), CaseList(0, 0, 0))), "do not speak against the margin"),
        (OrderBet((UP._replace(pay=-1), UP)), "negative"),
        (OrderBet((UP._replace(pay=2 * UNIT), UP)), "pays too much"),
        (OrderBet((UP, UP._replace(pay=2 * UNIT))), "pays too much"),
        (SlackBet(((0b11, 0), (0, 0b100))), "forecasts a case that does not exist"),
        (SlackBet(((0b11, 0b10), (0b11, 0))), "expected to win and free to lose"),
        (SlackBet(((0, 0), (0, 0))), "do not speak against the margin"),
    ],
)
def test_a_bet_that_the_proof_does_not_cover_is_refused(bet: Bet, reason: str) -> None:
    fine = CountBet(0b11, None, WIDE)
    offers.pay(2, QUARTER, Choice(0, fine), 0, 0b11, 0)
    for choice in (Choice(0, bet), Choice(0, fine, 1, bet)):
        with pytest.raises(IllegalBet, match=reason):
            offers.pay(2, QUARTER, choice, 0, 0b11, 0)


@pytest.mark.parametrize(
    "choice",
    [
        Choice(-1, CountBet(0b11, None, WIDE)),
        Choice(UNIT + 1, CountBet(0b11, None, WIDE)),
        Choice(0, CountBet(0b11, None, WIDE), -1, CountBet(0b11, None, WIDE)),
        Choice(0, CountBet(0b11, None, WIDE), UNIT + 1, CountBet(0b11, None, WIDE)),
        Choice(0, CountBet(0b11, None, WIDE), 1, None),
    ],
)
def test_shares_outside_of_the_stake_are_refused(choice: Choice) -> None:
    with pytest.raises(IllegalBet, match="share"):
        offers.pay(2, QUARTER, choice, 0, 0b11, 0)


def test_the_refused_bets_would_be_unfair(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the check, each of these wins money on average for two cases and a false claim."""
    double = 2 * UNIT
    unfair: list[tuple[int, Bet, str]] = [
        (-8, CountBet(0b11, (0b11, 0b11), ((1, 1), (0, 2))), "counted and needed"),
        (-4, CountBet(0b01, (0b10, 0b10), ((1, 1), (0, 1))), "too close"),
        (
            -13,
            OrderBet((CaseList(0, 0b01, double), CaseList(0b11, 0, double))),
            "against the margin",
        ),
        (
            -14,
            OrderBet((CaseList(0b11, 0b11, double), CaseList(0b01, 0b11, double))),
            "free to lose",
        ),
        (-15, OrderBet((CaseList(0b11, 0, double), CaseList(0b11, 0, double))), "too much"),
    ]
    for eighths, bet, reason in unfair:
        with pytest.raises(IllegalBet, match=reason):
            mean_payment(2, eighths, Choice(0, bet))

    def anything(cases: int, offset: int, bet: Bet) -> None:
        return None

    monkeypatch.setattr(offers, "check", anything)
    for eighths, bet, _ in unfair:
        assert mean_payment(2, eighths, Choice(0, bet)) > Fraction(103, 100)
