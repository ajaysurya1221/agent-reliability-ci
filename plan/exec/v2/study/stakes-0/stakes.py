"""Arithmetic, paired simulation, and campaign replay for Stakes 0."""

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
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import cache
from itertools import accumulate
from pathlib import Path
from statistics import NormalDist
from typing import Any

sys.dont_write_bytecode = True

SETS = {
    name: tuple(map(Fraction, fractions.split()))
    for name, fractions in {
        "A": "1/4 1/2",
        "B": "1/2",
        "C": "3/4",
        "D": "9/10",
        "E": "1/2 3/4",
        "F": "1/2 9/10",
        "G": "1/4 1/2 3/4",
        "H": "1/4 1/2 3/4 9/10",
        "I": "1/8 1/4 3/8 1/2 5/8 3/4 7/8 19/20",
    }.items()
}
GRID = {f"{k}/20": (Fraction(k, 20),) for k in range(1, 20)}
RULES = SETS | GRID
SCENARIOS = {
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
}
MARGIN = Fraction(1, 10)
TASKS, CAP, THRESHOLD = 12, 30, 40
LOG_THRESHOLD = math.log(THRESHOLD)
Z95 = NormalDist().inv_cdf(0.975)
OUTCOMES = ("PASS", "BLOCK", "INCONCLUSIVE")
Stakes = tuple[Fraction, ...]
Counts = tuple[int, int, int]


@cache
def factors(q: Fraction, margin: Fraction, sign: int) -> tuple[Fraction, ...]:
    return tuple(1 + sign * q * (d + margin) / (1 - sign * margin) for d in (-1, 0, 1))


def evidence(
    stakes: Stakes, margin: Fraction, counts: Counts, sign: int, errored: int = 0
) -> Fraction:
    minus, zero, plus = counts
    if sign == 1:
        minus += errored
    else:
        plus += errored
    total = Fraction(0)
    for q in stakes:
        m, z, p = factors(q, margin, sign)
        total += m**minus * z**zero * p**plus
    return total / len(stakes)


def exact_verdict(stakes: Stakes, margin: Fraction, counts: Counts, errored: int = 0) -> str:
    for sign, verdict in ((1, "PASS"), (-1, "BLOCK")):
        if evidence(stakes, margin, counts, sign, errored) >= THRESHOLD:
            return verdict
    return "INCONCLUSIVE"


@dataclass
class Arithmetic:
    tasks: int
    margin: str
    floor_pairs: int
    floor_rounds: int
    all_ties_pass: dict[str, int]
    one_minus_pass: dict[str, int]
    all_minus_block: dict[str, int]


def first_true(predicate: Callable[[int], bool]) -> int:
    """First positive integer satisfying a monotone predicate."""
    lo, hi = 0, 1
    while not predicate(hi):
        lo, hi = hi, hi * 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if predicate(mid):
            hi = mid
        else:
            lo = mid
    return hi


def arithmetic(tasks: int, margin: Fraction) -> Arithmetic:
    floor = first_true(lambda n: (1 - margin) ** n * THRESHOLD <= 1)

    def crossings(sign: int, counts: Callable[[int], Counts]) -> dict[str, int]:
        return {
            name: first_true(
                lambda r, s=s: evidence(s, margin, counts(r * tasks), sign) >= THRESHOLD
            )
            for name, s in SETS.items()
        }

    one_minus, all_minus = {}, {}
    if (tasks, margin) == (TASKS, MARGIN):
        one_minus = crossings(1, lambda n: (1, n - 1, 0))
        all_minus = crossings(-1, lambda n: (n, 0, 0))
    return Arithmetic(
        tasks,
        str(margin),
        floor,
        (floor + tasks - 1) // tasks,
        crossings(1, lambda n: (0, n, 0)),
        one_minus,
        all_minus,
    )


# Component indices let every mixture reuse the same single-stake log wealths at a look.
COMPONENTS = sorted({q for stakes in RULES.values() for q in stakes})
RULE_INDICES = [tuple(COMPONENTS.index(q) for q in stakes) for stakes in RULES.values()]
LOG_FACTORS = {
    sign: [tuple(map(math.log, factors(q, MARGIN, sign))) for q in COMPONENTS] for sign in (1, -1)
}


def crossed(log_mean: float, stakes: Stakes, margin: Fraction, counts: Counts, sign: int) -> bool:
    if abs(log_mean - LOG_THRESHOLD) <= 1e-9:
        return evidence(stakes, margin, counts, sign) >= THRESHOLD
    return log_mean >= LOG_THRESHOLD


@cache
def crossing_masks(look: int, minus: int, plus: int) -> tuple[int, int]:
    """Bits in rule order. The cache is shared by all streams and scenarios."""
    zero = look * TASKS - minus - plus
    masks: list[int] = []
    for sign in (1, -1):
        logs = [m * minus + z * zero + p * plus for m, z, p in LOG_FACTORS[sign]]
        mask = 0
        for i, (indices, stakes) in enumerate(zip(RULE_INDICES, RULES.values(), strict=True)):
            log_mean = logs[indices[0]]
            if len(indices) > 1:
                values = [logs[j] for j in indices]
                peak = max(values)
                log_mean = peak + math.log(sum(math.exp(v - peak) for v in values) / len(values))
            if crossed(log_mean, stakes, MARGIN, (minus, zero, plus), sign):
                mask |= 1 << i
        masks.append(mask)
    return masks[0], masks[1] & ~masks[0]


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


