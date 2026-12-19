"""POSIX launch barrier for paired experiments, separate from suite schedules."""

from __future__ import annotations

import json
import os
import selectors
import shlex
import signal
import subprocess
import sys
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from arci.change import (
    LaunchCancellation,
    confirm_group_stopped,
    leader_exited,
    require_exit_observer,
    signal_group,
)
from arci.paired_change_journal import Dispatch, Journal
from arci.paired_change_records import NANO, Arm, Assignments, Attempt, Design, Round, Status

# A trusted prewarm module may import its dependencies before the barrier.
# Neither its main() nor the legacy exec path is entered until release.
WORKER_BOOTSTRAP = """\
import json, os, sys, time
gate = int(sys.argv[1])
warm = None
if len(sys.argv) == 3:
    import runpy
    script = sys.argv[2]
    sys.argv = [script]
    warm = runpy.run_path(script)['main']
    if not callable(warm):
        sys.exit(74)
os.write(1, b'R')
if os.read(gate, 1) != b'G':
    sys.exit(74)
os.close(gate)
arm, argv = json.loads(sys.stdin.buffer.read())
os.environ['ARCI_CHANGE_ARM'] = arm
os.write(1, (str(time.monotonic_ns()) + '\\n').encode('ascii'))
if warm is not None:
    if argv[:2] != ['@prewarm', script]:
        sys.exit(74)
    sys.argv = argv[1:]
    sys.exit(warm())
os.execvp(argv[0], argv)
"""


@dataclass(frozen=True)
class Commands:
    tasks: tuple[str, ...]
    baseline: tuple[str, ...]
    candidate: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.baseline or not self.candidate:
            raise ValueError("empty paired command")
        if "@prewarm" in (self.baseline[0], self.candidate[0]) and (
            len(self.baseline) < 3
            or self.baseline[:2] != self.candidate[:2]
            or not Path(self.baseline[1]).is_absolute()
            or "{" in self.baseline[1]
        ):
            raise ValueError("prewarm needs one common absolute evaluator path")

    def arguments(self, task: int, arm: Arm, number: int, worker: int) -> list[str]:
        fields = {
            "{task}": self.tasks[task],
            "{arm}": arm,
            "{round}": str(number),
            "{worker}": str(worker),
            "{slot}": str(worker % 2),
        }
        words = self.baseline if arm == "baseline" else self.candidate
        return [fields.get(word, word) for word in words]


def parse_command(value: str) -> tuple[str, ...]:
    words = shlex.split(value)
    if (
        not words
        or not words[0]
        or "{task}" not in words[1:]
        or any("\x00" in word for word in words)
        or "{" in words[0]
    ):
        raise ValueError("required command with standalone {task} argument")
    return tuple(words)


def require_posix() -> None:
    if os.name != "posix":
        raise ValueError("paired launches require POSIX")
    require_exit_observer()
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("requires default SIGCHLD disposition")


@dataclass
class Slot:
    child: subprocess.Popen[bytes]
    reader: int
    task: int
    worker: int
    arm: Arm
    ended_ns: int = 0
    owns_pid: bool = True

    def exited(self) -> bool:
        try:
            return leader_exited(self.child.pid, 0)
        except ChildProcessError:
            self.owns_pid = False
            raise

    def stop(self) -> None:
        if self.owns_pid:
            self.exited()  # Confirm ownership before signalling the unreaped group.
            signal_group(self.child)
            self.child.wait(timeout=5)
            self.owns_pid = False
            confirm_group_stopped(self.child.pid)

    def receipt(self, design: Design, deadline: int, journal: Journal | None) -> Attempt:
        self.stop()
        os.set_blocking(self.reader, False)
        data = os.read(self.reader, 128)
        if len(data) == 128:
            raise ValueError("oversized evaluator output")
        stamp, newline, label = data.partition(b"\n")
        if not newline or not stamp.isdigit() or len(stamp) > 22:
            raise ValueError("no recorded evaluation start")
        evaluator = dispatch = 0
        if journal is not None:
            evaluator, dispatch, label = parse_dispatch(label)
        status: Status
        if self.ended_ns >= deadline:
            status = "timeout"
        elif self.child.returncode != 0:
            raise ValueError("evaluator exited unsuccessfully")
        elif label in (b"pass", b"pass\n"):
            status = "pass"
        elif label in (b"fail", b"fail\n"):
            status = "fail"
        elif label in (b"error", b"error\n"):
            status = "error"
        else:
            raise ValueError("expected exactly one label")
        attempt = Attempt(
            task=self.task,
            slot=self.worker % 2,
            worker=self.worker,
            arm=self.arm,
            command_sha256=design.command_hash(self.arm),
            started_ns=int(stamp),
            ended_ns=self.ended_ns,
            status=status,
        )
        if journal is not None:
            journal.observed.append(
                Dispatch(attempt=attempt, evaluator_ns=evaluator, dispatch_ns=dispatch)
            )
        return attempt


def parse_dispatch(data: bytes) -> tuple[int, int, bytes]:
    """Two decimal lines from the trusted evaluator, before any grade."""
    fields = data.split(b"\n", 2)
    if len(fields) != 3 or any(not x.isdigit() or len(x) > 22 for x in fields[:2]):
        raise ValueError("missing evaluator or dispatch timestamp")
    return int(fields[0]), int(fields[1]), fields[2]


