"""A familiar panel, a lucky seed or an easy average cannot clear confirmation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from bench.centered_confirmation import (
    COST_CELLS,
    METHODS,
    POWER_CELLS,
    REPS,
    TAILS,
    Anchor,
    Panel,
    Study,
    assess,
    lower,
    registration,
    run,
)
from bench.sparse_arrays import Design


def key(i: int) -> str:
    return sha256(str(i).encode()).hexdigest()


def panel(i: int) -> Panel:
    return Panel(
        agent=key(i),
        labels=key(i + 1),
        tasks=tuple(key(i + j) for j in range(10, 210)),
        rounds=tuple(key(i + j) for j in range(210, 242)),
    )


def test_external_pin_and_identity_checks(tmp_path: Path) -> None:
    a, b, c = panel(0), panel(300), panel(600)
    study = Study(custodian=key(-1), exclusions=(key(-2),), panels=(a, b, c))
    with pytest.raises(ValueError, match="reused"):
        Study(custodian=key(-1), exclusions=(key(-2),), panels=(a, b, a))
    with pytest.raises(ValueError, match="reused"):
        Study(custodian=key(-1), exclusions=(c.tasks[-1],), panels=(a, b, c))
    with pytest.raises(ValueError):
        Study(custodian="0" * 64, exclusions=(key(-2),), panels=(a, b, c))
    pin = registration(study)
    assert pin["registration"] == registration(study)["registration"]
    assert pin["protocol"]["counts"][1:] == [COST_CELLS, TAILS]
    assert POWER_CELLS == 120 and COST_CELLS == 484
    assert -0.005 <= lower(0, REPS) < 0
    time = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="follow"):
        Anchor(
            registration=pin["registration"],
            registered_at=time,
            seed=key(-3),
            seed_published=time,
            timestamp_receipt=key(-4),
        )
    stale = Anchor(
        registration=key(99),
        registered_at=time,
        seed=key(-3),
        seed_published=time + timedelta(seconds=1),
        timestamp_receipt=key(-4),
    )
    with pytest.raises(ValueError, match="external pin"):
        run(study, stale, tmp_path, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_no_compensation_across_cells_or_directions() -> None:
    d = Design("independent", 200, 2)
    results = {
        k: dict(
            launches=18 * REPS, min=3, max=41, correct=REPS // 2, PASS=0, BLOCK=0, wins=0, losses=0
        )
        for k in (*METHODS, "v21")
    }
    assert not assess(d, 1, results, REPS, True)["failed"]
    results["K10"]["correct"] += REPS // 100
    with pytest.raises(ValueError, match="unpaired"):
        assess(d, 1, results, REPS, True)
    results["K10"]["losses"] = REPS // 100
    assert assess(d, 1, results, REPS, True)["failed"] == ["K10"]
    results["v21"].update(launches=20 * REPS, PASS=REPS * 15 // 1000, BLOCK=REPS * 15 // 1000)
    assert assess(d, None, results, REPS, False)["failed"] == ["cost", "PASS"]
    results["v21"]["max"] = 43
    with pytest.raises(ValueError):
        assess(d, None, results, REPS, False)
