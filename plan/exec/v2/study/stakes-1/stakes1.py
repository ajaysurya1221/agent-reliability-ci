"""Stakes 1 arithmetic, paired simulation and cumulative campaign replay."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import sys
from bisect import bisect_right
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import cache
from itertools import accumulate
from pathlib import Path
from statistics import NormalDist
from typing import Any, NamedTuple

sys.dont_write_bytecode = True

SETS = {
    name: tuple(map(Fraction, values.split()))
    for name, values in {
        "A": "1/4 1/2",
        "G": "1/4 1/2 3/4",
        "I": "1/8 1/4 3/8 1/2 5/8 3/4 7/8 19/20",
        "J": "1/100 1/12 2/9 2/5 3/5 7/9 11/12 99/100",
    }.items()
}
RULES = (*SETS, "M1", "M2", "L1", "L2", "H")
OUTCOMES: tuple[str, ...] = ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
GRID = tuple((g - 0.5) / 200 for g in range(1, 201))
TASKS, CAP, THRESHOLD = 12, 30, 40
MARGIN = Fraction(1, 10)
LOG_THRESHOLD = math.log(THRESHOLD)
LOG_TWO = math.log(2)
TOL = 1e-9
Z95 = NormalDist().inv_cdf(0.975)
Counts = tuple[int, int, int]
ZERO = (0, 0, 0)
Rates = tuple[tuple[int, int], ...]
SCENARIOS: dict[str, Rates] = {
    name: (pair,) * TASKS
    for name, pair in {
        "T1": (0, 0),
        "T2": (20, 10),
        "T3": (70, 70),
        "T4": (100, 180),
        "T5": (150, 150),
        "T6": (80, 30),
        "N1": (100, 0),
        "N2": (200, 100),
        "N3": (300, 200),
        "K1": (125, 0),
        "K2": (250, 50),
        "K3": (625, 0),
    }.items()
}
SCENARIOS.update(
    {
        "H1": ((0, 0),) * 10 + ((150, 50), (200, 250)),
        "H2": ((0, 0),) * 8 + ((300, 300),) * 4,
        "H3": ((0, 0),) * 11 + ((600, 0),),
        "HN1": ((0, 0),) * 10 + ((600, 0),) * 2,
        "HN2": ((0, 0),) * 10 + ((1000, 0), (200, 0)),
        "HK": ((0, 0),) * 10 + ((1000, 0),) * 2,
    }
)
BOUNDARY = ("N1", "N2", "N3", "HN1", "HN2")
BLOCK_RIGHT = ("K1", "K2", "K3", "HK")


def grid_weights() -> tuple[tuple[float, ...], ...]:
    densities = ([1 / math.sqrt(q * (1 - q)) for q in GRID], [1 / math.sqrt(1 - q) for q in GRID])
    weights: list[tuple[float, ...]] = []
    for row in densities:
        total = math.fsum(row)
        weights.append(tuple(w / total for w in row))
    return tuple(weights)


WEIGHTS = grid_weights()


def slopes(margin: Fraction, sign: int) -> Counts:
    a, b = margin.numerator, margin.denominator
    return sign * (a - b), sign * a, sign * (a + b)


def exact_evidence(rule: str, counts: Counts, margin: Fraction, sign: int) -> Fraction:
    m, z, p = counts
    d = margin.denominator - sign * margin.numerator
    total = Fraction(0)
    for q in SETS[rule]:
        fm, fz, fp = (1 + q * a / d for a in slopes(margin, sign))
        total += fm**m * fz**z * fp**p
    return total / len(SETS[rule])


def learned_milli(counts: Counts, pseudo_halves: int, margin: Fraction, sign: int) -> int:
    """Quadratic numerator of the derivative; its denominator is positive on [0, .9]."""
    m, z, p = (2 * count + pseudo_halves for count in counts)
    a, b, c = slopes(margin, sign)
    d = margin.denominator - sign * margin.numerator
    constant = d * d * (m * a + z * b + p * c)
    if constant <= 0:
        return 0
    linear = d * (m * a * (b + c) + z * b * (a + c) + p * c * (a + b))
    quadratic = (m + z + p) * a * b * c
    if 81 * quadratic + 90 * linear + 100 * constant >= 0:
        return 900
    # At the interior maximum the derivative changes from positive to negative,
    # so q = (-linear - sqrt(discriminant)) / (2 * quadratic). Compute
    # floor(1000*q + 1/2) directly. With a positive integer denominator the
    # numerator can be floored first, including when q is exactly a half-step.
    if quadratic == 0:
        milli = (2000 * constant - linear) // (-2 * linear)
    else:
        discriminant = 1000**2 * (linear**2 - 4 * quadratic * constant)
        root_floor = math.isqrt(discriminant)
        if quadratic < 0:
            milli = (1000 * linear - quadratic + root_floor) // (-2 * quadratic)
        else:
            root_ceil = root_floor + int(root_floor**2 != discriminant)
            milli = (quadratic - 1000 * linear - root_ceil) // (2 * quadratic)
    return min(900, max(0, milli))


Logs = tuple[float, float, float]


def log_factors(q: float, margin: Fraction, sign: int) -> Logs:
    d = margin.denominator - sign * margin.numerator
    a, b, c = slopes(margin, sign)
    return math.log1p(q * a / d), math.log1p(q * b / d), math.log1p(q * c / d)


class Fixed(NamedTuple):
    crossed: int
    near: int
    log_a: float


def fixed_cache(margin: Fraction, sign: int) -> Callable[[Counts], Fixed]:
    small = [[log_factors(float(q), margin, sign) for q in qs] for qs in SETS.values()]
    grid = [log_factors(q, margin, sign) for q in GRID]

    @cache
    def fixed(counts: Counts) -> Fixed:
        # The counts sum to the number of pairs at this look.
        m, z, p = counts
        logs: list[float] = []
        for factors in small:
            values = [m * a + z * b + p * c for a, b, c in factors]
            peak = max(values)
            logs.append(peak + math.log(sum(math.exp(v - peak) for v in values) / len(values)))
        # Shift by the common peak before the two weighted log-sum-exp reductions.
        values = [m * a + z * b + p * c for a, b, c in grid]
        peak = max(values)
        shifted = [math.exp(v - peak) for v in values]
        for weights in WEIGHTS:
            logs.append(peak + math.log(math.sumprod(weights, shifted)))

        crossed = near = 0
        for i, value in enumerate(logs):
            close = abs(value - LOG_THRESHOLD) <= TOL
            yes = value >= LOG_THRESHOLD
            if close:
                near |= 1 << i
                if i < len(SETS):
                    yes = exact_evidence(RULES[i], counts, margin, sign) >= THRESHOLD
            if yes:
                crossed |= 1 << i
        return Fixed(crossed, near, logs[0])

    return fixed


def learned_cache(margin: Fraction, sign: int) -> Callable[[Counts], tuple[Logs, Logs]]:
    @cache
    def factors(milli: int) -> Logs:
        return log_factors(milli / 1000, margin, sign)

    @cache
    def learned(previous: Counts) -> tuple[Logs, Logs]:
        return (
            factors(learned_milli(previous, 1, margin, sign)),
            factors(learned_milli(previous, 2, margin, sign)),
        )

    return learned


class Direction:
    def __init__(self, margin: Fraction, sign: int):
        self.fixed = fixed_cache(margin, sign)
        self.learned = learned_cache(margin, sign)


class Wealth:
    """One direction's predictable stakes and cumulative log wealth in one stream."""

    def __init__(self, direction: Direction):
        self.direction = direction
        self.previous: Counts = ZERO
        self.l1 = self.l2 = 0.0

    def step(self, m: int, z: int, p: int) -> tuple[int, int]:
        one, two = self.direction.learned(self.previous)
        self.l1 += m * one[0] + z * one[1] + p * one[2]
        self.l2 += m * two[0] + z * two[1] + p * two[2]
        pm, pz, pp = self.previous
        self.previous = (pm + m, pz + z, pp + p)
        crossed, near, log_a = self.direction.fixed(self.previous)
        log_h = max(log_a, self.l1) + math.log1p(math.exp(-abs(log_a - self.l1))) - LOG_TWO
        for bit, value in ((64, self.l1), (128, self.l2), (256, log_h)):
            if value >= LOG_THRESHOLD:
                crossed |= bit
            if abs(value - LOG_THRESHOLD) <= TOL:
                near |= bit
        return crossed, near


