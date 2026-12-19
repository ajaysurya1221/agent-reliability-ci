"""Transaction, restart and refusal checks for the offline wave rehearsal."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from bench import paired_reservations as book
from bench.paired_reservations import Receipt


def test_complete_offline_rehearsal(tmp_path: Path) -> None:
    path = tmp_path / "dry.sqlite"
    report = book.rehearse(path)
    assert report["state"] == "COMPLETE"
    assert report["waves"] == report["next_wave"] == 3079
    assert report["reserved_calls"] == 32_804
    assert report["reserved_connect_microusd"] == 2_000_000
    assert report["reserved_aa_microusd"] == 17_974_400
    assert report["simulated_charges_microusd"] == 19_974_400
    assert report["held_microusd"] == report["spent_microusd"] == 0
    assert (
        report["schedule_sha256"]
        == "8394b59f2e2982992aed2d79295719bad21150794a121a8736bc25621126370d"
    )
    with book.ledger(path) as db:
        assert book.status(db) == report
        with pytest.raises(ValueError):
            book.reserve(db, 3079)
    assert book.main(["rehearse", str(path)]) == 3


def test_concurrent_reservation_and_restart(tmp_path: Path) -> None:
    path = tmp_path / "pilot.sqlite"
    book.initialize(path)
    with pytest.raises(FileExistsError):
        book.initialize(path)
    start = Barrier(2)

    def try_once(_: int) -> str:
        with book.ledger(path) as db:
            start.wait(timeout=15)
            try:
                return book.reserve(db, 0)[0].call_id
            except ValueError:
                return ""

    with ThreadPoolExecutor(max_workers=2) as pool:
        wins = list(filter(bool, pool.map(try_once, range(2))))
    assert len(wins) == 1
    with book.ledger(path) as db:
        report = book.status(db)
        assert report["state"] == "PENDING" and report["held_microusd"] == 500_000
        with pytest.raises(ValueError):
            book.reserve(db, 1)
        with pytest.raises(ValueError):
            book.reserve(db, 0)
        book.settle(db, [Receipt(wins[0], 33)])
    with book.ledger(path) as db:
        assert book.status(db)["simulated_charges_microusd"] == 33
        with pytest.raises(ValueError):
            book.reserve(db, 0)
        assert book.reserve(db, 1)[0].call_id != wins[0]
        with pytest.raises(ValueError):
            book.settle(db, [Receipt(wins[0], 33)])
        assert book.status(db)["state"] == "STOPPED"


@pytest.mark.parametrize(
    "case", ["unknown", "duplicate", "missing", "excess", "invalid", "incomplete", "unsure"]
)
def test_invalid_wave_stops_and_holds_all_costs(case: str, tmp_path: Path) -> None:
    path = tmp_path / "pilot.sqlite"
    book.initialize(path)
    with book.ledger(path) as db:
        for i in range(4):
            ticket = book.reserve(db, i)[0]
            book.settle(db, [Receipt(ticket.call_id, 1)])
        pending = book.reserve(db, 4)
        records = [Receipt(t.call_id, 23) for t in pending]
        assert len(records) == 8
        if case == "unknown":
            records[0] = Receipt("invalid", 0)
        elif case == "duplicate":
            records[0] = records[1]
        elif case == "missing":
            records.pop()
        elif case == "invalid":
            records[0] = Receipt(pending[0].call_id, True)
        elif case == "excess":
            records[1] = Receipt(pending[1].call_id, 560)
        elif case == "incomplete":
            records[1] = Receipt(pending[1].call_id, 23, False)
        else:
            records[0] = Receipt(pending[0].call_id, None)
        with pytest.raises(ValueError):
            book.settle(db, records)
    with book.ledger(path) as db:
        status = book.status(db)
        assert status["state"] == "STOPPED"
        assert status["held_microusd"] == 8 * 548
        assert status["simulated_charges_microusd"] == 4
        assert status["reported_overage_microusd"] == (12 if case == "excess" else 0)
        with pytest.raises(ValueError):
            book.reserve(db, 5)
        with pytest.raises(ValueError):
            book.settle(db, [Receipt(t.call_id, 0) for t in pending])


def test_failed_insert_rolls_back_entire_wave(tmp_path: Path) -> None:
    path = tmp_path / "fault.sqlite"
    book.initialize(path)
    with book.ledger(path) as db:
        for seq in range(4):
            book.settle(db, [Receipt(book.reserve(db, seq)[0].call_id, 0)])
        db.execute("""CREATE TEMP TRIGGER abort_midway BEFORE INSERT ON calls
                    WHEN new.pos=2 BEGIN SELECT raise(ABORT,'injected'); END""")
        with pytest.raises(sqlite3.IntegrityError):
            book.reserve(db, 4)
        report = book.status(db)
        assert report["state"] == "READY" and report["reserved_calls"] == 4
    with book.ledger(path) as db:
        assert len(book.reserve(db, 4)) == 8
        db.execute("UPDATE calls SET request='altered' WHERE pos=2")
    with pytest.raises(ValueError, match="reservation"), book.ledger(path):
        pytest.fail("tampered prefix accepted")


def test_wrong_price_or_insufficient_allowance(tmp_path: Path) -> None:
    path = tmp_path / "pilot.sqlite"
    with pytest.raises(ValueError):
        book.initialize(path, aa=549)
    with pytest.raises(ValueError):
        book.initialize(path, balance=19_974_399)
    assert not path.exists()
    book.initialize(path, connect=2, aa=2, balance=65_608)
    with book.ledger(path) as db:
        assert book.reserve(db, 0)[0].request.ceiling_microusd == 2
        db.execute("UPDATE pilot SET aa=1")
        with pytest.raises(ValueError, match="schedule"):
            book.status(db)
