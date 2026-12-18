"""Launch ledger management, admission and fail-closed publication."""

import hashlib
import json
import os
import signal
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest

from arci import launch_store, ledger_cli
from arci.change_budget import Budget, BudgetTracker
from arci.change_manifest import ManifestCheck
from arci.change_report import verified_report
from arci.cli import main

RUNNER = pytest.mark.skipif(os.name != "posix", reason="check-change needs a POSIX runner")


def test_commands(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "private.sqlite"
    for action in ("init", "status", "verify"):
        assert main(["ledger", action, "--ledger", str(path)]) == 0
        line = capsys.readouterr().out
        assert path.name not in line
        assert json.loads(line) == launch_store.status(path)
    args = ["--ledger", str(path)]
    assert main(["ledger", "init", *args]) == 3
    assert main(["ledger", "status", *args, *args]) == 3
    assert main(["ledger", "recover", *args]) == 3
    for action in ("verify", "recover"):
        assert main(["ledger", action, *args, "--campaign-id", "private-id"]) == 3
        assert "private-id" not in "".join(capsys.readouterr())
    assert launch_store.verify(path)["count"] == 0


def test_invalid_options_do_not_admit(tmp_path: Path) -> None:
    path = tmp_path / "ledger"
    root = tmp_path / "campaign"
    initial = launch_store.init(path)
    args = [
        "check-change",
        "--baseline",
        "nonexistent {out}",
        "--candidate",
        "nonexistent {out}",
        "--out-dir",
        str(root),
    ]
    ledger = ["--ledger", str(path)]
    identity = ["--campaign-id", "new"]
    assert main([*args, *ledger]) == 3
    assert main([*args, *identity]) == 3
    assert main([*args, *ledger, "--campaign-id", ""]) == 3
    for extra in (
        ledger,
        identity,
        ["--example"],
        ["--plan-only"],
        ["--same"],
        ["--max-launches", "0"],
        ["--margin", "0"],
        ["--timeout-seconds", "0"],
    ):
        assert main([*args, *ledger, *identity, *extra]) == 3
    assert not root.exists()
    assert launch_store.verify(path) == initial


def test_durable_attempt_precedes_launch_even_on_denial() -> None:
    counts: list[object] = []

    def debit() -> None:
        counts.append(tracker.summary()["launches"])
        if len(counts) > 1:
            raise OSError("could not commit")

    tracker = BudgetTracker(Budget(max_launches=3), before_launch=debit)
    tracker.start()
    tracker.begin_launch()
    with pytest.raises(OSError, match="commit"):
        tracker.begin_launch()
    assert counts == [0, 1]
    assert tracker.summary()["launches"] == 1


def test_output_setup_failure_charges_zero_attempts(tmp_path: Path) -> None:
    path = tmp_path / "ledger"
    launch_store.init(path)
    with launch_store.reservation(path, "prior") as prior:
        for _ in range(3):
            prior.attempt()
        prior.settle("BLOCK", "a" * 64)

    def unexpected(stage: Path, tracker: BudgetTracker, destination: Path) -> tuple[int, None]:
        pytest.fail("worker launched with an invalid destination")

    obstruction = tmp_path / "file"
    obstruction.touch()
    with pytest.raises(OSError):
        ledger_cli.run_with_ledger(
            path, "second", Budget(), str(obstruction / "result"), unexpected
        )
    assert launch_store.verify(path)["balance"] == 17
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "SELECT attempts,charged,verdict FROM receipts WHERE sequence=2"
        ).fetchone() == (0, 0, "ERROR")


