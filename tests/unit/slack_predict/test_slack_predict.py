"""Exact offline prefix, support and fast-path checks for the slack challenger."""

from fractions import Fraction
from random import Random
from typing import Any

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from arci.sparse import INITIAL
from bench import slack_predict as method
from bench.sparse_arrays import Design

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_bets_use_only_completed_pairs(n: int, m: int) -> None:
    st = method.state(n, m)
    assert st.rule.digest == st.policy.digest == method.policy(n, m).digest
    assert len(st.rule.digest) == 64
    floor = Fraction(st.rule.config.floor, 64)
    assert floor >= Fraction(1, 64)
    wealth = [Fraction(x, y) for x, y in INITIAL[n]]
    rng = Random(n * 100 + m)
    for t in range(20):
        assert st.round == t
        before = st.forecast(0), st.forecast(1)
        pairs: list[Pair] = []
        for j in range(n):
            if j < 4 * n * m // 100:
                x = j % 2
                y = x ^ int(rng.random() < 0.82)
            else:
                x = int(rng.random() < 0.72)
                y = x ^ int(rng.random() < 0.043)
            pairs.append((x, y))
        pairs[-1] = (None, 1)
        pairs[-2] = (1, None)
        for side, (vec, den, stake) in enumerate(before):
            assert sum(vec) == 0 and len(vec) == n and den > 0
            s = 1 - 2 * side
            assert 0 < stake <= 64 - st.rule.config.floor
            rate = Fraction(100 * s * stake, 64 * (100 - s * m))
            for off, (old, new) in zip(vec, pairs, strict=True):
                intercept = 1 + rate * (Fraction(m, 100) - Fraction(off, den))
                assert intercept - abs(rate) >= floor
                upper = (new if new is not None else 1) - (old or 0)
                lower = (new or 0) - (old if old is not None else 1)
                wealth[side] *= intercept + rate * (upper if side else lower)
        st.step_pairs(pairs)
        assert st.wealths() == tuple(wealth)
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            break
    assert st.held or st.verdict != Verdict.INCONCLUSIVE
    assert 1 + 2 * st.round <= 41
    with pytest.raises(ValueError, match="stopped"):
        st.step_pairs([(1, 1)] * n)


def test_validation_and_registration(monkeypatch: pytest.MonkeyPatch) -> None:
    for n, m in ((20, 2), (100, 4), (200, True)):
        with pytest.raises(ValueError, match="design"):
            method.policy(n, m)
    with pytest.raises(ValueError, match="support"):
        method.Controller(10, 15, 11, 125, floor=0)
    s = method.state(100, 2)
    first = s.forecast(0)
    with pytest.raises(ValueError):
        s.step_pairs([(1, 1)] * 99 + [(2, 1)])
    assert s.round == 0 and not any(s.control) and s.forecast(0) == first
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    method.policy.cache_clear()
    monkeypatch.setattr(method, "EXPECTED", "a" * 64)
    with pytest.raises(ValueError, match="lock"):
        method.policy(100, 2)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_registered_fast_path(n: int, m: int) -> None:
    np: Any = pytest.importorskip("numpy")
    d = Design("audit", n, m)
    rng = np.random.default_rng(88302 + n * 10 + m)
    a = rng.random((40, 20, n)) < 0.77
    b = a ^ (rng.random(a.shape) < 0.049)
    k = 4 * m * n // 100
    a[:, :, :k] = np.arange(k) % 2 == 0
    for i, p in enumerate((0, 0.50, 0.75, 0.95, 1)):
        sel = slice(8 * i, 8 * (i + 1))
        b[sel, :, :k] = a[sel, :, :k] ^ (rng.random((8, 20, k)) < p)
    b &= rng.random(b.shape) >= m / 120
    a[0] = b[1] = False
    a[1] = b[0] = True
    a.flags.writeable = b.flags.writeable = False
    r, checks = method.score(d, a, b, checks=len(a))
    assert checks == len(a) and tuple(r.verdict[:2]) == (1, -1)
    assert np.all((r.launches >= 3) & (r.launches <= 41) & (r.launches % 2 == 1))
    unused = np.arange(20)[None, :, None] >= ((r.launches - 1) // 2)[:, None, None]
    alt, _ = method.score(d, a ^ unused, b ^ unused)
    assert np.array_equal(alt.launches, r.launches)
    assert np.array_equal(alt.verdict, r.verdict)
    with pytest.raises(ValueError):
        method.score(d, a, b, checks=-1)
    with pytest.raises(ValueError):
        method.score(d, a, b.astype(np.int8))


def test_pre_round_summaries_ignore_present_labels() -> None:
    np: Any = pytest.importorskip("numpy")
    from bench import slack_predict_paths as paths

    d = Design("prefix", 100, 2)
    rng = np.random.default_rng(3081)
    old = rng.random((8, 20, 100)) < 0.8
    new = old ^ (rng.random(old.shape) < 0.066)
    original, frames = paths.prepare(d, old, new)
    for t in (0, 1, 2, 3, 7, 10, 17, 19):
        override = np.arange(20)[None, :, None] >= t
        altered, other = paths.prepare(d, old ^ override, np.where(override, old, new))
        # Scores and stake selectors use summary rows 8-10 and 12-15.
        for i in (2, 3, 8, 9, 10, 12, 13, 14, 15):
            assert np.array_equal(original[t, i], altered[t, i])
        assert np.array_equal(frames[t].col, other[t].col)
        assert np.array_equal(frames[t].row, other[t].row)
        assert np.array_equal(
            paths.groups(100, 2, t, original[t]), paths.groups(100, 2, t, altered[t])
        )
