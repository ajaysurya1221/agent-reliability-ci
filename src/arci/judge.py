"""Decide whether a model judge is stable enough to gate on, from repeated grades of fixed outputs.

The user grades the same frozen agent outputs K times with the same judge and passes one label
file per judge run. A task is unstable when its pass and fail labels disagree across the runs.
The decision is an exact one-sided binomial test of the unstable share against a stated limit.
ARCI calls no judge and reads only the labels.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal, cast

from arci.crashes import CAVEAT
from arci.importers import OutcomeError, OutcomeValue
from arci.importers.pytest_failure import crash_names
from arci.outcome_report import escape_terminal
from arci.outcomes import read_outcome_rows
from arci.schema import EXIT_CODES, Verdict

DEFAULT_LIMIT = Fraction(1, 20)
DEFAULT_ALPHA = Fraction(1, 20)
MIN_RUNS = 3
SHOWN_TASKS = 10

SCOPE = (
    "The share judged is over these tasks and these frozen outputs, graded by this judge "
    "configuration.",
    "A task that agreed in every run can still flip in a later run; more runs find more of them.",
    "Stability is not correctness: a judge can agree with itself and still be wrong.",
    "ARCI read the labels and ran nothing. It did not verify that the outputs were frozen, that "
    "the runs happened, or that this is the judge your comparison uses.",
)


@dataclass(frozen=True)
class TaskLabels:
    task_id: str
    labels: tuple[OutcomeValue | None, ...]
    crashes: int = 0  # labels read as fail although no check said no (record 0041)

    @property
    def errored(self) -> bool:
        return any(label in (None, "error") for label in self.labels)

    @property
    def unstable(self) -> bool:
        graded = {label for label in self.labels if label in ("pass", "fail")}
        return len(graded) > 1

    @property
    def passes(self) -> int:
        return sum(label == "pass" for label in self.labels)

    @property
    def fails(self) -> int:
        return sum(label == "fail" for label in self.labels)


@dataclass(frozen=True)
class JudgeDecision:
    verdict: Verdict
    reasons: tuple[str, ...]
    runs: int = 0
    tasks: tuple[TaskLabels, ...] = ()
    limit: Fraction = DEFAULT_LIMIT
    alpha: Fraction = DEFAULT_ALPHA
    max_errored: int = 0
    unstable: int = 0
    errored: int = 0
    upper: float | None = None
    lower: float | None = None

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.verdict]

    @property
    def input_error(self) -> bool:
        """True when no labels were judged: the files could not be read or did not match."""
        return self.verdict is Verdict.ERROR and not self.tasks


def _at_most_scaled(x: int, n: int, p: Fraction) -> int:
    """d**n * P(X <= x) for X ~ Binomial(n, p) with p = a/d, as an exact integer."""
    if x < 0:
        return 0
    x = min(x, n)
    a, d = p.numerator, p.denominator
    b = d - a
    # Walk k down from x to 0 so every step is an exact integer multiply or division.
    comb = math.comb(n, x)
    a_power = a**x
    b_power = b ** (n - x)
    total = 0
    for k in range(x, -1, -1):
        total += comb * a_power * b_power
        if k:
            comb = comb * k // (n - k + 1)
            a_power //= a
            b_power *= b
    return total


def tail_at_most(x: int, n: int, p: Fraction) -> Fraction:
    """P(X <= x) for X ~ Binomial(n, p), exactly."""
    return Fraction(_at_most_scaled(x, n, p), p.denominator**n)


def tail_at_least(x: int, n: int, p: Fraction) -> Fraction:
    """P(X >= x) for X ~ Binomial(n, p), exactly."""
    if x <= 0:
        return Fraction(1)
    return 1 - tail_at_most(x - 1, n, p)


# Floating-point log tails are trusted only this far from the threshold; closer than this the
# decision falls back to exact integers. lgamma sums lose far less than this at any n here.
_FLOAT_MARGIN = 1e-6


def _float_side(log_tail: float, alpha: Fraction) -> bool | None:
    """True or False when the float log tail is clearly on one side of alpha, else None."""
    gap = log_tail - _log_fraction(alpha)
    if gap <= -_FLOAT_MARGIN:
        return True
    if gap >= _FLOAT_MARGIN:
        return False
    return None


def _at_most_within(x: int, n: int, p: Fraction, alpha: Fraction) -> bool:
    """P(X <= x) <= alpha: a clear float answer, otherwise exact integers."""
    if x < 0:
        return True
    clear = _float_side(_log_tail_at_most(min(x, n), n, float(p)), alpha)
    if clear is not None:
        return clear
    scaled = _at_most_scaled(x, n, p)
    return scaled * alpha.denominator <= alpha.numerator * p.denominator**n


def _at_least_within(x: int, n: int, p: Fraction, alpha: Fraction) -> bool:
    """P(X >= x) <= alpha: a clear float answer, otherwise exact integers."""
    if x <= 0:
        return alpha >= 1
    if x > n:
        return True
    # P(X >= x | p) = P(n - X <= n - x | 1 - p).
    clear = _float_side(_log_tail_at_most(n - x, n, float(1 - p)), alpha)
    if clear is not None:
        return clear
    whole = p.denominator**n
    rest = whole - _at_most_scaled(x - 1, n, p)
    return rest * alpha.denominator <= alpha.numerator * whole


def _log_fraction(value: Fraction) -> float:
    """log of a positive rational without underflow."""
    return math.log(value.numerator) - math.log(value.denominator)


def _log_tail_at_most(x: int, n: int, p: float) -> float:
    """log P(X <= x) in floating point."""
    if x >= n or p <= 0.0:
        return 0.0
    if p >= 1.0:
        return -math.inf
    log_p, log_q = math.log(p), math.log1p(-p)
    base = math.lgamma(n + 1)
    terms = [
        base - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * log_p + (n - k) * log_q
        for k in range(x + 1)
    ]
    peak = max(terms)
    return peak + math.log(sum(math.exp(term - peak) for term in terms))


def upper_bound(x: int, n: int, alpha: Fraction) -> float:
    """One-sided Clopper-Pearson upper bound at level 1 - alpha, for display."""
    if x >= n:
        return 1.0
    target = _log_fraction(alpha)
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        if middle in (low, high):
            break
        if _log_tail_at_most(x, n, middle) > target:
            low = middle
        else:
            high = middle
    return high


def lower_bound(x: int, n: int, alpha: Fraction) -> float:
    """One-sided Clopper-Pearson lower bound at level 1 - alpha, for display."""
    if x <= 0:
        return 0.0
    # P(X >= x | p) = P(n - X <= n - x | 1 - p), so mirror the upper bound.
    return 1.0 - upper_bound(n - x, n, alpha)


def decide(
    tasks: Sequence[TaskLabels],
    *,
    limit: Fraction = DEFAULT_LIMIT,
    alpha: Fraction = DEFAULT_ALPHA,
    max_errored: int | None = None,
) -> JudgeDecision:
    """Judge the unstable share of tasks against ``limit``.

    An errored task counts as unstable for PASS and as stable for BLOCK, so an error never helps
    either verdict. PASS needs P(X <= unstable + errored | n, limit) <= alpha; BLOCK needs
    P(X >= unstable | n, limit) <= alpha. Both are decided in exact integer arithmetic.
    """
    if not 0 < limit < 1:
        raise OutcomeError("--max-unstable must be strictly between 0 and 1")
    if not 0 < alpha < Fraction(1, 2):
        raise OutcomeError("--alpha must be strictly between 0 and 1/2")
    if max_errored is not None and max_errored < 0:
        raise OutcomeError("--max-errored must not be negative")
    n = len(tasks)
    if n == 0:
        raise OutcomeError("no tasks were graded")
    runs = len(tasks[0].labels)
    errored = sum(task.errored for task in tasks)
    unstable = sum(task.unstable and not task.errored for task in tasks)
    allowed = math.ceil(n / 100) if max_errored is None else max_errored

    def made(verdict: Verdict, reason: str, *, bounds: bool = True) -> JudgeDecision:
        return JudgeDecision(
            verdict,
            (reason,),
            runs=runs,
            tasks=tuple(tasks),
            limit=limit,
            alpha=alpha,
            max_errored=allowed,
            unstable=unstable,
            errored=errored,
            upper=upper_bound(unstable + errored, n, alpha) if bounds else None,
            lower=lower_bound(unstable, n, alpha) if bounds else None,
        )

    if errored > allowed:
        return made(
            Verdict.ERROR,
            f"{errored} tasks have an errored or missing label; at most {allowed} are allowed",
            bounds=False,
        )
    confidence = _percent(1 - alpha)
    if _at_most_within(unstable + errored, n, limit, alpha):
        decision = made(Verdict.PASS, "")
        return _with_reason(
            decision,
            f"the unstable share is below {_percent(limit)}: upper bound "
            f"{_percent(cast(float, decision.upper))} at confidence {confidence}",
        )
    if _at_least_within(unstable, n, limit, alpha):
        decision = made(Verdict.BLOCK, "")
        return _with_reason(
            decision,
            f"the unstable share is above {_percent(limit)}: lower bound "
            f"{_percent(cast(float, decision.lower))} at confidence {confidence}",
        )
    decision = made(Verdict.INCONCLUSIVE, "")
    return _with_reason(
        decision,
        f"the interval [{_percent(cast(float, decision.lower))}, "
        f"{_percent(cast(float, decision.upper))}] contains the limit {_percent(limit)}; "
        "more tasks would narrow it",
    )


def _with_reason(decision: JudgeDecision, reason: str) -> JudgeDecision:
    return JudgeDecision(
        decision.verdict,
        (reason,),
        runs=decision.runs,
        tasks=decision.tasks,
        limit=decision.limit,
        alpha=decision.alpha,
        max_errored=decision.max_errored,
        unstable=decision.unstable,
        errored=decision.errored,
        upper=decision.upper,
        lower=decision.lower,
    )


def _percent(value: Fraction | float) -> str:
    number = float(value) * 100
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _format(path: str, fmt: str) -> Literal["csv", "jsonl", "junit"]:
    if fmt != "auto":
        return cast(Literal["csv", "jsonl", "junit"], fmt)
    suffix = Path(path).suffix
    formats: dict[str, Literal["csv", "jsonl", "junit"]] = {
        ".csv": "csv",
        ".jsonl": "jsonl",
        ".xml": "junit",
    }
    if suffix not in formats:
        raise OutcomeError(f"{path}: check-judge reads .csv, .jsonl or JUnit .xml label files")
    return formats[suffix]


def _read_one(
    path: str, position: int, fmt: str
) -> tuple[dict[str, OutcomeValue | None], frozenset[str] | None]:
    """One judge run: the label of each task, and the tasks whose fail is a crash.

    The second is None if looking for them failed.
    """
    shown = path
    try:
        source = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise OutcomeError(f"{shown}: cannot be read as UTF-8 text ({exc})") from None
    try:
        parsed = read_outcome_rows(
            source,
            fmt=_format(path, fmt),
            path=path,
            arm="baseline",
            position=position,
            tasks=None,
        )
    except (OutcomeError, ValueError, csv.Error, RecursionError) as exc:
        message = str(exc).replace(" for baseline ", " for ") or type(exc).__name__
        if shown in message:
            raise OutcomeError(message) from None
        raise OutcomeError(f"{shown}: {message}") from None
    if len(parsed.rounds) != 1:
        raise OutcomeError(
            f"{shown}: holds {len(parsed.rounds)} rounds; give one file per judge run"
        )
    crashed: frozenset[str] | None = frozenset()
    if _format(path, fmt) == "junit":
        # Record 0041: a fault in the warning never changes the answer or the exit status.
        crashed = None
        with suppress(Exception):
            crashed = frozenset(crash_names(source))
    return {row.task_id: row.outcome for row in parsed.rows}, crashed


def load_runs(paths: Sequence[str], *, fmt: str = "auto") -> tuple[TaskLabels, ...]:
    """Read one label file per judge run and align them by task id."""
    if len(paths) < MIN_RUNS:
        raise OutcomeError(
            f"check-judge needs at least {MIN_RUNS} judge runs of the same outputs; "
            f"{len(paths)} given"
        )
    resolved = [str(Path(path).resolve()) for path in paths]
    if len(set(resolved)) != len(resolved):
        raise OutcomeError("the same label file is given twice; each judge run needs its own file")
    runs = [_read_one(path, position, fmt) for position, path in enumerate(paths, start=1)]
    by_run = [labels for labels, _ in runs]
    found = [crashed for _, crashed in runs if crashed is not None]
    if len(found) < len(runs):
        found = []  # a count of the other runs alone would mislead
    first = set(by_run[0])
    for path, labels in zip(paths[1:], by_run[1:], strict=True):
        if set(labels) != first:
            missing = sorted(first - set(labels))[:3]
            extra = sorted(set(labels) - first)[:3]
            raise OutcomeError(
                f"{path}: task ids differ from {paths[0]} "
                f"(missing {missing}, extra {extra}); every judge run must grade the same "
                "frozen outputs"
            )
    return tuple(
        TaskLabels(
            task,
            tuple(labels[task] for labels in by_run),
            sum(task in crashed for crashed in found),
        )
        for task in sorted(first)
    )


def _crash_lines(crashed: Sequence[TaskLabels]) -> list[str]:
    labels = sum(task.crashes for task in crashed)
    count = (
        "1 fail label is an exception" if labels == 1 else f"{labels} fail labels are exceptions"
    )
    where = "1 task" if len(crashed) == 1 else f"{len(crashed)} tasks"
    return [
        f"Warning: {count}, not the judge's answer, on {where}.",
        "A judge that is down in every run looks stable, and one that is down in some can look "
        "unstable.",
        "If the judge broke, make the test skip when that happens and run the judge again.",
        CAVEAT,
    ]


def render(decision: JudgeDecision, *, shown: int = SHOWN_TASKS) -> str:
    lines = [f"arci check-judge: {decision.verdict.value}"]
    lines.extend(f"  {escape_terminal(reason)}" for reason in decision.reasons)
    if decision.tasks:
        n = len(decision.tasks)
        lines.append("")
        lines.append(
            f"  {n} tasks x {decision.runs} judge runs: {decision.unstable} unstable, "
            f"{decision.errored} with an errored label (allowed {decision.max_errored}); "
            f"limit {_percent(decision.limit)}, alpha {decision.alpha}"
        )
        flaky = [task for task in decision.tasks if task.unstable or task.errored]
        flaky.sort(key=lambda task: (-min(task.passes, task.fails), task.task_id))
        if flaky:
            lines.append("")
            lines.append("  Tasks whose labels disagreed or errored (pass/fail/error):")
            for task in flaky[:shown]:
                other = len(task.labels) - task.passes - task.fails
                lines.append(
                    f"    {escape_terminal(task.task_id)}  {task.passes}/{task.fails}/{other}"
                )
            if len(flaky) > shown:
                lines.append(f"    ... and {len(flaky) - shown} more (--json lists every one)")
        crashed = [task for task in decision.tasks if task.crashes]
        if crashed:
            lines.append("")
            lines.extend(f"  {line}" for line in _crash_lines(crashed))
        lines.append("")
        lines.extend(f"  {line}" for line in SCOPE)
    return "\n".join(lines) + "\n"


def as_json(decision: JudgeDecision) -> dict[str, Any]:
    return {
        "schema": "arci-judge-stability/1",
        "verdict": decision.verdict.value,
        "exit_code": decision.exit_code,
        "reasons": list(decision.reasons),
        "runs": decision.runs,
        "tasks": len(decision.tasks),
        "unstable": decision.unstable,
        "errored": decision.errored,
        "max_errored": decision.max_errored,
        "limit": str(decision.limit),
        "alpha": str(decision.alpha),
        "lower": decision.lower,
        "upper": decision.upper,
        "unstable_tasks": [
            {"task_id": task.task_id, "labels": list(task.labels)}
            for task in decision.tasks
            if task.unstable or task.errored
        ],
    }


def _fraction(value: str) -> Fraction:
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise argparse.ArgumentTypeError(f"not a number or fraction: {value!r}") from None


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "runs", nargs="+", metavar="LABELS", help="one label file per judge run of the same outputs"
    )
    parser.add_argument(
        "--max-unstable",
        type=_fraction,
        default=DEFAULT_LIMIT,
        metavar="SHARE",
        help="largest acceptable share of tasks whose labels disagree (default 1/20)",
    )
    parser.add_argument("--alpha", type=_fraction, default=DEFAULT_ALPHA, metavar="P")
    parser.add_argument(
        "--max-errored",
        type=int,
        default=None,
        metavar="N",
        help="tasks with an errored label allowed before ERROR (default 1%% of tasks, rounded up)",
    )
    parser.add_argument("--format", choices=("auto", "csv", "jsonl", "junit"), default="auto")
    parser.add_argument("--json", action="store_true", help="print the decision as JSON")


def check_judge(
    runs: Sequence[str],
    *,
    limit: Fraction = DEFAULT_LIMIT,
    alpha: Fraction = DEFAULT_ALPHA,
    max_errored: int | None = None,
    fmt: str = "auto",
) -> JudgeDecision:
    try:
        tasks = load_runs(runs, fmt=fmt)
        return decide(tasks, limit=limit, alpha=alpha, max_errored=max_errored)
    except (OutcomeError, ValueError, csv.Error, RecursionError) as exc:
        return JudgeDecision(Verdict.ERROR, (str(exc),), limit=limit, alpha=alpha)


def gate_on_judge(runs: Sequence[str]) -> tuple[JudgeDecision, int | None]:
    """Check the judge before check-change starts.

    The report goes to stderr. Returns the decision and an exit code to stop with, or None when
    the judge check answered PASS and the campaign may start.
    """
    decision = check_judge(runs)
    print(render(decision), end="", file=sys.stderr)
    if decision.verdict is Verdict.PASS:
        return decision, None
    return decision, decision.exit_code if decision.verdict is Verdict.ERROR else 2


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="arci check-judge",
        description="Is a model judge stable enough to gate on? Grade the same frozen outputs "
        "at least three times and pass one label file per run.",
        allow_abbrev=False,
    )
    add_arguments(parser)
    try:
        options = parser.parse_args(list(argv))
    except SystemExit as exc:
        return 0 if exc.code == 0 else 3
    decision = check_judge(
        options.runs,
        limit=options.max_unstable,
        alpha=options.alpha,
        max_errored=options.max_errored,
        fmt=options.format,
    )
    if options.json:
        print(json.dumps(as_json(decision), indent=2))
    elif decision.input_error:
        print(f"error: {escape_terminal(decision.reasons[0])}", file=sys.stderr)
    else:
        print(render(decision), end="")
    return decision.exit_code
