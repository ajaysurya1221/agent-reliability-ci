"""Change rule with case history (record 0049): each case is compared with its own past.

docs/STATISTICS_CASE_HISTORY.md defines the rule. Only whole numbers decide. The money of each
account is a whole number of units of 10**-120 and is rounded down after each round, so every
implementation of the contract gets the same numbers.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from math import isqrt, prod
from pathlib import Path
from statistics import median
from typing import Annotated, Any, Literal

from pydantic import (
    BeforeValidator,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
    field_validator,
    model_validator,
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
from arci.per_task import warning
from arci.schema import EXIT_CODES, Model, Sealed, Sha256, Verdict
from arci.suite_schema import SuiteId
from arci.suite_stats import SuitePlanError, default_max_errored_pairs, wealth_text

Side = Literal["pass", "block"]
Hold = Literal["round", "lead", "spread"]
Pair = tuple[int, int] | None  # the old and the new result, 1 for a pass; None if errored

RULE_SCHEMA = "arci-change/9"
DECISION_SCHEMA = "arci-change-decision/9"
MAX_ROUNDS = 40
FIRST_VERDICT = 6  # no PASS or BLOCK before this round end
THRESHOLD = 40

_UNIT = 10**120  # the money that each account starts with
_NEEDED = (4 * THRESHOLD * _UNIT) ** 64  # constant, and slow to compute in every round
_GRID = 4096  # slopes are whole multiples of 1/4096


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


def _whole(value: object) -> object:
    """Literal[6] alone also takes 6.0, and Literal[1] also takes True."""
    if type(value) is not int:
        raise ValueError("must be a whole number")
    return value


class CaseHistoryRule(Model):
    schema_version: Literal["arci-change/9"]
    suite_id: SuiteId
    tasks: tuple[NonEmptyString, ...] = Field(min_length=1)
    alpha: Literal["1/20"]
    margin: str
    shares: tuple[Literal["1/4"], Literal["3/4"]]
    smallest_factors: tuple[Literal["3/10"], Literal["1/20"]]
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

    def floors(self) -> dict[str, int | None]:
        """The numbers the plan prints before any evaluated launch."""
        return dict(
            earliest_block_round=self._first(Verdict.BLOCK, (1, 0)),
            earliest_pass_round=self._first(Verdict.PASS, (0, 1)),
            never_differs_pass_round=self._first(Verdict.PASS, (1, 1)),
        )

    def _first(self, verdict: Verdict, pair: Pair) -> int | None:
        """The round end that gives the verdict if every pair is this one."""
        state = CaseHistoryState(self)
        for r in range(1, self.max_rounds + 1):
            if state.advance([pair] * len(self.tasks)).verdict is verdict:
                return r
        return None

    def check_plan(self) -> None:
        """Refuse a plan that cannot give PASS to a version that never differs."""
        if self._first(Verdict.PASS, (1, 1)) is None:
            raise SuitePlanError("budget cannot establish PASS for a candidate that never differs")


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
    if type(max_rounds) is not int or not FIRST_VERDICT <= max_rounds <= MAX_ROUNDS:
        raise ValueError(
            f"--max-rounds must be between {FIRST_VERDICT} and {MAX_ROUNDS} with this rule"
        )
    if isinstance(tasks, str) or not tasks:
        raise ValueError("tasks must be a non-empty list of task ids")
    try:
        return CaseHistoryRule(
            schema_version=RULE_SCHEMA,
            suite_id=suite_id,
            tasks=tuple(tasks),
            alpha="1/20",
            margin=margin,
            shares=("1/4", "3/4"),
            smallest_factors=("3/10", "1/20"),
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


class _Side:
    """What one side has seen, and its two accounts. An errored pair has the worst value for it."""

    def __init__(self, sign: Literal[1, -1], rule: CaseHistoryRule) -> None:
        margin, n = Fraction(rule.margin), len(rule.tasks)
        self.sign = sign
        self.margin = margin.numerator, margin.denominator
        self.max_rounds = rule.max_rounds
        self.worst = (1, 0) if sign == 1 else (0, 1)
        self.old = [0] * n  # passes of each case with the old version
        self.new = [0] * n
        self.changed = 0  # pairs with d != 0
        self.launches: list[tuple[int, int]] = []  # passes of each launch, old and new
        self.accounts = _UNIT, _UNIT  # A, the fast one with 1/4 of the money, and B, the goal one
        self.crossed = False

    def _total(self) -> int:
        """Four times the wealth, in units."""
        return self.accounts[0] + 3 * self.accounts[1]

    def _slopes(self, sums: Sequence[int]) -> tuple[int, int]:
        """The slopes of the two accounts for the next round, as multiples of 1/4096."""
        s, (a, b), n, t = self.sign, self.margin, len(sums), len(self.launches)
        # The variance v of a difference, as top / low.
        if t == 0:
            top, low = 1, 10
        elif t == 1:
            top, low = n + 10 * self.changed, 20 * n
        else:
            top = t * n + 10 * (t * self.changed - sum(x * x for x in sums))
            low = 10 * n * t * t
        # What is still missing to 40, in steps of a factor 2 ** (1 / 64), rounded up.
        missing = _NEEDED // max(self._total(), 4 * _UNIT // 10**100) ** 64
        steps = missing.bit_length()
        fast = _GRID * low // (20 * top)
        left = self.max_rounds - t
        goal = isqrt(_GRID**2 * 13 * steps * low // (600 * n * left * top))
        # The most that one case can lose for each unit of the slope, as most / unit.
        unit, total = b * n * (t + 2), sum(sums)
        most = (b - s * a) * n * (t + 2) + b * max(s * (n * x - total) for x in sums)
        return (
            min(fast, _GRID * 7 * unit // (10 * most)),
            min(goal, _GRID * 19 * unit // (20 * most)),
        )

    def advance(self, pairs: Sequence[Pair]) -> None:
        """Add one complete round."""
        s, (a, b), n, t = self.sign, self.margin, len(pairs), len(self.launches)
        seen = [self.worst if pair is None else pair for pair in pairs]
        sums = [new - old for old, new in zip(self.old, self.new, strict=True)]
        total, scale = sum(sums), n * (t + 2)
        groups = Counter(zip(sums, (new - old for old, new in seen), strict=True))
        # s (d + m - c) for each group, times b * scale
        gains = [
            (s * ((b * d + a) * scale - b * (n * x - total)), count)
            for (x, d), count in groups.items()
        ]
        whole = _GRID * b * scale
        fast, goal = (
            money * prod((whole + slope * gain) ** count for gain, count in gains) // whole**n
            for money, slope in zip(self.accounts, self._slopes(sums), strict=True)
        )
        self.accounts = fast, goal
        self.crossed |= self._total() >= 4 * THRESHOLD * _UNIT
        self.changed += sum(old != new for old, new in seen)
        for i, (old, new) in enumerate(seen):
            self.old[i] += old
            self.new[i] += new
        self.launches.append((sum(old for old, _ in seen), sum(new for _, new in seen)))

    def hold(self) -> Hold | None:
        """Why the verdict of this side has to wait although its wealth has reached 40."""
        if not self.crossed:
            return None
        (a, b), t = self.margin, len(self.launches)
        if t < FIRST_VERDICT:
            return "round"
        lead = self.sign * (b * (sum(self.new) - sum(self.old)) + a * len(self.old) * t)
        if lead <= 0:
            return "lead"
        apart = _spread([new - old for old, new in self.launches], t)
        if t < self.max_rounds - t:
            each = (_spread(launches, t) for launches in zip(*self.launches, strict=True))
            apart = max(apart, sum(each))
        alone = sum(k * (t - k) for k in (*self.old, *self.new))
        if 3 * apart > 4 * alone and lead**2 * (t - 3) < 10 * apart * b**2:
            return "spread"
        return None

    def wealth(self) -> Fraction:
        return Fraction(self._total(), 4 * _UNIT)


def _spread(values: Sequence[int], t: int) -> int:
    """t (t - 1) times the variance of the t values."""
    return t * sum(x * x for x in values) - sum(values) ** 2


def _wealth_text(value: Fraction) -> str:
    """Six digits, cut off. An account that lost everything is 0, which wealth_text refuses."""
    return wealth_text(value) if value else "0.00000e+00"


def readable_wealth(value: str) -> str:
    """The digits of a record as a reader expects them: 44.1900 and not 4.41900e+01."""
    return format(Decimal(value), "g")


_HOLDS: dict[Hold, str] = {
    "round": f"this rule gives no PASS or BLOCK before round {FIRST_VERDICT}.",
    "lead": "all rounds together do not show a loss {side} the margin of {margin}.",
    "spread": "whole launches went up and down together, more than we would expect if each task "
    "varied on its own. This can be chance. It can also mean that something touches many tasks at "
    "once, such as a service with good and bad minutes or a judge model that changes. The rule "
    "cannot tell the two apart, so it waits.",
}


class CaseHistoryLook(Model):
    """One complete round end. errored_pairs counts all rounds so far.

    A side has crossed when its wealth has reached 40 at this or an earlier round end. Its hold
    says why it still gets no verdict at this round end.
    """

    round: PositiveInt
    errored_pairs: NonNegativeInt
    pass_wealth: str
    pass_crossed: StrictBool
    pass_hold: Hold | None
    block_wealth: str
    block_crossed: StrictBool
    block_hold: Hold | None
    verdict: Verdict

    def reasons(self, rule: CaseHistoryRule) -> tuple[str, ...]:
        if self.verdict is Verdict.ERROR:
            return (
                f"At round {self.round}, {self.errored_pairs} errored pairs exceeded the "
                f"registered tolerance of {rule.max_errored_pairs}.",
            )
        if self.verdict is Verdict.BLOCK:
            return (f"Mean loss exceeds the registered margin {rule.margin}.",)
        if self.verdict is Verdict.PASS:
            return (f"Mean loss is below the registered margin {rule.margin}.",)
        holds: tuple[tuple[str, str, Hold | None], ...] = (
            ("BLOCK", "above", self.block_hold),
            ("PASS", "below", self.pass_hold),
        )
        held = tuple(
            f"No decision: the evidence for {name} has reached the needed strength (a wealth of "
            f"{THRESHOLD}, now or in an earlier round), but "
            + _HOLDS[hold].format(side=side, margin=rule.margin)
            for name, side, hold in holds
            if hold
        )
        return held or (
            "No decision: there is not enough evidence for PASS or for BLOCK "
            f"(neither wealth has reached {THRESHOLD}).",
        )


class CaseHistoryState:
    """The past of each case, both sides and the first decision, which stands."""

    def __init__(self, rule: CaseHistoryRule) -> None:
        self.rule = rule
        self.round = 0
        self.errors = 0
        self.sides: dict[Side, _Side] = {"pass": _Side(1, rule), "block": _Side(-1, rule)}
        self.verdict = Verdict.INCONCLUSIVE

    def advance(self, pairs: Sequence[Pair]) -> CaseHistoryLook:
        """Add one complete round: the old and the new result of each case, or None if errored.

        The pairs are in the order of rule.tasks. Once a round end gives ERROR, BLOCK or PASS,
        later looks repeat that verdict, so a caller may look past a decision.
        """
        if len(pairs) != len(self.rule.tasks):
            raise ValueError("a round must hold one pair for every task")
        if not all(pair is None or _is_graded(pair) for pair in pairs):
            raise ValueError("a pair must be two results of 0 or 1, or None")
        if self.round >= self.rule.max_rounds:
            raise ValueError("more rounds than max_rounds")
        self.round += 1
        self.errors += sum(pair is None for pair in pairs)
        for side in self.sides.values():
            side.advance(pairs)
        passed, blocked = self.sides["pass"], self.sides["block"]
        pass_hold, block_hold = passed.hold(), blocked.hold()
        if self.verdict is Verdict.INCONCLUSIVE:
            if self.errors > self.rule.max_errored_pairs:
                self.verdict = Verdict.ERROR
            elif blocked.crossed and not block_hold:
                self.verdict = Verdict.BLOCK
            elif passed.crossed and not pass_hold:
                self.verdict = Verdict.PASS
        return CaseHistoryLook(
            round=self.round,
            errored_pairs=self.errors,
            pass_wealth=_wealth_text(passed.wealth()),
            pass_crossed=passed.crossed,
            pass_hold=pass_hold,
            block_wealth=_wealth_text(blocked.wealth()),
            block_crossed=blocked.crossed,
            block_hold=block_hold,
            verdict=self.verdict,
        )

    def wealth(self, side: Side) -> Fraction:
        """The exact wealth of one side now."""
        return self.sides[side].wealth()


def _is_graded(pair: tuple[int, int]) -> bool:
    """Two whole numbers, each 0 or 1. True and 1.0 equal 1, but they are refused."""
    return pair in ((0, 0), (0, 1), (1, 0), (1, 1)) and [type(x) for x in pair] == [int, int]


class CaseHistoryDecision(Sealed):
    schema_version: Literal["arci-change-decision/9"] = DECISION_SCHEMA
    rule: CaseHistoryRule | None = None
    rule_sha256: Sha256 | None = None
    normalisation: Annotated[Literal[1], BeforeValidator(_whole)] = NORMALISATION
    inputs: tuple[OutcomeInput, ...] = ()
    round_digests: tuple[OutcomeRoundDigest, ...] = ()
    rounds_registered: NonNegativeInt
    rounds_supplied: NonNegativeInt = 0
    last_round_evaluated: NonNegativeInt = 0
    stopped_at_round: NonNegativeInt = 0
    history: tuple[CaseHistoryLook, ...] = ()
    tasks: tuple[OutcomeTaskCounts, ...] = ()
    verdict: Verdict
    exit_code: Annotated[StrictInt, Field(ge=0, le=3)]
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
        raw = loads_json(read(path).decode("utf-8-sig"))
        prev = CaseHistoryDecision.model_validate(raw)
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
            "Within a round, the result of one task must not depend on the results of the other "
            "tasks, given the earlier rounds. The old and the new result of one task may depend on "
            "each other.",
            "The mean loss must be on the same side of the margin in every round, whichever "
            "version runs first. Single tasks may change.",
            "Under these conditions, a wrong PASS has probability at most 2.5%, and a wrong BLOCK "
            "has probability at most 2.5%.",
            "Warning: this limit needs independent tasks. If whole launches have good and bad "
            "moments of their own, such as a service with bad minutes, many tasks of one launch "
            "go right or wrong together. The rule looks for such swings and then waits with its "
            "verdict. That helps, but it is no guarantee: in simulations where every launch had a "
            "new good or bad moment, a wrong PASS and a wrong BLOCK each came out in up to 4% of "
            "the campaigns. The rule cannot see a cause that was the same in every round so far, "
            "such as a judge model that by chance used the same one of two scales each time.",
            "Not covered: a bad time that lasts for several rounds, a slow drift, and a few bad "
            "launches that hit one version again and again. Then wrong verdicts can be much more "
            "frequent than 2.5%. A service that is down only while the new version runs looks like "
            "a loss. If it is down for the old version or for both, it hides a loss. Then a wrong "
            "PASS can be much more frequent too, and waiting may not stop it. Record the results "
            "of such a time as errors.",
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
        f"no PASS or BLOCK before round {rule.first_verdict_round}; "
        f"{n} task{'' if n == 1 else 's'}; {k} planned rounds."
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
        # If a side has enough evidence and waits, the reason below says why.
        why = "" if look.pass_hold or look.block_hold else ": there is not enough evidence yet"
        return (
            f"INCONCLUSIVE: after {look.round} rounds the runs do not decide either way. "
            f"That is an answer, not a failure{why}."
        )
    return "ERROR: the campaign could not be completed, so there is no verdict."


def errored_flags(history: Sequence[CaseHistoryLook]) -> list[str]:
    """The rounds with unusually many errored pairs, picked as for the other rules."""
    so_far = [0, *(look.errored_pairs for look in history)]
    alone = [after - before for before, after in pairwise(so_far)]
    return [
        f"Round {look.round} had {errored} errored pairs, more than three times the campaign "
        "median. Lost results alone do not break the 2.5% limit on wrong verdicts, because each "
        "one counts as the worst result for both verdicts. But look for the cause: if it also "
        "changed the graded results of many tasks at once, the limit does not hold."
        for look, errored in zip(history, alone, strict=True)
        if errored > 3 * median(alone)
    ]


def omitted_pairs(tasks: Sequence[OutcomeTaskCounts], rounds: int, verdict: str) -> list[str]:
    """Says how many errored pairs the per-task warning (record 0038) leaves out, if any.

    It counts only graded pairs. Printed where the warning is, never sealed.
    """
    if verdict == "ERROR" or not rounds or not tasks:
        return []
    counts = [(t.task_id, t.counts.minus, t.counts.plus) for t in tasks]
    listed = {task for task, _, _ in warning(counts, rounds).flagged}
    errored = sum(t.counts.errored for t in tasks if t.task_id in listed)
    if not errored:
        return []
    return [
        "The list of tasks that got worse on their own leaves out errored pairs. The tasks in it "
        f"had {errored}. If wins get lost more often than losses, a task can be in the list "
        "without being worse."
    ]


def past_crossing(verdict: str, history: Sequence[tuple[str, bool, str, bool]]) -> list[str]:
    """When the side of this verdict reached 40, if its wealth is below that again.

    history has the PASS wealth of each round, whether it had crossed, and the same for BLOCK.
    """
    if verdict not in ("PASS", "BLOCK"):
        return []
    side = 0 if verdict == "PASS" else 2
    crossed = [r for r, look in enumerate(history, 1) if look[side + 1]]
    if not crossed or Decimal(str(history[-1][side])) >= THRESHOLD:
        return []
    return [
        f"The {verdict} wealth first reached {THRESHOLD} in round {crossed[0]}. That still counts "
        "when the wealth falls later."
    ]


def _other_side(look: CaseHistoryLook) -> list[str]:
    """Why the other side has no verdict although it has reached 40 too.

    The two leads add up to 0 or less, so next to a PASS or BLOCK the other side has no lead.
    """
    if look.verdict is Verdict.PASS and look.block_crossed:
        name, side = "BLOCK", "above"
    elif look.verdict is Verdict.BLOCK and look.pass_crossed:
        name, side = "PASS", "below"
    else:
        return []
    return [
        f"The {name} wealth has reached {THRESHOLD} too, now or in an earlier round. But all "
        f"rounds together do not show a loss {side} the margin, so there is no {name}."
    ]


def task_table(decision: CaseHistoryDecision) -> list[str]:
    """All tasks with their counts as Markdown, with the columns of the standard report."""
    columns = (
        *("Task", "Pairs", "Baseline successes", "Candidate successes"),
        *("Minus", "Zero", "Plus", "Errored"),
    )
    return [
        "",
        f"Task counts through round {decision.last_round_evaluated}",
        "",
        f"| {' | '.join(columns)} |",
        f"| {' | '.join(['---'] * len(columns))} |",
        *(
            f"| {markdown_label(t.task_id)} | {t.pairs} | {t.baseline_successes} | "
            f"{t.candidate_successes} | {t.counts.minus} | {t.counts.zero} | {t.counts.plus} | "
            f"{t.counts.errored} |"
            for t in decision.tasks
        ),
        "",
    ]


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
            f"PASS wealth {readable_wealth(last.pass_wealth)}, "
            f"BLOCK wealth {readable_wealth(last.block_wealth)}. "
            "Each wealth measures the evidence for one verdict. It starts at 1, and a verdict "
            f"needs {THRESHOLD}."
        )
        looks = [
            (look.pass_wealth, look.pass_crossed, look.block_wealth, look.block_crossed)
            for look in decision.history
        ]
        lines.extend(past_crossing(decision.verdict, looks))
        lines.extend(_other_side(last))
        lines.extend(errored_flags(decision.history))
        lines.extend(omitted_pairs(decision.tasks, last.round, decision.verdict))
    return "\n".join(lines)


def render_replay(decision: CaseHistoryDecision, *, markdown: bool = False) -> str:
    result = render_case_history(decision, markdown=markdown)
    if decision.rule is None:
        return result
    label = markdown_label if markdown else escape_terminal
    worse = task_warning(decision.tasks, decision.last_round_evaluated, decision.verdict, label)
    table = task_table(decision) if markdown and decision.tasks else []
    return "\n".join([result, *worse, *table, assumptions()])
