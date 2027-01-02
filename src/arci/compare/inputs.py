"""Read one or two saved results into the two sides of a comparison."""

from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal, TypeVar, cast

from arci.compare.grades import CompareError, Grade, Run, Side
from arci.convert import pass_threshold
from arci.hashing import canonical_json, hash_bytes
from arci.importers import (
    claude_plugin_eval,
    decimal_in_bounds,
    harbor,
    inspect_eval,
    loads_json,
    promptfoo,
    round_label,
    skill_creator,
    swebench,
    waza,
)
from arci.importers.detect import Format, detect
from arci.importers.skill_creator import read_bounded

T = TypeVar("T")
MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 100_000
PASS_OR_FAIL = "pass or fail"
OLD_NEW = (("without_skill", "with_skill"), ("old_skill", "new_skill"), ("without", "with"))
"""Names of the two sides inside one file whose order is known."""


@dataclass(frozen=True)
class Options:
    fmt: Format | None = None
    grade: Grade | None = None
    old: str | None = None
    new: str | None = None
    score: str | None = None
    score_key: str | None = None
    pass_at_least: str | None = None


def _bytes(source: Path) -> bytes:
    raw = read_bounded(source, MAX_BYTES)
    if len(raw) > MAX_BYTES:
        raise CompareError("the file is larger than 64 MiB")
    if not raw.strip():
        raise CompareError("the file is empty")
    return raw


def _only(grade: Grade | None, held: Grade, tool: str) -> None:
    if grade is not None and grade != held:
        have, lack = ("pass or fail", "score") if held == "pass" else ("a score", "pass or fail")
        raise CompareError(f"{tool} gives {have} per run, so --grade {grade} finds no {lack}")


# --- JSONL and CSV


def _rows(text: str, fmt: Literal["jsonl", "csv"]) -> Iterator[tuple[int, dict[str, Any]]]:
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        header = reader.fieldnames or []
        if len(header) == 1 and re.search("[;\t]", header[0]):
            raise CompareError("the columns of a CSV file must be separated by commas")
        if "task_id" not in header or len(set(header)) != len(header):
            raise CompareError("a CSV file needs one header line with a task_id column")
        for row in reader:
            if None in row or None in row.values():
                raise CompareError(f"line {reader.line_num}: the number of columns differs")
            yield reader.line_num, cast("dict[str, Any]", row)
        return
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            value: object = loads_json(line)
        except RecursionError:
            raise CompareError(f"line {number}: JSON nesting is too deep") from None
        except ValueError:
            raise CompareError(f"line {number} is not a JSON object") from None
        if not isinstance(value, dict):
            raise CompareError(f"line {number} is not a JSON object")
        yield number, cast("dict[str, Any]", value)


def _score(value: object, where: str) -> Fraction | None:
    if value is None or value == "":
        return None
    if isinstance(value, str):
        if re.fullmatch(r"[0-9]{1,20}(\.[0-9]{1,40})?([eE][+-]?[0-9]{1,2})?", value) is None:
            raise CompareError(f"{where}: score must be a number from 0 to 1")
        value = Decimal(value)
    if isinstance(value, bool) or not isinstance(value, int | Decimal):
        raise CompareError(f"{where}: score must be a number from 0 to 1")
    number = Decimal(value)
    if not decimal_in_bounds(number) or not 0 <= number <= 1:
        raise CompareError(f"{where}: score must be a number from 0 to 1")
    return Fraction(number)