class Look(NamedTuple):
    passed: int
    blocked: int
    near: int

    def outcome(self, bit: int) -> str:
        if self.passed & bit:
            return "ERROR" if self.blocked & bit else "PASS"
        return "BLOCK" if self.blocked & bit else "INCONCLUSIVE"


class Stream:
    def __init__(self, directions: tuple[Direction, Direction]):
        self.passing = Wealth(directions[0])
        self.blocking = Wealth(directions[1])

    def step(self, m: int, z: int, p: int, errors: int = 0) -> Look:
        passed, near_pass = self.passing.step(m + errors, z, p)
        blocked, near_block = self.blocking.step(m, z, p + errors)
        return Look(passed, blocked, near_pass | near_block)


def directions(margin: Fraction) -> tuple[Direction, Direction]:
    return Direction(margin, 1), Direction(margin, -1)


@dataclass
class Arithmetic:
    tasks: int
    margin: str
    path: str
    rounds: dict[str, int]


def arithmetic(tasks: int, margin: Fraction, path: str) -> Arithmetic:
    stream = Stream(directions(margin))
    rounds: dict[str, int] = {}
    look = 0
    while len(rounds) < len(RULES):
        look += 1
        losses = tasks if path == "All losses" else int(path == "One loss" and look == 1)
        result = stream.step(losses, tasks - losses, 0)
        for i, name in enumerate(RULES):
            if name not in rounds and result.outcome(1 << i) != "INCONCLUSIVE":
                expected = "BLOCK" if path == "All losses" else "PASS"
                if result.outcome(1 << i) != expected:
                    raise ValueError(f"unexpected arithmetic verdict for {name} on {path}")
                rounds[name] = look
    return Arithmetic(tasks, str(margin), path, rounds)


