"""Exercise CLI completion in a fresh interpreter, including its shutdown flush."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path
from types import FrameType

import pytest

from arci import change
from arci.cli import main
from tests.unit.change.test_cli import command


def instrumented_campaign(point: str, sig: int, argv: list[str]) -> int:
    if point == "ignored":
        signal.signal(sig, signal.SIG_IGN)
    originals = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    restored: set[int] = set()
    fired = False

    def hook(frame: FrameType, event: str, arg: object) -> None:
        nonlocal fired
        if fired:
            if (
                point == "restore"
                and event == "call"
                and frame.f_code.co_filename == change.__file__
                and frame.f_code.co_name == "emit"
                and frame.f_locals["line"] == change.CANCELLATION_LINE
            ):
                os.kill(os.getpid(), signal.SIGTERM if sig == signal.SIGINT else signal.SIGINT)
            return
        if frame.f_code is signal.signal.__code__:
            number = frame.f_locals["signalnum"]
            if number in originals:
                restoring = frame.f_locals["handler"] == originals[number]
                if event == "return" and signal.getsignal(number) == originals[number]:
                    restored.add(number)
                if (
                    (point == "entry" and event == "call" and not restoring)
                    or (point == "restore" and event == "call" and restoring)
                    or (point == "ignored" and event == "call" and restoring and number == sig)
                    or (point == "restored" and len(restored) == 2)
                ):
                    fired = True
                    os.kill(os.getpid(), sig)
        if (
            point == "pipe"
            and event == "call"
            and frame.f_code.co_filename == change.__file__
            and frame.f_code.co_name == "emit"
            and frame.f_locals["line"] == "  verdict.txt"
        ):
            fired = True
            reader, writer = os.pipe()
            os.close(reader)
            with os.fdopen(writer, "wb") as closed_pipe:
                os.dup2(closed_pipe.fileno(), sys.stdout.fileno())

    sys.setprofile(hook)
    try:
        return main(argv)
    finally:
        sys.setprofile(None)
        assert fired, point
        assert all(signal.getsignal(s) == h for s, h in originals.items())
        assert signal.pthread_sigmask(signal.SIG_BLOCK, []) == original_mask


def campaign(root: Path, point: str, sig: int = 0, *, unbuffered: bool = False) -> int:
    stub = command("pass", n=40)
    result = subprocess.run(
        [
            sys.executable,
            *(["-u"] if unbuffered else []),
            "-m",
            "tests.unit.change.test_completion",
            point,
            str(sig),
            "check-change",
            "--baseline",
            stub,
            "--candidate",
            stub,
            "--format",
            "csv",
            "--max-rounds",
            "2",
            "--out-dir",
            str(root),
        ],
        capture_output=True,
        timeout=30,
    )
    assert b"Traceback" not in result.stderr, (result.returncode, result.stderr)
    return result.returncode


def assert_refused_pilot(root: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "arci", "plan", "change", "--pilot", str(root)],
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 3 and b"transcript" in result.stderr, result.stderr


@pytest.mark.parametrize("point", ["entry", "restore", "restored", "ignored"])
@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_signal_during_handler_swap(tmp_path: Path, point: str, sig: signal.Signals) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, point, sig) == 128 + sig
    transcript = root / "verdict.txt"
    if point == "entry":
        assert not (root / "discovery").exists()
        if not transcript.exists():
            return
    lines = transcript.read_text().splitlines()
    assert lines.count(change.CANCELLATION_LINE) == 1
    if point != "entry":
        assert "VERDICT: PASS (exit 0)" in lines
        assert_refused_pilot(root)


@pytest.mark.parametrize("unbuffered", [True, False], ids=["write", "flush"])
def test_closed_pipe_at_final_index(tmp_path: Path, unbuffered: bool) -> None:
    root = tmp_path / "campaign"
    code = campaign(root, "pipe", unbuffered=unbuffered)
    lines = (root / "verdict.txt").read_text().splitlines()
    assert (code, lines[-1]) == (3, "  rule.yaml")
    assert "VERDICT: PASS (exit 0)" in lines
    assert_refused_pilot(root)


@pytest.mark.parametrize("unbuffered", [True, False], ids=["write", "flush"])
def test_help_output_pipe(unbuffered: bool) -> None:
    argv = [
        sys.executable,
        *(["-u"] if unbuffered else []),
        "-m",
        "arci",
        "plan",
        "change",
        "--help",
    ]
    ok = subprocess.run(argv, capture_output=True, timeout=10)
    assert ok.returncode == 0 and b"usage: arci plan change" in ok.stdout
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as pipe:
        result = subprocess.run(argv, stdout=pipe, stderr=subprocess.PIPE, timeout=10)
    assert result.returncode == 3, result.stderr
    assert b"BrokenPipeError" not in result.stderr


if __name__ == "__main__":
    raise SystemExit(instrumented_campaign(sys.argv[1], int(sys.argv[2]), sys.argv[3:]))
