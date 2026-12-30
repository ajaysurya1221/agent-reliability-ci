"""Read only the observations needed for a diagnostic report."""

from __future__ import annotations

import csv
import io
import stat
from collections.abc import Iterator
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal

from arci.convert import pass_threshold
from arci.hashing import hash_bytes
from arci.importers import (
    OutcomeError,
    OutcomeValue,
    harbor,
    inspect_eval,
    loads_json,
    promptfoo,
    waza,
)
from arci.outcomes import read_outcome_rows
from arci.timestamps import parsed_timestamp


class InputProblem(ValueError):
    """Only authored, value-free advice may reach the CLI through this exception."""


@dataclass(frozen=True)
class Trial:
    task: str
    round: int
    outcome: OutcomeValue
    started: Fraction | None = None
    timeout: bool | None = None
    checksum: str | None = None


@dataclass(frozen=True)
class Arm:
    reader: str
    sha256: str
    trials: tuple[Trial, ...]
    # Comparison inputs stay private. They are never part of the aggregate report.
    inspect_score: tuple[str, str | None, Fraction | None] | None = field(default=None, repr=False)
    inspect_ids: tuple[tuple[str, str], ...] = field(default=(), repr=False)
    promptfoo_grades: tuple[tuple[str, str | None], ...] = field(default=(), repr=False)


@dataclass(frozen=True)
class Options:
    fmt: str | None = None
    prompt: int | None = None
    provider: str | None = None
    score: str | None = None
    score_key: str | None = None
    pass_at_least: str | None = None


def _extras(source: str, fmt: str) -> Iterator[dict[str, Any]]:
    # Identities and outcomes have already passed the canonical importer.
    if fmt == "csv":
        yield from csv.DictReader(io.StringIO(source, newline=""), strict=True)
    else:
        for line in source.split("\n"):
            if line.strip():
                yield loads_json(line)


def _metadata(row: dict[str, Any], key: str) -> str | None:
    v: object = row.get(key)
    if v is None or v == "":
        return None
    if not isinstance(v, str) or len(v) > 512:
        raise InputProblem(f"Use a string of at most 512 characters for {key}, or leave it empty.")
    return v


def _neutral(
    raw: bytes, fmt: Literal["jsonl", "csv"], arm: Literal["baseline", "candidate"]
) -> list[Trial]:
    source = raw.decode("utf-8-sig")
    parsed = read_outcome_rows(source, fmt=fmt, path="input", arm=arm, position=1, tasks=None)
    obs: list[Trial] = []
    for r, fields in zip(parsed.rows, _extras(source, fmt), strict=True):
        start = _metadata(fields, "started_at")
        exc = _metadata(fields, "exception")
        if r.outcome is None:
            raise InputProblem("Set outcome to pass, fail or error.")
        try:
            started = parsed_timestamp(start) if start else None
        except ValueError:
            raise InputProblem(
                "Use a valid started_at timestamp with a UTC offset, such as 2026-01-01T00:00:00Z."
            ) from None
        obs.append(
            Trial(
                r.task_id,
                r.round,
                r.outcome,
                started,
                (exc == "AgentTimeoutError") if "exception" in fields else None,
                _metadata(fields, "task_checksum"),
            )
        )
    return obs


def _regular_bytes(source: Path) -> bytes:
    with source.open("rb") as f:
        raw = f.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise InputProblem("The input exceeds the 64 MiB limit for this format.")
    return raw


