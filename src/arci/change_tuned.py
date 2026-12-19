"""One-margin gates using fixed or predictable stakes and whole-round looks.

The experimental challenger can only be selected in an in-memory simulation.
It has no rule schema, command switch, or decision-producing replay path.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from functools import lru_cache
from math import isqrt
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, StrictBool, StrictInt, ValidationError, field_validator, model_validator

from arci import bellman as dp
from arci import centered as ct
from arci import centered_v2 as v8
from arci import change_interval as grid
from arci import sparse as low
from arci.change_rule import Cluster, markdown_label, rate, scope_line, task_warning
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
from arci.suite_stats import SuitePlanError, wealth_text

RULE_SCHEMA = "arci-change/4"
DECISION_SCHEMA = "arci-change-decision/4"
BELLMAN_SCHEMA = "arci-change/5"
BELLMAN_DECISION_SCHEMA = "arci-change-decision/5"
SPARSE_SCHEMA = "arci-change/6"
SPARSE_DECISION_SCHEMA = "arci-change-decision/6"
CENTERED_SCHEMA = "arci-change/7"
CENTERED_DECISION_SCHEMA = "arci-change-decision/7"
CENTERED_V2_SCHEMA = "arci-change/8"
CENTERED_V2_DECISION_SCHEMA = "arci-change-decision/8"
CENTERED_V2_WARNING = (
    "Centered-v2 is experimental. Require independent task pairs and stable task laws. "
    "Shared incidents can invalidate the bound. A mean launch target is not a hard cap."
)
CENTERED_WARNING = (
    "Centered is experimental. Task pairs must be independent across tasks. "
    "Centering cannot protect against shared incidents or guarantee a mean launch budget."
)
ROUND_STAKE = Fraction(9, 10)
THRESHOLD = 40
ERROR_DENOMINATOR = 20
BASELINE_FLAG = "Baseline pass rate shifted by at least 20 points between halves."
ERROR_FLAG = "More than 5% of arms errored in a single round."
SPARSE_WARNING = (
    "Sparse can pass after very few rounds. Shared incidents across tasks can invalidate "
    "the error bound. If that risk applies, assess --rule tuned --cluster round before "
    "collecting data."
)


class InvalidTunedRule(OutcomeError):
    """A rule file declared the tuned schema but did not validate."""


def invalid_rule_text(reason: str) -> str:
    return f"the rule file is not a valid {RULE_SCHEMA} rule: {reason}"


def parse_margin(margin: str) -> str:
    """Accept the CLI's decimal or fraction. Stored margins are canonical."""
    value = rate(margin, "margin")
    if (value * grid.GRID).denominator != 1:
        raise ValueError(f"--margin must be a whole multiple of 1/{grid.GRID}")
    return str(value)


def _stake(tasks: int, cap: int, cluster: Cluster) -> str:
    if cluster == "round":
        return str(ROUND_STAKE)
    return str(Fraction(grid.stake_unit(tasks, cap), grid.UNIT))