def _neutral(raw: bytes, fmt: Literal["jsonl", "csv"], grade: Grade | None) -> Side:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CompareError("the file is not valid UTF-8") from None
    parsed: list[tuple[str, object, str, Fraction | None, str | None]] = []
    columns: list[str] = []
    graded = False
    for line, row in _rows(text, fmt):
        where = f"line {line}"
        columns = columns or list(row)
        graded = graded or "outcome" in row or "score" in row
        test = row.get("task_id")
        if not isinstance(test, str) or not test.strip():
            raise CompareError(f"{where}: task_id must be a text")
        outcome = row.get("outcome")
        if outcome in (None, ""):
            outcome = ""
        elif outcome not in ("pass", "fail", "error"):
            raise CompareError(f"{where}: outcome must be pass, fail, error or empty")
        checksum = row.get("task_checksum")
        if checksum not in (None, ""):
            if not isinstance(checksum, str) or len(checksum) > 512:
                raise CompareError(f"{where}: task_checksum must be a text of at most 512 letters")
        else:
            checksum = None
        score = _score(row.get("score"), where)
        parsed.append((test, row.get("round"), outcome, score, checksum))
        if len(parsed) > MAX_ROWS:
            raise CompareError(f"the file holds more than {MAX_ROWS} rows")
    if not parsed:
        raise CompareError("the file holds no row")
    if not graded:
        # A grade under another name must not look like a judge that was down.
        shown = ", ".join(columns[:10]) + (", ..." if len(columns) > 10 else "")
        raise CompareError(f"the file has no outcome and no score column. It has: {shown}")
    has_outcome = any(outcome in ("pass", "fail") for _, _, outcome, *_ in parsed)
    has_score = any(score is not None for *_, score, _ in parsed)
    if grade is None:
        if has_outcome and has_score:
            raise CompareError("the file holds outcome and score; choose one with --grade")
        grade = "score" if has_score else "pass"
    elif not (has_score if grade == "score" else has_outcome):
        raise CompareError(f"--grade {grade}: the file holds no such grade")
    numbered = [number not in (None, "") for _, number, *_ in parsed]
    if any(numbered) and not all(numbered):
        raise CompareError("give every row a round, or none")
    if not any(numbered) and len({test for test, *_ in parsed}) != len(parsed):
        raise CompareError("a test appears twice; number its runs from 1 in a round column")
    runs: list[Run] = []
    for test, number, outcome, score, check in parsed:
        try:
            position = 1 if number in (None, "") else round_label(number)
        except ValueError:
            raise CompareError("round must be a whole number from 1") from None
        if position < 1:
            raise CompareError("round must be a whole number from 1")
        value = score if grade == "score" else _OUTCOMES.get(outcome)
        if outcome == "error":
            runs.append(Run(test, position, None, "crashed", check))
        else:
            runs.append(Run(test, position, value, "no grade" if value is None else None, check))
    return Side(
        fmt.upper(),
        hash_bytes(raw),
        grade,
        PASS_OR_FAIL if grade == "pass" else "a score from 0 to 1",
        tuple(runs),
    )


_OUTCOMES = {"pass": Fraction(1), "fail": Fraction(0)}


# --- files that hold several sides


def _choose(names: Iterable[str], wanted: str | None, label: str, *, alone: bool) -> str:
    """The side to read: the one asked for, the only one, or a refusal that lists them."""
    held = tuple(names)
    if wanted is None:
        if len(held) == 1 and alone:
            return held[0]
        shown = ", ".join(repr(name) for name in held)
        raise CompareError(f"the file holds these sides: {shown}. Say which with {label} NAME")
    if wanted in held:
        return wanted
    # A prompt number or a provider can be enough to tell promptfoo cells apart.
    near = [name for name in held if wanted in name.split(" ", 1)]
    if len(near) == 1:
        return near[0]
    shown = ", ".join(repr(name) for name in held)
    raise CompareError(f"{label} {wanted!r} is not one of the sides in the file: {shown}")


