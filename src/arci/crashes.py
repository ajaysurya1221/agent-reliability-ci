"""Say when a verdict counted crashes as wrong answers, and whether it depends on them (0041).

pytest writes an exception raised inside a test body as ``<failure>``, the same tag as a failed
check, and promptfoo writes a judge that could not answer as a failed assertion. ARCI reads both
as ``fail``. When the old version, or both versions, crashed on a task, that turns an unknown
result into a win for the new version or a tie, and both favour PASS.

This module changes no outcome, verdict, record or exit status. It counts the crashes in the
rounds a verdict used, then asks one question of the same rule: had the crashed results of the
side that matters been right answers, would the verdict be the same? For PASS that side is the
old version and for BLOCK the new one. Each rule that is replayed is monotone in each result, so
that single replay is the least favourable reading of the crashes for the verdict that was given.
With the case-history and the random-order rule a changed result also changes what later rounds
count, so only the counts are given (records 0049 and 0052).
"""

from __future__ import annotations

import os
import stat
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from arci.change_interval import IntervalDecision, IntervalRule, IntervalState
from arci.change_rule import ChangeDecision, ChangeRule, RoundState
from arci.hashing import hash_bytes
from arci.history_rules import HistoryDecision, HistoryRule
from arci.importers import OutcomeValue, promptfoo
from arci.importers.pytest_failure import MAX_NAME, crash_names
from arci.outcome_report import escape_terminal
from arci.outcome_schema import OutcomeDecision, OutcomeInput, OutcomeRule
from arci.outcomes import Arm, TaskCounter, read_inputs, rule_of, validate_rounds
from arci.schema import Verdict
from arci.suite_gate import RoundIncrement, walk_rounds

Results = Mapping[int, Mapping[str, OutcomeValue | None]]
Crashes = Mapping[Arm, Mapping[int, Mapping[str, str]]]
Rule = OutcomeRule | ChangeRule | IntervalRule
Decision = OutcomeDecision | ChangeDecision | IntervalDecision | HistoryDecision

_SHOWN: Final = 3
KEEP_BYTES: Final = 64 * 2**20
ADVICE: Final = (
    "An exception can be a fair failure, such as an answer the test could not parse. If a judge, "
    "an API or the test setup broke, make the test skip when that happens and start a new "
    "comparison."
)
PROMPTFOO_ADVICE: Final = (
    "Repair the judge or the assertion and start a new comparison. If your setup can detect the "
    "fault, have the command exit 1, which stops the comparison."
)
CAVEAT: Final = "This warning does not change the verdict or the exit status."
UNCHECKED: Final = (
    "Warning: ARCI could not look for exceptions counted as wrong answers in these files. The "
    "verdict and the exit status are not affected."
)


class Reader:
    """Read the files of a verdict and give the same bytes again for the warning.

    Copies are kept up to a limit. Above it a regular file is read again, no further than its
    first length, and it must still have the hash that the decision recorded. Anything else, such
    as a pipe, is never read twice: that could wait for a writer for ever.
    """

    def __init__(self, room: int = KEEP_BYTES) -> None:
        self._room = room
        self._kept: dict[str, bytes] = {}
        self._sizes: dict[str, int] = {}

    def read(self, path: Path) -> bytes:
        data = path.read_bytes()
        with suppress(Exception):  # the verdict needs the bytes, only the warning needs a copy
            self._keep(data)
        return data

    def _keep(self, data: bytes) -> None:
        digest = hash_bytes(data)
        if digest not in self._kept:
            if len(data) <= self._room:
                self._kept[digest] = data
                self._room -= len(data)
            else:
                self._sizes[digest] = len(data)

    def again(self, item: OutcomeInput) -> bytes:
        data = self._kept.get(item.sha256)
        if data is None:
            size = self._sizes[item.sha256]
            # Without waiting, and then a look at what was opened: the path may name a pipe by now.
            flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
            with open(os.open(item.path, flags), "rb") as file:
                if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                    raise ValueError("a results file cannot be read again")
                data = file.read(size + 1)
            if hash_bytes(data) != item.sha256:
                raise ValueError("a results file changed after the verdict")
        return data


