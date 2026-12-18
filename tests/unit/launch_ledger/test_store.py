"""Fault and replay tests for the launch bank. The SQLite files live in tmp_path."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event

import pytest

from arci import launch_store as store
from arci.hashing import hash_record
from arci.launch_ledger import POLICY

MANIFEST = "a" * 64


@pytest.fixture
def path(tmp_path: Path) -> Path:
    bank = tmp_path / "launches #1.db"
    state = store.init(bank)
    assert state == store.verify(bank)
    assert state["balance"] == state["count"] == 0
    return bank


def _campaign(path: Path, name: str, attempts: int, verdict: str) -> dict[str, object]:
    with store.reservation(path, name) as ticket:
        for _ in range(attempts):
            ticket.attempt()
        return ticket.settle(verdict, MANIFEST)


def _update(path: Path, sql: str) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(sql)


def test_verified_whole_pairs_and_window_replay(path: Path) -> None:
    initial = store.status(path)
    first = _campaign(path, "entry.secret", 19, "INCONCLUSIVE")
    assert first["opening"] == 0 and first["limit"] == 19 and first["balance"] == 1
    assert first["policy"] == POLICY
    assert first["previous_sha256"] == initial["head_sha256"]
    assert "entry.secret" not in json.dumps(first)
    assert first["sha256"] == hash_record({k: v for k, v in first.items() if k != "sha256"})
    second = _campaign(path, "second", 21, "BLOCK")
    assert second["limit"] == second["charged"] == second["attempts"] == 21
    assert second["balance"] == 0 and second["previous_sha256"] == first["sha256"]
    for i in range(4):
        _campaign(path, f"quick-{i}", 3, "PASS")
    assert store.verify(path)["balance"] == 60
    for i, launches in enumerate([41, 41, 37]):
        item = _campaign(path, f"expensive-{i}", launches, "INCONCLUSIVE")
        assert item["limit"] == launches
    state = store.verify(path)
    assert state["max_excess"] == 59 and state["balance"] == 1
    assert state["count"] == 9 and state["stream"] == initial["stream"]
    with pytest.raises(ValueError, match="duplicate"), store.reservation(path, "entry.secret"):
        pytest.fail("duplicate admitted")
    assert store.verify(path) == state


def test_ownership_and_attempts_are_durable(path: Path) -> None:
    _campaign(path, "credit", 3, "PASS")
    with store.reservation(path, "active") as ticket:
        assert ticket.limit == 37 and ticket.attempts == 0
        pending = store.status(path)
        assert pending["balance"] == 0 and pending["pending"] is not None
        with pytest.raises(ValueError, match="pending"):
            store.verify(path)
        with pytest.raises(ValueError, match="ownership"), store.reservation(path, "second"):
            pytest.fail("overlap admitted")
        with pytest.raises(ValueError, match="ownership"):
            store.recover(path, "active")
        for attempt in (1, 2):
            ticket.attempt()
            assert ticket.attempts == attempt
            with closing(sqlite3.connect(path)) as db:
                observed = db.execute(
                    "SELECT attempts, charged, verdict FROM receipts WHERE sequence=2"
                ).fetchone()
                assert observed == (attempt, 37, "PENDING")
        assert ticket.settle("ERROR")["balance"] == 17
    with pytest.raises(ValueError, match="inactive"):
        ticket.attempt()
    with pytest.raises(ValueError, match="inactive"):
        ticket.settle("PASS", MANIFEST)


def test_failed_discovery_partial_and_cancelled_never_mint_credit(path: Path) -> None:
    _campaign(path, "credit", 3, "PASS")
    _campaign(path, "partial", 4, "ERROR")
    _campaign(path, "cancel", 0, "CANCELLED")
    assert store.verify(path)["balance"] == 17
    with store.reservation(path, "restricted", user_limit=2) as ticket:
        assert ticket.limit == 2
        ticket.attempt()
        receipt = ticket.settle("INCONCLUSIVE", MANIFEST)
        assert receipt["balance"] == 17 and receipt["charged"] == 1
    assert _campaign(path, "late", 24, "CANCELLED")["balance"] == 13
    assert store.verify(path)["max_excess"] == 4


def test_preflight_rejections_and_bad_settlements(path: Path) -> None:
    initial = store.status(path)
    for name in ("", ".", "../escape", "line\nbreak", "a" * 129):
        with pytest.raises(ValueError, match="campaign ID"), store.reservation(path, name):
            pytest.fail("invalid campaign ID accepted")
    for limit in (0, -1, True):
        with pytest.raises(ValueError), store.reservation(path, "bad-cap", limit):
            pytest.fail("invalid limit accepted")
    assert store.status(path) == initial
    with store.reservation(path, "simple", 3) as ticket:
        ticket.attempt()
        with pytest.raises(ValueError):
            ticket.settle("PASS", MANIFEST)
        ticket.attempt()
        with pytest.raises(ValueError):
            ticket.settle("INCONCLUSIVE", MANIFEST)
        ticket.attempt()
        with pytest.raises(ValueError, match="exceeded"):
            ticket.attempt()
        assert ticket.attempts == 3
        for verdict, manifest in (("PASS", None), ("PASS", "bad"), ("RECOVERED", None)):
            with pytest.raises(ValueError):
                ticket.settle(verdict, manifest)
        ticket.settle("PASS", MANIFEST)


def test_in_process_exception_forfeits_entire_reservation(path: Path) -> None:
    _campaign(path, "credit", 5, "PASS")
    with pytest.raises(RuntimeError), store.reservation(path, "uncertain") as ticket:
        ticket.attempt()
        raise RuntimeError("evidence write failed")
    assert store.verify(path)["balance"] == 0
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "SELECT attempts,charged,verdict FROM receipts WHERE sequence=2"
        ).fetchone() == (1, 35, "FORFEITED")
    with pytest.raises(ValueError, match="no matching"):
        store.recover(path, "uncertain")


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE state SET policy = 'another'",
        "UPDATE state SET count = 0",
        "UPDATE state SET head = 'stale'",
        "UPDATE receipts SET balance = 60 WHERE sequence = 1",
        "UPDATE receipts SET attempts = 9 WHERE sequence = 1",
        "UPDATE receipts SET charged = 1 WHERE sequence = 2",
        "UPDATE receipts SET verdict = 'PASS' WHERE sequence = 2",
        "UPDATE receipts SET manifest_sha256 = NULL WHERE sequence = 1",
        "UPDATE receipts SET sequence = 3 WHERE sequence = 1",
        "UPDATE receipts SET previous_sha256 = 'fake' WHERE sequence = 2",
        "DELETE FROM receipts WHERE sequence = 2",
        "DELETE FROM state",
    ],
)
def test_history_replayed_before_any_admission(path: Path, sql: str) -> None:
    _campaign(path, "first", 3, "PASS")
    _campaign(path, "second", 9, "BLOCK")
    _update(path, sql)
    with pytest.raises(ValueError):
        store.verify(path)
    with pytest.raises(ValueError), store.reservation(path, "third"):
        pytest.fail("invalid ledger admitted a campaign")


def test_tamper_during_reservation_cannot_settle_or_silently_continue(path: Path) -> None:
    with pytest.raises(ValueError, match="stale"), store.reservation(path, "first") as ticket:
        ticket.attempt()
        _update(path, "UPDATE receipts SET attempts=0")
        with pytest.raises(ValueError, match="stale"):
            ticket.attempt()
        with pytest.raises(ValueError, match="stale"):
            ticket.settle("ERROR")
    with pytest.raises(ValueError):
        store.recover(path, "first")


def test_interrupted_transaction_does_not_release_credit(path: Path) -> None:
    _campaign(path, "seed", 3, "PASS")
    with (
        pytest.raises(ValueError, match="ledger unavailable"),
        store.reservation(path, "writer") as t,
    ):
        for _ in range(3):
            t.attempt()
        _update(
            path,
            """CREATE TRIGGER fail BEFORE UPDATE ON state
                         BEGIN SELECT RAISE(ABORT, 'simulated disk failure'); END""",
        )
        with pytest.raises(ValueError, match="ledger unavailable"):
            t.settle("PASS", MANIFEST)
    _update(path, "DROP TRIGGER fail")
    assert store.status(path)["pending"] is not None
    row = store.recover(path, "writer")
    assert row["charged"] == 37 and row["balance"] == 0 and row["attempts"] == 3


def test_missing_files_or_another_stream_never_reset_the_ledger(path: Path) -> None:
    with pytest.raises(ValueError, match="already exists"):
        store.init(path)
    moved = path.with_name("other.db")
    store.init(moved)
    moved.replace(path)
    with pytest.raises(ValueError, match="identity"):
        store.verify(path)
    path.unlink()
    with pytest.raises(ValueError, match="ledger file"):
        store.status(path)
    with pytest.raises(ValueError, match="already exists"):
        store.init(path)
    assert not path.exists()


@pytest.mark.parametrize(
    "suffix",
    [".owner", "-journal", "-wal", "-shm", ".OWNER", "-JoUrNaL", "-WAL", "-ShM", "-wal. "],
)
def test_reserved_ledger_names_are_rejected_before_creation(tmp_path: Path, suffix: str) -> None:
    with pytest.raises(ValueError, match="reserved"):
        store.init(tmp_path / ("stream.db" + suffix))
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("suffix", ["-journal", "-wal", "-shm"])
@pytest.mark.parametrize("companion", ["", ".owner"])
def test_init_never_opens_or_consumes_an_existing_sidecar(
    tmp_path: Path, companion: str, suffix: str
) -> None:
    db = tmp_path / "ledger"
    sidecar = tmp_path / (db.name + companion + suffix)
    sidecar.write_bytes(b"unrelated user data")
    with pytest.raises(ValueError, match="sidecar"):
        store.init(db)
    assert list(tmp_path.iterdir()) == [sidecar]
    assert sidecar.read_bytes() == b"unrelated user data"


def test_init_rejects_dangling_sidecar_symlink(tmp_path: Path) -> None:
    sidecar = tmp_path / "ledger.owner-journal"
    target = tmp_path / "absent"
    try:
        sidecar.symlink_to(target)
    except OSError:
        pytest.skip("filesystem does not support symlinks")
    with pytest.raises(ValueError, match="sidecar"):
        store.init(tmp_path / "ledger")
    assert list(tmp_path.iterdir()) == [sidecar]
    assert sidecar.is_symlink() and not target.exists()


def test_existing_stream_can_recover_its_own_rollback_journal(path: Path) -> None:
    _campaign(path, "before", 3, "PASS")
    before = store.verify(path)
    # Force pages to spill before an abrupt death in the middle of a transaction.
    script = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("PRAGMA cache_size=1")
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE state SET count=1000")
db.execute("CREATE TABLE scratch (data BLOB)")
db.execute("INSERT INTO scratch VALUES (zeroblob(131072))")
os._exit(65)
"""
    proc = subprocess.run([sys.executable, "-B", "-c", script, str(path)], timeout=20)
    assert proc.returncode == 65
    assert path.with_name(path.name + "-journal").is_file()
    assert store.verify(path) == before
    assert _campaign(path, "after", 3, "BLOCK")["opening"] == 17


