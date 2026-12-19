"""v3 matched controls, commitment checks and authenticated receipt failures."""

from collections import Counter
from pathlib import Path

import pytest

from bench import paired_pilot as pilot
from bench import paired_pilot_audit as timing
from bench import paired_pilot_v3 as v3
from bench import paired_reservations as book
from tests.unit.paired_change.test_pilot import NOW, digest, evidence

REGISTERED = "799391400ea8c47381e1754dadc118288eb9f3cafb7a7e7436214316152247d6"


def test_matched_controls_replace_eight_shock_rounds() -> None:
    calls = tuple(pilot.schedule(500_000, 548, controls=True))
    assert v3.FIXTURE.schedule_sha256 == REGISTERED
    assert sum(c.ceiling_microusd for c in calls) == 19_974_400
    assert len({c.task for c in calls}) == 204
    assert Counter(c.phase for c in calls) == {
        "connect": 4,
        "clean": 800,
        "shock": 25600,
        "control": 6400,
    }
    waves = Counter((c.design, c.round, c.wave) for c in calls)
    assert len(waves) == v3.WAVES == 6904
    assert Counter(waves.values()) == {1: 3204, 8: 3700}
    assert all(n == 1 for (d, _, _), n in waves.items() if d == "solo")
    assert not any(c.exposed for c in calls if c.phase != "shock")
    assert Counter(pilot.control_designs(i)[0] for i in range(1, 41)) == {
        "blocked": 16,
        "paired": 16,
        "solo": 4,
        "corun": 4,
    }
    # A session and its matched singletons share physical assignment.
    exposures = {
        d: {(c.round, c.task, c.slot, c.private_coin_index) for c in calls if c.design == d}
        for d in ("solo", "corun")
    }
    assert len(exposures["solo"]) == 3200
    assert exposures["solo"] == exposures["corun"]


def test_v3_review_cannot_reuse_old_or_duplicate_material(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pilot, "require_posix", lambda: None)
    assert pilot.blockers(evidence(), NOW, controls=True)
    review = pilot.ControlEvidence(
        **evidence().model_dump(),
        **v3.FIXTURE.clock.model_dump(),
        schedule_sha256=REGISTERED,
        independent_capacity_verified=True,
        single_attempt_verified=True,
        clock_and_capacity_review_sha256=digest("clock"),
        collector_review_sha256=digest("collector"),
        offline_qualification_sha256=digest("offline"),
        protocol_timestamp_sha256=digest("timestamp"),
        assignment_commitment=digest("assignment"),
        mask_commitment=digest("mask"),
        receipt_authentication_review_sha256=digest("auth"),
        independent_control_waves_verified=True,
    )
    assert not pilot.blockers(review, NOW, controls=True)
    assert pilot.blockers(review, NOW, balanced=True)
    for change in (
        {"independent_control_waves_verified": False},
        {"mask_commitment": review.assignment_commitment},
        {"protocol_timestamp_sha256": "0" * 64},
        {"aa_max_microusd": 547},
        {"prior_id_hashes": (digest(pilot.public_item(123, controls=True)[0]),)},
    ):
        assert pilot.blockers(review.model_copy(update=change), NOW, controls=True)


def fixture_wave(control: v3.Collector) -> v3.Message:
    (ticket,) = control.reserve(control.audit.ended_ns + 1)
    target = control.target_ns
    return v3.Message(
        previous=control.previous,
        wave=timing.Wave(
            index=control.audit.index,
            reserved_ns=control.reserved_ns,
            target_ns=target,
            released_ns=target,
            stamps=(
                timing.Stamp(
                    call_id=ticket.call_id,
                    request_sha256=digest(ticket.call_id),
                    attempts=1,
                    evaluator_ns=target,
                    dispatch_ns=target + 1,
                    completed_ns=target + 2,
                    cost_microusd=10,
                    complete=True,
                ),
            ),
        ),
        grades=(True,),
    )


@pytest.mark.parametrize("fault", ["tag", "previous", "time", "grade", "attempt", "replay"])
def test_authenticated_receipt_failure_stops_and_holds(tmp_path: Path, fault: str) -> None:
    ledger = tmp_path / "v3.sqlite"
    book.initialize(ledger, controls=True)
    with book.ledger(ledger) as db:
        with pytest.raises(ValueError):
            timing.Audit(db, v3.FIXTURE.clock, digest=REGISTERED)
        control = v3.Collector(db, v3.FIXTURE, v3.FIXTURE_KEY)
        first = fixture_wave(control)
        control.accept(first, first.tag(v3.FIXTURE_KEY))
        msg = fixture_wave(control)
        if fault == "previous":
            msg = msg.model_copy(update={"previous": first.previous})
        elif fault == "time":
            msg = msg.model_copy(
                update={"wave": msg.wave.model_copy(update={"target_ns": msg.wave.target_ns + 1})}
            )
        elif fault == "grade":
            msg = msg.model_copy(update={"grades": (False,)})
        elif fault == "attempt":
            stamp = msg.wave.stamps[0].model_copy(update={"attempts": 2})
            msg = msg.model_copy(update={"wave": msg.wave.model_copy(update={"stamps": (stamp,)})})
        elif fault == "replay":
            msg = first
        tag = msg.tag(v3.FIXTURE_MASK if fault == "tag" else v3.FIXTURE_KEY)
        with pytest.raises(ValueError):
            control.accept(msg, tag)
        with pytest.raises(ValueError):
            v3.replay(db, v3.FIXTURE, v3.FIXTURE_KEY, expected_final=control.previous)
    with book.ledger(ledger) as db:
        state = book.status(db)
        assert state["state"] == "STOPPED" and state["held_microusd"] == 500_000
        with pytest.raises(ValueError):
            book.reserve(db, 2)


def test_correlated_faults_and_one_adverse_wave() -> None:
    grades = [True] * 32804

    def replay() -> dict[str, object]:
        return v3.analyze(
            grades, v3.FIXTURE, v3.FIXTURE_ASSIGNMENT, v3.FIXTURE_MASK, connect=500_000, aa=548
        )

    result = replay()
    assert result["within_control_limit_if_independent_waves"] is True
    assert result["operational_status"] == "hold" and result["live_eligible"] is False
    probe = result["clean_probe"]
    assert isinstance(probe, dict)
    assert probe["status"] == "independent review" and probe["misses"] == 0
    means = result["mean_signed_loss_pp"]
    assert isinstance(means, dict)
    for name in ("paired", "blocked"):
        assert means["candidate"][name] > 0 > means["baseline"][name]
    assert v3.adverse_upper(0, 400) == pytest.approx(1 - 0.025 ** (1 / 400))
    assert v3.adverse_upper(0, 400) < 0.01 < v3.adverse_upper(1, 400)
    idx = next(
        i for i, c in enumerate(pilot.schedule(500_000, 548, controls=True)) if c.design == "corun"
    )
    grades[idx] = False
    failed = replay()
    assert failed["within_control_limit_if_independent_waves"] is False
    assert failed["operational_status"] == "suspend" and failed["live_eligible"] is False
    with pytest.raises(ValueError, match="commitments"):
        v3.analyze(
            grades, v3.FIXTURE, v3.FIXTURE_MASK, v3.FIXTURE_ASSIGNMENT, connect=500_000, aa=548
        )
    grades.pop()
    with pytest.raises(ValueError):
        replay()
