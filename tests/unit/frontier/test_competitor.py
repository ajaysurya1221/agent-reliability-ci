"""Counterfactual deadlines, integer log bounds and exact scalar parity."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import Decimal, localcontext
from typing import Any

import pytest

from bench.frontier import competitor as c
from bench.ledger_policy import BLOCK, ERROR, INC, PASS


def test_all_log_ticks_against_independent_decimal() -> None:
    with localcontext() as ctx:
        ctx.prec = 70
        for m in (2, 3):
            for sign in (1, -1):
                for k in range(1, 64):
                    for delta, tick in zip((-1, 0, 1), c.increments(m, sign, k), strict=True):
                        x = 1 + Decimal(k * sign * (100 * delta + m)) / (64 * (100 - sign * m))
                        scaled = x.ln() / Decimal(2).ln() * (1 << 32)
                        assert tick <= scaled < tick + 1
        for limit in (40, 50, 72):
            scaled = Decimal(limit).ln() / Decimal(2).ln() * (1 << 32)
            assert c.log_ticks(limit, 1) <= scaled < c.log_ticks(limit, 1) + 1


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_differential_against_exact_products(n: int, m: int) -> None:
    np: Any = pytest.importorskip("numpy")
    rng = np.random.default_rng([12944, n, m])
    shape = (6, 20, n)
    old = rng.random(shape) < 0.8
    new = old ^ (rng.random(shape) < np.linspace(0, 0.09, len(old))[:, None, None])
    lost = rng.random(shape) < 0.001, rng.random(shape) < 0.001
    for masks in (None, lost):
        packed = c.pack(n, m, old, new, masks)
        assert packed.shape == (6, 12) and packed.dtype == np.uint8
        for i in range(len(old)):
            rows = [
                [
                    (
                        None if masks and masks[0][i, t, r] else int(old[i, t, r]),
                        None if masks and masks[1][i, t, r] else int(new[i, t, r]),
                    )
                    for r in range(n)
                ]
                for t in range(20)
            ]
            assert packed[i].tolist() == [
                c.reference(n, m, cap, rows[:cap]) for cap in range(9, 21)
            ]


def test_real_edge_invokes_exact_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    np: Any = pytest.importorskip("numpy")
    # At cap 20 the BLOCK threshold is inside the log interval at t=15.
    losses = [13, 18, 18, 16, 14, 12, 3, 26, 7, 19, 20, 19, 11, 15, 77]
    gains = [12, 11, 16, 14, 9, 4, 3, 18, 1, 13, 14, 10, 2, 12, 20]
    old = np.zeros((1, 20, 200), bool)
    new = np.zeros_like(old)
    for t, (loss, gain) in enumerate(zip(losses, gains, strict=True)):
        old[0, t, :loss] = True
        new[0, t, 100 : 100 + gain] = True
    real = c.reference
    replayed: dict[int, int] = {}

    def observe(n: int, m: int, cap: int, rows: Iterable[Sequence[c.Pair]]) -> int:
        replayed[cap] = real(n, m, cap, rows)
        return replayed[cap]

    monkeypatch.setattr(c, "reference", observe)
    packed = c.pack(200, 3, old, new)
    assert replayed[20] == packed[0, -1]


def test_first_stop_masks_and_suffix_invariance() -> None:
    np: Any = pytest.importorskip("numpy")
    old = np.zeros((4, 20, 100), bool)
    old[1] = True
    old[3, :, :2] = True
    new = ~old
    new[3] = False
    mask = np.zeros_like(old)
    mask[2, 0, :50] = True
    got = c.pack(100, 2, old, new, (mask, np.zeros_like(mask)))
    assert (got[0] == 5 + PASS).all()
    assert (got[1] == 5 + BLOCK).all()
    assert (got[2] == 5 + ERROR).all()
    assert got[3].tolist() == [5 * cap + INC for cap in range(9, 21)]
    # Future outcomes cannot affect either an early decision or a capped verdict.
    new[:, 9:] = True
    old[:, 9:] = False
    changed = c.pack(100, 2, old, new, (mask, np.zeros_like(mask)))
    assert (got[:3] == changed[:3]).all()
    assert got[3, 0] == changed[3, 0] and changed[3, -1] == 50 + PASS


def test_reject_invalid_campaigns() -> None:
    with pytest.raises(ValueError):
        c.reference(200, 2, 8, [])
    with pytest.raises(ValueError):
        c.reference(100, 3, 9, [[(True, 0)] * 100])
    with pytest.raises(ValueError):
        c.reference(100, 3, 9, [[(1, 0)] * 99])
    np: Any = pytest.importorskip("numpy")
    old = np.zeros((1, 20, 200), bool)
    with pytest.raises(ValueError):
        c.pack(200, 2, old, old.astype(int))
    with pytest.raises(ValueError):
        c.pack(200, 2, old, old, (old[:, :19], old))
