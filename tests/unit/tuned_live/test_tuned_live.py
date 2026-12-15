"""Local-only validator rehearsal. Neither labels nor prices here are live data."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from bench import tuned_live as live

NOW = live.instant("2026-01-01T00:00:00Z")
FIRST = live.instant("2027-01-01T00:00:00Z")
TOKEN = "a" * 64


def registration(**overrides: Any) -> live.Plan:
    data: dict[str, Any] = dict(
        provider="typesafe",
        authorized=True,
        eligible=True,
        pricing_verified=True,
        approval_sha256=TOKEN,
        protocol_sha256=TOKEN,
        available_microusd=95_310_000,
        max_request_microusd=100,
        max_round_fees_microusd=0,
        requests_per_arm=1,
        windows=[
            dict(start=f"2027-01-0{i}T00:00:00Z", end=f"2027-01-0{i}T06:00:00Z", rounds=1)
            for i in range(1, 4)
        ],
    )
    return live.Plan.model_validate({**data, **overrides})


def labels(res: dict[str, Any]) -> live.Receipt:
    return live.Receipt.model_validate(
        dict(
            reservation=res["reservation"],
            complete=True,
            charges_final=True,
            round_fees_microusd=0,
            labels=[
                dict(
                    task_id=task,
                    arm=arm,
                    requests=1,
                    cost_microusd=10,
                    outcome="fail" if arm == "candidate" else "pass",
                    evidence_sha256=TOKEN,
                )
                for task in res["tasks"]
                for arm in res["arms"]
            ],
        )
    )


def pilot(db: sqlite3.Connection) -> None:
    for suite in ("clinc150", "banking77"):
        reservation = live.reserve(db, suite, 0, NOW)
        assert len(reservation["tasks"]) == 5
        assert live.ingest(db, labels(reservation))["state"] == "complete"
    live.freeze(db, TOKEN, NOW)


@pytest.mark.parametrize("key", ["authorized", "eligible", "pricing_verified"])
def test_preflight_requires_all_attestations(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="externally"):
        live.initialize(tmp_path / "db", registration(**{key: False}), None, NOW)
    assert not (tmp_path / "db").exists()


def test_providers_and_budgets_are_separate(tmp_path: Path) -> None:
    ids = tmp_path / "ids"
    ids.write_bytes(b"changed\n")
    for provider in ("openai", "anthropic"):
        plan = registration(provider=provider, available_microusd=live.BALANCES[provider])
        assert plan.limit == live.CAPS[provider]
        with pytest.raises(ValueError, match="pinned"):
            live.initialize(tmp_path / "db", plan, ids, NOW)
    with pytest.raises(ValueError, match="5%"):
        registration(max_request_microusd=126_667).validate_plan(NOW)
    with pytest.raises(ValueError, match="5%"):
        registration(max_request_microusd=126_666, max_round_fees_microusd=11).validate_plan(NOW)
    with pytest.raises(ValueError, match="balance"):
        registration(available_microusd=95_310_001).validate_plan(NOW)
    with pytest.raises(ValueError, match="nonoverlapping"):
        registration().validate_plan(live.instant("2027-01-02T00:00:00Z"))


def test_non_request_fees_are_reserved_then_reconciled(tmp_path: Path) -> None:
    path = tmp_path / "db"
    live.initialize(path, registration(max_round_fees_microusd=900), None, NOW)
    with live.ledger(path) as db:
        res = live.reserve(db, "clinc150", 0, NOW)
        assert live.status(db)["in_flight"] == 15 * 100 + 900
        receipt = labels(res).model_copy(update={"round_fees_microusd": 750})
        live.ingest(db, receipt)
        assert live.status(db)["charged"] == 15 * 10 + 750


def test_perturbations_preserve_existing_errors_and_fail_closed() -> None:
    ids = [str(i) for i in range(100)]
    receipt = labels(dict(reservation=TOKEN, tasks=ids, arms=live.ARMS))
    failed = receipt.model_copy(
        update={
            "labels": [
                r.model_copy(update={"outcome": "error"}) if r.arm == "control" else r
                for r in receipt.labels
            ]
        }
    )
    with pytest.raises(ValueError, match="too few"):
        live.panel(failed, ids, "loss-2", incident=True)
    old, new = live.panel(failed, ids, "incident-new", incident=True)
    assert set(old.values()) == {"pass"}
    assert set(new.values()) == {"error"}


def test_pilots_locked_then_inflight_bound_and_window(tmp_path: Path) -> None:
    path = tmp_path / "db"
    live.initialize(path, registration(max_request_microusd=70_000), None, NOW)
    with live.ledger(path) as db:
        with pytest.raises(ValueError, match="pilot"):
            live.freeze(db, TOKEN, NOW)
        with pytest.raises(ValueError, match="registration"):
            live.reserve(db, "clinc150", 1, FIRST)
        pilot(db)
        with pytest.raises(ValueError, match="frozen"):
            live.freeze(db, TOKEN, NOW)
        with pytest.raises(ValueError, match="time window"):
            live.reserve(db, "clinc150", 2, FIRST)
        reservation = live.reserve(db, "clinc150", 1, FIRST)
    with live.ledger(path) as db:
        state = live.status(db)
        assert state["in_flight"] == 42_000_000
        assert state["pending"][0]["id"] == reservation["reservation"]
        assert state["charged"] == 300
        assert not set(reservation["tasks"]) & set(state["registration"]["tasks"]["clinc150"][:5])
        with pytest.raises(ValueError, match="unreserved budget"):
            live.reserve(db, "banking77", 1, FIRST)
        receipt = labels(reservation)
        live.ingest(db, receipt)
        with pytest.raises(ValueError, match="settled"):
            live.ingest(db, receipt)
        live.reserve(db, "banking77", 1, FIRST)


@pytest.mark.parametrize(
    "fault",
    ["partial", "absent", "duplicate", "overrun", "unknown", "retries", "fees", "provisional"],
)
def test_incomplete_round_commits_failure_and_stops(tmp_path: Path, fault: str) -> None:
    path = tmp_path / "db"
    live.initialize(path, registration(), None, NOW)
    with live.ledger(path) as db:
        pilot(db)
        reservation = live.reserve(db, "clinc150", 1, FIRST)
    data = labels(reservation).model_dump()
    if fault == "partial":
        data["complete"] = False
    elif fault == "absent":
        data["labels"].pop()
    elif fault == "duplicate":
        data["labels"].append(data["labels"][0])
    elif fault == "overrun":
        data["labels"][0]["cost_microusd"] = 80_000
    elif fault == "unknown":
        data["labels"][0]["cost_microusd"] = None
    elif fault == "fees":
        data["round_fees_microusd"] = 1
    elif fault == "provisional":
        data["charges_final"] = False
    else:
        data["labels"][0]["requests"] = 2
    report = tmp_path / "receipt.json"
    report.write_bytes(live.encode(data))
    assert live.main(["ingest", str(path), "--receipt", str(report)]) == 3
    with live.ledger(path) as db:
        assert live.status(db)["charged"] >= 300 + 60_000
        with pytest.raises(ValueError, match="failed"):
            live.reserve(db, "banking77", 1, FIRST)
        out = tmp_path / "failed"
        result = live.export(db, "clinc150", 200, "change", out)
        assert result["complete"] is False and result["rounds"] == 0
        record = json.loads((out / "manifest.json").read_bytes())["records"][1]
        assert record["state"] == "failed" and record["receipt_sha256"] == live.fingerprint(data)


def test_complete_nested_panels_offline_and_tamper(tmp_path: Path) -> None:
    path = tmp_path / "db"
    plan = registration()
    live.initialize(path, plan, None, NOW)
    with live.ledger(path) as db:
        pilot(db)
        for number, w in enumerate(plan.windows, 1):
            result = live.reserve(db, "banking77", number, live.instant(w.start))
            live.ingest(db, labels(result))
        for scenario in live.SCENARIOS:
            out = tmp_path / scenario
            n = 100 if scenario == "control" else 200
            assert live.export(db, "banking77", n, scenario, out)["complete"] is True
            old = [json.loads(line) for line in (out / "baseline.jsonl").read_bytes().splitlines()]
            new = [json.loads(line) for line in (out / "candidate.jsonl").read_bytes().splitlines()]
            assert len(old) == len(new) == 3 * n
            assert sum(row["outcome"] == "fail" for row in new) == (
                3 * n
                if scenario == "change"
                else int(scenario[-1]) * 6
                if scenario.startswith("loss")
                else 0
            )
            for rows, incident in ((old, "incident-old"), (new, "incident-new")):
                errors = [r["round"] for r in rows if r["outcome"] == "error"]
                assert errors == ([2] * 40 if scenario == incident else [])
        db.execute("UPDATE rounds SET receipt_hash='' WHERE number=1")
        with pytest.raises(ValueError, match="hash mismatch"):
            live.export(db, "banking77", 200, "control", tmp_path / "edited")
        db.execute("UPDATE frozen SET body=x'00'")
        with pytest.raises(ValueError, match="registration"):
            live.reserve(db, "clinc150", 1, FIRST)
