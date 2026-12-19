"""Load only the reviewed public CSV, with no external service or code from the review."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "independent-review-2026-12/data/tb2_trials.csv.gz"
SHA256 = "f4740bb8b48ad7b2388379b536c3fc25527b3717a912153f93ccc8e41ee7430c"
REVISION = "572b2614be2c0cb2527e14f5b1e4026f1072e6c1"
N = 89
K = 5


@dataclass(frozen=True)
class Trial:
    job: str
    trial: str
    start: datetime
    outcome: str
    timeout: bool
    checksum: str
    cost: Decimal | None

    @property
    def passed(self) -> bool:
        return self.outcome == "pass"

    @property
    def error(self) -> bool:
        return self.outcome == "error"


@dataclass(frozen=True)
class Submission:
    id: str
    name: str
    rows: tuple[tuple[Trial, ...], ...]
    extra_trials: int

    @property
    def trials(self) -> tuple[Trial, ...]:
        return tuple(t for row in self.rows for t in row)

    @property
    def n_pass(self) -> list[int]:
        return [sum(t.passed for t in row) for row in self.rows]

    @property
    def n_error(self) -> list[int]:
        return [sum(t.error for t in row) for row in self.rows]

    @property
    def signature(self) -> str:
        # Distinct signatures identify possible task differences, not proven content changes.
        raw = "\n".join(row[0].checksum for row in self.rows)
        return hashlib.sha256(raw.encode()).hexdigest()


def cost_summary(trials: Iterable[Trial]) -> dict[str, int | str]:
    available = [t.cost for t in trials if t.cost is not None]
    return {"reported": len(available), "reported_usd": str(sum(available, Decimal(0)))}


def load(path: Path = SOURCE) -> tuple[list[str], list[Submission], dict[str, Any]]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Terminal-Bench input SHA-256 mismatch")
    source = csv.DictReader(io.StringIO(gzip.decompress(data).decode("utf8")))
    table: dict[str, dict[str, list[Trial]]] = defaultdict(lambda: defaultdict(list))
    seen: set[tuple[str, str, str]] = set()
    naive = 0
    for row in source:
        name = row["submission"]
        task = row["task"].removeprefix("terminal-bench/")
        if task == "install-windows-3-11":
            task = "install-windows-3.11"
        key = name, row["job"], row["trial"]
        start = datetime.fromisoformat(row["started_at"])
        if start.tzinfo is None:
            naive += 1
            start = start.replace(tzinfo=UTC)
        expected = {"": "error", "1.0": "pass", "0.0": "fail"}[row["reward"]]
        if expected != row["outcome"] or key in seen:
            raise ValueError("Inconsistent outcome or duplicate trial key")
        seen.add(key)
        table[name][task].append(
            Trial(
                row["job"],
                row["trial"],
                start,
                expected,
                row["exception"] == "AgentTimeoutError",
                row["task_checksum"],
                Decimal(row["cost_usd"]) if row["cost_usd"] else None,
            )
        )
    tasks = sorted({t for sub in table.values() for t in sub})
    subs: list[Submission] = []
    incomplete: dict[str, int] = {}
    all_trials: list[Trial] = []
    high_error = 0
    for name, groups in sorted(table.items()):
        trials = [t for values in groups.values() for t in values]
        all_trials.extend(trials)
        if set(groups) != set(tasks) or min(map(len, groups.values())) < K:
            incomplete[name] = len(trials)
            high_error += 200 * sum(t.error for t in trials) > len(trials)
            continue
        rows = tuple(
            tuple(sorted(groups[t], key=lambda r: (r.start, r.trial, r.job))[:K]) for t in tasks
        )
        if any(len({t.checksum for t in selected}) != 1 for selected in rows):
            raise ValueError("Checksum changed inside an included task")
        subs.append(Submission(f"s{len(subs) + 1:02d}", name, rows, len(trials) - N * K))
        high_error += 200 * sum(t.error for row in rows for t in row) > N * K
    selected = [t for s in subs for t in s.trials]
    if (len(tasks), len(subs), len(all_trials)) != (N, 72, 32803):
        raise ValueError("Unexpected inventory")

    def timeout_counts(trials: list[Trial]) -> dict[str, int]:
        return dict(Counter(t.outcome for t in trials if t.timeout))

    return (
        tasks,
        subs,
        {
            "revision": REVISION,
            "sha256": SHA256,
            "raw_trials": len(all_trials),
            "raw_submissions": len(table),
            "raw_jobs": len({key[:2] for key in seen}),
            "naive_timestamps_assumed_utc": naive,
            "completed_submissions": len(subs),
            "exactly_five": sum(s.extra_trials == 0 for s in subs),
            "incomplete": incomplete,
            "later_trials": sum(s.extra_trials for s in subs),
            "tasks": N,
            "rounds": K,
            "selected_trials": len(selected),
            "raw_outcomes": dict(Counter(t.outcome for t in all_trials)),
            "selected_outcomes": dict(Counter(t.outcome for t in selected)),
            "raw_timeouts": timeout_counts(all_trials),
            "selected_timeouts": timeout_counts(selected),
            "raw_cost": cost_summary(all_trials),
            "selected_cost": cost_summary(selected),
            "checksum_groups": dict(Counter(s.signature for s in subs)),
            "multiple_jobs": sum(len({t.job for t in s.trials}) > 1 for s in subs),
            "submissions_over_half_percent_errors": high_error,
        },
    )