def _plugin(raw: bytes, name: str, grade: Grade | None) -> Side:
    arm = "with" if name == "with" else "without"
    result = claude_plugin_eval.read(raw, arm=arm, crashed_runs=True, incomplete=True)
    doc = cast("dict[str, Any]", json.loads(raw.decode("utf-8"), parse_float=Decimal))
    stored = [
        run
        for case in cast("list[dict[str, Any]]", doc["cases"])
        for run in cast("list[dict[str, Any]]", case["arms"].get(arm, []))
    ]
    runs: list[Run] = []
    for row, run in zip(result.rows, stored, strict=True):
        # The digest of the case (its prompt, its limits and its graders), and the graders that
        # Claude Code left out of the score. Another choice of arms can change these (record 0056).
        # Only a finished run says if a check of mocked calls counted. Without one, only the case
        # itself is known, so it has its own field.
        task, left_out = result.case_digests[row.task_id], result.left_out[row.task_id]
        check = None if left_out is None else json.dumps([task, *left_out])
        if row.outcome == "error":
            stopped = run["error"] is not None or "aborted" in run
            why: Literal["crashed", "no grade"] = "crashed" if stopped else "no grade"
            runs.append(Run(row.task_id, row.round or 1, None, why, check, task))
            continue
        value = (
            _score(run.get("score"), f"the case {row.task_id!r}")
            if grade == "score"
            else _OUTCOMES[row.outcome]
        )
        runs.append(
            Run(
                row.task_id,
                row.round or 1,
                value,
                None if value is not None else "no grade",
                check,
                task,
            )
        )
    notices = [] if result.problem_notice is None else [result.problem_notice]
    if result.partial:
        notices.append("the eval stopped early, so cases that never started may be unlisted.")
    return Side(
        "claude plugin eval",
        hash_bytes(raw),
        grade or "pass",
        "a weighted score from 0 to 1" if grade == "score" else PASS_OR_FAIL,
        tuple(runs),
        name=name,
        # runsPerCase keeps its own value when --runs overrides it, so it is not used (record 0022).
        listed=frozenset(result.case_digests),
        lists_all=not result.partial,
        version=result.tool_version,
        notices=tuple(notices),
    )


def _plugin_sides(raw: bytes) -> tuple[str, ...]:
    result = claude_plugin_eval.read(raw, arm="with", crashed_runs=True, incomplete=True)
    return ("without", "with") if result.has_without else ("with",)


def _skill(benchmark: skill_creator.Benchmark, name: str) -> Side:
    runs = [run for run in benchmark.runs if run.configuration == name]
    return Side(
        "skill-creator",
        benchmark.source_sha256,
        "score",
        "pass rate, a score from 0 to 1",
        tuple(
            Run(
                run.test,
                run.number,
                run.pass_rate,
                None if run.pass_rate is not None else "no grade",
                run.checks,
            )
            for run in runs
        ),
        name=name,
        listed=benchmark.tests or frozenset(),
        lists_all=benchmark.tests is not None,
        notices=()
        if benchmark.tests is not None
        else ("benchmark.json leaves out runs without a grade; its folder shows them.",),
    )


def _plain_promptfoo(action: Callable[[], T]) -> T:
    """The reader speaks to arci convert. Say its three common refusals in the user's words."""
    try:
        return action()
    except promptfoo.PromptfooError as exc:
        reason = str(exc)
        if reason.startswith("cache use reported"):
            reason = (
                "promptfoo reused cached answers, so this is not a fresh run. Run it again with "
                "--no-cache"
            )
        elif reason == "rounds of the selected cell have different task ids":
            reason = "a test has fewer repeats than the others. Run promptfoo again for all tests"
        elif reason.startswith("duplicate task id"):
            reason = (
                "two tests have the same description and variables, so they cannot be told apart"
            )
        raise CompareError(reason) from None


def _promptfoo(raw: bytes, name: str) -> Side:
    prompt, provider = name.split(" ", 1)
    result = _plain_promptfoo(
        lambda: promptfoo.read(raw, prompt=int(prompt), provider=provider, audit_grading=True)
    )
    runs = [
        Run(row.task_id, row.round or 1, None, "crashed", check)
        if row.outcome == "error"
        else Run(row.task_id, row.round or 1, None, "no grade", check)
        if row.crash is not None
        else Run(row.task_id, row.round or 1, _OUTCOMES[row.outcome], None, check)
        for row, check in zip(result.rows, result.audit_grades, strict=True)
    ]
    return Side(
        "promptfoo",
        hash_bytes(raw),
        "pass",
        PASS_OR_FAIL,
        tuple(runs),
        name=name,
        # The reader has checked that every test has as many rounds as runtimeOptions.repeat.
        planned=max(run.number for run in runs),
        version=result.tool_version,
        notices=_untested("promptfoo", result.tool_version, promptfoo.TESTED_VERSIONS),
    )


