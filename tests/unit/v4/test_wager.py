"""Paired scalar checks for the deterministic research wager overlay."""

from collections.abc import Sequence
from fractions import Fraction as F
from itertools import product

import pytest

from arci import centered
from bench.frontier import payoff
from bench.v4 import reserve, wager

OPEN = ((20, 1), (20, 1))


def mock_actions(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    # Force LP for PASS and an affordable floor for BLOCK. The third
    # selector applies an override on only one of the two directions.
    seen: list[tuple[str, int]] = []

    def fit(side: str, noisy: int) -> wager.Fit:
        seen.append((side, noisy))
        table = payoff.terminal(200, 2, side, 1 if side == "pass" else -26)
        first = 1 if side == "pass" else 0
        last = first or 2
        return wager.Fit(
            tuple(bytes([s]) * 21 * wager.WIDTH for s in (first, 2, last)),
            (table, table),
            1,
        )

    monkeypatch.setattr(wager, "fit_menu", fit)
    return seen


def test_commitment_and_separate_worst_completions(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = mock_actions(monkeypatch)
    wealth = list(OPEN)
    plan = wager.commit("both", 200, 2, 3, 9, 3, wealth, (13, 14))
    assert plan
    wealth[0] = (0, 1)
    assert plan.opening == OPEN
    assert seen == [("pass", 0), ("block", 0)]
    first, second = plan.actions
    assert first and second
    observed = plan.settle([(None, None), (1, None), (None, 1)] + [(1, 1)] * 197)
    cash = F(1, wager.CASH)
    assert F(*observed[0]) == 20 * (cash + (1 - cash) * first.table.factor(2, 0))
    assert F(*observed[1]) == 40 * reserve.Purchase(F(1, 2), second.table).value(0, 2)
    for a, b, c, d in product((0, 1), repeat=4):
        full = plan.settle([(a, b), (1, c), (d, 1)] + [(1, 1)] * 197)
        assert all(F(*x) <= F(*y) for x, y in zip(observed, full, strict=True))
    assert len(seen) == 2
    wager.commit("both", 200, 2, 3, 9, 4, OPEN, (13, 14))
    assert seen[-2:] == [("pass", 1), ("block", 1)]


def test_ordinary_opposite_stake_survives(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_actions(monkeypatch)
    plan = wager.commit("lp", 200, 2, 4, 9, 0, OPEN, (18, 11))
    assert plan and plan.actions[0] and plan.actions[1] is None
    pairs: Sequence[centered.Pair] = [(1, 0)] * 90 + [(None, 1)] * 110
    result = plan.settle(pairs)
    assert F(*result[0]) > 0
    assert F(*result[1]) == 20 * F(*centered.factor([0] * 200, 1, 2, 11, -1, [-1] * 90 + [1] * 110))
    with pytest.raises(ValueError, match="incomplete"):
        plan.settle(pairs[:-1])
    with pytest.raises(ValueError, match="malformed"):
        plan.settle([(True, 0)] * 200)


def test_unhandled_states_and_invalid_stakes(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = mock_actions(monkeypatch)
    for n, m, t, h in ((100, 2, 2, 9), (200, 3, 2, 9), (200, 2, 1, 9), (200, 2, 8, 9)):
        assert wager.commit("reserve", n, m, t, h, 0, OPEN, (2, 3)) is None
    assert not seen
    with pytest.raises(ValueError, match="prefix"):
        wager.commit("both", 200, 2, 3, 9, 0, OPEN, (1, 0))
    with pytest.raises(ValueError, match="capital"):
        wager.commit("both", 200, 2, 3, 9, 0, [(0, 1), (11, 1)], (1, 1))
    # A floor cannot be purchased at or below the exact price.
    assert wager.commit("reserve", 200, 2, 3, 9, 0, [(1, 5)] * 2, (3, 4)) is None


def test_fitted_selectors_keep_modes_separate() -> None:
    pytest.importorskip("scipy.optimize")
    fit = wager.fit_menu("pass", 0)
    lp, floor, both = fit.selectors
    assert fit.lp_count == 36
    assert 0 < max(lp) <= fit.lp_count
    assert min(a for a in floor if a) > fit.lp_count
    assert any(0 < a <= fit.lp_count for a in both)
    for picks in fit.selectors:
        assert len(picks) == 21 * wager.WIDTH
        assert all(a <= len(fit.tables) for a in picks)
        assert not any(picks[: 2 * wager.WIDTH])
