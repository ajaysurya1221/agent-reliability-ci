"""Numerical validator checks, skipped by installations without NumPy."""

from __future__ import annotations

import pytest

from bench.edge_stop_paths import decisions
from bench.slack_stop import policy
from bench.slack_stop_paths import full, score_with
from bench.slack_stop_state import build
from bench.slack_stop_verify import DESIGNS, special
from bench.sparse_arrays import Design


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_active_batch_replay_and_launch_reserve(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    p = policy(n, m)
    a, b = special(n, m)
    rng = np.random.Generator(np.random.PCG64(623191 + n + m))
    x = rng.random((67, 20, n)) < 0.77
    y = x ^ (rng.random(x.shape) < 0.043)
    left = np.concatenate((a, x))
    right = np.concatenate((b, y))
    left.setflags(write=False)
    right.setflags(write=False)
    d = Design("unused", n, m)
    path = full(d, left, right, p.config)
    expected = decisions(path, np.asarray(p.cuts, np.int16), np.asarray(p.effects, np.int16))
    answer, audits = score_with(d, left, right, p, checks=len(left))
    assert audits == len(left)
    assert np.array_equal(answer.verdict, expected.verdict)
    assert np.array_equal(answer.launches, expected.launches)
    assert tuple(answer.verdict[:2]) == (1, -1)
    assert not left.flags.writeable and not right.flags.writeable
    debit = tuple(v - 32 if j < 100 else v for j, v in enumerate(p.effects))
    quicker, _ = score_with(d, left, right, build(n, m, p.config, p.cuts, debit), checks=2)
    assert (quicker.launches <= answer.launches).all()
    assert ((quicker.verdict == 0) | (quicker.verdict == answer.verdict)).all()
    with pytest.raises(ValueError, match="replay count"):
        score_with(d, left, right, p, checks=-1)
    with pytest.raises(ValueError, match="Boolean"):
        score_with(d, left.astype(np.int8), right, p)
    with pytest.raises(ValueError, match="Boolean"):
        score_with(d, left[:, :-1], right[:, :-1], p)
