"""Numerical checks of the shared pass, skipped by installations without NumPy."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction as F
from itertools import pairwise
from typing import Any

import pytest

from bench import apex_stop, apex_stop_lock, slack_stop
from bench import apex_stop_paths as paths
from bench.apex_stop_state import PREVIOUS, Policy, build
from bench.slack_stop_verify import special
from bench.sparse_arrays import Design
from tests.unit.apex_stop.edges import EDGES, campaign

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
EXTRA = ("shift(4,0)", "shift(0,9)", "shift(16,16)", "shift(-5,3)", "plus(0,0)", "plus(-12,16)")


def arms(np: Any, n: int, m: int, count: int = 12) -> tuple[Any, Any]:
    """Special paths, then noisy campaigns with a loss from zero to twice the margin."""
    a, b = special(n, m)
    rng = np.random.Generator(np.random.PCG64(7411 + 10 * n + m))
    olds, news = [a], [b]
    for scale in (0, 0.5, 0.75, 1, 2):
        x = rng.random((count, 20, n)) < 0.8
        y = x ^ (rng.random(x.shape) < 0.02)
        y &= rng.random(x.shape) >= scale * m / 80
        olds.append(x)
        news.append(y)
    left, right = np.concatenate(olds), np.concatenate(news)
    left.setflags(write=False)
    right.setflags(write=False)
    return left, right


def made(n: int, m: int, name: str) -> Policy:
    return build(slack_stop.policy(n, m), name, apex_stop_lock.tables(n, m))


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_previous_policy_agrees_with_its_own_module(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    a, b = arms(np, n, m, 40)
    d = Design("unused", n, m)
    expected, _ = slack_stop.score(d, a, b, checks=3)
    answer, audits = apex_stop.score(d, a, b, PREVIOUS, checks=3)
    assert audits >= 3 and answer.verdict.dtype == np.int8
    assert np.array_equal(answer.verdict, expected.verdict)
    assert np.array_equal(answer.launches, expected.launches)
    assert tuple(answer.verdict[:2]) == (1, -1)
    assert {-1, 0, 1} <= set(answer.verdict.tolist())
    assert not a.flags.writeable and not b.flags.writeable
    for i in (0, 1, 5, 20, 60, 100):
        state = apex_stop.state(n, m, PREVIOUS)
        for x, y in zip(a[i], b[i], strict=True):
            state.step_pairs(list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True)))
            if state.held or state.verdict.name != "INCONCLUSIVE":
                break
        assert 2 * state.round + 1 == expected.launches[i]


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_one_pass_equals_each_candidate_alone_and_the_scalar_state(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    a, b = arms(np, n, m)
    d = Design("unused", n, m)
    names = apex_stop.candidates(n, m)
    together = apex_stop.score_many(d, a, b, names, checks=2)
    assert tuple(together) == names
    for name in names:
        alone, _ = apex_stop.score(d, a, b, name, checks=2)
        assert np.array_equal(alone.verdict, together[name][0].verdict)
        assert np.array_equal(alone.launches, together[name][0].launches)
    rules = tuple(made(n, m, name) for name in (PREVIOUS, *EXTRA))
    batch = paths.accumulate(d, a, b, rules)
    reasons: Counter[str] = Counter()
    every = paths.score_many(d, a, b, rules, checks=0)
    for k, p in enumerate(rules):
        result, audits = every[k]
        assert audits == int(batch.edge[k].sum())
        single, count = paths.score_with(d, a, b, p, checks=len(a) if k == 1 else 0)
        assert count == (len(a) if k == 1 else int(paths.accumulate(d, a, b, (p,)).edge.sum()))
        assert np.array_equal(single.verdict, result.verdict)
        assert np.array_equal(single.launches, result.launches)
        for i in range(len(a)):
            state = paths.replay(batch, a, b, i, p, k)
            assert paths.decision(state) == (result.verdict[i], result.launches[i])
            reasons[state.reason] += 1
    assert reasons["look"] and reasons["futility"] and reasons["horizon"] and reasons[""]
    with pytest.raises(ValueError, match="distinct"):
        paths.score_many(d, a, b, (rules[0], rules[0]))
    with pytest.raises(ValueError, match="wrong design"):
        paths.score_many(Design("unused", 300 - n, m), a, b, rules)
    with pytest.raises(ValueError, match="replay count"):
        paths.score_with(d, a, b, rules[0], checks=-1)
    with pytest.raises(ValueError, match="Boolean"):
        paths.score_with(d, a.astype(np.int8), b, rules[0])
    with pytest.raises(ValueError, match="Boolean"):
        paths.score_with(d, a[:, :-1], b[:, :-1], rules[0])


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_unflagged_difference_from_the_scalar_state_is_an_error(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    a, b = arms(np, n, m)
    d = Design("unused", n, m)
    loose, tight = made(n, m, "shift(16,16)"), made(n, m, "shift(-12,-12)")
    batch = paths.accumulate(d, a, b, (loose,))
    assert (batch.launches != paths.accumulate(d, a, b, (tight,)).launches).any()
    with pytest.raises(ArithmeticError, match="scalar"):
        paths.audit(d, a, b, (tight,), batch, len(a), False)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_raising_cuts_never_retires_earlier_or_loses_a_decision(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    a, b = arms(np, n, m, 40)
    d = Design("unused", n, m)
    base, _ = slack_stop.score(d, a, b, checks=1)
    ladder = (
        "shift(-12,-12)",
        "shift(-3,-3)",
        PREVIOUS,
        "shift(4,0)",
        "shift(4,9)",
        "shift(16,16)",
    )
    results = [r for r, _ in paths.score_many(d, a, b, tuple(made(n, m, v) for v in ladder), 1)]
    assert np.array_equal(results[2].launches, base.launches)
    moved = 0
    for lower, higher in pairwise(results):
        assert (higher.launches >= lower.launches).all()
        assert ((lower.verdict == 0) | (higher.verdict == lower.verdict)).all()
        moved += int((higher.launches > lower.launches).sum())
    assert moved
    for name in apex_stop.candidates(n, m):
        p = apex_stop.policy(n, m, name)
        if p.kind == "shift" and min(p.early, p.late) >= 0:
            result, _ = apex_stop.score(d, a, b, name)
            assert (result.launches >= base.launches).all()
            assert ((base.verdict == 0) | (result.verdict == base.verdict)).all()


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_unit_capital_changes_nothing_at_100_tasks(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    a, b = arms(np, n, m)
    d = Design("unused", n, m)
    different = 0
    for name in apex_stop.candidates(n, m):
        usual, _ = apex_stop.score(d, a, b, name, checks=2)
        unit, audits = apex_stop.score(d, a, b, name, checks=len(a), unit_capital=True)
        assert audits == len(a)
        same = np.array_equal(usual.verdict, unit.verdict) and np.array_equal(
            usual.launches, unit.launches
        )
        assert same or n == 200
        different += not same
    assert bool(different) == (n == 200)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_credit_is_one_exactly_at_a_decision_on_that_side(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    a, b = arms(np, n, m)
    d = Design("unused", n, m)
    vetoes = 0
    for name in apex_stop.candidates(n, m):
        result, _ = apex_stop.score(d, a, b, name, checks=2)
        passing, blocking = apex_stop.credit(d, a, b, name)
        found = apex_stop.stop(d, a, b, name, checks=len(a))
        assert passing.dtype == np.float64 and blocking.dtype == np.float64
        assert np.array_equal(found.verdict, result.verdict)
        assert np.array_equal(found.launches, result.launches)
        assert ((passing >= 0) & (passing <= 1) & (blocking > 0) & (blocking <= 1)).all()
        both = (found.passing == 1) & (blocking == 1)
        assert np.array_equal(passing == 1, (result.verdict == 1) | (both & ~found.veto))
        assert np.array_equal(blocking == 1, (result.verdict == -1) | both)
        vetoed = np.where(found.veto, 0.0, found.passing)
        assert np.allclose(passing, vetoed, rtol=1e-9, atol=0)
        assert np.allclose(blocking, found.blocking, rtol=1e-9, atol=0)
        assert np.array_equal(blocking == 1, found.blocking == 1)
        assert (passing[found.veto] == 0).all()
        vetoes += int(((found.passing == 1) & found.veto).sum())
        for i in range(0, len(a), 7):
            state = apex_stop.state(n, m, name)
            for x, y in zip(a[i], b[i], strict=True):
                state.step_pairs(
                    list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True))
                )
                if state.held or state.verdict.name != "INCONCLUSIVE":
                    break
            exact = [min(F(1), F(u, 40 * v)) for u, v in state.wealth_ratios()]
            assert abs(found.passing[i] - exact[0]) < 1e-9 and abs(blocking[i] - exact[1]) < 1e-9
            assert bool(found.veto[i]) == bool(state.flags)
    # At 200 tasks and 3 points the special paths cross before a monitor can fire.
    assert vetoes or (n, m) == (200, 3)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_shared_pass_retires_only_above_the_locked_futility_threshold(n: int, m: int) -> None:
    """The float pass alone, with no scalar replay, on campaigns that land on a threshold."""
    np = pytest.importorskip("numpy")
    cases = [(look, above) for tasks, points, _, look, above in EDGES if (tasks, points) == (n, m)]
    made_ = [campaign(n, m, i) for tasks, points, i, _, _ in EDGES if (tasks, points) == (n, m)]
    assert {above for _, above in cases} == {0, 1}
    a = np.array([old for old, _ in made_], dtype=bool)
    b = np.array([new for _, new in made_], dtype=bool)
    d = Design("unused", n, m)
    rules = (apex_stop.policy(n, m, PREVIOUS), apex_stop.policy(n, m, "plus(0,0)"))
    batch = paths.accumulate(d, a, b, rules)
    # No distance came near an integer, so the float pass decided these campaigns itself.
    assert not batch.edge.any()
    alone, audits = apex_stop.score(d, a, b, "plus(0,0)", checks=0)
    assert audits == 0
    for j, (look, above) in enumerate(cases):
        for found in (
            (int(batch.verdict[1, j]), int(batch.launches[1, j])),
            (int(alone.verdict[j]), int(alone.launches[j])),
        ):
            if above:
                assert found == (0, 2 * look + 1)
            else:
                assert found[1] > 2 * look + 1
        state = paths.replay(batch, a, b, j, rules[1], 1)
        assert paths.decision(state) == (batch.verdict[1, j], batch.launches[1, j])
        assert (state.reason == "futility" and state.round == look) == bool(above)
