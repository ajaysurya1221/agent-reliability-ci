"""Independent scalar checks for pre-round betting and optional retirement."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from math import prod

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench.night_stop_model import LOOKS, Node, Profile, State, create, features, keep

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
CONTINUE = tuple((Node(0, 0, -1, -1),) for _ in LOOKS)


def test_binary_tree_edges() -> None:
    tree = (Node(0, 17, 1, -2), Node(1, 11, -2, -1))
    assert keep(tree, [17, 12])
    assert not keep(tree, [17, 11])
    assert not keep(tree, [18, 12])
    with pytest.raises(ValueError, match="tree"):
        create(100, 2, Profile(), ((Node(0, 0, 0, -1),), *CONTINUE[1:]))


def test_variance_feature_uses_only_prefix() -> None:
    # Two tasks with three rounds. Old histories 110, 100 and new 111,
    # 010 give two gains and one loss. Task net scores are 1 and 0.
    x = features(2, 2, 3, 140, 170, 1, 2, 0, 0, 0, 0, 0, 1, 6, -2, -1, -1, -1)
    assert x[:3] == (140, 170, 140)
    assert x[15:] == (500, 114, 666, -167, -167, -167, -167)


def test_rare_losses_exclude_permanent_switches() -> None:
    s = State(create(100, 2, Profile(), CONTINUE))
    for i in range(3):
        labels = [(1, 0), (1, int(i != 0))] + [(1, 1)] * 98
        s.step_pairs(labels)
    # Only task 2 varies on either arm. It lost exactly once.
    assert s.stat()[18:] == (3, 3, 3, 3)


def test_partial_labels_remain_conservative() -> None:
    s = State(create(100, 2, Profile(), CONTINUE))
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    assert s.errored_arms == 200 and s.flags
    assert all(x <= 1 for x in s.wealths())
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs([(1, 1)] * 100)


def test_stopping_controller_cannot_modify_a_bet() -> None:
    trees = ((Node(0, 0, -2, -2),), *CONTINUE[1:])
    left = State(create(100, 2, Profile(), trees))
    right = State(create(100, 2, Profile(), CONTINUE))
    for _ in range(3):
        assert left.forecast(0) == right.forecast(0)
        assert left.forecast(1) == right.forecast(1)
        labels = [(1, 0)] * 2 + [(1, 1)] * 98
        left.step_pairs(labels)
        right.step_pairs(labels)
        assert left.wealths() == right.wealths()
        assert left.verdict == right.verdict == Verdict.INCONCLUSIVE
    assert left.held and not right.held
    with pytest.raises(ValueError, match="stopped"):
        left.step_pairs([(1, 1)] * 100)


def check_product(
    plan: tuple[Sequence[int], int, int], labels: Sequence[Pair], m: int, side: int
) -> Fraction:
    shifts, scale, stake = plan
    margin = Fraction(m, 100)
    sign = 1 - 2 * side
    eta = Fraction(sign * stake, 64) / (1 - sign * margin)
    assert sum(shifts) == 0 and 1 <= stake <= 32 and scale > 0
    factors = []
    expected = []
    for idx, (raw, (old, new)) in enumerate(zip(shifts, labels, strict=True)):
        shift = Fraction(raw, scale)
        # Replace current labels by every completion, before observing which
        # values are hidden. Neither interpolation nor simulation is used.
        factor = min(
            1 + eta * (margin + y - x - shift)
            for x in ((old,) if old is not None else (0, 1))
            for y in ((new,) if new is not None else (0, 1))
        )
        assert factor >= Fraction(1, 2)
        factors.append(factor)
        # A heterogeneous product-law null, conditional on this entire prefix.
        mu = 2 * margin if idx < len(labels) // 2 else 0
        expected.append(1 + eta * (margin - mu - shift))
    assert min(expected) >= Fraction(1, 2) and sum(expected) == len(labels)
    assert prod(expected) <= 1
    return prod(factors, start=Fraction(1))


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_paired_products_and_future_perturbations(n: int, m: int) -> None:
    control = create(n, m, Profile(numerator=2, denominator=3), CONTINUE)
    left, right = State(control), State(control)
    k = 2 * n * m // 100
    prefix = [(1, 0)] * k + [(0, 1)] * k + [(1, 1)] * (n - 2 * k)
    for s in (left, right):
        for _ in range(2):
            assert s.step_pairs(prefix) == Verdict.INCONCLUSIVE
    plans = [left.forecast(side) for side in (0, 1)]
    assert plans == [right.forecast(side) for side in (0, 1)]
    assert any(any(shifts) for shifts, _, _ in plans)
    previous = left.wealths()
    for s, final in ((left, (0, 0)), (right, (None, None))):
        labels = list[Pair](prefix[:-3])
        labels.extend([(1, None), (None, 0), final])
        s.step_pairs(labels)
        for side in (0, 1):
            assert s.wealths()[side] == previous[side] * check_product(plans[side], labels, m, side)
    assert left.wealths() != right.wealths()


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_bad_grade_and_policy_cap(n: int, m: int) -> None:
    s = State(create(n, m, Profile(), CONTINUE))
    with pytest.raises(ValueError, match="binary"):
        s.step_pairs([(1, 1)] * (n - 1) + [(1, True)])
    assert s.round == 0 and not s.flags
    k = m * n // 100
    for _ in range(20):
        s.step_pairs([(1, 0)] * k + [(1, 1)] * (n - k))
    assert s.round == 20 and s.held and s.verdict == Verdict.INCONCLUSIVE
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs([(1, 1)] * n)
