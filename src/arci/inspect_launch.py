"""Run one ``inspect eval`` command and write its results as neutral JSONL.

``arci check-change --format jsonl`` calls this once per launch::

    python -m arci.inspect_launch --out {out} -- inspect eval task.py --model NAME

The launcher adds ``--log-format json``, a new, private ``--log-dir`` beside the out file and
``--epochs 1`` to the command, runs it, and requires exactly one log in that folder afterwards.
It converts the log with the ``arci convert --from inspect`` reader and keeps the raw log. It
does not import Inspect and prints no environment values.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from contextlib import suppress
from fractions import Fraction
from pathlib import Path

from arci.convert import neutral_jsonl, pass_threshold, stream_text, summary, write_new
from arci.importers import inspect_eval
from arci.outcome_report import escape_terminal

# A refusal of the launcher itself. check-change accepts only exit 0 or 1 from a JSONL command,
# so this ends the campaign with ERROR, as a refused conversion should.
REFUSED = 3
CANNOT_START = 127
_LOG_OPTIONS = ("--log-format", "--log-dir")
# The Inspect commands that run samples. eval-set writes several logs and eval-retry reuses the
# samples of an earlier log, so only eval gives one fresh log per launch.
_RUN_COMMANDS = ("eval", "eval-set", "eval-retry")
_USAGE = (
    "python -m arci.inspect_launch --out OUT.jsonl [--score NAME] [--score-key KEY]\n"
    "       [--pass-at-least RATIONAL] -- inspect eval TASK [INSPECT OPTIONS]"
)


class LaunchError(ValueError):
    """A fixed reason for refusing a launch or its log."""


def _option_value(command: Sequence[str], option: str) -> str | None:
    """The last value given for a ``--name value`` or ``--name=value`` option."""
    found: str | None = None
    for index, argument in enumerate(command):
        if argument == option and index + 1 < len(command):
            found = command[index + 1]
        elif argument.startswith(option + "="):
            found = argument.removeprefix(option + "=")
    return found


def check_command(command: Sequence[str]) -> None:
    if not command:
        raise LaunchError("give the inspect eval command after --")
    # The first such word is the Inspect command; a later one is an argument to it.
    if next((word for word in command[1:] if word in _RUN_COMMANDS), None) != "eval":
        raise LaunchError("the command must be an inspect eval command")
    for option in _LOG_OPTIONS:
        if any(arg == option or arg.startswith(option + "=") for arg in command):
            raise LaunchError(
                f"the command sets {option}: remove it, the launcher sets the log format and "
                "folder itself"
            )
    epochs = _option_value(command, "--epochs")
    if epochs is not None and epochs != "1":
        raise LaunchError(
            "the command sets --epochs: check-change runs one epoch per round, so remove it or "
            "set it to 1"
        )


def log_folder(out: Path) -> Path:
    """The private log folder of one launch: ``baseline.jsonl`` gets ``baseline.inspect``."""
    return out.with_name(out.name.removesuffix(".jsonl") + ".inspect")


def _only_log(folder: Path) -> Path:
    logs = sorted(
        entry
        for entry in folder.iterdir()
        if entry.suffix in (".json", ".eval")
        and not entry.name.startswith(".")
        and entry.is_file()
        and not entry.is_symlink()
    )
    if not logs:
        raise LaunchError(f"the command wrote no log in {folder}")
    if len(logs) > 1:
        raise LaunchError(
            f"the command wrote {len(logs)} logs in {folder}: run one task per command"
        )
    if logs[0].suffix != ".json":
        raise LaunchError(f"the command wrote {logs[0].name}, not a JSON log")
    return logs[0]


def _say(line: str) -> None:
    print(stream_text(f"inspect_launch: {escape_terminal(line)}", sys.stderr), file=sys.stderr)


def launch(
    out: Path,
    command: Sequence[str],
    *,
    score: str | None = None,
    score_key: str | None = None,
    pass_at_least: Fraction | None = None,
) -> int:
    out = out.absolute()
    folder = log_folder(out)
    try:
        if not out.name.endswith(".jsonl"):
            raise LaunchError("--out must end in .jsonl")
        if not out.parent.is_dir():
            raise LaunchError("the folder of --out must exist")
        if os.path.lexists(out):
            raise LaunchError(f"--out already exists: {out}")
        check_command(command)
        try:
            # A new folder, so every log in it afterwards was written during this launch.
            os.mkdir(folder, 0o700)
        except FileExistsError:
            raise LaunchError(f"the log folder already exists: {folder}") from None
    except (LaunchError, OSError) as exc:
        _say(str(exc) if isinstance(exc, LaunchError) else f"cannot create {folder}")
        return REFUSED

    argv = [*command, "--log-format", "json", "--log-dir", str(folder)]
    if _option_value(command, "--epochs") is None:
        # One epoch per launch, whatever the task declares, and a log that states its epochs.
        argv += ["--epochs", "1"]
    try:
        code = subprocess.run(argv, check=False).returncode
    except OSError:
        _say(f"cannot start {command[0]}")
        return CANNOT_START
    except KeyboardInterrupt:
        return 130
    if code != 0:
        _say(f"the command ended with status {code}; no results were written")
        # A negative status is a signal on POSIX; report it the way a shell does.
        return 128 - code if code < 0 else code

    try:
        log = _only_log(folder)
        result = inspect_eval.read(
            log, score=score, score_key=score_key, pass_at_least=pass_at_least
        )
        if result.epochs != 1:
            raise LaunchError(
                f"the log has {result.epochs} epochs: check-change runs one epoch per round, so "
                "run the task with --epochs 1"
            )
        # Everything that reads the log runs before the rows are written.
        notices = list(result.notices)
        selection = escape_terminal(result.selection)
        leftover = write_new(out, neutral_jsonl(result, result.source_sha256, inspect_eval.READER))
    except (ValueError, OSError) as exc:
        _say(str(exc) if isinstance(exc, ValueError) else "cannot read the log folder")
        return REFUSED

    lines = summary(
        result,
        reader=inspect_eval.READER,
        digest=result.source_sha256,
        selection=selection,
        versions=inspect_eval.TESTED_VERSIONS,
        tool="Inspect AI",
        notices=notices,
    )
    lines.append(f"log: {escape_terminal(str(log))}")
    if leftover is not None:
        lines.append(f"Notice: could not remove temporary file {escape_terminal(leftover)}")
    # The results are written; a closed stdout must not turn the launch into a failure.
    with suppress(OSError):
        print(stream_text("\n".join(lines), sys.stdout), flush=True)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        prog="python -m arci.inspect_launch",
        usage=_USAGE,
        description="Run one inspect eval command and write its results as neutral JSONL.",
        allow_abbrev=False,
    )
    parser.add_argument("--out", required=True, type=Path, metavar="OUT.jsonl")
    parser.add_argument("--score", metavar="NAME", help="select one Inspect scorer by name")
    parser.add_argument(
        "--score-key", metavar="KEY", help="read this key of an Inspect score that is an object"
    )
    parser.add_argument(
        "--pass-at-least",
        metavar="RATIONAL",
        help="map numeric Inspect scores at or above this rational to pass",
    )
    # Everything after the first -- is the command, including options that look like ours.
    split = arguments.index("--") if "--" in arguments else len(arguments)
    values = parser.parse_args(arguments[:split])
    if split == len(arguments):
        parser.error("give the inspect eval command after --")
    try:
        threshold = pass_threshold(values.pass_at_least)
    except ValueError as exc:
        parser.error(str(exc))
    return launch(
        values.out,
        arguments[split + 1 :],
        score=values.score,
        score_key=values.score_key,
        pass_at_least=threshold,
    )


if __name__ == "__main__":
    raise SystemExit(main())
