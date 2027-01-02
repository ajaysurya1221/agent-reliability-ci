"""Change rule with a random order (record 0052): a draw decides which version runs first.

docs/STATISTICS_RANDOM_ORDER.md defines the rule. This module holds the rule file, the looks at the
round ends, the sealed decision and its text. random_order_bets.py plays the two balances.
"""

from __future__ import annotations

import json
import re
import secrets
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from statistics import median
from typing import Annotated, Any, Literal, cast

from pydantic import (
    BeforeValidator,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
    field_validator,
    model_validator,
)

from arci import change_case_history

# Four of these are private there. That module must stay as it is, because its proof is tied to the
# file, so they cannot get public names. They mean the same for this rule.
from arci.change_case_history import (
    CaseHistoryDecision,
    Side,
    _first_error,  # pyright: ignore[reportPrivateUsage]
    _is_graded,  # pyright: ignore[reportPrivateUsage]
    _wealth_text,  # pyright: ignore[reportPrivateUsage]
    _whole,  # pyright: ignore[reportPrivateUsage]
    omitted_pairs,
    readable_wealth,
)
from arci.change_rule import markdown_label, scope_line, task_warning
from arci.hashing import hash_record
from arci.importers import OutcomeError, loads_json
from arci.outcome_report import escape_terminal
from arci.outcome_schema import (
    NORMALISATION,
    NonEmptyString,
    NonNegativeInt,
    OutcomeInput,
    OutcomeRoundDigest,
    OutcomeRule,
    OutcomeTaskCounts,
    PositiveInt,
)
from arci.random_order_bets import Play
from arci.random_order_offers import TARGET, UNIT, Pair
from arci.schema import EXIT_CODES, Model, Sealed, Sha256, Verdict
from arci.suite_schedule import arm_order
from arci.suite_schema import SuiteId
from arci.suite_stats import SuitePlanError, default_max_errored_pairs

RULE_SCHEMA = "arci-change/10"
DECISION_SCHEMA = "arci-change-decision/10"
MAX_ROUNDS = 40
FIRST_VERDICT = 6  # a wealth can at most double in a round, and 2**5 is below 40
MAX_TASKS = 400
THRESHOLD = 40

# The orders that the plan check plays, over and over: True if the old version runs first.
_CHECKED_ORDERS = ((True, False), (True, True, False, False))


# --- rule ----------------------------------------------------------------------


class InvalidRandomOrderRule(OutcomeError):
    """Rule parsing failed after the file declared the random-order schema."""


def invalid_rule_text(reason: str) -> str:
    """The refusal of a rule file that declared this schema, naming that schema."""
    return f"the rule file is not a valid {RULE_SCHEMA} rule: {reason}"


def _seed(value: object) -> object:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("must be 64 lower-case hex digits, as text")
    return value