def _untested(tool: str, version: str | None, tested: tuple[str, ...]) -> tuple[str, ...]:
    if version in tested:
        return ()
    return (f"this reader was not tested with the version of {tool} that wrote the file.",)


# --- one tool, one side


def _swebench(raw: bytes) -> Side:
    report = swebench.read(raw)
    notices: list[str] = []
    if report.planned is None and report.total is not None:
        notices.append(
            f"the report counts {report.total} instances and names "
            f"{len(report.outcomes) + len(report.absent)}; the others cannot be compared."
        )
    if report.suspected:
        notices.append(
            f"the report marks {report.suspected} of its fails as possible trouble with the setup."
        )
    return Side(
        "SWE-bench",
        hash_bytes(raw),
        "pass",
        "resolved or not",
        tuple(
            Run(test, 1, None, "crashed" if outcome == "error" else "no grade")
            if outcome in (None, "error")
            else Run(test, 1, _OUTCOMES[outcome])
            for test, outcome in report.outcomes
        ),
        listed=frozenset(test for test, _ in report.outcomes) | frozenset(report.absent),
        lists_all=report.planned is not None,
        planned=1,
        notices=tuple(notices),
    )


_UNGRADED = frozenset(
    {
        "AddTestsDirError",
        "DownloadVerifierDirError",
        "VerifierTimeoutError",
        "RewardFileNotFoundError",
        "RewardFileEmptyError",
        "VerifierOutputParseError",
        "RegradeError",
    }
)
"""Harbor exceptions of the grading step: the agent finished and its work has no grade."""


def _harbor(source: Path, grade: Grade | None) -> Side:
    try:
        job = harbor.read(source, unfinished=True)
    except harbor.HarborError as exc:
        # The reader speaks to arci convert, which takes one job at a time.
        raise CompareError(
            re.sub(r"; convert each job folder on its own.*", "; give one job folder", str(exc))
        ) from None
    runs: list[Run] = []
    numbers: dict[str, int] = {}

    def add(
        test: str,
        value: Fraction | None,
        why: Literal["crashed", "no grade"] | None,
        check: str | None = None,
    ) -> None:
        numbers[test] = numbers.get(test, 0) + 1
        runs.append(Run(test, numbers[test], value, why, check))

    # A trial that never finished comes first: whatever ran after it may have replaced it.
    for test in job.unfinished:
        add(test, None, "crashed")
    ordered = sorted(
        job.trials, key=lambda t: (t.task_id, t.started is None, t.started or 0, t.trial_name, t.id)
    )
    for trial in ordered:
        if trial.outcome == "error" or trial.reward is None:
            lost = trial.exception_type is None or trial.exception_type in _UNGRADED
            add(trial.task_id, None, "no grade" if lost else "crashed", trial.task_checksum)
        else:
            add(
                trial.task_id,
                trial.reward if grade != "pass" else _OUTCOMES[trial.outcome],
                None,
                trial.task_checksum,
            )
    return Side(
        "Harbor",
        job.source_sha256,
        grade or "score",
        "solved or not (reward 1)" if grade == "pass" else "Harbor's reward, from 0 to 1",
        tuple(runs),
        planned=job.attempts,
        version=job.tool_version,
    )


