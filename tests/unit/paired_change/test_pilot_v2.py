"""Review gates, equal-concurrency waves and strict offline request audit."""

from collections import Counter
from pathlib import Path

import pytest

from bench import paired_pilot as pilot
from bench import paired_pilot_audit as audit
from bench import paired_rehearsal
from bench import paired_reservations as book
from tests.unit.paired_change.test_pilot import NOW, digest, evidence

SCHEDULE = "1eb11d5eb4cff096d7cff1e23bed51b1a6d46c56bbaa4412479bcdf785711302"
CLOCK = audit.Clock(washout_ms=1000, max_skew_ms=100, timeout_ms=2000)


def test_both_designs_use_exactly_eight_lanes() -> None:
    calls = tuple(pilot.schedule(500_000, 548, balanced=True))
    assert pilot.schedule_digest(500_000, 548, True) == SCHEDULE
    assert len(calls) == 32804
    assert all(c.task.startswith("paired-pilot-v2-") for c in calls)
    assert len({c.task for c in calls}) == 204
    assert not any(c.task == pilot.public_item(i)[0] for i, c in enumerate(calls[:4]))
    waves = Counter((c.design, c.round, c.wave) for c in calls)
    assert len(waves) == 4104 and Counter(waves.values()) == {1: 4, 8: 4100}
    for first in range(4, len(calls), 8):
        row = calls[first : first + 8]
        assert len({(c.design, c.round, c.wave) for c in row}) == 1
        if row[0].design == "paired":
            assert len({c.private_coin_index for c in row}) == 4
            assert len({c.task for c in row}) == 4
            assert [c.slot for c in row] == [0, 1] * 4
        else:
            assert len({c.private_coin_index for c in row}) == 1
            assert len({c.task for c in row}) == 8
            assert len({c.slot for c in row}) == 1
    order = [pilot.first_design(i, balanced=True) for i in range(1, 41)]
    assert Counter(order) == {"paired": 20, "blocked": 20}
    assert all(order[i] != order[i + 1] for i in range(0, 40, 2))
    assert len(set(order[::2])) == 2


def test_price_and_clock_review_must_match_schedule(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pilot, "require_posix", lambda: None)
    old = evidence()
    review = pilot.BalancedEvidence(
        **old.model_dump(),
        **CLOCK.model_dump(),
        schedule_sha256=SCHEDULE,
        independent_capacity_verified=True,
        single_attempt_verified=True,
        clock_and_capacity_review_sha256=digest("clock"),
        collector_review_sha256=digest("collector"),
    )
    assert pilot.blockers(old, NOW, balanced=True)
    assert pilot.blockers(review, NOW)
    assert not pilot.blockers(review, NOW, balanced=True)
    for change in (
        {"schedule_sha256": digest("v1")},
        {"aa_max_microusd": 547},
        {"clock_and_capacity_review_sha256": "0" * 64},
        {"collector_review_sha256": "0" * 64},
        {"single_attempt_verified": False},
        {"independent_capacity_verified": False},
        {"prior_id_hashes": (digest(pilot.public_item(100, balanced=True)[0]),)},
    ):
        assert pilot.blockers(review.model_copy(update=change), NOW, balanced=True)
    report = pilot.preview(None, NOW, balanced=True)
    assert report["waves"] == 4104 and report["schedule_sha256"] == SCHEDULE
    assert report["ready_for_external_review"] is False


def test_versioned_offline_grades() -> None:
    result = paired_rehearsal.run(balanced=True)
    assert result["task_runs"] == result["raw_correct"] == 32804
    assert result["spent_microusd"] == 0
    assert result["receipt_sha256"] == (
        "7d395282f0430db5471b5aaa2fbcb59d671d948788b8e03332307934fa84e1e5"
    )
    assert result["mean_abs_pp"] == {"paired": 3.15, "blocked": 38.6625}
    assert result["mean_paired_shift_pp"] == pytest.approx(0.15)


@pytest.mark.parametrize(
    "fault",
    [
        "late",
        "early",
        "late_bill",
        "washout",
        "duplicate",
        "retry",
        "unknown",
        "charge",
        "missing",
        "incomplete",
        "reservation",
        "index",
    ],
)
def test_invalid_wave_holds_all_eight_reservations(tmp_path: Path, fault: str) -> None:
    path = tmp_path / "test.sqlite"
    book.initialize(path, balanced=True)
    with book.ledger(path) as db:
        control = audit.Audit(db, CLOCK, digest=SCHEDULE)
        for _ in range(4):
            control.settle(audit.dry_wave(control))
        wave = audit.dry_wave(control)
        first, second, *rest = wave.stamps
        if fault == "late":
            first = first.model_copy(update={"dispatch_ns": wave.target_ns + 101 * audit.NS})
        elif fault == "early":
            first = first.model_copy(update={"evaluator_ns": wave.target_ns - 1})
        elif fault == "late_bill":
            first = first.model_copy(update={"completed_ns": wave.target_ns + 2100 * audit.NS})
        elif fault == "washout":
            control.ended_ns += 1
        elif fault == "duplicate":
            first = first.model_copy(update={"request_sha256": second.request_sha256})
        elif fault == "retry":
            first = first.model_copy(update={"attempts": 2})
        elif fault == "unknown":
            first = first.model_copy(update={"call_id": digest("unknown")})
        elif fault == "charge":
            first = first.model_copy(update={"cost_microusd": 549})
        elif fault == "missing":
            rest.pop()
        elif fault == "incomplete":
            first = first.model_copy(update={"complete": False})
        elif fault == "reservation":
            wave = wave.model_copy(update={"reserved_ns": wave.released_ns + 1})
        else:
            wave = wave.model_copy(update={"index": wave.index - 1})
        with pytest.raises(ValueError):
            control.settle(wave.model_copy(update={"stamps": (first, second, *rest)}))
    with book.ledger(path) as db:
        state = book.status(db)
        assert state["state"] == "STOPPED" and state["held_microusd"] == 8 * 548
        with pytest.raises(ValueError):
            book.reserve(db, 5)


def test_v2_cannot_resume_or_downgrade(tmp_path: Path) -> None:
    path = tmp_path / "test.sqlite"
    book.initialize(path, balanced=True)
    with book.ledger(path) as db:
        with pytest.raises(ValueError):
            audit.Audit(db, CLOCK, digest=digest("invalid"))
        control = audit.Audit(db, CLOCK, digest=SCHEDULE)
        control.reserve()
        with pytest.raises(ValueError):
            control.reserve()
        with pytest.raises(ValueError):
            audit.Audit(db, CLOCK, digest=SCHEDULE)
        db.execute("PRAGMA user_version=0")
        with pytest.raises(ValueError):
            book.status(db)
