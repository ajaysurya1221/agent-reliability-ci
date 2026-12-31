"""Change rule that runs single cases drawn at random (record 0054).

docs/STATISTICS_RANDOM_CASES.md defines the rule. This module holds the rule file, the course of a
campaign, the sealed decision and its text. case_accounts.py draws the cases and pays the bets, and
case_bets.py proposes them. The texts say "task", like those of the other rules.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from functools import cached_property
from math import ceil
from random import Random
from typing import Annotated, Any, Literal, NamedTuple

from pydantic import (
    BeforeValidator,
    Field,
    StrictInt,
    ValidationError,
    field_validator,
    model_validator,
)

from arci.case_accounts import TARGET, UNIT, Accounts, Draws, Pair
from arci.case_bets import Strategy
from arci.case_numbers import exact_floats
from arci.hashing import hash_record
from arci.importers import OutcomeError
from arci.outcome_schema import (
    NonEmptyString,
    NonNegativeInt,
    OutcomeRule,
    OutcomeTaskCounts,
    PositiveInt,
)
from arci.schema import EXIT_CODES, Model, Sealed, Sha256, Verdict
from arci.suite_schema import SuiteCounts, SuiteId, parse_rational
from arci.suite_stats import SuitePlanError, wealth_text

NAME = "random-cases"  # the value of --rule
RULE_SCHEMA = "arci-change/11"
DECISION_SCHEMA = "arci-change-decision/11"
MAX_TASKS = 5_000
MAX_PAIRS = 20_000
MOST_AT_ONCE = 64
_LOST_IN_A_ROW = 3  # so many pairs without a usable result stop the campaign
_OUTAGE = 20  # the campaign stops when the suspicion of an outage reaches 2 ** 20
_PATIENCE = 16  # above this suspicion a PASS waits
_MEMORY = 10  # so many old results of a task count for the suspicion
_LEAST = 8  # it never takes a failure with both versions to be rarer than 1 in 8
_ONE = 1 << 32
_FORECASTS = 12  # campaigns that the plan plays to say how long this one may take
_FORECAST_PAIRS = 12_000  # with more pairs than this in all it would take too long
_CHECK_DIGEST = "0" * 64  # the plan check draws from this, never from the seed of the rule


# --- rule ----------------------------------------------------------------------


class InvalidRandomCasesRule(OutcomeError):
    """Rule parsing failed after the file declared the random-cases schema."""


def invalid_rule_text(reason: str) -> str:
    """The refusal of a rule file that declared this schema, naming that schema."""
    return f"the rule file is not a valid {RULE_SCHEMA} rule: {reason}"


def _first_error(exc: ValidationError) -> str:
    """The first validation error, with the field it belongs to when there is one."""
    error = exc.errors()[0]
    where = ".".join(str(part) for part in error["loc"])
    reason = error["msg"].removeprefix("Value error, ")
    return f"{where}: {reason}" if where else reason


def _seed(value: object) -> object:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("must be 64 lower-case hex digits, as text")
    return value


def usual_pairs(margin: str) -> int:
    """The default of --max-pairs. A smaller margin needs more pairs, more tasks hardly do."""
    return min(MAX_PAIRS, max(500, ceil(100 / parse_rational(margin))))


def _errored_limit(max_pairs: int) -> int:
    """1% of the pairs, rounded up, as for the other rules."""
    return (max_pairs + 99) // 100


class Forecast(NamedTuple):
    """The ends of some made-up campaigns in which nothing changed."""

    low: int  # pairs. One campaign was shorter than low, and one longer than high
    high: int
    passed: int  # so many of them ended in PASS
    played: int

    @property
    def usually_passes(self) -> bool:
        return self.passed >= self.played - 1


class RandomCasesRule(Model):
    schema_version: Literal["arci-change/11"]
    suite_id: SuiteId
    tasks: tuple[NonEmptyString, ...] = Field(min_length=1)
    alpha: Literal["1/20"]
    margin: str
    draw_seed: Annotated[str, BeforeValidator(_seed)]
    max_pairs: Annotated[PositiveInt, Field(le=MAX_PAIRS)]
    pairs_at_once: Annotated[PositiveInt, Field(le=MOST_AT_ONCE)]
    max_errored_pairs: NonNegativeInt
    old_passes: tuple[NonNegativeInt, ...]  # earlier results of the old version, for each task
    old_runs: tuple[NonNegativeInt, ...]
    cluster: Literal["none"]
    fixed_before_runs: Literal[True]

    @field_validator("fixed_before_runs", mode="before")
    @classmethod
    def _fixed(cls, value: object) -> object:
        if value is not True:
            raise ValueError("this rule requires fixed_before_runs: true")
        return value

    @model_validator(mode="after")
    def _plan(self) -> RandomCasesRule:
        n = len(self.tasks)
        if n > MAX_TASKS:
            raise ValueError(f"this rule takes at most {MAX_TASKS} tasks, and there are {n}")
        if list(self.tasks) != sorted(set(self.tasks)):  # the results follow this order
            raise ValueError("tasks must be sorted, and each one may stand there once")
        try:
            # The standard rule checks the margin.
            OutcomeRule(
                schema_version="arci-outcomes/1",
                suite_id=self.suite_id,
                tasks=self.tasks,
                margin=self.margin,
                max_rounds=1,
                max_errored_pairs=0,
                fixed_before_runs=True,
            )
        except ValidationError as exc:
            raise ValueError(_first_error(exc)) from None
        if not len(self.old_passes) == len(self.old_runs) == n:
            raise ValueError("old_passes and old_runs need one number for each task")
        if any(a > b for a, b in zip(self.old_passes, self.old_runs, strict=True)):
            raise ValueError("a task cannot have more old passes than old runs")
        if not any(self.old_passes):
            raise ValueError("no task has a pass in old_passes")
        expected = _errored_limit(self.max_pairs)
        if self.max_errored_pairs != expected:
            raise ValueError(f"max_errored_pairs must be {expected} for {self.max_pairs} pairs")
        return self

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> RandomCasesRule:
        """Validate a loaded rule file. Every refusal is an InvalidRandomCasesRule."""
        try:
            unknown = sorted(str(name) for name in set(raw) - set(cls.model_fields))
            if unknown:
                raise ValueError(f"unknown rule fields: {', '.join(unknown)}")
            for name, value in raw.items():
                if value is None:
                    raise ValueError(f"{name} must not be null")
            return cls.model_validate(dict(raw))
        except ValidationError as exc:
            raise InvalidRandomCasesRule(_first_error(exc)) from None
        except ValueError as exc:
            raise InvalidRandomCasesRule(str(exc)) from None

    def rule_fields(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)

    def digest(self) -> str:
        """The rule digest, computed as for the other rules (rule.sha256)."""
        return hash_record(self.rule_fields())

    def example(self, result: Callable[[int], tuple[int, int]]) -> tuple[Verdict, int]:
        """The end of a campaign in which each task always has this pair of results.

        It never uses draw_seed. Otherwise, whoever draws again after they have seen the plan picks
        the draws, and the limit of the rule needs draws that nobody picked.
        """
        state = CaseCampaign(self, digest=_CHECK_DIGEST, outages=False)
        while drawn := state.draw():
            state.settle([result(d.case) for d in drawn])
        return state.verdict, state.pairs

    def forecast(self) -> Forecast | None:
        """How many pairs a PASS usually takes if nothing changed.

        It plays some campaigns in which each task passes as often as its old results suggest. The
        seed is fixed, so the numbers say nothing about the draws of this rule.
        """
        if _FORECASTS * self.never_differs[1] > _FORECAST_PAIRS:
            return None
        chance = Random(1)
        ends: list[int] = []
        passed = 0
        left = _FORECAST_PAIRS
        while len(ends) < _FORECASTS:
            state = CaseCampaign(self, digest=f"{len(ends) + 1:064x}", outages=False)
            strategy = Strategy(parse_rational(self.margin), self.old_results)
            laws = [strategy.likely_law(case, chance.random()) for case in range(len(self.tasks))]
            while drawn := state.draw():
                found = [chance.choices(range(4), laws[d.case])[0] for d in drawn]
                state.settle([(x >> 1, x & 1) for x in found])
                if state.pairs > left:
                    return None
            ends.append(state.pairs)
            passed += state.verdict is Verdict.PASS
            left -= state.pairs
        ends.sort()
        return Forecast(ends[1], ends[-2], passed, len(ends))

    @property
    def old_results(self) -> list[tuple[int, int]]:
        """The passes and the runs of the old version, for each task."""
        return list(zip(self.old_passes, self.old_runs, strict=True))

    def usual(self, case: int) -> int:
        """The result that the old version had most often."""
        return int(2 * self.old_passes[case] >= self.old_runs[case])

    @cached_property  # it takes seconds for a small margin, and three places ask for it
    def never_differs(self) -> tuple[Verdict, int]:
        """The end of a campaign in which every task always has its usual result."""
        return self.example(lambda case: (self.usual(case), self.usual(case)))

    def check_plan(self) -> None:
        """Refuse a plan that cannot give PASS to a version that never differs."""
        if not exact_floats():
            raise ValueError("this computer does not round floats as IEEE 754 says")
        verdict, _ = self.never_differs
        if verdict is not Verdict.PASS:
            raise SuitePlanError("budget cannot establish PASS for a candidate that never differs")


def build_rule(
    suite_id: str,
    old: Mapping[str, tuple[int, int]],
    *,
    margin: str,
    max_pairs: int | None = None,
    pairs_at_once: int = 1,
    draw_seed: str | None = None,
) -> RandomCasesRule:
    """The rule for these tasks. `old` has the passes and the runs of the old version for each.

    Without draw_seed it draws a new one, so each campaign has its own draws. The plan check is
    separate (check_plan). Raises ValueError.
    """
    if not old:
        raise ValueError("there are no tasks")
    tasks = sorted(old)
    pairs = usual_pairs(margin) if max_pairs is None else max_pairs
    try:
        return RandomCasesRule(
            schema_version=RULE_SCHEMA,
            suite_id=suite_id,
            tasks=tuple(tasks),
            alpha="1/20",
            margin=margin,
            draw_seed=secrets.token_hex(32) if draw_seed is None else draw_seed,
            max_pairs=pairs,
            pairs_at_once=pairs_at_once,
            max_errored_pairs=_errored_limit(pairs),
            old_passes=tuple(old[task][0] for task in tasks),
            old_runs=tuple(old[task][1] for task in tasks),
            cluster="none",
            fixed_before_runs=True,
        )
    except ValidationError as exc:
        raise ValueError(_first_error(exc)) from None


# --- the course of a campaign -----------------------------------------------------


class Drawn(NamedTuple):
    """One pair to run: one task, once with each version."""

    pair: int  # counted from 1
    case: int  # the place of the task in the rule
    old_first: bool


class _Outage:
    """Looks for a stretch of pairs in which almost nothing passes with either version.

    If a service is down, both versions fail, and that looks like two versions that never differ. So
    such a campaign must not end in PASS. The suspicion starts at 1. A pair in which both versions
    failed multiplies it by 1/4 + 3/(4q), where q is about the chance of that from the earlier
    results of the task and of the whole suite. Any pass divides it by 4, but never below 1. If q is
    not below the real chance, the suspicion reaches 2^20 by mistake in at most T in 2^20 campaigns
    of T pairs.

    This looks at results alone and can only take a verdict away, so the error limits stay.
    """

    def __init__(self, rule: RandomCasesRule) -> None:
        self._failed: list[int] = []
        self._runs: list[int] = []
        for passes, runs in rule.old_results:
            if runs > _MEMORY:  # many old passes must not make two failures an outage
                passes, runs = (2 * _MEMORY * passes + runs) // (2 * runs), _MEMORY
            self._failed.append(runs - passes)
            self._runs.append(runs)
        # The rate of the whole suite. It stays as it was while there is a suspicion.
        self._all = self._usual = (sum(self._failed) + 1, sum(self._runs) + 2)
        self.suspicion = _ONE
        self.failed, self.stretch = 0, 0  # pairs since the suspicion began

    @property
    def waiting(self) -> bool:
        """Whether a PASS has to wait."""
        return self.suspicion > _PATIENCE * _ONE

    @property
    def sure(self) -> bool:
        return self.suspicion >= _ONE << _OUTAGE

    def add(self, case: int, pair: Pair) -> None:
        if pair is None or self.sure:
            return
        failed, runs = self._failed[case], self._runs[case]
        if self.suspicion == _ONE:
            self._usual = self._all
            self.failed, self.stretch = 0, 0
        self.stretch += 1
        if any(pair):
            self.suspicion = max(_ONE, self.suspicion // 4)
        else:
            self.failed += 1
            g, h = self._usual
            chance = (failed * h + g) * (failed * h + g + h)
            of = h * h * (runs + 1) * (runs + 2)
            if _LEAST * chance < of:
                chance, of = 1, _LEAST
            self.suspicion = self.suspicion * (chance + 3 * of) // (4 * chance)
        new = 2 - sum(pair)
        self._failed[case] += new
        self._runs[case] += 2
        self._all = (self._all[0] + new, self._all[1] + 2)


class CaseCampaign:
    """Draws the pairs of a campaign and decides after each group of them.

    A verdict stands: nothing is drawn after it.
    """

    def __init__(
        self, rule: RandomCasesRule, *, digest: str | None = None, outages: bool = True
    ) -> None:
        margin = parse_rational(rule.margin)
        self.rule = rule
        self._draws = Draws(rule.digest() if digest is None else digest)
        self._strategy = Strategy(margin, rule.old_results)
        self.accounts = Accounts(len(rule.tasks), margin, self._strategy.plans)
        self._outage = _Outage(rule) if outages else None
        self.pairs = 0
        self.errored = 0
        self.verdict = Verdict.INCONCLUSIVE
        self._next_offer = 0
        self.group = 0
        self._lost_in_a_row = 0
        self._open: tuple[Drawn, ...] = ()
        self._loss = 0
        self._counts = [[0] * 6 for _ in rule.tasks]

    def draw(self) -> tuple[Drawn, ...]:
        """The next group of pairs, or nothing if the campaign is over.

        The first group is one pair. So a wrong command shows before many of them have started.
        """
        if self._open:
            raise RuntimeError("the last group has no results yet")
        size = min(self.rule.pairs_at_once if self.pairs else 1, self.rule.max_pairs - self.pairs)
        if self.verdict is not Verdict.INCONCLUSIVE or not size:
            return ()
        if self.pairs >= self._next_offer:
            self.accounts.offer(self._strategy.propose())
            self._next_offer = self.pairs + (3 if self.pairs < 21 else 8)
        self._open = tuple(
            Drawn(
                t,
                self.accounts.pick(self._draws.point(t, self.accounts.chances)),
                self._draws.old_first(t),
            )
            for t in range(self.pairs + 1, self.pairs + size + 1)
        )
        self.group += 1
        return self._open

    def settle(self, results: Sequence[Pair]) -> Verdict:
        """Pay for the whole group: the old and the new result of each pair, or None if lost."""
        if not self._open:
            raise ValueError("no pair was drawn")
        self.accounts.pay(results)
        for (_, case, _), pair in zip(self._open, results, strict=True):
            self._strategy.observe(case, pair)
            self._count(case, pair)
            if self._outage:
                self._outage.add(case, pair)
        self.pairs += len(results)
        self._open = ()
        # The order is part of the rule.
        if self._broken or self.outage or self.errored > self.rule.max_errored_pairs:
            self.verdict = Verdict.ERROR
        elif self.accounts.blocking.reached:
            self.verdict = Verdict.BLOCK
        elif self.accounts.passing.reached and not self.waiting:
            self.verdict = Verdict.PASS
        return self.verdict

    @property
    def outage(self) -> bool:
        """Both versions failed so often in a row that a service is probably down."""
        return self._outage is not None and self._outage.sure

    @property
    def waiting(self) -> bool:
        """An outage is possible. Then a PASS waits for more pairs."""
        return self._outage is not None and self._outage.waiting

    @property
    def _broken(self) -> bool:
        """The first pair was lost, or several in a row. Then the command is probably wrong."""
        return self.pairs == self.errored == 1 or self._lost_in_a_row >= _LOST_IN_A_ROW

    def _count(self, case: int, pair: Pair) -> None:
        row = self._counts[case]
        row[0] += 1
        if pair is None:
            self.errored += 1
            self._lost_in_a_row += 1
            row[5] += 1
            return
        if self._lost_in_a_row < _LOST_IN_A_ROW:
            self._lost_in_a_row = 0
        old, new = pair
        row[1] += old
        row[2] += new
        if old != new:
            row[3 if old else 4] += 1
            # A task that is drawn often would count too much, so its chance is divided out.
            self._loss += int((old - new) * UNIT / (len(self._counts) * self.accounts.chance(case)))

    @property
    def loss(self) -> Fraction | None:
        """An estimate of the average loss over all tasks, or None without a graded pair."""
        graded = self.pairs - self.errored
        if not graded:
            return None
        # A loss of more than all tasks cannot be, but the estimate can overshoot.
        return max(Fraction(-1), min(Fraction(1), Fraction(self._loss, UNIT * graded)))

    @property
    def counts(self) -> tuple[OutcomeTaskCounts, ...]:
        """The results of each task that was drawn at least once."""
        return tuple(
            OutcomeTaskCounts(
                task_id=task,
                pairs=pairs,
                baseline_successes=old,
                candidate_successes=new,
                counts=SuiteCounts(
                    minus=lost, zero=pairs - lost - won - errored, plus=won, errored=errored
                ),
            )
            for task, (pairs, old, new, lost, won, errored) in zip(
                self.rule.tasks, self._counts, strict=True
            )
            if pairs
        )

    def reasons(self) -> tuple[str, ...]:
        rule = self.rule
        if self._outage and self._outage.sure:
            return (
                f"{self._outage.failed} of the last {self._outage.stretch} pairs failed with both "
                "versions, also tasks that had passed before. A service that both versions use may "
                "be down, or both versions really fail these tasks. An outage would look like two "
                "versions that never differ, so the campaign stopped.",
            )
        if self._broken:
            which = "The first pair" if self.pairs == 1 else f"{_LOST_IN_A_ROW} pairs in a row"
            return (f"{which} gave no usable result, so the campaign stopped.",)
        if self.verdict is Verdict.ERROR:
            return (
                f"{self.errored} errored pairs exceeded the registered tolerance of "
                f"{rule.max_errored_pairs}.",
            )
        if self.verdict is Verdict.BLOCK:
            return (f"Mean loss exceeds the registered margin {rule.margin}.",)
        if self.verdict is Verdict.PASS:
            return (f"Mean loss is below the registered margin {rule.margin}.",)
        if self.accounts.passing.reached:
            return (
                f"No decision: the PASS wealth has reached {TARGET}, but too many of the last "
                "pairs failed with both versions. A service may be down, so this is no PASS.",
            )
        return (
            "No decision: there is not enough evidence for PASS or for BLOCK "
            f"(neither wealth has reached {TARGET}).",
        )

    def decision(self, pairs_sha256: str) -> RandomCasesDecision:
        """The sealed result. pairs_sha256 is the digest of the log of all pairs."""
        return RandomCasesDecision.create(
            rule_sha256=self.rule.digest(),
            pairs_sha256=pairs_sha256,
            pairs=self.pairs,
            errored_pairs=self.errored,
            pass_wealth=_wealth(self.accounts.passing.wealth),
            block_wealth=_wealth(self.accounts.blocking.wealth),
            tasks=self.counts,
            verdict=self.verdict,
            exit_code=EXIT_CODES[self.verdict],
            reasons=self.reasons(),
        )


def _wealth(value: Fraction) -> str:
    """Six digits, cut off. A balance that lost everything is 0, which wealth_text refuses."""
    return wealth_text(value) if value else "0.00000e+00"


class RandomCasesDecision(Sealed):
    schema_version: Literal["arci-change-decision/11"] = DECISION_SCHEMA
    rule_sha256: Sha256
    pairs_sha256: Sha256
    pairs: NonNegativeInt
    errored_pairs: NonNegativeInt
    pass_wealth: str
    block_wealth: str
    tasks: tuple[OutcomeTaskCounts, ...]
    verdict: Verdict
    exit_code: Annotated[StrictInt, Field(ge=0, le=3)]
    reasons: tuple[str, ...]
