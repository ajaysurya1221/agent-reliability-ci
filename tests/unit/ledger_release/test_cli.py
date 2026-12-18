"""Receipt recovery, namespace isolation and early budget warnings."""

import json
import os
from fractions import Fraction
from pathlib import Path

import pytest

from arci import launch_store, ledger_cli
from arci.change import ledger_warning
from arci.change_budget import Budget, BudgetTracker
from arci.change_report import verified_report
from arci.change_rule import Design
from arci.cli import main

RUNNER = pytest.mark.skipif(os.name != "posix", reason="check-change needs a POSIX runner")


def test_change_help_explains_the_ledger_scope(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["check-change", "--help"])
    assert stop.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "Opt-in launch budget for shadow use only" in help_text.replace("- ", "-")
    assert "requires --campaign-id and one trusted persistent POSIX runner" in help_text


def test_read_receipt_by_id(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "private.sqlite"
    launch_store.init(db)
    with launch_store.reservation(db, "private-id") as ticket:
        ticket.attempt()
        expected = ticket.settle("CANCELLED")
    with launch_store.reservation(db, "later-id") as ticket:
        ticket.settle("ERROR")
    prior = launch_store.verify(db)
    argv = ["ledger", "receipt", "--ledger", str(db)]
    assert main([*argv, "--campaign-id", "private-id"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == expected
    assert not output.err and db.name not in output.out and "private-id" not in output.out
    for args in ([], ["--campaign-id", "unknown-id"], ["--campaign-id", "private/id"]):
        assert main([*argv, *args]) == 3
        error = capsys.readouterr()
        assert not error.out and "unknown-id" not in error.err and "private/id" not in error.err
    assert launch_store.verify(db) == prior
    with (
        pytest.raises(ValueError, match="duplicate"),
        launch_store.reservation(db, "private-id"),
    ):
        pytest.fail("cancellation reused the campaign ID")


def _unexpected(stage: Path, tracker: BudgetTracker, destination: Path) -> tuple[int, None]:
    pytest.fail("dispatch with a conflicting output path")


@pytest.mark.parametrize("owner", ["", ".owner"])
@pytest.mark.parametrize("suffix", ["", "-journal", "-wal", "-shm"])
def test_reject_reserved_names_before_reservation(tmp_path: Path, owner: str, suffix: str) -> None:
    db = tmp_path / "ledger"
    initial = launch_store.init(db)
    conflict = tmp_path / (db.name + owner + suffix)
    for path in (conflict, conflict / "out", conflict / ".." / "out"):
        with pytest.raises(ValueError, match="conflicts"):
            ledger_cli.run_with_ledger(db, "one", Budget(), str(path), _unexpected)
    assert not conflict.is_dir()
    assert launch_store.verify(db) == initial


@RUNNER
def test_parent_symlink_cannot_hide_sidecar(tmp_path: Path) -> None:
    db = tmp_path / "ledger"
    initial = launch_store.init(db)
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path, target_is_directory=True)
    output = alias / "ledger.owner-journal" / "output"
    with pytest.raises(ValueError, match="conflicts"):
        ledger_cli.run_with_ledger(db, "one", Budget(), str(output), _unexpected)
    assert not output.parent.exists()
    assert launch_store.verify(db) == initial


@pytest.mark.parametrize(
    ("tasks", "limit", "expected"),
    [
        (5, 4, "even if the candidate wins"),
        (5, 5, "with all ties"),
        (5, 19, "with all ties"),
        (5, 21, "with all ties"),
        (5, 33, None),
        (8, 19, "with all ties"),
        (8, 21, None),
        (10, 19, None),
        (20, 19, None),
    ],
)
def test_reachability_uses_whole_pairs_and_excludes_discovery(
    tasks: int, limit: int, expected: str | None
) -> None:
    floors = Design(tasks, Fraction(1, 10), "none").floors(20)
    warning = ledger_warning(limit, floors)
    if expected is None:
        assert warning is None
    else:
        assert warning and expected in warning
        assert f"{(limit - 1) // 2} complete rounds" in warning


@RUNNER
@pytest.mark.parametrize(("candidate", "code"), [("pass", 2), ("fail", 1)])
def test_small_suite_still_runs_and_can_block(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], candidate: str, code: int
) -> None:
    from tests.unit.change.test_cli import run

    db = tmp_path / "ledger"
    launch_store.init(db)
    dest = tmp_path / "campaign"
    args = ["--ledger", str(db), "--campaign-id", "small"]
    assert run(dest, "pass", candidate, *args, n=5) == code
    output = capsys.readouterr()
    assert "PASS is unreachable with all ties" in output.err
    assert output.err.strip() in output.out
    assert output.out.index(output.err.strip()) < output.out.index("arci check-change verdict")
    report, _ = verified_report(dest)
    assert report.exit_code == code and report.rounds == (9 if code == 2 else 3)
    assert launch_store.receipt(db, "small")["charged"] == 1 + 2 * report.rounds


@RUNNER
def test_failed_publication_retrieves_receipt_without_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tests.unit.change.test_cli import run

    db = tmp_path / "ledger"
    launch_store.init(db)
    destination = tmp_path / "campaign"
    original = Path.replace

    def interrupt(source: Path, target: Path) -> Path:
        if target == destination and source.name.startswith(".arci-pending-"):
            raise OSError("injected publication failure")
        return original(source, target)

    monkeypatch.setattr(Path, "replace", interrupt)
    args = ["--ledger", str(db), "--campaign-id", "lost-output"]
    assert run(destination, "pass", "pass", *args) == 3
    assert "VERDICT:" not in "".join(capsys.readouterr())
    assert not any(destination.iterdir())
    prior = launch_store.verify(db)
    assert main(["ledger", "receipt", *args]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["verdict"] == "PASS" and receipt["charged"] == 9
    assert receipt["sha256"] == prior["head_sha256"]
    assert launch_store.verify(db) == prior
    assert run(tmp_path / "second", "pass", "pass", *args) == 3
    assert launch_store.verify(db) == prior
