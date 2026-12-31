"""Convert a captured evaluation export into neutral, source-bound JSONL rows."""

from __future__ import annotations

import os
import re
import sys
import tempfile
from collections import Counter
from contextlib import suppress
from fractions import Fraction
from pathlib import Path
from typing import TextIO

from arci.hashing import canonical_json, hash_bytes
from arci.importers import claude_plugin_eval, harbor, inspect_eval, promptfoo, waza
from arci.importers.promptfoo import PromptfooError, PromptfooResult
from arci.importers.skill_creator import read_bounded
from arci.outcome_report import escape_terminal

_EXISTING_RESULTS = (
    "These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; "
    "the error bound needs fresh runs (arci check-change)."
)


Converted = (
    PromptfooResult
    | claude_plugin_eval.PluginEvalResult
    | harbor.HarborResult
    | inspect_eval.InspectResult
    | waza.WazaResult
)


def neutral_jsonl(result: Converted, source_sha256: str, reader: str | None = None) -> bytes:
    if reader is None:
        reader = (
            claude_plugin_eval.READER
            if isinstance(result, claude_plugin_eval.PluginEvalResult)
            else harbor.READER
            if isinstance(result, harbor.HarborResult)
            else inspect_eval.READER
            if isinstance(result, inspect_eval.InspectResult)
            else waza.READER
            if isinstance(result, waza.WazaResult)
            else promptfoo.READER
        )
    lines: list[bytes] = []
    for row in result.rows:
        record: dict[str, object] = {
            "task_id": row.task_id,
            "outcome": row.outcome,
            "reader": reader,
            "source_sha256": source_sha256,
        }
        if row.round is not None:
            record["round"] = row.round
        lines.append(canonical_json(record) + b"\n")
    return b"".join(lines)


def _remove_temporary(path: str) -> str | None:
    for _ in range(3):
        try:
            os.unlink(path)
        except FileNotFoundError:
            return None
        except OSError:
            continue
        return None
    return path


def write_new(out: Path, content: bytes) -> str | None:
    """Publish the whole content at a path that must not exist; never a partial file."""
    try:
        fd, temporary = tempfile.mkstemp(dir=out.parent)
    except OSError as exc:
        raise PromptfooError("cannot create output file") from exc
    error: OSError | None = None
    try:
        with os.fdopen(fd, "wb") as stream:
            if stream.write(content) != len(content):
                raise OSError("short write")
        os.link(temporary, out)
    except OSError as exc:
        error = exc
    finally:
        leftover = _remove_temporary(temporary)
    if error is not None:
        reason = (
            "output already exists"
            if isinstance(error, FileExistsError)
            else "cannot write output file"
        )
        if leftover is not None:
            reason += f" (could not remove temporary file {leftover})"
        raise PromptfooError(reason) from error
    return leftover


def stream_text(text: str, stream: TextIO) -> str:
    """Preserve printable Unicode when the destination encoding supports it."""
    encoding = getattr(stream, "encoding", None) or "utf-8"
    return text.encode(encoding, errors="backslashreplace").decode(encoding)


def pass_threshold(value: str | None) -> Fraction | None:
    """Read --pass-at-least in the form arci verdict-rule takes: a rational n/d."""
    if value is None:
        return None
    if re.fullmatch(r"[+-]?[0-9]{1,400}/[1-9][0-9]{0,399}", value) is None:
        raise ValueError("--pass-at-least must be a rational n/d, for example 1/2")
    return Fraction(value)


def summary(
    result: Converted,
    *,
    reader: str,
    digest: str,
    selection: str,
    versions: tuple[str, ...] | None,
    tool: str,
    notices: list[str],
) -> list[str]:
    """What was read, for the terminal: reader, source digest, selection, counts, notices."""
    version = escape_terminal(result.tool_version or "unknown")
    counts = Counter(row.outcome for row in result.rows)
    lines = [
        f"reader: {reader}",
        f"tool version: {version}",
        f"source_sha256: {digest}",
        selection,
        f"rows: {len(result.rows)}, rounds: {len({row.round for row in result.rows})}",
        f"pass: {counts['pass']}, fail: {counts['fail']}, error: {counts['error']}",
    ]
    crashes = sum(row.crash in promptfoo.CRASHES for row in result.rows)
    if any(row.crash not in (None, *promptfoo.CRASHES) for row in result.rows):
        lines.append("Notice: ARCI could not look for fails that hold no answer from their check.")
    elif crashes:
        noun = "1 fail has" if crashes == 1 else f"{crashes} fails have"
        lines.append(
            f"Notice: {noun} no answer from promptfoo's judge or assertion, which broke. The rows "
            "do not show it, so arci verdict reads a wrong answer and cannot warn about it."
        )
    if versions is not None and result.tool_version not in versions:
        lines.append(f"Notice: {reader} was not tested with {tool} version {version}.")
    lines.extend(escape_terminal(notice) for notice in notices)
    return lines


