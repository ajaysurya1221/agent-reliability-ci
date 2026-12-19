"""Exact offline stake checks, including unknown-arm completions."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from math import prod
from random import Random
from typing import Any

import pytest

from arci import centered, sparse
from arci.schema import Verdict
from bench import night_shrink as method
from bench.night_shrink_paths import exact
from bench.sparse_arrays import Design


@pytest.mark.parametrize(("n", "m"), tuple(centered.DESIGNS))
def test_floors_and_conservative_paths(n: int, m: int) -> None:
    s = method.state(n, m)
    expected = [Fraction(*x) for x in sparse.INITIAL[n]]
    for t in range(20):
        pairs: list[centered.Pair] = [(int(j < m * n // 100), 0) for j in range(n)]
        pairs[-1] = (None, t % 2)
        pairs[-2] = (t % 2, None)
        pairs[-3] = (t % 2, (t + 1) % 2)
        pairs[-4] = (0, int(t % 4 == 0))
        for i, sign in enumerate((1, -1)):
            raw, den, a = s.forecast(i)
            assert s.forecast(i) == (raw, den, a)
            assert sum(raw) == 0 and len(raw) == n
            assert 1 <= a <= 32 and den > 0
            q = Fraction(sign * a * 100, 64 * (100 - sign * m))
            factors = []
            for (old, new), num in zip(pairs, raw, strict=True):
                offset = Fraction(m, 100) - Fraction(num, den)
                assert 1 + q * (offset - sign) >= Fraction(1, 2)
                factors.append(
                    min(
                        1 + q * (offset + b - a0)
                        for a0 in (0, 1)
                        for b in (0, 1)
                        if (old is None or old == a0) and (new is None or new == b)
                    )
                )
            expected[i] *= prod(factors)
        outcome = s.step_pairs(pairs)
        assert s.wealths() == tuple(expected)
        if s.held or outcome != Verdict.INCONCLUSIVE:
            break
    assert 1 <= s.round <= 20
    assert s.held or s.verdict != Verdict.INCONCLUSIVE
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs([(0, 0)] * n)


def test_digest_and_invalid_campaign() -> None:
    s = method.state(100, 2)
    c = method.policy(100, 2).config
    assert method.candidate(100, 2, replace(c, odds=c.odds + 1)).digest != s.policy.digest
    with pytest.raises(ValueError):
        method.candidate(100, 2, replace(c, ceiling=33))
    with pytest.raises(ValueError):
        method.state(20, 2)
    with pytest.raises(ValueError):
        s.forecast(2)
    before = s.forecast(0), s.forecast(1), s.wealths()
    for bad in ([(0, 1)] * 99, [(0, 1)] * 99 + [(2, 0)], [(0, 1)] * 99 + [(True, 1)]):
        with pytest.raises(ValueError):
            s.step_pairs(bad)
        assert (s.forecast(0), s.forecast(1), s.wealths()) == before
        assert s.round == 0 and sum(s.original) == 0
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR


def test_working_model_quantization_and_predictability() -> None:
    # k=t=1, old arm 0. Likelihood 1/8 under the common-rate null.
    q = method.weights(8, 50)
    assert q[1][1] == round(64 * (50 + Fraction(50, 2)) / (50 + Fraction(100, 3) + 100))
    assert q[2][2] > q[1][1]
    assert q[1][0] == 0 and q[7][0] == 0
    s = method.state(100, 2)
    t = method.state(100, 2)
    rng = Random(51045)
    for _ in range(2):
        row: list[centered.Pair] = [(1, 0), (1, 0), (1, 0), (0, 1)]
        row.extend((v, v) for v in rng.choices((0, 1), k=96))
        s.step_pairs(row)
        t.step_pairs(row)
    plans = s.forecast(0), s.forecast(1)
    assert plans == (t.forecast(0), t.forecast(1))
    t.step_pairs([(1, 0)] * 100)
    assert plans == (s.forecast(0), s.forecast(1))


@pytest.mark.parametrize(("n", "m"), tuple(centered.DESIGNS))
def test_read_only_vector_parity(n: int, m: int) -> None:
    np: Any = pytest.importorskip("numpy")
    d = Design("audit", n, m)
    rng = np.random.default_rng(n * 100 + m)
    size = 48
    a = rng.random((size, 20, n)) < 0.75
    b = a ^ (rng.random(a.shape) < 0.042)
    k = m * n // 50
    a[:, :, :k] = True
    a[:, :, k : 2 * k] = False
    for group, p in enumerate((0.0, 0.5, 0.75, 1.0)):
        rows = slice(group * 12, group * 12 + 12)
        b[rows, :, : 2 * k] = a[rows, :, : 2 * k] ^ (rng.random((12, 20, 2 * k)) < p)
    # Baseline drift and a sharply asymmetric alternative.
    a[0] = False
    a[0, 2:4] = True
    a[0, :4, : k // 2] = True
    b[0] = a[0]
    b[0, :4, : k // 2] = False
    b[0, 4:] = True
    a[1] = True
    b[1] = False
    a.flags.writeable = b.flags.writeable = False
    result, checks = method.score(d, a, b, checks=size)
    assert checks == size
    c = method.policy(n, m).config
    for j in range(size):
        assert exact(d, a[j], b[j], c) == (result.verdict[j], result.launches[j])
    with pytest.raises(ValueError):
        method.score(d, a[:, :10], b[:, :10])
    with pytest.raises(ValueError):
        method.score(d, a.astype(int), b)
    with pytest.raises(ValueError):
        method.score(d, a, b, checks=-1)


@pytest.mark.parametrize(("n", "m"), tuple(centered.DESIGNS))
def test_heterogeneous_conditional_means(n: int, m: int) -> None:
    """At the shared boundary each null has arithmetic mean factor one.

    Other than the common directional expectation budget no distributional
    relationship with the posterior working model is assumed in this check.
    """
    st = method.state(n, m)
    k = n * m // 100
    for r in range(2):
        pairs: list[centered.Pair] = [(0, 0) for _ in range(n)]
        for i in range(2 * k):
            pairs[i] = (1, 0)
            pairs[n - 1 - i] = (0, 1)
        pairs[2 * k] = (r, 1 - r)
        st.step_pairs(pairs)
    for i, sign in enumerate((1, -1)):
        shifts, den, stake = st.forecast(i)
        assert any(shifts)
        rate = Fraction(sign * 100 * stake, 64 * (100 - sign * m))
        for marked in (0, n // 2, n - k):
            # k deterministic losses and fair +-1 on all other tasks.
            means = [
                1 + rate * (Fraction(m, 100) - int(marked <= j < marked + k) - Fraction(x, den))
                for j, x in enumerate(shifts)
            ]
            assert sum(means) == n
            assert 0 < prod(means) <= 1


def test_long_deterministic_campaign_and_veto() -> None:
    c = method.Config(dynamic=True, start=2, threshold=10000, first_p=1, first_b=1)
    s = method.State(100, 2, c)
    for _ in range(20):
        s.step_pairs([(1, 0)] * 2 + [(0, 0)] * 98)
    assert s.round == 20 and s.held and s.verdict == Verdict.INCONCLUSIVE
    assert s.forecast(0)[2] == 0
    with pytest.raises(ValueError):
        s.step_pairs([(0, 0)] * 100)
    drift = method.State(100, 2, c)
    for _ in range(2):
        drift.step_pairs([(0, 0)] * 100)
    for _ in range(2):
        drift.step_pairs([(1, 1)] * 100)
    assert drift.flags
    if not drift.held:
        drift.step_pairs([(0, 1)] * 100)
    assert drift.verdict == Verdict.INCONCLUSIVE and drift.held


def test_modified_nominee_fails_before_any_bet(monkeypatch: pytest.MonkeyPatch) -> None:
    p = method.policy(100, 2)
    monkeypatch.setitem(
        method.CHOICES, (100, 2), replace(p.config, threshold=p.config.threshold + 1)
    )
    with pytest.raises(ValueError, match="fingerprint"):
        method.state(100, 2)