@dataclass(frozen=True)
class CrashWarning:
    """Crashes counted as wrong answers in the rounds one verdict used."""

    verdict: Verdict
    rounds: int
    baseline: int
    candidate: int
    names: tuple[tuple[str, int], ...]
    # Whether PASS or BLOCK survives its least favourable reading; None for INCONCLUSIVE and
    # for the rules that learn from earlier rounds.
    holds: bool | None

    @property
    def promptfoo(self) -> bool:
        return all(name in promptfoo.CRASHES for name, _ in self.names)

    @property
    def advice(self) -> str:
        return PROMPTFOO_ADVICE if self.promptfoo else ADVICE

    def headline(self) -> str:
        total = self.baseline + self.candidate
        failures = "1 failure" if total == 1 else f"{total} failures"
        ended = (
            "got no answer from promptfoo's judge or assertion"
            if self.promptfoo
            else "ended in an exception, not in a failed check"
        )
        return (
            f"{failures} in the rounds used {ended}: {self.baseline} in the baseline, "
            f"{self.candidate} in the candidate."
        )

    def consequence(self) -> str:
        """What the replay of crash_warning showed, and no more than that."""
        alone = self.baseline + self.candidate == 1
        counted = f"ARCI read {'it' if alone else 'each one'} as a wrong answer."
        if self.holds is None:
            return counted
        side, other = "baseline", "candidate"
        crashed, others = self.baseline, self.candidate
        if self.verdict is Verdict.BLOCK:
            side, other, crashed, others = other, side, others, crashed
        if not crashed:
            those = "that answer was" if alone else "those answers were"
            return f"{counted} The {self.verdict} stands whether {those} right or wrong."
        if self.holds:
            which = "the one" if crashed == 1 else f"each of the {crashed}"
            return (
                f"{counted} The {self.verdict} stands even if {which} in the {side} hid a right "
                "answer."
            )
        hid = (
            f"the one in the {side} hid a right answer"
            if crashed == 1
            else (f"those in the {side} hid right answers")
        )
        did = f" and {'the one' if others == 1 else 'those'} in the {other} did not"
        return (
            f"{counted} If {hid}{did if others else ''}, this would not be a {self.verdict} at "
            f"round {self.rounds}."
        )

    def kinds(self, label: Callable[[str], str] = escape_terminal) -> str:
        shown = ", ".join(f"{label(name[:MAX_NAME])} ({n})" for name, n in self.names[:_SHOWN])
        more = len(self.names) - _SHOWN
        return f"What broke: {shown}{f' and {more} more kinds' if more > 0 else ''}."


def verdict_of(rule: Rule, baseline: Results, candidate: Results, rounds: int) -> Verdict:
    """The verdict of a registered rule on rounds 1 to rounds, from outcomes already read."""
    state = (
        RoundState(rule.design)
        if isinstance(rule, ChangeRule)
        else IntervalState(rule)
        if isinstance(rule, IntervalRule)
        else None
    )
    increments: list[RoundIncrement] = []
    for number in range(1, rounds + 1):
        old, new = baseline[number], candidate[number]
        counts = TaskCounter()
        for task in rule.tasks:
            counts.add(old.get(task), new.get(task))
        if isinstance(state, IntervalState):
            verdict = state.advance(counts.minus, counts.zero, counts.plus, counts.errored).verdict
        elif isinstance(state, RoundState) and isinstance(rule, ChangeRule):
            whole = [
                task for task in rule.tasks if _graded(old.get(task)) and _graded(new.get(task))
            ]
            graded = frozenset(whole)
            verdict = state.advance(
                counts.minus,
                counts.plus,
                sum(new[task] == "pass" for task in whole),
                counts.errored,
                {
                    task: int(new[task] == "pass") - int(old[task] == "pass")
                    if task in graded
                    else 1
                    for task in state.critical
                },
                rule.max_errored_pairs,
            )
        else:
            increments.append(
                RoundIncrement(counts.minus, counts.zero, counts.plus, counts.errored, 0)
            )
            continue
        if verdict is not Verdict.INCONCLUSIVE:
            return verdict
    if isinstance(rule, OutcomeRule):
        return walk_rounds(rule_of(rule), increments)[-1].verdict
    return Verdict.INCONCLUSIVE


def _graded(outcome: OutcomeValue | None) -> bool:
    return outcome in ("pass", "fail")


def _as_right(results: Results, crashes: Mapping[int, Mapping[str, str]]) -> Results:
    return {
        number: {**outcomes, **dict.fromkeys(crashes.get(number, {}), "pass")}
        for number, outcomes in results.items()
    }