def _read_arm(
    source: Path, options: Options, arm: Literal["baseline", "candidate"], fmt: str
) -> Arm:
    info = source.stat()
    if not stat.S_ISREG(info.st_mode) and not (fmt == "harbor" and stat.S_ISDIR(info.st_mode)):
        if stat.S_ISDIR(info.st_mode):
            raise InputProblem("Choose a regular file or use --from harbor for a job directory.")
        raise InputProblem("Expected a regular file. Save piped or stdin data to a file first.")
    if fmt not in ("csv", "jsonl", "inspect", "promptfoo", "harbor", "waza"):
        raise InputProblem(
            "Use .csv or .jsonl, or specify --from csv, jsonl, inspect, promptfoo, harbor or waza."
        )
    if not info.st_size and stat.S_ISREG(info.st_mode):
        raise InputProblem("The file is empty. Supply at least one recorded trial.")
    if fmt != "promptfoo" and (options.prompt is not None or options.provider is not None):
        raise InputProblem("Use --prompt and --provider only with --from promptfoo.")
    if fmt != "inspect" and any(
        x is not None for x in (options.score, options.score_key, options.pass_at_least)
    ):
        raise InputProblem("Use --score, --score-key and --pass-at-least only with --from inspect.")
    items: list[Trial] = []
    inspect_score = None
    inspect_ids: tuple[tuple[str, str], ...] = ()
    promptfoo_grades: tuple[tuple[str, str | None], ...] = ()
    if fmt == "harbor":
        job = harbor.read(source)
        digest = job.source_sha256
        ordered = sorted(
            job.trials,
            key=lambda t: (t.task_id, t.started is None, t.started or 0, t.trial_name, t.id),
        )
        for row, t in zip(job.rows, ordered, strict=True):
            items.append(
                Trial(
                    row.task_id,
                    row.round or 1,
                    row.outcome,
                    t.started,
                    t.has_agent_timeout,
                    t.task_checksum,
                )
            )
    elif fmt == "inspect":
        try:
            threshold = pass_threshold(options.pass_at_least)
        except ValueError:
            raise InputProblem("Give --pass-at-least as a fraction such as 1/2.") from None
        log = inspect_eval.read(
            source,
            score=options.score,
            score_key=options.score_key,
            pass_at_least=threshold,
        )
        digest = log.source_sha256
        inspect_score = (log.score, log.score_key, log.pass_at_least)
        inspect_ids = log.id_types
        items = [Trial(r.task_id, r.round or 1, r.outcome) for r in log.rows]
    else:
        raw = _regular_bytes(source)
        digest = hash_bytes(raw)
        if fmt == "promptfoo":
            run = promptfoo.read(
                raw, prompt=options.prompt, provider=options.provider, audit_grading=True
            )
            promptfoo_grades = tuple(
                (r.task_id, grade) for r, grade in zip(run.rows, run.audit_grades, strict=True)
            )
            items = [Trial(r.task_id, r.round or 1, r.outcome) for r in run.rows]
        elif fmt == "waza":
            held = waza.read(raw)
            items = [
                Trial(r.task_id, r.round or 1, r.outcome, checksum=check)
                for r, check in zip(held.rows, held.checks, strict=True)
            ]
        else:
            items = _neutral(raw, fmt, arm)
    if not 1 <= len(items) <= 100000:
        raise InputProblem("Supply between 1 and 100,000 rows per input.")
    if any(t.round < 1 or not t.task.strip() for t in items):
        raise InputProblem("Use a nonempty task_id and positive round numbers starting at 1.")
    if len({(t.task, t.round) for t in items}) != len(items):
        raise InputProblem("Duplicate task/round pair. Supply one outcome per task per round.")
    return Arm(
        fmt,
        digest,
        tuple(sorted(items, key=lambda t: (t.task, t.round))),
        inspect_score,
        inspect_ids,
        promptfoo_grades,
    )


