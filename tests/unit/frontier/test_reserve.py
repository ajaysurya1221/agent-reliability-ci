"""Independent prices and transitions for the analytical reserve experiments."""

from fractions import Fraction
from itertools import product

import pytest

from arci import centered
from bench.frontier import payoff
from bench.frontier.design import reserve, two_rounds

Q = Fraction


def _thresholds(n: int) -> list[tuple[int, ...]]:
    return [
        row
        for row in product(*(range(n + 2 - g) for g in range(n + 1)))
        if all(
            not (loss < row[g] and loss >= row[g + 1]) for g in range(n) for loss in range(n - g)
        )
    ]


@pytest.mark.parametrize("side", ["pass", "block"])
def test_all_nested_small_tables(side: str) -> None:
    n = 3
    pairs = [
        (loss, g) for total in range(n, -1, -1) for g in range(total + 1) for loss in (total - g,)
    ]
    observed = 0
    for inner, outer in product(_thresholds(n), repeat=2):
        levels: dict[tuple[int, int], Fraction] = {}
        for loss, g in pairs:
            hit = (loss < inner[g]) == (side == "pass")
            keep = (loss < outer[g]) == (side == "pass")
            if hit and not keep:
                break
            value = Q(1) if hit else Q(1, 3) if keep else Q(0)
            if loss + g < n:
                value = max(value, (levels[loss + 1, g] + levels[loss, g + 1]) / 2)
            levels[loss, g] = max(value, levels.get((loss + 1, g + 1), Q(0)))
        else:
            if not any(levels.values()):
                continue
            table = reserve.certify(1, side, inner, keep=outer, reserve=Q(1, 3))
            observed += 1
            assert all(Q(table.rows[g][loss], table.scale) == levels[loss, g] for loss, g in pairs)
            # At mean one for three tasks the extremizers are one certain
            # loss, two fair coins and three independent 1/3 losses.
            a, b, c, d = (levels[j, 0] for j in range(4))
            price = max(b, (a + 2 * b + c) / 4, (8 * a + 12 * b + 6 * c + d) / 27)
            assert price == table.normalizer
            if price < 1:
                w = (1 + price) / 2
                assert reserve.floor(table, w) == Q(1, 2)
                for (loss, g), value in levels.items():
                    assert reserve.factor(table, w, loss, g) * w == (1 + value) / 2
    assert observed > 50


def test_malformed_unaffordable_and_non_nested_are_rejected() -> None:
    a = (1, 1, 1, 1)
    table = reserve.certify(1, "pass", a)
    with pytest.raises(ValueError, match="unaffordable"):
        reserve.floor(table, table.normalizer / 2)
    with pytest.raises(ValueError, match="non-monotone"):
        reserve.certify(1, "pass", (1, 0, 1, 1))
    with pytest.raises(ValueError, match="support"):
        reserve.certify(1, "block", (1, 1, 1, 2))
    with pytest.raises(ValueError, match="nested"):
        reserve.certify(1, "pass", a, keep=(0, 1, 1, 1), reserve=Q(1, 2))
    with pytest.raises(ValueError, match="reserve"):
        reserve.certify(1, "pass", a, keep=a, reserve=Q(1))
    with pytest.raises(ValueError, match="support"):
        reserve.certify(1, "pass", (True, 1, 1, 1))


@pytest.mark.parametrize(("side", "b", "sign"), [("pass", 2, 1), ("block", -18, -1)])
def test_exact_match_to_known_tables_and_factors(side: str, b: int, sign: int) -> None:
    n = two_rounds.N
    table = reserve.certify(two_rounds.MEAN, side, two_rounds.cuts(side, b))
    assert table == payoff.terminal(n, two_rounds.M, side, b)
    for k, loss, gain in product((0, 1, 15, 63), (0, 5, 45), (0, 7, 21)):
        x = [-1] * loss + [1] * gain + [0] * (n - loss - gain)
        assert Q(*two_rounds.product(side, k, loss, gain)) == Q(
            *centered.factor([0] * n, 1, two_rounds.M, k, sign, x)
        )


def test_terminal_costs_round_up_and_wealth_rounds_down() -> None:
    grid = two_rounds.GRID
    mass = (0.25, 0.75)
    curve = two_rounds.terminal_curve([[(3, 2), (1, 3)]], [(grid - 1, [False, True])], mass)
    assert two_rounds.continuation(curve, mass, [2 * grid // 3, 0]) == 0
    assert two_rounds.continuation(curve, mass, [2 * grid // 3 + 1, grid - 1]) == 0.625
    assert two_rounds.continuation(curve, mass, [grid, grid]) == 1


def test_final_menu_includes_all_four_loss_only_events() -> None:
    support = [(0, 0), (1, 0), (2, 1), (3, 2), (4, 0)]
    events = two_rounds.terminal_events("pass", support)
    assert len(events) == 32
    for k in range(4):
        assert events[k][1] == [i <= k for i in range(5)]
    assert len(two_rounds.terminal_events("block", support)) == 48
