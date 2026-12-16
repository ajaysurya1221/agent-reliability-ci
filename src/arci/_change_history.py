"""Internal historical record reader. Never used by the public verdict or rule loader."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, cast

import yaml

from arci import centered, centered_v2
from arci.change_tuned import (
    BELLMAN_DECISION_SCHEMA,
    BELLMAN_SCHEMA,
    CENTERED_DECISION_SCHEMA,
    CENTERED_SCHEMA,
    CENTERED_V2_DECISION_SCHEMA,
    CENTERED_V2_SCHEMA,
    SPARSE_DECISION_SCHEMA,
    SPARSE_SCHEMA,
    InvalidTunedRule,
    TunedDecision,
    TunedLook,
    TunedRule,
    TunedState,
)
from arci.change_tuned import DECISION_SCHEMA as TUNED_DECISION_SCHEMA
from arci.change_tuned import RULE_SCHEMA as TUNED_RULE_SCHEMA
from arci.change_tuned import check_previous as check_previous_tuned
from arci.change_tuned import invalid_rule_text as invalid_tuned_rule_text
from arci.importers import OutcomeError, OutcomeValue
from arci.outcome_report import text
from arci.outcome_schema import OutcomeInput, OutcomeRoundDigest, OutcomeTaskCounts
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


def _invalid_rule_text(reason: str) -> str:
    return text("E15", reason=reason)


class InvalidBellmanRule(InvalidTunedRule):
    """The input declared the Bellman schema but failed validation."""


class InvalidSparseRule(InvalidTunedRule):
    """The input declared the sparse schema but failed validation."""


class InvalidCenteredRule(InvalidTunedRule):
    """The input declared the centered schema but failed validation."""


class InvalidCenteredV2Rule(InvalidTunedRule):
    """A v8 rule was declared but could not be verified."""


def _invalid_centered_v2_rule_text(reason: str) -> str:
    return f"the rule file is not a valid {CENTERED_V2_SCHEMA} rule: {reason}"


def _invalid_centered_rule_text(reason: str) -> str:
    return f"the rule file is not a valid {CENTERED_SCHEMA} rule: {reason}"


def _invalid_sparse_rule_text(reason: str) -> str:
    return f"the rule file is not a valid {SPARSE_SCHEMA} rule: {reason}"


def _invalid_bellman_rule_text(reason: str) -> str:
    return f"the rule file is not a valid {BELLMAN_SCHEMA} rule: {reason}"


def load_registered_rule(
    path: PathLike, *, read: Callable[[Path], bytes] = Path.read_bytes
) -> TunedRule:
    """Select the validating loader from the schema in the same bytes it reads."""
    error_class: type[OutcomeError] = OutcomeError
    worded: Callable[[str], str] = _invalid_rule_text
    try:
        raw = yaml.load(read(Path(path)).decode("utf-8-sig"), Loader=RuleLoader)
        if isinstance(raw, dict) and raw.get("schema_version") in (
            TUNED_RULE_SCHEMA,
            BELLMAN_SCHEMA,
            SPARSE_SCHEMA,
            CENTERED_SCHEMA,
            CENTERED_V2_SCHEMA,
        ):
            if raw["schema_version"] == CENTERED_V2_SCHEMA:
                error_class = InvalidCenteredV2Rule
                worded = _invalid_centered_v2_rule_text
            elif raw["schema_version"] == CENTERED_SCHEMA:
                error_class = InvalidCenteredRule
                worded = _invalid_centered_rule_text
            elif raw["schema_version"] == SPARSE_SCHEMA:
                error_class = InvalidSparseRule
                worded = _invalid_sparse_rule_text
            elif raw["schema_version"] == BELLMAN_SCHEMA:
                error_class = InvalidBellmanRule
                worded = _invalid_bellman_rule_text
            else:
                error_class = InvalidTunedRule
                worded = invalid_tuned_rule_text
            tuned = TunedRule.from_mapping(cast(dict[str, Any], raw))
            tuned.check_plan()
            return tuned
        raise ValueError("expected a historical research rule")
    except Exception as exc:
        reason = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        raise error_class(worded(reason)) from None


def _tuned_round(
    state: TunedState,
    counts: dict[str, TaskCounter],
    baseline: Mapping[str, OutcomeValue | None],
    candidate: Mapping[str, OutcomeValue | None],
) -> TunedLook:
    """Retain the observed arm's constraint on an incomplete difference."""
    if state.rule.centered:
        # Stable identities matter for centering. File row order can vary by round or arm.
        pairs: list[tuple[int | None, int | None]] = []
        for task in state.rule.tasks:
            old, new = baseline.get(task), candidate.get(task)
            counts[task].add(old, new)
            pairs.append(
                (
                    None if old in (None, "error") else int(old == "pass"),
                    None if new in (None, "error") else int(new == "pass"),
                )
            )
        return state.advance_pairs(pairs)
    losses = gains = ties = known_losses = known_gains = missing_both = successes = 0
    for task, c in counts.items():
        old, new = baseline.get(task), candidate.get(task)
        c.add(old, new)
        successes += old == "pass"
        old_missing = old in (None, "error")
        new_missing = new in (None, "error")
        if old_missing and new_missing:
            missing_both += 1
        elif old_missing or new_missing:
            if old == "pass" or new == "fail":
                known_losses += 1
            else:
                known_gains += 1
        elif old == new:
            ties += 1
        elif old == "pass":
            losses += 1
        else:
            gains += 1
    return state.advance(
        losses,
        ties,
        gains,
        known_losses=known_losses,
        known_gains=known_gains,
        missing_both=missing_both,
        baseline_successes=successes,
    )