def test_corrupt_database_and_hard_link(path: Path) -> None:
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        store.status(path)
    alias = path.with_name("alias")
    try:
        alias.hardlink_to(path)
    except OSError:
        pytest.skip("filesystem does not support hard links")
    with pytest.raises(ValueError, match="hard links"):
        store.verify(path)


# os._exit bypasses Python teardown like abrupt loss of the parent process.
_WRITER = """
from pathlib import Path
from arci import launch_store as store
import os, sys
with store.reservation(Path(sys.argv[1]), "interrupted") as ticket:
    for i in range(int(sys.argv[2])):
        ticket.attempt()
    if sys.argv[3] == "committed":
        ticket.settle("BLOCK","a"*64)
    if sys.argv[3] == "live":
        print("reserved", flush=True)
        sys.stdin.read(1)
    os._exit(65)
"""


def _writer_args(path: Path, attempts: int, phase: str) -> list[str]:
    # Force the subprocess to check the same tree as the parent, including on CI.
    src = Path(store.__file__).resolve().parents[1]
    script = f"import sys; sys.path.insert(0, {str(src)!r})\n" + _WRITER
    return [sys.executable, "-B", "-c", script, str(path), str(attempts), phase]


@pytest.mark.parametrize("attempts", [0, 1, 2, 3, 19, 37])
def test_process_death_between_commits_requires_recovery(path: Path, attempts: int) -> None:
    _campaign(path, "seed", 3, "PASS")
    proc = subprocess.run(_writer_args(path, attempts, "abrupt"), timeout=20)
    assert proc.returncode == 65
    with pytest.raises(ValueError, match="pending"), store.reservation(path, "new"):
        pytest.fail("abandoned reservation ignored")
    with pytest.raises(ValueError, match="no matching"):
        store.recover(path, "seed")
    receipt = store.recover(path, "interrupted")
    assert store.receipt(path, "interrupted") == receipt
    assert receipt["attempts"] == attempts and receipt["charged"] == receipt["limit"] == 37
    assert receipt["balance"] == 0 and receipt["verdict"] == "RECOVERED"
    with pytest.raises(ValueError, match="no matching"):
        store.recover(path, "interrupted")
    with pytest.raises(ValueError, match="duplicate"), store.reservation(path, "interrupted"):
        pytest.fail("recovery released the old campaign ID")
    assert _campaign(path, "fresh", 3, "PASS")["opening"] == 0
    assert store.verify(path)["count"] == 3


