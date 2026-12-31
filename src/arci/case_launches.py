"""Runs a group of pairs of the random-cases rule (record 0054).

The pairs of a group run at the same time. Within a pair, the second launch starts when the first
one has ended, and two pairs of one task run one after the other. One thread starts the commands and
looks after all of them, so a signal meets one place.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from arci.change import (
    LaunchCancellation,
    LaunchCancelled,
    confirm_group_stopped,
    group_has_live_member,
    leader_exited,
    signal_group,
    silence_broken_pipe,
)
from arci.suite_schedule import Arm

GRACE = 10.0  # seconds from SIGTERM to SIGKILL, so that docker run can stop its container
_POLL = 0.01
_QUIET = 1.0  # seconds after which a wait is explained


@dataclass(frozen=True)
class Launch:
    """One command to run. Its output goes to files in `folder`."""

    arm: Arm
    argv: Sequence[str]
    env: Mapping[str, str]
    folder: Path


@dataclass(frozen=True)
class Ended:
    code: int
    timed_out: bool


@dataclass
class _Child:
    process: subprocess.Popen[bytes]
    pair: int
    step: int
    deadline: float
    timed_out: bool = False

    def due(self) -> bool:
        """Whether it can be cleaned up: it has ended, or it had its time and did not stop."""
        waits = time.monotonic() < self.deadline
        if leader_exited(self.process.pid, 0):
            # A shell ends at once after SIGTERM, but docker run below it needs its time.
            return not (self.timed_out and waits and group_has_live_member(self.process.pid))
        if waits:
            return False
        if self.timed_out:
            return True
        self.timed_out = True
        self.deadline = time.monotonic() + GRACE
        with suppress(ProcessLookupError, PermissionError):  # what is left gets SIGKILL
            os.killpg(self.process.pid, signal.SIGTERM)
        return False

    def clean_up(self) -> int:
        signal_group(self.process)
        code = self.process.wait()
        confirm_group_stopped(self.process.pid)
        return code


def _start(launch: Launch) -> subprocess.Popen[bytes]:
    with (
        open(launch.folder / f"{launch.arm}.stdout", "xb") as stdout,
        open(launch.folder / f"{launch.arm}.stderr", "xb") as stderr,
    ):
        return subprocess.Popen(
            launch.argv,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            env=launch.env,
            start_new_session=True,
        )


def _ask_to_stop(live: Sequence[_Child], cancellation: LaunchCancellation) -> None:
    """Give commands that still run the time to stop what they have started, such as a container.

    A signal ends this wait at once. A CI service sends a second one before it kills ARCI itself.
    """
    received = cancellation.received
    for child in live:
        if not child.timed_out:  # those have had this time
            with suppress(ProcessLookupError, PermissionError):
                os.killpg(child.process.pid, signal.SIGTERM)
    begun, told = time.monotonic(), False
    while (waited := time.monotonic() - begun) < GRACE and cancellation.received == received:
        if all(_ended(child) for child in live):
            return
        if waited > _QUIET and not told:
            told = True
            _explain()
        time.sleep(_POLL)


def _explain() -> None:
    text = (
        f"arci check-change: waiting up to {GRACE:.0f} seconds until the running commands have "
        "stopped. Ctrl-C ends the wait."
    )
    try:
        print(text, file=sys.stderr, flush=True)
    except OSError:
        silence_broken_pipe(sys.stderr)


def _ended(child: _Child) -> bool:
    """Whether the command and all that it started in its process group have ended."""
    try:
        return leader_exited(child.process.pid, 0) and not group_has_live_member(child.process.pid)
    except ChildProcessError:
        return True


def run_group(
    pairs: Sequence[Sequence[Launch]],
    timeout: float,
    cancellation: LaunchCancellation,
    ended: Callable[[int, int, Ended], None],
    after: Mapping[int, int] | None = None,
    starts: Callable[[], None] | None = None,
) -> None:
    """Run all launches. ended(pair, step, how) hears of each one as soon as it is over.

    `after` names, for a pair that has to wait, the earlier pair that must be over first. `starts`
    is called before each launch.
    If ended() raises, or a signal comes, every command that still runs is stopped first. The caller
    holds cancellation.launch_active, so that a signal does not raise in here.
    """
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("launch cleanup requires the default SIGCHLD disposition")
    live: list[_Child] = []

    def start(pair: int, step: int) -> None:
        if cancellation.signum:
            raise LaunchCancelled
        if starts:
            starts()
        process = _start(pairs[pair][step])
        cancellation.spawned = True
        live.append(_Child(process, pair, step, time.monotonic() + timeout))

    try:
        waiting = dict(after or {})
        for pair in range(len(pairs)):
            if pair not in waiting:
                start(pair, 0)
        while live:
            if cancellation.signum:
                raise LaunchCancelled
            for child in tuple(live):
                try:
                    due = child.due()
                except ChildProcessError:
                    live.remove(child)  # something else has taken it, so its number is not ours
                    raise
                if not due:
                    continue
                code = child.clean_up()
                live.remove(child)
                ended(child.pair, child.step, Ended(code, child.timed_out))
                if child.step + 1 < len(pairs[child.pair]):
                    start(child.pair, child.step + 1)
                    continue
                for pair in [p for p, before in waiting.items() if before == child.pair]:
                    del waiting[pair]
                    start(pair, 0)
            if live:
                time.sleep(_POLL)
    finally:
        problems: list[Exception] = []
        try:
            _ask_to_stop(live, cancellation)
        except OSError as exc:  # whatever it is, no command may go on
            problems.append(exc)
        # Signal all of them before waiting for any.
        for child in live:
            try:
                signal_group(child.process)
            except OSError as exc:
                problems.append(exc)
        for child in live:
            try:
                child.clean_up()
            except (OSError, ValueError) as exc:
                problems.append(exc)
        if problems:
            raise problems[0]
