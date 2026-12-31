"""What a run of one task says, and the log of all pairs (record 0054).

A campaign with the random-cases rule and its report use the same code here. The log holds three
facts of each launch that nothing else shows: the exit code, whether the time limit ended it, and
the SHA-256 of its result file. The report works out all the rest again and compares every byte.
"""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Literal, NamedTuple
from xml.etree import ElementTree

from arci.change_random_cases import CaseCampaign, Drawn
from arci.hashing import hash_bytes
from arci.importers import Row, junit
from arci.outcomes import read_outcome_rows
from arci.schema import Verdict
from arci.suite_schedule import Arm

CaseFormat = Literal["junit", "csv", "jsonl"]
SUFFIX: Mapping[str, str] = {"junit": "xml", "csv": "csv", "jsonl": "jsonl"}
ARMS: tuple[Arm, Arm] = ("baseline", "candidate")


def pair_folder(pair: int) -> str:
    return f"pairs/{pair:05d}"


class OtherTasks(ValueError):
    """The command ran something else than the one task that it was asked for."""

    def __init__(self, tasks: Sequence[str]) -> None:
        super().__init__(f"{len(tasks)} other tasks")
        self.tasks = tasks


class Repeated(ValueError):
    """The result file is a copy of an earlier one."""


class _Forgetful(set[tuple[str, int]]):
    """pytest writes two rows with one name if a test fails and its clean-up fails as well."""

    def __contains__(self, item: object) -> bool:
        return False


def read_rows(raw: bytes, fmt: CaseFormat, arm: Arm, number: int) -> tuple[Row, ...]:
    """All rows of a result file. Raises ValueError if it cannot be read."""
    source = raw.decode("utf-8-sig")
    if fmt == "junit":
        return junit.read(
            source, path="results", arm=arm, position=number, tasks=None, seen=_Forgetful()
        ).rows
    try:
        return read_outcome_rows(
            source, fmt=fmt, path="results", arm=arm, position=number, tasks=None
        ).rows
    except (csv.Error, ArithmeticError, RecursionError) as exc:
        # An open quote, a number that is far too large, or a million brackets.
        raise ValueError(str(exc) or type(exc).__name__) from exc


@dataclass(frozen=True)
class Run:
    """One launch of a pair: how it ended, and the bytes of its result file if there is one."""

    code: int
    timed_out: bool
    raw: bytes | None

    @property
    def usable(self) -> bool:
        """Whether its result file counts. Otherwise the file may still change, or be a rest."""
        return not self.timed_out and self.code in (0, 1)

    def result(self, task: str, fmt: CaseFormat, arm: Arm, pair: int) -> tuple[int | None, str]:
        """1 for a pass and 0 for a fail, or None with the reason why there is no usable result."""
        if self.timed_out:
            return None, "time limit"
        if self.code < 0:
            return None, f"ended by signal {-self.code}"
        if self.code > 1:
            return None, f"exit {self.code}"
        if self.raw is None:
            return None, "no result file"
        try:
            rows = read_rows(self.raw, fmt, arm, pair)
        except ValueError:
            return None, "unreadable result file"
        # Some tools also list the tasks that they left out, as skipped. Those are errors for ARCI.
        others = sorted({r.task_id for r in rows if r.task_id != task and r.outcome != "error"})
        if others:
            raise OtherTasks(others)
        mine = {(row.outcome, row.round) for row in rows if row.task_id == task}
        if not mine:
            return None, "no row for the task"
        if any(number != pair for _, number in mine):
            return None, "a row for another round"
        outcomes = {outcome for outcome, _ in mine}
        if "fail" in outcomes:
            return 0, ""
        return (None, "the row is an error") if "error" in outcomes else (1, "")


class Copies:
    """Finds a result file that is a copy of an earlier one of the same campaign.

    An evaluation that stopped early can leave the results of another run in place. A JUnit file
    with a time to a fraction of a second is never the same twice. Other files can be, so they are
    not compared.
    """

    def __init__(self) -> None:
        self._seen: dict[str, str] = {}

    def add(self, raw: bytes, fmt: CaseFormat, name: str) -> None:
        if fmt != "junit":
            return
        try:
            root = ElementTree.fromstring(raw)
        except (ElementTree.ParseError, ValueError, LookupError):  # also an unknown encoding
            return
        stamps = [e.get("timestamp", "") for e in root.iter() if e.tag.startswith("testsuite")]
        if not any(re.search(r"[.,]\d*[1-9]", stamp) for stamp in stamps):
            return
        earlier = self._seen.setdefault(hash_bytes(raw), name)
        if earlier != name:
            raise Repeated(f"{name} is the same file as {earlier}, down to the time of the run")


class Lost(NamedTuple):
    """A launch without a usable result."""

    pair: int
    arm: Arm
    task: str
    why: str


class CaseLog:
    """Feeds the results of each group to the campaign and writes one line for each pair."""

    def __init__(self, campaign: CaseCampaign, fmt: CaseFormat, copies: Copies) -> None:
        self.campaign = campaign
        self.fmt: CaseFormat = fmt
        self.copies = copies
        self.lost: list[Lost] = []
        self._hash = sha256()

    def read(self, drawn: Drawn, arm: Arm, run: Run) -> tuple[int | None, str]:
        """The result of one launch. Raises OtherTasks or Repeated, which end the campaign."""
        task = self.campaign.rule.tasks[drawn.case]
        if run.raw is not None and run.usable:
            # Before the tasks: an old file can also be one of another task.
            name = f"{pair_folder(drawn.pair)}/{arm}.{SUFFIX[self.fmt]}"
            self.copies.add(run.raw, self.fmt, name)
        return run.result(task, self.fmt, arm, drawn.pair)

    def settle(self, group: Sequence[Drawn], runs: Mapping[tuple[int, Arm], Run]) -> bytes:
        """Take the results of a whole group. Returns its lines of the log."""
        results: list[tuple[int, int] | None] = []
        lines: list[str] = []
        for drawn in group:
            line: dict[str, Any] = {
                "pair": drawn.pair,
                "group": self.campaign.group,
                "task": self.campaign.rule.tasks[drawn.case],
                "first": ARMS[0 if drawn.old_first else 1],
            }
            values: list[int | None] = []
            for arm in ARMS:
                run = runs[drawn.pair, arm]
                value, why = self.read(drawn, arm, run)
                values.append(value)
                if why:
                    self.lost.append(Lost(drawn.pair, arm, line["task"], why))
                line[arm] = {
                    "exit": run.code,
                    "timed_out": run.timed_out,
                    "sha256": hash_bytes(run.raw) if run.usable and run.raw is not None else None,
                    "result": why or ("pass" if value else "fail"),
                }
            old, new = values
            results.append(None if old is None or new is None else (old, new))
            lines.append(json.dumps(line, separators=(",", ":")) + "\n")
        self.campaign.settle(results)
        data = "".join(lines).encode()
        self._hash.update(data)
        return data

    @property
    def digest(self) -> str:
        """The SHA-256 of the whole log so far."""
        return self._hash.hexdigest()

    @property
    def over(self) -> bool:
        return (
            self.campaign.verdict is not Verdict.INCONCLUSIVE
            or self.campaign.pairs >= self.campaign.rule.max_pairs
        )
