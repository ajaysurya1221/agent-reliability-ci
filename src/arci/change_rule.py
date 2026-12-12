"""Registered change rule v2, exact round-end inference and sealed replay records."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property
from math import lcm
from pathlib import Path
from typing import Any, Literal

from pydantic import StrictBool

from arci.hashing import hash_record
from arci.importers import OutcomeError, loads_json
from arci.outcome_report import escape_terminal, text
from arci.outcome_schema import (
    NORMALISATION,
    NonNegativeInt,
    OutcomeInput,
    OutcomeRoundDigest,
    OutcomeRule,
    OutcomeTaskCounts,
)
from arci.per_task import warning_lines
from arci.schema import EXIT_CODES, Model, Sealed, Sha256, Verdict
from arci.suite_schema import parse_rational
from arci.suite_stats import SuitePlanError, wealth_text

Cluster = Literal["none", "round"]
STAKES = (Fraction(1, 4), Fraction(1, 2))


def rate(value: str, name: str, *, zero: bool = False) -> Fraction:
    # Accept decimals as well as fractions; use the registered margin's size limit.
    import re

    if not re.fullmatch(r"[+-]?(?:[0-9]+/[0-9]+|[0-9]*\.[0-9]+|[0-9]+)", value):
        raise ValueError(f"--{name} must be a rational or decimal")
    try:
        number = Fraction(value)
    except ZeroDivisionError:
        raise ValueError(f"--{name} has zero denominator") from None
    if not 0 <= number < 1 or (not zero and number == 0):
        raise ValueError(f"--{name} must be in {'[0, 1)' if zero else '(0, 1)'}")
    if number:
        parse_rational(f"{number.numerator}/{number.denominator}")
    return number


class InvalidChangeRule(OutcomeError):
    """Rule parsing failed after the file declared the v2 schema."""


class ChangeRule(Model):
    schema_version: Literal["arci-change/2"]
    suite_id: str
    tasks: tuple[str, ...]
    alpha: Literal["1/20"]
    margin: str
    stakes: tuple[Literal["1/4"], Literal["1/2"]]
    max_rounds: int
    max_errored_pairs: int
    score: str | None = None
    pass_at_least: str | None = None
    fixed_before_runs: Literal[True]
    cluster: Cluster
    floor: str | None
    critical: tuple[str, ...]
    critical_margin: str

    @property
    def design(self) -> Design:
        return Design(
            len(self.tasks),
            Fraction(self.margin),
            self.cluster,
            Fraction(self.floor) if self.floor else None,
            self.critical,
            Fraction(self.critical_margin),
        )


def extend_rule(
    base: OutcomeRule,
    cluster: Cluster,
    floor: str | None,
    critical: Sequence[str],
    critical_margin: str | None,
) -> ChangeRule:
    if len(critical) > 32 or len(critical) != len(set(critical)):
        raise ValueError("--critical requires at most 32 distinct task ids")
    if set(critical) - set(base.tasks):
        raise ValueError("unknown critical task id")
    if not critical and critical_margin is not None:
        raise ValueError("--critical-margin requires --critical")
    f = rate(floor, "floor") if floor is not None else None
    dc = rate(critical_margin, "critical-margin", zero=True) if critical_margin is not None else 0
    rule = ChangeRule.model_validate(
        {
            **base.model_dump(),
            "schema_version": "arci-change/2",
            "cluster": cluster,
            "floor": str(f) if f is not None else None,
            "critical": sorted(critical),
            "critical_margin": str(dc),
        }
    )
    rule.design.check_plan(rule.max_rounds, rule.max_errored_pairs)
    return rule


def from_mapping(raw: dict[str, Any]) -> ChangeRule:
    from arci.outcomes import outcome_rule_fields

    clean = dict(raw)
    if clean.pop("schema_version") != "arci-change/2":
        raise ValueError("expected arci-change/2")
    cluster = clean.pop("cluster")
    floor = clean.pop("floor")
    critical = clean.pop("critical")
    dc = clean.pop("critical_margin")
    if (
        cluster not in ("none", "round")
        or not isinstance(critical, list)
        or any(not isinstance(t, str) for t in critical)
    ):
        raise ValueError("invalid cluster or critical tasks")
    if not isinstance(dc, str) or (floor is not None and not isinstance(floor, str)):
        raise ValueError("floor and critical_margin must be rational strings")
    base = outcome_rule_fields({**clean, "schema_version": "arci-outcomes/1"}, cluster=cluster)
    if not base.fixed_before_runs:
        raise ValueError("v2 requires fixed_before_runs: true")
    if not critical and rate(dc, "critical-margin", zero=True):
        raise ValueError("critical_margin requires critical tasks")
    return extend_rule(base, cluster, floor, critical, dc if critical else None)


def rule_fields(rule: ChangeRule | OutcomeRule) -> dict[str, Any]:
    fields = rule.model_dump(mode="json", exclude_none=True)
    if isinstance(rule, ChangeRule):
        fields["floor"] = rule.floor
    return fields


def digest(rule: ChangeRule | OutcomeRule) -> str:
    return hash_record(rule_fields(rule))


@dataclass(frozen=True)
class FactorGrid:
    """Integer form of 1 + q*(x-null)/distance, with a signed distance for BLOCK.

    An observation is an integer sum divided by width. Both stakes share one
    denominator, so products and comparisons never need a rational reduction.
    """

    intercepts: tuple[int, ...]
    slopes: tuple[int, ...]
    base: int
    threshold: int

    @classmethod
    def build(cls, width: int, null: Fraction, distance: Fraction, threshold: int) -> FactorGrid:
        intercepts = tuple(1 - q * null / distance for q in STAKES)
        slopes = tuple(q / (distance * width) for q in STAKES)
        base = lcm(*(f.denominator for f in (*intercepts, *slopes)))
        return cls(
            tuple(int(f * base) for f in intercepts),
            tuple(int(f * base) for f in slopes),
            base,
            threshold,
        )


def multiplier(grid: FactorGrid, counts: tuple[tuple[int, int], ...]) -> tuple[int, int, int]:
    # Only two registered stakes. Combine repeated pair observations with powers.
    a, b = grid.intercepts
    u, v = grid.slopes
    p = q = den = 1
    for value, count in counts:
        if count:
            p *= (a + u * value) ** count
            q *= (b + v * value) ** count
            den *= grid.base**count
    return p, q, den


class Wealth:
    def __init__(self, grid: FactorGrid) -> None:
        self.grid = grid
        self.a = self.b = self.den = 1
        self.crossed = False

    def advance(self, counts: tuple[tuple[int, int], ...]) -> None:
        a, b, den = multiplier(self.grid, counts)
        self.a *= a
        self.b *= b
        self.den *= den
        self.crossed |= self.a + self.b >= 2 * self.den * self.grid.threshold

    def snapshot(self) -> Component:
        return Component(
            wealth=wealth_text(Fraction(self.a + self.b, 2 * self.den)), crossed=self.crossed
        )


@dataclass(frozen=True)
class Design:
    n: int
    margin: Fraction
    cluster: Cluster
    floor: Fraction | None = None
    critical: tuple[str, ...] = ()
    critical_margin: Fraction = Fraction(0)

    @property
    def block_threshold(self) -> int:
        return 40 * (1 + (self.floor is not None) + len(self.critical))

    @property
    def width(self) -> int:
        return self.n if self.cluster == "round" else 1

    @cached_property
    def grids(
        self,
    ) -> tuple[FactorGrid, FactorGrid, FactorGrid | None, FactorGrid | None, FactorGrid]:
        w, d, f, b = self.width, self.margin, self.floor, self.block_threshold
        return (
            FactorGrid.build(w, -d, 1 - d, 40),
            FactorGrid.build(w, -d, -(1 + d), b),
            FactorGrid.build(w, f, f, 40) if f is not None else None,
            FactorGrid.build(w, f, f - 1, b) if f is not None else None,
            FactorGrid.build(1, -self.critical_margin, -(1 + self.critical_margin), b),
        )

    def floors(self, cap: int) -> dict[str, int | None]:
        p, b, fp, fb, c = self.grids
        units = self.n // self.width

        def first(grid: FactorGrid, value: int, k: int) -> int | None:
            a, b, den = multiplier(grid, ((value, 1),))

            def reaches(r: int) -> bool:
                power = r * k
                return a**power + b**power >= 2 * grid.threshold * den**power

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

        floor_pass = first(fp, self.width, units) if fp else 1

        def joint(main: int | None) -> int | None:
            return max(main, floor_pass) if main is not None and floor_pass is not None else None

        blocks = [first(b, -self.width, units)]
        if fb:
            blocks.append(first(fb, 0, units))
        if self.critical:
            blocks.append(first(c, -1, 1))
        return dict(
            earliest_pass_round=joint(first(p, self.width, units)),
            earliest_block_round=min((r for r in blocks if r is not None), default=None),
            never_differs_pass_round=joint(first(p, 0, units)),
        )

    def check_plan(self, cap: int, tolerance: int) -> None:
        if self.floors(cap)["never_differs_pass_round"] is None:
            raise SuitePlanError("budget cannot establish PASS for a candidate that never differs")
        # For positive affine factors, balancing the errors across units maximizes
        # each stake product (and hence their mixture) for the registered tolerance.
        width = self.width
        units = cap * self.n // width
        errors, extra = divmod(tolerance, units)
        p, _, fp, _, _ = self.grids
        for grid, bad in ((p, -1), (fp, 0)):
            if grid:
                value = width - errors * (1 - bad)
                wealth = Wealth(grid)
                wealth.advance(((value, units - extra), (value - (1 - bad), extra)))
                if not wealth.crossed:
                    raise SuitePlanError("PASS unreachable once max_errored_pairs is used")


class RoundState:
    """All components share a balanced round and retain their own crossings."""

    def __init__(self, design: Design) -> None:
        self.design = design
        p, b, fp, fb, c = design.grids
        self.p, self.b = Wealth(p), Wealth(b)
        self.fp = Wealth(fp) if fp else None
        self.fb = Wealth(fb) if fb else None
        self.critical = {task: Wealth(c) for task in design.critical}
        self.errors = 0

    def advance(
        self,
        minus: int,
        plus: int,
        successes: int,
        errors: int,
        critical: Mapping[str, int],
        tolerance: int,
    ) -> Verdict:
        """Successes counts candidate passes among complete, error-free pairs only."""
        n = self.design.n
        self.errors += errors
        zero = n - minus - plus - errors
        if self.design.cluster == "round":
            self.p.advance(((plus - minus - errors, 1),))
            self.b.advance(((plus - minus + errors, 1),))
            if self.fp and self.fb:
                self.fp.advance(((successes, 1),))
                self.fb.advance(((successes + errors, 1),))
        else:
            self.p.advance(((-1, minus + errors), (0, zero), (1, plus)))
            self.b.advance(((-1, minus), (0, zero), (1, plus + errors)))
            if self.fp and self.fb:
                self.fp.advance(((0, n - successes), (1, successes)))
                self.fb.advance(((0, n - successes - errors), (1, successes + errors)))
        for task, process in self.critical.items():
            process.advance(((critical[task], 1),))
        if self.errors > tolerance:
            return Verdict.ERROR
        if (
            self.b.crossed
            or (self.fb and self.fb.crossed)
            or any(w.crossed for w in self.critical.values())
        ):
            return Verdict.BLOCK
        if self.p.crossed and (self.fp is None or self.fp.crossed):
            return Verdict.PASS
        return Verdict.INCONCLUSIVE


class Component(Model):
    wealth: str
    crossed: StrictBool


class CriticalComponent(Component):
    task_id: str


class ChangeLook(Model):
    round: int
    errored_pairs: int
    main_pass: Component
    main_block: Component
    floor_pass: Component | None
    floor_block: Component | None
    critical_block: tuple[CriticalComponent, ...]
    verdict: Verdict

    def reasons(
        self, rule: ChangeRule, task_label: Callable[[str], str] = escape_terminal
    ) -> tuple[str, ...]:
        if self.verdict is Verdict.ERROR:
            return ("errored pairs exceed max_errored_pairs",)
        if self.verdict is Verdict.BLOCK:
            reasons: list[str] = []
            if self.main_block.crossed:
                reasons.append(f"Mean loss exceeds the registered margin {rule.margin}.")
            if self.floor_block and self.floor_block.crossed:
                reasons.append(f"The new version's pass rate is below the floor {rule.floor}.")
            reasons.extend(
                f"Critical task {task_label(w.task_id)} lost more than the margin "
                f"{rule.critical_margin}."
                for w in self.critical_block
                if w.crossed
            )
            return tuple(reasons)
        if self.verdict is Verdict.PASS:
            reasons = [f"Mean loss is below the registered margin {rule.margin}."]
            if self.floor_pass:
                reasons.append(f"The new version's pass rate exceeds the floor {rule.floor}.")
            return tuple(reasons)
        missing = [] if self.main_pass.crossed else ["main PASS"]
        if self.floor_pass and not self.floor_pass.crossed:
            missing.append("floor PASS")
        return (f"Still below the required threshold: {', '.join(missing)}. No BLOCK crossing.",)


class ChangeDecision(Sealed):
    schema_version: Literal["arci-change-decision/2"] = "arci-change-decision/2"
    rule: ChangeRule | None = None
    rule_sha256: Sha256 | None = None
    normalisation: Literal[1] = NORMALISATION
    inputs: tuple[OutcomeInput, ...] = ()
    round_digests: tuple[OutcomeRoundDigest, ...] = ()
    rounds_registered: NonNegativeInt
    rounds_supplied: NonNegativeInt = 0
    last_round_evaluated: NonNegativeInt = 0
    stopped_at_round: NonNegativeInt = 0
    history: tuple[ChangeLook, ...] = ()
    tasks: tuple[OutcomeTaskCounts, ...] = ()
    verdict: Verdict
    exit_code: int
    reasons: tuple[str, ...]
    previous_sha256: Sha256 | None = None


def check_previous(
    path: Path,
    current: ChangeDecision,
    prefix_tasks: Callable[[int], tuple[OutcomeTaskCounts, ...]],
    *,
    read: Callable[[Path], bytes] = Path.read_bytes,
) -> str:
    """Verify a predecessor against the inference recomputed from this supplied prefix."""
    try:
        prev = ChangeDecision.model_validate(loads_json(read(path).decode("utf-8-sig")))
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
        raise OutcomeError(text("E24", reason="invalid v2 predecessor")) from exc


def assumptions(cluster: Cluster) -> str:
    independence = (
        "Rounds must be independent; tasks within a round may be dependent."
        if cluster == "round"
        else "Pairs must be jointly independent across tasks and rounds."
    )
    return "\n".join(
        (
            "Conditions for the campaign bound:",
            "Fix the rule, tasks, inputs, versions, common grading criterion and retry policy "
            "before evaluation.",
            "Use fresh answers, fixed task laws and the registered pairing and order. "
            "Never omit or replace rounds. Label infrastructure failures as errors.",
            independence + " Launch order must have no effect.",
            "Under these conditions, a wrong PASS has probability at most 2.5%. "
            "Naming any false BLOCK component has probability at most 2.5%.",
        )
    )


def scope_line(tasks: int) -> str:
    """The line under a check-change verdict that names the tasks it covers (record 0036).

    It is printed, never sealed: no reason, record, digest or report field holds it.
    """
    noun = "task" if tasks == 1 else "tasks"
    return f"This covers the {tasks} {noun} you gave. Behaviour that no task tests is not covered."


def task_warning(
    tasks: Sequence[OutcomeTaskCounts],
    rounds: int,
    verdict: Verdict,
    label: Callable[[str], str] = escape_terminal,
) -> list[str]:
    """The per-task warning lines of record 0038 for a verdict, or none.

    None for ERROR or before an evaluated round. Losses and wins are the counts of each
    registered task through the evaluated rounds; errored pairs are left out. The lines are
    printed, never sealed: no reason, record, digest or report field holds them.
    """
    if verdict is Verdict.ERROR or not rounds or not tasks:
        return []
    counts = [(t.task_id, t.counts.minus, t.counts.plus) for t in tasks]
    return warning_lines(counts, rounds, label=label)


def markdown_label(value: str) -> str:
    # Numeric character references make opaque identifiers inert in GFM table cells,
    # including embedded pipes, links, mentions and HTML tags.
    escaped = escape_terminal(value)
    label = "".join(c if c.isalnum() or c in " -" else f"&#{ord(c)};" for c in escaped)
    if label.lstrip(" ").startswith("-"):
        return label.replace("-", "&#45;", 1)
    return label


def render_change(decision: ChangeDecision, *, markdown: bool = False) -> str:
    rule = decision.rule
    label = markdown_label if markdown else escape_terminal
    reasons = decision.reasons
    if markdown:
        reasons = (
            decision.history[-1].reasons(rule, label)
            if rule and decision.history
            else tuple(label(reason) for reason in reasons)
        )
    lines = [f"VERDICT: {decision.verdict} (exit {decision.exit_code})"]
    if rule and decision.history and decision.verdict is not Verdict.ERROR:
        lines.append(scope_line(len(rule.tasks)))
    lines.extend(reasons)
    if rule is None:
        return "\n".join(lines)
    lines.extend(
        [
            f"Rule SHA-256: {decision.rule_sha256}",
            f"Cluster: {rule.cluster}. PASS threshold 40. "
            f"BLOCK threshold {rule.design.block_threshold}.",
        ]
    )
    if not decision.history:
        return "\n".join(lines)
    last = decision.history[-1]
    lines.append(
        f"Evaluated through round {last.round} of {rule.max_rounds}. "
        "Crossings include earlier complete round ends."
    )

    def show(name: str, component: Component) -> None:
        lines.append(f"{name}: wealth {component.wealth}, crossed {component.crossed}.")

    show("Main PASS", last.main_pass)
    show("Main BLOCK", last.main_block)
    if last.floor_pass and last.floor_block:
        show(f"Floor PASS ({rule.floor})", last.floor_pass)
        show(f"Floor BLOCK ({rule.floor})", last.floor_block)
    losses = {t.task_id: t.counts.minus for t in decision.tasks}
    for component in last.critical_block:
        task = component.task_id
        show(f"Critical BLOCK {label(task)} ({losses[task]} losses)", component)
    if rule.critical:
        lines.append("A missing veto is not evidence that the task did not regress.")
    lines.extend(errored_round_flags(decision.history))
    return "\n".join(lines)


def errored_round_flags(history: Sequence[ChangeLook]) -> list[str]:
    from statistics import median

    if not history:
        return []
    lines: list[str] = []
    typical = median(look.errored_pairs for look in history)
    for look in history:
        if look.errored_pairs > 3 * typical:
            lines.append(
                f"Round {look.round} had {look.errored_pairs} errored pairs, more than "
                "three times the campaign median. If these errors reflect dependence "
                "across rounds, the campaign's error bound does not apply."
            )
    return lines


def render_replay(decision: ChangeDecision, *, markdown: bool = False) -> str:
    result = render_change(decision, markdown=markdown)
    if decision.rule is None:
        return result
    rounds = decision.last_round_evaluated if decision.history else 0
    label = markdown_label if markdown else escape_terminal
    warning = task_warning(decision.tasks, rounds, decision.verdict, label)
    return "\n".join([result, *warning, assumptions(decision.rule.cluster)])