@cache
def cp_lower(x: int, n: int) -> float:
    if x == 0:
        return 0.0
    if x == n:
        return 0.025 ** (1 / n)
    log_choose = math.lgamma(n + 1) - math.lgamma(x + 1) - math.lgamma(n - x + 1)
    lo, hi = 0.0, x / n
    for _ in range(52):
        prob = (lo + hi) / 2
        # Start at x and move away from the mode. Tiny tails may underflow to zero.
        term = math.exp(log_choose + x * math.log(prob) + (n - x) * math.log1p(-prob))
        tail, odds = term, prob / (1 - prob)
        for k in range(x, n):
            term *= (n - k) / (k + 1) * odds
            tail += term
            if term <= tail * 1e-16:
                break
        if tail >= 0.025:
            hi = prob
        else:
            lo = prob
    return (lo + hi) / 2


def clopper_pearson(x: int, n: int) -> tuple[float, float]:
    return cp_lower(x, n), 1 - cp_lower(n - x, n)


@dataclass
class Rate:
    count: int
    rate: float
    ci95: tuple[float, float]


@dataclass
class Difference:
    mean: float
    ci95: tuple[float, float] | None


def paired_difference(total: int, squares: int, n: int) -> Difference:
    mean = total / n
    if n == 1:
        return Difference(mean, None)
    se = math.sqrt((n * squares - total**2) / (n - 1)) / n
    return Difference(mean, (mean - Z95 * se, mean + Z95 * se))


@dataclass
class RuleResult:
    outcomes: dict[str, Rate]
    total_rounds: int
    mean_round: float
    median_round: float
    difference_vs_a: Difference
    near_threshold_looks: int


@dataclass
class Scenario:
    streams: int
    rules: dict[str, RuleResult]


class Stops:
    def __init__(self, cap: int):
        self.active = (1 << len(RULES)) - 1
        self.rounds = [cap] * len(RULES)
        self.outcomes = ["INCONCLUSIVE"] * len(RULES)

    def record(self, look: Look, r: int, near_counts: list[int]) -> None:
        near = self.active & look.near
        while near:
            bit = near & -near
            near_counts[bit.bit_length() - 1] += 1
            near ^= bit
        decided = self.active & (look.passed | look.blocked)
        self.active ^= decided
        while decided:
            bit = decided & -decided
            i = bit.bit_length() - 1
            self.rounds[i] = r
            self.outcomes[i] = look.outcome(bit)
            decided ^= bit


