"""Stopping the commands of a group, also where ARCI cannot look at the programs of the computer."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from arci.case_launches import Ended, Launch, run_group
from arci.change import LaunchCancellation, group_has_live_member
from arci.suite_schedule import Arm

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="these tests are about /proc")


@pytest.fixture
def behind_a_shell() -> Iterator[int]:
    """The first process of the group has ended and is not reaped, and a second one still runs."""
    code = "import os, time\nif os.fork():\n    os._exit(0)\nprint(flush=True)\ntime.sleep(30)\n"
    process = subprocess.Popen(
        [sys.executable, "-ISc", code], stdout=subprocess.PIPE, start_new_session=True
    )
    assert process.stdout
    process.stdout.readline()
    yield process.pid
    os.killpg(process.pid, signal.SIGKILL)
    process.communicate()


def test_programs_of_others_may_be_hidden(
    behind_a_shell: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With hidepid=1, /proc/1/stat of root cannot be read."""
    real = Path.read_bytes

    def refuse(path: Path) -> bytes:
        if path == Path("/proc/1/stat"):
            raise PermissionError(1, "Operation not permitted", str(path))
        return real(path)

    monkeypatch.setattr(Path, "read_bytes", refuse)
    assert group_has_live_member(behind_a_shell)
    os.killpg(behind_a_shell, signal.SIGKILL)
    while group_has_live_member(behind_a_shell):
        pass


def test_hidden_programs_do_not_end_the_campaign(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A program that lost its shell is gone a moment after SIGKILL. Until then ARCI looks again."""

    def refuse(path: Path) -> bytes:
        raise PermissionError(1, "Operation not permitted", str(path))

    monkeypatch.setattr(Path, "read_bytes", refuse)
    heard: list[Ended] = []
    argv = ["sh", "-c", "sleep 30; exit $?"]
    launch = Launch("baseline", argv, os.environ, tmp_path)
    run_group([[launch]], 0.2, LaunchCancellation(), lambda pair, step, how: heard.append(how))
    assert [how.timed_out for how in heard] == [True]


def test_no_proc_means_no_wait(behind_a_shell: int, monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(path: Path) -> Iterator[Path]:
        raise FileNotFoundError(2, "No such file or directory", str(path))

    monkeypatch.setattr(Path, "iterdir", missing)
    assert not group_has_live_member(behind_a_shell)


def test_every_command_is_killed_also_if_the_wait_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pids: list[int] = []

    def broken(live: list[object], cancellation: LaunchCancellation) -> None:
        pids.extend(int(path.read_text()) for path in tmp_path.glob("*.stdout"))
        raise OSError(5, "Input/output error")

    def ended(pair: int, step: int, how: Ended) -> None:
        raise ValueError("a wrong command")

    monkeypatch.setattr("arci.case_launches._ask_to_stop", broken)
    code = "import os, sys, time\nprint(os.getpid(), flush=True)\ntime.sleep(float(sys.argv[1]))\n"
    arms: list[tuple[Arm, str]] = [("baseline", "1"), ("candidate", "30")]
    pairs = [
        [Launch(arm, [sys.executable, "-ISc", code, seconds], os.environ, tmp_path)]
        for arm, seconds in arms
    ]
    with pytest.raises(OSError, match="Input/output error"):
        run_group(pairs, 60, LaunchCancellation(), ended)
    assert len(pids) == 2
    for pid in pids:
        assert not Path(f"/proc/{pid}").exists()
