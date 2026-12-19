"""Independent support, non-anticipation, and complete-label parity checks."""

from __future__ import annotations

from fractions import Fraction as F
from random import Random
from typing import Any

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import next_predict as pred
from bench.sparse_arrays import Design

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_fixed_forecasts_against_selective_missingness(n: int, m: int) -> None:
    s = pred.state(n, m)
    floor = F(s.rule.config.floor, 64)
    rng = Random(91 + n * m)
    capital = [F(1), F(1)] if n == 100 else [F(5, 9), F(4, 5)]
    shifted = 0
    for t in range(20):
        # Cache forecasts *before* even the first current control label exists.
        planned = s.forecast(0), s.forecast(1)
        pairs: list[Pair] = []
        for j in range(n):
            if j < n * m // 25:
                x = j % 2
                y = x ^ int(rng.randrange(4) > 0)
            else:
                x = int((j + t) % 7 < 5)
                y = x ^ int(rng.randrange(14) == 0)
            pairs.append((x, y))
        pairs[-1] = (None, pairs[-1][1])
        pairs[-2] = (pairs[-2][0], None)
        for side, (shifts, den, stake) in enumerate(planned):
            assert sum(shifts) == 0 and len(shifts) == n and den > 0
            shifted += int(any(shifts))
            sign = 1 - 2 * side
            rate = F(sign * stake * 100, 64 * (100 - sign * m))
            for (old, new), h in zip(pairs, shifts, strict=True):
                offset = F(m, 100) - F(h, den)
                assert 1 + rate * (offset - sign) >= floor > 0
                worst = min(
                    1 + rate * (offset + b - a)
                    for a in (0, 1)
                    for b in (0, 1)
                    if old in (None, a) and new in (None, b)
                )
                capital[side] *= worst
        v = s.step_pairs(pairs)
        assert s.wealths() == tuple(capital)
        assert s.round == t + 1
        if v != Verdict.INCONCLUSIVE or s.held:
            break
    assert shifted and (s.held or s.verdict != Verdict.INCONCLUSIVE)
    assert s.forecast(0)[2] == 0 and s.forecast(1)[2] == 0
    with pytest.raises(ValueError):
        s.step_pairs([(0, 0)] * n)


def test_projection_and_candidate_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    for sign in (1, -1):
        scores = [pred.UNIT, -2 * pred.UNIT, 0, 0, 0]
        vec, den = pred.project(scores, 2, sign, 48, 8)
        assert sum(vec) == 0
        cap = F((100 - sign * 2) * (64 - 8 - 48), 100 * 48)
        assert max(F(sign * x, den) for x in vec) == cap
        assert not any(pred.project(scores, 2, sign, 56, 8)[0])
    with pytest.raises(ValueError):
        pred.project([1, 0], 3, 1, 60, 5)
    with pytest.raises(ValueError):
        pred.policy(50, 2)
    s = pred.state(100, 2)
    for row in ([(1, 1)] * 99, [(0, 0)] * 99 + [(2, 1)]):
        with pytest.raises(ValueError):
            s.step_pairs(row)
        assert s.round == 0 and not any(s.control)
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    pred.policy.cache_clear()
    monkeypatch.setattr(pred, "EXPECTED", "0" * 64)
    with pytest.raises(ValueError, match="configuration"):
        pred.policy(100, 2)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_complete_path_parity(n: int, m: int) -> None:
    np: Any = pytest.importorskip("numpy")
    d = Design("test", n, m)
    size = 48
    rng = np.random.default_rng(n + m)
    old = rng.random((size, 20, n)) < 0.8
    new = old ^ (rng.random(old.shape) < 0.055)
    k = n * m // 50
    old[:, :, :k] = True
    old[:, :, k : 2 * k] = False
    for i, p in enumerate((0.0, 0.50, 0.75, 1.0)):
        region = slice(i * 12, i * 12 + 12)
        new[region, :, : 2 * k] = old[region, :, : 2 * k] ^ (rng.random((12, 20, 2 * k)) < p)
    old[0] = False
    new[0] = True
    old[1] = True
    new[1] = False
    old.flags.writeable = new.flags.writeable = False
    result, count = pred.score(d, old, new, checks=size)
    assert count == size
    assert tuple(result.verdict[:2]) == (1, -1)
    assert np.all((result.launches >= 3) & (result.launches <= 41) & (result.launches % 2 == 1))
    with pytest.raises(ValueError):
        pred.score(d, old.astype(int), new)
    with pytest.raises(ValueError):
        pred.score(d, old, new, checks=-1)
