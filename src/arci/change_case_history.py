"""Change rule with case history (record 0049): each case is compared with its own past.

docs/STATISTICS_CASE_HISTORY.md defines the rule. Only whole numbers decide: each wealth is a
numerator and a denominator that are never reduced, and a reading that cuts off digits is used
only when it has the same six digits, and so the same answer, as the exact value.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from math import prod
from pathlib import Path
from typing import Annotated, Any, Literal, cast

from pydantic import Field, StrictBool, ValidationError, field_validator, model_validator

from arci.change_rule import (
    STAKES,
    ChangeLook,
    errored_round_flags,
    markdown_label,
    scope_line,
    task_warning,
)
from arci.hashing import hash_record
from arci.importers import OutcomeError, loads_json
from arci.outcome_report import escape_terminal, text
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
from arci.schema import EXIT_CODES, Model, Sealed, Sha256, Verdict
from arci.suite_schema import SuiteId
from arci.suite_stats import (
    SuiteRule,
    check_rule_plan,
    default_max_errored_pairs,
    earliest_block_round,
    earliest_pass_round,
    never_differs_pass_round,
    wealth_text,
)

Side = Literal["pass", "block"]

RULE_SCHEMA = "arci-change/9"
DECISION_SCHEMA = "arci-change-decision/9"
MAX_ROUNDS = 40
THRESHOLD = 40

# Bits kept by a cut-off reading. It never changes an answer. Tests set it low.
_BITS = 128


# --- rule ----------------------------------------------------------------------


class InvalidCaseHistoryRule(OutcomeError):
    """Rule parsing failed after the file declared the case-history schema."""


def invalid_rule_text(reason: str) -> str:
    """The refusal of a rule file that declared this schema, naming that schema."""
    return f"the rule file is not a valid {RULE_SCHEMA} rule: {reason}"


def _first_error(exc: ValidationError) -> str:
    """The first validation error, with the field it belongs to when there is one."""
    error = exc.errors()[0]
    where = ".".join(str(part) for part in error["loc"])
    reason = error["msg"].removeprefix("Value error, ")
    return f"{where}: {reason}" if where else reason


class CaseHistoryRule(Model):
    schema_version: Literal["arci-change/9"]
    suite_id: SuiteId
    tasks: tuple[NonEmptyString, ...] = Field(min_length=1)
    alpha: Literal["1/20"]
    margin: str
    stakes: tuple[Literal["1/4"], Literal["1/2"]]
    smallest_factor: Literal["1/2"]
    max_rounds: Annotated[PositiveInt, Field(le=MAX_ROUNDS)]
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
        if len(set(tasks)) != len(tasks):
            raise ValueError("tasks must be unique")
        return tuple(sorted(tasks))

    @model_validator(mode="after")
    def _plan(self) -> CaseHistoryRule:
        n, k = len(self.tasks), self.max_rounds
        try:
            # The standard rule checks the margin, pass_at_least and the number of pairs.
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
    def from_mapping(cls, raw: Mapping[str, Any]) -> CaseHistoryRule:
        """Validate a loaded rule file. Every refusal is an InvalidCaseHistoryRule."""
        try:
            unknown = sorted(str(name) for name in set(raw) - set(cls.model_fields))
            if unknown:
                raise ValueError(f"unknown rule fields: {', '.join(unknown)}")
            for name, value in raw.items():
                if value is None:
                    raise ValueError(f"{name} must not be null")
            return cls.model_validate(dict(raw))
        except ValidationError as exc:
            raise InvalidCaseHistoryRule(_first_error(exc)) from None
        except ValueError as exc:
            raise InvalidCaseHistoryRule(str(exc)) from None

    def rule_fields(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)

    def digest(self) -> str:
        """The rule digest, computed as for the other rules (rule.sha256)."""
        return hash_record(self.rule_fields())

    def _standard(self) -> SuiteRule:
        """The standard rule with this plan. Both have the same factors if all S_i are equal."""
        return SuiteRule(
            Fraction(self.alpha),
            Fraction(self.margin),
            STAKES,
            len(self.tasks),
            self.max_rounds,
            self.max_errored_pairs,
        )

    def floors(self) -> dict[str, int | None]:
        """The numbers the plan prints before any evaluated launch."""
        rule = self._standard()
        return dict(
            earliest_block_round=earliest_block_round(rule),
            earliest_pass_round=earliest_pass_round(rule),
            never_differs_pass_round=never_differs_pass_round(rule),
        )

    def check_plan(self) -> tuple[str, ...]:
        """Refuse a plan as the standard rule does (SuitePlanError), or return its warnings."""
        return check_rule_plan(self._standard())


def build_rule(
    suite_id: str,
    tasks: Sequence[str],
    max_rounds: int,
    *,
    margin: str,
    score: str | None = None,
    pass_at_least: str | None = None,
) -> CaseHistoryRule:
    """The rule for a margin written as the standard rule takes it. Raises ValueError.

    The plan check is separate (check_plan), so that its message can be shown with the plan.
    """
    if type(max_rounds) is not int or not 1 <= max_rounds <= MAX_ROUNDS:
        raise ValueError(f"--max-rounds must be between 1 and {MAX_ROUNDS} with this rule")
    if isinstance(tasks, str) or not tasks:
        raise ValueError("tasks must be a non-empty list of task ids")
    try:
        return CaseHistoryRule(
            schema_version=RULE_SCHEMA,
            suite_id=suite_id,
            tasks=tuple(tasks),
            alpha="1/20",
            margin=margin,
            stakes=("1/4", "1/2"),
            smallest_factor="1/2",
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


class _Wealth:
    """The two wealths of one side, one for each start stake, as whole numbers."""

    def __init__(self, sign: Literal[1, -1], margin: Fraction) -> None:
        self.sign = sign
        self.margin = margin
        self.products = [(1, 1), (1, 1)]  # numerator and denominator for the stakes 1/4 and 1/2
        self.crossed = False

    def advance(self, groups: Counter[tuple[int, int | None]], rounds: int) -> None:
        """Multiply by one round. groups counts the cases by (S_i, d), rounds is t."""
        s, a, b = self.sign, self.margin.numerator, self.margin.denominator
        n = groups.total()
        gain = sum(past * count for (past, _), count in groups.items())  # G
        scale = n * (rounds + 2)  # N T
        unit = (b - s * a) * scale  # U
        centres = {past: b * (n * past - gain) for past, _ in groups}  # C_i
        largest = max(0, *(s * centre for centre in centres.values()))  # M
        # X_i for each group. An errored pair has the worst value for the claim of this side.
        terms = [
            (s * ((-s if d is None else d) * b + a) * scale - s * centres[past], count)
            for (past, d), count in groups.items()
        ]
        for i, k in enumerate((4, 2)):
            whole = max(k * unit, 2 * (unit + largest))  # W
            numerator, denominator = self.products[i]
            self.products[i] = (
                numerator * prod((whole + x) ** count for x, count in terms),
                denominator * whole**n,
            )

    def exact(self) -> Fraction:
        """The mean of the two wealths."""
        return sum((Fraction(*product) for product in self.products), Fraction(0)) / 2

    def look(self) -> str:
        """Record whether the mean has reached 40, and return its first six digits.

        Whole-number division gives a lower and an upper bound of the mean. With the same six
        digits they lie on the same side of 40, and so does the mean. If the digits differ,
        the exact value is read, which is slow for many cases.
        """
        size = max(n.bit_length() - d.bit_length() for n, d in self.products)
        shift = _BITS - size
        cut = sum((n << shift) // d if shift >= 0 else n // (d << -shift) for n, d in self.products)
        unit = Fraction(2) ** -shift / 2
        value = cut * unit
        if wealth_text(value) != wealth_text((cut + 2) * unit):
            value = self.exact()
        self.crossed |= value >= THRESHOLD
        return wealth_text(value)


class CaseHistoryLook(Model):
    """One complete round end. errored_pairs counts all rounds so far.

    A side has crossed when its wealth has reached 40 at this or an earlier round end.
    """

    round: PositiveInt
    errored_pairs: NonNegativeInt
    pass_wealth: str
    pass_crossed: StrictBool
    block_wealth: str
    block_crossed: StrictBool
    verdict: Verdict

    def reasons(self, rule: CaseHistoryRule) -> tuple[str, ...]:
        if self.verdict is Verdict.ERROR:
            return ("errored pairs exceed max_errored_pairs",)
        if self.verdict is Verdict.BLOCK:
            return (f"Mean loss exceeds the registered margin {rule.margin}.",)
        if self.verdict is Verdict.PASS:
            return (f"Mean loss is below the registered margin {rule.margin}.",)
        return (f"No decision: neither wealth has reached {THRESHOLD}.",)


class CaseHistoryState:
    """The past of each case, both wealths and the first decision, which stands."""

    def __init__(self, rule: CaseHistoryRule) -> None:
        margin = Fraction(rule.margin)
        self.rule = rule
        self.round = 0
        self.errors = 0
        self.sums = [0] * len(rule.tasks)  # S_i
        self.sides: dict[Side, _Wealth] = {"pass": _Wealth(1, margin), "block": _Wealth(-1, margin)}
        self.verdict = Verdict.INCONCLUSIVE

    def advance(self, differences: Sequence[int | None]) -> CaseHistoryLook:
        """Add one complete round: new minus old for each case, None for an errored pair.

        The differences are in the order of rule.tasks. Once a round end gives ERROR, BLOCK or
        PASS, later looks repeat that verdict, so a caller may look past a decision.
        """
        if len(differences) != len(self.sums):
            raise ValueError("a round must hold one pair for every task")
        if any(d is not None and (type(d) is not int or not -1 <= d <= 1) for d in differences):
            raise ValueError("a difference must be -1, 0, 1 or None")
        if self.round >= self.rule.max_rounds:
            raise ValueError("more rounds than max_rounds")
        groups = Counter(zip(self.sums, differences, strict=True))
        for wealth in self.sides.values():
            wealth.advance(groups, self.round)
        self.round += 1
        self.errors += sum(d is None for d in differences)
        self.sums = [past + (d or 0) for past, d in zip(self.sums, differences, strict=True)]
        passed, blocked = self.sides["pass"], self.sides["block"]
        pass_wealth, block_wealth = passed.look(), blocked.look()
        if self.verdict is Verdict.INCONCLUSIVE:
            if self.errors > self.rule.max_errored_pairs:
                self.verdict = Verdict.ERROR
            elif blocked.crossed:
                self.verdict = Verdict.BLOCK
            elif passed.crossed:
                self.verdict = Verdict.PASS
        return CaseHistoryLook(
            round=self.round,
            errored_pairs=self.errors,
            pass_wealth=pass_wealth,
            pass_crossed=passed.crossed,
            block_wealth=block_wealth,
            block_crossed=blocked.crossed,
            verdict=self.verdict,
        )

    def wealth(self, side: Side) -> Fraction:
        """The exact mean wealth of one side now."""
        return self.sides[side].exact()


class CaseHistoryDecision(Sealed):
    schema_version: Literal["arci-change-decision/9"] = DECISION_SCHEMA
    rule: CaseHistoryRule | None = None
    rule_sha256: Sha256 | None = None
    normalisation: Literal[1] = NORMALISATION
    inputs: tuple[OutcomeInput, ...] = ()
    round_digests: tuple[OutcomeRoundDigest, ...] = ()
    rounds_registered: NonNegativeInt
    rounds_supplied: NonNegativeInt = 0
    last_round_evaluated: NonNegativeInt = 0
    stopped_at_round: NonNegativeInt = 0
    history: tuple[CaseHistoryLook, ...] = ()
    tasks: tuple[OutcomeTaskCounts, ...] = ()
    verdict: Verdict
    exit_code: int
    reasons: tuple[str, ...]
    previous_sha256: Sha256 | None = None


def check_previous(
    path: Path,
    current: CaseHistoryDecision,
    prefix_tasks: Callable[[int], tuple[OutcomeTaskCounts, ...]],
    *,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> str:
    """Verify a predecessor against the inference recomputed from this supplied prefix."""
    try:
        prev = CaseHistoryDecision.model_validate(loads_json(read(path).decode("utf-8-sig")))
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
    except Exception as exc:
        raise OutcomeError(text("E24", reason="invalid case-history predecessor")) from exc


# --- text ------------------------------------------------------------------------


def assumptions() -> str:
    return "\n".join(
        (
            "Conditions for the campaign bound:",
            "Fix the tasks, the margin, the number of rounds and this rule before the first "
            "evaluated launch. Use fresh answers in every round, never omit or replace a round, "
            "and label infrastructure failures as errors.",
            "Within a round, the pairs of all tasks must be independent all together, given the "
            "earlier rounds. The old and the new result of one task may depend on each other.",
            "The mean loss must be on the same side of the margin in every round. "
            "Single tasks may change.",
            "Under these conditions, a wrong PASS has probability at most 2.5%, and a wrong BLOCK "
            "has probability at most 2.5%.",
            "Warning: tasks that fail together are not covered. If a service has a bad minute, "
            "many tasks of one launch can go wrong at once. Then wrong verdicts can be much more "
            "frequent than 2.5%. A service that fails only while the new version runs looks like "
            "a loss.",
            "Also not covered: a mean loss that moves across the margin during the campaign, and "
            "another campaign on the same tasks after a look at the first one.",
        )
    )


def _loss(rule: CaseHistoryRule) -> str:
    """The margin as the standard rule prints it: with its points if they are a whole number."""
    points = 100 * Fraction(rule.margin)
    return rule.margin + (f", {points} points" if points.denominator == 1 else "")


def rule_line(rule: CaseHistoryRule) -> str:
    """The one line that names the rule, shared by the transcript and the report."""
    n, k = len(rule.tasks), rule.max_rounds
    return (
        f"Case-history rule ({RULE_SCHEMA}), experimental: margin {_loss(rule)}; "
        f"stakes {' and '.join(rule.stakes)}; {n} task{'' if n == 1 else 's'}; "
        f"{k} planned round{'' if k == 1 else 's'}."
    )


def _sentence(rule: CaseHistoryRule, look: CaseHistoryLook) -> str:
    """The sentence that the standard rule prints for this verdict (arci.change)."""
    where = f"on these {len(rule.tasks)} tasks the new version is"
    than = f"worse than the old one by more than the allowed loss of {_loss(rule)}."
    if look.verdict is Verdict.PASS:
        return f"PASS: {where} not {than} It does not say the new version is better."
    if look.verdict is Verdict.BLOCK:
        return f"BLOCK: {where} {than}"
    if look.verdict is Verdict.INCONCLUSIVE:
        return (
            f"INCONCLUSIVE: after {look.round} rounds the runs do not decide "
            "either way. That is an answer, not a failure: there is not enough evidence yet."
        )
    return "ERROR: the campaign could not be completed, so there is no verdict."


def errored_flags(history: Sequence[CaseHistoryLook]) -> list[str]:
    """The notices for rounds with unusually many errored pairs, as for the other rules."""
    before = 0
    alone: list[CaseHistoryLook] = []
    for look in history:
        alone.append(look.model_copy(update={"errored_pairs": look.errored_pairs - before}))
        before = look.errored_pairs
    # errored_round_flags reads only the round and its own errored pairs from each look.
    return errored_round_flags(cast("Sequence[ChangeLook]", alone))


def render_case_history(decision: CaseHistoryDecision, *, markdown: bool = False) -> str:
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
            f"PASS wealth {last.pass_wealth}, BLOCK wealth {last.block_wealth}. "
            f"A verdict needs {THRESHOLD}."
        )
        lines.extend(errored_flags(decision.history))
    return "\n".join(lines)


def render_replay(decision: CaseHistoryDecision, *, markdown: bool = False) -> str:
    result = render_case_history(decision, markdown=markdown)
    if decision.rule is None:
        return result
    label = markdown_label if markdown else escape_terminal
    warning = task_warning(decision.tasks, decision.last_round_evaluated, decision.verdict, label)
    return "\n".join([result, *warning, assumptions()])
