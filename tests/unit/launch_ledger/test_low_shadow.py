"""Exercise the real SQLite ledger and sealed shadow replay with synthetic observations."""

import json
import os
import shlex
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from arci import change_manifest, low_campaign, low_rule
from arci import launch_store as store
from arci.change import Campaign, CapturedResult, LaunchResult
from arci.change_budget import Budget, BudgetTracker
from arci.change_provenance import build_provenance
from arci.change_report import ShadowReport, verified_report
from arci.cli import main
from arci.hashing import canonical_json, hash_bytes
from arci.importers import OutcomeValue
from arci.ledger_cli import run_with_ledger
from arci.low_history import Enrollment
from arci.suite_schedule import Arm


def pins(db: Path) -> Enrollment:
    state = store.init(db)
    return Enrollment(
        protocol="arci-low-shadow/1",
        stream=str(state["stream"]),
        registration_sha256="3" * 64,
        policy_sha256="4" * 64,
        quote_sha256="5" * 64,
        tables_sha256=low_rule.TABLES_SHA256,
    )


@pytest.fixture
def bank(tmp_path: Path) -> Path:
    db = tmp_path / "ledger.db"
    data = pins(db)
    file = tmp_path / "pins.json"
    file.write_text(data.model_dump_json())
    assert main(["ledger", "enroll-low", "--ledger", str(db), "--registration", str(file)]) == 0
    return db


@pytest.mark.parametrize("content", [None, b'{"private-batch": "private-task"}', b"\xff"])
def test_private_registration_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | None
) -> None:
    db = tmp_path / "ledger.db"
    before = store.init(db)
    registration = tmp_path / "private-panel.json"
    if content is not None:
        registration.write_bytes(content)
    assert (
        main(["ledger", "enroll-low", "--ledger", str(db), "--registration", str(registration)])
        == 3
    )
    output = capsys.readouterr()
    assert not output.out and "shadow registration" in output.err
    assert "private-" not in output.err and str(tmp_path) not in output.err
    assert store.verify(db) == before


