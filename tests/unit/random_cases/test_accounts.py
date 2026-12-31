"""The trusted part of the random-cases rule, checked with exact fractions.

The checks do not use the formulas of case_accounts.py. They play every possible draw and result.
"""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import ceil, floor
from random import Random

import pytest

from arci.case_accounts import (
    CAP,
    SCALE,
    TARGET,
    UNIT,
    Accounts,
    Draws,
    IllegalTickets,
    Pair,
    Plan,
    Tickets,
)

RESULTS: tuple[Pair, ...] = ((0, 0), (0, 1), (1, 0), (1, 1), None)
ONE_BET = Plan((SCALE // 2,), (1,))


def legal_tickets(rng: Random, cases: int, bets: int) -> Tickets:
    groups = rng.randint(1, cases)
    group = [*range(groups), *(rng.randrange(groups) for _ in range(cases - groups))]
    rng.shuffle(group)

    def row() -> tuple[int, ...]:
        most = rng.choice((3, 1000, 10**12))
        return tuple(rng.randint(1, most) for _ in range(groups))

    return Tickets(tuple(group), row(), tuple(row() for _ in range(bets)))


def plan(rng: Random) -> Plan:
    count = rng.randint(1, 3)
    stakes = tuple(rng.choice((1, SCALE // 3, SCALE - 1)) for _ in range(count))
    return Plan(stakes, tuple(rng.randint(1, 91) for _ in range(count)))


def copy(accounts: Accounts, plans: tuple[Plan, Plan], margin: Fraction) -> Accounts:
    found = Accounts(accounts.cases, margin, plans)
    found.passing.values = list(accounts.passing.values)
    found.blocking.values = list(accounts.blocking.values)
    return found


def first_point(tickets: Tickets, case: int) -> int:
    """A point that belongs to this case, found by asking for all of them in a copy."""
    size = [tickets.group.count(g) for g in range(len(tickets.draw))]
    mine = tickets.group[case]
    before = sum(size[g] * tickets.draw[g] for g in range(mine))
    return before + tickets.draw[mine] * tickets.group[:case].count(mine)


def random_law(rng: Random) -> list[Fraction]:
    """Chances of the five results, some of them 0."""
    parts = [rng.choice((0, 0, 1, 1, 2, 5)) for _ in RESULTS]
    if not any(parts):
        parts[rng.randrange(5)] = 1
    return [Fraction(x, sum(parts)) for x in parts]


def loss_of(pair: Pair, sign: int) -> int:
    """A lost pair counts as the worst result for each side."""
    return sign if pair is None else pair[0] - pair[1]


@pytest.mark.parametrize("seed", range(40))
def test_one_pair_is_a_fair_bet_for_every_law(seed: int) -> None:
    """The mean growth of each balance is at most 1 + a (margin - loss), for any tickets."""
    rng = Random(seed)
    cases = rng.randint(1, 5)
    margin = Fraction(rng.randint(1, 60), rng.choice((61, 100, 997)))
    plans = (plan(rng), plan(rng))
    start = Accounts(cases, margin, plans)
    for side in (start.passing, start.blocking):
        side.values = [rng.randint(UNIT // 1000, 50 * UNIT) for _ in side.values]
    tickets = legal_tickets(rng, cases, len(plans[0].stakes) + len(plans[1].stakes))
    laws = [random_law(rng) for _ in range(cases)]
    total = sum(tickets.draw[g] for g in tickets.group)
    for sign, name in ((1, "passing"), (-1, "blocking")):
        before = getattr(start, name).values
        mean = [Fraction(0)] * len(before)
        loss = Fraction(0)
        for case, law in enumerate(laws):
            chance = Fraction(tickets.draw[tickets.group[case]], total)
            for pair, p in zip(RESULTS, law, strict=True):
                loss += p * loss_of(pair, sign) / cases
                if not p:
                    continue
                played = copy(start, plans, margin)
                played.offer(tickets)
                assert played.pick(first_point(tickets, case)) == case
                played.pay([pair])
                for bet, value in enumerate(getattr(played, name).values):
                    mean[bet] += chance * p * value
        for stake, old, new in zip(getattr(start, name).plan.stakes, before, mean, strict=True):
            part = Fraction(stake, SCALE) / (1 - sign * margin)
            most = 1 + part * sign * (margin - loss)
            assert most > 0
            assert new / old <= most


def test_whole_campaigns_are_fair_even_if_the_conditions_follow_the_past() -> None:
    """All courses of two groups, of one pair and of two, with laws that react to everything.

    The loss of each pair is kept at the margin or above it, so PASS would be wrong. The expected
    balance must never exceed the start, whatever the laws and the tickets do with the past.
    """
    margin = Fraction(1, 4)
    tickets = {
        "start": Tickets((0, 1), (3, 1), ((2, 5), (1, 1))),
        "later": Tickets((0, 1), (1, 6), ((9, 1), (4, 3))),
    }
    half, none = Fraction(1, 2), Fraction(0)

    def law(history: tuple[Pair, ...], case: int) -> list[Fraction]:
        if len(history) % 2 == case:  # this case loses half the time, the other one never
            if history and history[-1] == (1, 1):
                return [none, none, half, none, half]  # also pairs that get lost
            return [none, none, half, half, none]
        return [half, none, none, half, none] if history else [none, none, none, Fraction(1), none]

    def expected(accounts: Accounts, history: tuple[Pair, ...], size: int) -> Fraction:
        """The mean of the balance over all draws and results of the rest."""
        if len(history) >= 3:
            return Fraction(accounts.passing.total, UNIT)
        offer = tickets["later" if history else "start"]
        total = sum(offer.draw)
        mean = Fraction(0)
        for picked in product(range(2), repeat=size):
            chance = Fraction(1)
            for case in picked:
                chance *= Fraction(offer.draw[case], total)
            for pairs in product(RESULTS, repeat=size):
                p = chance
                for i, (case, pair) in enumerate(zip(picked, pairs, strict=True)):
                    # Within a group a law may follow the pairs with lower numbers.
                    p *= law((*history, *pairs[:i]), case)[RESULTS.index(pair)]
                if not p:
                    continue
                played = copy(accounts, (ONE_BET, ONE_BET), margin)
                played.offer(offer)
                for case in picked:
                    played.pick(first_point(offer, case))
                played.pay(pairs)
                mean += p * expected(played, (*history, *pairs), 2)
        return mean

    assert expected(Accounts(2, margin, (ONE_BET, ONE_BET)), (), 1) <= 1


def test_the_payment_is_the_formula_of_the_contract() -> None:
    rng = Random(5)
    for _ in range(300):
        cases = rng.randint(1, 6)
        margin = Fraction(rng.randint(1, 30), 31)
        plans = (plan(rng), plan(rng))
        accounts = Accounts(cases, margin, plans)
        tickets = legal_tickets(rng, cases, len(plans[0].stakes) + len(plans[1].stakes))
        accounts.offer(tickets)
        case = accounts.pick(rng.randrange(accounts.chances))
        pair = rng.choice(RESULTS)
        accounts.pay([pair])
        g = tickets.group[case]
        all_draw = sum(tickets.draw[x] for x in tickets.group)
        row = iter(tickets.cash)
        for sign, side in ((1, accounts.passing), (-1, accounts.blocking)):
            price = SCALE - floor(SCALE * margin) if sign > 0 else SCALE + ceil(SCALE * margin)
            x = 0 if pair is None else 1 + sign * (pair[1] - pair[0])
            for b, value in zip(side.plan.stakes, side.values, strict=True):
                cash = next(row)
                money = sum(cash[y] for y in tickets.group)
                part = Fraction(UNIT * (SCALE - b) * cash[g] * all_draw)
                paid = floor(part / (SCALE * money * tickets.draw[g]))
                paid += floor(Fraction(UNIT * b * x * all_draw, price * cases * tickets.draw[g]))
                assert value == min(CAP, paid)


def test_a_verdict_needs_forty_times_the_start() -> None:
    accounts = Accounts(1, Fraction(1, 10), (Plan((1, 2), (3, 1)), ONE_BET))
    accounts.passing.values = [40 * UNIT, 40 * UNIT]
    assert accounts.passing.reached and accounts.passing.wealth == TARGET == 40
    accounts.passing.values = [40 * UNIT, 40 * UNIT - 1]
    assert not accounts.passing.reached
    assert not accounts.blocking.reached


GOOD = Tickets((0, 1, 1), (2, 3), ((1, 1), (4, 5)))


@pytest.mark.parametrize(
    "bad",
    [
        GOOD._replace(group=(0, 1)),
        GOOD._replace(group=(0, 1, 2)),
        GOOD._replace(group=(0, 1, -1)),
        GOOD._replace(group=(0, 1, True)),
        GOOD._replace(draw=(2, 0)),
        GOOD._replace(draw=(2, -3)),
        GOOD._replace(draw=(2, 3.0)),
        GOOD._replace(draw=(2, True)),
        GOOD._replace(cash=((1, 1),)),
        GOOD._replace(cash=((1, 1), (4, 0))),
        GOOD._replace(cash=((1, 1), (4,))),
        GOOD._replace(cash=((1, 1), (4, 5), (6, 7))),
    ],
)
def test_tickets_that_the_proof_does_not_cover_are_refused(bad: Tickets) -> None:
    accounts = Accounts(3, Fraction(1, 10), (ONE_BET, ONE_BET))
    with pytest.raises(IllegalTickets):
        accounts.offer(bad)
    accounts.offer(GOOD)
    assert accounts.chances == 2 + 3 + 3
    assert [accounts.pick(i) for i in range(8)] == [0, 0, 1, 1, 1, 2, 2, 2]


@pytest.mark.parametrize(
    "stakes",
    [(), (0,), (SCALE,), (-1,), (0.5,), (True,)],
)
def test_stakes_that_the_proof_does_not_cover_are_refused(stakes: tuple[int, ...]) -> None:
    with pytest.raises(IllegalTickets):
        Accounts(3, Fraction(1, 10), (Plan(stakes, (1,) * len(stakes)), ONE_BET))
    with pytest.raises(IllegalTickets):
        Accounts(3, Fraction(1, 10), (ONE_BET, Plan((5,), (0,))))
    with pytest.raises(IllegalTickets):
        Accounts(3, Fraction(1, 10), (ONE_BET, Plan((5,), (1, 1))))


@pytest.mark.parametrize("margin", [Fraction(0), Fraction(1), Fraction(-1, 2)])
def test_margins_without_a_proof_are_refused(margin: Fraction) -> None:
    with pytest.raises(ValueError, match="margin"):
        Accounts(3, margin, (ONE_BET, ONE_BET))


def test_a_draw_must_be_paid_before_the_next_offer_and_once() -> None:
    accounts = Accounts(3, Fraction(1, 10), (ONE_BET, ONE_BET))
    accounts.offer(GOOD)
    accounts.pick(0)
    with pytest.raises(IllegalTickets, match="not paid"):
        accounts.offer(GOOD)
    before = list(accounts.passing.values)
    wrong: list[list[object]] = [[], [(1, 1), (1, 1)], [(1, 2)], [(1,)], [(0.5, 1)]]
    for results in wrong:
        with pytest.raises(ValueError):
            accounts.pay(results)  # pyright: ignore[reportArgumentType]  # wrong on purpose
    assert accounts.passing.values == before
    accounts.pay([(1, 1)])
    with pytest.raises(ValueError):
        accounts.pay([(1, 1)])
    accounts.offer(GOOD)


def test_no_public_method_changes_stakes_or_weights() -> None:
    accounts = Accounts(3, Fraction(1, 10), (ONE_BET, ONE_BET))
    names = {name for name in dir(accounts) if not name.startswith("_")}
    methods = {name for name in names if callable(getattr(accounts, name))}
    assert methods == {"offer", "pick", "chance", "pay"}
    before = (accounts.passing.plan, accounts.blocking.plan)
    accounts.offer(GOOD)
    accounts.pick(1)
    accounts.pay([(0, 1)])
    assert (accounts.passing.plan, accounts.blocking.plan) == before
    with pytest.raises(AttributeError):
        accounts.passing.plan.stakes = (1,)  # pyright: ignore[reportAttributeAccessIssue]


def by_hand(digest: str, pair: int, attempt: int) -> int:
    text = b"arci-cases/1" + bytes.fromhex(digest)
    text += pair.to_bytes(4, "big") + attempt.to_bytes(4, "big")
    return int(sha256(text).hexdigest(), 16)


def test_the_draw_is_the_one_in_the_contract() -> None:
    """The three worked examples of docs/STATISTICS_RANDOM_CASES.md, and many more by hand."""
    draws = Draws("00" * 32)
    examples = [(1, 10, 0), (2, 10, 1), (3, 1000, 109)]
    assert [draws.point(pair, below) for pair, below, _ in examples] == [0, 1, 109]
    assert [draws.old_first(pair) for pair in range(1, 9)] == [False] * 6 + [True] * 2
    for pair, below, _ in examples:
        bits = (below - 1).bit_length()
        attempt = 1
        while by_hand("00" * 32, pair, attempt) % 2**bits >= below:
            attempt += 1
        assert draws.point(pair, below) == by_hand("00" * 32, pair, attempt) % 2**bits
        assert draws.old_first(pair) == (by_hand("00" * 32, pair, 0) % 2 == 0)
    assert draws.point(5, 1) == 0


@pytest.mark.parametrize("below", [2, 3, 7, 8, 9, 1000])
def test_every_point_is_drawn_equally_often(below: int) -> None:
    draws = Draws(sha256(str(below).encode()).hexdigest())
    trials = 20_000
    cells = min(below, 10)
    seen = [0] * cells
    for pair in range(1, trials + 1):
        point = draws.point(pair, below)
        assert 0 <= point < below
        seen[point * cells // below] += 1
    size = [sum(p * cells // below == c for p in range(below)) for c in range(cells)]
    wanted = [trials * s / below for s in size]
    chi = sum((a - b) ** 2 / b for a, b in zip(seen, wanted, strict=True))
    assert chi < 30  # far above the 99.9% point for nine degrees of freedom


def test_the_coin_is_fair_and_apart_from_the_draw() -> None:
    draws = Draws("ab" * 32)
    coins = [draws.old_first(pair) for pair in range(1, 20_001)]
    points = [draws.point(pair, 2) for pair in range(1, 20_001)]
    assert abs(sum(coins) - 10_000) < 400
    assert abs(sum(c == p for c, p in zip(coins, points, strict=True)) - 10_000) < 400


def test_a_case_is_drawn_as_often_as_its_tickets_say() -> None:
    rng = Random(8)
    tickets = legal_tickets(rng, 6, 2)
    accounts = Accounts(6, Fraction(1, 5), (ONE_BET, ONE_BET))
    draws = Draws("5e" * 32)
    seen = [0] * 6
    accounts.offer(tickets)
    pick: Callable[[int], int] = accounts.pick
    for pair in range(1, 20_001):
        seen[pick(draws.point(pair, accounts.chances))] += 1
    for case, count in enumerate(seen):
        chance = float(accounts.chance(case))
        assert abs(count - 20_000 * chance) < 5 * (20_000 * chance * (1 - chance)) ** 0.5 + 1
    assert sum(accounts.chance(case) for case in range(6)) == 1
