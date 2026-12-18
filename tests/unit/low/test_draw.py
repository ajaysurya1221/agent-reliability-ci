"""Synthetic fixtures for the header, deadline table and concentration generator."""

from __future__ import annotations

import sys
from hashlib import sha256
from itertools import product
from types import SimpleNamespace
from typing import Any

import pytest

from bench import apex_oof, ledger_draw, low_draw, low_k10, low_policy
from bench.ledger_policy import ERROR, selected
from bench.low_stats import DIAGNOSTICS
from bench.sparse_arrays import Design

SEED = sha256(b"low-disagreement/1/fixtures/row-layout").hexdigest()
NAMES = ("first", "second")
SPEC = dict(family="loss_curve", population="D", n=100, m=2, quarters=4, target=None)


def test_concentrated_rates() -> None:
    for pop, n, m in product("BD", (100, 200), (2, 3)):
        k = n * m // 100
        old, new = low_draw.concentrated_rates(Design("oof-" + pop, n, m))
        assert sum(old) - sum(new) == k * 10_000
        assert new[:k] == (0,) * k
        assert old[k] - new[k] == (0 if pop == "B" else 31 * k)
        assert old[k + 1 :] == new[k + 1 :]
        assert all(0 <= p <= q <= 10_000 for p, q in zip(new, old, strict=True))
    with pytest.raises(ValueError, match="population"):
        low_draw.concentrated_rates(Design("A", 100, 2))


def test_reject_bad_inputs() -> None:
    with pytest.raises(ValueError, match="seed"):
        low_draw.generate(SPEC, SEED.upper(), 1, NAMES)
    with pytest.raises(ValueError, match="count"):
        low_draw.generate(SPEC, SEED, True, NAMES)
    with pytest.raises(ValueError, match="unique"):
        low_draw.generate(SPEC, SEED, 1, ("k", "k"))
    with pytest.raises(ValueError, match="overrides"):
        low_draw.generate(dict(SPEC, selected="other"), SEED, 1, NAMES)


@pytest.mark.parametrize("family", ["loss_curve", "concentrated_boundary", "shared", "missing"])
def test_paired_layout(monkeypatch: pytest.MonkeyPatch, family: str) -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    spec = dict(SPEC, family=family)
    if family in ("missing", "shared"):
        spec.update(population="B", quarters=2, target=1)
    offsets: list[int] = []
    diagnostic: list[Any] = []

    def table(n: int) -> Any:
        return np.tile(np.arange(24, dtype=np.uint8) + 5, (n, 1))

    def complete(
        d: Design, old: Any, new: Any, launches: Any, code: Any, names: tuple[str, ...], audit: int
    ) -> Any:
        assert names == NAMES
        assert all(not x.flags.writeable for x in (old, new, launches, code))
        offsets.append(audit)
        if family == "concentrated_boundary":
            assert not new[:, :, :2].any()
            expected = low_k10.raw_only(d, old, new)
            diagnostic.append(np.repeat((expected + 1)[:, None], 7, axis=1))
        if family == "loss_curve":
            legs = low_k10.score_all(spec, old, new)
            diagnostic.append(np.column_stack([legs[k] + 1 for k in ("K10", *DIAGNOSTICS)]))
        return table(len(old))

    def missing(d: Design, old: Any, new: Any, x: Any, y: Any, names: tuple[str, ...]) -> Any:
        assert names == NAMES
        assert all(not arr.flags.writeable for arr in (old, new, x, y))
        out = np.empty((len(old), 26), dtype=np.uint8)
        out[:, 2:] = table(len(old))
        for i in range(len(old)):
            verdict, cost, error = apex_oof.walk(selected(d), d, old[i], new[i], x[i], y[i])
            out[i, :2] = cost, ERROR if error else verdict + 1
        return out

    fake = SimpleNamespace(complete=complete, missing=missing)
    monkeypatch.setitem(sys.modules, "bench.low_paths", fake)
    monkeypatch.setattr(low_draw, "BATCH", 2)
    monkeypatch.setattr(ledger_draw, "BATCH", 2)
    tape = low_draw.generate(spec, SEED, 3, NAMES)
    rows = np.frombuffer(tape, np.uint8).reshape(3, 33)
    assert np.array_equal(rows[:, 9:], table(3))
    assert offsets == (
        [] if family == "missing" else [(int(SEED[:8], 16) + i) % 12 for i in range(2)]
    )
    if diagnostic:
        assert np.array_equal(rows[:, 2:9], np.vstack(diagnostic))
    else:
        assert (rows[:, 2:9] == rows[:, 2:3]).all()
    if family != "concentrated_boundary":
        previous = np.frombuffer(ledger_draw.generate(spec, SEED, 3), np.uint8).reshape(3, 5)
        assert np.array_equal(rows[:, :3], previous[:, (0, 1, 4)])
    if family == "concentrated_boundary":
        with pytest.raises(ValueError, match="boundary"):
            low_draw.generate(dict(spec, quarters=3), SEED, 1, NAMES)


@pytest.mark.parametrize("family", ["loss_curve", "missing"])
def test_deadline_table_matches_exact_replay(family: str) -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    names = ("terminal", "prior")
    pop = "D" if family == "loss_curve" else "B"
    spec = dict(SPEC, family=family, n=200, population=pop, quarters=2, target=1)
    d = Design("oof-" + pop, 200, 2)
    seed = sha256(f"low-disagreement/1/fixtures/exact/{family}".encode()).hexdigest()
    tape = low_draw.generate(spec, seed, 2, names)
    packed = np.frombuffer(tape, np.uint8).reshape(2, 33)
    rng = np.random.Generator(np.random.PCG64(int(seed, 16)))
    old, new, x, y = apex_oof.draw(spec, rng, 2)
    for i in range(2):
        rows = [
            [
                (
                    None if x is not None and x[i, t, j] else int(old[i, t, j]),
                    None if y is not None and y[i, t, j] else int(new[i, t, j]),
                )
                for j in range(d.tasks)
            ]
            for t in range(20)
        ]
        for a, name in enumerate(names):
            for k in (9, 13, 20):
                expected = low_policy.run(d, rows, low_policy.RULES[name], k)
                assert packed[i, 12 * a + k] == expected
        if family == "missing":
            assert x is not None and y is not None
            verdict, cost, error = apex_oof.walk(selected(d), d, old[i], new[i], x[i], y[i])
            assert packed[i, :2].tolist() == [cost, ERROR if error else verdict + 1]