def test_redact_corrupt_pins(bank: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with closing(sqlite3.connect(bank)) as db, db:
        db.execute("UPDATE low_pins SET data=?", (b'{"private-batch":"private-task"}',))
    assert main(["ledger", "verify", "--ledger", str(bank)]) == 3
    output = capsys.readouterr()
    assert "invalid shadow registration" in output.err and "private-" not in output.err


def test_no_migration_or_downgrade(tmp_path: Path) -> None:
    db = tmp_path / "db"
    data = pins(db)
    with pytest.raises(ValueError, match="stream"):
        store.enroll(db, data.model_copy(update={"stream": "d" * 64}))
    with pytest.raises(ValueError, match="enrollment"), store.reservation(db, "low", low=True):
        pytest.fail()
    with store.reservation(db, "ordinary") as ticket:
        ticket.settle("ERROR")
    with pytest.raises(ValueError, match="empty"):
        store.enroll(db, data)


def test_uncertain_campaign_never_mints_credit(bank: Path) -> None:
    with pytest.raises(ValueError, match="enrollment"), store.reservation(bank, "old"):
        pytest.fail()
    with pytest.raises(ValueError, match="enrollment"), store.reservation(bank, "cap", 3, low=True):
        pytest.fail()
    with store.reservation(bank, "one", low=True) as ticket:
        assert ticket.opening and ticket.opening.deadline == 9
        assert ticket.limit == 19
        ticket.attempt()
        with pytest.raises(ValueError, match="vote"):
            ticket.settle("INCONCLUSIVE", "c" * 64)
    assert store.receipt(bank, "one")["charged"] == 19
    assert store.verify(bank)["halted"] is True
    with pytest.raises(ValueError, match="halted"), store.reservation(bank, "next", low=True):
        pytest.fail()


def test_only_observed_errors_can_vote(bank: Path) -> None:
    with store.reservation(bank, "case", low=True) as ticket:
        for _ in range(5):
            ticket.attempt()
        with pytest.raises(ValueError, match="vote"):
            ticket.settle("ERROR", vote=(False, False))
        with pytest.raises(ValueError, match="vote"):
            ticket.settle("ERROR", "f" * 64, vote=(True, True))
        # A complete two-round error can report missing outcomes, never a quiet prefix.
        ticket.settle("ERROR", "f" * 64, vote=(False, False))
    assert store.verify(bank)["halted"] is False
    with store.reservation(bank, "later", low=True) as ticket:
        assert ticket.opening and ticket.opening.quiet == (False,)
        for _ in range(7):
            ticket.attempt()
        ticket.settle("ERROR", "f" * 64, vote=(True, True))
    assert store.verify(bank)["balance"] == 0


def test_replay_rejects_impossible_credit_and_genesis(bank: Path) -> None:
    with store.reservation(bank, "first", low=True) as ticket:
        start = ticket.opening
        assert start and start.deadline == 9
        for forged in (
            {"opening_credit": 60},
            {"previous_receipt_sha256": "a" * 64},
        ):
            with pytest.raises(ValueError, match="opening"):
                start.model_copy(update=forged).plan()
        for _ in range(3):
            ticket.attempt()
        ticket.settle("PASS", "a" * 64, vote=(False, False))

    with store.reservation(bank, "second", low=True) as ticket:
        later = ticket.opening
        assert later and later.opening_credit == 17
        assert later.plan()["deadline"] == 18
        for forged in (
            {"opening_credit": 18},
            {"previous_receipt_sha256": start.previous_receipt_sha256},
            {"quiet": (True,)},
        ):
            with pytest.raises(ValueError, match="opening"):
                later.model_copy(update=forged).plan()
        ticket.settle("ERROR")


def test_genesis_to_full_bank_and_tamper(bank: Path) -> None:
    for i in range(62):
        with store.reservation(bank, str(i), low=True) as ticket:
            opening = ticket.opening
            assert opening and opening.completed == i
            assert opening.opening_credit == min(i * 15, 60)
            assert len(opening.stable) == min(56, i) and len(opening.quiet) == min(16, i)
            if i >= 8:
                assert opening.plan()["route"] == "direct"
            for _ in range(5):
                ticket.attempt()
            ticket.settle("PASS", "a" * 64, vote=(True, True))
    assert store.verify(bank)["count"] == 62
    with closing(sqlite3.connect(bank)) as db, db:
        db.execute("UPDATE low_log SET stable=0 WHERE sequence=1")
    with pytest.raises(ValueError, match="vote"):
        store.verify(bank)


@pytest.mark.parametrize(
    "extra",
    [
        [],
        ["--provenance", "--max-rounds", "12"],
        ["--provenance", "--floor", "1/2"],
        ["--provenance", "--max-launches", "5"],
        ["--provenance", "--cluster", "round"],
    ],
)
def test_reject_unsupported_before_admission(bank: Path, extra: list[str]) -> None:
    assert (
        main(
            [
                "check-change",
                "--baseline",
                "a {out}",
                "--candidate",
                "b {out}",
                "--rule",
                "low-disagreement",
                "--margin",
                "1/50",
                "--format",
                "jsonl",
                "--ledger",
                str(bank),
                "--campaign-id",
                "id",
                *extra,
            ]
        )
        == 3
    )
    assert store.verify(bank)["count"] == 0


class Synthetic(Campaign):
    """Substitute only I/O that needs POSIX descriptors and actual child processes."""

    candidate: OutcomeValue = "pass"

    def verify(self) -> None:
        assert all(f.read_bytes() == data for f, data in self.registration.items())

    def launch(self, arm: Arm, number: int) -> LaunchResult:
        assert self.tasks and self.tracker
        folder = self.root / f"round-{number:03d}"
        folder.mkdir(exist_ok=True)
        self.tracker.record_launch(None)
        value: OutcomeValue = "pass" if arm == "baseline" else self.candidate
        path = folder / f"{arm}.snapshot.jsonl"
        raw = b"".join(
            canonical_json(dict(task_id=t, outcome=value)) + b"\n" for t in sorted(self.tasks)
        )
        path.write_bytes(raw)
        (folder / f"{arm}.exit").write_bytes(b"0\n")
        return CapturedResult(path, path, hash_bytes(raw)), {t: value for t in self.tasks}


@pytest.mark.parametrize(("candidate", "expected"), [("pass", 0), ("fail", 1), ("error", 3)])
def test_paid_execution_and_replay(
    bank: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    candidate: OutcomeValue,
    expected: int,
) -> None:
    if os.name != "posix":

        def read(root: Path, name: str):
            return (root / name).open("rb")

        monkeypatch.setattr(change_manifest, "_open_file", read)

        # NTFS cannot atomically replace a directory. Only emulate this syscall
        # inside the fixture. The POSIX-only command test exercises real rename.
        def publish(stage: Path, target: Path) -> Path:
            assert target == tmp_path / "out" and stage.parent == tmp_path
            target.rmdir()
            return stage.rename(target)

        monkeypatch.setattr(Path, "replace", publish)

    tasks = [f"private-{i:03d}" for i in range(100)]
    base, other = "old {out}", "new {out}"

    def execute(root: Path, tracker: BudgetTracker, destination: Path) -> tuple[int, str]:
        assert tracker.opening and not any(destination.iterdir())
        campaign = Synthetic(root, {}, "jsonl", 5.0, tracker)
        campaign.candidate = candidate
        environment = build_provenance(
            templates=[base, other], fmt="jsonl", git=None, env={}, now=datetime.now(UTC)
        )
        campaign.register("provenance.json", json.dumps(environment))
        (root / "discovery").mkdir()
        raw = b"".join(canonical_json(dict(task_id=task, outcome="pass")) + b"\n" for task in tasks)
        tracker.start()
        tracker.record_launch(None)
        (root / "discovery/baseline.snapshot.jsonl").write_bytes(raw)
        (root / "discovery/baseline.exit").write_bytes(b"0\n")
        lines: list[str] = []
        code = low_campaign.run(
            campaign, tasks, hash_bytes(raw), base, other, "1/50", lines.append, tracker.opening
        )
        lines.append("Budget summary: " + json.dumps(tracker.summary()))
        path = root / "verdict.txt"
        path.write_bytes(("\n".join(lines) + "\n").encode())
        digest = change_manifest.write_manifest(
            root,
            verdict_line=next(s for s in lines if s.startswith("VERDICT:")),
            stop_reason=campaign.stop_reason,
        )
        path.write_bytes(path.read_bytes() + digest.encode() + b"\n")
        return code, digest

    root = tmp_path / "out"
    assert run_with_ledger(bank, "case", Budget(), str(root), execute, low=True) == expected
    report, counts = verified_report(root, redact_task_ids=True)
    assert isinstance(report, ShadowReport) and report.rule == "low-disagreement"
    assert report.deadline == 9 and report.cap == 20 and report.policy_sha256 == "4" * 64
    assert report.exit_code == expected and len(counts) == 100
    assert all("private" not in task for task, _, _ in counts)
    receipt = store.receipt(bank, "case")
    assert receipt["attempts"] == 1 + 2 * report.rounds and receipt["limit"] == 19
    assert store.verify(bank)["balance"] == (0 if expected == 3 else 19 - 2 * report.rounds)
    manifest = change_manifest.verify_manifest(root)
    plan = json.loads(manifest.evidence["plan.json"])
    assert plan["deadline"] == 9 and plan["max_rounds"] == 20 and plan["route"] == "local"
    # Resealing a tampered prefix must fail even when file hashes are refreshed.
    path = root / "round-001/decision.json"
    record = json.loads(path.read_bytes())
    record["terminal"] = not record["terminal"]
    path.write_bytes(canonical_json(record) + b"\n")
    (root / "manifest.json").unlink()
    (root / "verdict.txt").write_bytes(manifest.evidence["verdict.txt"])
    digest = change_manifest.write_manifest(
        root, verdict_line=manifest.verdict_line, stop_reason=manifest.stop_reason
    )
    with (root / "verdict.txt").open("ab") as output:
        output.write(digest.encode() + b"\n")
    with pytest.raises(ValueError, match="decision"):
        verified_report(root)


@pytest.mark.skipif(os.name != "posix", reason="requires the real POSIX launch boundary")
def test_posix_command(bank: Path, tmp_path: Path) -> None:
    script = tmp_path / "agent.py"
    script.write_text(
        "import json,sys\nwith open(sys.argv[1],'w') as f:\n"
        " for i in range(100): print(json.dumps(dict(task_id=str(i),"
        "outcome=sys.argv[2])),file=f)\n"
    )
    cmd = shlex.join([sys.executable, str(script), "{out}"])
    root = tmp_path / "out"
    assert (
        main(
            [
                "check-change",
                "--rule",
                "low-disagreement",
                "--ledger",
                str(bank),
                "--campaign-id",
                "actual",
                "--margin",
                "1/50",
                "--format",
                "jsonl",
                "--provenance",
                "--baseline",
                cmd + " pass",
                "--candidate",
                cmd + " fail",
                "--out-dir",
                str(root),
            ]
        )
        == 1
    )
    assert verified_report(root)[0].verdict == "BLOCK"


def test_crash_recovery_charges_open_deadline(bank: Path) -> None:
    body = """
from pathlib import Path
import os,sys
from arci.launch_store import reservation
with reservation(Path(sys.argv[1]),'interrupted',low=True) as ticket:
    ticket.attempt()
    os._exit(23)
"""
    process = subprocess.run([sys.executable, "-B", "-c", body, str(bank)], timeout=30)
    assert process.returncode == 23
    assert store.status(bank)["pending"] is not None
    with pytest.raises(ValueError, match="pending"), store.reservation(bank, "racing", low=True):
        pytest.fail()
    recovered = store.recover(bank, "interrupted")
    assert recovered["attempts"] == 1 and recovered["charged"] == 19
    assert recovered["verdict"] == "RECOVERED"
    assert store.verify(bank)["halted"] is True
    with pytest.raises(ValueError):
        store.recover(bank, "interrupted")


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE state SET policy='arci-launch-ledger/1'",
        "UPDATE low_log SET admission='changed'",
        "UPDATE low_pins SET data=x'3132'",
    ],
)
def test_in_flight_drift_prevents_next_dispatch(bank: Path, mutation: str) -> None:
    with pytest.raises(ValueError), store.reservation(bank, "changed", low=True) as ticket:
        with closing(sqlite3.connect(bank)) as db, db:
            db.execute(mutation)
        ticket.attempt()
        pytest.fail("debit accepted after mutation")
    with closing(sqlite3.connect(bank)) as db:
        assert db.execute("SELECT attempts FROM receipts").fetchone() == (0,)
    with pytest.raises(ValueError):
        store.verify(bank)