@pytest.mark.parametrize("code", [3, 130])
def test_incomplete_finalization_charges_known_attempts(
    tmp_path: Path, code: int, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "ledger"
    launch_store.init(path)
    with launch_store.reservation(path, "prior") as prior:
        for _ in range(3):
            prior.attempt()
        prior.settle("BLOCK", "a" * 64)
    dest = tmp_path / "evidence"

    def execute(stage: Path, tracker: BudgetTracker, destination: Path) -> tuple[int, None]:
        assert destination == dest and stage != dest
        tracker.start()
        assert tracker.budget.max_launches == 37
        for _ in range(22):
            tracker.record_launch(None)
        (stage / "verdict.txt").write_text("provisional PASS")
        return code, None

    assert ledger_cli.run_with_ledger(path, "second", Budget(), str(dest), execute) == code
    assert not any(dest.iterdir())
    output = capsys.readouterr()
    assert "PASS" not in "".join(output)
    receipt = json.loads(output.out.removeprefix("Launch ledger receipt: "))
    assert receipt["charged"] == receipt["attempts"] == 22 and receipt["manifest_sha256"] is None
    assert receipt["verdict"] == ("ERROR" if code == 3 else "CANCELLED")
    assert launch_store.verify(path)["balance"] == 15


@pytest.mark.parametrize(
    "fault", ["missing", "digest", "attempts", "limit", "code", "path", "transcript", "settle"]
)
def test_bad_evidence_or_uncommitted_settlement_never_publishes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    path = tmp_path / "ledger"
    launch_store.init(path)
    root = tmp_path / "result"
    digest = "c" * 64
    line = "VERDICT: PASS (exit 0)"

    def execute(stage: Path, tracker: BudgetTracker, destination: Path) -> tuple[int, str | None]:
        assert root == destination and not any(root.iterdir())
        if fault == "path":
            (destination / "other").touch()
        tracker.start()
        for _ in range(3):
            tracker.record_launch(None)
        assert not tracker.admit_round()[0]
        (stage / "verdict.txt").write_text(line)
        return 0, None if fault == "missing" else digest

    def verify_manifest(stage: Path, expected_sha256: str) -> ManifestCheck:
        assert expected_sha256 == digest and stage != root
        if fault == "digest":
            raise ValueError("digest mismatch")
        text = line + "\nVERDICT: ERROR (exit 3)" if fault == "transcript" else line
        return ManifestCheck(line, "", {}, {}, {"verdict.txt": text.encode()})

    def replay(stage: Path) -> tuple[SimpleNamespace, tuple[()]]:
        assert stage != root
        budget = SimpleNamespace(
            launches=1 if fault == "attempts" else 3,
            caps={"max_launches": "19" if fault == "limit" else "4"},
        )
        return SimpleNamespace(exit_code=int(fault == "code"), verdict="PASS", budget=budget), ()

    def fail_settlement(ticket: launch_store.Ticket, verdict: str, manifest_sha256: str) -> None:
        assert fault == "settle" and ticket.attempts == 3 and verdict == "PASS"
        assert manifest_sha256 == digest
        raise OSError("commit failed")

    monkeypatch.setattr(ledger_cli, "verify_manifest", verify_manifest)
    monkeypatch.setattr(ledger_cli, "verified_report", replay)
    monkeypatch.setattr(launch_store.Ticket, "settle", fail_settlement)
    with pytest.raises((ValueError, OSError)):
        ledger_cli.run_with_ledger(path, "a", Budget(max_launches=4), str(root), execute)
    assert not (root / "verdict.txt").exists()
    assert "PASS" not in "".join(capsys.readouterr())
    assert launch_store.verify(path)["balance"] == 0
    assert launch_store.verify(path)["count"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        ledger_cli.run_with_ledger(path, "a", Budget(), str(root), execute)


@RUNNER
@pytest.mark.parametrize(
    ("candidate", "options", "code", "attempts", "limit", "balance"),
    [
        ("old", [], 0, 9, 19, 11),
        ("new", [], 1, 3, 19, 17),
        ("old", ["--max-launches", "6"], 2, 5, 6, 15),
        ("old", ["--max-minutes", "0"], 2, 1, 19, 0),
        ("old", ["--max-launches", "1"], 2, 1, 1, 0),
        ("old", ["--rule", "interval", "--max-rounds", "20", "--max-launches", "3"], 2, 3, 3, 17),
    ],
)
def test_end_to_end(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    candidate: str,
    options: list[str],
    code: int,
    attempts: int,
    limit: int,
    balance: int,
) -> None:
    from tests.unit.change.test_campaign_integration import fixture

    path = tmp_path / "ledger"
    launch_store.init(path)
    root = tmp_path / "campaign"
    args = ["--ledger", str(path), "--campaign-id", "private-id"]
    assert fixture(root, *args, *options, candidate=candidate) == code
    terminal = capsys.readouterr().out
    heading, _, transcript = terminal.partition("\n")
    assert heading.startswith("Launch ledger receipt: ")
    receipt = json.loads(heading.removeprefix("Launch ledger receipt: "))
    assert "private-id" not in terminal
    assert transcript == (root / "verdict.txt").read_text(encoding="utf-8")
    assert (
        receipt["manifest_sha256"]
        == hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest()
    )
    report, _ = verified_report(root)
    assert report.budget and report.budget.launches == receipt["attempts"] == attempts
    assert report.budget.caps["max_launches"] == str(limit)
    assert receipt["verdict"] == report.verdict
    assert receipt["balance"] == launch_store.verify(path)["balance"] == balance
    assert not list(tmp_path.glob(".arci-pending-*"))
    duplicate = tmp_path / "duplicate"
    assert fixture(duplicate, *args) == 3
    assert not duplicate.exists() and launch_store.verify(path)["count"] == 1


@RUNNER
def test_consecutive_whole_pair_caps(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from tests.unit.change.test_cli import run

    path = tmp_path / "ledger"
    launch_store.init(path)
    for ident, ceiling, balance in (("first", 19, 1), ("second", 21, 0)):
        root = tmp_path / ident
        assert (
            run(
                root,
                "pass",
                "pass",
                "--ledger",
                str(path),
                "--campaign-id",
                ident,
                "--cluster",
                "round",
                # Register a reachable all-ties horizon for whole rounds.
                # Only the outer ledger limits these campaigns to 9 and 10.
                "--max-rounds",
                "200",
            )
            == 2
        )
        report, _ = verified_report(root)
        assert report.budget and report.budget.launches == ceiling
        assert report.rounds == ceiling // 2 and report.budget.reasons == ["launches"]
        assert launch_store.verify(path)["balance"] == balance
        assert len(list(root.glob("*/*.exit"))) == ceiling
        assert f'"charged": {ceiling}' in capsys.readouterr().out


@RUNNER
@pytest.mark.parametrize(
    ("cancel", "exit_code", "verdict"), [(False, 3, "ERROR"), (True, 143, "CANCELLED")]
)
def test_dispatch_is_predebit_and_failed_discovery_never_earns(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cancel: bool,
    exit_code: int,
    verdict: str,
) -> None:
    from tests.unit.change.test_cli import run

    path = tmp_path / "ledger"
    launch_store.init(path)

    def fail(*args: object) -> tuple[int, bool, None]:
        assert launch_store.status(path)["pending"]
        # An independent connection must already see the committed attempt.
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("SELECT attempts,verdict FROM receipts").fetchall() == [
                (1, "PENDING")
            ]
        if cancel:
            handler = signal.getsignal(signal.SIGTERM)
            assert callable(handler)
            handler(signal.SIGTERM, None)
            return -signal.SIGTERM, False, None
        raise OSError("injected process creation failure")

    monkeypatch.setattr("arci.change._execute", fail)
    root = tmp_path / "campaign"
    assert run(root, "pass", "pass", "--ledger", str(path), "--campaign-id", "failed") == exit_code
    receipt = json.loads(
        capsys.readouterr().out.splitlines()[0].removeprefix("Launch ledger receipt: ")
    )
    assert receipt["attempts"] == receipt["charged"] == 1
    assert receipt["verdict"] == verdict and launch_store.verify(path)["balance"] == 0


@RUNNER
@pytest.mark.parametrize("cancel", [False, True])
def test_interruption_during_debit_prevents_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cancel: bool,
) -> None:
    from tests.unit.change.test_cli import run

    path = tmp_path / "ledger"
    root = tmp_path / "result"
    launch_store.init(path)
    attempt = launch_store.Ticket.attempt

    def interrupt(ticket: launch_store.Ticket) -> None:
        attempt(ticket)
        if not cancel:
            raise OSError("lost acknowledgement")
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler)
        handler(signal.SIGTERM, None)

    def unexpected_launch(*args: object) -> None:
        pytest.fail("dispatch proceeded after interruption")

    monkeypatch.setattr(launch_store.Ticket, "attempt", interrupt)
    monkeypatch.setattr("arci.change._execute", unexpected_launch)
    code = run(root, "pass", "pass", "--ledger", str(path), "--campaign-id", "interrupted")
    assert code == (143 if cancel else 3)
    if not cancel:
        assert "ledger attempt count" in capsys.readouterr().out
        assert not any(root.iterdir())
    expected = (1, 1, "CANCELLED") if cancel else (1, 19, "FORFEITED")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT attempts,charged,verdict FROM receipts").fetchall() == [expected]


@RUNNER
@pytest.mark.parametrize("cancel", [False, True])
def test_interruption_after_rendered_pass_quarantines_transcript(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cancel: bool,
) -> None:
    from tests.unit.change.test_cli import run

    path = tmp_path / "ledger"
    root = tmp_path / "result"
    launch_store.init(path)

    def interrupt(*args: object) -> None:
        if not cancel:
            raise OSError("injected failure after rendering")
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler)
        handler(signal.SIGTERM, None)

    monkeypatch.setattr("arci.change.task_warning", interrupt)
    code = run(root, "pass", "pass", "--ledger", str(path), "--campaign-id", "render")
    assert code == (143 if cancel else 3)
    assert "PASS" not in "".join(capsys.readouterr())
    assert not any(root.iterdir())
    (staged,) = tmp_path.glob(".arci-pending-*/verdict.txt")
    assert "VERDICT: PASS (exit 0)" in staged.read_text(encoding="utf-8")
    assert launch_store.verify(path)["balance"] == 0


@RUNNER
def test_real_pass_not_exposed_if_commit_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tests.unit.change.test_cli import run

    path = tmp_path / "ledger"
    root = tmp_path / "result"
    launch_store.init(path)
    attempted: list[str] = []

    def fail(ticket: launch_store.Ticket, verdict: str, digest: str) -> None:
        attempted.append(verdict)
        raise OSError("injected settlement failure")

    monkeypatch.setattr(launch_store.Ticket, "settle", fail)
    assert run(root, "pass", "pass", "--ledger", str(path), "--campaign-id", "a") == 3
    assert attempted == ["PASS"]
    assert "PASS" not in "".join(capsys.readouterr())
    assert not any(root.iterdir())
    assert launch_store.verify(path)["balance"] == 0
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT charged,verdict FROM receipts").fetchall() == [(19, "FORFEITED")]