class RandomOrderRule(Model):
    schema_version: Literal["arci-change/10"]
    suite_id: SuiteId
    tasks: tuple[NonEmptyString, ...] = Field(min_length=1)
    alpha: Literal["1/20"]
    margin: str
    order_seed: Annotated[str, BeforeValidator(_seed)]
    first_verdict_round: Annotated[Literal[6], BeforeValidator(_whole)]
    max_rounds: Annotated[PositiveInt, Field(ge=FIRST_VERDICT, le=MAX_ROUNDS)]
    max_errored_pairs: NonNegativeInt
    score: NonEmptyString | None = None
    pass_at_least: str | None = None
    cluster: Literal["none"]
    fixed_before_runs: Literal[True]

    @field_validator("fixed_before_runs", mode="before")
    @classmethod
    def _fixed(cls, value: object) -> object:
        if value is not True:
            raise ValueError("this rule requires fixed_before_runs: true")
        return value

    @field_validator("tasks")
    @classmethod
    def _tasks(cls, tasks: tuple[str, ...]) -> tuple[str, ...]:
        if len(tasks) > MAX_TASKS:
            raise ValueError(
                f"this rule takes at most {MAX_TASKS} tasks, and there are {len(tasks)}"
            )
        if len(set(tasks)) != len(tasks):
            raise ValueError("tasks must be unique")
        return tuple(sorted(tasks))

    @model_validator(mode="after")
    def _plan(self) -> RandomOrderRule:
        n, k = len(self.tasks), self.max_rounds
        try:
            # The standard rule checks the margin and pass_at_least.
            OutcomeRule(
                schema_version="arci-outcomes/1",
                suite_id=self.suite_id,
                tasks=self.tasks,
                margin=self.margin,
                max_rounds=k,
                max_errored_pairs=self.max_errored_pairs,
                pass_at_least=self.pass_at_least,
                fixed_before_runs=True,
            )
        except ValidationError as exc:
            raise ValueError(_first_error(exc)) from None
        expected = default_max_errored_pairs(n, k)
        if self.max_errored_pairs != expected:
            raise ValueError(f"max_errored_pairs must be {expected} for {n} tasks and {k} rounds")
        return self

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> RandomOrderRule:
        """Validate a loaded rule file. Every refusal is an InvalidRandomOrderRule."""
        try:
            unknown = sorted(str(name) for name in set(raw) - set(cls.model_fields))
            if unknown:
                raise ValueError(f"unknown rule fields: {', '.join(unknown)}")
            for name, value in raw.items():
                if value is None:
                    raise ValueError(f"{name} must not be null")
            return cls.model_validate(dict(raw))
        except ValidationError as exc:
            raise InvalidRandomOrderRule(_first_error(exc)) from None
        except ValueError as exc:
            raise InvalidRandomOrderRule(str(exc)) from None

    def rule_fields(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)

    def digest(self) -> str:
        """The rule digest, computed as for the other rules (rule.sha256)."""
        return hash_record(self.rule_fields())

    def old_first(self, round: int) -> bool:
        """Whether the old version runs first in this round. order_seed is part of the digest."""
        return arm_order(self.digest(), 0, round)[0] == "baseline"

    def floors(self) -> dict[str, int | None]:
        """The numbers the plan prints before any evaluated launch, for the order of this rule.

        The other rules call the first two "earliest". Here a verdict can come before them, because
        the bets depend on the results and on the order.

        A plan that check_plan refuses has no round for a version that never differs.
        """
        order = [self.old_first(r) for r in range(1, self.max_rounds + 1)]
        return dict(
            all_lost_block_round=self._first(Verdict.BLOCK, (1, 0), order),
            all_won_pass_round=self._first(Verdict.PASS, (0, 1), order),
            never_differs_pass_round=self._first(Verdict.PASS, (1, 1), order)
            if self.can_pass()
            else None,
        )

    def _first(self, verdict: Verdict, pair: Pair, order: Sequence[bool]) -> int | None:
        """The round end that gives the verdict if every pair is this one.

        The order starts again after its last round.
        """
        play = Play(len(self.tasks), self.max_rounds, Fraction(self.margin))
        for r in range(1, self.max_rounds + 1):
            play.advance(order[(r - 1) % len(order)], [pair] * len(self.tasks))
            reached = _reached(play)
            if reached is not Verdict.INCONCLUSIVE:
                return r if reached is verdict else None
        return None

    def can_pass(self) -> bool:
        """Whether a version that never differs gets PASS in both fixed orders of check_plan."""
        return all(self._first(Verdict.PASS, (1, 1), order) for order in _CHECKED_ORDERS)

    def check_plan(self) -> None:
        """Refuse a plan that cannot give PASS to a version that never differs.

        This must not look at the drawn order. Otherwise, whoever draws again after a refusal picks
        the order, and the limit of the rule needs an order that nobody picked. So it plays two
        fixed orders. With a margin at the edge, PASS can still be out of reach in the drawn order.
        """
        if not self.can_pass():
            raise SuitePlanError("budget cannot establish PASS for a candidate that never differs")


