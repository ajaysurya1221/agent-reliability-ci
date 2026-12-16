"""Oracle checks at the least favourable fully correlated round laws."""

from fractions import Fraction as F
from itertools import product

import pytest

from arci.schema import Verdict
from bench.centered_round import (
    Registration,
    RoundState,
    factors,
    replay,
    tie_rounds,
)
from bench.tuned.archive import dump


@pytest.mark.parametrize("points", (2, 3))
def test_boundary_wealth_and_dependence(points: int) -> None:
    m = F(points, 100)
    # All tasks agree perfectly within a round. Loss equals +1 or -1.
    p = (1 + m) / 2
    for sign in (-1, 1):
        for high, low in zip(factors(F(1), m, sign), factors(F(-1), m, sign), strict=True):
            assert min(high, low) >= 0
            assert p * high + (1 - p) * low == 1
    state = RoundState(100, points, 500)
    for _ in range(tie_rounds(points)):
        assert state.verdict == Verdict.INCONCLUSIVE
        state = state.next_round([(1, 1)] * 100)
    assert state.verdict == Verdict.PASS
    assert state.round == (246 if points == 2 else 163)
    with pytest.raises(ValueError):
        state.next_round([(1, 1)] * 100)


def test_partial_arms_are_conservative_against_every_latent_completion() -> None:
    state = RoundState(10, 2, 300)
    for a, b in product((0, 1, None), repeat=2):
        observed = state.next_round([(a, b)] * 10)
        for x, y in product((0, 1), repeat=2):
            if (a is None or x == a) and (b is None or y == b):
                latent = state.next_round([(x, y)] * 10)
                for lower, upper in zip(
                    observed.passing + observed.blocking,
                    latent.passing + latent.blocking,
                    strict=True,
                ):
                    assert 0 <= lower <= upper


def make(**options: object) -> Registration:
    return Registration.model_validate(
        dict(
            dependence="round",
            conditional_null_contract=True,
            fixed_before_runs=True,
            tasks=("a", "b"),
            points=2,
            horizon=300,
        )
        | options
    )


def test_precommit_abstention_and_cost() -> None:
    reg = make()
    data = dump(dict(tasks=["a", "b"], round=1, pairs=[[1, 0], [0, None]]))
    key = str(reg.plan()["registration_sha256"])
    result = replay(reg, key, data)
    assert result["process_exit"] == 3 and result["candidate_missing"] == 1
    assert result["launches"] == 3 and result["eligible_for_ci"] is False
    for changed in (make(points=3), make(tasks=("b", "a")), make(horizon=20)):
        with pytest.raises(ValueError):
            replay(changed, key, data)
    assert not make(horizon=20).plan()["feasible"]
    with pytest.raises(ValueError):
        replay(reg, key, data + b"\n" + data)
    with pytest.raises(ValueError):
        replay(reg, key, data.replace(b"null", b"true"))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        replay(reg, key, b'{"round":2,' + data[1:])
    for invalid in (
        dict(dependence="unknown"),
        dict(fixed_before_runs=False),
        dict(conditional_null_contract=False),
    ):
        with pytest.raises(ValueError):
            make(**invalid)


@pytest.mark.parametrize("n,m", tuple(product((100, 200), (2, 3))))
def test_independent_candidate_never_returns_ci_success(n: int, m: int) -> None:
    tasks = tuple(map(str, range(n)))
    reg = make(tasks=tasks, dependence="independent", points=m, horizon=20)
    plan = reg.plan()
    assert plan["table_sha256"] and plan["max_launches"] in (39, 41)
    key = str(plan["registration_sha256"])
    data = dump(dict(tasks=tasks, round=1, pairs=[[0, 1]] * n))
    result = replay(reg, key, data)
    assert result["statistical_verdict"] == "PASS"
    assert result["process_exit"] == 2 and not result["eligible_for_ci"]
    with pytest.raises(ValueError):
        replay(reg, key, data + b"\n" + dump(dict(tasks=tasks, round=2, pairs=[[1, 0]] * n)))