def used_inputs(decision: Decision) -> list[OutcomeInput]:
    """The files of a decision, without the JUnit files of rounds after the verdict."""
    inputs = list(decision.inputs)
    if all(item.format == "junit" for item in inputs):  # one file a round, so later ones can go
        last = decision.last_round_evaluated
        arms: tuple[Arm, Arm] = ("baseline", "candidate")
        inputs = [item for arm in arms for item in [i for i in inputs if i.arm == arm][:last]]
    return inputs


def results_of(
    rule: Rule | HistoryRule,
    inputs: Sequence[OutcomeInput],
    load: Callable[[OutcomeInput], bytes],
    fmt: str,
) -> tuple[Results, Results]:
    """The outcomes of both versions, read once more from the files of a decision."""
    paths = {arm: [i.path for i in inputs if i.arm == arm] for arm in ("baseline", "candidate")}
    order = iter(inputs)  # read_inputs asks for the same files in this order
    data = read_inputs(
        paths["baseline"],
        paths["candidate"],
        fmt=fmt,
        tasks=frozenset(rule.tasks),
        score=rule.score,
        pass_at_least=rule.pass_at_least,
        read=lambda _: load(next(order)),
    )
    validate_rounds(data, cast(Rule, rule))  # it only reads max_rounds
    return data.baseline, data.candidate


def crash_warning(
    rule: Rule | HistoryRule,
    decision: Decision,
    load: Callable[[OutcomeInput], bytes],
    *,
    fmt: str = "auto",
    recorded: Crashes | None = None,
) -> CrashWarning | None:
    """The warning for a finished decision, or None when no round it used holds a crash.

    load gives the bytes the decision was made from, one file at a time. JUnit XML shows its own
    crashes. recorded gives those of a format that was converted before scoring.
    """
    last = decision.last_round_evaluated
    if not last or decision.verdict is Verdict.ERROR:
        return None
    seen: dict[Arm, dict[int, dict[str, str]]] = {"baseline": {}, "candidate": {}}
    inputs = used_inputs(decision)
    files: Counter[str] = Counter()
    for item in inputs:
        files[item.arm] += 1
        if item.format == "junit":
            seen[item.arm][files[item.arm]] = crash_names(load(item).decode("utf-8-sig"))
    for arm, rounds in (recorded or {}).items():
        for number, tasks in rounds.items():
            seen[arm][number] = dict(tasks)
    used = {
        arm: {number: tasks for number, tasks in rounds.items() if tasks and number <= last}
        for arm, rounds in seen.items()
    }
    old, new = used["baseline"], used["candidate"]
    names = Counter(
        name for side in (old, new) for tasks in side.values() for name in tasks.values()
    )
    if not names:
        return None
    baseline, candidate = results_of(rule, inputs, load, fmt)
    holds = None
    if isinstance(rule, HistoryRule):
        pass  # one other result would change later rounds too
    elif decision.verdict is Verdict.PASS:
        holds = verdict_of(rule, _as_right(baseline, old), candidate, last) == "PASS"
    elif decision.verdict is Verdict.BLOCK:
        holds = verdict_of(rule, baseline, _as_right(candidate, new), last) == "BLOCK"
    return CrashWarning(
        decision.verdict,
        last,
        sum(map(len, old.values())),
        sum(map(len, new.values())),
        tuple(sorted(names.items(), key=lambda item: (-item[1], item[0]))),
        holds,
    )


def warning_lines(warning: CrashWarning) -> list[str]:
    """The warning for a terminal."""
    return [
        f"Warning: {warning.headline()}",
        warning.consequence(),
        warning.kinds(),
        warning.advice,
        CAVEAT,
    ]


def warning_markdown(warning: CrashWarning) -> list[str]:
    """One Markdown paragraph with counts only: names in a results file can hold private text."""
    text = " ".join((warning.headline(), warning.consequence(), warning.advice, CAVEAT))
    return [f"**Warning.** {text}", ""]


def below_verdict(report: str, paragraph: Sequence[str]) -> str:
    """A Markdown report with warning paragraphs under the verdict and its scope.

    paragraph is what warning_markdown gives: each paragraph with an empty line after it.
    """
    lines = report.split("\n")
    at = next((i for i, line in enumerate(lines, 1) if line.startswith("VERDICT: ")), len(lines))
    if at < len(lines) and lines[at].startswith("This covers the "):
        at += 1
    gap = [""] if at < len(lines) and lines[at] else []
    return "\n".join([*lines[:at], "", *paragraph[:-1], *gap, *lines[at:]])