def build_rule(
    suite_id: str,
    tasks: Sequence[str],
    max_rounds: int,
    *,
    margin: str,
    score: str | None = None,
    pass_at_least: str | None = None,
    order_seed: str | None = None,
) -> RandomOrderRule:
    """The rule for a margin written as the standard rule takes it. Raises ValueError.

    Without order_seed it draws a new one, so each campaign has its own order. The plan check is
    separate (check_plan), so that its message can be shown with the plan.
    """
    if type(max_rounds) is not int or not FIRST_VERDICT <= max_rounds <= MAX_ROUNDS:
        raise ValueError(
            f"--max-rounds must be between {FIRST_VERDICT} and {MAX_ROUNDS} with this rule"
        )
    if isinstance(tasks, str) or not tasks:
        raise ValueError("tasks must be a non-empty list of task ids")
    try:
        return RandomOrderRule(
            schema_version=RULE_SCHEMA,
            suite_id=suite_id,
            tasks=tuple(tasks),
            alpha="1/20",
            margin=margin,
            order_seed=secrets.token_hex(32) if order_seed is None else order_seed,
            first_verdict_round=FIRST_VERDICT,
            max_rounds=max_rounds,
            max_errored_pairs=default_max_errored_pairs(len(tasks), max_rounds),
            score=score,
            pass_at_least=pass_at_least,
            cluster="none",
            fixed_before_runs=True,
        )
    except ValidationError as exc:
        raise ValueError(_first_error(exc)) from None


# --- round-end inference ---------------------------------------------------------


def _reached(play: Play) -> Verdict:
    """The verdict of the two balances. BLOCK comes first if both have reached the target."""
    passing, blocking = play.wealth
    if blocking >= TARGET:
        return Verdict.BLOCK
    return Verdict.PASS if passing >= TARGET else Verdict.INCONCLUSIVE


class RandomOrderLook(Model):
    """One complete round end. errored_pairs counts all rounds so far."""

    round: PositiveInt
    old_first: StrictBool
    errored_pairs: NonNegativeInt
    pass_wealth: str
    block_wealth: str
    verdict: Verdict

    def reasons(self, rule: RandomOrderRule) -> tuple[str, ...]:
        if self.verdict is Verdict.ERROR:
            return (
                f"At round {self.round}, {self.errored_pairs} errored pairs exceeded the "
                f"registered tolerance of {rule.max_errored_pairs}.",
            )
        if self.verdict is Verdict.BLOCK:
            return (f"Mean loss exceeds the registered margin {rule.margin}.",)
        if self.verdict is Verdict.PASS:
            return (f"Mean loss is below the registered margin {rule.margin}.",)
        return (
            "No decision: there is not enough evidence for PASS or for BLOCK "
            f"(neither wealth has reached {THRESHOLD}).",
        )


class RandomOrderState:
    """Both balances, the errored pairs and the first decision, which stands."""

    def __init__(self, rule: RandomOrderRule) -> None:
        self.rule = rule
        self.round = 0
        self.errors = 0
        self.play = Play(len(rule.tasks), rule.max_rounds, Fraction(rule.margin))
        self.verdict = Verdict.INCONCLUSIVE

    def advance(self, pairs: Sequence[Pair]) -> RandomOrderLook:
        """Add one complete round: the old and the new result of each case, or None if errored.

        The pairs are in the order of rule.tasks, and which version ran first comes from the rule.
        Once a round end gives ERROR, BLOCK or PASS, nothing is played any more. Later looks repeat
        its numbers and its verdict, so a caller may look past a decision.
        """
        if len(pairs) != len(self.rule.tasks):
            raise ValueError("a round must hold one pair for every task")
        if not all(pair is None or _is_graded(pair) for pair in pairs):
            raise ValueError("a pair must be two results of 0 or 1, or None")
        if self.round >= self.rule.max_rounds:
            raise ValueError("more rounds than max_rounds")
        old_first = self.rule.old_first(self.round + 1)
        if self.verdict is Verdict.INCONCLUSIVE:
            self.play.advance(old_first, pairs)
            self.errors += sum(pair is None for pair in pairs)
            too_many = self.errors > self.rule.max_errored_pairs
            self.verdict = Verdict.ERROR if too_many else _reached(self.play)
        self.round += 1
        return RandomOrderLook(
            round=self.round,
            old_first=old_first,
            errored_pairs=self.errors,
            pass_wealth=_wealth_text(self.wealth("pass")),
            block_wealth=_wealth_text(self.wealth("block")),
            verdict=self.verdict,
        )

    def wealth(self, side: Side) -> Fraction:
        """The exact wealth of one side now."""
        return Fraction(self.play.wealth[0 if side == "pass" else 1], UNIT)