def _inspect(source: Path, options: Options) -> Side:
    try:
        threshold = pass_threshold(options.pass_at_least)
    except ValueError as exc:
        raise CompareError(str(exc)) from None
    log = inspect_eval.read(
        source,
        score=options.score,
        score_key=options.score_key,
        pass_at_least=threshold,
        unfinished=True,
    )
    scorer = [log.score, log.score_key, None if threshold is None else str(threshold)]
    kinds = dict(log.id_types)
    # The id 1 and the id "1" are different samples, so their kind counts as part of the check.
    checks = {test: hash_bytes(canonical_json([*scorer, kind])) for test, kind in kinds.items()}
    runs = [
        Run(
            row.task_id,
            row.round or 1,
            None if cause is not None else _OUTCOMES[row.outcome],
            None if cause is None else "crashed" if cause == "crashed" else "no grade",
            checks[row.task_id],
        )
        for row, cause in zip(log.rows, log.causes, strict=True)
        # A sample that never ran is absent: the header lists it and no run stands for it.
        if cause != "absent"
    ]
    return Side(
        "Inspect AI",
        log.source_sha256,
        "pass",
        PASS_OR_FAIL,
        tuple(runs),
        listed=frozenset(kinds),
        lists_all=True,
        planned=log.epochs,
        version=log.tool_version,
        notices=_untested("Inspect AI", log.tool_version, inspect_eval.TESTED_VERSIONS),
    )


def _waza(raw: bytes, result: waza.WazaResult) -> Side:
    runs = [
        Run(
            row.task_id,
            row.round or 1,
            None if cause is not None else _OUTCOMES[row.outcome],
            None if cause is None else "crashed" if cause == "crashed" else "no grade",
            check,
        )
        for row, cause, check in zip(result.rows, result.causes, result.checks, strict=True)
        # A planned run that is not in the file is absent: the setting counts it.
        if cause != "absent"
    ]
    return Side(
        "Waza",
        hash_bytes(raw),
        "pass",
        PASS_OR_FAIL,
        tuple(runs),
        name=result.arm,
        listed=frozenset(result.tasks),
        # Task filters and fail_fast leave tasks out without a word.
        lists_all=False,
        planned=result.planned,
        notices=result.remarks,
    )


# --- one or two sources


@dataclass(frozen=True)
class _Source:
    """An opened source: the names of its sides, and how to read one of them."""

    names: tuple[str, ...]
    read: Callable[[str], Side]


def _open(source: Path, options: Options) -> _Source:
    if source.exists() and not (source.is_file() or source.is_dir()):
        raise CompareError("save piped data to a file first")
    fmt = options.fmt or detect(source)
    if fmt != "inspect" and any((options.score, options.score_key, options.pass_at_least)):
        raise CompareError("--score, --score-key and --pass-at-least are for Inspect logs")
    grade = options.grade
    if fmt == "harbor":
        return _Source(("",), lambda _name: _harbor(source, grade))
    if fmt == "inspect":
        _only(grade, "pass", "an Inspect log")
        return _Source(("",), lambda _name: _inspect(source, options))
    if fmt == "skill-creator":
        _only(grade, "score", "skill-creator")
        benchmark = skill_creator.read(source)
        return _Source(benchmark.configurations, lambda name: _skill(benchmark, name))
    raw = _bytes(source)
    if fmt in ("jsonl", "csv"):
        return _Source(("",), lambda _name: _neutral(raw, fmt, grade))
    if fmt == "swebench":
        _only(grade, "pass", "a SWE-bench report")
        return _Source(("",), lambda _name: _swebench(raw))
    if fmt == "claude-plugin-eval":
        return _Source(_plugin_sides(raw), lambda name: _plugin(raw, name, grade))
    if fmt == "waza":
        _only(grade, "pass", "a Waza result")
        held = waza.arms(raw)
        return _Source(tuple(held), lambda name: _waza(raw, held[name]))
    _only(grade, "pass", "promptfoo")
    cells = _plain_promptfoo(lambda: promptfoo.cells(raw))
    names = tuple(f"{cell.prompt} {cell.provider}" for cell in cells)
    return _Source(names, lambda name: _promptfoo(raw, name))


