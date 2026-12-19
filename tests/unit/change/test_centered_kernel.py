"""Independent rational and registration checks for the opt-in task kernel."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
from math import prod
from typing import Literal

import pytest

from arci import centered as ct
from arci.change_tuned import ERROR_FLAG, TunedRule, TunedState, build_rule
from arci.schema import Verdict


def rule(n: int = 100, points: int = 2) -> TunedRule:
    return build_rule(
        "center", [f"t{i:03d}" for i in range(n)], 20, margin=f"{points}/100", centered=True
    )


@pytest.mark.parametrize("points", [2, 3])
def test_floors_are_largest_allowed_on_grid(points: int) -> None:
    margin = Fraction(points, 100)
    for scores in product((-3, 0, 3), repeat=3):
        shifts = [Fraction(x, 4) - Fraction(sum(scores), 12) for x in scores]
        assert sum(shifts) == 0
        a, b = ct.capped(scores, 4, points, (64, 64))
        for sign, stake in ((1, a), (-1, b)):
            worst = min(sign * (-sign + margin - shift) / (1 - sign * margin) for shift in shifts)
            assert 1 + stake * worst / 64 >= Fraction(1, 2) > 1 + (stake + 1) * worst / 64
            for ds in product((-1, 0, 1), repeat=3):
                value = prod(
                    1 + sign * stake * (d + margin - shift) / (64 * (1 - sign * margin))
                    for d, shift in zip(ds, shifts, strict=True)
                )
                assert Fraction(*ct.factor(scores, 4, points, stake, sign, ds)) == value


def test_directional_envelopes_and_predictability() -> None:
    pairs = [(0, 1)] * 3 + [(1, 0)] * 5 + [(1, 1)] * 92
    partial: list[ct.Pair] = [(0, None), (1, None), (None, 1), (None, 0), (None, None), *pairs[5:]]
    left, right = TunedState(rule()), TunedState(rule())
    assert left.step_pairs(pairs) == right.step_pairs(pairs) == Verdict.INCONCLUSIVE
    before = left.wealths()
    left.step_pairs(partial)
    right.step_pairs(pairs)
    assert (left.stake, left.block_stake) == (right.stake, right.block_stake)
    assert left.errored_pairs == 5 and left.errored_arms == 6
    margin = Fraction(1, 50)
    for i, sign, stake in ((0, 1, left.stake), (1, -1, left.block_stake)):
        expected = before[i]
        for (a, b), (x, y) in zip(pairs, partial, strict=True):
            assert a is not None and b is not None
            shift = Fraction(b - a, 3) + Fraction(2, 300)
            ds = [
                new - old
                for new in (0, 1)
                for old in (0, 1)
                if (x is None or x == old) and (y is None or y == new)
            ]
            expected *= 1 + stake * (min(sign * d for d in ds) + sign * (margin - shift)) / (
                1 - sign * margin
            )
        assert left.wealths()[i] == expected


def test_task_identity_and_permutation() -> None:
    pairs = [(1, 0)] * 5 + [(0, 1)] * 5 + [(0, 0)] * 90
    same, permuted, moving = (TunedState(rule()) for _ in range(3))
    for _ in range(2):
        assert same.step_pairs(pairs) == permuted.step_pairs(pairs[::-1])
        moving.step_pairs(pairs if not moving.round else pairs[10:] + pairs[:10])
    assert same.wealths() == permuted.wealths() != moving.wealths()
    assert (same.losses, same.gains) == (moving.losses, moving.gains)


def test_retirement_uses_strict_weak_prefix_and_activation() -> None:
    active = [3] * 2 + [-3] * 2 + [0] * 96
    assert ct.weak_prefix(active, 2, 3, ((1, 3), (1, 4)))
    assert not ct.weak_prefix(active, 2, 3, ((1, 2), (1, 4)))
    assert not ct.weak_prefix(active, 2, 2, ((1, 3), (1, 4)))
    assert not ct.weak_prefix([0] * 100, 2, 3, ((1, 3), (1, 4)))
    assert ct.weak_prefix([-3] * 4 + [0] * 96, 2, 3, ((1, 1), (1, 1)))
    assert ct.prediction(active, 3, 2, "stable") == (active, 4)
    assert ct.prediction(active, 3, 3, "stable") == ([0] * 100, 1)
    assert ct.prediction(active, 3, 3, "centered") == (active, 7)


@pytest.mark.parametrize("n,points,limit", [(100, 2, 20), (100, 3, 16), (200, 2, 20), (200, 3, 19)])
def test_registered_defaults(n: int, points: int, limit: int) -> None:
    assert ct.DESIGNS[n, points] == ("stable", limit)
    plan = rule(n, points)
    assert plan.stake == "centered/1:" + ct.registration(n, points)
    assert TunedState(plan).wealths() == (
        (Fraction(1), Fraction(1)) if n == 100 else (Fraction(5, 9), Fraction(4, 5))
    )
    plan.check_plan()


def test_rejects_unknown_inputs_and_aggregate_paths() -> None:
    state = TunedState(rule())
    with pytest.raises(ValueError):
        state.step(0, 0)
    with pytest.raises(ValueError):
        state.step_pairs([(1, 0)] * 99)
    with pytest.raises(ValueError):
        state.step_pairs([(0, 1)] * 99 + [(1, 2)])
    assert state.round == 0 and state.wealths() == (1, 1)
    with pytest.raises(ValueError):
        TunedState(rule(), study_variant="centered").advance_pairs([(1, 0)] * 100)
    with pytest.raises(ValueError):
        rule(99)
    with pytest.raises(ValueError):
        ct.tables(100, 2, "unknown")


@pytest.mark.parametrize("tasks", [20, 50])
@pytest.mark.parametrize("points", [2, 3])
def test_small_suites_cannot_select_centered(tasks: int, points: int) -> None:
    with pytest.raises(ValueError, match="100 or 200 tasks"):
        rule(tasks, points)


@pytest.mark.parametrize(
    "errors,other,expected",
    [(10, (1, 1), Verdict.INCONCLUSIVE), (11, (1, 1), Verdict.ERROR), (11, (1, 0), Verdict.BLOCK)],
)
def test_missingness_cutoff_and_block_precedence(
    errors: int, other: tuple[Literal[0, 1], Literal[0, 1]], expected: Verdict
) -> None:
    state = TunedState(rule())
    assert state.step_pairs([(None, 0)] * errors + [other] * (100 - errors)) == expected
    assert (ERROR_FLAG in state.flags) == (errors > 10)
    if expected != Verdict.INCONCLUSIVE:
        with pytest.raises(ValueError, match="already stopped"):
            state.step_pairs([(0, 1)] * 100)
