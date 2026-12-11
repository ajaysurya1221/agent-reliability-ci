"""Plan the launch budget of a fresh check-change campaign."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import asdict, dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import TYPE_CHECKING, Literal, NoReturn

from pydantic import ValidationError

from arci.change import ASSUMPTIONS as CAMPAIGN_ASSUMPTIONS
from arci.change import CANCELLATION_LINE, FOREIGN_READERS, campaign_index, silence_broken_pipe
from arci.change_interval import (
    DEFAULT_BLOCK_ABOVE,
    DEFAULT_PASS_BELOW,
    GRID,
    MARGIN_ORDER,
    MAX_PAIRS,
    RULE_SCHEMA,
    UNIT,
    IntervalRule,
    build_rule,
    invalid_rule_text,
    points,
)
from arci.change_rule import ChangeRule, Cluster, Design, RoundState, rate
from arci.importers import OutcomeError, loads_json
from arci.outcome_report import escape_terminal, text
from arci.outcome_schema import OutcomeDecision, OutcomeRule
from arci.outcomes import decide_outcomes, load_registered_rule, rule_sha256
from arci.plan_change_interval import Estimate, Simulator, pair_law, smallest_reaching
from arci.planning import homogeneous_suite_law, projection_work_limit
from arci.schema import Verdict
from arci.stats import wilson
from arci.suite_schedule import arm_order
from arci.suite_schema import SUITE_MAX_PAIRS, parse_rational
from arci.suite_stats import (
    SuitePlanError,
    SuiteRule,
    check_rule_plan,
    default_max_errored_pairs,
    default_max_rounds,
    earliest_block_round,
    earliest_pass_round,
    never_differs_pass_round,
    operating_characteristics,
)

if TYPE_CHECKING:
    from _typeshed import SupportsWrite

Law = tuple[Fraction, Fraction, Fraction]
Direction = Literal["PASS", "BLOCK"]
MAX_RATE_LENGTH = 4000
ALPHA = Fraction(1, 20)
STAKES = (Fraction(1, 4), Fraction(1, 2))
ASSUMPTIONS = (
    "Tasks and rounds are independent, each task has the same joint law "
    "in every round; no errors or hard violations. These are model projections, "
    "not measured live-agent behavior or a guarantee averaged over seeds."
)
PILOT_NOTE = (
    "Every projection assumes future pairs that are error-free, independent and drawn from the "
    "same per-task laws in every round. Add-one smoothing pulls each task toward one third each; "
    "pooling removes the differences between tasks. Neither measures the uncertainty of a small "
    "pilot, nor the selection in a pilot that stopped at a verdict. The pilot campaign cannot "
    "itself become the decision: a decision needs fresh runs under a rule fixed before them."
)
INTERVAL_ASSUMPTIONS = (
    "Planning assumptions: task pairs vary independently within a round, rounds are "
    "independent of one another, every pair has the same three rates, and the mean loss is "
    "the same in every round; no errored pairs. "
    "A loss adds to the pairs that lose: with a share v of differing pairs and a mean loss L, "
    "a pair is a loss with probability v/2 + L and a gain with probability v/2. "
    "If a real loss also removes gains, BLOCK is more likely than shown here. "
    "This is a projection from the stated rates. It is not a measurement and not a guarantee."
)
INTERVAL_OPTIONS = ("--rule", "--block-above", "--pass-below", "--differ", "--loss")
# Bounds `simulations` times the sum of the caps: the rounds of one estimate for each cap.
# A cap needs up to 13 estimates, and a round costs more on a large suite, so this bounds
# the campaigns and not the time.
MAX_SIMULATED_ROUNDS = 2_000_000
# The search for the smallest blocked loss stops at 50 points.
MAX_SEARCHED_LOSS = GRID // 2
# The pinned 95% quantile of arci.stats: the platform's own value can differ in the last bit.
_WILSON_Z_95 = 1.9599639845400536


class _Options(argparse.Namespace):
    tasks: int | None
    pilot: Path | None
    baseline_rate: str | None
    candidate_rate: list[str]
    agreement: str | None
    margin: str | None
    max_rounds: list[list[int]]
    target_verdict: Direction | None
    target_probability: str | None
    format: str
    cluster: Cluster | None
    floor: str | None
    critical: list[str]
    simulations: int | None
    seed: int | None
    rule: str | None
    block_above: str | None
    pass_below: str | None
    differ: str | None
    loss: list[str]


def _cap_list(value: str) -> list[int]:
    return [int(item) for item in value.split(",")]


def _ascii_text(value: str) -> str:
    return value.encode("ascii", "backslashreplace").decode("ascii")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        super().error(_ascii_text(message))

    def print_help(self, file: SupportsWrite[str] | None = None) -> None:
        # argparse can swallow OSError on an unbuffered write.
        output = sys.stdout if file is None else file
        output.write(self.format_help())
        if output is sys.stdout:
            sys.stdout.flush()


class _RateTooLong(Exception):
    """A domain refusal (exit 3), including for an overridden option."""


def _rate_spelling(value: str) -> str:
    if len(value) > MAX_RATE_LENGTH:
        raise _RateTooLong
    return value


def _parser(*, extended: bool = False, interval: bool = False) -> argparse.ArgumentParser:
    parser = _Parser(
        prog="arci plan change",
        description="Project verdict probabilities and launch counts.",
        epilog=(
            "Experimental interval rule: see `arci plan change --rule interval --help`."
            if not interval
            else None
        ),
    )
    parser.add_argument("--tasks", type=int, help="number of registered tasks")
    parser.add_argument(
        "--baseline-rate", type=_rate_spelling, help="assumed baseline pass probability"
    )
    parser.add_argument(
        "--candidate-rate",
        type=_rate_spelling,
        action="append",
        default=[],
        help="repeat up to 4 times",
    )
    parser.add_argument(
        "--agreement", type=_rate_spelling, help="within-pair agreement (default: independent arms)"
    )
    parser.add_argument("--pilot", type=Path, help="finished check-change campaign directory")
    parser.add_argument(
        "--margin", default="1/10", help="allowed loss as a rational (default: 1/10)"
    )
    parser.add_argument(
        "--max-rounds", action="append", type=_cap_list, default=[], metavar="K[,K,...]"
    )
    parser.add_argument("--target-verdict", choices=["PASS", "BLOCK"])
    parser.add_argument(
        "--target-probability", type=_rate_spelling, help="probability to reach (default: 4/5)"
    )
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    # Existing planner invocations, including option abbreviations and help, keep their parser.
    parser.set_defaults(cluster=None, floor=None, critical=[], simulations=None, seed=None)
    if extended:
        parser.add_argument("--cluster", choices=["round"], help="project independent round means")
        parser.add_argument(
            "--floor", type=_rate_spelling, help="registered candidate pass-rate floor"
        )
        parser.add_argument(
            "--critical", action="append", nargs="?", const="", help=argparse.SUPPRESS
        )
        parser.add_argument("--simulations", type=int, help="Monte Carlo campaigns (default 20000)")
        parser.add_argument("--seed", type=int, help="Monte Carlo seed (default 25)")
    parser.set_defaults(rule=None, block_above=None, pass_below=None, differ=None, loss=[])
    if interval:
        # An explicit --margin is refused with this rule, so it must be told from the default.
        parser.set_defaults(margin=None)
        parser.add_argument(
            "--rule", choices=("interval",), help="experimental: plan for the interval rule"
        )
        parser.add_argument(
            "--block-above",
            type=_rate_spelling,
            help="with --rule interval: BLOCK above this mean loss (default 1/50)",
        )
        parser.add_argument(
            "--pass-below",
            type=_rate_spelling,
            help="with --rule interval: PASS below this mean loss (default 1/20)",
        )
        parser.add_argument(
            "--differ",
            type=_rate_spelling,
            help="with --rule interval: share of task pairs that differ between two runs "
            "of one setup",
        )
        parser.add_argument(
            "--loss",
            type=_rate_spelling,
            action="append",
            default=[],
            help="with --rule interval: a true mean loss to project; repeat up to 4 times",
        )
    return parser


def _file(path: Path) -> Path:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or non-regular campaign file: {path}")
    return path


def _complete_transcript(transcript: str, root: Path, fmt: str, decision: OutcomeDecision) -> bool:
    verdict = f"VERDICT: {decision.verdict} (exit {decision.exit_code})"
    lines = transcript.split("\n")
    if [line for line in lines if line.startswith("VERDICT:")] != [verdict]:
        return False
    if CANCELLATION_LINE in lines:
        return False
    footer = f"\n{CAMPAIGN_ASSUMPTIONS}\nFiles in {escape_terminal(str(root))}:\n"
    _, marker, index = transcript.split(verdict + "\n", 1)[-1].partition(footer)
    if not marker or not index.endswith("\n"):
        return False
    entries = index[:-1].split("\n")
    if entries != campaign_index(root, fmt):
        return False

    # Required launch evidence must also survive deletion from both disk and index.
    suffix = "xml" if fmt == "junit" else fmt
    snapshot = "jsonl" if fmt in FOREIGN_READERS else suffix
    original = "json" if fmt in FOREIGN_READERS else suffix
    required = [Path(name) for name in ("plan.json", "rule.yaml", "rule.sha256", "verdict.txt")]
    for number in range(decision.last_round_evaluated + 1):
        folder = Path(f"round-{number:03d}" if number else "discovery")
        if number:
            required.append(folder / "decision.json")
        for arm in ("baseline", "candidate") if number else ("baseline",):
            for ext in (original, f"snapshot.{snapshot}", "exit", "stdout", "stderr"):
                required.append(folder / f"{arm}.{ext}")
    return all((root / path).is_file() for path in required)


def _pilot(root: Path) -> OutcomeDecision:
    # check-change seals absolute snapshot paths. Never open a path supplied by a decision.
    root = root.absolute()
    rule_path = _file(root / "rule.yaml")
    try:
        rule = load_registered_rule(rule_path)
    except OutcomeError as exc:
        # Only schema-owned names may reach stderr. YAML diagnostics, extra
        # keys and rejected field values may all contain private input.
        reason = str(exc).removeprefix(text("E15", reason=""))
        reason = reason.removeprefix(invalid_rule_text(""))
        if reason.startswith("unknown rule fields:"):
            raise ValueError("rule.<extra field>: unknown rule field") from None
        field = reason.partition(" ")[0].removesuffix(":")
        known = OutcomeRule.model_fields.keys() | IntervalRule.model_fields.keys()
        location = field if field in known else "<root>"
        raise ValueError(f"rule.{location}: invalid campaign rule") from None
    if isinstance(rule, IntervalRule):
        # Record 0030: projection for the interval rule is not part of that record.
        raise ValueError("pilot projection is not available for the interval rule")
    if isinstance(rule, ChangeRule):
        raise ValueError("pilot projection is not available for rule v2")
    digest = rule_sha256(rule)
    plan = loads_json(_file(root / "plan.json").read_text(encoding="utf-8-sig"))
    if not isinstance(plan, dict) or (
        _file(root / "rule.sha256").read_text().strip() != digest
        or plan.get("rule_sha256") != digest
        or plan.get("tasks") != list(rule.tasks)
        or plan.get("margin") != rule.margin
        or type(plan.get("max_rounds")) is not int
        or plan["max_rounds"] != rule.max_rounds
        or plan.get("arm_order")
        != [list(arm_order(digest, 0, r)) for r in range(1, rule.max_rounds + 1)]
    ):
        raise ValueError("campaign registration files disagree")
    if not rule.fixed_before_runs:
        raise ValueError("pilot rule must have fixed_before_runs: true")
    fmt = plan.get("format")
    if fmt in ("promptfoo", "claude-plugin-eval") and plan.get("scored_format") == "jsonl":
        fmt = "jsonl"
    if fmt not in ("csv", "jsonl", "junit"):
        raise ValueError("unsupported pilot snapshot format")
    extension = "xml" if fmt == "junit" else fmt
    directories = list(root.glob("round-*"))
    numbers: list[int] = []
    for directory in directories:
        match = re.fullmatch(r"round-([0-9]+)", directory.name)
        if not match or directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"invalid pilot round directory: {directory.name}")
        number = int(match[1])
        if directory.name != f"round-{number:03d}":
            raise ValueError(f"invalid pilot round directory: {directory.name}")
        numbers.append(number)
    if sorted(numbers) != list(range(1, len(numbers) + 1)) or len(numbers) > rule.max_rounds:
        raise ValueError("pilot rounds must be contiguous from 1 and within the registered cap")

    baseline: list[Path] = []
    candidate: list[Path] = []
    predecessor = None
    previous_digest = None
    last = None
    for number in range(1, len(numbers) + 1):
        directory = root / f"round-{number:03d}"
        decision_path = _file(directory / "decision.json")
        try:
            last = OutcomeDecision.model_validate(
                loads_json(decision_path.read_text(encoding="utf-8-sig"))
            )
        except ValidationError as exc:
            error = exc.errors(include_url=False, include_input=False, include_context=False)[0]
            loc = error["loc"]
            if error["type"] == "extra_forbidden":
                loc = (*loc[:-1], "<extra field>")
            location = ".".join(map(str, loc)) or "<root>"
            raise ValueError(f"round {number}: decision.{location}: {error['type']}") from None
        if not last.validate_seal():
            raise ValueError(f"round {number}: invalid decision seal")
        if last.previous_sha256 != previous_digest:
            raise ValueError(f"round {number}: wrong predecessor")
        if (last.rule_sha256, last.rounds_supplied, last.last_round_evaluated) != (
            digest,
            number,
            number,
        ):
            raise ValueError(f"round {number}: wrong rule or evaluated prefix")
        if number == 1:
            # A relative argument containing ".." or a symlink can denote the
            # original directory under a different spelling. Both candidate roots
            # come from the caller. Compare spellings without opening a recorded path.
            canonical = root.resolve()
            local = canonical / directory.name / f"baseline.snapshot.{extension}"
            if any(item.path == str(local) for item in last.inputs):
                root = canonical
                directory = root / directory.name
        baseline.append(_file(directory / f"baseline.snapshot.{extension}"))
        candidate.append(_file(directory / f"candidate.snapshot.{extension}"))
        replay = decide_outcomes(rule_path, baseline, candidate, fmt=fmt, previous=predecessor)
        if replay != last:
            raise ValueError(f"round {number}: decision differs from local snapshot replay")
        if number < len(numbers) and last.verdict != Verdict.INCONCLUSIVE:
            raise ValueError(f"round {number}: later round after a terminal verdict")
        predecessor, previous_digest = decision_path, last.record_sha256

    if last is None or last.last_round_evaluated < 2:
        raise ValueError("a pilot needs at least two evaluated rounds")
    if last.verdict == Verdict.ERROR or (
        last.verdict == Verdict.INCONCLUSIVE and last.last_round_evaluated != rule.max_rounds
    ):
        raise ValueError("pilot did not finish with a usable verdict at a registered stop")
    transcript = _file(root / "verdict.txt").read_text(encoding="utf-8")
    if not _complete_transcript(transcript, root, plan["format"], last):
        raise ValueError("pilot transcript does not confirm the final decision")
    return last


@dataclass(frozen=True)
class _Model:
    label: str
    laws: tuple[Law, ...]
    description: str


def _pilot_models(pilot: OutcomeDecision) -> list[_Model]:
    plugin: list[Law] = []
    smooth: list[Law] = []
    minus = zero = plus = 0
    for task in pilot.tasks:
        c = task.counts
        s = c.minus + c.zero + c.plus
        minus += c.minus
        zero += c.zero
        plus += c.plus
        if s:
            plugin.append((Fraction(c.minus, s), Fraction(c.zero, s), Fraction(c.plus, s)))
        smooth.append(
            (Fraction(c.minus + 1, s + 3), Fraction(c.zero + 1, s + 3), Fraction(c.plus + 1, s + 3))
        )
    total = minus + zero + plus
    pooled = (
        ((Fraction(minus, total), Fraction(zero, total), Fraction(plus, total)),) if total else ()
    )
    return [
        _Model(
            "plug-in", tuple(plugin) if len(plugin) == len(smooth) else (), "observed per-task laws"
        ),
        _Model("add-one", tuple(smooth), "one observation added to each outcome per task"),
        _Model("pooled", pooled, "observed-pair-weighted homogeneous scenario"),
    ]


def _probability(value: str) -> Fraction:
    try:
        probability = Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"invalid probability: {value}") from None
    if not 0 <= probability <= 1:
        raise ValueError(f"probability outside [0, 1]: {value}")
    return probability


def _rate_label(rate: Fraction, source: str) -> str:
    # Scientific input may expand to thousands of digits in fraction form.
    return source if rate.denominator.bit_length() > 128 else str(rate)


def _exact_fraction(value: Fraction) -> str:
    # Decimal(int) is exact even beyond Python's int-to-string digit limit.
    try:
        return str(value)
    except ValueError:
        return f"{Decimal(value.numerator)}/{Decimal(value.denominator)}"


def _scenario_models(options: _Options) -> list[_Model]:
    if options.baseline_rate is None or not options.candidate_rate:
        raise ValueError("supply --baseline-rate and --candidate-rate, or --pilot")
    if len(options.candidate_rate) > 4:
        raise ValueError("at most 4 candidate rates are supported")
    p = _probability(options.baseline_rate)
    baseline_label = _rate_label(p, options.baseline_rate)
    models: list[_Model] = []
    for candidate in options.candidate_rate:
        q = _probability(candidate)
        if options.agreement is None:
            minus, plus = p * (1 - q), (1 - p) * q
            law = (minus, 1 - minus - plus, plus)
            description = "independent arms"
        else:
            law = homogeneous_suite_law(options.baseline_rate, candidate, options.agreement)
            description = f"agreement {_rate_label(law[1], options.agreement)}"
        models.append(
            _Model(
                f"baseline {baseline_label}, candidate {_rate_label(q, candidate)}",
                (law,),
                description,
            )
        )
    return models


def _rule(n: int, margin: Fraction, cap: int) -> SuiteRule:
    return SuiteRule(ALPHA, margin, STAKES, n, cap, default_max_errored_pairs(n, cap))


@dataclass
class _Row:
    cap: int
    max_launches: int
    floors: dict[str, int | None]
    status: str
    PASS: Fraction | None = None
    BLOCK: Fraction | None = None
    INCONCLUSIVE: Fraction | None = None
    expected_launches: Fraction | None = None


def _row(rule: SuiteRule, laws: tuple[Law, ...]) -> _Row:
    if len(laws) == 1:
        laws = laws * rule.n_cells
    limit = projection_work_limit(laws, rule)
    row = _Row(
        rule.max_rounds,
        1 + 2 * rule.max_rounds,
        {
            "earliest_pass_round": earliest_pass_round(rule),
            "earliest_block_round": earliest_block_round(rule),
            "never_differs_pass_round": never_differs_pass_round(rule),
        },
        limit or "exact projection",
    )
    if limit is None:
        oc = operating_characteristics(laws, rule)
        row.PASS, row.BLOCK, row.INCONCLUSIVE = oc.p_pass, oc.p_block, oc.p_inconclusive
        row.expected_launches = 1 + 2 * oc.expected_pairs / rule.n_cells
    return row


@dataclass
class _Estimate(_Row):
    wilson_95: dict[str, tuple[float, float]] | None = None


def _simulate(
    rules: list[SuiteRule],
    design: Design,
    law: Law,
    candidate: Fraction,
    simulations: int,
    seed: int,
) -> list[_Row]:
    """One independent path per replication supplies all listed caps at shared round ends."""
    if not rules:
        return []
    minus, _, plus = law
    both = candidate - plus
    den = math.lcm(minus.denominator, plus.denominator, both.denominator)
    loss, gain, tied_pass = (int(mass * den) for mass in (minus, plus, both))
    # One integer draw identifies all four joint outcomes, including both kinds of tie.
    gain += loss
    tied_pass += gain
    rng = Random(seed)
    cap = max(rule.max_rounds for rule in rules)
    stops: dict[tuple[int, Verdict], int] = {}
    for _ in range(simulations):
        state = RoundState(design)
        for r in range(1, cap + 1):
            losses = gains = successes = 0
            if den == 1:
                losses = design.n * loss
                gains = design.n * (gain - loss)
                successes = design.n * (tied_pass - loss)
            else:
                for _task in range(design.n):
                    draw = rng.randrange(den)
                    if draw < loss:
                        losses += 1
                    elif draw < gain:
                        gains += 1
                        successes += 1
                    elif draw < tied_pass:
                        successes += 1
            verdict = state.advance(losses, gains, successes, 0, {}, 0)
            if verdict is not Verdict.INCONCLUSIVE or r == cap:
                key = (r, verdict)
                stops[key] = stops.get(key, 0) + 1
                break
    rows: list[_Row] = []
    for rule in rules:
        k = rule.max_rounds
        outcomes = {v: 0 for v in (Verdict.PASS, Verdict.BLOCK, Verdict.INCONCLUSIVE)}
        launches = 0
        for (r, v), count in stops.items():
            outcomes[v if r <= k else Verdict.INCONCLUSIVE] += count
            launches += count * (1 + 2 * min(r, k))
        intervals: dict[str, tuple[float, float]] = {}
        for v, count in outcomes.items():
            lo, hi = wilson(count, simulations)
            intervals[v.value] = (0.0 if count == 0 else lo, 1.0 if count == simulations else hi)
        rows.append(
            _Estimate(
                k,
                1 + 2 * k,
                design.floors(k),
                "estimated",
                Fraction(outcomes[Verdict.PASS], simulations),
                Fraction(outcomes[Verdict.BLOCK], simulations),
                Fraction(outcomes[Verdict.INCONCLUSIVE], simulations),
                Fraction(launches, simulations),
                intervals,
            )
        )
    return rows


@dataclass(frozen=True)
class _Target:
    status: str
    cap: int | None
    message: str


def _target(rows: list[_Row], verdict: Direction, probability: Fraction, label: str) -> _Target:
    threshold = f"P({verdict}) >= {label}"
    for row in sorted(rows, key=lambda row: row.cap):
        if isinstance(row, _Estimate) and row.wilson_95:
            lo, hi = row.wilson_95[verdict]
            if lo >= probability:
                return _Target(
                    "met", row.cap, f"Estimated target met at cap {row.cap} (95% Wilson interval)."
                )
            if hi >= probability:
                return _Target(
                    "undetermined",
                    None,
                    f"Undetermined at cap {row.cap}: the 95% Wilson interval includes {label}.",
                )
            continue
        value = row.PASS if verdict == "PASS" else row.BLOCK
        if value is None:
            return _Target(
                "undetermined", None, f"Target undetermined: cap {row.cap} was not enumerated."
            )
        if value >= probability:
            return _Target(
                "reached", row.cap, f"Smallest listed cap reaching {threshold}: {row.cap}."
            )
    if not rows:
        return _Target("undetermined", None, "Target undetermined: no registrable cap was tried.")
    if isinstance(rows[0], _Estimate):
        return _Target(
            "not met",
            None,
            "Target not met: every estimated 95% Wilson interval is below the target.",
        )
    largest = max(row.max_launches for row in rows)
    return _Target(
        "not reached",
        None,
        f"No listed cap reaches {threshold} under this scenario; "
        f"the largest tried needs at most {largest} launches.",
    )


@dataclass
class _Scenario:
    label: str
    description: str
    laws: tuple[Law, ...] | None
    rows: list[_Row]
    target: _Target | None
    refusal: str | None


@dataclass(frozen=True)
class _Plan:
    schema: str
    rule: dict[str, object]
    mode: str
    scenarios: list[_Scenario]
    refused_caps: list[dict[str, object]]
    target: dict[str, object] | None
    assumptions: str
    margin_line: str
    pilot_note: str | None
    pilot_counts: list[dict[str, object]]


def _plan(options: _Options) -> _Plan:
    if options.critical:
        raise ValueError(
            "critical tasks are not projected: full-gate verdict probabilities "
            "would be wrong without them"
        )
    estimate = options.cluster is not None or options.floor is not None
    if not estimate and (options.simulations is not None or options.seed is not None):
        raise ValueError("--simulations and --seed require --cluster round or --floor")
    simulations = 20000 if options.simulations is None else options.simulations
    seed = 25 if options.seed is None else options.seed
    if simulations < 1:
        raise ValueError("--simulations must be positive")
    floor = rate(options.floor, "floor") if options.floor is not None else None
    n = options.tasks
    if n is not None and n < 1:
        raise ValueError("--tasks must be positive")
    pilot = None
    if options.pilot is not None:
        if (
            options.baseline_rate is not None
            or options.candidate_rate
            or options.agreement is not None
        ):
            raise ValueError("--pilot cannot be combined with rate or agreement options")
        if estimate:
            raise ValueError("pilot projection is not available for rule v2")
        pilot = _pilot(options.pilot)
        if n is not None and n != len(pilot.tasks):
            raise ValueError("--tasks differs from the pilot inventory")
        n = len(pilot.tasks)
        models = _pilot_models(pilot)
    else:
        if n is None:
            raise ValueError("scenario mode requires --tasks")
        models = _scenario_models(options)

    # Only the parser of the interval mode leaves the margin unset, and it never comes here.
    margin = parse_rational("1/10" if options.margin is None else options.margin)
    if not 0 < margin < 1:
        raise ValueError("--margin must be in (0, 1)")
    min_pairs = never_differs_pass_round(_rule(1, margin, SUITE_MAX_PAIRS))
    if min_pairs is None:
        raise ValueError(
            "--margin cannot establish PASS with all ties within 100000 registered pairs"
        )
    caps = [k for group in options.max_rounds for k in group] or [
        max(
            default_max_rounds(n),
            min_pairs if options.cluster == "round" else (min_pairs + n - 1) // n,
        )
    ]
    if len(caps) > 8 or min(caps) < 1:
        raise ValueError("supply at most 8 caps, each at least 1")
    target_source = "4/5" if options.target_probability is None else options.target_probability
    probability = _probability(target_source)
    target_label = _rate_label(probability, target_source)
    if probability == 0 or (
        options.target_probability is not None and options.target_verdict is None
    ):
        raise ValueError("--target-probability needs --target-verdict and a value in (0, 1]")

    design = Design(n, margin, options.cluster or "none", floor)
    rules: list[SuiteRule] = []
    refused: list[dict[str, object]] = []
    for cap in caps:
        try:
            if n * cap > SUITE_MAX_PAIRS:
                raise SuitePlanError("registered pairs exceed 100000")
            rule = _rule(n, margin, cap)
            if estimate:
                design.check_plan(cap, rule.max_errored_pairs)
            else:
                check_rule_plan(rule)
        except SuitePlanError as exc:
            refused.append({"cap": cap, "message": str(exc)})
        else:
            rules.append(rule)

    scenarios: list[_Scenario] = []
    if (
        estimate
        and simulations * n * max((r.max_rounds for r in rules), default=0) * len(models)
        > 200_000_000
    ):
        raise ValueError("projection exceeds 200000000 simulated pairs")
    for i, model in enumerate(models):
        if estimate:
            rows = _simulate(
                rules,
                design,
                model.laws[0],
                _probability(options.candidate_rate[i]),
                simulations,
                seed,
            )
        else:
            rows = [_row(rule, model.laws) for rule in rules] if model.laws else []
        target = (
            _target(rows, options.target_verdict, probability, target_label)
            if options.target_verdict and model.laws
            else None
        )
        refusal = None if model.laws else "no observed pairs for estimating the law (s = 0)"
        # Beyond the projection's denominator limit, even printing a derived law
        # can expand a short exponent into thousands of digits. Its input rates
        # and agreement remain available in the scenario label and description.
        oversized = any(
            math.lcm(*(p.denominator for p in law)).bit_length() > 8192 for law in model.laws
        )
        laws = None if oversized else model.laws
        scenarios.append(_Scenario(model.label, model.description, laws, rows, target, refusal))
    points = 100 * margin
    rule_info: dict[str, object] = dict(
        alpha=ALPHA, margin=margin, stakes=STAKES, n_tasks=n, caps=caps
    )
    if estimate:
        rule_info.update(
            cluster=design.cluster,
            floor=floor,
            seed=seed,
            simulations=simulations,
            pass_threshold=40,
            block_threshold=design.block_threshold,
        )
    return _Plan(
        "arci.plan.change.v2" if estimate else "arci.plan.change.v1",
        rule_info,
        "pilot" if pilot else "scenario",
        scenarios,
        refused,
        dict(verdict=options.target_verdict, probability=target_label)
        if options.target_verdict
        else None,
        ASSUMPTIONS,
        f"PASS under this rule supports a mean loss in pass probability strictly below {points} "
        "percentage points across the registered tasks, at the stated error rate. "
        f"A loss of exactly {points} or more counts as a wrong PASS. "
        "A smaller loss can end in PASS.",
        PILOT_NOTE if pilot else None,
        [
            dict(task_id=t.task_id, errored=t.counts.errored, s=t.pairs - t.counts.errored)
            for t in pilot.tasks
        ]
        if pilot
        else [],
    )


def _decimal(value: Fraction | None) -> str:
    if value is None:
        return "n/a"
    units, digits = divmod(value.numerator * 1_000_000 // value.denominator, 1_000_000)
    return "<0.000001 (positive)" if value and not (units or digits) else f"{units}.{digits:06d}"


def _markdown(plan: _Plan) -> str:
    lines = [
        "# Change plan",
        "",
        f"{plan.rule['n_tasks']} tasks, alpha {ALPHA}, margin {plan.rule['margin']}.",
        "",
        plan.margin_line,
        "",
        plan.assumptions,
    ]
    if plan.schema == "arci.plan.change.v2":
        lines.extend(
            [
                "",
                f"Estimated from {plan.rule['simulations']} campaigns, seed {plan.rule['seed']}. "
                "Each probability includes its 95% Wilson interval.",
                f"Cluster {plan.rule['cluster']}, floor {plan.rule['floor']}. "
                f"PASS threshold 40. BLOCK threshold {plan.rule['block_threshold']}.",
                "With a floor, the all-ties PASS round assumes both arms always pass.",
            ]
        )
    if plan.pilot_note:
        lines.extend(["", plan.pilot_note, "", "Pilot pairs by task (s excludes errored pairs):"])
        lines.extend(
            f"- {escape_terminal(str(t['task_id']))}: s={t['s']}, errored={t['errored']}"
            for t in plan.pilot_counts
        )
    for refused in plan.refused_caps:
        lines.extend(["", f"Refused cap {refused['cap']}: {refused['message']}"])
    lines.extend(["", "Decimals are truncated to six places. Floors are round numbers."])
    for scenario in plan.scenarios:
        lines.extend(["", f"## {scenario.label}", "", scenario.description])
        if scenario.refusal:
            lines.append(f"Refused: {scenario.refusal}")
        if scenario.rows:
            lines.extend(
                [
                    "",
                    "| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | "
                    "Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |",
                    "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
                ]
            )
        for row in scenario.rows:
            cells = [
                str(row.cap),
                *map(_decimal, (row.PASS, row.BLOCK, row.INCONCLUSIVE, row.expected_launches)),
                str(row.max_launches),
                *(str(v) if v is not None else "n/a" for v in row.floors.values()),
                row.status,
            ]
            if isinstance(row, _Estimate) and row.wilson_95:
                for i, key in enumerate(("PASS", "BLOCK", "INCONCLUSIVE"), 1):
                    lo, hi = row.wilson_95[key]
                    cells[i] += f" estimated [{lo:.6f}, {hi:.6f}]"
            lines.append("| " + " | ".join(cells) + " |")
        if scenario.target:
            lines.extend(["", scenario.target.message])
    return _ascii_text("\n".join(lines))


# --- interval rule (record 0031) ---------------------------------------------------


@dataclass(frozen=True)
class _IntervalRow:
    cap: int
    stake_64ths: int
    PASS: Fraction
    BLOCK: Fraction
    INCONCLUSIVE: Fraction
    wilson_95: dict[str, tuple[float, float]]
    mean_rounds: Fraction
    mean_task_runs: Fraction
    max_task_runs: int
    floors: dict[str, int | None]


@dataclass(frozen=True)
class _IntervalScenario:
    label: str
    loss: Fraction
    law: tuple[Fraction, Fraction, Fraction]
    rows: list[_IntervalRow]


@dataclass(frozen=True)
class _Catch:
    cap: int
    status: Literal["found", "not found", "not searched"]
    loss: Fraction | None
    block_at_loss: Fraction | None
    block_half_a_point_below: Fraction | None
    pass_without_loss: Fraction
    message: str


@dataclass(frozen=True)
class _IntervalPlan:
    schema: str
    rule: dict[str, object]
    mode: str
    differ: Fraction
    scenarios: list[_IntervalScenario]
    catch: list[_Catch]
    refused_caps: list[dict[str, object]]
    target: dict[str, object]
    searched_losses: tuple[Fraction, Fraction] | None
    assumptions: str


def _wilson_95(count: int, n: int) -> tuple[float, float]:
    """The 95% Wilson interval, for display, with the formula and quantile of arci.stats.

    arci.stats.wilson takes at most 10000 trials, and the default here is 20000 campaigns.
    """
    z_squared = _WILSON_Z_95 * _WILSON_Z_95
    share = count / n
    denominator = 1.0 + z_squared / n
    centre = (share + z_squared / (2.0 * n)) / denominator
    radius = (
        _WILSON_Z_95
        * math.sqrt(share * (1.0 - share) / n + z_squared / (4.0 * n * n))
        / denominator
    )
    return 0.0 if count == 0 else centre - radius, 1.0 if count == n else centre + radius


def _interval_rate(value: str, name: str) -> Fraction:
    try:
        return rate(value, name, zero=True)
    except ValueError as exc:
        if str(exc).startswith(f"--{name} "):
            raise
        raise ValueError(
            f"--{name} needs a numerator and a denominator of at most 7 digits"
        ) from None


def _interval_margins(block_above: str | None, pass_below: str | None) -> tuple[str, str]:
    """The two margins, refused with the messages of check-change."""
    margins = (
        DEFAULT_BLOCK_ABOVE if block_above is None else block_above,
        DEFAULT_PASS_BELOW if pass_below is None else pass_below,
    )
    try:
        # One task and one round stand in for the plan: only the margins are checked here.
        build_rule("plan", ("task",), 1, block_above=margins[0], pass_below=margins[1])
    except ValueError as exc:
        if str(exc) != MARGIN_ORDER or (block_above is None) == (pass_below is None):
            raise
        if block_above is None:
            raise ValueError(
                f"--pass-below must be above the default --block-above {DEFAULT_BLOCK_ABOVE}"
            ) from None
        raise ValueError(
            f"--block-above must be below the default --pass-below {DEFAULT_PASS_BELOW}"
        ) from None
    return margins


def _loss_points(loss: Fraction) -> str:
    on_grid = loss * GRID
    if on_grid.denominator == 1:
        return f"{points(on_grid.numerator)} points"
    return f"{loss} of all pairs"


def _times(probability: Fraction, label: str) -> str:
    if probability == 1:
        return "in every simulated campaign"
    if probability.denominator <= 100:
        times = "time" if probability.numerator == 1 else "times"
        return f"about {probability.numerator} {times} in {probability.denominator}"
    return f"with an estimated probability of at least {label}"


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _share(count: int, total: int) -> str:
    if count == 0:
        return "none"
    if count == total:
        return "all"
    percent = (200 * count + total) // (2 * total)
    if percent == 0:
        return "less than 1%"
    if percent == 100:
        return "more than 99%"
    return f"about {percent}%"


def _interval_row(
    rule: IntervalRule, floors: dict[str, int | None], estimate: Estimate
) -> _IntervalRow:
    n, runs = len(rule.tasks), estimate.simulations
    mean_rounds = Fraction(estimate.rounds, runs)
    counts = dict(PASS=estimate.passes, BLOCK=estimate.blocks, INCONCLUSIVE=estimate.inconclusive)
    return _IntervalRow(
        rule.max_rounds,
        rule.stake_64ths,
        Fraction(estimate.passes, runs),
        Fraction(estimate.blocks, runs),
        Fraction(estimate.inconclusive, runs),
        {verdict: _wilson_95(count, runs) for verdict, count in counts.items()},
        mean_rounds,
        n * (1 + 2 * mean_rounds),
        n * (1 + 2 * rule.max_rounds),
        floors,
    )


def _interval_cap(
    rule: IntervalRule,
    differ: Fraction,
    losses: list[Fraction],
    target: tuple[Fraction, str],
    searched: tuple[int, int],
    simulations: int,
    seed: int,
) -> tuple[list[_IntervalRow], _Catch]:
    """The rows of one cap, one for each loss, and what the cap can catch."""
    simulator = Simulator(rule, simulations, seed)
    estimates: dict[Fraction, Estimate] = {}

    def at(loss: Fraction) -> Estimate:
        if loss not in estimates:
            estimates[loss] = simulator.estimate(pair_law(differ, loss))
        return estimates[loss]

    def blocked(j: int) -> Fraction:
        return Fraction(at(Fraction(j, GRID)).blocks, simulations)

    floors = rule.floors()
    rows = [_interval_row(rule, floors, at(loss)) for loss in losses]
    first_j, last_j = searched
    n, cap = len(rule.tasks), rule.max_rounds
    budget = f"With {_count(n, 'task')} and {_count(cap, 'round')}"
    calm = at(Fraction(0))
    ending = (
        f"With no loss it ends PASS in {_share(calm.passes, simulations)} of the "
        "simulated campaigns."
    )
    if first_j > last_j:
        margin = f"the block margin of {points(rule.block_above_j)} points"
        if first_j > MAX_SEARCHED_LOSS:
            limit = points(MAX_SEARCHED_LOSS)
            reason = f"{margin} is not below the {limit} points where the search stops"
        else:
            reason = (
                f"with a share {differ} of differing pairs no loss above {margin} is "
                "possible in steps of half a point"
            )
        return rows, _Catch(
            cap,
            "not searched",
            None,
            None,
            None,
            Fraction(calm.passes, simulations),
            f"{budget} no loss was searched: {reason}. {ending}",
        )
    found = smallest_reaching(lambda j: at(Fraction(j, GRID)).reaches(target[0]), first_j, last_j)
    times = _times(*target)
    if found is None:
        message = f"{budget} no loss up to {points(last_j)} points is blocked {times}. {ending}"
        return rows, _Catch(
            cap, "not found", None, None, None, Fraction(calm.passes, simulations), message
        )
    message = (
        f"{budget} this plan blocks a loss of {points(found)} points or more {times}. "
        f"A smaller loss is blocked less often. {ending}"
    )
    return rows, _Catch(
        cap,
        "found",
        Fraction(found, GRID),
        blocked(found),
        blocked(found - 1) if found > first_j else None,
        Fraction(calm.passes, simulations),
        message,
    )


def _interval_plan(options: _Options) -> _IntervalPlan:
    if options.rule is None:
        given = [
            name
            for name, used in (
                ("--block-above", options.block_above is not None),
                ("--pass-below", options.pass_below is not None),
                ("--differ", options.differ is not None),
                ("--loss", bool(options.loss)),
            )
            if used
        ]
        verb = "require" if len(given) > 1 else "requires"
        # Two names read as in check-change: "--block-above and --pass-below require ...".
        names = " and ".join([", ".join(given[:-1]), given[-1]] if len(given) > 1 else given)
        raise ValueError(f"{names} {verb} --rule interval")
    if options.pilot is not None:
        raise ValueError("pilot projection is not available for the interval rule")
    refused_options = [
        name
        for name, used in (
            ("--margin", options.margin is not None),
            ("--baseline-rate", options.baseline_rate is not None),
            ("--candidate-rate", bool(options.candidate_rate)),
            ("--agreement", options.agreement is not None),
            ("--cluster", options.cluster is not None),
            ("--floor", options.floor is not None),
            ("--critical", bool(options.critical)),
            ("--target-verdict PASS", options.target_verdict == "PASS"),
        )
        if used
    ]
    if refused_options:
        raise ValueError(f"--rule interval cannot be combined with {', '.join(refused_options)}")
    n = options.tasks
    if n is None:
        raise ValueError("--rule interval requires --tasks")
    if n < 1:
        raise ValueError("--tasks must be positive")
    caps = [k for group in options.max_rounds for k in group]
    if not caps:
        raise ValueError("--rule interval requires --max-rounds")
    if len(caps) > 8 or min(caps) < 1:
        raise ValueError("supply at most 8 caps, each at least 1")
    if options.differ is None:
        raise ValueError("--rule interval requires --differ")
    differ = _interval_rate(options.differ, "differ")
    if len(options.loss) > 4:
        raise ValueError("at most 4 losses are supported")
    losses = [Fraction(0)]
    for spelling in options.loss:
        loss = _interval_rate(spelling, "loss")
        if differ + loss > 1:
            raise ValueError("--differ plus --loss must be at most 1")
        if loss not in losses:
            losses.append(loss)
    target_source = "4/5" if options.target_probability is None else options.target_probability
    target = _probability(target_source)
    target_label = _rate_label(target, target_source)
    if target == 0:
        raise ValueError("--target-probability must be in (0, 1]")
    simulations = 20000 if options.simulations is None else options.simulations
    seed = 25 if options.seed is None else options.seed
    if simulations < 1:
        raise ValueError("--simulations must be positive")
    margins = _interval_margins(options.block_above, options.pass_below)
    if n > MAX_PAIRS:
        raise ValueError(f"registered pairs exceed {MAX_PAIRS}")

    names = tuple(f"task-{i}" for i in range(n))
    rules: list[IntervalRule] = []
    refused: list[dict[str, object]] = []
    for cap in caps:
        try:
            rule = build_rule("plan", names, cap, block_above=margins[0], pass_below=margins[1])
            rule.check_plan()
        except ValueError as exc:
            refused.append({"cap": cap, "message": str(exc)})
        else:
            rules.append(rule)
    if simulations * sum(rule.max_rounds for rule in rules) > MAX_SIMULATED_ROUNDS:
        raise ValueError(
            f"--simulations times the sum of the caps exceeds {MAX_SIMULATED_ROUNDS}: "
            "lower --simulations or give fewer or smaller caps"
        )

    block_j, pass_j = (int(Fraction(margin) * GRID) for margin in margins)
    # Losses at or below the block margin are not meant to be blocked.
    first_j = block_j + 1
    last_j = min(MAX_SEARCHED_LOSS, int((1 - differ) * GRID))
    scenarios = [
        _IntervalScenario(
            "No change" if loss == 0 else f"Mean loss {_loss_points(loss)}",
            loss,
            pair_law(differ, loss),
            [],
        )
        for loss in losses
    ]
    catches: list[_Catch] = []
    for rule in rules:
        rows, catch = _interval_cap(
            rule, differ, losses, (target, target_label), (first_j, last_j), simulations, seed
        )
        for scenario, row in zip(scenarios, rows, strict=True):
            scenario.rows.append(row)
        catches.append(catch)
    return _IntervalPlan(
        "arci.plan.change.v3",
        dict(
            schema_version=RULE_SCHEMA,
            alpha=ALPHA,
            block_above=Fraction(margins[0]),
            pass_below=Fraction(margins[1]),
            block_above_j=block_j,
            pass_below_j=pass_j,
            n_tasks=n,
            caps=caps,
            seed=seed,
            simulations=simulations,
        ),
        "scenario",
        differ,
        scenarios,
        catches,
        refused,
        dict(verdict="BLOCK", probability=target_label),
        (Fraction(first_j, GRID), Fraction(last_j, GRID)) if first_j <= last_j else None,
        INTERVAL_ASSUMPTIONS,
    )


def _interval_markdown(plan: _IntervalPlan) -> str:
    n = plan.rule["n_tasks"]
    block_j, pass_j = plan.rule["block_above_j"], plan.rule["pass_below_j"]
    assert isinstance(n, int) and isinstance(block_j, int) and isinstance(pass_j, int)
    tasks = _count(n, "task")
    lines = [
        "# Change plan: interval rule",
        "",
        f"{tasks}. Experimental interval rule ({RULE_SCHEMA}): block above "
        f"{points(block_j)} points, pass below {points(pass_j)} points.",
        "The stake is fixed by the tasks and the round cap, so each cap is its own rule.",
        "",
        f"Stated share of task pairs that differ between two runs of one setup: {plan.differ}.",
        "",
        plan.assumptions,
        "",
        f"Estimated from {plan.rule['simulations']} campaigns for each row, seed "
        f"{plan.rule['seed']}. Each probability includes its 95% Wilson interval.",
        "Decimals are truncated to six places. Floors are round numbers.",
        "Task runs count one discovery launch and two launches for each round. "
        f"Each launch runs {tasks}.",
    ]
    for refused in plan.refused_caps:
        lines.extend(["", f"Refused cap {refused['cap']}: {refused['message']}"])
    if plan.catch:
        lines.extend(["", "## What each cap can catch", ""])
        target = f"Target: BLOCK with probability at least {plan.target['probability']}."
        if plan.searched_losses:
            low, high = (points(int(loss * GRID)) for loss in plan.searched_losses)
            target += f" Losses are searched in steps of half a point from {low} to {high} points."
        lines.extend([target, ""])
        lines.extend(f"- {catch.message}" for catch in plan.catch)
    for scenario in plan.scenarios:
        if not scenario.rows:
            continue
        loss, tie, gain = scenario.law
        lines.extend(
            [
                "",
                f"## {scenario.label}",
                "",
                f"For each pair: loss {loss}, tie {tie}, gain {gain}.",
                "",
                "| Cap | Stake | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Mean rounds | "
                "Mean task runs | Max task runs | Earliest PASS | Earliest BLOCK | "
                "All-ties PASS |",
                "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for row in scenario.rows:
            cells = [str(row.cap), f"{row.stake_64ths}/{UNIT}"]
            for key, value in (
                ("PASS", row.PASS),
                ("BLOCK", row.BLOCK),
                ("INCONCLUSIVE", row.INCONCLUSIVE),
            ):
                lo, hi = row.wilson_95[key]
                cells.append(f"{_decimal(value)} estimated [{lo:.6f}, {hi:.6f}]")
            cells.extend([_decimal(row.mean_rounds), _decimal(row.mean_task_runs)])
            cells.append(str(row.max_task_runs))
            for key in ("earliest_pass_round", "earliest_block_round", "never_differs_pass_round"):
                floor = row.floors[key]
                cells.append("n/a" if floor is None else str(floor))
            lines.append("| " + " | ".join(cells) + " |")
    return _ascii_text("\n".join(lines))


def main(argv: list[str]) -> int:
    # argparse recognizes negative integers and decimals as values, but treats -1/2
    # and -1e-3 as flags. Bind those spellings so domain errors get the same exit 3.
    args: list[str] = []
    numeric = {
        "--floor",
        "--baseline-rate",
        "--candidate-rate",
        "--agreement",
        "--margin",
        "--target-probability",
        "--max-rounds",
        "--block-above",
        "--pass-below",
        "--differ",
        "--loss",
    }
    for arg in argv:
        if (
            args
            and args[-1] in numeric
            and (re.match(r"^-[.0-9]", arg) or len(arg) > MAX_RATE_LENGTH)
        ):
            args[-1] += "=" + arg
        else:
            args.append(arg)
    try:
        extended = any(
            arg.partition("=")[0]
            in {"--cluster", "--floor", "--critical", "--simulations", "--seed"}
            for arg in args
        )
        interval = any(arg.partition("=")[0] in INTERVAL_OPTIONS for arg in args)
        options = _parser(extended=extended or interval, interval=interval).parse_args(
            args, namespace=_Options()
        )
    except BrokenPipeError:
        silence_broken_pipe()
        return 3
    except _RateTooLong:
        print("error: rate spelling exceeds 4000 characters", file=sys.stderr)
        return 3
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        plan = _interval_plan(options) if interval else _plan(options)
        if options.format == "json":
            text = json.dumps(asdict(plan), default=_exact_fraction, indent=2)
        elif isinstance(plan, _IntervalPlan):
            text = _interval_markdown(plan)
        else:
            text = _markdown(plan)
    except (ValueError, OSError) as exc:
        reason = _ascii_text(escape_terminal(str(exc)))
        print(f"error: {reason}", file=sys.stderr)
        return 3
    try:
        print(text)
        sys.stdout.flush()
    except BrokenPipeError:
        silence_broken_pipe()
        return 3
    return 0
