"""Exercise the offline debit ledger on disposable private files."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest

from bench.v4 import budget, meter


def _config(**changes: int) -> budget.Config:
    data: dict[str, object] = dict(
        profile="compact",
        openai_available=50_000_000,
        prior_spend=0,
        input_per_million=125_000,
        output_per_million=500_000,
        per_request_fee=0,
        fixed_fees=0,
        tax_bps=0,
        evidence_sha256="1" * 64,
    )
    return budget.Config.model_validate({**data, **changes})


def _journal(path: Path, **changes: int) -> meter.Journal:
    config = _config(**changes)
    return meter.Journal(path, config, str(budget.quote(config)["sha256"]))


def _request(key: int, ordinal: int = 1, /, **changes: object) -> meter.Request:
    data: dict[str, object] = dict(
        stage="generated", ordinal=ordinal, key_sha256=f"{key:064x}", input_tokens=1, max_output=1
    )
    return meter.Request.model_validate({**data, **changes})


def test_debit_restart_and_no_retries(tmp_path: Path) -> None:
    path = tmp_path / "meter"
    journal = _journal(path, fixed_fees=17, tax_bps=100)
    genesis = journal.initialize()
    assert genesis.reserved == 17 + 363_485
    assert journal.audit(genesis) == {}
    with pytest.raises(ValueError):
        journal.initialize()
    first = journal.debit(genesis, _request(1))
    assert first.reserved == genesis.reserved + 56 and not first.dispatch_authorized
    restarted = _journal(path, fixed_fees=17, tax_bps=100)
    with pytest.raises(ValueError, match="stale"):
        restarted.debit(genesis, _request(1))
    with pytest.raises(ValueError, match="duplicate"):
        restarted.debit(first, _request(1, 2))
    with pytest.raises(ValueError, match="out-of-order"):
        restarted.debit(first, _request(2, 1))
    with pytest.raises(ValueError, match="out-of-order"):
        restarted.debit(first, _request(2, 3))
    assert restarted.audit(first) == {"generated": 1}
    second = restarted.debit(
        first, _request(2, stage="natural_k10", input_tokens=352, max_output=64)
    )
    assert second.sequence == 2 and second.reserved == first.reserved + 76
    assert restarted.audit(second) == {"generated": 1, "natural_k10": 1}


def test_drift_unfunded_and_missing_store(tmp_path: Path) -> None:
    path = tmp_path / "meter"
    with pytest.raises(ValueError, match="quote"):
        meter.Journal(path, _config(), "3" * 64)
    with pytest.raises(ValueError, match="quote"):
        _journal(path, openai_available=36_348_479)
    with pytest.raises(ValueError, match="quote"):
        _journal(path, prior_spend=13_651_521)
    assert not path.exists()
    journal = _journal(path, prior_spend=13_651_520)
    genesis = journal.initialize()
    with pytest.raises(ValueError, match="different quote"):
        _journal(path, output_per_million=501_000).debit(genesis, _request(1))
    with pytest.raises(ValueError, match="different quote"):
        _journal(path, openai_available=49_999_999).audit(genesis)
    with pytest.raises(ValueError):
        _journal(tmp_path / "absent").debit(genesis, _request(1))
    assert not (tmp_path / "absent").exists()
    assert journal.audit(genesis) == {}


@pytest.mark.parametrize(
    "changes",
    [
        {"input_tokens": 257},
        {"max_output": 49},
        {"stage": "natural_arci", "max_output": 65},
        {"stage": "natural_reference", "input_tokens": 353},
        {"stage": "local_controls"},
        {"ordinal": True},
        {"input_tokens": 0},
    ],
)
def test_reject_bad_request(tmp_path: Path, changes: dict[str, object]) -> None:
    journal = _journal(tmp_path / "meter")
    genesis = journal.initialize()
    with pytest.raises(ValueError):
        journal.debit(genesis, _request(1, **changes))
    assert journal.audit(genesis) == {}


def test_preflight_exhaustion_and_lost_acknowledgement(tmp_path: Path) -> None:
    journal = _journal(tmp_path / "meter")
    head = journal.initialize()
    for i in range(1, 81):
        head = journal.debit(head, _request(i, i, stage="preflight"))
    assert head.reserved == 80 * 76
    with pytest.raises(ValueError, match="exhausted"):
        journal.debit(head, _request(81, 81, stage="preflight"))
    final = journal.debit(head, _request(81))
    with pytest.raises(ValueError, match="archived"):
        journal.audit(head)
    with pytest.raises(ValueError, match="stale"):
        journal.debit(head, _request(82))
    assert journal.audit(final) == {"preflight": 80, "generated": 1}


def test_two_connections_cannot_spend_one_head_twice(tmp_path: Path) -> None:
    path = tmp_path / "meter"
    owner = _journal(path)
    previous = owner.initialize()
    barrier = Barrier(2)

    def attempt(i: int) -> meter.Checkpoint | None:
        client = _journal(path)
        barrier.wait(timeout=10)
        try:
            return client.debit(previous, _request(i, stage=("generated" if i else "natural_arci")))
        except ValueError as exc:
            assert "stale" in str(exc)
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = [r for r in pool.map(attempt, (0, 1)) if r is not None]
    assert len(winners) == 1 and winners[0].sequence == 1
    assert sum(owner.audit(winners[0]).values()) == 1


@pytest.mark.parametrize(
    "mutation",
    [
        "DELETE FROM debits WHERE sequence=2",
        "UPDATE debits SET inputs=2 WHERE sequence=1",
        "UPDATE debits SET reserved=0 WHERE sequence=2",
        "UPDATE debits SET ordinal=5 WHERE sequence=1",
        "UPDATE contract SET stream='another'",
    ],
)
def test_snapshot_tampering_is_detected(tmp_path: Path, mutation: str) -> None:
    path = tmp_path / "meter"
    journal = _journal(path)
    first = journal.debit(journal.initialize(), _request(1))
    expected = journal.debit(first, _request(2, 2))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(mutation)
    with pytest.raises(ValueError):
        journal.audit(expected)
