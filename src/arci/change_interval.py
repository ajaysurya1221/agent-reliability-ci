"""Change rule v3 (records 0030 and 0033): an interval for the mean loss, two margins.

One stake a/64, fixed by the number of tasks and the planned rounds, drives two wealths at
every margin j/200. Exact integers decide every crossing. Truncated bounds only save work:
when they do not separate, the full integers are compared, so the answer never depends on
the precision of the bounds.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from math import isqrt
from pathlib import Path
from typing import Annotated, Any, Literal, cast

from pydantic import Field, StrictInt, ValidationError, field_validator, model_validator

from arci.change_rounds import rounds_differ_flags
from arci.change_rule import (
    ChangeLook,
    errored_round_flags,
    markdown_label,
    rate,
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
    OutcomeTaskCounts,
    PositiveInt,
)
from arci.schema import EXIT_CODES, Model, Sealed, Sha256, Verdict
from arci.suite_schema import SuiteId
from arci.suite_stats import SuitePlanError, default_max_errored_pairs

Side = Literal["block", "pass"]

GRID = 200
THRESHOLD = 40
NO_LOWER = -GRID
NO_UPPER = GRID
UNIT = 64  # the stake is a / 64
MAX_STAKE = 32  # no stake above 1/2
HORIZON = 37  # stands for 2 ln 40 / v with a guessed share v = 1/5 of disagreeing pairs
MAX_PAIRS = 100_000
RULE_SCHEMA = "arci-change/3"
DECISION_SCHEMA = "arci-change-decision/3"
DEFAULT_BLOCK_ABOVE = "1/50"
DEFAULT_PASS_BELOW = "1/20"
MARGIN_ORDER = "--block-above must be below --pass-below"

# Precision, in bits, of the truncated bounds tried before a full-integer comparison.
# It never changes an answer. Tests set it low to force the full comparison.
_BOUND_BITS = 128


def stake_unit(tasks: int, max_rounds: int) -> int:
    """The stake a in 64ths: the largest a in 1..32 with a^2 * N * K <= 37 * 4096, or 1."""
    if type(tasks) is not int or type(max_rounds) is not int or tasks < 1 or max_rounds < 1:
        raise ValueError("tasks and max_rounds must be positive integers")
    return max(1, min(MAX_STAKE, isqrt(HORIZON * UNIT * UNIT // (tasks * max_rounds))))


def _numerators(side: Side, j: int, a: int) -> tuple[int, int, int, int]:
    """(s, numerator for d=-1, for d=0, for d=+1) of the factors of one side at margin j/200."""
    if side == "block":
        s = UNIT * (GRID + j)
        return s, s + a * (GRID - j), s - a * j, s - a * (GRID + j)
    s = UNIT * (GRID - j)
    return s, s - a * (GRID - j), s + a * j, s + a * (GRID + j)


def _power_bounds(base: int, exponent: int, bits: int) -> tuple[int, int, int, int]:
    """Integers with lo * 2**lo_shift <= base**exponent <= hi * 2**hi_shift, base >= 1.

    Square and multiply. After each product the lower bound keeps its top bits rounded
    toward zero and the upper bound keeps them rounded away from zero.
    """
    lo, lo_shift, hi, hi_shift = 1, 0, 1, 0
    for bit in bin(exponent)[2:]:
        lo *= lo
        lo_shift *= 2
        hi *= hi
        hi_shift *= 2
        if bit == "1":
            lo *= base
            hi *= base
        cut = lo.bit_length() - bits
        if cut > 0:
            lo >>= cut
            lo_shift += cut
        cut = hi.bit_length() - bits
        if cut > 0:
            hi = -(-hi >> cut)
            hi_shift += cut
    return lo, lo_shift, hi, hi_shift


def _at_least(x: int, x_shift: int, y: int, y_shift: int) -> bool:
    """Exactly x * 2**x_shift >= y * 2**y_shift, for positive x and y."""
    x_top, y_top = x.bit_length() + x_shift, y.bit_length() + y_shift
    if x_top != y_top:
        return x_top > y_top
    if x_shift >= y_shift:
        return x << (x_shift - y_shift) >= y
    return x >= y << (y_shift - x_shift)


def _check_side(side: str) -> None:
    if side not in ("block", "pass"):
        raise ValueError("side must be 'block' or 'pass'")


def _check_counts(*counts: int) -> None:
    if any(type(c) is not int or c < 0 for c in counts):
        raise ValueError("counts must be non-negative integers")


def _check_margin(j: int) -> None:
    if type(j) is not int or not -GRID < j < GRID:
        raise ValueError("margin outside the grid")


def _check_stake(a: int) -> None:
    if type(a) is not int or not 1 <= a <= MAX_STAKE:
        raise ValueError("stake must be between 1 and 32 64ths")


def crossed(side: Side, j: int, a: int, losses: int, ties: int, gains: int) -> bool:
    """Has the wealth of one side at margin j/200 reached 40? Exact.

    side "block": factors 1 - q (d + m) / (1 + m). side "pass": 1 + q (d + m) / (1 - m),
    with q = a/64 and m = j/200. losses counts pairs with d = -1, gains pairs with d = +1.
    """
    _check_side(side)
    _check_margin(j)
    _check_stake(a)
    _check_counts(losses, ties, gains)
    s, lose, same, win = _numerators(side, j, a)
    pairs = losses + ties + gains
    bits = max(1, _BOUND_BITS)
    p_lo, p_lo_shift, p_hi, p_hi_shift = 1, 0, 1, 0
    for base, count in ((lose, losses), (same, ties), (win, gains)):
        lo, lo_shift, hi, hi_shift = _power_bounds(base, count, bits)
        p_lo *= lo
        p_lo_shift += lo_shift
        p_hi *= hi
        p_hi_shift += hi_shift
    q_lo, q_lo_shift, q_hi, q_hi_shift = _power_bounds(s, pairs, bits)
    if _at_least(p_lo, p_lo_shift, THRESHOLD * q_hi, q_hi_shift):
        return True
    if not _at_least(p_hi, p_hi_shift, THRESHOLD * q_lo, q_lo_shift):
        return False
    return lose**losses * same**ties * win**gains >= THRESHOLD * s**pairs


def limits(a: int, losses: int, ties: int, gains: int, errored: int = 0) -> tuple[int, int]:
    """(lo_now, hi_now) on the margin grid for the pairs so far.

    lo_now is the largest j whose BLOCK-side wealth is at least 40, hi_now the smallest j
    whose PASS-side wealth is. An errored pair counts as d = +1 on the BLOCK side and as
    d = -1 on the PASS side. NO_LOWER or NO_UPPER when no margin crosses. Each wealth is
    monotone in j, so two bisections find the limits.
    """
    _check_stake(a)
    _check_counts(losses, ties, gains, errored)
    low, high = NO_LOWER, GRID - 1
    while low < high:
        mid = (low + high + 1) // 2
        if crossed("block", mid, a, losses, ties, gains + errored):
            low = mid
        else:
            high = mid - 1
    lo_now = low
    low, high = -GRID + 1, NO_UPPER
    while low < high:
        mid = (low + high) // 2
        if crossed("pass", mid, a, losses + errored, ties, gains):
            high = mid
        else:
            low = mid + 1
    return lo_now, low


# --- plan check ----------------------------------------------------------------


def _first(reaches: Callable[[int], bool], low: int, high: int) -> int | None:
    """The smallest r in low..high with reaches(r), for a monotone reaches."""
    if low > high or not reaches(high):
        return None
    while low < high:
        mid = (low + high) // 2
        if reaches(mid):
            high = mid
        else:
            low = mid + 1
    return low


def earliest_block_round(tasks: int, max_rounds: int, block_above_j: int) -> int | None:
    """The first round end with BLOCK when every pair is a loss, if within max_rounds."""
    a = stake_unit(tasks, max_rounds)
    _check_margin(block_above_j)
    return _first(lambda r: crossed("block", block_above_j, a, tasks * r, 0, 0), 1, max_rounds)


def earliest_pass_round(tasks: int, max_rounds: int, pass_below_j: int) -> int | None:
    """The first round end with PASS when every pair is a gain, if within max_rounds."""
    a = stake_unit(tasks, max_rounds)
    _check_margin(pass_below_j)
    return _first(lambda r: crossed("pass", pass_below_j, a, 0, 0, tasks * r), 1, max_rounds)


def all_ties_pass_round(tasks: int, max_rounds: int, pass_below_j: int) -> int | None:
    """The first round end with PASS when every pair ties, or None if max_rounds is too few."""
    a = stake_unit(tasks, max_rounds)
    _check_margin(pass_below_j)
    return _first(lambda r: crossed("pass", pass_below_j, a, 0, tasks * r, 0), 1, max_rounds)


def errored_headroom(tasks: int, max_rounds: int, pass_below_j: int) -> int | None:
    """The most errored pairs, all other pairs tied, with PASS still reached at round K.

    None when PASS is not reached even without an errored pair.
    """
    a = stake_unit(tasks, max_rounds)
    _check_margin(pass_below_j)
    pairs = tasks * max_rounds
    fails = _first(
        lambda e: not crossed("pass", pass_below_j, a, e, pairs - e, 0), 0, pairs
    )  # an errored pair lowers the wealth, so failing is monotone in their number
    if fails is None:
        return pairs
    return fails - 1 if fails else None


def smallest_rounds(tasks: int, pass_below_j: int, start: int = 1) -> int | None:
    """The smallest K >= start, with tasks * K <= 100000, whose all-ties plan reaches PASS.

    The stake falls as K grows. While it stays the same, more pairs only help, so each run
    of K with one stake is searched by bisection. Across a fall of the stake the check is
    not monotone: a K larger than the one returned can fail again, until the pairs make up
    for the lower stake. This happens only at pass margins below the default.
    """
    if type(tasks) is not int or tasks < 1:
        raise ValueError("tasks must be a positive integer")
    if type(start) is not int or start < 1:
        raise ValueError("start must be a positive integer")
    _check_margin(pass_below_j)
    cap = MAX_PAIRS // tasks
    while start <= cap:
        a = stake_unit(tasks, start)
        after = _first(lambda k, a=a: stake_unit(tasks, k) < a, start, cap)
        end = cap if after is None else after - 1
        found = _first(
            lambda k, a=a: crossed("pass", pass_below_j, a, 0, tasks * k, 0),
            start,
            end,
        )
        if found is not None:
            return found
        start = end + 1
    return None


def check_plan(tasks: int, max_rounds: int, pass_below_j: int) -> None:
    """Refuse a plan whose PASS-side wealth at the pass margin stays below 40 with all ties.

    The message names the smallest K that passes. When that K is below max_rounds, the
    refused plan sits in a gap that a lower stake opened, and the message says so and
    names the next larger K that passes, if there is one.
    """
    if all_ties_pass_round(tasks, max_rounds, pass_below_j) is not None:
        return
    smallest = smallest_rounds(tasks, pass_below_j)
    if smallest is None:
        hint = f"no --max-rounds within {MAX_PAIRS} pairs can"
    else:
        hint = f"the smallest --max-rounds that can is {smallest}"
        if smallest < max_rounds:
            larger = smallest_rounds(tasks, pass_below_j, max_rounds + 1)
            hint += (
                f"; more rounds lower the stake ({stake_unit(tasks, max_rounds)}/{UNIT} here), "
                "and "
                + (
                    f"the next larger value that can is {larger}"
                    if larger is not None
                    else f"no larger value within {MAX_PAIRS} pairs can"
                )
            )
    raise SuitePlanError(
        f"--max-rounds {max_rounds} cannot establish PASS below {points(pass_below_j)} points "
        f"when every pair ties on {tasks} tasks; {hint}"
    )


# --- rule ----------------------------------------------------------------------


class InvalidIntervalRule(OutcomeError):
    """Rule parsing failed after the file declared the v3 schema."""


def invalid_rule_text(reason: str) -> str:
    """The refusal of a rule file that declared the v3 schema, naming that schema."""
    return f"the rule file is not a valid {RULE_SCHEMA} rule: {reason}"


def _first_error(exc: ValidationError) -> str:
    """The first validation error, with the field it belongs to when there is one."""
    error = exc.errors()[0]
    where = ".".join(str(part) for part in error["loc"])
    reason = error["msg"].removeprefix("Value error, ")
    return f"{where}: {reason}" if where else reason


def margin_index(value: str, name: str) -> int:
    """The grid index j of a stored margin j/200, written in lowest terms or as 0."""
    if re.fullmatch(r"0|[1-9][0-9]{0,6}/[1-9][0-9]{0,6}", value) is None:
        raise ValueError(f"{name} must be 0 or a rational n/d")
    number = Fraction(value)
    if str(number) != value:
        raise ValueError(f"{name} must be in lowest terms")
    if (number * GRID).denominator != 1:
        raise ValueError(f"{name} must be a whole multiple of 1/{GRID}")
    if not 0 <= number < 1:
        raise ValueError(f"{name} must be in [0, 1)")
    return int(number * GRID)


def points(j: int) -> str:
    """The margin j/200 in percentage points, to one exact decimal."""
    return f"{'-' if j < 0 else ''}{abs(j) // 2}.{'5' if j % 2 else '0'}"


class IntervalRule(Model):
    schema_version: Literal["arci-change/3"]
    suite_id: SuiteId
    tasks: tuple[NonEmptyString, ...] = Field(min_length=1)
    alpha: Literal["1/20"]
    block_above: str
    pass_below: str
    grid: Literal[200]
    stake_64ths: StrictInt
    max_rounds: PositiveInt
    max_errored_pairs: NonNegativeInt
    score: NonEmptyString | None = None
    pass_at_least: str | None = None
    cluster: Literal["none"]
    fixed_before_runs: Literal[True]

    @field_validator("grid", mode="before")
    @classmethod
    def _grid(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("grid must be the integer 200")
        return value

    @field_validator("fixed_before_runs", mode="before")
    @classmethod
    def _fixed(cls, value: object) -> object:
        if value is not True:
            raise ValueError("v3 requires fixed_before_runs: true")
        return value

    @field_validator("tasks")
    @classmethod
    def _tasks(cls, tasks: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(tasks)) != len(tasks):
            raise ValueError("tasks must be unique")
        return tuple(sorted(tasks))

    @field_validator("pass_at_least")
    @classmethod
    def _pass_at_least(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if re.fullmatch(r"-?(?:0|[1-9][0-9]*)/[1-9][0-9]*", value) is None:
            raise ValueError("pass_at_least must be a finite rational n/d")
        rational = Fraction(value)
        if value != f"{rational.numerator}/{rational.denominator}":
            raise ValueError("pass_at_least must be in lowest terms")
        return value

    @model_validator(mode="after")
    def _plan(self) -> IntervalRule:
        tau = margin_index(self.block_above, "block_above")
        delta = margin_index(self.pass_below, "pass_below")
        if tau >= delta:
            raise ValueError("block_above must be below pass_below")
        budget = len(self.tasks) * self.max_rounds
        if budget > MAX_PAIRS:
            raise ValueError(f"registered pairs exceed {MAX_PAIRS}")
        stake = stake_unit(len(self.tasks), self.max_rounds)
        if self.stake_64ths != stake:
            raise ValueError(
                f"stake_64ths must be {stake} for {len(self.tasks)} tasks and "
                f"{self.max_rounds} rounds"
            )
        # Like the stake, a fixed function of N and K: the record gives no option for it.
        expected = default_max_errored_pairs(len(self.tasks), self.max_rounds)
        if self.max_errored_pairs != expected:
            raise ValueError(
                f"max_errored_pairs must be {expected} for {len(self.tasks)} tasks and "
                f"{self.max_rounds} rounds"
            )
        return self

    @property
    def block_above_j(self) -> int:
        return margin_index(self.block_above, "block_above")

    @property
    def pass_below_j(self) -> int:
        return margin_index(self.pass_below, "pass_below")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> IntervalRule:
        """Validate a loaded rule file. Every refusal is an InvalidIntervalRule."""
        try:
            if raw.get("schema_version") != RULE_SCHEMA:
                raise ValueError(f"expected {RULE_SCHEMA}")
            unknown = set(raw) - set(cls.model_fields)
            if unknown:
                raise ValueError(
                    f"unknown rule fields: {', '.join(sorted(str(k) for k in unknown))}"
                )
            missing = [
                name
                for name in cls.model_fields
                if name not in raw and name not in ("score", "pass_at_least")
            ]
            if missing:
                raise ValueError(f"missing rule fields: {', '.join(missing)}")
            for name, value in raw.items():
                if value is None:
                    raise ValueError(f"{name} must not be null")
            for name in ("block_above", "pass_below"):
                if not isinstance(raw[name], str):
                    raise ValueError(f"{name} must be a rational string")
            return cls.model_validate(dict(raw))
        except ValidationError as exc:
            raise InvalidIntervalRule(_first_error(exc)) from None
        except (ValueError, AttributeError, TypeError) as exc:
            raise InvalidIntervalRule(str(exc) or type(exc).__name__) from None

    def rule_fields(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)

    def digest(self) -> str:
        """The rule digest, computed as for rule 2 (rule.sha256)."""
        return hash_record(self.rule_fields())

    def floors(self) -> dict[str, int | None]:
        """The numbers the plan prints before any evaluated launch."""
        n, k = len(self.tasks), self.max_rounds
        return dict(
            earliest_block_round=earliest_block_round(n, k, self.block_above_j),
            earliest_pass_round=earliest_pass_round(n, k, self.pass_below_j),
            never_differs_pass_round=all_ties_pass_round(n, k, self.pass_below_j),
            errored_headroom=errored_headroom(n, k, self.pass_below_j),
        )

    def check_plan(self) -> None:
        check_plan(len(self.tasks), self.max_rounds, self.pass_below_j)


def build_rule(
    suite_id: str,
    tasks: Sequence[str],
    max_rounds: int,
    *,
    block_above: str = DEFAULT_BLOCK_ABOVE,
    pass_below: str = DEFAULT_PASS_BELOW,
    score: str | None = None,
    pass_at_least: str | None = None,
) -> IntervalRule:
    """The rule for command-line margins, each a fraction or a decimal as for --floor.

    Raises ValueError. The plan check is separate (check_plan), so that its message can be
    shown with the plan.
    """
    tau = rate(block_above, "block-above", zero=True)
    delta = rate(pass_below, "pass-below", zero=True)
    for number, name in ((tau, "block-above"), (delta, "pass-below")):
        if (number * GRID).denominator != 1:
            raise ValueError(f"--{name} must be a whole multiple of 1/{GRID}")
    if tau >= delta:
        raise ValueError(MARGIN_ORDER)
    if type(max_rounds) is not int or not 1 <= max_rounds <= MAX_PAIRS:
        raise ValueError(f"--max-rounds must be between 1 and {MAX_PAIRS}")
    if isinstance(tasks, str):
        raise ValueError("tasks must be a sequence of task ids")
    if not tasks:
        raise ValueError("tasks must not be empty")
    if len(tasks) * max_rounds > MAX_PAIRS:
        raise ValueError(f"registered pairs exceed {MAX_PAIRS}")
    try:
        return IntervalRule(
            schema_version=RULE_SCHEMA,
            suite_id=suite_id,
            tasks=tuple(tasks),
            alpha="1/20",
            block_above=str(tau),
            pass_below=str(delta),
            grid=GRID,
            stake_64ths=stake_unit(len(tasks), max_rounds),
            max_rounds=max_rounds,
            max_errored_pairs=default_max_errored_pairs(len(tasks), max_rounds),
            score=score,
            pass_at_least=pass_at_least,
            cluster="none",
            fixed_before_runs=True,
        )
    except ValidationError as exc:
        raise ValueError(_first_error(exc)) from None


def from_mapping(raw: Mapping[str, Any]) -> IntervalRule:
    return IntervalRule.from_mapping(raw)


def digest(rule: IntervalRule) -> str:
    return rule.digest()


# --- round-end inference ---------------------------------------------------------

GridIndex = Annotated[StrictInt, Field(ge=NO_LOWER, le=NO_UPPER)]


class IntervalLook(Model):
    """One complete round end. Counts and errored pairs are cumulative over the campaign."""

    round: PositiveInt
    errored_pairs: NonNegativeInt
    losses: NonNegativeInt
    ties: NonNegativeInt
    gains: NonNegativeInt
    lo_now: GridIndex
    hi_now: GridIndex
    lo: GridIndex
    hi: GridIndex
    verdict: Verdict

    @model_validator(mode="after")
    def _limits(self) -> IntervalLook:
        # A limit of one round end is a grid margin or the sentinel of its own side, and a
        # running limit is never looser than the limit of the same round end.
        if not (
            NO_LOWER <= self.lo_now <= self.lo < GRID and -GRID < self.hi <= self.hi_now <= NO_UPPER
        ):
            raise ValueError("limits outside the grid or not running")
        return self

    @property
    def limits_crossed(self) -> bool:
        return self.lo >= self.hi

    def interval(self) -> str:
        lower = "no lower limit yet" if self.lo == NO_LOWER else points(self.lo)
        upper = "no upper limit yet" if self.hi == NO_UPPER else points(self.hi)
        if self.lo == NO_LOWER and self.hi == NO_UPPER:
            return f"{lower}, {upper}"
        if self.lo == NO_LOWER:
            return f"{lower}, at most {upper} points"
        if self.hi == NO_UPPER:
            return f"at least {lower} points, {upper}"
        return f"{lower} to {upper} points"

    def reasons(self, rule: IntervalRule) -> tuple[str, ...]:
        if self.verdict is Verdict.ERROR:
            return ("errored pairs exceed max_errored_pairs",)
        if self.verdict is Verdict.BLOCK:
            return (
                "Mean loss is above the registered block margin of "
                f"{points(rule.block_above_j)} points: "
                f"the lower limit reached {points(self.lo)} points.",
            )
        if self.verdict is Verdict.PASS:
            return (
                "Mean loss is below the registered pass margin of "
                f"{points(rule.pass_below_j)} points: "
                f"the upper limit reached {points(self.hi)} points.",
            )
        return (
            f"No decision: the lower limit has not reached {points(rule.block_above_j)} points "
            f"and the upper limit has not reached {points(rule.pass_below_j)} points.",
        )


class IntervalState:
    """Cumulative counts, the running limits and the first decision, which stands."""

    def __init__(self, rule: IntervalRule) -> None:
        self.rule = rule
        self.tasks = len(rule.tasks)
        self.stake = rule.stake_64ths
        self.block_above_j = rule.block_above_j
        self.pass_below_j = rule.pass_below_j
        self.round = 0
        self.errors = self.losses = self.ties = self.gains = 0
        self.lo, self.hi = NO_LOWER, NO_UPPER
        self.verdict = Verdict.INCONCLUSIVE

    def advance(self, losses: int, ties: int, gains: int, errored: int) -> IntervalLook:
        """Add one complete round, given its own counts, and read both wealths at its end.

        losses, ties and gains count the error-free pairs of this round only. Once a round
        end gives ERROR, BLOCK or PASS, later looks repeat that verdict: the first decision
        stands. The limits keep running, so a caller may look past a decision.
        """
        _check_counts(losses, ties, gains, errored)
        if losses + ties + gains + errored != self.tasks:
            raise ValueError("a round must hold one pair for every task")
        if self.round >= self.rule.max_rounds:
            raise ValueError("more rounds than max_rounds")
        self.round += 1
        self.errors += errored
        self.losses += losses
        self.ties += ties
        self.gains += gains
        lo_now, hi_now = limits(self.stake, self.losses, self.ties, self.gains, self.errors)
        self.lo, self.hi = max(self.lo, lo_now), min(self.hi, hi_now)
        if self.verdict is Verdict.INCONCLUSIVE:
            if self.errors > self.rule.max_errored_pairs:
                self.verdict = Verdict.ERROR
            elif self.lo >= self.block_above_j:
                self.verdict = Verdict.BLOCK
            elif self.hi <= self.pass_below_j:
                self.verdict = Verdict.PASS
        return IntervalLook(
            round=self.round,
            errored_pairs=self.errors,
            losses=self.losses,
            ties=self.ties,
            gains=self.gains,
            lo_now=lo_now,
            hi_now=hi_now,
            lo=self.lo,
            hi=self.hi,
            verdict=self.verdict,
        )


class IntervalDecision(Sealed):
    schema_version: Literal["arci-change-decision/3"] = DECISION_SCHEMA
    rule: IntervalRule | None = None
    rule_sha256: Sha256 | None = None
    normalisation: Literal[1] = NORMALISATION
    inputs: tuple[OutcomeInput, ...] = ()
    round_digests: tuple[OutcomeRoundDigest, ...] = ()
    rounds_registered: NonNegativeInt
    rounds_supplied: NonNegativeInt = 0
    last_round_evaluated: NonNegativeInt = 0
    stopped_at_round: NonNegativeInt = 0
    history: tuple[IntervalLook, ...] = ()
    tasks: tuple[OutcomeTaskCounts, ...] = ()
    verdict: Verdict
    exit_code: int
    reasons: tuple[str, ...]
    previous_sha256: Sha256 | None = None


def check_previous(
    path: Path,
    current: IntervalDecision,
    prefix_tasks: Callable[[int], tuple[OutcomeTaskCounts, ...]],
    *,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> str:
    """Verify a predecessor against the inference recomputed from this supplied prefix."""
    try:
        prev = IntervalDecision.model_validate(loads_json(read(path).decode("utf-8-sig")))
        if (
            current.rule is None
            or not prev.validate_seal()
            or prev.verdict is Verdict.ERROR
            or prev.rule != current.rule
        ):
            raise ValueError("invalid seal, rule or predecessor verdict")
        k = prev.rounds_supplied
        if not 1 <= k <= current.rounds_supplied or prev.round_digests != current.round_digests[:k]:
            raise ValueError("previous round outcomes differ")
        history = current.history[:k]
        last = history[-1]
        if (
            prev.rule_sha256 != current.rule_sha256
            or prev.history != history
            or prev.rounds_registered != current.rounds_registered
            or prev.last_round_evaluated != last.round
            or prev.stopped_at_round != last.round
            or prev.verdict != last.verdict
            or prev.reasons != last.reasons(current.rule)
        ):
            raise ValueError("previous inference differs")
        if prev.tasks != prefix_tasks(last.round):
            raise ValueError("previous task counts differ")
        if prev.exit_code != EXIT_CODES[last.verdict]:
            raise ValueError("previous exit code differs")
        if any(not i.rounds or tuple(sorted(set(i.rounds))) != i.rounds for i in prev.inputs):
            raise ValueError("invalid previous input rounds")
        for arm in ("baseline", "candidate"):
            rounds = {r for item in prev.inputs if item.arm == arm for r in item.rounds}
            if rounds != set(range(1, k + 1)):
                raise ValueError("previous input rounds differ")
        return prev.record_sha256
    except Exception as exc:
        raise OutcomeError(text("E24", reason="invalid v3 predecessor")) from exc


def assumptions() -> str:
    return "\n".join(
        (
            "Conditions for the campaign bound:",
            "Fix the rule, tasks, inputs, versions, common grading criterion, retry policy "
            "and the number of rounds before evaluation.",
            "Use fresh answers, fixed task laws and the registered pairing and order. "
            "Never omit or replace rounds. Label infrastructure failures as errors.",
            "Within a round, task pairs must be independent given earlier rounds. "
            "The mean loss over tasks must be the same in every round.",
            "Under these conditions, the lower limit is ever at or above the true mean loss "
            "with probability at most 2.5%, and the upper limit is ever at or below it with "
            "probability at most 2.5%. A wrong BLOCK or PASS has probability at most 2.5%.",
            "Not covered: runs that shift as a whole, a mean loss that changes between "
            "rounds, a number of rounds chosen after looking, and a subset of the suite.",
        )
    )


def rule_text(
    block_above_j: int, pass_below_j: int, stake_64ths: int, tasks: int, max_rounds: int
) -> str:
    """The one sentence that names the rule, shared by the transcript and the report."""
    return (
        f"Interval rule ({RULE_SCHEMA}): block above "
        f"{points(block_above_j)} points, pass below {points(pass_below_j)} points, "
        f"stake {stake_64ths}/{UNIT}, {tasks} tasks, "
        f"{max_rounds} planned round{'' if max_rounds == 1 else 's'}."
    )


def rule_line(rule: IntervalRule) -> str:
    return rule_text(
        rule.block_above_j, rule.pass_below_j, rule.stake_64ths, len(rule.tasks), rule.max_rounds
    )


def _round_errors(history: Sequence[IntervalLook]) -> list[IntervalLook]:
    """Looks whose errored_pairs is the count of that round alone, not the running total."""
    result: list[IntervalLook] = []
    before = 0
    for look in history:
        result.append(look.model_copy(update={"errored_pairs": look.errored_pairs - before}))
        before = look.errored_pairs
    return result


def render_interval(decision: IntervalDecision, *, markdown: bool = False) -> str:
    rule = decision.rule
    last = decision.history[-1] if decision.history else None
    # The sealed reasons are printed, as for rule 2. Only the sentences this module writes
    # for the last look are known to be safe as they are; anything else is escaped.
    label = markdown_label if markdown else escape_terminal
    reasons = decision.reasons
    if not (rule and last and reasons == last.reasons(rule)):
        reasons = tuple(label(reason) for reason in reasons)
    lines = [f"VERDICT: {decision.verdict} (exit {decision.exit_code})"]
    if rule and last and decision.verdict is not Verdict.ERROR:
        lines.append(scope_line(len(rule.tasks)))
    if rule and last:
        lines.append(
            f"95% interval for the mean pass-rate loss (old minus new): {last.interval()}."
        )
    if rule:
        lines.append(rule_line(rule))
    lines.extend(reasons)
    if rule is None:
        return "\n".join(lines)
    lines.append(f"Rule SHA-256: {decision.rule_sha256}")
    if last is None:
        return "\n".join(lines)
    lines.append(
        f"Evaluated through round {last.round} of {rule.max_rounds}. "
        "Limits include earlier complete round ends."
    )
    if last.limits_crossed:
        lines.append(
            f"The two limits have crossed (lower {points(last.lo)}, upper {points(last.hi)} "
            "points). The conditions for the bound probably do not hold."
        )
    # errored_round_flags reads only the round and its errored pairs from each look.
    lines.extend(errored_round_flags(cast("Sequence[ChangeLook]", _round_errors(decision.history))))
    # Record 0032: one more line of text when the rounds differ. It decides nothing.
    lines.extend(rounds_differ_flags(decision.history))
    return "\n".join(lines)


def render_replay(decision: IntervalDecision, *, markdown: bool = False) -> str:
    result = render_interval(decision, markdown=markdown)
    if decision.rule is None:
        return result
    rounds = decision.last_round_evaluated if decision.history else 0
    label = markdown_label if markdown else escape_terminal
    warning = task_warning(decision.tasks, rounds, decision.verdict, label)
    return "\n".join([result, *warning, assumptions()])
