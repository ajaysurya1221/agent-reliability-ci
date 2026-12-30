"""The two rules that learn from the earlier rounds of a campaign (records 0049 and 0052).

Each has its own module. This one holds what check-change, its report, arci verdict and the warnings
need from both, so that they can treat them alike.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from arci import change_case_history, change_random_order
from arci.case_history_replay import decide_case_history
from arci.change_case_history import CaseHistoryDecision, CaseHistoryRule
from arci.change_random_order import RandomOrderDecision, RandomOrderRule
from arci.outcomes import PathLike
from arci.random_order_replay import decide_random_order

HistoryName = Literal["case-history", "random-order"]
HistoryRule = CaseHistoryRule | RandomOrderRule
HistoryDecision = CaseHistoryDecision | RandomOrderDecision


@dataclass(frozen=True)
class HistoryKind:
    """One of the two rules. The functions are those of its module, for its own rule and record."""

    name: HistoryName  # the value of --rule
    first: int  # no PASS or BLOCK before this round
    most: int  # the most rounds that the rule takes
    tasks: int | None  # the most tasks that it takes, if it has a limit of its own
    decision: type[HistoryDecision]
    build: Callable[..., HistoryRule]
    line: Callable[..., str]
    flags: Callable[..., list[str]]
    render: Callable[..., str]
    replay: Callable[..., str]
    conditions: Callable[[], str]


KINDS: Final[dict[str, HistoryKind]] = {
    "case-history": HistoryKind(
        name="case-history",
        first=change_case_history.FIRST_VERDICT,
        most=change_case_history.MAX_ROUNDS,
        tasks=None,
        decision=CaseHistoryDecision,
        build=change_case_history.build_rule,
        line=change_case_history.rule_line,
        flags=change_case_history.errored_flags,
        render=change_case_history.render_case_history,
        replay=change_case_history.render_replay,
        conditions=change_case_history.assumptions,
    ),
    "random-order": HistoryKind(
        name="random-order",
        first=change_random_order.FIRST_VERDICT,
        most=change_random_order.MAX_ROUNDS,
        tasks=change_random_order.MAX_TASKS,
        decision=RandomOrderDecision,
        build=change_random_order.build_rule,
        line=change_random_order.rule_line,
        flags=change_random_order.errored_flags,
        render=change_random_order.render_random_order,
        replay=change_random_order.render_replay,
        conditions=change_random_order.assumptions,
    ),
}


def kind_of(item: HistoryRule | HistoryDecision) -> HistoryKind:
    own = isinstance(item, CaseHistoryRule | CaseHistoryDecision)
    return KINDS["case-history" if own else "random-order"]


def plan_terms(rule: HistoryRule) -> dict[str, object]:
    """What plan.json says about the rule. The report checks each entry against rule.yaml."""
    terms: dict[str, object] = dict(rule=kind_of(rule).name, margin=rule.margin)
    if isinstance(rule, CaseHistoryRule):
        terms["shares"] = list(rule.shares)
    return terms


def decide_history(
    rule: HistoryRule,
    baseline: Sequence[PathLike],
    candidate: Sequence[PathLike],
    *,
    fmt: str = "auto",
    previous: PathLike | None = None,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> HistoryDecision:
    """Replay a campaign prefix with its rule. Never raises on malformed inputs."""
    if isinstance(rule, CaseHistoryRule):
        return decide_case_history(rule, baseline, candidate, fmt=fmt, previous=previous, read=read)
    return decide_random_order(rule, baseline, candidate, fmt=fmt, previous=previous, read=read)
