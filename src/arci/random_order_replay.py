"""Loads and replays a random-order rule file (record 0052).

Built like case_history_replay.py, whose loader takes every other rule file.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, cast

import yaml

from arci import case_history_replay
from arci.change_case_history import CaseHistoryRule
from arci.change_interval import IntervalRule
from arci.change_random_order import (
    RULE_SCHEMA,
    InvalidRandomOrderRule,
    RandomOrderDecision,
    RandomOrderLook,
    RandomOrderRule,
    RandomOrderState,
    check_previous,
    invalid_rule_text,
)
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
from arci.random_order_offers import IllegalBet, Pair
from arci.schema import EXIT_CODES, Verdict


def _own_rule(data: bytes) -> RandomOrderRule | None:
    """The rule if this file declares arci-change/10, or None. Refuses a rule that is not valid."""
    declared = False
    try:
        raw = yaml.load(data.decode("utf-8-sig"), Loader=RuleLoader)
        declared = isinstance(raw, dict) and raw.get("schema_version") == RULE_SCHEMA
        if not declared:
            return None
        rule = RandomOrderRule.from_mapping(cast(dict[str, Any], raw))
        rule.check_plan()  # as for the other rules: check-change registers no other plan
        return rule
    except Exception as exc:
        if not declared:
            return None  # the other loader words the refusal
        reason = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        raise InvalidRandomOrderRule(invalid_rule_text(reason)) from None


def load_registered_rule(
    path: PathLike, *, read: Callable[[Path], bytes] = Path.read_bytes
) -> OutcomeRule | ChangeRule | IntervalRule | CaseHistoryRule | RandomOrderRule:
    """The loader of the other rules, which also takes arci-change/10. It reads the file once."""
    try:
        data = read(Path(path))
    except Exception:
        return case_history_replay.load_registered_rule(path, read=read)  # words the refusal
    named = RULE_SCHEMA.encode() in data
    if named and (rule := _own_rule(data)):
        return rule
    try:
        return case_history_replay.load_registered_rule(path, read=lambda _: data)
    except Exception:
        # YAML can also spell the name with escapes, such as "arci-change\/10".
        if not named and (rule := _own_rule(data)):
            return rule
        raise


def _pair(old: OutcomeValue | None, new: OutcomeValue | None) -> Pair:
    """The two results as 1 for a pass and 0 for a fail, or None for an errored pair."""
    if old in (None, "error") or new in (None, "error"):
        return None
    return int(old == "pass"), int(new == "pass")


def decide_random_order(
    rule: RandomOrderRule,
    baseline: Sequence[PathLike],
    candidate: Sequence[PathLike],
    *,
    fmt: str = "auto",
    previous: PathLike | None = None,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> RandomOrderDecision:
    """Replay a random-order campaign prefix (record 0052). Never raises on malformed inputs.

    Everything that the rule has learned is rebuilt from the supplied results. Which version ran
    first comes from the rule, because the result files do not say it.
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
        state = RandomOrderState(rule)
        history: list[RandomOrderLook] = []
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
        result = RandomOrderDecision.create(**fields)
        if previous is not None:
            seal = check_previous(Path(previous), result, prefix_tasks, read=read)
            result = RandomOrderDecision.create(**fields, previous_sha256=seal)
        return result
    except (ValueError, OSError, IllegalBet) as exc:
        return RandomOrderDecision.create(
            **common, verdict=Verdict.ERROR, exit_code=3, reasons=(str(exc),)
        )


def invalid_random_order_decision(reason: str) -> RandomOrderDecision:
    """The sealed ERROR record for a rule file that declared arci-change/10 and was refused."""
    return RandomOrderDecision.create(
        verdict=Verdict.ERROR, exit_code=3, reasons=(reason,), rounds_registered=0
    )