def _first_round(margin: Fraction, difference: int, sign: int, cap: int) -> int | None:
    factor = 1 + sign * ROUND_STAKE * (difference + margin) / (1 - sign * margin)

    def reaches(k: int) -> bool:
        return factor.numerator**k >= THRESHOLD * factor.denominator**k

    lo = hi = 1
    while not reaches(hi):
        if hi == cap:
            return None
        lo, hi = hi + 1, min(2 * hi, cap)
    while lo < hi:
        mid = (lo + hi) // 2
        if reaches(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def _table_id(
    n: int,
    margin: Fraction,
    cap: int,
    cluster: Cluster,
    sparse: bool = False,
    centered: bool = False,
    centered_v2: bool = False,
) -> str:
    dp.validate(
        n,
        margin,
        cap,
        cluster,
        name="centered-v2"
        if centered_v2
        else "centered"
        if centered
        else "sparse"
        if sparse
        else "bellman",
    )
    if centered_v2:
        return "centered/2:" + v8.tables(n, int(100 * margin)).digest
    if centered:
        return "centered/1:" + ct.registration(n, int(100 * margin))
    if sparse:
        return "sparse/1:" + low.tables(n, int(100 * margin)).digest
    return "bellman/1:" + dp.tables(n, int(100 * margin)).digest


class TunedRule(Model):
    schema_version: Literal[
        "arci-change/4", "arci-change/5", "arci-change/6", "arci-change/7", "arci-change/8"
    ]
    suite_id: SuiteId
    tasks: tuple[NonEmptyString, ...] = Field(min_length=1)
    alpha: Literal["1/20"]
    margin: str
    grid: Literal[200]
    cluster: Cluster
    stake: str
    max_rounds: PositiveInt
    max_error_rate: Literal["1/20"]
    score: NonEmptyString | None = None
    pass_at_least: str | None = None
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
            raise ValueError("tuned requires fixed_before_runs: true")
        return value

    @field_validator("tasks")
    @classmethod
    def _tasks(cls, tasks: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(tasks)) != len(tasks):
            raise ValueError("tasks must be unique")
        return tuple(sorted(tasks))

    @field_validator("pass_at_least")
    @classmethod
    def _threshold(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if re.fullmatch(r"-?(?:0|[1-9][0-9]{0,399})/[1-9][0-9]{0,399}", value) is None:
            raise ValueError("pass_at_least must be a finite rational n/d")
        rational = Fraction(value)
        if value != f"{rational.numerator}/{rational.denominator}":
            raise ValueError("pass_at_least must be in lowest terms")
        return value

    @model_validator(mode="after")
    def _plan(self) -> TunedRule:
        if self.margin_j <= 0:
            raise ValueError("margin must be positive")
        n, k = len(self.tasks), self.max_rounds
        if n * k > grid.MAX_PAIRS:
            raise ValueError(f"registered pairs exceed {grid.MAX_PAIRS}")
        expected = (
            _table_id(
                n,
                Fraction(self.margin),
                k,
                self.cluster,
                self.sparse,
                self.centered,
                self.centered_v2,
            )
            if self.adaptive
            else _stake(n, k, self.cluster)
        )
        if self.stake != expected:
            raise ValueError(f"stake must be {expected} for this plan")
        return self

    @property
    def bellman(self) -> bool:
        return self.schema_version == BELLMAN_SCHEMA

    @property
    def sparse(self) -> bool:
        return self.schema_version == SPARSE_SCHEMA

    @property
    def centered(self) -> bool:
        return self.schema_version in (CENTERED_SCHEMA, CENTERED_V2_SCHEMA)

    @property
    def centered_v2(self) -> bool:
        return self.schema_version == CENTERED_V2_SCHEMA

    @property
    def adaptive(self) -> bool:
        return self.bellman or self.sparse or self.centered

    @property
    def name(self) -> Literal["sparse", "bellman", "tuned", "centered", "centered-v2"]:
        if self.centered_v2:
            return "centered-v2"
        if self.centered:
            return "centered"
        return "sparse" if self.sparse else "bellman" if self.bellman else "tuned"

    @property
    def margin_j(self) -> int:
        return grid.margin_index(self.margin, "margin")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> TunedRule:
        try:
            if any(value is None for value in raw.values()):
                raise ValueError("rule fields must not be null")
            return cls.model_validate(dict(raw))
        except ValidationError as exc:
            raise InvalidTunedRule(_first_error(exc)) from None
        except ValueError as exc:
            raise InvalidTunedRule(str(exc)) from None

    def rule_fields(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)

    def digest(self) -> str:
        return hash_record(self.rule_fields())

    def floors(self) -> dict[str, int | None]:
        n, k, j = len(self.tasks), self.max_rounds, self.margin_j
        if self.adaptive:

            def first(losses: int, gains: int) -> int | None:
                state = TunedState(self)
                for r in range(1, k + 1):
                    if self.centered:
                        verdict = state.step_pairs([(int(losses > 0), int(gains > 0))] * n)
                    else:
                        verdict = state.step(losses, gains)
                    if verdict in (Verdict.PASS, Verdict.BLOCK):
                        return r
                    if state.held:
                        break
                return None

            return dict(
                earliest_pass_round=first(0, n),
                earliest_block_round=first(n, 0),
                never_differs_pass_round=first(0, 0),
                errored_headroom=None,
            )
        if self.cluster == "round":
            margin = Fraction(self.margin)
            return dict(
                earliest_pass_round=_first_round(margin, 1, 1, k),
                earliest_block_round=_first_round(margin, -1, -1, k),
                never_differs_pass_round=_first_round(margin, 0, 1, k),
                # A count alone does not determine the product of the round means.
                errored_headroom=None,
            )
        return dict(
            earliest_pass_round=grid.earliest_pass_round(n, k, j),
            earliest_block_round=grid.earliest_block_round(n, k, j),
            never_differs_pass_round=grid.all_ties_pass_round(n, k, j),
            errored_headroom=grid.errored_headroom(n, k, j),
        )

    def check_plan(self) -> None:
        if self.adaptive:
            if self.floors()["never_differs_pass_round"] is None:
                raise SuitePlanError(f"{self.name.title()} cannot establish PASS with all ties")
            return
        if self.cluster == "none":
            grid.check_plan(len(self.tasks), self.max_rounds, self.margin_j)
            return
        first = _first_round(Fraction(self.margin), 0, 1, grid.MAX_PAIRS // len(self.tasks))
        if first is None or first > self.max_rounds:
            hint = (
                f"at least {first} rounds are required"
                if first
                else f"no cap within {grid.MAX_PAIRS} pairs can"
            )
            raise SuitePlanError(f"round mode cannot establish PASS with all ties, {hint}")


def _first_error(exc: ValidationError) -> str:
    error = exc.errors()[0]
    where = ".".join(str(part) for part in error["loc"])
    reason = error["msg"].removeprefix("Value error, ")
    return f"{where}: {reason}" if where else reason


def build_rule(
    suite_id: str,
    tasks: Sequence[str],
    max_rounds: int,
    *,
    margin: str,
    cluster: Cluster = "none",
    score: str | None = None,
    pass_at_least: str | None = None,
    bellman: bool = False,
    sparse: bool = False,
    centered: bool = False,
    centered_v2: bool = False,
) -> TunedRule:
    """Derive the only permitted stake. Check feasibility separately for plan output."""
    if isinstance(tasks, str) or not tasks:
        raise ValueError("tasks must be a non-empty list of task ids")
    if type(max_rounds) is not int or not 1 <= max_rounds <= grid.MAX_PAIRS:
        raise ValueError(f"--max-rounds must be between 1 and {grid.MAX_PAIRS}")
    canonical = parse_margin(margin)
    if bellman and sparse:
        raise ValueError("choose only one of bellman and sparse")
    if centered and (bellman or sparse):
        raise ValueError("choose only one of bellman, sparse and centered")
    if centered_v2 and (bellman or sparse or centered):
        raise ValueError("choose only one adaptive rule")
    stake = (
        _table_id(
            len(tasks), Fraction(canonical), max_rounds, cluster, sparse, centered, centered_v2
        )
        if bellman or sparse or centered or centered_v2
        else _stake(len(tasks), max_rounds, cluster)
    )
    try:
        return TunedRule(
            schema_version=CENTERED_V2_SCHEMA
            if centered_v2
            else CENTERED_SCHEMA
            if centered
            else SPARSE_SCHEMA
            if sparse
            else BELLMAN_SCHEMA
            if bellman
            else RULE_SCHEMA,
            suite_id=suite_id,
            tasks=tuple(tasks),
            alpha="1/20",
            margin=canonical,
            grid=200,
            cluster=cluster,
            stake=stake,
            max_rounds=max_rounds,
            max_error_rate="1/20",
            score=score,
            pass_at_least=pass_at_least,
            fixed_before_runs=True,
        )
    except ValidationError as exc:
        raise ValueError(_first_error(exc)) from None


class TunedLook(Model):
    """Cumulative observations at a complete round end. Wealth strings are display only."""

    round: PositiveInt
    losses: NonNegativeInt
    ties: NonNegativeInt
    gains: NonNegativeInt
    errored_pairs: NonNegativeInt
    errored_arms: NonNegativeInt
    stake: str
    pass_wealth: str
    block_wealth: str
    pass_crossed: StrictBool
    block_crossed: StrictBool
    flags: tuple[str, ...]
    held: StrictBool
    verdict: Verdict

    def reasons(self, rule: TunedRule) -> tuple[str, ...]:
        if self.verdict is Verdict.ERROR:
            return ("More than 5% of attempted arms errored.",)
        if self.verdict is Verdict.BLOCK:
            return (
                f"Mean loss exceeds the registered margin of {grid.points(rule.margin_j)} points.",
            )
        if self.verdict is Verdict.PASS:
            return (
                f"Mean loss is below the registered margin of {grid.points(rule.margin_j)} points.",
            )
        if self.held and self.pass_crossed and self.block_crossed:
            return ("Conflicting crossings. Check the campaign before drawing conclusions.",)
        if self.held and not self.pass_crossed:
            return ("Stopped for futility. Neither direction justifies another round.",)
        if self.held:
            return ("PASS was withheld because a monitor raised a warning.",)
        return ("Neither direction reached the threshold of 40.",)


@lru_cache(maxsize=2048)
def _coefficients(j: int, stake: Fraction, width: int, sign: int) -> tuple[int, int, int]:
    """The factor at difference total x is (base + slope*x)/denominator."""
    den = stake.denominator * (grid.GRID - sign * j) * width
    return den + sign * stake.numerator * j * width, sign * stake.numerator * grid.GRID, den


@lru_cache(maxsize=8192)
def _small_power(base: int, count: int) -> int:
    return base**count


def _power(base: int, count: int) -> int:
    return _small_power(base, count) if count <= 512 else base**count


class _Bet:
    """One directional product. Keep integers unreduced during the campaign."""

    def __init__(self, j: int, sign: int, width: int) -> None:
        self.j, self.sign, self.width = j, sign, width
        self.num = self.den = 1

    def update(self, q: Fraction, losses: int, ties: int, gains: int) -> None:
        if not q:
            return
        base, slope, den = _coefficients(self.j, q, self.width, self.sign)
        if self.width == 1:
            self.num *= (
                _power(base - slope, losses) * _power(base, ties) * _power(base + slope, gains)
            )
            self.den *= _power(den, losses + ties + gains)
        else:
            self.num *= base + slope * (gains - losses)
            self.den *= den

    @property
    def crossed(self) -> bool:
        return self.num >= THRESHOLD * self.den

    def display(self) -> str:
        # Avoid a large GCD at every look. Use a shorter fraction only if both
        # directed bounds print the same six digits, otherwise do the full work.
        shift = min(self.num.bit_length(), self.den.bit_length()) - 128
        if shift > 0:
            n, d = self.num >> shift, self.den >> shift
            lo = wealth_text(Fraction(n, d + 1))
            if lo == wealth_text(Fraction(n + 1, d)):
                return lo
        return wealth_text(Fraction(self.num, self.den))


def _ceil_log_ratio(numerator: int, denominator: int) -> int:
    """Exact ceiling of log2(numerator / denominator)."""
    b = numerator.bit_length() - denominator.bit_length()
    return b + ((numerator << max(0, -b)) > (denominator << max(0, b)))


def _distance(num: int, den: int) -> int:
    """ceil(16 log2(40 / wealth)) for the simulation-only predictable policy.

    Bound the answer using leading bits before attempting the full powers.
    This also handles ratios at exact powers of two.
    """
    target = THRESHOLD * den
    i, j = max(0, target.bit_length() - 32), max(0, num.bit_length() - 32)
    if i or j:
        a, b = target >> i, num >> j
        lo = _ceil_log_ratio(a**16, (b + 1) ** 16)
        hi = _ceil_log_ratio((a + 1) ** 16, b**16)
        if lo == hi:
            return lo + 16 * (i - j)
    return _ceil_log_ratio(target**16, num**16)


_INITIAL_DISTANCE = _distance(1, 1)


class TunedState:
    """Process a balanced round with conservative completion of each missing arm.

    known_losses counts pairs with only an old pass or only a new fail observed.
    Their differences lie in [-1,0]. known_gains is the complementary [0,1]
    group. With neither arm observed the possible range is [-1,1].
    """

    def __init__(
        self, rule: TunedRule, *, challenger: bool = False, study_variant: str | None = None
    ) -> None:
        if challenger and (rule.cluster != "none" or rule.adaptive):
            raise ValueError("the simulation challenger requires pair units")
        self.rule = rule
        self.challenger = challenger
        self.tasks = n = len(rule.tasks)
        self.policy: dp.Policy | low.Policy | ct.Policy | v8.Policy | None = None
        self._history: list[int] = []
        self._limit = rule.max_rounds
        self._study = study_variant is not None
        if self._study and (not rule.centered or rule.centered_v2):
            raise ValueError("study variants require a centered rule")
        if rule.centered_v2:
            self._history = [0] * n
            self.policy = v8.tables(n, rule.margin_j // 2)
            self._limit = self.policy.limit
        elif rule.centered:
            self._history = [0] * n
            points = rule.margin_j // 2
            variant, limit = ct.DESIGNS[n, points]
            if study_variant is None:
                self._limit = limit
            else:
                variant = study_variant
            self.policy = ct.tables(n, points, variant)
        if rule.sparse:
            self.policy = low.tables(n, rule.margin_j // 2)
        elif rule.bellman:
            self.policy = dp.tables(n, rule.margin_j // 2)
        self.stake = Fraction(0) if rule.adaptive else Fraction(rule.stake)
        self.block_stake = self.stake
        self.round = self.losses = self.ties = self.gains = 0
        self.errored_pairs = self.errored_arms = 0
        width = n if rule.cluster == "round" else 1
        self._pass = _Bet(rule.margin_j, 1, width)
        self._block = _Bet(rule.margin_j, -1, width)
        if rule.sparse or rule.centered:
            (self._pass.num, self._pass.den), (self._block.num, self._block.den) = low.INITIAL[n]
        self._baseline = [0]
        self.flags: tuple[str, ...] = ()
        self.held = False
        self.verdict = Verdict.INCONCLUSIVE
        self._next = self._actions(None) if self.policy else None

    def _actions(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        """Choose both bets before any input from the next round is read.

        Zero retires a direction permanently. No unused wealth is transferred.
        """
        policy = self.policy
        if policy is None:
            raise ValueError("no registered policy")
        if isinstance(policy, (ct.Policy, v8.Policy)):
            if self.round >= self._limit:
                return 0, 0
            if (
                isinstance(policy, ct.Policy)
                and policy.variant == "stable"
                and ct.weak_prefix(
                    self._history, self._pass.j // 2, self.round, self.wealth_ratios()
                )
            ):
                return 0, 0
            return policy.actions(
                history=self._history,
                points=self._pass.j // 2,
                completed=self.round,
                losses=self.losses,
                gains=self.gains,
                prior=prior,
                distances=(
                    dp.distance(self._pass.num, self._pass.den),
                    dp.distance(self._block.num, self._block.den),
                ),
            )
        if isinstance(policy, low.Policy):
            return policy.actions(
                pairs=self.tasks * self.round,
                points=self._pass.j // 2,
                completed=self.round,
                losses=self.losses,
                gains=self.gains,
                prior=prior,
                distances=(
                    dp.distance(self._pass.num, self._pass.den),
                    dp.distance(self._block.num, self._block.den),
                ),
            )
        left = dp.CAP - self.round
        return (
            policy.passing[left][dp.distance(self._pass.num, self._pass.den)]
            if prior is None or prior[0]
            else 0,
            policy.blocking[left][dp.distance(self._block.num, self._block.den)]
            if prior is None or prior[1]
            else 0,
        )

    def wealths(self) -> tuple[Fraction, Fraction]:
        """Exact current PASS and BLOCK products for offline validation."""
        return Fraction(self._pass.num, self._pass.den), Fraction(self._block.num, self._block.den)

    @property
    def crossings(self) -> tuple[bool, bool]:
        """PASS and BLOCK threshold events before applying any veto."""
        return self._pass.crossed, self._block.crossed

    def wealth_ratios(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """The same products without computing a large GCD at every simulated look."""
        return (self._pass.num, self._pass.den), (self._block.num, self._block.den)

    def _choose(self) -> Fraction:
        # Computed only from the two previous wealths and the registered horizon.
        h = min(
            _distance(self._pass.num, self._pass.den),
            _distance(self._block.num, self._block.den),
        )
        remaining = self.tasks * (self.rule.max_rounds - self.round)
        a = isqrt(grid.HORIZON * grid.UNIT**2 * h // (_INITIAL_DISTANCE * remaining))
        return Fraction(max(1, min(grid.MAX_STAKE, a)), grid.UNIT)

    def _monitor(self, errors: int, baseline_successes: int | None) -> None:
        # Simulations of pair differences alone have no baseline success counts.
        if errors * ERROR_DENOMINATOR > 2 * self.tasks and ERROR_FLAG not in self.flags:
            self.flags += (ERROR_FLAG,)
        if baseline_successes is None:
            return
        self._baseline.append(self._baseline[-1] + baseline_successes)
        if self.round >= 4 and BASELINE_FLAG not in self.flags:
            left = self.round // 2
            right = self.round - left
            first = self._baseline[left]
            second = self._baseline[-1] - first
            if 5 * abs(first * right - second * left) >= self.tasks * left * right:
                self.flags += (BASELINE_FLAG,)

    def step(
        self,
        losses: int,
        gains: int,
        *,
        known_losses: int = 0,
        known_gains: int = 0,
        missing_both: int = 0,
        baseline_successes: int | None = None,
    ) -> Verdict:
        """Advance one round without formatting a record, for the planner and bench."""
        if self.rule.centered:
            raise ValueError("centered requires ordered task pairs")
        if self.held or self.verdict is not Verdict.INCONCLUSIVE:
            raise ValueError("the campaign has already stopped")
        if self.round >= self.rule.max_rounds:
            raise ValueError("more rounds than max_rounds")
        if any(
            type(c) is not int or c < 0
            for c in (losses, gains, known_losses, known_gains, missing_both)
        ):
            raise ValueError("counts must be non-negative integers")
        errors = known_losses + known_gains + missing_both
        ties = self.tasks - losses - gains - errors
        if ties < 0:
            raise ValueError("a round must hold one pair for every task")
        if baseline_successes is not None and (
            type(baseline_successes) is not int
            or not losses <= baseline_successes <= losses + ties + known_losses
            or len(self._baseline) != self.round + 1
        ):
            raise ValueError("baseline successes inconsistent with round counts")
        if baseline_successes is None and len(self._baseline) > 1:
            raise ValueError("missing baseline success count")
        if self.challenger:
            self.stake = self._choose()
        if self._next is not None:
            self.stake = Fraction(self._next[0], dp.UNIT)
            self.block_stake = Fraction(self._next[1], dp.UNIT)
        else:
            self.block_stake = self.stake
        self._pass.update(
            self.stake, losses + known_losses + missing_both, ties + known_gains, gains
        )
        self._block.update(
            self.block_stake, losses, ties + known_losses, gains + known_gains + missing_both
        )
        return self._finish(losses, ties, gains, errors, errors + missing_both, baseline_successes)

    def step_pairs(self, pairs: Sequence[ct.Pair]) -> Verdict:
        """Score one complete round in registered task order, retaining partial labels."""
        if not isinstance(self.policy, (ct.Policy, v8.Policy)) or self._next is None:
            raise ValueError("task-level update requires a centered rule")
        if self.held or self.verdict is not Verdict.INCONCLUSIVE or self.round >= self._limit:
            raise ValueError("the campaign has already stopped")
        if len(pairs) != self.tasks:
            raise ValueError("a round must hold one pair for every task")
        points = self.rule.margin_j // 2
        if isinstance(self.policy, v8.Policy):
            shifts, denominator, p = v8.forecast(
                self._history, self.round, points, self._next[0], 1
            )
            right, right_den, b = v8.forecast(self._history, self.round, points, self._next[1], -1)
        else:
            shifts, denominator = ct.prediction(
                self._history, self.round, points, self.policy.variant
            )
            p, b = ct.capped(shifts, denominator, points, self._next)
            right, right_den = shifts, denominator
        lower: list[int] = []
        upper: list[int] = []
        history = self._history.copy()
        losses = ties = gains = successes = missing = 0
        for i, (old, new) in enumerate(pairs):
            if any(x is not None and (type(x) is not int or x not in (0, 1)) for x in (old, new)):
                raise ValueError("expected binary labels or None")
            successes += old == 1
            lower.append((new or 0) - (1 if old is None else old))
            upper.append((1 if new is None else new) - (old or 0))
            if old is None or new is None:
                missing += int(old is None) + int(new is None)
            else:
                history[i] += new - old
                losses += old > new
                ties += old == new
                gains += old < new
        for bet, stake, values, vec, scale in (
            (self._pass, p, lower, shifts, denominator),
            (self._block, b, upper, right, right_den),
        ):
            num, den = ct.factor(vec, scale, points, stake, bet.sign, values)
            bet.num *= num
            bet.den *= den
        self.stake, self.block_stake = Fraction(p, dp.UNIT), Fraction(b, dp.UNIT)
        self._history = history
        return self._finish(
            losses, ties, gains, self.tasks - losses - ties - gains, missing, successes
        )

    def _finish(
        self,
        losses: int,
        ties: int,
        gains: int,
        errors: int,
        missing: int,
        baseline_successes: int | None,
    ) -> Verdict:
        self.round += 1
        self.losses += losses
        self.ties += ties
        self.gains += gains
        self.errored_pairs += errors
        self.errored_arms += missing
        self._monitor(missing, baseline_successes)
        if self._block.crossed and self._pass.crossed:
            self.held = True
        elif self._block.crossed:
            self.verdict = Verdict.BLOCK
        elif self.errored_arms * ERROR_DENOMINATOR > 2 * self.tasks * self.round:
            self.verdict = Verdict.ERROR
        elif self._pass.crossed:
            if self.flags:
                self.held = True
            else:
                self.verdict = Verdict.PASS
        elif self._next is not None and self.round < dp.CAP:
            self._next = self._actions(self._next)
            self.held = self._next == (0, 0)
        return self.verdict

    def advance(
        self,
        losses: int,
        ties: int,
        gains: int,
        *,
        known_losses: int = 0,
        known_gains: int = 0,
        missing_both: int = 0,
        baseline_successes: int | None = None,
    ) -> TunedLook:
        if (
            type(ties) is not int
            or ties < 0
            or losses + ties + gains + known_losses + known_gains + missing_both != self.tasks
        ):
            raise ValueError("a round must hold one pair for every task")
        self.step(
            losses,
            gains,
            known_losses=known_losses,
            known_gains=known_gains,
            missing_both=missing_both,
            baseline_successes=baseline_successes,
        )
        return self._look()

    def advance_pairs(self, pairs: Sequence[ct.Pair]) -> TunedLook:
        if self._study:
            raise ValueError("a study variant cannot issue a registered decision")
        self.step_pairs(pairs)
        return self._look()

    def _look(self) -> TunedLook:
        return TunedLook(
            round=self.round,
            losses=self.losses,
            ties=self.ties,
            gains=self.gains,
            errored_pairs=self.errored_pairs,
            errored_arms=self.errored_arms,
            stake=(
                f"PASS {self.stake}, BLOCK {self.block_stake}" if self.policy else str(self.stake)
            ),
            pass_wealth=self._pass.display(),
            block_wealth=self._block.display(),
            pass_crossed=self._pass.crossed,
            block_crossed=self._block.crossed,
            flags=self.flags,
            held=self.held,
            verdict=self.verdict,
        )


class TunedDecision(Sealed):
    schema_version: Literal[
        "arci-change-decision/4",
        "arci-change-decision/5",
        "arci-change-decision/6",
        "arci-change-decision/7",
        "arci-change-decision/8",
    ] = DECISION_SCHEMA
    rule: TunedRule | None = None
    rule_sha256: Sha256 | None = None
    normalisation: Literal[1] = NORMALISATION
    inputs: tuple[OutcomeInput, ...] = ()
    round_digests: tuple[OutcomeRoundDigest, ...] = ()
    rounds_registered: NonNegativeInt
    rounds_supplied: NonNegativeInt = 0
    last_round_evaluated: NonNegativeInt = 0
    stopped_at_round: NonNegativeInt = 0
    history: tuple[TunedLook, ...] = ()
    tasks: tuple[OutcomeTaskCounts, ...] = ()
    verdict: Verdict
    exit_code: StrictInt
    reasons: tuple[str, ...]
    previous_sha256: Sha256 | None = None

    @property
    def held(self) -> bool:
        return bool(self.history and self.history[-1].held)

    @property
    def stop_reason(self) -> str | None:
        if not self.held:
            return None
        last = self.history[-1]
        if last.pass_crossed and last.block_crossed:
            return "conflict"
        return "monitor" if last.pass_crossed else "futility"


def check_previous(
    path: Path,
    current: TunedDecision,
    prefix_tasks: Callable[[int], tuple[OutcomeTaskCounts, ...]],
    *,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> str:
    """Recompute the predecessor's inference from this prefix, including the monitors."""
    try:
        prev = TunedDecision.model_validate(loads_json(read(path).decode("utf-8-sig")))
        if (
            current.rule is None
            or not prev.validate_seal()
            or prev.schema_version != current.schema_version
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
            or prev.tasks != prefix_tasks(last.round)
            or prev.exit_code != EXIT_CODES[last.verdict]
        ):
            raise ValueError("previous inference differs")
        if any(not i.rounds or tuple(sorted(set(i.rounds))) != i.rounds for i in prev.inputs):
            raise ValueError("invalid previous input rounds")
        for arm in ("baseline", "candidate"):
            rounds = {r for item in prev.inputs if item.arm == arm for r in item.rounds}
            if rounds != set(range(1, k + 1)):
                raise ValueError("previous input rounds differ")
        return prev.record_sha256
    except Exception as exc:
        version = current.schema_version.rsplit("/", 1)[1]
        raise OutcomeError(text("E24", reason=f"invalid v{version} predecessor")) from exc


def assumptions(cluster: Cluster) -> str:
    units = (
        "Rounds must be independent. Tasks in a round may be dependent."
        if cluster == "round"
        else "Task pairs must be independent across tasks and rounds."
    )
    return "\n".join(
        (
            "Fix the rule, tasks, versions, grading, pairing, launch order, retry policy and "
            "round cap before evaluation. Use fresh outcomes and stable task laws.",
            "Launch order must have no effect. Never drop or replace a round. "
            "Label infrastructure failures as errors.",
            "Each missing arm must have a well-defined latent binary outcome. Report observed "
            "outcomes truthfully. Missingness may depend on outcomes but must leave future "
            "task laws unchanged. The conditional mean loss across registered tasks must "
            "remain stable.",
            units,
            "Under these conditions, the chance of a wrong PASS is at most 2.5% and the "
            "chance of a wrong BLOCK is at most 2.5% across this campaign.",
            "Baseline and error monitors can withhold PASS. They are heuristic warnings "
            "and cannot establish independence or stability.",
            "The separate per-task warning compares observed losses and wins. Its error "
            "bound requires that, given the past, an unaffected task is no more likely to "
            "show an observed loss than an observed win. Selective missingness can break this.",
        )
    )


def rule_line(rule: TunedRule) -> str:
    if rule.adaptive:
        return (
            f"{rule.name.title()} rule ({rule.schema_version}) with pair units, "
            f"margin {grid.points(rule.margin_j)} "
            f"points, {len(rule.tasks)} tasks and {rule.max_rounds} planned rounds. "
            f"Separate predictable stakes with early futility stopping. Policy {rule.stake}."
        )
    unit = "round" if rule.cluster == "round" else "pair"
    return (
        f"Tuned rule ({RULE_SCHEMA}) with {unit} units, margin {grid.points(rule.margin_j)} "
        f"points, stake {rule.stake}, {len(rule.tasks)} tasks and {rule.max_rounds} planned "
        f"round{'' if rule.max_rounds == 1 else 's'}."
    )


def render_tuned(decision: TunedDecision, *, markdown: bool = False) -> str:
    rule = decision.rule
    last = decision.history[-1] if decision.history else None
    lines = [f"VERDICT: {decision.verdict} (exit {decision.exit_code})"]
    if rule and last and decision.verdict is not Verdict.ERROR:
        lines.append(scope_line(len(rule.tasks)))
    if rule:
        lines.append(rule_line(rule))
        if rule.sparse:
            lines.append(SPARSE_WARNING)
        if rule.centered_v2:
            lines.append(CENTERED_V2_WARNING)
        elif rule.centered:
            lines.append(CENTERED_WARNING)
    label = markdown_label if markdown else escape_terminal
    if rule and last and decision.reasons == last.reasons(rule):
        lines.extend(decision.reasons)
    else:
        lines.extend(label(reason) for reason in decision.reasons)
    if rule:
        lines.append(f"Rule SHA-256: {decision.rule_sha256}")
        if last:
            lines.extend(
                (
                    f"Evaluated through round {last.round} of {rule.max_rounds}. "
                    f"{last.errored_arms} of {2 * len(rule.tasks) * last.round} arms errored.",
                    f"PASS wealth {last.pass_wealth}, crossed {last.pass_crossed}. "
                    f"BLOCK wealth {last.block_wealth}, crossed {last.block_crossed}. "
                    f"Threshold {THRESHOLD}.",
                    *last.flags,
                )
            )
    return "\n".join(lines)


def render_replay(decision: TunedDecision, *, markdown: bool = False) -> str:
    result = render_tuned(decision, markdown=markdown)
    if decision.rule is None:
        return result
    label = markdown_label if markdown else escape_terminal
    warning = task_warning(decision.tasks, decision.last_round_evaluated, decision.verdict, label)
    return "\n".join([result, *warning, assumptions(decision.rule.cluster)])