def decide_tuned(
    rule: TunedRule,
    baseline: Sequence[PathLike],
    candidate: Sequence[PathLike],
    *,
    fmt: str = "auto",
    previous: PathLike | None = None,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> TunedDecision:
    """Validate the entire supplied prefix, then score through the first stop only."""
    common = dict(
        schema_version={
            "centered": CENTERED_DECISION_SCHEMA,
            "centered-v2": CENTERED_V2_DECISION_SCHEMA,
            "sparse": SPARSE_DECISION_SCHEMA,
            "bellman": BELLMAN_DECISION_SCHEMA,
            "tuned": TUNED_DECISION_SCHEMA,
        }[rule.name],
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=rule.max_rounds,
    )
    try:
        rule.check_plan()
        data = read_inputs(
            baseline,
            candidate,
            fmt=fmt,
            tasks=frozenset(rule.tasks),
            score=rule.score,
            pass_at_least=rule.pass_at_least,
            read=read,
        )
        k = validate_rounds(data, rule)
        counts = {task: TaskCounter() for task in rule.tasks}
        state = TunedState(rule)
        history: list[TunedLook] = []
        for r in range(1, k + 1):
            look = _tuned_round(state, counts, data.baseline[r], data.candidate[r])
            history.append(look)
            if look.held or look.verdict is not Verdict.INCONCLUSIVE:
                break
        last = history[-1]

        def prefix_tasks(rounds: int) -> tuple[OutcomeTaskCounts, ...]:
            if rounds == last.round:
                return task_counts(counts, rounds)
            prior = {task: TaskCounter() for task in rule.tasks}
            for r in range(1, rounds + 1):
                for task, c in prior.items():
                    c.add(data.baseline[r].get(task), data.candidate[r].get(task))
            return task_counts(prior, rounds)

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
            tasks=task_counts(counts, last.round),
            verdict=last.verdict,
            exit_code=EXIT_CODES[last.verdict],
            reasons=last.reasons(rule),
        )
        result = TunedDecision.create(**fields)
        if previous is not None:
            seal = check_previous_tuned(Path(previous), result, prefix_tasks, read=read)
            result = TunedDecision.create(**fields, previous_sha256=seal)
        return result
    except (ValueError, OSError) as exc:
        return TunedDecision.create(
            **common, verdict=Verdict.ERROR, exit_code=3, reasons=(str(exc),)
        )


def invalid_tuned_decision(
    reason: str,
    *,
    bellman: bool = False,
    sparse: bool = False,
    centered: bool = False,
    centered_v2: bool = False,
) -> TunedDecision:
    return TunedDecision.create(
        schema_version=CENTERED_V2_DECISION_SCHEMA
        if centered_v2
        else CENTERED_DECISION_SCHEMA
        if centered
        else SPARSE_DECISION_SCHEMA
        if sparse
        else BELLMAN_DECISION_SCHEMA
        if bellman
        else TUNED_DECISION_SCHEMA,
        verdict=Verdict.ERROR,
        exit_code=3,
        reasons=(reason,),
        rounds_registered=0,
    )


def effective_limit(rule: TunedRule) -> int:
    n, points = len(rule.tasks), rule.margin_j // 2
    if rule.centered_v2:
        return centered_v2.stop_limit(n, points)
    if rule.centered:
        return centered.DESIGNS[n, points][1]
    return rule.max_rounds


def conditions(rule: TunedRule) -> str:
    scope = (
        "The unit is a whole round. Dependence inside each round is allowed."
        if rule.cluster == "round"
        else "Task pairs must be conditionally independent given the entire pre-round history, "
        "including prior missingness and randomization. Shared shocks can violate this."
    )
    rates = (
        "The directional bounds for wrong PASS and wrong BLOCK are 1/72 and 1/50."
        if rule.centered_v2 and len(rule.tasks) == 200
        else "The directional bounds for wrong PASS and wrong BLOCK are at most 2.5% each."
    )
    return (
        scope + " The conditional mean loss must remain on the tested null side at every "
        "reached round. " + rates
    )
