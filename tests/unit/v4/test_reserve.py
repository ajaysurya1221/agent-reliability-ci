"""Exact independent checks of paired purchases, integer majorants and missing labels."""

from fractions import Fraction as F
from itertools import combinations_with_replacement, product
from math import prod

import pytest

from bench.frontier.design.two_rounds import product as factor
from bench.frontier.payoff import terminal
from bench.v4.reserve import Plan, Purchase, Tier, capped_product, envelope, staircase


@pytest.mark.parametrize("side", ["pass", "block"])
def test_exact_price_and_floor_all_small_laws(side: str) -> None:
    tiers = (
        Tier(3, 2, 0 if side == "pass" else -6, F(1)),
        Tier(4, 3, 6 if side == "pass" else -4, F(2, 7)),
    )
    table = staircase(3, 1, side, tiers)
    base = table.normalizer
    action = Purchase((2 * base + 1) / 3, table)
    masses = [(x, y, 6 - x - y) for x in range(7) for y in range(7 - x)]
    values: dict[tuple[int, ...], F] = {}
    for path in product(range(3), repeat=3):
        loss, gain = path.count(0), path.count(1)
        amount = action.value(loss, gain)
        assert amount == F(1, 3) + F(2, 3) * F(table.rows[gain][loss], table.scale)
        values[path] = amount
    maximum = F(0)
    for tasks in combinations_with_replacement(masses, 3):
        net = sum(x - y for x, y, _ in tasks)
        if net < 6 if side == "pass" else net > 6:
            continue
        total = sum(
            (
                amount * prod(t[k] for t, k in zip(tasks, path, strict=True))
                for path, amount in values.items()
            ),
            F(0),
        )
        maximum = max(maximum, total / 6**3)
    assert maximum == action.wealth


@pytest.mark.parametrize(("side", "cut"), [("pass", 2), ("block", -18)])
def test_full_size_terminal_and_capped_product(side: str, cut: int) -> None:
    tier = Tier(3, 2 if side == "pass" else 4, cut, F(1))
    assert staircase(200, 4, side, (tier,)) == terminal(200, 2, side, cut)
    table = capped_product(200, 4, side, 19, F(1, 1000), F(2, 19))
    for loss, gain in ((0, 0), (4, 0), (0, 1), (0, 200), (100, 100), (200, 0)):
        pi = F(*factor(side, 19, loss, gain))
        assert table.factor(loss, gain) * table.normalizer == min(1, F(1, 1000) + F(2, 19) * pi)


def test_both_directions_purchase_before_missing_outcomes() -> None:
    passing = Purchase(F(9, 10), terminal(4, 25, "pass", 0))
    blocking = Purchase(F(9, 10), terminal(4, 25, "block", -6))
    plan = Plan(4, 1, passing, blocking)
    worst = plan.settle([(None, None), (1, None), (None, 1), (1, 0)])
    assert worst == (passing.value(3, 0), blocking.value(1, 2))
    for a, b, c, d in product((0, 1), repeat=4):
        x, y = plan.settle([(a, b), (1, c), (d, 1), (1, 0)])
        assert x >= worst[0] and y >= worst[1]
    with pytest.raises(ValueError, match="mismatched"):
        Plan(4, 1, blocking, passing)
    with pytest.raises(ValueError, match="malformed"):
        plan.settle([(True, 1)] * 4)
    with pytest.raises(ValueError, match="inventory"):
        plan.settle([])
    assert Purchase(F(0), None).value(0, 1) == 0


def test_invalid_actions_fail_closed() -> None:
    with pytest.raises(ValueError, match="unaffordable"):
        Purchase(F(1, 100), terminal(4, 25, "pass", 0))
    with pytest.raises(ValueError, match="unaffordable"):
        Purchase(F(1, 2), terminal(4, 25, "pass", 12))
    with pytest.raises(ValueError, match="nonmonotone"):
        envelope(1, "pass", ((0, 1, 0), (1, 0), (1,)), 1)
    with pytest.raises(ValueError, match="invalid tier"):
        Tier(0, 1, 3, F(1, 3))
    with pytest.raises(ValueError, match="invalid product"):
        capped_product(4, 1, "pass", 0, F(1, 4), F(3))