def test_kill_after_atomic_commit_never_settles_twice(path: Path) -> None:
    proc = subprocess.run(_writer_args(path, 3, "committed"), timeout=20)
    assert proc.returncode == 65
    assert store.verify(path)["balance"] == 17
    recovered = store.receipt(path, "interrupted")
    assert recovered["verdict"] == "BLOCK" and recovered["manifest_sha256"] == MANIFEST
    assert recovered["sha256"] == store.verify(path)["head_sha256"]
    with pytest.raises(ValueError, match="duplicate"), store.reservation(path, "interrupted"):
        pytest.fail("already settled")
    with pytest.raises(ValueError, match="no matching"):
        store.recover(path, "interrupted")
    assert store.verify(path)["count"] == 1


def test_lookup_audits_entire_snapshot_without_releasing_a_reservation(path: Path) -> None:
    first = _campaign(path, "secret", 5, "INCONCLUSIVE")
    with store.reservation(path, "live") as ticket:
        ticket.attempt()
        pending = store.status(path)
        assert store.receipt(path, "secret") == first
        with pytest.raises(ValueError, match="pending"):
            store.receipt(path, "live")
        with pytest.raises(ValueError, match="unknown"):
            store.receipt(path, "absent")
        with pytest.raises(ValueError, match="campaign ID"):
            store.receipt(path, "../not-an-id")
        assert store.status(path) == pending
    assert store.receipt(path, "live")["verdict"] == "FORFEITED"
    assert store.receipt(path, "secret") == first
    _update(path, "UPDATE state SET head='broken'")
    with pytest.raises(ValueError, match="head"):
        store.receipt(path, "secret")


