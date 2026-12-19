"""Authenticity alone cannot establish clock, accounting or clean-probe validity."""

from __future__ import annotations

from pathlib import Path

import pytest

from bench import paired_pilot as pilot
from bench import paired_pilot_audit as timing
from bench import paired_pilot_v3 as v3
from bench import paired_reservations as book
from tests.unit.paired_change.test_pilot import digest, evidence
from tests.unit.paired_change.test_pilot_v3 import fixture_wave


def test_duplicate_review_and_signed_receipt_fields_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The final value would otherwise produce a valid review or valid tag.
    path = tmp_path / "review.json"
    path.write_text('{"available_microusd":0,' + evidence().model_dump_json()[1:], encoding="utf-8")
    assert pilot.main(["--evidence", str(path)]) == 3
    assert "Invalid pilot evidence" in capsys.readouterr().out
    ledger = tmp_path / "pilot.sqlite"
    book.initialize(ledger, controls=True)
    with book.ledger(ledger) as db:
        control = v3.Collector(db, v3.FIXTURE, v3.FIXTURE_KEY)
        msg = fixture_wave(control)
        payload = msg.model_dump_json().replace('"attempts":1', '"attempts":2,"attempts":1')
        tag = msg.tag(v3.FIXTURE_KEY)
        with pytest.raises(ValueError, match="duplicate JSON key"):
            control.accept_json(payload, tag)
        state = book.status(db)
        assert state["state"] == "STOPPED" and state["held_microusd"] == 500_000
        with pytest.raises(ValueError, match="duplicate JSON key"):
            v3.replay_wave(
                v3.FIXTURE,
                v3.FIXTURE_KEY,
                index=0,
                previous=msg.previous,
                ended_ns=0,
                seen=set(),
                payload=payload,
                tag=tag,
                charges=[(msg.wave.stamps[0].call_id, 10)],
            )


def test_signed_wave_replay_rechecks_operations() -> None:
    reg = v3.FIXTURE
    target = reg.target(1, 0)
    request = digest("first")
    call_id = digest("ticket")
    stamp = timing.Stamp(
        call_id=call_id,
        request_sha256=request,
        attempts=1,
        evaluator_ns=target,
        dispatch_ns=target + 1,
        completed_ns=target + 2,
        cost_microusd=10,
        complete=True,
    )
    wave = timing.Wave(
        index=0, reserved_ns=1, target_ns=target, released_ns=target, stamps=(stamp,)
    )
    original = v3.Message(previous=reg.digest(), wave=wave, grades=(True,))

    def replay(msg: v3.Message, seen: set[str]) -> v3.Message:
        return v3.replay_wave(
            reg,
            v3.FIXTURE_KEY,
            index=0,
            previous=reg.digest(),
            ended_ns=0,
            seen=seen,
            payload=msg.model_dump_json(),
            tag=msg.tag(v3.FIXTURE_KEY),
            charges=[(call_id, 10)],
        )

    seen: set[str] = set()
    assert replay(original, seen) == original
    with pytest.raises(ValueError, match="attempt count"):
        replay(original, seen)
    for change in (
        dict(attempts=2),
        dict(complete=False),
        dict(evaluator_ns=target - 1),
        dict(dispatch_ns=target + 101 * timing.NS, completed_ns=target + 102 * timing.NS),
        dict(completed_ns=target + 2100 * timing.NS),
        dict(completed_ns=target),
        dict(call_id=digest("unknown")),
        dict(request_sha256="0" * 64),
        dict(cost_microusd=11),
    ):
        bad = wave.model_copy(update={"stamps": (stamp.model_copy(update=change),)})
        with pytest.raises(ValueError):
            replay(original.model_copy(update={"wave": bad}), set())
    for change in (
        dict(target_ns=target + 1),
        dict(reserved_ns=0),
        dict(released_ns=target - 1),
        dict(index=1),
    ):
        with pytest.raises(ValueError):
            replay(original.model_copy(update={"wave": wave.model_copy(update=change)}), set())
    with pytest.raises(ValueError, match="grades"):
        replay(original.model_copy(update={"grades": (False,)}), set())


def test_clean_probe_identifies_arm_and_layout_even_with_passing_controls() -> None:
    grades = [True] * 32804
    for i, c in enumerate(pilot.schedule(500_000, 548, controls=True)):
        if c.phase == "shock":
            break
        if c.phase == "clean" and c.design == "paired":
            bit = v3.coin(v3.FIXTURE_ASSIGNMENT, f"slot/{c.private_coin_index}") & 1
            if c.slot != bit:
                grades[i] = False
    report = v3.analyze(
        grades, v3.FIXTURE, v3.FIXTURE_ASSIGNMENT, v3.FIXTURE_MASK, connect=500_000, aa=548
    )
    assert report["within_control_limit_if_independent_waves"] is True
    assert report["operational_status"] == "hold" and report["live_eligible"] is False
    clean = report["clean_probe"]
    assert isinstance(clean, dict)
    assert clean["status"] == "investigate" and clean["review_required"] is True
    assert (clean["calls"], clean["misses"]) == (800, 200)
    assert clean["designs"]["paired"]["passes"] == {"baseline": 0, "candidate": 200}
    assert clean["designs"]["paired"]["baseline_minus_candidate_pp"] == -100
    assert clean["designs"]["blocked"]["discordant_tasks"] == 0
    assert clean["matched_layouts"]["baseline"]["blocked_only_pass"] == 200
    assert clean["matched_layouts"]["candidate"]["blocked_minus_paired_pp"] == 0
    with pytest.raises(ValueError, match="incomplete clean probe"):
        v3.clean_probe({})