class RandomOrderDecision(Sealed):
    schema_version: Literal["arci-change-decision/10"] = DECISION_SCHEMA
    rule: RandomOrderRule | None = None
    rule_sha256: Sha256 | None = None
    normalisation: Annotated[Literal[1], BeforeValidator(_whole)] = NORMALISATION
    inputs: tuple[OutcomeInput, ...] = ()
    round_digests: tuple[OutcomeRoundDigest, ...] = ()
    rounds_registered: NonNegativeInt
    rounds_supplied: NonNegativeInt = 0
    last_round_evaluated: NonNegativeInt = 0
    stopped_at_round: NonNegativeInt = 0
    history: tuple[RandomOrderLook, ...] = ()
    tasks: tuple[OutcomeTaskCounts, ...] = ()
    verdict: Verdict
    exit_code: Annotated[StrictInt, Field(ge=0, le=3)]
    reasons: tuple[str, ...]
    previous_sha256: Sha256 | None = None


def check_previous(
    path: Path,
    current: RandomOrderDecision,
    prefix_tasks: Callable[[int], tuple[OutcomeTaskCounts, ...]],
    *,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> str:
    """Verify a predecessor against the inference recomputed from this supplied prefix."""
    try:
        raw = loads_json(read(path).decode("utf-8-sig"))
        prev = RandomOrderDecision.model_validate(raw)
        written = prev.model_dump(mode="json")
        if json.dumps(raw, sort_keys=True) != json.dumps(written, sort_keys=True):
            raise ValueError("a field is missing or has another JSON type, such as 1.0 for 1")
        k = prev.rounds_supplied
        if current.rule is None or not prev.validate_seal() or prev.verdict is Verdict.ERROR:
            raise ValueError("invalid seal, rule or predecessor verdict")
        if not 1 <= k <= current.rounds_supplied:
            raise ValueError("the predecessor has other rounds")
        last = current.history[:k][-1]
        expected = dict(
            rule=current.rule,
            rule_sha256=current.rule_sha256,
            round_digests=current.round_digests[:k],
            rounds_registered=current.rounds_registered,
            last_round_evaluated=last.round,
            stopped_at_round=last.round,
            history=current.history[:k],
            tasks=prefix_tasks(last.round),
            verdict=last.verdict,
            exit_code=EXIT_CODES[last.verdict],
            reasons=last.reasons(current.rule),
        )
        if any(getattr(prev, name) != value for name, value in expected.items()):
            raise ValueError("previous inference differs")
        if any(not i.rounds or tuple(sorted(set(i.rounds))) != i.rounds for i in prev.inputs):
            raise ValueError("invalid previous input rounds")
        for arm in ("baseline", "candidate"):
            rounds = {r for item in prev.inputs if item.arm == arm for r in item.rounds}
            if rounds != set(range(1, k + 1)):
                raise ValueError("previous input rounds differ")
        return prev.record_sha256
    except OSError as exc:
        raise OutcomeError(f"the previous decision cannot be read: {exc}") from exc
    except Exception as exc:
        raise OutcomeError(
            "the previous decision is not a usable decision of this rule: it must be the unchanged "
            "decision of an earlier round of this campaign"
        ) from exc


# --- text ------------------------------------------------------------------------


def assumptions() -> str:
    return "\n".join(
        (
            "Conditions for the campaign bound:",
            "Fix the tasks, the margin, the number of rounds and this rule before the first "
            "evaluated launch. Use fresh answers in every round, never omit or replace a round, "
            "and label infrastructure failures as errors.",
            "ARCI draws at random which version runs first in each round. Nothing may react to "
            "that draw. One launch of a round may have better or worse conditions than the other, "
            "also for many tasks at once.",
            "Within a round, the result of one task must not change the result of another task, "
            "for example through a shared limit or shared files.",
            "The loss of a round is its average over both possible orders. It must be on the same "
            "side of the margin in every round, in good and in bad conditions.",
            "Under these conditions, a wrong PASS has probability at most 2.5%, and a wrong BLOCK "
            "has probability at most 2.5%.",
            "Not covered: an outage in which everything fails, in both launches of a round or in "
            "one, because it can hide a loss; a failing service that only one version uses, "
            "because it can hide a loss or look like one; a loss that moves across the margin "
            "during the campaign; and another campaign on the same tasks after a look at the "
            "first one.",
        )
    )


# For arci verdict only: check-change runs each round in this order itself.
_ORDER_NOTE = (
    "The result files do not say which version ran first. So this verdict holds only if every "
    "round was run in the order that the rule file gives. It also holds only if ARCI drew the "
    "order_seed in that file, the random digits behind the order, for this comparison alone. Do "
    "not edit or choose them, and do not use the file for a second comparison."
)


def _loss(rule: RandomOrderRule) -> str:
    """The margin as the standard rule prints it: with its points if they are a whole number."""
    points = 100 * Fraction(rule.margin)
    return rule.margin + (f", {points} points" if points.denominator == 1 else "")


def rule_line(rule: RandomOrderRule) -> str:
    """The one line that names the rule, shared by the transcript and the report."""
    n, k = len(rule.tasks), rule.max_rounds
    return (
        f"Random-order rule ({RULE_SCHEMA}): margin {_loss(rule)}; "
        f"no PASS or BLOCK before round {rule.first_verdict_round}; "
        f"{n} task{'' if n == 1 else 's'}; {k} planned rounds."
    )


def plan_examples(rule: RandomOrderRule, floors: Mapping[str, int | None]) -> list[str]:
    """The numbers of floors() in the plan. They are examples, because no verdict waits for them."""

    def end(verdict: Verdict, key: str) -> str:
        found = floors[key]
        if found is None:
            return f"no {verdict} within {rule.max_rounds} rounds"
        return f"{verdict} at round {found}"

    drawn = "examples for the order that ARCI drew. A verdict can come earlier or later."
    if rule.can_pass():
        both = f"{end(Verdict.PASS, 'never_differs_pass_round')}. These are three {drawn}"
    else:  # refused. floors() has no round then, but in the drawn order there may be one
        both = (
            f"some orders give no PASS within {rule.max_rounds} rounds. "
            f"The two lines before this one are {drawn}"
        )
    return [
        "If the old version always passes and the new one always fails: "
        f"{end(Verdict.BLOCK, 'all_lost_block_round')}.",
        "If the old version always fails and the new one always passes: "
        f"{end(Verdict.PASS, 'all_won_pass_round')}.",
        f"If both versions always pass: {both}",
    ]


def _sentence(rule: RandomOrderRule, look: RandomOrderLook) -> str:
    """The sentence that the standard rule prints for this verdict (arci.change)."""
    where = f"on these {len(rule.tasks)} tasks the new version is"
    than = f"worse than the old one by more than the allowed loss of {_loss(rule)}."
    if look.verdict is Verdict.PASS:
        return f"PASS: {where} not {than} It does not say the new version is better."
    if look.verdict is Verdict.BLOCK:
        return f"BLOCK: {where} {than}"
    if look.verdict is Verdict.INCONCLUSIVE:
        return (
            f"INCONCLUSIVE: after {look.round} rounds the runs do not decide either way. "
            "That is an answer, not a failure: there is not enough evidence yet."
        )
    return "ERROR: the campaign could not be completed, so there is no verdict."


def errored_flags(history: Sequence[RandomOrderLook]) -> list[str]:
    """The rounds with unusually many errored pairs, picked as for the other rules."""
    so_far = [0, *(look.errored_pairs for look in history)]
    alone = [after - before for before, after in pairwise(so_far)]
    return [
        f"Round {look.round} had {errored} errored pairs, more than three times the campaign "
        "median. Lost results do not break the 2.5% limit on wrong verdicts, because each one "
        "counts as the worst result for both verdicts. But look for the cause: if one task made "
        "others fail, for example by using up a rate limit, the 2.5% limit does not hold. An "
        "outage can also hide a loss."
        for look, errored in zip(history, alone, strict=True)
        if errored > 3 * median(alone)
    ]


def _both(look: RandomOrderLook) -> list[str]:
    """Why a BLOCK stands although PASS has reached 40 in the same round."""
    if look.verdict is not Verdict.BLOCK or Fraction(look.pass_wealth) < THRESHOLD:
        return []
    return [
        f"The PASS wealth has reached {THRESHOLD} too, in the same round. Then the verdict is "
        "BLOCK."
    ]


def task_table(decision: RandomOrderDecision) -> list[str]:
    """All tasks with their counts as Markdown, with the columns of the standard report."""
    # It reads only the tasks and the last round, and both records have them.
    return change_case_history.task_table(cast(CaseHistoryDecision, decision))


def render_random_order(decision: RandomOrderDecision, *, markdown: bool = False) -> str:
    rule = decision.rule
    last = decision.history[-1] if decision.history else None
    # The sealed reasons are printed, as for the other rules. Only the sentences this module
    # writes for the last look are known to be safe as they are; anything else is escaped.
    label = markdown_label if markdown else escape_terminal
    reasons = decision.reasons
    if not (rule and last and reasons == last.reasons(rule)):
        reasons = tuple(label(reason) for reason in reasons)
    lines = [f"VERDICT: {decision.verdict} (exit {decision.exit_code})"]
    if rule and last:
        if decision.verdict is not Verdict.ERROR:
            lines.append(scope_line(len(rule.tasks)))
        lines.append(_sentence(rule, last))
    if rule:
        lines.append(rule_line(rule))
    lines.extend(reasons)
    if rule:
        lines.append(f"Rule SHA-256: {decision.rule_sha256}")
    if rule and last:
        lines.append(
            f"Evaluated through round {last.round} of {rule.max_rounds}. "
            f"PASS wealth {readable_wealth(last.pass_wealth)}, "
            f"BLOCK wealth {readable_wealth(last.block_wealth)}. "
            "Each wealth measures the evidence for one verdict. It starts at 1, and a verdict "
            f"needs {THRESHOLD}."
        )
        lines.extend(_both(last))
        lines.extend(errored_flags(decision.history))
        lines.extend(omitted_pairs(decision.tasks, last.round, decision.verdict))
    return "\n".join(lines)


def render_replay(decision: RandomOrderDecision, *, markdown: bool = False) -> str:
    result = render_random_order(decision, markdown=markdown)
    if decision.rule is None:
        return result
    label = markdown_label if markdown else escape_terminal
    worse = task_warning(decision.tasks, decision.last_round_evaluated, decision.verdict, label)
    table = task_table(decision) if markdown and decision.tasks else []
    return "\n".join([result, *worse, *table, _ORDER_NOTE, assumptions()])