def test_storage_paths_cover_both_database_namespaces(path: Path) -> None:
    expected = {path, path.with_name(path.name + ".owner")}
    assert set(store.storage_paths(path)) == expected | {
        db.with_name(db.name + suffix) for db in expected for suffix in ("-journal", "-wal", "-shm")
    }


@pytest.mark.parametrize("operation", ["status", "receipt"])
def test_slow_reader_audit_does_not_hold_the_writer_lock(
    path: Path, monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    first = _campaign(path, "first", 5, "PASS")
    auditing = Event()
    release = Event()

    def slow_hash(item: Mapping[str, object]) -> str:
        if "sequence" in item:
            auditing.set()
            assert release.wait(10)
        return hash_record(item)

    with store.reservation(path, "second") as ticket, ThreadPoolExecutor(max_workers=1) as pool:
        with monkeypatch.context() as hook:
            hook.setattr(store, "hash_record", slow_hash)
            future = (
                pool.submit(store.status, path)
                if operation == "status"
                else pool.submit(store.receipt, path, "first")
            )
            try:
                assert auditing.wait(5)
                hook.undo()
                ticket.attempt()
            finally:
                release.set()
            observed = future.result()
        if operation == "receipt":
            assert observed == first
        else:
            assert observed["pending"] is not None
        assert ticket.settle("ERROR")["attempts"] == 1


@pytest.mark.parametrize(
    "defect",
    ["sequence", "opening", "previous_sha256", "campaign_sha256", "limit", "charged", "sha256"],
)
def test_independent_audit_guards_on_otherwise_resealed_history(path: Path, defect: str) -> None:
    first = _campaign(path, "first", 3, "PASS")
    second = _campaign(path, "second", 3, "PASS")
    # Forge one inconsistency and reseal all dependent fields. A verifier which
    # checks the hashes alone would accept each case except the bad hash.
    edits = {
        "sequence": {"sequence": 3},
        "opening": {"opening": 18, "balance": 35},
        "previous_sha256": {"previous_sha256": MANIFEST},
        "campaign_sha256": {"campaign_sha256": first["campaign_sha256"]},
        "limit": {"limit": 38},
        "charged": {"charged": 1},
        "sha256": {},
    }
    second.update(edits[defect])
    second.pop("sha256")
    digest = MANIFEST if defect == "sha256" else hash_record(second)
    with closing(sqlite3.connect(path)) as db, db:
        if defect == "campaign_sha256":
            # Exercise the audit guard independently of the unique index.
            db.execute("ALTER TABLE receipts RENAME TO original")
            db.execute("CREATE TABLE receipts AS SELECT * FROM original")
        db.execute(
            """UPDATE receipts SET sequence=:sequence, opening=:opening, balance=:balance,
               previous_sha256=:previous_sha256, campaign_sha256=:campaign_sha256,
               ceiling=:ceiling, charged=:charged, sha256=:digest WHERE sequence=2""",
            dict(second, ceiling=second["limit"], digest=digest),
        )
        db.execute("UPDATE state SET head=?", (digest,))
    with pytest.raises(ValueError, match="chain"):
        store.verify(path)
    with pytest.raises(ValueError, match="chain"):
        store.receipt(path, "first")


def test_pending_row_cannot_precede_a_later_campaign(path: Path) -> None:
    first = _campaign(path, "first", 1, "ERROR")
    second = _campaign(path, "second", 3, "PASS")
    first.pop("sha256")
    first.update(verdict="PENDING", charged=19, manifest_sha256=None)
    prior = hash_record(first)
    second.pop("sha256")
    second["previous_sha256"] = prior
    head = hash_record(second)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            """UPDATE receipts SET verdict='PENDING', charged=19,
               manifest_sha256=NULL, sha256=? WHERE sequence=1""",
            (prior,),
        )
        db.execute(
            "UPDATE receipts SET previous_sha256=?, sha256=? WHERE sequence=2", (prior, head)
        )
        db.execute("UPDATE state SET head=?", (head,))
    with pytest.raises(ValueError, match="unexpected ledger row"):
        store.status(path)


def test_competing_process_cannot_reserve_or_recover_live_owner(path: Path) -> None:
    with subprocess.Popen(
        _writer_args(path, 2, "live"), stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as owner:
        try:
            assert owner.stdout is not None and owner.stdout.readline().strip() == b"reserved"
            assert store.status(path)["pending"] is not None
            with pytest.raises(ValueError, match="ownership"), store.reservation(path, "other"):
                pytest.fail("second worker admitted")
            with pytest.raises(ValueError, match="ownership"):
                store.recover(path, "interrupted")
        finally:
            owner.kill()
            owner.wait(timeout=10)
    assert store.recover(path, "interrupted")["attempts"] == 2