def _guarded(label: str, action: Callable[[], T]) -> T:
    """Put the side in front of a reader's reason for refusing a file."""
    try:
        return action()
    except FileNotFoundError:
        reason = "no such file or folder"
    except OSError:
        reason = "cannot read it"
    except RecursionError:
        reason = "JSON nesting is too deep"
    except (ValueError, OverflowError, csv.Error) as exc:
        # Every reader refuses with a ValueError whose text is written for the user.
        reason = str(exc)
    raise CompareError(f"{label}: {reason}" if label else reason)


def _default_sides(names: tuple[str, ...]) -> tuple[str, str]:
    if len(names) == 1:
        raise CompareError(f"give two files: this one holds one side, {names[0]!r}")
    known = [pair for pair in OLD_NEW if set(pair) <= set(names)]
    if len(known) == 1:
        return known[0]
    shown = ", ".join(repr(name) for name in names if name) or "none"
    raise CompareError(
        f"one file needs two sides whose order is known. It holds: {shown}. "
        "Say which is which with --old NAME --new NAME, or give a second file"
    )


def _read(opened: _Source, name: str, label: str) -> Side:
    return _guarded(label, lambda: opened.read(name))


def _named(opened: _Source, wanted: str | None, label: str) -> Side:
    """One side of its own file. Its name is shown only when the file holds others."""
    option = f"--{label.lower()}"
    if opened.names == ("",):
        if wanted is not None:
            raise CompareError(f"{label}: the file holds one side, so {option} does not apply")
        return _read(opened, "", label)
    try:
        name = _choose(opened.names, wanted, option, alone=True)
    except CompareError as exc:
        raise CompareError(f"{label}: {exc}") from None
    side = _read(opened, name, label)
    return side if len(opened.names) > 1 else replace(side, name=None)


def read_sides(old: Path, new: Path | None, options: Options) -> tuple[Side, Side]:
    """Read both sides from two sources, or from one that holds both."""
    first = _guarded("OLD" if new else "", lambda: _open(old, options))
    if new is None:
        if first.names == ("",):
            raise CompareError("give two files: this one holds one side")
        if options.old is None and options.new is None:
            names = _default_sides(first.names)
        else:
            names = (
                _choose(first.names, options.old, "--old", alone=False),
                _choose(first.names, options.new, "--new", alone=False),
            )
        if names[0] == names[1]:
            raise CompareError("--old and --new name the same side")
        return _read(first, names[0], "OLD"), _read(first, names[1], "NEW")
    second = _guarded("NEW", lambda: _open(new, options))
    return _named(first, options.old, "OLD"), _named(second, options.new, "NEW")


def read_plan(source: Path, sides: tuple[Side, Side], files: Iterable[Path]) -> tuple[str, ...]:
    """The planned tests: one name per line, or the task_id column of a JSONL or CSV file."""
    raw = _guarded("--plan", lambda: _bytes(source))
    if hash_bytes(raw) in {side.digest for side in sides} or any(
        source.resolve() == file.resolve() for file in files
    ):
        raise CompareError(
            "--plan is one of the two results. The list must come from what was planned, because "
            "a result cannot show the tests it lost"
        )

    def names() -> tuple[str, ...]:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise CompareError("the file is not valid UTF-8") from None
        suffix = source.suffix.lower()
        if suffix in (".jsonl", ".ndjson", ".csv"):
            fmt: Literal["jsonl", "csv"] = "csv" if suffix == ".csv" else "jsonl"
            found = [row.get("task_id") for _, row in _rows(text, fmt)]
        else:
            found = [line.strip() for line in text.splitlines() if line.strip()]
        if not all(isinstance(name, str) and name.strip() for name in found):
            raise CompareError("every row needs a task_id")
        return tuple(dict.fromkeys(cast("list[str]", found)))

    planned = _guarded("--plan", names)
    if not planned or len(planned) > MAX_ROWS:
        raise CompareError("--plan must name between 1 and 100,000 tests")
    return planned