def _advice(exc: Exception, fmt: str) -> str:
    # Importer messages can include paths, task IDs, grades or available
    # selectors. Use them only to classify the failure, never in output.
    if isinstance(exc, FileNotFoundError):
        return "Input not found. Check the local path."
    if isinstance(exc, OSError):
        return "Cannot read the input. Check permissions and the local path."
    if isinstance(exc, UnicodeError):
        return "Save the input as valid UTF-8."
    msg = str(exc)
    if fmt == "inspect":
        if msg == inspect_eval.UNREADABLE_COMPRESSION:
            return "Use Inspect JSON or a Python with Zstandard support."
        if msg in (inspect_eval.NOT_AN_ARCHIVE, inspect_eval.UNSUPPORTED_COMPRESSION):
            return "Cannot read the .eval archive. Export the Inspect log as JSON."
        if msg.startswith("the log status is"):
            return "Choose a completed Inspect log with status success."
        if msg.startswith(("--score ", "the log has ", "the log declares no scorer")):
            return "Choose a declared Inspect scorer with --score."
        if msg.endswith("set --pass-at-least"):
            return "Numeric Inspect scores need --pass-at-least as a fraction such as 1/2."
        if "--score-key" in msg or "score value has no key" in msg:
            return "For nested Inspect scores, select one existing field with --score-key."
        return "Check the Inspect log's eval, sample IDs, epochs and score values."
    if fmt == "promptfoo":
        if msg.startswith("selection matches"):
            return "Select exactly one promptfoo cell with --prompt and --provider."
        if "cache use reported" in msg:
            return "The export reports cached responses. Use an uncached promptfoo export."
        if "round" in msg or "repeatIndex" in msg:
            return "Check promptfoo repeatIndex and supply one row per task in each repeat."
        return "Supply a promptfoo v3 JSON export with consistent results and statistics."
    if fmt == "harbor":
        if msg.startswith("the same trial appears twice"):
            return "The Harbor job contains duplicate trial IDs. Check the exported trial set."
        if "symbolic link" in msg:
            return "Use regular Harbor trial files and directories without internal symlinks."
        if "reward" in msg:
            return "Check Harbor reward_valid and the verifier reward in the range 0 to 1."
        return (
            "Supply one complete Harbor job folder or a trial result.json "
            "with task_name and trial_name."
        )
    if fmt == "waza":
        if msg == waza.TWO_ARMS:
            return (
                "The file holds runs with and without the skill. Write one side as JSONL with "
                "arci convert --from waza --arm with, then audit that."
            )
        if msg in (waza.STOPPED, waza.HARBOR_GAP):
            return (
                "Waza marked the file as incomplete, so runs can be missing. Supply a complete one."
            )
        if msg == waza.REGRADED or msg.endswith(waza.MIXED):
            return "waza grade renewed only a part of the grades. Supply the file from waza run."
        return "Supply one Waza result file with a test_id per task and a run_number per run."
    if isinstance(exc, OutcomeError):
        if msg.startswith("duplicate outcome for "):
            return "Duplicate task/round pair. Supply a unique round number for each repeat."
        if msg.startswith("outcome "):
            return "Set outcome to pass, fail or error on every row."
        if "gives round on some rows" in msg:
            return "Supply round on every row, or omit it for one observation per task."
    if msg.startswith(("invalid round", "round or epoch must")):
        return "Use positive integer round numbers starting at 1, with at most nine digits."
    if msg == "invalid task id":
        return "Use a nonempty string task_id on every row."
    if msg == "input has no records":
        return "Supply at least one recorded trial."
    if msg == "duplicate JSON key":
        return "Duplicate JSON key. Use each field name only once per row."
    if fmt == "csv":
        return "Check CSV column counts and unique headers including task_id and outcome."
    return "Use one JSON object per line with a string task_id and an outcome."


def read_arm(source: Path, options: Options, arm: Literal["baseline", "candidate"]) -> Arm:
    fmt = options.fmt or source.suffix.lower().lstrip(".")
    try:
        return _read_arm(source, options, arm, fmt)
    except InputProblem:
        raise
    except (OSError, ValueError, OverflowError, RecursionError, csv.Error) as exc:
        if source == Path("-") and isinstance(exc, FileNotFoundError):
            raise InputProblem("Save stdin to a regular file and supply its path.") from None
        raise InputProblem(_advice(exc, fmt)) from None