def _prepare(
    stack: ExitStack, gate: int, commands: Commands, task: int, number: int, worker: int, arm: Arm
) -> Slot:
    directory = stack.enter_context(TemporaryDirectory(prefix="arci-pair-"))
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": directory,
        "TMPDIR": directory,
        "XDG_CACHE_HOME": str(Path(directory) / "cache"),
        "LANG": "C.UTF-8",
        "ARCI_WORKER": str(worker),
        "ARCI_SLOT": str(worker % 2),
        "ARCI_CHANGE_ROUND": str(number),
    }
    args = commands.arguments(task, arm, number, worker)
    # The shared module path is public. Only the envelope contains the arm
    # assignment and expanded arguments, kept off the process command line.
    module = [commands.baseline[1]] if commands.baseline[0] == "@prewarm" else []
    child = subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", WORKER_BOOTSTRAP, str(gate), *module],
        cwd=directory,
        env=env,
        pass_fds=(gate,),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    assert child.stdout is not None
    stack.callback(child.stdout.close)
    slot = Slot(child, child.stdout.fileno(), task, worker, arm)
    stack.callback(slot.stop)
    # Keep assignments out of both the bootstrap argv and environment. Only
    # after the shared release may the bootstrap read its private envelope.
    assert child.stdin is not None
    with child.stdin as stream:
        size = min(4096, os.fpathconf(stream.fileno(), "PC_PIPE_BUF"))
        envelope = json.dumps([arm, args], ensure_ascii=True).encode("ascii")
        if len(envelope) > size:
            raise ValueError("command exceeds the slot envelope")
        stream.write(envelope.ljust(size))
    return slot


def release_wave(
    slots: list[Slot], gate: int, target: int, cancel: LaunchCancellation, latest: int
) -> int:
    with selectors.DefaultSelector() as ready:
        for slot in slots:
            ready.register(slot.reader, selectors.EVENT_READ)
        while ready.get_map():
            remaining = (target - time.monotonic_ns()) / 1e9
            if remaining <= 0 or cancel.signum:
                raise ValueError("incomplete start barrier")
            for event, _ in ready.select(min(remaining, 0.05)):
                if os.read(event.fd, 1) != b"R":
                    raise ValueError("worker did not reach the barrier")
                ready.unregister(event.fd)
    while (wait := target - time.monotonic_ns()) > 0 and not cancel.signum:
        time.sleep(min(wait / 1e9, 0.05))
    # One atomic write, one byte read per waiting slot. No assignment-dependent
    # sequence of releases. Partial or absent launches invalidate the round.
    released_ns = time.monotonic_ns()
    if released_ns > latest or cancel.signum or os.write(gate, b"G" * len(slots)) != len(slots):
        raise ValueError("could not release the full wave")
    return released_ns


def _observe(slots: list[Slot], deadline: int, cancel: LaunchCancellation) -> None:
    pending = slots.copy()
    while pending:
        for slot in tuple(pending):
            if cancel.signum:
                raise ValueError("paired experiment cancelled")
            if slot.exited() or time.monotonic_ns() >= deadline:
                slot.ended_ns = time.monotonic_ns()
                pending.remove(slot)
        if pending:
            time.sleep(0.001)


def launch_round(
    design: Design,
    tape: Assignments,
    commands: Commands,
    number: int,
    previous: str,
    *,
    journal: Journal | None = None,
) -> Round:
    """Run in waves with absolute start deadlines fixed before any assignment."""
    require_posix()
    if design.journaled != (journal is not None) or (
        journal is not None
        and (journal.number != number or journal.design != design or journal.previous != previous)
    ):
        raise ValueError("wrong journal for paired round")
    attempts: list[Attempt] = []
    cancel = LaunchCancellation(launch_active=True)
    first_target = time.monotonic_ns() + design.preparation_ns
    with cancel.listen_v2():
        for first in range(0, design.tasks, design.pairs_per_wave):
            target = design.target(first_target, first)
            deadline = target + (design.max_skew_ms + design.timeout_ms) * NANO
            if journal is not None:
                journal.begin(first, target)
            with ExitStack() as stack:
                reader, writer = os.pipe()
                stack.callback(os.close, reader)
                stack.callback(os.close, writer)
                slots: list[Slot] = []
                end = min(first + design.pairs_per_wave, design.tasks)
                for task in range(first, end):
                    for slot in (0, 1):
                        if cancel.signum or time.monotonic_ns() >= target:
                            raise ValueError("wave preparation failed")
                        arm = tape.arm(design, number, task, slot)
                        worker = 2 * (task - first) + slot
                        slots.append(_prepare(stack, reader, commands, task, number, worker, arm))
                release_ns = release_wave(
                    slots, writer, target, cancel, target + design.max_skew_ms * NANO
                )
                _observe(slots, deadline, cancel)
                for s in slots:
                    attempt = s.receipt(design, deadline, journal)
                    if not 0 <= attempt.started_ns - target <= design.max_skew_ms * NANO:
                        raise ValueError("registered launch skew exceeded")
                    attempts.append(attempt)
            if journal is not None:
                journal.complete(release_ns)
            if cancel.signum:
                raise ValueError("experiment interrupted")
    if cancel.signum:
        raise ValueError("experiment interrupted")
    return Round.create(
        schema_version="arci-paired-round/2" if journal is not None else "arci-paired-round/1",
        number=number,
        previous_sha256=journal.previous if journal is not None else previous,
        first_target_ns=first_target,
        attempts=tuple(attempts),
    )
