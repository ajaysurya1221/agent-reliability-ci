"""Decide whether a model judge is stable enough to gate on, from repeated grades of fixed outputs.

The user grades the same frozen agent outputs K times with the same judge and passes one label
file per judge run. A task is unstable when its pass and fail labels disagree across the runs.
The decision is an exact one-sided binomial test of the unstable share against a stated limit.
ARCI calls no judge and reads only the labels.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Literal, cast

from arci.importers import OutcomeError, OutcomeValue
from arci.outcomes import read_outcome_rows
from arci.schema import EXIT_CODES, Verdict

DEFAULT_LIMIT = Fraction(1, 20)
DEFAULT_ALPHA = Fraction(1, 20)
MIN_RUNS = 3

SCOPE = (
    "The share judged is over these tasks and these frozen outputs, graded by this judge "
    "configuration.",
    "A task that agreed in every run can still flip in a later run; more runs find more of them.",
    "Stability is not correctness: a judge can agree with itself and still be wrong.",
    "ARCI read the labels and ran nothing. It did not verify that the outputs were frozen or "
    "that the runs happened.",
)


@dataclass(frozen=True)
class TaskLabels:
    task_id: str
    labels: tuple[OutcomeValue | None, ...]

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


def _tail_at_most(x: int, n: int, p: Fraction) -> Fraction:
    """P(X <= x) for X ~ Binomial(n, p), exactly."""
    q = 1 - p
    return sum((math.comb(n, k) * p**k * q ** (n - k) for k in range(x + 1)), Fraction(0))


def _tail_at_least(x: int, n: int, p: Fraction) -> Fraction:
    """P(X >= x) for X ~ Binomial(n, p), exactly."""
    if x <= 0:
        return Fraction(1)
    return 1 - _tail_at_most(x - 1, n, p)


def upper_bound(x: int, n: int, alpha: Fraction) -> float:
    """One-sided exact (Clopper-Pearson) upper confidence bound at level 1 - alpha."""
    if x >= n:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        if _tail_at_most(x, n, Fraction(middle)) > alpha:
            low = middle
        else:
            high = middle
    return high


def lower_bound(x: int, n: int, alpha: Fraction) -> float:
    """One-sided exact (Clopper-Pearson) lower confidence bound at level 1 - alpha."""
    if x <= 0:
        return 0.0
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        if _tail_at_least(x, n, Fraction(middle)) > alpha:
            high = middle
        else:
            low = middle
    return low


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
    P(X >= unstable | n, limit) <= alpha.
    """
    if not 0 < limit < 1:
        raise OutcomeError("--max-unstable must be strictly between 0 and 1")
    if not 0 < alpha < Fraction(1, 2):
        raise OutcomeError("--alpha must be strictly between 0 and 1/2")
    n = len(tasks)
    if n == 0:
        raise OutcomeError("no tasks were graded")
    runs = len(tasks[0].labels)
    errored = sum(task.errored for task in tasks)
    unstable = sum(task.unstable and not task.errored for task in tasks)
    allowed = math.ceil(n * runs / 100) if max_errored is None else max_errored
    upper = upper_bound(unstable + errored, n, alpha)
    lower = lower_bound(unstable, n, alpha)

    def made(verdict: Verdict, reason: str) -> JudgeDecision:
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
            upper=upper,
            lower=lower,
        )

    if errored > allowed:
        return made(
            Verdict.ERROR,
            f"{errored} tasks have an errored or missing label; at most {allowed} are allowed",
        )
    confidence = _percent(1 - alpha)
    if _tail_at_most(unstable + errored, n, limit) <= alpha:
        return made(
            Verdict.PASS,
            f"the unstable share is below {_percent(limit)}: upper bound {_percent(upper)} "
            f"at confidence {confidence}",
        )
    if _tail_at_least(unstable, n, limit) <= alpha:
        return made(
            Verdict.BLOCK,
            f"the unstable share is above {_percent(limit)}: lower bound {_percent(lower)} "
            f"at confidence {confidence}",
        )
    return made(
        Verdict.INCONCLUSIVE,
        f"the interval [{_percent(lower)}, {_percent(upper)}] contains the limit "
        f"{_percent(limit)}; more tasks would narrow it",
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
    by_run: list[dict[str, OutcomeValue | None]] = []
    for position, path in enumerate(paths, start=1):
        try:
            source = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise OutcomeError(f"{path}: cannot be read as UTF-8 text ({exc})") from None
        parsed = read_outcome_rows(
            source,
            fmt=_format(path, fmt),
            path=path,
            arm="baseline",
            position=position,
            tasks=None,
        )
        if len(parsed.rounds) != 1:
            raise OutcomeError(
                f"{path}: holds {len(parsed.rounds)} rounds; give one file per judge run"
            )
        labels: dict[str, OutcomeValue | None] = {}
        for row in parsed.rows:
            labels[row.task_id] = row.outcome
        by_run.append(labels)
    first = set(by_run[0])
    for path, labels in zip(paths[1:], by_run[1:], strict=True):
        if set(labels) != first:
            missing = sorted(first - set(labels))[:3]
            extra = sorted(set(labels) - first)[:3]
            raise OutcomeError(
                f"{path}: task ids differ from {paths[0]} (missing {missing}, extra {extra}); "
                "every judge run must grade the same frozen outputs"
            )
    return tuple(
        TaskLabels(task, tuple(labels[task] for labels in by_run)) for task in sorted(first)
    )


def render(decision: JudgeDecision, *, worst: int = 10) -> str:
    lines = [f"arci check-judge: {decision.verdict.value}"]
    lines.extend(f"  {reason}" for reason in decision.reasons)
    if decision.tasks:
        n = len(decision.tasks)
        lines.append("")
        lines.append(
            f"  {n} tasks x {decision.runs} judge runs: {decision.unstable} unstable, "
            f"{decision.errored} errored (allowed {decision.max_errored}); "
            f"limit {_percent(decision.limit)}, alpha {decision.alpha}"
        )
        flaky = [task for task in decision.tasks if task.unstable or task.errored]
        flaky.sort(key=lambda task: (-min(task.passes, task.fails), task.task_id))
        if flaky:
            lines.append("")
            lines.append("  Tasks whose labels disagreed or errored (pass/fail/error):")
            for task in flaky[:worst]:
                other = len(task.labels) - task.passes - task.fails
                lines.append(f"    {task.task_id}  {task.passes}/{task.fails}/{other}")
            if len(flaky) > worst:
                lines.append(f"    ... and {len(flaky) - worst} more")
        lines.append("")
        lines.extend(f"  {line}" for line in SCOPE)
    return "\n".join(lines) + "\n"


def as_json(decision: JudgeDecision) -> dict[str, object]:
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
    parser.add_argument("--max-errored", type=int, default=None, metavar="N")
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
    except (OutcomeError, ValueError) as exc:
        return JudgeDecision(Verdict.ERROR, (str(exc),), limit=limit, alpha=alpha)


def gate_on_judge(runs: Sequence[str]) -> int | None:
    """Check the judge before check-change starts; return an exit code to stop, or None."""
    decision = check_judge(runs)
    print(render(decision), end="", file=sys.stderr)
    if decision.verdict is Verdict.PASS:
        return None
    if decision.verdict is Verdict.ERROR:
        print(
            "check-change did not start: the judge check could not be completed.", file=sys.stderr
        )
        return EXIT_CODES[Verdict.ERROR]
    print(
        "VERDICT: INCONCLUSIVE (exit 2). check-change did not start: the judge is not shown to "
        "be stable enough to gate on, so no comparison graded by it can decide.",
        file=sys.stderr,
    )
    return EXIT_CODES[Verdict.INCONCLUSIVE]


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
    if options.max_errored is not None and options.max_errored < 0:
        print("error: --max-errored must not be negative", file=sys.stderr)
        return 3
    decision = check_judge(
        options.runs,
        limit=options.max_unstable,
        alpha=options.alpha,
        max_errored=options.max_errored,
        fmt=options.format,
    )
    if options.json:
        print(json.dumps(as_json(decision), indent=2))
    else:
        print(render(decision), end="")
    return decision.exit_code
