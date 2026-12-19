"""Read only the observations needed for a diagnostic report."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterator
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal

from arci.convert import pass_threshold
from arci.hashing import hash_bytes
from arci.importers import OutcomeValue, harbor, inspect_eval, loads_json, promptfoo
from arci.outcomes import read_outcome_rows
from arci.timestamps import parsed_timestamp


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
        raise ValueError("invalid diagnostic metadata")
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
            raise ValueError("missing outcome")
        obs.append(
            Trial(
                r.task_id,
                r.round,
                r.outcome,
                parsed_timestamp(start) if start else None,
                (exc == "AgentTimeoutError") if "exception" in fields else None,
                _metadata(fields, "task_checksum"),
            )
        )
    return obs


def _regular_bytes(source: Path) -> bytes:
    with source.open("rb") as f:
        raw = f.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise ValueError("input exceeds 64 MiB")
    return raw


def read_arm(source: Path, options: Options, arm: Literal["baseline", "candidate"]) -> Arm:
    fmt = options.fmt or source.suffix.lower().lstrip(".")
    if fmt != "harbor" and not source.is_file():
        raise ValueError("expected a regular file")
    if fmt != "promptfoo" and (options.prompt is not None or options.provider is not None):
        raise ValueError("prompt and provider require promptfoo")
    if fmt != "inspect" and any(
        x is not None for x in (options.score, options.score_key, options.pass_at_least)
    ):
        raise ValueError("scorer options require inspect")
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
        log = inspect_eval.read(
            source,
            score=options.score,
            score_key=options.score_key,
            pass_at_least=pass_threshold(options.pass_at_least),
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
        elif fmt in ("jsonl", "csv"):
            items = _neutral(raw, fmt, arm)
        else:
            raise ValueError("choose an input format")
    if not 1 <= len(items) <= 100000:
        raise ValueError("expected 1 to 100000 rows")
    if any(t.round < 1 or not t.task.strip() for t in items):
        raise ValueError("invalid task or round")
    if len({(t.task, t.round) for t in items}) != len(items):
        raise ValueError("duplicated task and round")
    return Arm(
        fmt,
        digest,
        tuple(sorted(items, key=lambda t: (t.task, t.round))),
        inspect_score,
        inspect_ids,
        promptfoo_grades,
    )
