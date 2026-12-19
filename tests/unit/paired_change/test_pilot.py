"""Offline pilot feasibility. No external accounts or provider dependencies."""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from bench import paired_pilot as pilot

NOW = datetime(2026, 12, 15, 12, tzinfo=UTC)


def digest(label: str) -> str:
    return sha256(label.encode("ascii")).hexdigest()


def evidence() -> pilot.Evidence:
    return pilot.Evidence(
        posix_integration_passed=True,
        evaluator_isolated=True,
        per_call_broker_audited=True,
        public_ids_reviewed=True,
        credit_and_price_verified=True,
        posix_pass_sha256=digest("test"),
        protocol_sha256=digest("protocol"),
        isolated_evaluator_audit_sha256=digest("eval"),
        broker_audit_sha256=digest("broker"),
        public_id_review_sha256=digest("review"),
        prior_id_hashes=(digest("previous"),),
        funding_and_price_review_sha256=digest("finance"),
        checked_utc="2026-12-15T11:00:00Z",
        available_microusd=20_000_000,
        connect_max_microusd=500_000,
        aa_max_microusd=548,
    )


def test_paired_schedule_offline() -> None:
    calls = list(pilot.schedule(500_000, 548))
    assert Counter(c.phase for c in calls) == {"connect": 4, "shock": 32_000, "clean": 800}
    controls = {c.task for c in calls if c.phase == "connect"}
    study = {c.task for c in calls if c.phase != "connect"}
    assert len(controls) == 4 and len(study) == 200 and controls.isdisjoint(study)
    assert not any(c.exposed for c in calls if c.phase != "shock")
    assert len({(c.design, c.round, c.task, c.slot) for c in calls}) == len(calls)
    assert {c.private_coin_index for c in calls[4:]} == set(range(201 * 41))
    for r in range(41):
        blocked = [c for c in calls if c.round == r and c.design == "blocked"]
        pairs = [c for c in calls if c.round == r and c.design == "paired"]
        assert len(blocked) == len(pairs) == 400
        assert len({c.private_coin_index for c in blocked}) == 1
        assert len({c.private_coin_index for c in pairs}) == 200
        assert sum(c.exposed for c in blocked) == sum(c.exposed for c in pairs) == (200 if r else 0)
        for a, b in zip(pairs[::2], pairs[1::2], strict=True):
            assert (
                a.task == b.task
                and a.wave == b.wave
                and a.private_coin_index == b.private_coin_index
            )
            assert a.slot == 0 and b.slot == 1 and not a.exposed and b.exposed == (r > 0)
        assert max(c.wave for c in blocked[:200]) < min(c.wave for c in blocked[200:])


@pytest.mark.parametrize(
    "field",
    [
        "evaluator_isolated",
        "posix_integration_passed",
        "public_ids_reviewed",
        "per_call_broker_audited",
        "credit_and_price_verified",
    ],
)
def test_eligibility_fail_closed(monkeypatch: pytest.MonkeyPatch, field: str) -> None:
    monkeypatch.setattr(pilot, "require_posix", lambda: None)
    e = evidence().model_copy(update={field: False})
    assert pilot.blockers(e, NOW)


def test_current_budget_and_prior_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    e = evidence()
    if os.name != "posix":
        assert pilot.blockers(e, NOW)
    monkeypatch.setattr(pilot, "require_posix", lambda: None)
    report = pilot.preview(e, NOW)
    assert report["ready_for_external_review"]
    assert report["spent_microusd"] == 0
    assert report["projected_microusd"] == {"connect": 2_000_000, "aa": 17_974_400}
    assert pilot.blockers(e, NOW + timedelta(hours=23))
    assert pilot.blockers(e, NOW - timedelta(hours=2))
    for update in (
        {"aa_max_microusd": 549},
        {"connect_max_microusd": 500_001},
        {"available_microusd": 19_974_399},
        {"prior_id_hashes": (digest(pilot.public_item(200)[0]),)},
        {"protocol_sha256": "0" * 64},
    ):
        assert pilot.blockers(e.model_copy(update=update), NOW)
    for prices in ((500_000, 549), (500_001, 548), (0, 1)):
        with pytest.raises(ValueError):
            next(pilot.schedule(*prices))


def test_empty_and_malformed_inputs_never_authorize(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pilot.main([]) == 2
    report = json.loads(capsys.readouterr().out)
    assert not report["ready_for_external_review"]
    assert report["calls"] == {"shock": 32_000, "clean": 800, "connect": 4}
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps({**evidence().model_dump(), "unknown": "private-content"}))
    assert pilot.main(["--evidence", str(path)]) == 3
    assert "private-content" not in capsys.readouterr().out
