"""Offline 100 by 2 challenger. No simulations or external data required."""

from fractions import Fraction
from random import Random
from typing import Any

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import edge_predict as method
from bench.sparse_arrays import Design


@pytest.mark.parametrize("intermittent", (0, 1, 2))
def test_predictable_products_and_adverse_completions(intermittent: int) -> None:
    s = method.state(100, 2)
    assert s.rule.digest == s.policy.digest == method.policy(100, 2).digest
    support = Fraction(s.rule.config.floor, 64)
    assert support >= Fraction(1, 64)
    rng = Random(504 + intermittent)
    capital = [Fraction(1), Fraction(1)]
    for _ in range(20):
        # The test obtains both plans before drawing any labels for this round.
        plans = s.forecast(0), s.forecast(1)
        pairs: list[Pair] = []
        for j in range(100):
            if j < 8:
                a = j % 2
                b = a ^ int(rng.randrange(2) < intermittent)
            else:
                a = int(rng.randrange(5) != 0)
                b = a ^ int(rng.randrange(19) == 0)
            pairs.append((a, b))
        pairs[-1] = (None, pairs[-1][1])
        pairs[-2] = (pairs[-2][0], None)
        for side, (shift, den, action) in enumerate(plans):
            sign = 1 - 2 * side
            assert len(shift) == 100 and sum(shift) == 0 and den > 0
            assert 0 < action <= 64 - s.rule.config.floor
            slope = Fraction(sign * action * 100, 64 * (100 - 2 * sign))
            for off, (x, y) in zip(shift, pairs, strict=True):
                intercept = 1 + slope * (Fraction(2, 100) - Fraction(off, den))
                assert intercept - abs(slope) >= support
                worst = min(
                    intercept + slope * (v - u)
                    for u in (0, 1)
                    for v in (0, 1)
                    if x in (None, u) and y in (None, v)
                )
                capital[side] *= worst
        s.step_pairs(pairs)
        assert s.wealths() == tuple(capital)
        if s.held or s.verdict != Verdict.INCONCLUSIVE:
            break
    assert s.held or s.verdict != Verdict.INCONCLUSIVE
    assert s.forecast(0)[2] == s.forecast(1)[2] == 0
    with pytest.raises(ValueError):
        s.step_pairs([(0, 0)] * 100)


def test_validation_and_zero_bias_on_invalid_input(monkeypatch: pytest.MonkeyPatch) -> None:
    for design in ((200, 2), (100, 3), (50, 2)):
        with pytest.raises(ValueError):
            method.state(*design)
    s = method.state(100, 2)
    with pytest.raises(ValueError):
        s.step_pairs([(1, 0)] * 99 + [(3, 1)])
    assert s.round == 0 and not any(s.control)
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    with pytest.raises(ValueError):
        method.Controller(floor=0)
    with pytest.raises(ValueError):
        method.Controller(cap=63)
    method.policy.cache_clear()
    monkeypatch.setattr(method, "EXPECTED", "f" * 64)
    with pytest.raises(ValueError, match="configuration"):
        method.policy(100, 2)


def test_readonly_fast_path_and_terminal_suffix() -> None:
    np: Any = pytest.importorskip("numpy")
    d = Design("unit", 100, 2)
    rng = np.random.default_rng(40129)
    a = rng.random((72, 20, 100)) < 0.8
    b = a ^ (rng.random(a.shape) < 0.054)
    a[:, :, [0, 1, 2, 3]] = True
    a[:, :, [4, 5, 6, 7]] = False
    for i, rate in enumerate((0, 0.5, 0.75, 0.95, 1, 0.25)):
        block = slice(12 * i, 12 * (i + 1))
        b[block, :, :8] = a[block, :, :8] ^ (rng.random((12, 20, 8)) < rate)
    a[0] = b[1] = False
    a[1] = b[0] = True
    a.flags.writeable = b.flags.writeable = False
    result, count = method.score(d, a, b, checks=len(a))
    assert count == len(a) and tuple(result.verdict[:2]) == (1, -1)
    assert np.all((result.launches >= 3) & (result.launches <= 41) & (result.launches % 2 == 1))
    # Replacing all unused outcomes must leave both crossing and futility alone.
    tail = np.arange(20)[None, :, None] >= ((result.launches - 1) // 2)[:, None, None]
    again, _ = method.score(d, a ^ tail, b ^ tail, checks=1)
    assert np.array_equal(again.verdict, result.verdict)
    assert np.array_equal(again.launches, result.launches)
    with pytest.raises(ValueError):
        method.score(d, a, b, checks=-1)
    with pytest.raises(ValueError):
        method.score(d, a.astype(int), b)
