"""Exercise CLI completion in a fresh interpreter, including its shutdown flush."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path
from types import FrameType

import pytest

from arci.cli import main
from arci.convert import stream_text
from tests.unit.change.test_cli import command


def instrumented_campaign(point: str, sig: int, argv: list[str]) -> int:
    if point == "ignored":
        signal.signal(sig, signal.SIG_IGN)
    originals = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    restored: set[int] = set()
    fired = False

    def hook(frame: FrameType, event: str, arg: object) -> None:
        nonlocal fired
        if fired:
            return
        if frame.f_code is signal.signal.__code__:
            number = frame.f_locals["signalnum"]
            if number in originals:
                restoring = frame.f_locals["handler"] == originals[number]
                if event == "return" and signal.getsignal(number) == originals[number]:
                    restored.add(number)
                if (
                    (point == "entry" and event == "call" and not restoring)
                    or (point == "half" and number == signal.SIGTERM and not restoring)
                    or (point == "restore" and event == "call" and restoring)
                    or (point == "ignored" and event == "call" and restoring and number == sig)
                    or (point == "restored" and len(restored) == 2)
                ):
                    fired = True
                    os.kill(os.getpid(), sig)
        if (
            point == "pipe"
            and event == "call"
            and frame.f_code is stream_text.__code__
            and frame.f_locals["text"] == "  verdict.txt"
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
        if point == "pipe":
            assert all(signal.getsignal(s) == h for s, h in originals.items())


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
    if point == "pipe":
        assert result.stderr == b"", result.stderr
    elif point in ("half", "restore", "ignored"):
        # The signal arrived inside the handler swap, outside the campaign's own catch.
        assert result.stderr == b"arci check-change interrupted.\n", result.stderr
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
    # Never 1, which means BLOCK.
    expected = 128 + sig if point in ("restore", "ignored") else -sig
    assert campaign(root, point, sig) == expected
    transcript = (root / "verdict.txt").read_bytes()
    if point == "entry":
        assert transcript == b""
        assert not (root / "discovery").exists()
    else:
        assert b"VERDICT: PASS (exit 0)" in transcript.splitlines()
        assert b"cancelled" not in transcript
        assert_refused_pilot(root)


def test_signal_between_the_two_handlers(tmp_path: Path) -> None:
    """The handler of SIGINT is in place, the one of SIGTERM is not."""
    root = tmp_path / "campaign"
    assert campaign(root, "half", signal.SIGINT) == 128 + signal.SIGINT
    assert (root / "verdict.txt").read_bytes() == b"" and not (root / "discovery").exists()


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