@dataclass
class Scenario:
    streams: int
    minus_per_1000: int
    plus_per_1000: int
    rules: dict[str, RuleResult]
    oracle: str | None


def select_oracle(label: str, results: dict[str, RuleResult], n: int) -> str | None:
    if label.startswith("N"):
        return None
    right = "PASS" if label.startswith("T") else "BLOCK"
    scores = {q: results[q].outcomes[right].count for q in GRID}
    best = max(scores.values())
    eligible = (q for q in GRID if 100 * (best - scores[q]) <= n)
    # GRID is in increasing stake order, which breaks exact stopping-time ties.
    return min(eligible, key=lambda q: results[q].total_rounds)


def simulate(label: str, n: int) -> Scenario:
    minus_cutoff, plus_rate = SCENARIOS[label]
    plus_cutoff = 1000 - plus_rate
    width = len(RULES)
    hist = [[0] * (CAP + 1) for _ in RULES]
    counts = [[0] * 3 for _ in RULES]
    diff_squares = [0] * width

    for stream in range(n):
        seed = hashlib.sha256(f"stakes-0|{label}|{stream}".encode()).digest()
        draw = random.Random(int.from_bytes(seed, "big")).randrange
        active = (1 << width) - 1
        stops, outcomes = [CAP] * width, [2] * width
        minus = plus = 0
        for look in range(1, CAP + 1):
            for _ in range(TASKS):
                u = draw(1000)
                if u < minus_cutoff:
                    minus += 1
                elif u >= plus_cutoff:
                    plus += 1
            passed, blocked = crossing_masks(look, minus, plus)
            decided = (passed | blocked) & active
            active ^= decided
            while decided:
                bit = decided & -decided
                i = bit.bit_length() - 1
                stops[i] = look
                outcomes[i] = 0 if passed & bit else 1
                decided ^= bit
            if not active:
                break

        for i, stop in enumerate(stops):
            counts[i][outcomes[i]] += 1
            hist[i][stop] += 1
            diff_squares[i] += (stop - stops[0]) ** 2

    totals = [sum(r * freq for r, freq in enumerate(row)) for row in hist]
    results: dict[str, RuleResult] = {}
    for i, name in enumerate(RULES):
        rates = {
            outcome: Rate(x, x / n, clopper_pearson(x, n))
            for outcome, x in zip(OUTCOMES, counts[i], strict=True)
        }
        cumulative = list(accumulate(hist[i]))
        lower_middle = bisect_right(cumulative, (n - 1) // 2)
        upper_middle = bisect_right(cumulative, n // 2)
        results[name] = RuleResult(
            rates,
            totals[i],
            totals[i] / n,
            (lower_middle + upper_middle) / 2,
            paired_difference(totals[i] - totals[0], diff_squares[i], n),
        )
    return Scenario(n, minus_cutoff, plus_rate, results, select_oracle(label, results, n))


@dataclass
class ReplayRule:
    verdicts: list[str]
    first_decided_round: int | None
    verdict: str


@dataclass
class Campaign:
    label: str
    tasks: int
    margin: str
    rounds: int
    rules: dict[str, ReplayRule]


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
    inputs = json.loads(path.read_text(encoding="utf-8"))["campaigns"]
    campaigns = [
        Campaign(c["label"], c["tasks"], c["margin"], len(c["rounds"]), {}) for c in inputs
    ]
    totals: dict[str, Total] = {}
    # Validate all recorded looks under A before evaluating any alternative.
    for name, stakes in SETS.items():
        total = Total(0, 0, [])
        for c, source in zip(campaigns, inputs, strict=True):
            margin = Fraction(c.margin)
            result = ReplayRule([], None, "INCONCLUSIVE")
            for r, row in enumerate(source["rounds"], 1):
                counts = row["minus"], row["zero"], row["plus"]
                if (
                    row.get("round", r) != r
                    or sum(counts) != row["pairs"]
                    or row["pairs"] + row["errored"] != r * c.tasks
                ):
                    raise ValueError(
                        f"{c.label} round {r}: inconsistent cumulative counts or round"
                    )
                verdict = exact_verdict(stakes, margin, counts, row["errored"])
                if name == "A" and verdict != row["arci"]:
                    raise ValueError(
                        f"{c.label} round {r}: set A gives {verdict}, "
                        f"recorded arci gives {row['arci']}"
                    )
                result.verdicts.append(verdict)
                if result.first_decided_round is None and verdict != "INCONCLUSIVE":
                    result.first_decided_round = r
                    result.verdict = verdict
            c.rules[name] = result
            total.rounds += result.first_decided_round or c.rounds
            total.decided += result.first_decided_round is not None
            if result.verdict != c.rules["A"].verdict:
                total.different_verdicts_vs_a.append(c.label)
        totals[name] = total
    return Replay(campaigns, totals)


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


def markdown(part1: list[Arithmetic], part2: dict[str, Scenario], part3: Replay) -> str:
    rows: list[list[str]] = []
    for a in part1:
        for path, rounds in (
            ("All ties · PASS", a.all_ties_pass),
            ("One loss · PASS", a.one_minus_pass),
            ("All losses · BLOCK", a.all_minus_block),
        ):
            if rounds:
                rows.append(
                    [
                        str(a.tasks),
                        a.margin,
                        path,
                        str(a.floor_pairs) if rounds is a.all_ties_pass else "—",
                        str(a.floor_rounds) if rounds is a.all_ties_pass else "—",
                        *(str(rounds[name]) for name in SETS),
                    ]
                )
    tables = [
        table(
            "Part 1. First crossing round and all-ties floor.",
            ["Tasks", "Margin", "Path", "Floor pairs", "Floor rounds", *SETS],
            rows,
        )
    ]
    for label, s in part2.items():
        rows = []
        for name in [*SETS, s.oracle]:
            if name is None:
                rows.append(["Oracle —", *(["—"] * 6)])
                continue
            rule = s.rules[name]
            rows.append(
                [
                    name if name in SETS else f"Oracle {name}",
                    *(rate_text(rule.outcomes[v]) for v in OUTCOMES),
                    f"{rule.mean_round:.2f}",
                    f"{rule.median_round:g}",
                    "—" if name == "A" else diff_text(rule.difference_vs_a),
                ]
            )
        tables.append(
            table(
                f"Part 2. {label} ({s.streams:,} streams), with 95% intervals.",
                [
                    "Rule",
                    "PASS %",
                    "BLOCK %",
                    "INCONCLUSIVE %",
                    "Mean round",
                    "Median round",
                    "Mean round minus A [95% CI]",
                ],
                rows,
            )
        )
    rows = []
    for label, s in part2.items():
        cells = [label]
        for name in SETS:
            rule = s.rules[name]
            if label.startswith("N"):
                cells.append(
                    " / ".join(f"{100 * rule.outcomes[v].rate:.2f}%" for v in ("PASS", "BLOCK"))
                )
            else:
                right = "PASS" if label.startswith("T") else "BLOCK"
                cells.append(f"{100 * rule.outcomes[right].rate:.2f}% / {rule.mean_round:.2f}")
        rows.append(cells)
    tables.append(
        table(
            "Part 2. Right answer / mean round (wrong PASS / wrong BLOCK for N1 to N3).",
            ["Scenario", *SETS],
            rows,
        )
    )
    rows = []
    for c in part3.campaigns:
        rows.append(
            [
                c.label,
                *(
                    f"{rule.verdict} r{rule.first_decided_round}"
                    if rule.first_decided_round is not None
                    else f"— (R {c.rounds})"
                    for rule in c.rules.values()
                ),
            ]
        )
    rows.append(
        [
            "Different verdict from A",
            *(", ".join(t.different_verdicts_vs_a) or "—" for t in part3.totals.values()),
        ]
    )
    rows.append(
        [
            "Total rounds / campaigns decided",
            *(f"{t.rounds} / {t.decided}" for t in part3.totals.values()),
        ]
    )
    tables.append(
        table(
            "Part 3. First decision through the last observed round R.", ["Campaign", *SETS], rows
        )
    )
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
    parser.add_argument(
        "--campaigns", type=Path, default=script.parent.parent / "sidebyside-0/output/results.json"
    )
    args = parser.parse_args()
    if min(args.streams, args.null_streams) < 1:
        parser.error("stream counts must be positive")
    try:
        part3 = replay(args.campaigns)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"campaign replay: {exc}\n")
    shapes = ((12, MARGIN), (16, MARGIN), (16, Fraction(1, 20)), (6, MARGIN), (1, MARGIN))
    part1 = [arithmetic(tasks, margin) for tasks, margin in shapes]
    part2: dict[str, Scenario] = {}
    for name in SCENARIOS:
        n = args.null_streams if name.startswith("N") else args.streams
        print(f"{name}: {n} streams", file=sys.stderr, flush=True)
        part2[name] = simulate(name, n)
    result = {
        "python_version": platform.python_version(),
        "stakes_py_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        "streams": args.streams,
        "null_streams": args.null_streams,
        "tasks": TASKS,
        "margin": str(MARGIN),
        "cap": CAP,
        "threshold": THRESHOLD,
        "stakes": {k: list(map(str, v)) for k, v in RULES.items()},
        "part1": [asdict(a) for a in part1],
        "part2": {name: asdict(s) for name, s in part2.items()},
        "part3": asdict(part3),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(
        json.dumps(rounded(result), sort_keys=True, indent=1, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    (args.out / "results.md").write_text(markdown(part1, part2, part3), encoding="utf-8")


if __name__ == "__main__":
    main()
