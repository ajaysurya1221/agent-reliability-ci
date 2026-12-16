"""The experimental runner has a separate commitment, replay and exit contract."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Literal

import pytest

from arci.change_tuned import TunedState
from arci.hashing import canonical_json, hash_record
from arci.paired_change_launch import WORKER_BOOTSTRAP, Commands, parse_command
from arci.paired_change_records import (
    NANO,
    Assignments,
    Attempt,
    Decision,
    Design,
    Evidence,
    Registration,
    Round,
    Status,
)
from arci.schema import Sealed, Verdict
from bench import research_paired as paired

TASKS = tuple(f"task-{i:03}" for i in range(100))
COMMANDS = Commands(TASKS, ("grade", "{task}", "old"), ("grade", "{task}", "new"))


def setup_plan(
    rule: Literal["sparse", "bellman"] = "sparse", limit: int = 41
) -> tuple[Registration, Assignments]:
    return paired.register(
        COMMANDS,
        rule=rule,
        margin=".02",
        baseline_reference=".80",
        max_launches=limit,
        pairs_per_wave=8,
        window_ms=4000,
        timeout_ms=2000,
        max_skew_ms=100,
    )


def generate(
    d: Design,
    tape: Assignments,
    number: int,
    previous: str,
    *,
    successes: int = 100,
    changes: dict[int, tuple[Status, Status]] | None = None,
) -> Round:
    first = number * 100_000 * NANO
    rows: list[Attempt] = []
    for task in range(d.tasks):
        default: Status = "pass" if task < successes else "fail"
        old, new = (changes or {}).get(task, (default, default))
        for index in (0, 1):
            arm = tape.arm(d, number, task, index)
            label = old if arm == "baseline" else new
            t = d.target(first, task)
            rows.append(
                Attempt(
                    task=task,
                    slot=index,
                    worker=2 * (task % d.pairs_per_wave) + index,
                    arm=arm,
                    command_sha256=d.command_hash(arm),
                    started_ns=t + index * NANO,
                    ended_ns=t + (2100 if label == "timeout" else 3) * NANO,
                    status=label,
                )
            )
    return Round.create(
        number=number, previous_sha256=previous, first_target_ns=first, attempts=rows
    )


def store(path: Path, record: Sealed) -> None:
    path.write_bytes(canonical_json(record.model_dump(mode="json")) + b"\n")


def complete(directory: Path) -> tuple[Registration, Round, Decision]:
    registration, secret = setup_plan(limit=3)
    ledger = Evidence(registration, secret)
    record = generate(registration.design, secret, 1, ledger.previous)
    ledger.add(record)
    decision = ledger.decision()
    store(directory / "registration.json", registration)
    store(directory / "round-01.json", record)
    store(directory / "decision.json", decision)
    return registration, record, decision


def test_offline_replay_and_external_anchor(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    registration, _, decision = complete(tmp_path)
    assert decision.stop_reason == "budget"
    assert decision.task_runs == 200 and decision.launch_equivalents == 3
    assert decision.exit_code == 2
    assert paired.verify(tmp_path, registration.record_sha256) == decision
    args = ["verify", str(tmp_path), "--expected-registration"]
    assert paired.main([*args, registration.record_sha256]) == 2
    assert "Experimental only" in capsys.readouterr().out
    assert paired.main([*args, "0" * 64]) == 3


@pytest.mark.parametrize(
    "what", ["extra", "missing", "duplicate-keys", "corrupt", "post-stop", "altered"]
)
def test_untrusted_files_rejected(tmp_path: Path, what: str) -> None:
    _, _, decision = complete(tmp_path)
    p = tmp_path / "round-01.json"
    if what == "extra":
        (tmp_path / "notes").touch()
    elif what == "missing":
        p.unlink()
    elif what == "duplicate-keys":
        p.write_bytes(b'{"number":1,' + p.read_bytes()[1:])
    elif what == "post-stop":
        (tmp_path / "round-02.json").write_bytes(p.read_bytes())
    elif what == "altered":
        fake = Decision.create(
            **(decision.model_dump(exclude={"record_sha256"}) | {"exit_code": 0})
        )
        store(tmp_path / "decision.json", fake)
    else:
        p.write_bytes(b"{}")
    assert paired.main(["verify", str(tmp_path)]) == 3


def test_commitment_checks_all_bits_and_design() -> None:
    registration, tape = setup_plan()
    assert tape.nonce not in registration.model_dump_json()
    assert tape.bits not in registration.model_dump_json()
    assert len(tape.bits) == 2000
    changed = tape.bits[:-1] + str(1 - int(tape.bits[-1]))
    with pytest.raises(ValueError, match="assignment reveal"):
        Evidence(registration, Assignments(nonce=tape.nonce, bits=changed))
    with pytest.raises(ValueError):
        Evidence(registration, Assignments(nonce="0" * 64, bits=tape.bits))
    with pytest.raises(ValueError):
        tape.commit(registration.design.model_copy(update={"tasks": 200}))
    altered = registration.design.model_copy(update={"baseline_reference": "9/10"})
    new = Registration.create(
        design=altered, policy_sha256=registration.policy_sha256, commitment=registration.commitment
    )
    with pytest.raises(ValueError):
        Evidence(new, tape)


def test_full_panel_and_precise_registered_reference() -> None:
    tasks = tuple(f"task-{i:03}" for i in range(200))
    reg, tape = paired.register(
        Commands(tasks, COMMANDS.baseline, COMMANDS.candidate),
        rule="sparse",
        margin=".03",
        baseline_reference=".80000001",
        max_launches=3,
        pairs_per_wave=8,
        window_ms=4000,
        timeout_ms=2000,
        max_skew_ms=100,
    )
    assert len(tape.bits) == 4000 and reg.design.margin_points == 3
    assert reg.design.baseline_reference == "80000001/100000000"
    ledger = Evidence(reg, tape)
    ledger.add(generate(reg.design, tape, 1, ledger.previous, successes=110))
    result = ledger.decision()
    assert result.task_runs == 400
    assert result.collapse_rounds == (1,)


@pytest.mark.parametrize(
    "change",
    [
        "short",
        "swapped",
        "duplicate",
        "wrong-worker",
        "wrong-arm",
        "wrong-command",
        "skew",
        "early",
        "late",
        "timeout",
        "end-before-start",
        "unknown-round",
        "wrong-previous",
    ],
)
def test_semantic_tampering_detected_even_after_resealing(change: str) -> None:
    registration, tape = setup_plan()
    d = registration.design
    e = Evidence(registration, tape)
    record = generate(d, tape, 1, e.previous)
    rows = list(record.attempts)
    t = record.first_target_ns
    number = 1
    previous = e.previous
    if change == "short":
        rows.pop()
    elif change == "swapped":
        rows[0], rows[1] = rows[1], rows[0]
    elif change == "duplicate":
        rows[1] = rows[0]
    elif change == "wrong-worker":
        rows[0] = rows[0].model_copy(update={"worker": 1})
    elif change == "wrong-arm":
        rows[0] = rows[0].model_copy(update={"arm": rows[1].arm})
    elif change == "wrong-command":
        rows[0] = rows[0].model_copy(update={"command_sha256": "0" * 64})
    elif change == "skew":
        rows[0] = rows[0].model_copy(
            update={"started_ns": t + 101 * NANO, "ended_ns": t + 105 * NANO}
        )
    elif change == "early":
        rows[0] = rows[0].model_copy(update={"started_ns": t - 1})
    elif change == "late":
        rows[0] = rows[0].model_copy(update={"ended_ns": t + 2100 * NANO})
    elif change == "timeout":
        rows[0] = rows[0].model_copy(update={"status": "timeout"})
    elif change == "end-before-start":
        rows[0] = rows[0].model_copy(update={"ended_ns": t - 1})
    elif change == "unknown-round":
        number = 2
    elif change == "wrong-previous":
        previous = "0" * 64
    with pytest.raises(ValueError):
        e.add(
            Round.create(number=number, previous_sha256=previous, first_target_ns=t, attempts=rows)
        )
    with pytest.raises(ValueError, match="incomplete"):
        e.decision()


@pytest.mark.parametrize("rule", ["sparse", "bellman"])
@pytest.mark.parametrize("first", [0, 54, 55, 56, 100])
def test_first_round_veto_strict_sticky(first: int, rule: Literal["sparse", "bellman"]) -> None:
    reg, tape = setup_plan(rule)
    e = Evidence(reg, tape)
    # Avoid tripping the separate halves monitor. The second round recovers
    # just to the floor so only the first round can trigger the veto.
    for r in range(1, 21):
        e.add(
            generate(reg.design, tape, r, e.previous, successes=first if r == 1 else max(first, 55))
        )
        if e.stop_reason:
            break
    result = e.decision()
    assert result.collapse_rounds == ((1,) if first < 55 else ())
    assert result.history[-1].pass_crossed
    assert result.conditional_result == (Verdict.PASS if first >= 55 else Verdict.INCONCLUSIVE)
    assert result.exit_code == 2
    with pytest.raises(ValueError):
        e.add(generate(reg.design, tape, 1, reg.record_sha256))


def test_veto_does_not_suppress_block() -> None:
    reg, tape = setup_plan()
    ledger = Evidence(reg, tape)
    losses: dict[int, tuple[Status, Status]] = {t: ("pass", "fail") for t in range(50)}
    ledger.add(generate(reg.design, tape, 1, ledger.previous, successes=50, changes=losses))
    result = ledger.decision()
    assert result.collapse_rounds == (1,)
    assert result.conditional_result == Verdict.BLOCK and result.exit_code == 2


@pytest.mark.parametrize("missing", [10, 11])
def test_missing_labels_keep_constraints_and_error_priority(missing: int) -> None:
    reg, tape = setup_plan(limit=3)
    e = Evidence(reg, tape)
    changes: dict[int, tuple[Status, Status]] = {
        0: ("pass", "timeout"),
        1: ("error", "pass"),
        2: ("fail", "error"),
        3: ("error", "fail"),
        4: ("error", "timeout"),
    }
    for i in range(5, missing - 1):
        changes[i] = ("pass", "error")
    e.add(generate(reg.design, tape, 1, e.previous, changes=changes))
    decision = e.decision()
    reference = TunedState(reg.design.policy()).advance(
        0,
        100 - (missing - 1),
        0,
        known_losses=missing - 4,
        known_gains=2,
        missing_both=1,
        baseline_successes=96,
    )
    assert decision.history == (reference,)
    assert decision.history[0].errored_arms == missing
    assert decision.exit_code == (2 if missing == 10 else 3)


def args_for(tmp_path: Path) -> list[str]:
    tasks = tmp_path / "inventory.json"
    tasks.write_text(json.dumps(TASKS), encoding="utf-8")
    return [
        "run",
        "--tasks",
        str(tasks),
        "--out-dir",
        str(tmp_path / "trial"),
        "--margin",
        ".02",
        "--baseline-reference",
        ".8",
        "--baseline",
        "grade old {task}",
        "--candidate",
        "grade new {task}",
    ]


def test_portable_recording_and_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "trial"
    opts = argparse.Namespace(
        tasks=str(tmp_path / "tasks.json"),
        out_dir=str(root),
        baseline="grade old {task}",
        candidate="grade new {task}",
        rule="sparse",
        margin=".02",
        baseline_reference=".8",
        pairs_per_wave=8,
        max_launches=41,
        window_ms=4000,
        timeout_ms=2000,
        max_skew_ms=100,
    )
    Path(opts.tasks).write_text(json.dumps(TASKS[::-1]), encoding="utf-8")
    calls: list[int] = []

    def collect(
        d: Design, tape: Assignments, commands: Commands, number: int, previous: str
    ) -> Round:
        assert d.inventory_sha256 == hash_record({"tasks": TASKS})
        assert commands.tasks == TASKS
        assert (root / "registration.json").is_file()
        assert not (root / "decision.json").exists()
        assert tape.nonce not in (root / "registration.json").read_text()
        calls.append(number)
        return generate(d, tape, number, previous)

    monkeypatch.setattr(paired, "require_posix", lambda: None)
    monkeypatch.setattr(paired, "launch_round", collect)
    decision = paired.run(opts)
    assert calls == [1, 2, 3, 4]
    assert paired.verify(root) == decision
    assert decision.conditional_result == Verdict.PASS and decision.exit_code == 2
    for p in root.iterdir():
        assert "grade old" not in p.read_text()
        assert "task-001" not in p.read_text()
    with pytest.raises(FileExistsError):
        paired.run(opts)


def test_cli_help_and_refusals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert paired.main(["--help"]) == 0
    assert paired.main(["run", "--bad", "private-value"]) == 3
    assert "private-value" not in capsys.readouterr().err
    with pytest.raises(ValueError):
        parse_command("grade {arm}")
    if os.name != "posix":
        assert paired.main(args_for(tmp_path)) == 3
        assert not (tmp_path / "trial").exists()


@pytest.mark.parametrize("gate", [b"G", b"N", b""])
def test_worker_waits_for_release_before_reading_assignment(gate: bytes) -> None:
    # Duplicate stdin as the barrier to exercise the isolated shim on Windows.
    # Substitute the final exec only. Supplying invalid JSON on cancellation
    # detects accidental reads of the private envelope before release.
    harness = """
