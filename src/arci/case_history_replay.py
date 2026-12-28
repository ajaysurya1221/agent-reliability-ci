"""Loads and replays a case-history rule file (record 0049).

arci.outcomes does the same for the released rules. The registered low-disagreement study pins that
file byte for byte (bench/low_registration.json), so this rule has its loader and its replay here.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, cast

import yaml

from arci import outcomes
from arci.change_case_history import (
    RULE_SCHEMA,
    CaseHistoryDecision,
    CaseHistoryLook,
    CaseHistoryRule,
    CaseHistoryState,
    InvalidCaseHistoryRule,
    Pair,
    check_previous,
    invalid_rule_text,
)
from arci.change_interval import IntervalRule
from arci.change_rule import ChangeRule
from arci.importers import OutcomeValue
from arci.outcome_schema import OutcomeInput, OutcomeRoundDigest, OutcomeRule, OutcomeTaskCounts
from arci.outcomes import (
    PathLike,
    RuleLoader,
    TaskCounter,
    read_inputs,
    round_outcomes_sha256,
    task_counts,
    validate_rounds,
)
from arci.schema import EXIT_CODES, Verdict


def _own_rule(data: bytes) -> CaseHistoryRule | None:
    """The rule if this file declares arci-change/9, or None. Refuses a rule that is not valid."""
    declared = False
    try:
        raw = yaml.load(data.decode("utf-8-sig"), Loader=RuleLoader)
        declared = isinstance(raw, dict) and raw.get("schema_version") == RULE_SCHEMA
        if not declared:
            return None
        rule = CaseHistoryRule.from_mapping(cast(dict[str, Any], raw))
        rule.check_plan()  # as for the interval rule: check-change registers no other plan
        return rule
    except Exception as exc:
        if not declared:
            return None  # the released loader words the refusal
        reason = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        raise InvalidCaseHistoryRule(invalid_rule_text(reason)) from None


def load_registered_rule(
    path: PathLike, *, read: Callable[[Path], bytes] = Path.read_bytes
) -> OutcomeRule | ChangeRule | IntervalRule | CaseHistoryRule:
    """The released loader, which also takes arci-change/9. It reads the file once."""
    try:
        data = read(Path(path))
    except Exception:
        return outcomes.load_registered_rule(path, read=read)  # words the refusal
    named = RULE_SCHEMA.encode() in data
    if named and (rule := _own_rule(data)):
        return rule
    try:
        return outcomes.load_registered_rule(path, read=lambda _: data)
    except Exception:
        # YAML can also spell the name with escapes, such as "arci-change\/9".
        if not named and (rule := _own_rule(data)):
            return rule
        raise


def _pair(old: OutcomeValue | None, new: OutcomeValue | None) -> Pair:
    """The two results as 1 for a pass and 0 for a fail, or None for an errored pair."""
    if old in (None, "error") or new in (None, "error"):
        return None
    return int(old == "pass"), int(new == "pass")


def decide_case_history(
    rule: CaseHistoryRule,
    baseline: Sequence[PathLike],
    candidate: Sequence[PathLike],
    *,
    fmt: str = "auto",
    previous: PathLike | None = None,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> CaseHistoryDecision:
    """Replay a case-history campaign prefix (record 0049). Never raises on malformed inputs.

    Mirrors decide_interval. The past of each case is rebuilt from the supplied results.
    """
    common = dict(rule=rule, rule_sha256=rule.digest(), rounds_registered=rule.max_rounds)
    try:
        data = read_inputs(
            baseline,
            candidate,
            fmt=fmt,
            tasks=frozenset(rule.tasks),
            score=rule.score,
            pass_at_least=rule.pass_at_least,
            read=read,
        )
        k = validate_rounds(data, cast(IntervalRule, rule))  # it only reads max_rounds
        state = CaseHistoryState(rule)
        history: list[CaseHistoryLook] = []
        for r in range(1, k + 1):
            a, b = data.baseline[r], data.candidate[r]
            look = state.advance([_pair(a.get(task), b.get(task)) for task in rule.tasks])
            history.append(look)
            if look.verdict is not Verdict.INCONCLUSIVE:
                break
        last = history[-1]

        def prefix_tasks(rounds: int) -> tuple[OutcomeTaskCounts, ...]:
            counts = {task: TaskCounter() for task in rule.tasks}
            for r in range(1, rounds + 1):
                for task, c in counts.items():
                    c.add(data.baseline[r].get(task), data.candidate[r].get(task))
            return task_counts(counts, rounds)

        fields = dict(
            **common,
            inputs=tuple(
                OutcomeInput(
                    path=i.path, sha256=i.sha256, arm=i.arm, format=i.format, rounds=tuple(i.rounds)
                )
                for i in data.inputs
            ),
            round_digests=tuple(
                OutcomeRoundDigest(
                    round=r,
                    outcomes_sha256=round_outcomes_sha256(
                        rule.tasks, data.baseline[r], data.candidate[r]
                    ),
                )
                for r in range(1, k + 1)
            ),
            rounds_supplied=k,
            last_round_evaluated=last.round,
            stopped_at_round=0 if last.verdict is Verdict.ERROR else last.round,
            history=tuple(history),
            tasks=prefix_tasks(last.round),
            verdict=last.verdict,
            exit_code=EXIT_CODES[last.verdict],
            reasons=last.reasons(rule),
        )
        result = CaseHistoryDecision.create(**fields)
        if previous is not None:
            seal = check_previous(Path(previous), result, prefix_tasks, read=read)
            result = CaseHistoryDecision.create(**fields, previous_sha256=seal)
        return result
    except (ValueError, OSError) as exc:
        return CaseHistoryDecision.create(
            **common, verdict=Verdict.ERROR, exit_code=3, reasons=(str(exc),)
        )


def invalid_case_history_decision(reason: str) -> CaseHistoryDecision:
    """The sealed ERROR record for a rule file that declared arci-change/9 and was refused."""
    return CaseHistoryDecision.create(
        verdict=Verdict.ERROR, exit_code=3, reasons=(reason,), rounds_registered=0
    )
