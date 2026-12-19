"""Independent support, completion, stopping and fast-path tests."""

from fractions import Fraction
from importlib import import_module
from importlib.util import find_spec
from random import Random
from typing import Any

import pytest

from arci.schema import Verdict
from bench.night_oracle import DESIGNS, check, products
from bench.night_stake import Config, policy, project, score, state
from bench.sparse_arrays import Design


@pytest.mark.skipif(find_spec("numpy") is None, reason="isolated validator")
def test_terminal_edge_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    from bench import night_stake_paths as paths

    np = import_module("numpy")
    panel = np.ones((1, 20, 100), bool)
    data = paths.prepare(Design("edge", 100, 2), panel, panel)
    count = 0

    def increment(*_: Any) -> float:
        nonlocal count
        count += 1
        return paths.TARGET - paths.EPS / 2 if count == 39 else 0.0

    monkeypatch.setattr(paths, "increment", increment)
    _, _, _, edge = paths.roll(100, 2, data, Config())
    assert edge.tolist() == [True]

    def invalid(*_: Any) -> float:
        return float("nan")

    monkeypatch.setattr(paths, "increment", invalid)
    with pytest.raises(ArithmeticError, match="nonfinite"):
        paths.roll(100, 2, data, Config())


@pytest.mark.parametrize("s", [-1, 1])
def test_all_three_level_faces(s: int) -> None:
    for floor in (4, 8, 16, 32):
        c = Config(floor=floor, cap=64 - floor)
        n = 9
        for a in (1, 8, 24, 32, 64 - floor):
            for high in range(n + 1):
                for low in range(n - high + 1):
                    h = [4 * s] * high + [-4 * s] * low + [0] * (n - high - low)
                    vector, den = project(h, 4, 3, s, a, c)
                    assert den > 0 and sum(vector) == 0
                    top = Fraction((100 - 3 * s) * (64 - floor - a), 100 * a)
                    observed = [Fraction(s * x, den) for x in vector]
                    assert max(observed) <= top
                    diffs = [Fraction(s * x, 4) - v for x, v in zip(h, observed, strict=True)]
                    free = {d for d, v in zip(diffs, observed, strict=True) if v < top}
                    assert len(free) <= 1
                    if free:
                        assert min(diffs) == next(iter(free))


def test_monotone_and_unrevealed_pairs() -> None:
    partial = [(None, None), (0, None), (1, None), (None, 1), (None, 0)]
    full = [(0, 0), (0, 1), (1, 0), (0, 1), (1, 0)]
    for i in (0, 1):
        bet = ([0, 1, -1, 0, 0], 3, 34)
        lower, actual, floor = products(bet, partial, full, 2, i, Fraction(1, 4))
        assert 0 < lower < actual and floor >= Fraction(1, 4)
    with pytest.raises(ArithmeticError):
        products(([1] * 5, 1, 31), partial, full, 2, 0, Fraction(1, 4))


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_exact_prefix_and_oracle(n: int, m: int) -> None:
    st = state(n, m)
    assert st.policy.digest == policy(n, m).digest
    assert len(st.policy.digest) == 64
    before = st.control.copy(), st.wealths(), st.actions
    with pytest.raises(ValueError):
        st.step_pairs([(1, 0)] * (n - 1) + [(0, 2)])
    assert before == (st.control, st.wealths(), st.actions)
    assert st.round == 0
    result = check("night_stake", n, m, 10)
    assert 10 <= result["rounds"] <= 200 and result["partial_rounds"] > 0
    assert Fraction(result["minimum"]) >= Fraction(policy(n, m).config.floor, 64)


def test_predictable_bets_precede_observations() -> None:
    rng = Random(1219)
    left, right = state(100, 2), state(100, 2)
    for _ in range(2):
        rows = (
            [(1, 0)] * 4 + [(0, 1)] * 4 + [(rng.randrange(2), rng.randrange(2)) for _ in range(92)]
        )
        left.step_pairs(rows)
        right.step_pairs(rows)
    bets = left.forecast(0), left.forecast(1)
    assert bets == (right.forecast(0), right.forecast(1))
    left.step_pairs([(1, 1)] * 100)
    right.step_pairs([(1, 0)] * 100)
    assert left.wealths() != right.wealths()


def test_guards_and_disallowed_designs() -> None:
    for n, m in ((20, 2), (50, 3), (100, 10)):
        with pytest.raises(ValueError):
            state(n, m)
    with pytest.raises(ValueError):
        Config(floor=16, cap=49)
    with pytest.raises(ValueError):
        Config(conserve=1)
    with pytest.raises(ValueError):
        Config(boost=True)
    st = state(100, 2)
    assert st.step_pairs([(None, None)] * 100) == Verdict.ERROR
    with pytest.raises(ValueError):
        st.step_pairs([(1, 0)] * 100)


@pytest.mark.skipif(find_spec("numpy") is None, reason="isolated validator")
@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_complete_path_parity(n: int, m: int) -> None:
    np = import_module("numpy")
    rng = np.random.default_rng(n + m)
    old = rng.random((72, 20, n)) < 0.8
    new = old ^ (rng.random(old.shape) < 0.06)
    old[:20, :, :8] = True
    new[:20, :, :8] = False
    new[20:40, :, 8:16] = True
    old[20:40, :, 8:16] = False
    results, audits = score(Design("check", n, m), old, new, len(old))
    assert audits == len(old)
    assert np.isin(results.verdict, (-1, 0, 1)).all()
    assert np.isin(results.launches, range(3, 42, 2)).all()
    with pytest.raises(ValueError):
        score(Design("check", n, m), old[:, 1:], new, 0)