import os, sys
sys.argv.append(str(os.dup(0)))
def fake_exec(executable, argv):
    assert executable == "grade"
    assert argv == ["grade","one"]
    assert os.environ["ARCI_CHANGE_ARM"] == "candidate"
    os.write(1, b"pass")
os.execvp = fake_exec
"""
    packet = b'["candidate", ["grade","one"]]    ' if gate == b"G" else b""
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", harness + WORKER_BOOTSTRAP],
        input=gate + packet,
        capture_output=True,
        check=False,
        timeout=15,
    )
    if gate != b"G":
        assert result.returncode == 74 and result.stdout == b"R"
    else:
        stamp, label = result.stdout[1:].splitlines()
        assert result.returncode == 0 and result.stdout.startswith(b"R")
        assert stamp.isdigit() and label == b"pass"


@pytest.mark.skipif(os.name != "posix", reason="requires the POSIX exit observer")
def test_real_paired_launch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARENT_ONLY", "must stay private")
    fixture = Path(__file__).with_name("grade_fixture.py").resolve()
    invocation = shlex.join(
        [
            sys.executable,
            "-I",
            "-S",
            str(fixture),
            "{task}",
            "{arm}",
            "{slot}",
            "{worker}",
            "{round}",
        ]
    )
    args = args_for(tmp_path)[:-4]
    args.extend(
        [
            "--baseline",
            invocation,
            "--candidate",
            invocation,
            "--pairs-per-wave",
            "20",
            "--max-skew-ms",
            "500",
            "--window-ms",
            "4500",
            "--timeout-ms",
            "1500",
            "--max-launches",
            "3",
        ]
    )
    assert paired.main(args) == 2
    root = tmp_path / "trial"
    result = paired.verify(root)
    assert result.conditional_result == Verdict.BLOCK
    assert result.task_runs == 200 and result.history[0].losses == 100
    assert paired.main(["verify", str(root)]) == 2