def simulate(label: str, n: int) -> Scenario:
    print(f"{label}: {n} streams", file=sys.stderr, flush=True)
    cutoffs = [(minus, 1000 - plus) for minus, plus in SCENARIOS[label]]
    model = directions(MARGIN)
    hist = [[0] * (CAP + 1) for _ in RULES]
    counts: list[dict[str, int]] = [dict.fromkeys(OUTCOMES, 0) for _ in RULES]
    squares = [0] * len(RULES)
    near = [0] * len(RULES)
    for i in range(n):
        seed = hashlib.sha256(f"stakes-1|{label}|{i}".encode()).digest()
        draw = random.Random(int.from_bytes(seed, "big")).randrange
        stream = Stream(model)
        stops = Stops(CAP)
        for r in range(1, CAP + 1):
            m = p = 0
            for low, high in cutoffs:
                u = draw(1000)
                if u < low:
                    m += 1
                elif u >= high:
                    p += 1
            stops.record(stream.step(m, TASKS - m - p, p), r, near)
            if not stops.active:
                break
        for j, stop in enumerate(stops.rounds):
            counts[j][stops.outcomes[j]] += 1
            hist[j][stop] += 1
            squares[j] += (stop - stops.rounds[0]) ** 2

    totals = [sum(r * freq for r, freq in enumerate(row)) for row in hist]
    result: dict[str, RuleResult] = {}
    for i, name in enumerate(RULES):
        rates = {k: Rate(x, x / n, clopper_pearson(x, n)) for k, x in counts[i].items()}
        cumulative = list(accumulate(hist[i]))
        median = (bisect_right(cumulative, (n - 1) // 2) + bisect_right(cumulative, n // 2)) / 2
        result[name] = RuleResult(
            rates,
            totals[i],
            totals[i] / n,
            median,
            paired_difference(totals[i] - totals[0], squares[i], n),
            near[i],
        )
    return Scenario(n, result)


@dataclass
class Campaign:
    label: str
    tasks: int
    margin: str
    rounds: int
    verdicts: dict[str, str]
    first_round: dict[str, int | None]


@dataclass
class Total:
    rounds: int
    decided: int
    different_verdicts_vs_a: list[str]


@dataclass
class Replay:
    campaigns: list[Campaign]
    totals: dict[str, Total]


def replay(path: Path) -> Replay:
    campaigns: list[Campaign] = []
    totals = {name: Total(0, 0, []) for name in RULES}
    for campaign in json.loads(path.read_text(encoding="utf-8"))["campaigns"]:
        label, tasks, margin = campaign["label"], campaign["tasks"], campaign["margin"]
        rows = campaign["rounds"]
        stream = Stream(directions(Fraction(str(margin))))
        stops = Stops(len(rows))
        near = [0] * len(RULES)
        previous = [0] * 4
        for r, row in enumerate(rows, 1):
            current = [row[key] for key in ("minus", "zero", "plus", "errored")]
            inc = [a - b for a, b in zip(current, previous, strict=True)]
            if (
                min(inc) < 0
                or sum(inc) != tasks
                or row.get("round", r) != r
                or row.get("pairs", sum(current[:3])) != sum(current[:3])
            ):
                raise ValueError(f"{label} round {r}: invalid cumulative counts")
            previous = current
            look = stream.step(*inc)
            if look.outcome(1) != row["arci"]:
                raise ValueError(f"{label} round {r}: rule A differs from recorded arci verdict")
            stops.record(look, r, near)
        first: dict[str, int | None] = {}
        verdicts = dict(zip(RULES, stops.outcomes, strict=True))
        for i, name in enumerate(RULES):
            decided = verdicts[name] != "INCONCLUSIVE"
            first[name] = stops.rounds[i] if decided else None
            total = totals[name]
            total.rounds += stops.rounds[i]
            total.decided += int(decided)
            if verdicts[name] != verdicts["A"]:
                total.different_verdicts_vs_a.append(label)
        campaigns.append(Campaign(label, tasks, str(margin), len(rows), verdicts, first))
    return Replay(campaigns, totals)


@dataclass
class Reading:
    safe: bool
    max_wrong_pass: tuple[str, float]
    max_wrong_block: tuple[str, float]
    errors: int
    not_weaker: bool
    worst_right_gap: tuple[str, float]
    sooner_on_ties: bool
    tie_round: int
    t2: Difference
    h1: Difference
    clears: bool


def right_answer(label: str) -> str:
    return "BLOCK" if label in BLOCK_RIGHT else "PASS"


def reading_rule(tie_rounds: dict[str, int], scenarios: dict[str, Scenario]) -> dict[str, Reading]:
    def worst_wrong(name: str, verdict: str) -> tuple[Fraction, str]:
        return max(
            (Fraction(scenarios[k].rules[name].outcomes[verdict].count, scenarios[k].streams), k)
            for k in BOUNDARY
        )

    result: dict[str, Reading] = {}
    for name in RULES[1:]:
        wp, plabel = worst_wrong(name, "PASS")
        wb, blabel = worst_wrong(name, "BLOCK")
        errors = sum(s.rules[name].outcomes["ERROR"].count for s in scenarios.values())
        safe = max(wp, wb) <= Fraction(1, 40) and errors == 0
        gap, glabel = min(
            (
                Fraction(
                    s.rules[name].outcomes[right_answer(k)].count
                    - s.rules["A"].outcomes[right_answer(k)].count,
                    s.streams,
                ),
                k,
            )
            for k, s in scenarios.items()
            if k not in BOUNDARY
        )
        not_weaker = gap >= Fraction(-1, 50)
        t2, h1 = (scenarios[k].rules[name].difference_vs_a for k in ("T2", "H1"))
        sooner = tie_rounds[name] <= 5 and all(
            d.mean < 0 and d.ci95 is not None and d.ci95[1] < 0 for d in (t2, h1)
        )
        result[name] = Reading(
            safe,
            (plabel, float(wp)),
            (blabel, float(wb)),
            errors,
            not_weaker,
            (glabel, float(gap)),
            sooner,
            tie_rounds[name],
            t2,
            h1,
            safe and not_weaker and sooner,
        )
    return result


def table(caption: str, headers: list[str], rows: Sequence[Sequence[str]]) -> str:
    def line(cells: Sequence[str]) -> str:
        return "| " + " | ".join(cells) + " |"

    return "\n".join([caption, "", line(headers), line(["---"] * len(headers)), *map(line, rows)])


def rate_text(rate: Rate) -> str:
    lo, hi = rate.ci95
    return f"{100 * rate.rate:.2f} [{100 * lo:.2f}, {100 * hi:.2f}]"


def diff_text(d: Difference) -> str:
    if d.ci95 is None:
        return f"{d.mean:+.2f} [—]"
    lo, hi = d.ci95
    return f"{d.mean:+.2f} [{lo:+.2f}, {hi:+.2f}]"


def reading_table(readings: dict[str, Reading]) -> str:
    rows: list[list[str]] = []
    for name, rule in readings.items():
        ps, wp = rule.max_wrong_pass
        bs, wb = rule.max_wrong_block
        gs, gap = rule.worst_right_gap
        rows.append(
            [
                name,
                f"{str(rule.safe).lower()} ({ps} {100 * wp:.4f}% / {bs} {100 * wb:.4f}%, "
                f"{rule.errors} errors)",
                f"{str(rule.not_weaker).lower()} ({gs} {100 * gap:+.4f} pp)",
                f"{str(rule.sooner_on_ties).lower()} (r{rule.tie_round}, "
                f"T2 {decision_diff(rule.t2)}, "
                f"H1 {decision_diff(rule.h1)})",
                str(rule.clears).lower(),
            ]
        )
    return table(
        "Reading rule. Each rival against A.",
        [
            "Rule",
            "Safe (max wrong PASS / BLOCK ≤ 2.5% each, zero errors)",
            "Not weaker (minimum right-answer gap ≥ -2 pp)",
            "Sooner on ties (round ≤ 5, both differences and upper limits < 0)",
            "Clears",
        ],
        rows,
    )


def decision_diff(d: Difference) -> str:
    if d.ci95 is None:
        return f"{d.mean:+.6g} [—]"
    return f"{d.mean:+.6g} [{d.ci95[0]:+.6g}, {d.ci95[1]:+.6g}]"


def markdown(
    arith: list[Arithmetic],
    scenarios: dict[str, Scenario],
    replayed: Replay,
    readings: dict[str, Reading],
) -> str:
    tables = [
        table(
            "Part 1. First verdict round.",
            ["Tasks", "Margin", "Path", *RULES],
            [[str(a.tasks), a.margin, a.path, *(str(a.rounds[k]) for k in RULES)] for a in arith],
        )
    ]
    for label, scenario in scenarios.items():
        rows: list[list[str]] = []
        for name, rule in scenario.rules.items():
            rows.append(
                [
                    name,
                    *(rate_text(rule.outcomes[v]) for v in OUTCOMES[:3]),
                    str(rule.outcomes["ERROR"].count),
                    f"{rule.mean_round:.2f}",
                    f"{rule.median_round:g}",
                    diff_text(rule.difference_vs_a),
                    str(rule.near_threshold_looks),
                ]
            )
        tables.append(
            table(
                f"Part 2. {label} ({scenario.streams:,} streams), with 95% intervals.",
                [
                    "Rule",
                    "PASS %",
                    "BLOCK %",
                    "INCONCLUSIVE %",
                    "ERROR count",
                    "Mean round",
                    "Median round",
                    "Mean round minus A [95% CI]",
                    "Near-threshold looks",
                ],
                rows,
            )
        )
    rows = []
    for label, scenario in scenarios.items():
        cells = [label]
        for rule in scenario.rules.values():
            if label in BOUNDARY:
                cells.append(
                    " / ".join(f"{100 * rule.outcomes[v].rate:.2f}%" for v in ("PASS", "BLOCK"))
                )
            else:
                cells.append(
                    f"{100 * rule.outcomes[right_answer(label)].rate:.2f}% / {rule.mean_round:.2f}"
                )
        rows.append(cells)
    tables.append(
        table(
            "Part 2. Right answer / mean round (wrong PASS / wrong BLOCK for N1-N3, HN1 and HN2).",
            ["Scenario", *RULES],
            rows,
        )
    )
    rows = [
        [
            c.label,
            *(
                f"{c.verdicts[k]} r{c.first_round[k]}"
                if c.first_round[k] is not None
                else f"— (R {c.rounds})"
                for k in RULES
            ),
        ]
        for c in replayed.campaigns
    ]
    totals = replayed.totals
    rows.extend(
        [
            ["Rounds to first verdict or R", *(str(totals[k].rounds) for k in RULES)],
            ["Campaigns decided", *(str(totals[k].decided) for k in RULES)],
            [
                "Different verdict from A",
                *(
                    f"{len(totals[k].different_verdicts_vs_a)}"
                    + (
                        " (" + ", ".join(totals[k].different_verdicts_vs_a) + ")"
                        if totals[k].different_verdicts_vs_a
                        else ""
                    )
                    for k in RULES
                ),
            ],
        ]
    )
    tables.append(
        table("Part 3. First verdict through observed round R.", ["Campaign", *RULES], rows)
    )
    tables.append(reading_table(readings))
    return "\n\n".join(tables) + "\n"


def rounded(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v) for v in value]
    return value


def main() -> None:
    script = Path(__file__).resolve()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--streams", type=int, default=20_000)
    parser.add_argument("--null-streams", type=int, default=100_000)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument(
        "--campaigns", type=Path, default=script.parent.parent / "sidebyside-0/output/results.json"
    )
    parser.add_argument(
        "--expect-rounds", type=int, help="fail unless the replay has this many rounds"
    )
    args = parser.parse_args()
    if min(args.jobs, args.streams, args.null_streams) < 1:
        parser.error("jobs and stream counts must be positive")
    try:
        part3 = replay(args.campaigns)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"campaign replay: {exc}\n")
    replayed = sum(c.rounds for c in part3.campaigns)
    if args.expect_rounds is not None and replayed != args.expect_rounds:
        parser.exit(1, f"campaign replay: {replayed} rounds, expected {args.expect_rounds}\n")
    shapes = ((12, MARGIN), (16, MARGIN), (16, Fraction(1, 20)), (6, MARGIN), (1, MARGIN))
    part1 = [arithmetic(t, d, "All ties") for t, d in shapes]
    part1.extend(arithmetic(TASKS, MARGIN, path) for path in ("One loss", "All losses"))
    sizes = [args.null_streams if k in BOUNDARY else args.streams for k in SCENARIOS]
    if args.jobs == 1:
        part2 = dict(zip(SCENARIOS, map(simulate, SCENARIOS, sizes), strict=True))
    else:
        with ProcessPoolExecutor(max_workers=min(args.jobs, len(SCENARIOS))) as pool:
            part2 = dict(zip(SCENARIOS, pool.map(simulate, SCENARIOS, sizes), strict=True))
    readings = reading_rule(part1[0].rounds, part2)
    result = {
        "python_version": platform.python_version(),
        "stakes1_py_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        "streams": args.streams,
        "null_streams": args.null_streams,
        "tasks": TASKS,
        "margin": str(MARGIN),
        "cap": CAP,
        "threshold": THRESHOLD,
        "part1": [asdict(a) for a in part1],
        "part2": {k: asdict(s) for k, s in part2.items()},
        "part3": asdict(part3),
        "reading_rule": {k: asdict(v) for k, v in readings.items()},
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(
        json.dumps(rounded(result), sort_keys=True, indent=1, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    (args.out / "results.md").write_text(markdown(part1, part2, part3, readings), encoding="utf-8")


if __name__ == "__main__":
    main()
