"""Paired v2 wave chains, slot timing and conservative exact replay."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import signal
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

import pytest

from arci import paired_change_journal as audit
from arci import paired_change_launch as launcher
from arci.change import LaunchCancellation, confirm_group_stopped
from arci.change_tuned import TunedState
from arci.paired_change_journal import Abort, Dispatch, Journal, Receipt
from arci.paired_change_launch import WORKER_BOOTSTRAP, Commands, parse_dispatch
from arci.paired_change_records import (
    NANO,
    Assignments,
    Design,
    Registration,
    Round,
    Status,
    operational_status,
)
from arci.schema import Verdict
from bench import research_paired as paired
from tests.unit.paired_change.test_experiment import COMMANDS, TASKS, generate, store

V2 = Literal["centered", "centered-v2"]
NATIVE = pytest.mark.skipif(
    os.name != "posix", reason="POSIX process group and exit observer required"
)


def options(path: Path, *, rule: V2 = "centered", limit: int = 5) -> argparse.Namespace:
    tasks = path / "tasks.json"
    tasks.write_text(json.dumps(TASKS[::-1]))
    return argparse.Namespace(
        tasks=str(tasks),
        out_dir=str(path / "trial"),
        baseline="grade old {task}",
        candidate="grade new {task}",
        rule=rule,
        margin=".02",
        baseline_reference=".8",
        pairs_per_wave=8,
        max_launches=limit,
        window_ms=4000,
        timeout_ms=2000,
        max_skew_ms=100,
    )


def simulation(
    path: Path, monkeypatch: pytest.MonkeyPatch, *, rule: V2 = "centered", fail: bool = False
) -> None:
    opts = options(path, rule=rule)
    root = Path(opts.out_dir)
    now = 0

    def collect(
        d: Design,
        tape: Assignments,
        commands: Commands,
        number: int,
        previous: str,
        *,
        journal: Journal,
    ) -> Round:
        nonlocal now
        assert commands.tasks == TASKS and d.journaled
        partial: dict[int, tuple[Status, Status]] = {
            0: ("pass", "fail"),
            1: ("pass", "fail"),
            2: ("fail", "pass"),
            3: ("fail", "pass"),
            4: ("timeout", "pass"),
            5: ("fail", "error"),
            6: ("error", "error"),
            7: ("error", "fail"),
        }
        sample = generate(d, tape, number, previous, changes=partial)
        for first in range(0, d.tasks, d.pairs_per_wave):
            target = d.target(sample.first_target_ns, first)
            now = target - 100 * NANO
            journal.begin(first, target)
            assert (root / audit.wave_name(number, first, "intent")).is_file()
            for slot in sample.attempts[2 * first : 2 * (first + d.pairs_per_wave)]:
                journal.observed.append(
                    Dispatch(
                        attempt=slot,
                        evaluator_ns=slot.started_ns + 1,
                        dispatch_ns=slot.started_ns + 2,
                    )
                )
                if fail and first == 8:
                    raise OSError("injected after partial wave")
            journal.complete(target)
        return Round.create(
            schema_version="arci-paired-round/2",
            number=number,
            previous_sha256=journal.previous,
            first_target_ns=sample.first_target_ns,
            attempts=sample.attempts,
        )

    monkeypatch.setattr(paired, "require_posix", lambda: None)
    monkeypatch.setattr(paired, "launch_round", collect)
    monkeypatch.setattr(audit, "time", SimpleNamespace(monotonic_ns=lambda: now))
    result = paired.run(opts)
    assert result.schema_version == "arci-paired-decision/2"
    assert result.exit_code == 2 and result.stop_reason == "budget"
    assert len(result.history) == 2 and result.task_runs == 400
    assert result.history[-1].errored_arms == 10
    assert paired.verify(root) == result
    rows = [Round.model_validate_json((root / f"round-{i:02d}.json").read_bytes()) for i in (1, 2)]
    health = operational_status(result, rows)
    assert health.validate_seal() and not health.clear
    assert (health.baseline_timeouts, health.candidate_timeouts) == (2, 0)
    assert (health.baseline_errors, health.candidate_errors) == (4, 4)
    with pytest.raises(ValueError):
        operational_status(result, rows[1:])
    reg = Registration.model_validate_json((root / "registration.json").read_bytes())
    assert reg.schema_version == "arci-paired-registration/2" and reg.design.rule == rule
    state = TunedState(reg.design.policy())
    for look in result.history:
        assert look == state.advance_pairs(
            [(1, 0), (1, 0), (0, 1), (0, 1), (None, 1), (0, None), (None, None), (None, 0)]
            + [(1, 1)] * 92
        )


@pytest.mark.parametrize("rule", ["centered", "centered-v2"])
def test_journal_full_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rule: V2) -> None:
    simulation(tmp_path, monkeypatch, rule=rule)
    root = tmp_path / "trial"
    assert len(list(root.glob("wave-*"))) == 52
    assert paired.main(["verify", str(root)]) == 2
    assert all(b"task-001" not in p.read_bytes() for p in root.iterdir())


@pytest.mark.parametrize(
    "tamper", ["missing", "duplicate", "altered", "early", "late", "downgrade", "unexpected"]
)
def test_wave_receipt_tamper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tamper: str) -> None:
    simulation(tmp_path, monkeypatch)
    root = tmp_path / "trial"
    path = root / "wave-01-000-receipt.json"
    receipt = Receipt.model_validate_json(path.read_bytes())
    if tamper == "missing":
        path.unlink()
    elif tamper == "duplicate":
        path.write_bytes((root / "wave-01-008-receipt.json").read_bytes())
    elif tamper == "unexpected":
        (root / "abort.json").write_bytes(b"{}")
    elif tamper == "downgrade":
        reg = root / "registration.json"
        data = json.loads(reg.read_bytes())
        data["schema_version"] = "arci-paired-registration/1"
        del data["record_sha256"]
        store(reg, Registration.create(**data))
    else:
        entry = receipt.slots[0]
        if tamper == "altered":
            entry = entry.model_copy(
                update={"attempt": entry.attempt.model_copy(update={"status": "error"})}
            )
        elif tamper == "early":
            entry = entry.model_copy(update={"evaluator_ns": entry.attempt.started_ns - 1})
        else:
            entry = entry.model_copy(update={"dispatch_ns": entry.attempt.ended_ns + 1})
        data = receipt.model_dump(exclude={"record_sha256", "slots"})
        store(path, Receipt.create(**data, slots=(entry, *receipt.slots[1:])))
    assert paired.main(["verify", str(root)]) == 3


def test_aborted_wave_preserves_pending_slots_and_partial_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(OSError, match="injected"):
        simulation(tmp_path, monkeypatch, fail=True)
    root = tmp_path / "trial"
    record = Abort.model_validate_json((root / "abort.json").read_bytes())
    assert record.validate_seal() and record.pending_slots == 16 and len(record.observed) == 1
    assert (
        record.previous_sha256
        == json.loads((root / "wave-01-008-intent.json").read_bytes())["record_sha256"]
    )
    assert (root / "wave-01-000-receipt.json").is_file()
    assert not (root / "wave-01-008-receipt.json").exists()
    assert not (root / "decision.json").exists()
    assert paired.main(["verify", str(root)]) == 3
    with pytest.raises(FileExistsError):
        paired.run(options(tmp_path))


@pytest.mark.parametrize("first", [54, 55])
def test_centered_collapse_veto_on_first_round_only(first: int) -> None:
    reg, tape = paired.register(
        COMMANDS,
        rule="centered",
        margin=".02",
        baseline_reference=".80",
        max_launches=41,
        pairs_per_wave=4,
        window_ms=4000,
        timeout_ms=2000,
        max_skew_ms=100,
    )
    evidence = paired.Evidence(reg, tape)
    for i in range(1, 21):
        row = generate(reg.design, tape, i, evidence.previous, successes=first if i == 1 else 55)
        with pytest.raises(ValueError):
            evidence.add(row)
        data = row.model_dump(exclude={"record_sha256", "schema_version"})
        evidence.add(
            Round.create(**data, schema_version="arci-paired-round/2"),
            verified_journal=evidence.previous,
        )
        if evidence.stop_reason:
            break
    result = evidence.decision()
    assert result.conditional_result == (Verdict.PASS if first == 55 else Verdict.INCONCLUSIVE)
    assert result.exit_code == 2


@pytest.mark.parametrize(
    "payload",
    [b"pass\n", b"1\npass\n", b"-1\n2\npass\n", b"", b"7" * 23 + b"\n2\nerror"],
)
def test_invalid_dispatch_lines(payload: bytes) -> None:
    with pytest.raises(ValueError, match="timestamp"):
        parse_dispatch(payload)
    assert parse_dispatch(b"12\n13\npass\n") == (12, 13, b"pass\n")


def native_options(path: Path, mode: str) -> argparse.Namespace:
    opts = options(path)
    fixture = Path(__file__).with_name("grade_v2_fixture.py").resolve()
    opts.baseline = opts.candidate = shlex.join(
        [sys.executable, "-I", "-S", str(fixture), mode, "{task}"]
    )
    opts.pairs_per_wave = 20
    opts.window_ms = 5200
    opts.timeout_ms = 1200
    opts.max_skew_ms = 1500
    return opts


def test_prewarm_requires_common_evaluator(tmp_path: Path) -> None:
    one = ("@prewarm", str(tmp_path / "one.py"), "{task}")
    for other in (("grade", "{task}"), ("@prewarm", str(tmp_path / "two.py"), "{task}")):
        with pytest.raises(ValueError, match="common"):
            Commands(TASKS, one, other)
    relative = ("@prewarm", "relative.py", "{task}")
    with pytest.raises(ValueError, match="common"):
        Commands(TASKS, relative, relative)


@pytest.mark.parametrize("gate", [b"G", b"N", b""])
def test_prewarm_assignment_stays_private_until_release(tmp_path: Path, gate: bytes) -> None:
    script = tmp_path / "probe.py"
    script.write_text(
        "import os, sys, time\n"
        "assert 'ARCI_CHANGE_ARM' not in os.environ and len(sys.argv) == 1\n"
        "def main():\n"
        "    assert sys.argv[1:] == ['task-001'] and os.environ['ARCI_CHANGE_ARM'] == 'candidate'\n"
        "    sys.stdout.reconfigure(newline='\\n')\n"
        "    print(time.monotonic_ns(), time.monotonic_ns(), 'pass', sep='\\n')\n"
    )
    harness = "import os, sys\nsys.argv.insert(1, str(os.dup(0)))\n"
    data = json.dumps(["candidate", ["@prewarm", str(script), "task-001"]]).encode()
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", harness + WORKER_BOOTSTRAP, str(script)],
        input=gate + (data if gate == b"G" else b""),
        capture_output=True,
        check=False,
        timeout=15,
        env={k: v for k, v in os.environ.items() if k != "ARCI_CHANGE_ARM"},
    )
    assert result.stdout.startswith(b"R")
    if gate == b"G":
        start, _, status = result.stdout[1:].partition(b"\n")
        entered, dispatch, grade = parse_dispatch(status)
        assert (
            result.returncode == 0
            and int(start) <= entered <= dispatch
            and grade.strip() == b"pass"
        )
    else:
        assert result.returncode == 74 and result.stdout == b"R"


@NATIVE
def test_prewarmed_default_dispatch(tmp_path: Path) -> None:
    opts = options(tmp_path)
    fixture = Path(__file__).with_name("grade_v2_fixture.py").resolve()
    cmd = shlex.join(["@prewarm", str(fixture), "pass", "{task}"])
    assert (
        paired.main(
            [
                "run",
                "--tasks",
                opts.tasks,
                "--out-dir",
                opts.out_dir,
                "--baseline",
                cmd,
                "--candidate",
                cmd,
                "--margin",
                ".02",
                "--rule",
                "centered-v2",
                "--baseline-reference",
                ".8",
                "--max-launches",
                "3",
            ]
        )
        == 2
    )
    root = Path(opts.out_dir)
    d = Registration.model_validate_json((root / "registration.json").read_bytes()).design
    assert (d.pairs_per_wave, d.window_ms, d.timeout_ms, d.max_skew_ms) == (8, 4000, 2000, 100)
    assert len(list(root.glob("*-receipt.json"))) == 13
    result = paired.verify(root)
    row = Round.model_validate_json((root / "round-01.json").read_bytes())
    assert result.task_runs == 200 and result.history[-1].ties == 100
    assert operational_status(result, [row]).clear


@NATIVE
def test_two_native_rounds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARENT_ONLY", "must not leak")
    result = paired.run(native_options(tmp_path, "pass"))
    assert len(result.history) == 2 and result.history[-1].ties == 200
    assert result.stop_reason == "budget" and result.exit_code == 2
    assert paired.verify(tmp_path / "trial") == result


@NATIVE
@pytest.mark.parametrize("mode", ["oversized", "missing", "bad_status", "late"])
def test_native_dispatch_aborts(tmp_path: Path, mode: str) -> None:
    opts = native_options(tmp_path, mode)
    opts.pairs_per_wave = 1
    with pytest.raises(ValueError):
        paired.run(opts)
    root = Path(opts.out_dir)
    assert (root / "abort.json").is_file() and not (root / "round-01.json").exists()
    assert (root / "wave-01-000-intent.json").is_file()
    assert not (root / "wave-01-000-receipt.json").exists()


@NATIVE
@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize("released", [True, False])
def test_interrupted_release_wave(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sig: int, released: bool
) -> None:
    opts = native_options(tmp_path, "wait")
    opts.pairs_per_wave = 1
    launch = launcher.release_wave

    def interrupt(
        slots: list[launcher.Slot], gate: int, target: int, cancel: LaunchCancellation, latest: int
    ) -> int:
        if not released:
            os.kill(os.getpid(), sig)
        stamp = launch(slots, gate, target, cancel, latest)
        os.kill(os.getpid(), sig)
        return stamp

    monkeypatch.setattr(launcher, "release_wave", interrupt)
    with pytest.raises(ValueError):
        paired.run(opts)
    root = Path(opts.out_dir)
    assert (root / "abort.json").is_file() and not (root / "decision.json").exists()


@NATIVE
@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_interrupt_during_slot_preparation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sig: int
) -> None:
    opts = native_options(tmp_path, "pass")
    opts.pairs_per_wave = 1
    started = Journal.begin

    def interrupt(self: Journal, first: int, target: int) -> None:
        started(self, first, target)
        os.kill(os.getpid(), sig)

    monkeypatch.setattr(Journal, "begin", interrupt)
    with pytest.raises(ValueError, match="preparation"):
        paired.run(opts)
    root = Path(opts.out_dir)
    record = Abort.model_validate_json((root / "abort.json").read_bytes())
    assert record.pending_slots == 2 and not record.observed
    assert not (root / "wave-01-000-receipt.json").exists()


@NATIVE
def test_deadline_records_both_timeouts_and_stops_descendants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opts = native_options(tmp_path, "tree")
    opts.baseline = opts.candidate = opts.baseline + " " + shlex.quote(str(tmp_path))
    opts.pairs_per_wave = 1
    complete = Journal.complete

    def first_only(self: Journal, release_ns: int) -> None:
        complete(self, release_ns)
        raise ValueError("end fixture after first receipt")

    monkeypatch.setattr(Journal, "complete", first_only)
    with pytest.raises(ValueError, match="end fixture"):
        paired.run(opts)
    root = Path(opts.out_dir)
    receipt = Receipt.model_validate_json((root / "wave-01-000-receipt.json").read_bytes())
    assert [s.attempt.status for s in receipt.slots] == ["timeout", "timeout"]
    for lane in (0, 1):
        leader, child = map(int, (tmp_path / f"tree-{lane}").read_text().split())
        assert leader != child
        confirm_group_stopped(leader)
    assert (root / "abort.json").is_file()
    assert not (root / "wave-01-001-intent.json").exists()


@NATIVE
@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_interrupt_during_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sig: int
) -> None:
    opts = native_options(tmp_path, "pass")
    opts.pairs_per_wave = 1
    stop = launcher.signal_group
    groups: list[int] = []

    def interrupt(child: subprocess.Popen[bytes]) -> None:
        if not groups:
            os.kill(os.getpid(), sig)
        groups.append(child.pid)
        stop(child)

    monkeypatch.setattr(launcher, "signal_group", interrupt)
    with pytest.raises(ValueError, match="interrupted"):
        paired.run(opts)
    assert len(groups) == 2
    for group in groups:
        confirm_group_stopped(group)
    root = Path(opts.out_dir)
    assert (root / "abort.json").is_file() and not (root / "decision.json").exists()


@pytest.mark.parametrize(
    ("payload", "end", "expected"),
    [
        (b"10\n11\n12\npass\n", 13, "pass"),
        (b"10\n11\n12\nfail", 13, "fail"),
        (b"10\n11\n12\nerror", 13, "error"),
        (b"10\n11\n12\n", 20, "timeout"),
        (b"10\n11\n12\npass\nextra\n", 13, None),
        (b"10\n11\n12\n" + b"x" * 128, 13, None),
        (b"10\n", 20, None),
    ],
)
def test_worker_dispatch_contract(payload: bytes, end: int, expected: str | None) -> None:
    registration, _ = paired.register(
        COMMANDS,
        rule="centered",
        margin=".02",
        baseline_reference=".80",
        max_launches=3,
        pairs_per_wave=1,
        window_ms=4000,
        timeout_ms=2000,
        max_skew_ms=100,
    )
    design = registration.design
    journal = Journal(design, 1, registration.record_sha256, 0, lambda name, item: None)
    with subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-S",
            "-c",
            "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as child:
        assert child.stdout is not None and child.stdin is not None
        with child.stdin as writer:
            writer.write(payload)
        child.wait(timeout=10)
        slot = launcher.Slot(
            child, child.stdout.fileno(), 0, 0, "baseline", ended_ns=end, owns_pid=False
        )
        if expected is None:
            with pytest.raises(ValueError):
                slot.receipt(design, 20, journal)
            assert not journal.observed
        else:
            record = slot.receipt(design, 20, journal)
            assert record.status == expected
            assert journal.observed == [Dispatch(attempt=record, evaluator_ns=11, dispatch_ns=12)]
