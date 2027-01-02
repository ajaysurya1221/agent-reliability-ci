"""The words of the random-cases rule, for check-change and its report (record 0054)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from fractions import Fraction

from arci.case_accounts import TARGET
from arci.change_case_history import readable_wealth
from arci.change_random_cases import (
    MAX_PAIRS,
    RULE_SCHEMA,
    CaseCampaign,
    RandomCasesDecision,
    RandomCasesRule,
)
from arci.change_rule import scope_line
from arci.outcome_report import escape_terminal
from arci.outcome_schema import OutcomeTaskCounts
from arci.schema import Verdict

_TELLING = 3  # with fewer old results per task the forecast is often too low
_SHOWN = 20  # so many tasks in the transcript. The report has all of them.
UNEVEN = (
    "ARCI draws some tasks more often than others, so these counts are not pass rates. Do not add "
    "them up."
)


def conditions() -> str:
    return "\n".join(
        (
            "Conditions for the campaign bound:",
            "Fix the tasks, the margin, the number of pairs and this rule before the first pair. "
            "Use fresh answers in every run, never omit or replace a run, and label "
            "infrastructure failures as errors.",
            "ARCI draws at random which task comes next and which version runs first. Apart from "
            "running that task and that version, nothing may react to the draw.",
            "Pairs that run at the same time must not influence each other.",
            "The loss of a pair is the average over all tasks and both orders, in the conditions "
            "of that moment. Good and bad moments are allowed, also for one launch of a pair, and "
            "also if they depend on earlier results.",
            "Under these conditions, the chance that PASS comes although the average loss over "
            "the pairs of this campaign is at or above the margin is at most 2.5%. The chance "
            "that BLOCK comes although it is at or below the margin is at most 2.5% too.",
            "So a verdict is about the conditions during this campaign. Time in which everything "
            "fails with both versions counts as no loss. ARCI stops when it sees such an outage, "
            "but it does not see every partial one. A failing service that only one version uses "
            "can hide a loss or look like one.",
            "Each campaign that you start has its own limits. With n campaigns for the same "
            "change, a wrong PASS in at least one of them has a chance of at most n times 2.5%.",
        )
    )


def _loss(rule: RandomCasesRule) -> str:
    """The margin as the standard rule prints it: with its points if they are a whole number."""
    points = 100 * Fraction(rule.margin)
    return rule.margin + (f", {points} points" if points.denominator == 1 else "")


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def rule_line(rule: RandomCasesRule) -> str:
    """The one line that names the rule, shared by the transcript and the report."""
    return (
        f"Random-cases rule ({RULE_SCHEMA}): margin {_loss(rule)}; "
        f"{_count(len(rule.tasks), 'task')}; at most {_count(rule.max_pairs, 'pair')}; "
        f"{_count(rule.pairs_at_once, 'pair')} at a time."
    )


def plan_lines(rule: RandomCasesRule) -> list[str]:
    lines = [
        rule_line(rule),
        "A pair is one task, run once with each version. ARCI draws the task at random, and a coin "
        "decides which version runs first.",
    ]
    _, quickest = rule.never_differs
    lines.append(
        f"If both versions always give the same results, PASS comes after about {quickest} pairs, "
        f"so {2 * quickest} runs of one task."
    )
    few = sum(rule.old_runs) < _TELLING * len(rule.tasks)
    usual = rule.forecast()
    if usual:
        same = "If nothing got worse, but tasks vary as the old results suggest,"
        if usual.usually_passes:
            lines.append(
                f"{same} PASS usually comes after {usual.low} to {usual.high} pairs. This is a "
                "forecast, not a promise."
            )
        else:
            more = " or more pairs (--max-pairs)" if rule.max_pairs < MAX_PAIRS else ""
            lines.append(
                f"{same} {rule.max_pairs} pairs are probably too few: only {usual.passed} of "
                f"{usual.played} made-up campaigns ended in PASS. Use a larger "
                f"margin{more}."
            )
        if few:
            lines.append(
                "The old results are few, so they do not show how much each task varies. If many "
                "tasks sometimes pass and sometimes fail, it can take several times as long."
            )
    if few:
        lines.append(
            "More results of the old version can shorten the campaign. If you have some, give them "
            "to --old-results."
        )
    verdict, pairs = rule.example(lambda case: (rule.usual(case), 0))
    if verdict is Verdict.BLOCK:
        lines.append(f"If the new version fails every task, BLOCK comes after about {pairs} pairs.")
    lines.append(
        f"If the real loss is close to the margin, all {rule.max_pairs} pairs may run, so "
        f"{2 * rule.max_pairs} runs of one task."
    )
    many = _count(rule.max_errored_pairs, "errored pair")
    lines.append(
        f"The campaign ends in ERROR if it has more than {many}, or if the first pair or three "
        "pairs in a row are errored."
    )
    return lines


def progress(state: CaseCampaign, minutes: float) -> str:
    """No word on the results: who stops and starts again at a bad moment loses the error limit."""
    return (
        f"Pair {state.pairs} of at most {state.rule.max_pairs} is done after {minutes:.0f} min, "
        f"with {_count(state.errored, 'errored pair')}."
    )


def _sentence(rule: RandomCasesRule, decision: RandomCasesDecision) -> str:
    """The sentence that the standard rule prints for this verdict (arci.change)."""
    where = f"on these {len(rule.tasks)} tasks the new version is"
    than = f"worse than the old one by more than the allowed loss of {_loss(rule)}."
    if decision.verdict is Verdict.PASS:
        return f"PASS: {where} not {than} It does not say the new version is better."
    if decision.verdict is Verdict.BLOCK:
        return f"BLOCK: {where} {than}"
    if decision.verdict is Verdict.INCONCLUSIVE:
        return (
            f"INCONCLUSIVE: after {_count(decision.pairs, 'pair')} the runs do not decide either "
            "way. That is an answer, not a failure: there is not enough evidence yet."
        )
    return "ERROR: the campaign could not be completed, so there is no verdict."


def _coverage(rule: RandomCasesRule, decision: RandomCasesDecision) -> list[str]:
    compared = sum(t.pairs > t.counts.errored for t in decision.tasks)
    rest = len(rule.tasks) - compared
    line = f"ARCI compared {compared} of the {_count(len(rule.tasks), 'task')} at least once."
    if not rest:
        return [line]
    if compared:
        line += f" It never compared the other {rest if rest > 1 else 'one'}."
    if decision.verdict is Verdict.PASS:
        line += (
            " This verdict is about the average over all tasks, and one broken task can hide "
            "behind it. If each single task matters to you, use the standard rule."
        )
    return [line]


def worse(tasks: Sequence[OutcomeTaskCounts]) -> list[OutcomeTaskCounts]:
    """The tasks that failed more often with the new version, the clearest ones first."""
    found = [t for t in tasks if t.counts.minus > t.counts.plus]
    return sorted(found, key=lambda t: (t.counts.plus - t.counts.minus, t.pairs, t.task_id))


def graded(task: OutcomeTaskCounts) -> int:
    return task.pairs - task.counts.errored


def never_alone(rule: RandomCasesRule, decision: RandomCasesDecision) -> list[str]:
    """Tasks that the old version had passed, but that failed with both versions in every pair."""
    place = {task: i for i, task in enumerate(rule.tasks)}
    return [
        t.task_id
        for t in decision.tasks
        if graded(t) > 1
        and not t.baseline_successes + t.candidate_successes
        and rule.usual(place[t.task_id])
    ]


def _alone_lines(
    rule: RandomCasesRule, decision: RandomCasesDecision, label: Callable[[str], str]
) -> list[str]:
    found = never_alone(rule, decision)
    if not found:
        return []
    names = ", ".join(label(task) for task in found[:_SHOWN])
    more = f" and {len(found) - _SHOWN} more" if len(found) > _SHOWN else ""
    return [
        f"Always failed with both versions, although the old version had passed "
        f"{'it' if len(found) == 1 else 'them'} before: {names}{more}. Maybe such a task needs "
        "another one to run before it. Then ARCI cannot see a loss there."
    ]


def _worse_lines(
    decision: RandomCasesDecision, label: Callable[[str], str], most: int
) -> list[str]:
    found = worse(decision.tasks)
    if not found:
        return []
    lines = ["Tasks that failed more often with the new version:"]
    for task in found[:most]:
        n = graded(task)
        lines.append(
            f"  {label(task.task_id)}: the old version passed {task.baseline_successes} of {n}, "
            f"the new version {task.candidate_successes} of {n}"
        )
    if len(found) > most:
        lines.append(f"  and {len(found) - most} more, see arci change-report")
    return [*lines, UNEVEN]


def render(
    rule: RandomCasesRule,
    decision: RandomCasesDecision,
    loss: Fraction | None,
    *,
    label: Callable[[str], str] = escape_terminal,
    short: bool = False,
) -> list[str]:
    """The lines under a verdict. short leaves out what the report shows in its own places."""
    lines = [f"VERDICT: {decision.verdict} (exit {decision.exit_code})"]
    error = decision.verdict is Verdict.ERROR
    if not error:
        lines.append(scope_line(len(rule.tasks)))
    lines.append(_sentence(rule, decision))
    lines += decision.reasons
    if not error:
        lines += _coverage(rule, decision)
        lines += _alone_lines(rule, decision, label)
    lines.append(rule_line(rule))
    lines.append(f"Rule SHA-256: {decision.rule_sha256}")
    lines.append(
        f"Evaluated through pair {decision.pairs} of at most {rule.max_pairs}, with "
        f"{_count(decision.errored_pairs, 'errored pair')}. "
        f"PASS wealth {readable_wealth(decision.pass_wealth)}, "
        f"BLOCK wealth {readable_wealth(decision.block_wealth)}. "
        "Each wealth measures the evidence for one verdict. It starts at 1, and a verdict "
        f"needs {TARGET}."
    )
    if (
        decision.verdict is Verdict.BLOCK
        and Fraction(readable_wealth(decision.pass_wealth)) >= TARGET
    ):
        lines.append(
            f"The PASS wealth has reached {TARGET} too, in the same group of pairs. Then the "
            "verdict is BLOCK."
        )
    if loss is not None and not error:
        points = round(100 * loss)
        size = f"a {'loss' if points >= 0 else 'gain'} of about {abs(points)}"
        lines.append(
            f"Rough estimate: {size} {'point' if abs(points) == 1 else 'points'}. It gives each "
            "task the same weight, but it can easily be several points off."
        )
    if not short:
        lines += _worse_lines(decision, label, _SHOWN)
        lines += next_lines(rule, decision)
    return lines


def next_lines(rule: RandomCasesRule, decision: RandomCasesDecision) -> list[str]:
    """What an INCONCLUSIVE campaign can lead to."""
    if decision.verdict is not Verdict.INCONCLUSIVE:
        return []
    lines: list[str] = []
    if decision.pairs < rule.max_pairs:
        lines.append(
            f"Stopped after {decision.pairs} of {rule.max_pairs} pairs. A campaign with this rule "
            "cannot be continued."
        )
    return [
        *lines,
        "A new campaign can register more pairs with --max-pairs. The results of the old version "
        "in this one can shorten it: give the baseline files in its pairs folder to --old-results.",
        "Each new campaign has its own chance of a wrong verdict, and these add up. Do not repeat "
        "it until it passes.",
    ]