def convert(
    source: Path,
    out: Path,
    *,
    fmt: str = "promptfoo",
    prompt: int | None = None,
    provider: str | None = None,
    arm: str | None = None,
    score: str | None = None,
    score_key: str | None = None,
    pass_at_least: str | None = None,
) -> int:
    try:
        if not out.name.endswith(".jsonl"):
            raise PromptfooError("output must end in .jsonl")
        if out.resolve() == source.resolve():
            raise PromptfooError("output must differ from the source")
        if not out.parent.is_dir():
            raise PromptfooError("output folder must exist")
        if fmt != "inspect" and not (score is None and score_key is None and pass_at_least is None):
            raise ValueError("--score, --score-key and --pass-at-least are only for inspect")
        notices: list[str] = []
        result: Converted
        versions: tuple[str, ...] | None
        if fmt == "inspect":
            if arm is not None or prompt is not None or provider is not None:
                raise ValueError("--arm, --prompt and --provider do not apply to inspect")
            result = inspect_eval.read(
                source,
                score=score,
                score_key=score_key,
                pass_at_least=pass_threshold(pass_at_least),
            )
            reader, versions, tool = inspect_eval.READER, inspect_eval.TESTED_VERSIONS, "Inspect AI"
            selection = escape_terminal(result.selection)
            notices.extend(result.notices)
            digest = result.source_sha256
        elif fmt == "harbor":
            if arm is not None or prompt is not None or provider is not None:
                raise ValueError("--arm, --prompt and --provider do not apply to harbor")
            if out.resolve().is_relative_to(source.resolve()):
                raise ValueError("output must not be inside the source folder")
            # A job is a folder of trial files: the reader hashes a manifest of what it read.
            result = harbor.read(source)
            # The tool version comes from the job's lock.json when it records one; the reader's
            # own notice states what it was checked against instead of a version list.
            reader, versions, tool = harbor.READER, None, "harbor"
            selection = escape_terminal(result.selection)
            notices.extend(result.notices)
            digest = result.source_sha256
        elif fmt == "waza":
            if prompt is not None or provider is not None:
                raise ValueError("--prompt and --provider are only available for promptfoo")
            try:
                raw = read_bounded(source, waza.MAX_BYTES)
            except OSError as exc:
                raise ValueError("cannot read source file") from exc
            result = waza.read(raw, arm=arm)
            # The file does not name the version of waza: a notice says what was checked.
            reader, versions, tool = waza.READER, None, "waza"
            selection = escape_terminal(result.selection)
            notices.extend(result.notices)
            digest = hash_bytes(raw)
        else:
            try:
                raw = source.read_bytes()
            except OSError as exc:
                raise PromptfooError("cannot read source file") from exc
            if fmt == "promptfoo":
                if arm is not None:
                    raise PromptfooError("--arm is only available for claude-plugin-eval and waza")
                result = promptfoo.read(raw, prompt=prompt, provider=provider)
                reader, versions, tool = promptfoo.READER, promptfoo.TESTED_VERSIONS, "promptfoo"
                selection = f"selected cell: {escape_terminal(str(result.selected_cell))}"
                if result.cache is True:
                    notices.append(
                        "Notice: the cache was on, so answers may come from earlier runs "
                        "that the file cannot show."
                    )
            elif fmt == "claude-plugin-eval":
                if prompt is not None or provider is not None:
                    raise ValueError("--prompt and --provider are only available for promptfoo")
                result = claude_plugin_eval.read(raw, arm=arm, crashed_runs=True)
                reader, versions, tool = (
                    claude_plugin_eval.READER,
                    claude_plugin_eval.TESTED_VERSIONS,
                    "claude plugin eval",
                )
                selection = f"selected arm: {result.arm}"
                if result.problem_notice is not None:
                    notices.append(result.problem_notice)
                if result.paired:
                    notices.append(
                        "Both arms come from one run of claude plugin eval. "
                        "Pairing is by case and run position."
                    )
            else:
                raise ValueError("unknown source format")
            digest = hash_bytes(raw)
        leftover = write_new(out, neutral_jsonl(result, digest, reader))
    except (ValueError, OSError) as exc:
        print(stream_text(f"convert: {escape_terminal(str(exc))}", sys.stderr), file=sys.stderr)
        return 3

    lines = summary(
        result,
        reader=reader,
        digest=digest,
        selection=selection,
        versions=versions,
        tool=tool,
        notices=notices,
    )
    lines.append(_EXISTING_RESULTS)
    if leftover is not None:
        lines.append(f"Notice: could not remove temporary file {escape_terminal(leftover)}")
    try:
        print(stream_text("\n".join(lines), sys.stdout), flush=True)
    except Exception:
        # Publication succeeded. Keep the interpreter's shutdown flush from
        # retrying a failed write to the process's stdout (which would exit 120).
        if sys.stdout is sys.__stdout__:
            with suppress(OSError, ValueError):
                sys.stdout.close()
    return 0
