"""Independent exact-product oracle, policy boundary and fail-closed tests."""

from __future__ import annotations

from fractions import Fraction
from math import prod

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import v21

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))


def multiply(
    capital: Fraction, plan: tuple[object, ...], pairs: list[Pair], m: int, side: int
) -> Fraction:
    shifts, unit, stake = plan
    assert isinstance(shifts, list) and isinstance(unit, int) and isinstance(stake, int)
    assert sum(shifts) == 0 and 0 <= stake <= 32
    sign = 1 - 2 * side
    margin = Fraction(m, 100)
    q = Fraction(sign * stake, 64) / (1 - sign * margin)
    factors: list[Fraction] = []
    for (old, new), offset in zip(pairs, shifts, strict=True):
        shift = Fraction(offset, unit)
        worst = min(
            1 + q * (margin + j - i - shift)
            for i in ((0, 1) if old is None else (old,))
            for j in ((0, 1) if new is None else (new,))
        )
        assert worst >= Fraction(1, 2)
        factors.append(worst)
    return capital * prod(factors)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_paired_factors_against_all_missing_completions(n: int, m: int) -> None:
    s = v21.state(n, m)
    capital = [Fraction(1), Fraction(1)] if n == 100 else [Fraction(5, 9), Fraction(4, 5)]
    k = 2 * m * n // 100
    active = False
    for t in range(20):
        plan = (s.forecast(0), s.forecast(1))
        active |= any(any(vec) for vec, _, _ in plan)
        pairs = list[Pair]([(1, 0)] * k + [(0, 1)] * k + [(1, 1)] * (n - 2 * k))
        if t % 3 == 1:
            pairs[-3:] = [(None, 0), (1, None), (None, None)]
        before = s.actions
        result = s.step_pairs(pairs)
        for i in (0, 1):
            capital[i] = multiply(capital[i], plan[i], pairs, m, i)
        assert tuple(capital) == s.wealths()
        if s.held or result != Verdict.INCONCLUSIVE:
            break
        assert all(a or not b for a, b in zip(before, s.actions, strict=True))
    assert active
    assert s.held or s.verdict != Verdict.INCONCLUSIVE
    assert s.round <= s.policy.limit
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs([(1, 1)] * n)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_past_only(n: int, m: int) -> None:
    k = 2 * n * m // 100
    prefix = list[Pair]([(1, 0)] * k + [(0, 1)] * k + [(1, 1)] * (n - 2 * k))
    left, right = v21.state(n, m), v21.state(n, m)
    for s in left, right:
        s.step_pairs(prefix)
        s.step_pairs(prefix)
    for side in (0, 1):
        assert left.forecast(side) == right.forecast(side)
    plan = [left.forecast(i) for i in (0, 1)]
    before = left.wealths()
    for s, tail in [(left, (1, 0)), (right, (None, None))]:
        labels: list[Pair] = [tail] * n
        s.step_pairs(labels)
        for i in (0, 1):
            assert s.wealths()[i] == multiply(before[i], plan[i], labels, m, i)
    assert right.verdict == Verdict.ERROR
    assert left.verdict != Verdict.PASS


def test_net_losses_and_moderate_disagreement() -> None:
    for gain in range(3):
        negative = 4 + gain
        # At 4% residual noise a persistent net loss of four stays on
        # the same branch whether zero, one or two tasks are repaired.
        assert (
            v21.regime(
                100, 2, 0, 4, negative * 4 + 16, gain * 4, gain, negative, 4 * (negative + gain)
            )
            == 14
        )
    assert v21.regime(100, 2, 0, 4, 32, 16, 4, 4, 32) == 18
    assert [v21.regime(100, 2, 0, 4, x, 0, 0, 0, 0) for x in (13, 14, 16, 18, 20, 22)] == [
        1,
        9,
        10,
        11,
        12,
        2,
    ]
    p = v21.policy(100, 2)
    assert all(
        p.actions(
            history=[0] * 100,
            points=2,
            completed=4,
            losses=8,
            gains=8,
            prior=(12, 12),
            distances=(177, 177),
        )
    )
    assert (
        p.actions(
            history=[0] * 100,
            points=2,
            completed=4,
            losses=8,
            gains=8,
            prior=(0, 12),
            distances=(177, 177),
        )[0]
        == 0
    )


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_boundary_abstention(n: int, m: int) -> None:
    s = v21.state(n, m)
    k = n * m // 100
    for _ in range(6):
        assert s.step_pairs([(1, 0)] * k + [(1, 1)] * (n - k)) == Verdict.INCONCLUSIVE
        if s.held:
            break
    assert s.held


def test_bad_labels_are_atomic() -> None:
    s = v21.state(100, 2)
    for labels in ([(1, 1)] * 99, [(1, 1)] * 99 + [(0, True)], [(1, 1)] * 99 + [(1, 2)]):
        with pytest.raises(ValueError):
            s.step_pairs(labels)
        assert s.round == 0 and not any(s.history) and s.wealths() == (1, 1)


def test_invalid_design_and_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    for n in (20, 50, 101):
        with pytest.raises(ValueError):
            v21.policy(n, 2)
    monkeypatch.setitem(v21.BANDS, (100, 2), (0, 0, 0, 0))
    v21.policy.cache_clear()
    v21.initial_policy.cache_clear()
    with pytest.raises(ValueError, match="fingerprint"):
        v21.policy(100, 2)


def test_repeated_changes_survive_one_tie() -> None:
    s = v21.state(100, 2)
    change = [(1, 0)] * 4 + [(0, 1)] * 4 + [(1, 1)] * 92
    for pairs in (change, change, [(1, 1)] * 100):
        assert s.step_pairs(pairs) == Verdict.INCONCLUSIVE
    offsets, _, stake = s.forecast(0)
    assert stake > 0
    assert offsets[0] < offsets[-1] < offsets[4]
    assert sum(offsets) == 0


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_conditional_expected_product_at_heterogeneous_null(n: int, m: int) -> None:
    # Under conditional independence the product of the *expected*
    # one-task factors is the expected product. Vary conditional losses
    # by task while holding the equal-weight conditional mean at m.
    s = v21.state(n, m)
    k = 2 * m * n // 100
    prefix = [(1, 0)] * k + [(0, 1)] * k + [(1, 1)] * (n - 2 * k)
    for _ in range(2):
        s.step_pairs(prefix)
    for side in (0, 1):
        sign = 1 - 2 * side
        vec, scale, stake = s.forecast(side)
        q = Fraction(sign * stake, 64) * (Fraction(100, 100 - sign * m))
        expected = []
        for i, z in enumerate(vec):
            loss = Fraction(2 * m if i < n // 2 else 0, 100)
            expected.append(1 + q * (Fraction(m, 100) - loss - Fraction(z, scale)))
        assert min(expected) >= Fraction(1, 2)
        assert sum(expected) == n
        assert prod(expected) <= 1


def test_tampered_refinement(monkeypatch: pytest.MonkeyPatch) -> None:
    p = v21.policy(100, 2)
    monkeypatch.setitem(v21.REFINED, (100, 2), (p.schedule, p.noisy, p.band + 1))
    v21.policy.cache_clear()
    with pytest.raises(ValueError, match="fingerprint"):
        v21.policy(100, 2)
