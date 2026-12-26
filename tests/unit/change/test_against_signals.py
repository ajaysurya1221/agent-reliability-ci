"""A cancelled check-change --against leaves no copy, no process and no trace (record 0047)."""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from arci import change_against
from arci.change import LaunchCancellation
from arci.change_against import Supervisor
from tests.unit.change.against_repo import WORSE, Repo, run

Capture = pytest.CaptureFixture[str]


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    found = Repo(tmp_path / "shop", monkeypatch)
    found.write({"prompts/system.txt": WORSE})
    return found


@pytest.mark.parametrize("word", ["merge-base", "write-tree", "pack-objects", "-c", "reset"])
def test_a_signal_while_a_helper_runs(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, word: str, capsys: Capture
) -> None:
    """While Git reads and writes the versions, while Python is asked, and before a launch."""
    children: list[int] = []
    current: list[str] = []
    real, wait = Supervisor.__call__, change_against.leader_exited

    def call(
        self: Supervisor,
        argv: Sequence[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
        data: bytes = b"",
    ) -> tuple[int, bytes, bytes]:
        # Git gets its settings with -c too, so only a Python counts for that one.
        current[:] = argv if argv[0] != "git" or word != "-c" else []
        return real(self, argv, cwd=cwd, env=env, data=data)

    def exited(pid: int, timeout: float, cancellation: LaunchCancellation) -> bool:
        if word in current and not children:
            children.append(pid)
            signal.raise_signal(signal.SIGINT)
        return wait(pid, timeout, cancellation)

    monkeypatch.setattr(Supervisor, "__call__", call)
    monkeypatch.setattr(change_against, "leader_exited", exited)
    before = repo.state()
    handler = signal.getsignal(signal.SIGINT)
    assert run(tmp_path / "out") == 130
    assert len(children) == 1
    # The second text is for a campaign that had not started.
    texts = ("the campaign was cancelled, so there is no verdict.", "check-change interrupted.")
    shown = "".join(capsys.readouterr())
    assert texts[word != "reset"] in shown
    assert list(repo.temp.iterdir()) == []
    assert repo.state() == before
    assert signal.getsignal(signal.SIGINT) is handler
    if os.name == "posix":
        with pytest.raises(ChildProcessError):
            os.waitpid(children[0], os.WNOHANG)


@pytest.mark.parametrize("name", ["names_packages", "_delete"])
def test_a_signal_between_two_helpers(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    real = getattr(change_against, name)

    def interrupted(value: object) -> object:
        signal.raise_signal(signal.SIGTERM)
        return real(value)

    monkeypatch.setattr(change_against, name, interrupted)
    # In _delete the campaign has its verdict, and the copies still have to go.
    assert run(tmp_path / "out") in ((143,) if name == "names_packages" else (1, 143))
    assert list(repo.temp.iterdir()) == []


@pytest.mark.skipif(os.name == "nt", reason="needs POSIX signals")
@pytest.mark.parametrize("name", ["SIGTERM", "SIGHUP"])
def test_a_signal_while_the_agent_runs(repo: Repo, tmp_path: Path, name: str) -> None:
    """SIGHUP is what a closed terminal or a lost connection sends."""
    number = signal.Signals[name]
    ready = tmp_path / "ready"
    code = f"import pathlib, time\npathlib.Path({str(ready)!r}).touch()\ntime.sleep(60)\n"
    repo.write({"check.py": code + (repo.path / "check.py").read_text()})
    command = shlex.join([sys.executable, "check.py", "{out}"])
    arguments = ["check-change", "--against", "main", "--command", command]
    arguments += ["--format", "csv", "--max-rounds", "12"]
    repo.git("add", "-A")
    repo.git("commit", "-q", "-m", "Wait")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": "0 \n"})
    with subprocess.Popen(
        [sys.executable, "-m", "arci", *arguments, "--out-dir", str(tmp_path / "out")],
        stdout=subprocess.PIPE,
        start_new_session=True,
        # Not inherited from a test run under nohup, where ARCI goes on.
        preexec_fn=lambda: signal.signal(number, signal.SIG_DFL),
    ) as controller:
        try:
            deadline = time.monotonic() + 60
            while not ready.exists():
                assert controller.poll() is None and time.monotonic() < deadline
                time.sleep(0.01)
            assert len(list(repo.temp.iterdir())) == 1
            controller.send_signal(number)
            out, _ = controller.communicate(timeout=30)
        finally:
            if controller.poll() is None:
                controller.kill()
    assert controller.returncode == 128 + number
    assert b"the campaign was cancelled" in out
    assert list(repo.temp.iterdir()) == []


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX file modes")
def test_a_read_only_folder_is_removed_too(repo: Repo, tmp_path: Path) -> None:
    lock = (
        "import os\nos.makedirs('cache/a')\nos.mkdir('cache/b')\n"
        "os.chmod('cache/b', 0)\nos.chmod('cache', 0o500)\n"
    )
    repo.write({"check.py": lock + (repo.path / "check.py").read_text()})
    assert run(tmp_path / "out", "--tests", "check.py", "--max-launches", "5") in (1, 2)
    assert list(repo.temp.iterdir()) == []
