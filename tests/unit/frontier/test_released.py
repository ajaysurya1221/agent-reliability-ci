"""Deadline-by-deadline checks against the released pair-mode state machine."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from typing import Any

import pytest

from arci.change_rule import Design, FactorGrid, RoundState
from arci.schema import Verdict
from arci.suite_stats import default_max_errored_pairs
from bench.frontier import released
from bench.ledger_policy import BLOCK, CODES, ERROR, INC, PASS

np: Any = pytest.importorskip("numpy")


def reference(n: int, m: int, old: Any, new: Any, masks: Any, matched: bool) -> list[int]:
    state = RoundState(Design(n, Fraction(m, 100), "none"))
    if matched and n == 200:
        state.p.grid = replace(state.p.grid, threshold=72)
        state.b.grid = replace(state.b.grid, threshold=50)
    out: list[int] = []
    for i in range(20):
        good = np.ones(n, dtype=bool) if masks is None else ~(masks[0][i] | masks[1][i])
        verdict = state.advance(
            int((good & old[i] & ~new[i]).sum()),
            int((good & ~old[i] & new[i]).sum()),
            int((good & new[i]).sum()),
            int((~good).sum()),
            {},
            default_max_errored_pairs(n, 20),
        )
        code = 5 * (i + 1) + CODES[verdict]
        if verdict != Verdict.INCONCLUSIVE:
            return out + [code] * (12 - len(out))
        if i >= 8:
            out.append(code)
    return out


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_released_v2_matches_exact_state(n: int, m: int) -> None:
    rng = np.random.default_rng([4289, n, m])
    shape = (20, 20, n)
    old = rng.random(shape) < 0.87
    new = old ^ (rng.random(shape) < np.linspace(0, 0.08, len(old))[:, None, None])
    missing = (rng.random(shape) < 0.004, rng.random(shape) < 0.006)
    for matched in (False, True):
        for masks in (None, missing):
            packed = released.pack(n, m, old, new, masks, matched=matched)
            assert packed.shape == (len(old), 12) and packed.dtype == np.uint8
            for j in range(len(old)):
                lost = None if masks is None else (masks[0][j], masks[1][j])
                assert packed[j].tolist() == reference(n, m, old[j], new[j], lost, matched)


def test_errors_count_pairs_and_precede_crossings() -> None:
    old = np.zeros((4, 20, 100), dtype=bool)
    old[2:] = True
    mask = np.zeros_like(old)
    mask[:, 0, :20] = True
    mask[1::2, 0, 20] = True
    result = released.pack(100, 2, old, ~old, (mask, mask))
    assert result[:, 0].tolist() == [5 + PASS, 5 + ERROR, 5 + BLOCK, 5 + ERROR]
    assert (result == result[:, :1]).all()


def test_deadline_preserves_last_decision_and_ignores_suffix() -> None:
    old = np.zeros((3, 20, 100), dtype=bool)
    old[:, :, :2] = True
    new = np.zeros_like(old)
    new[0, 8] = True
    new[1, 9] = True
    result = released.pack(100, 2, old, new)
    assert result[0].tolist() == [45 + PASS] * 12
    assert result[1].tolist() == [45 + INC] + [50 + PASS] * 11
    assert result[2].tolist() == [t * 5 + INC for t in range(9, 21)]


def test_uncertain_rounded_mixture_falls_back_to_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[tuple[tuple[int, int], ...]] = []
    real = released.multiplier

    def observe(grid: FactorGrid, counts: tuple[tuple[int, int], ...]) -> tuple[int, int, int]:
        called.append(counts)
        return real(grid, counts)

    # This 15th-round mixture lies between the integer fast-path endpoints.
    old = np.zeros((1, 20, 200), dtype=bool)
    new = np.zeros_like(old)
    for i in range(15):
        losses = 196 * (i + 1) // 15 - 196 * i // 15
        gains = 172 * (i + 1) // 15 - 172 * i // 15
        old[0, i, :losses] = True
        new[0, i, 100 : 100 + gains] = True
    monkeypatch.setattr(released, "multiplier", observe)
    result = released.pack(200, 3, old, new)
    assert ((-1, 196), (0, 2632), (1, 172)) in called
    assert result[0].tolist() == reference(200, 3, old[0], new[0], None, False)


def test_reject_invalid_inputs() -> None:
    old = np.zeros((1, 20, 100), dtype=bool)
    for malformed in (old[:, :19], old[:, :, :99], old.astype(int), old[:0]):
        with pytest.raises(ValueError):
            released.pack(100, 2, old, malformed)
        with pytest.raises(ValueError):
            released.pack(100, 2, old, old, (old, malformed))
    with pytest.raises(ValueError):
        released.pack(100, 4, old, old)
