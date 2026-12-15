"""Verify the pre-round contract and the scalar/vector boundary."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from fractions import Fraction
from importlib import import_module
from importlib.util import find_spec
from random import Random
from typing import Any

import pytest

from arci.schema import Verdict
from bench import night_oracle
from bench import slack_stake as algo
from bench.sparse_arrays import Design


def profile() -> dict[str, Any]:
    return dict(config=asdict(algo.Config()), cut=[[0] * 60 for _ in range(6)])


def test_hedge_design_and_integrity() -> None:
    with pytest.raises(ValueError, match="unsafe"):
        algo.Config(cap=62)
    with pytest.raises(ValueError, match="integer"):
        algo.Config(boost=True)
    for n, m in ((20, 2), (50, 3), (100, 4), (500, 2)):
        with pytest.raises(ValueError, match="unsupported"):
            algo.policy(n, m)
    p = profile()
    first = algo.from_profile(100, 2, p)
    p["cut"][1][2] = 2
    assert first.cuts[1][2] == 0 and first.digest != algo.from_profile(100, 2, p).digest
    p["cut"][0][0] = True
    with pytest.raises(ValueError, match="invalid integer"):
        algo.from_profile(100, 2, p)
    p = profile()
    p["cut"][0].pop()
    with pytest.raises(ValueError, match="invalid integer"):
        algo.from_profile(100, 2, p)


def test_masked_pairs_leave_a_pessimistic_product() -> None:
    rng = Random(1275)
    path = algo.State(algo.from_profile(100, 2, profile()))
    for _ in range(20):
        bets = path.forecast(0), path.forecast(1)
        capital = path.wealths()
        masked, complete = night_oracle.trial(rng, 100, 2, 2)
        values = [
            night_oracle.products(bet, masked, complete, 2, i, Fraction(3, 64))
            for i, bet in enumerate(bets)
        ]
        path.step_pairs(masked)
        for i, (worst, actual, _) in enumerate(values):
            assert 0 < worst <= actual
            assert path.wealths()[i] == capital[i] * worst
        if path.held or path.verdict != Verdict.INCONCLUSIVE:
            break
    assert path.held or path.verdict != Verdict.INCONCLUSIVE


def test_prefix_and_invalid_input() -> None:
    p = algo.from_profile(100, 2, profile())
    st = algo.State(p)
    st.step_pairs([(1, 0)] * 4 + [(0, 1)] * 4 + [(1, 1)] * 92)
    before = deepcopy(st.__dict__)
    both = st.forecast(0), st.forecast(1)
    assert any(both[0][0])
    for invalid in ([(1, 1)] * 99, [(1, 1)] * 99 + [(1, 2)]):
        with pytest.raises(ValueError):
            st.step_pairs(invalid)
        assert st.__dict__ == before
    twin = deepcopy(st)
    for path, labels in ((st, [(1, 1)] * 100), (twin, [(1, 0)] * 100)):
        for side, bet in enumerate(both):
            assert path.forecast(side) == bet
        values = [
            night_oracle.products(bet, labels, labels, 2, i, Fraction(3, 64))[0]
            for i, bet in enumerate(both)
        ]
        initial = path.wealths()
        path.step_pairs(labels)
        assert path.wealths() == tuple(x * y for x, y in zip(initial, values, strict=True))
    assert twin.verdict == Verdict.BLOCK


def test_futility_cannot_issue_a_direction() -> None:
    p = profile()
    p["cut"][0][0] = -1
    st = algo.State(algo.from_profile(100, 2, p))
    for _ in range(3):
        assert st.step_pairs([(1, 0)] * 2 + [(0, 0)] * 98) == Verdict.INCONCLUSIVE
    assert st.held and not any(st.crossings)
    old = deepcopy(st.__dict__)
    with pytest.raises(ValueError, match="stopped"):
        st.step_pairs([(1, 1)] * 100)
    assert st.__dict__ == old


@pytest.mark.parametrize(("n", "points"), night_oracle.DESIGNS)
def test_locked_strategy(n: int, points: int) -> None:
    st = algo.state(n, points)
    assert st.actions == tuple(
        st.strategy.config.first + i * st.strategy.config.plus for i in range(2)
    )
    assert st.policy.digest == algo.policy(n, points).digest
    assert st.wealths() == ((1, 1) if n == 100 else (Fraction(5, 9), Fraction(4, 5)))


@pytest.mark.skipif(find_spec("numpy") is None, reason="validator only")
@pytest.mark.parametrize(("n", "points"), night_oracle.DESIGNS)
def test_fast_complete_paths(n: int, points: int) -> None:
    np = import_module("numpy")
    rng = np.random.default_rng(179104 + n + points)
    d = Design("test", n, points)
    a = rng.random((24, 20, n)) < 0.78
    b = a ^ (rng.random(a.shape) < 0.03)
    k = n * points // 50
    a[8:, :, :k], b[8:, :, :k] = True, False
    a[8:, :, k : 2 * k], b[8:, :, k : 2 * k] = False, True
    b[16:] &= rng.random(a[16:].shape) > 0.026
    a[1, :2] = False
    b[1, :2] = False
    result, count = algo.score(d, a, b, checks=len(a))
    assert count == len(a) and np.all(result.launches <= 41)
    with pytest.raises(ValueError, match="binary"):
        algo.score(d, a.astype(int), b)
