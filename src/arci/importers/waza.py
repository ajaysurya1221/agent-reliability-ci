"""Read the runs of one Waza result file as pass, fail and error rows.

``waza run EVAL -o FILE`` writes one JSON file per model. It holds every run of every task, and with
``--baseline`` a second arm without the skill in ``baseline_outcome``. A run follows waza's own
status: ``passed`` is a pass, ``failed`` a fail, ``error`` an error. A run that no check graded has
no grade, so it is an error too: waza skipped the checks, there were none, or every check that
failed could not run. An assertion that raised is a fail: a wrong answer can cause that. A planned
run that the file does not hold is an error as well.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, Literal, cast

from arci.hashing import canonical_json, hash_bytes
from arci.importers import OutcomeValue, loads_json
from arci.importers.promptfoo import PromptfooRow as ExportRow

READER = "waza/1"
MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 100_000
# Real files nest 11 levels. The reader bounds depth itself so the refusal is the same on every
# Python version (3.14 parses inputs that 3.13 refuses).
MAX_DEPTH = 64
# Every planned run writes its test_id again, so a long one makes a small file grow without limit.
MAX_ID = 1_000
Cause = Literal["crashed", "no grade", "absent"]
# What a failed check says: the answer missed it, it raised an error, or it could not run at all.
Failure = Literal["missed", "raised", "broken"]
VERSION_NOTICE = (
    "this reader was checked against waza 0.42.9, 0.43.0 and waza main at commit b0f05ae1. The "
    "file does not name the waza version that wrote it."
)
TWO_ARMS = "select --arm with or without: the file holds runs with the skill and runs without it"
STOPPED = "the file is marked as incomplete: waza was stopped before all runs were done"
HARBOR_GAP = (
    "the file is marked as incomplete: the Harbor job does not hold its planned number of trials"
)
REGRADED = (
    "waza grade has graded only the side with the skill again, so the two sides cannot be "
    "compared. Use the file from waza run --baseline"
)
MIXED = (
    "the status is passed, but a check in it failed. waza grade does not repeat the checks "
    "between two turns. Use the file from waza run"
)
_INCOMPLETE = {
    STOPPED: "waza was stopped early, so tasks that never started may be unlisted. A check that "
    "ran at that moment can have failed for this reason.",
    HARBOR_GAP: "the Harbor job does not hold its planned number of trials, so runs and whole "
    "tasks may be missing.",
}
# How the message of an errored run starts when the agent finished and its checks did not:
# from waza run, from waza grade, and from waza's import of Harbor jobs.
_UNGRADED = re.compile(
    r"running graders: |checkpoint after_turn=[0-9]+ grader error: "
    r"|failed to run grader |failed to create grader "
    r"|grading failed: |unsupported graders for Harbor import: "
    r"|no verifier rewards or gradable graders "
)
# Ctrl-C reaches a check program too. It can die before waza notes that it was canceled.
_INTERRUPTED = ("signal: interrupt", "signal: terminated")
_SHOWN = 60


class WazaError(ValueError):
    """A fixed reason for refusing a result file."""


@dataclass(frozen=True)
class WazaResult:
    """One arm: its planned runs in file order, and why a run has no grade."""

    rows: tuple[ExportRow, ...]
    causes: tuple[Cause | None, ...]
    # What graded the run: a digest of its prompt and of the names and types of its checks.
    checks: tuple[str | None, ...]
    tasks: tuple[str, ...]
    planned: int
    arm: str | None
    model: str | None
    skill: str | None
    engine: str | None
    retried: int
    cached: int
    # Runs that failed only because an assertion raised an error.
    raised: int
    # STOPPED, HARBOR_GAP or None.
    incomplete: str | None
    tool_version: str | None = None

    @property
    def selection(self) -> str:
        arm = "" if self.arm is None else f"arm: {self.arm}, "
        return (
            f"selected {arm}model: {self.model or 'unknown'}, skill: {self.skill or 'none'}, "
            f"engine: {self.engine or 'unknown'}, tasks: {len(self.tasks)}, "
            f"runs per task: {self.planned}"
        )

    @property
    def remarks(self) -> tuple[str, ...]:
        """What the grades cannot show. The sentences never quote the file."""
        found: list[str] = []
        if self.incomplete is not None:
            found.append(_INCOMPLETE[self.incomplete])
        if self.retried:
            found.append(
                f"{_count(self.retried, 'run')} had more than one try (max_attempts). Each "
                "earlier try failed, and the file does not show it."
            )
        if self.cached:
            found.append(
                f"the runs of {_count(self.cached, 'task')} come from waza's cache, so from an "
                "earlier command."
            )
        if self.raised:
            found.append(
                f"{_count(self.raised, 'run')} failed only because a check raised an error. A "
                "wrong answer can cause that, and so can a mistake in the check."
            )
        return tuple(found)

    @property
    def notices(self) -> tuple[str, ...]:
        """The same for arci convert, which has no other place to say what became an error."""
        counts = Counter(self.causes)
        found = [VERSION_NOTICE, *self.remarks]
        if counts["no grade"]:
            found.append(
                f"{_count(counts['no grade'], 'run')} without a grade, so counted as error: "
                "skipped checks, no checks, or a check that could not run."
            )
        if counts["absent"]:
            found.append(
                f"{_count(counts['absent'], 'planned run')} not in the file, so counted as error."
            )
        return tuple(f"Notice: {notice}" for notice in found)


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _named(test: str) -> str:
    shown = test if len(test) <= _SHOWN else test[: _SHOWN - 3] + "..."
    return f"task {json.dumps(shown, ensure_ascii=False)}"


def _object(value: object, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise WazaError(f"{name} must be an object")
    return cast("dict[str, Any]", value)


def _list(value: object, name: str) -> list[object]:
    if not isinstance(value, list):
        raise WazaError(f"{name} must be a list")
    return cast("list[object]", value)


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _bounded_depth(doc: object) -> None:
    pending: list[tuple[object, int]] = [(doc, 1)]
    while pending:
        value, depth = pending.pop()
        if isinstance(value, dict):
            children: list[object] = list(cast("dict[str, object]", value).values())
        elif isinstance(value, list):
            children = cast("list[object]", value)
        else:
            continue
        if depth > MAX_DEPTH:
            raise WazaError("JSON nesting is too deep")
        pending.extend((child, depth + 1) for child in children)


def _document(raw: bytes) -> dict[str, Any]:
    if len(raw) > MAX_BYTES:
        raise WazaError("the file is larger than 64 MiB")
    try:
        doc: object = loads_json(raw.decode("utf-8-sig"))
        _bounded_depth(doc)
        # Includes unknown fields, keys, and strings in the arm that is not selected.
        json.dumps(doc, ensure_ascii=False, default=str).encode("utf-8")
    except WazaError:
        raise
    except UnicodeEncodeError:
        raise WazaError("lone surrogate in JSON string") from None
    except RecursionError:
        raise WazaError("JSON nesting is too deep") from None
    except (ValueError, ArithmeticError) as exc:
        if str(exc) == "duplicate JSON key":
            raise WazaError("duplicate JSON key") from None
        raise WazaError("the file is not valid UTF-8 JSON") from None
    return _object(doc, "the result file")


def _schema(doc: dict[str, Any]) -> None:
    # Files without a version are older than the field. Waza itself reads every 1.x.
    version = doc.get("schemaVersion")
    if version is not None and (
        not isinstance(version, str) or re.fullmatch(r"(1\.[0-9]{1,9})?", version.strip()) is None
    ):
        raise WazaError("unsupported schemaVersion. This reader takes version 1.x")


def _checks(
    run: dict[str, Any], where: str, stopped: bool
) -> tuple[list[tuple[str, str]], set[Failure]]:
    """The name and type of every check, and what the failed ones say."""
    checks: list[tuple[str, str]] = []
    failures: set[Failure] = set()
    turns = run.get("checkpoints")
    for holder in (run, *(_list(turns, f"{where}: checkpoints") if turns is not None else ())):
        held = _object(holder, f"{where}: a checkpoint").get("validations")
        if held is None:
            continue
        for name, entry in _object(held, f"{where}: validations").items():
            check = _object(entry, f"{where}: a check")
            if type(check.get("passed")) is not bool:
                raise WazaError(f"{where}: passed must be true or false in every check")
            checks.append((name, _text(check.get("type")) or ""))
            if not check["passed"]:
                failures.add(_failure(check, stopped))
    return checks, failures


def _failure(check: dict[str, Any], stopped: bool) -> Failure:
    if not isinstance(check.get("details"), dict):
        return "missed"
    details = cast("dict[str, object]", check["details"])
    if details.get("operational_error") or (
        stopped and check.get("type") == "program" and details.get("exit_error") in _INTERRUPTED
    ):
        return "broken"
    errors, failures = details.get("evaluation_errors"), details.get("failures")
    # Each error is also listed as a failure. One more failure is one that the answer missed.
    if (
        not isinstance(errors, dict | list)
        or not errors
        or not isinstance(failures, list)
        or len(cast("list[object]", failures)) > len(cast("list[object]", errors))
    ):
        return "missed"
    # In a text check only a pattern that is not valid gives an error, whatever the answer was. A
    # code check catches every exception, also one that comes from a wrong answer.
    return "broken" if check.get("type") == "text" else "raised"


@dataclass(frozen=True)
class _Graded:
    outcome: OutcomeValue
    cause: Cause | None = None
    check: str | None = None
    raised: bool = False


def _run(run: dict[str, Any], where: str, stopped: bool) -> _Graded:
    status = run.get("status")
    checks, failures = _checks(run, where, stopped)
    if status == "error":
        message = run.get("error_msg")
        ungraded = isinstance(message, str) and _UNGRADED.match(message) is not None
        return _Graded("error", "no grade" if ungraded else "crashed")
    if status not in ("passed", "failed", "skipped"):
        raise WazaError(f"{where}: status must be passed, failed, error or skipped")
    if status == "passed" and failures:
        raise WazaError(f"{where}: {MIXED}")
    if status == "skipped" or failures == {"broken"} or (status == "passed" and not checks):
        return _Graded("error", "no grade")
    prompt = run.get("prompt")
    if prompt is not None and not isinstance(prompt, str):
        raise WazaError(f"{where}: prompt must be a text")
    digest = hash_bytes(canonical_json([prompt or "", sorted(checks)]))
    raised = "raised" in failures and "missed" not in failures
    return _Graded("pass" if status == "passed" else "fail", None, digest, raised)


def _tasks(doc: dict[str, Any], planned: int) -> Iterator[tuple[dict[str, Any], str]]:
    tasks = _list(doc.get("tasks"), "tasks")
    if not tasks:
        raise WazaError("the file holds no task")
    if len(tasks) * planned > MAX_ROWS:
        raise WazaError(f"the file plans more than {MAX_ROWS:,} runs")
    seen: set[str] = set()
    for entry in tasks:
        task = _object(entry, "a task")
        test = _text(task.get("test_id"))
        if test is None:
            raise WazaError("every task needs a test_id that is not empty")
        if len(test) > MAX_ID:
            raise WazaError(f"a test_id is longer than {MAX_ID:,} characters")
        if test in seen:
            raise WazaError(
                f"{_named(test)} is in the file twice, so its runs cannot be told apart. Give "
                "every task its own id"
            )
        seen.add(test)
        yield task, test


def _incomplete(*documents: dict[str, Any]) -> str | None:
    found: str | None = None
    for document in documents:
        if document.get("metadata") is None:
            continue
        metadata = _object(document["metadata"], "metadata")
        harbor = metadata.get("harbor")
        if metadata.get("incomplete") is True:
            found = STOPPED
        elif isinstance(harbor, dict) and cast("dict[str, Any]", harbor).get("incomplete") is True:
            found = HARBOR_GAP
    return found


def _arm(doc: dict[str, Any], name: str | None, whole: dict[str, Any]) -> WazaResult:
    incomplete = _incomplete(doc, whole)
    config = _object(doc.get("config"), "config")
    planned = config.get("runs_per_test")
    if type(planned) is not int or planned < 1:
        raise WazaError("config.runs_per_test must be a whole number from 1")
    rows: list[ExportRow] = []
    causes: list[Cause | None] = []
    checks: list[str | None] = []
    names: list[str] = []
    retried = cached = raised = 0
    for task, test in _tasks(doc, planned):
        names.append(test)
        cached += task.get("cached") is True
        runs: dict[int, dict[str, Any]] = {}
        held = task.get("runs")
        for entry in _list(held, f"{_named(test)}: runs") if held is not None else ():
            run = _object(entry, f"{_named(test)}: a run")
            number = run.get("run_number")
            if type(number) is not int or not 1 <= number <= planned:
                raise WazaError(
                    f"{_named(test)}: run_number must be a whole number from 1 to "
                    f"config.runs_per_test, which is {planned}"
                )
            if number in runs:
                raise WazaError(f"{_named(test)}: run {number} is in the file twice")
            runs[number] = run
        for number in range(1, planned + 1):
            graded = _Graded("error", "absent")
            if number in runs:
                where = f"{_named(test)}, run {number}"
                graded = _run(runs[number], where, incomplete == STOPPED)
                attempts = runs[number].get("attempts")
                retried += type(attempts) is int and attempts > 1
                raised += graded.raised
            rows.append(ExportRow(test, graded.outcome, number if planned > 1 else None))
            causes.append(graded.cause)
            checks.append(graded.check)
    return WazaResult(
        rows=tuple(rows),
        causes=tuple(causes),
        checks=tuple(checks),
        tasks=tuple(names),
        planned=planned,
        arm=name,
        model=_text(config.get("model_id")),
        skill=_text(doc.get("skill")),
        engine=_text(config.get("engine_type")),
        retried=retried,
        cached=cached,
        raised=raised,
        incomplete=incomplete,
    )


def arms(raw: bytes) -> dict[str, WazaResult]:
    """Every arm of the file: ``without`` and ``with`` the skill, or one arm named ``""``."""
    doc = _document(raw)
    _schema(doc)
    if doc.get("baseline_outcome") is None:
        if doc.get("is_baseline") is True:
            raise WazaError(
                "waza was stopped during --baseline, and the file holds only runs without the skill"
            )
        return {"": _arm(doc, None, doc)}
    without = _object(doc["baseline_outcome"], "baseline_outcome")
    if without.get("baseline_outcome") is not None:
        raise WazaError("baseline_outcome must not hold another baseline_outcome")
    held = {"without": _arm(without, "without", doc), "with": _arm(doc, "with", doc)}
    # waza run --baseline ends by writing skill_impact into every task of the side with the skill.
    # waza grade drops it from each task that it grades again, and leaves the other side as it was.
    if held["with"].incomplete is None and any(
        task.get("skill_impact") is None for task in doc["tasks"]
    ):
        raise WazaError(REGRADED)
    return held


def read(raw: bytes, *, arm: str | None = None) -> WazaResult:
    """The complete runs of one arm. ``arms`` is for arci compare, which counts what is missing."""
    held = arms(raw)
    if "" in held:
        if arm is not None:
            raise WazaError("--arm is for a file from waza run --baseline; this one holds one arm")
        arm = ""
    elif arm is None:
        raise WazaError(TWO_ARMS)
    result = held[arm]
    if result.incomplete is not None:
        raise WazaError(result.incomplete)
    return result
