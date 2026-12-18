"""The Bellman variants must differ only in the explicit lottery permissions."""

from fractions import Fraction as F
from functools import cache
from typing import Any

import pytest

from bench import low_train
from bench.low_limits import point
from bench.v4 import cone, cone_lp

np: Any = pytest.importorskip("numpy")
pytest.importorskip("scipy.optimize")


@pytest.mark.parametrize("side", ["pass", "block"])
def test_full_lp_constraints_and_exact_budget(side: str) -> None:
    matrix, first = cone_lp.constraints(side)
    assert first == 4 * cone_lp.SIZE and matrix.shape[0] - first == 785
    law = low_train.law(200, 2, 1, 3 if side == "pass" else 5)
    w = F(1, 72 if side == "pass" else 50)
    action = cone_lp.propose(side, law, w, 0.7)
    assert 0 < action.normalizer <= w
    assert len(action.rows) == 201
    assert all(max(row) <= action.scale for row in action.rows)
    reduced = np.array(
        [action.rows[g][i] / action.scale for i in range(cone_lp.L) for g in range(cone_lp.G)]
    )
    prices = (matrix @ reduced)[first:]
    assert abs(max(prices) - float(action.normalizer)) < 1e-12


@pytest.mark.parametrize("grid", [8, 128])
@pytest.mark.parametrize("mode", ["deterministic", "terminal"])
def test_direct_enumeration_without_lotteries(
    grid: int, mode: cone.Mode, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A point between two unequal outcomes on the deterministic lattice
    # may not be valued by interpolating the continuation function.
    def refuse(*_args: Any) -> None:
        raise AssertionError("unexpected hull")

    monkeypatch.setattr(cone, "_lottery", refuse)
    support = [(0, 0, 0.4), (1, 0, 0.6)]
    factors = [[F(3, 2), F(2, 3)], [F(12, 5), F(0)]]
    opening = F(1, 5)
    menu = cone.kernels(grid, opening, support, factors)
    fee = 0.036

    def down(v: F) -> int:
        return next(
            (i for i in range(menu.depth + 1) if point(grid, -i) <= v),
            menu.depth + 1,
        )

    @cache
    def direct(h: int, i: int) -> tuple[float, float]:
        if i == 0:
            return 1.0, 0.0
        if i > menu.depth:
            return 0.0, 0.0
        wealth = point(grid, -i)
        best = (0.0 if mode == "deterministic" else float(wealth), 0.0)
        if not h:
            return best
        for action in factors:
            x, y = (direct(h - 1, down(wealth * factor)) for factor in action)
            power = 0.4 * x[0] + 0.6 * y[0]
            cost = 1 + 0.4 * x[1] + 0.6 * y[1]
            if power - fee * cost > best[0] - fee * best[1] + 1e-12:
                best = power, cost
        return best

    expected = direct(5, down(opening))
    actual = cone.solve(menu, mode, 5, fee)
    assert abs(actual.power - expected[0]) < 1e-11
    assert abs(actual.rounds - expected[1]) < 1e-11


def test_cash_and_terminal_coin_are_different() -> None:
    menu = cone.kernels(8, F(1, 2), [(0, 0, 1.0)], [[F(1)]])
    det, terminal, lottery = (cone.solve(menu, mode, 4) for mode in cone.MODES)
    assert det.power == 0 and det.rounds == 0
    assert 0 < terminal.power <= 0.5 and abs(terminal.power - lottery.power) < 1e-12


def test_fair_split_is_in_wealth_and_crossing_exact() -> None:
    grid = 16
    x = point(grid, 7)
    for expected, v in ((7, x), (6, x - F(1, 10**60)), (7, x + F(1, 10**60))):
        j, share = cone.bracket(grid, v)
        assert j == expected
        assert abs(float(point(grid, j)) * (1 + share / grid) - float(v)) < 1e-14
    # A single step ends below the threshold. A fair wealth split followed
    # by a terminal coin spends the fraction dropped by deterministic floors.
    opening = point(grid, -7)
    menu = cone.kernels(grid, opening, [(0, 0, 1.0)], [[F(11, 10)]])
    terminal = cone.solve(menu, "terminal", 1)
    lottery = cone.solve(menu, "lottery", 1)
    assert terminal.power < lottery.power
    assert abs(lottery.power - float(opening * F(11, 10))) < 1e-12


def test_nonfinite_projection_and_malformed_kernel_fail_closed() -> None:
    with pytest.raises(ArithmeticError):
        cone_lp.certify("pass", np.full(cone_lp.SIZE, np.nan))
    with pytest.raises(ValueError):
        cone.kernels(8, F(1, 2), [(0, 0, 0.1)], [[F(1)]])
    with pytest.raises(ValueError):
        cone.kernels(8, F(1, 2), [(0, 0, 1.0)], [[F(-1)]])
