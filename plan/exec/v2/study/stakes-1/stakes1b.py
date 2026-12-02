"""Stakes 1b arithmetic, paired simulation and cumulative campaign replay."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import sys
from bisect import bisect_right
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import cache
from itertools import accumulate
from pathlib import Path
from typing import NamedTuple

# The plain CLI also runs without writing bytecode for the sibling module.
sys.dont_write_bytecode = True

import stakes1 as base  # noqa: E402
from stakes1 import (  # noqa: E402
    BOUNDARY,
    CAP,
    LOG_THRESHOLD,
    MARGIN,
    OUTCOMES,
    SCENARIOS,
    TASKS,
    THRESHOLD,
    TOL,
    Arithmetic,
    Campaign,
    Counts,
    Look,
    Rate,
    Reading,
    Replay,
    RuleResult,
    Total,
    clopper_pearson,
    diff_text,
    exact_evidence,
    paired_difference,
    rate_text,
    reading_table,
    right_answer,
    rounded,
    table,
)

RULES: tuple[str, ...] = ("A", "G", "S")


class Fixed(NamedTuple):
    log_a: float
    log_g: float
    crossed: int
    near: int


def fixed_lookup(margin: Fraction, sign: int) -> Callable[[Counts], Fixed]:
    factors = [base.log_factors(float(q), margin, sign) for q in base.SETS["G"]]

    @cache
    def lookup(counts: Counts) -> Fixed:
        m, z, p = counts
        values = [m * a + z * b + p * c for a, b, c in factors]
        logs: list[float] = []
        crossed = near = 0
        # A uses the first two stakes of G. Each mixture starts with equal weights.
        for index, name in enumerate(("A", "G")):
            components = values[: len(base.SETS[name])]
            peak = max(components)
            value = peak + math.log(sum(math.exp(v - peak) for v in components) / len(components))
            logs.append(value)
            yes = value >= LOG_THRESHOLD
            if abs(value - LOG_THRESHOLD) <= TOL:
                near |= 1 << index
                yes = exact_evidence(name, counts, margin, sign) >= THRESHOLD
            if yes:
                crossed |= 1 << index
        return Fixed(logs[0], logs[1], crossed, near)

    return lookup


def directions(margin: Fraction) -> tuple[Callable[[Counts], Fixed], Callable[[Counts], Fixed]]:
    return fixed_lookup(margin, 1), fixed_lookup(margin, -1)


class Wealth:
    def __init__(self, lookup: Callable[[Counts], Fixed]):
        self.lookup = lookup
        self.total = base.ZERO
        self.prefix = base.ZERO
        self.prefix_log_g: float | None = None
        self.log_s = 0.0

    def step(self, m: int, z: int, p: int, switch_after: bool) -> tuple[int, int]:
        a, b, c = self.total
        self.total = (a + m, b + z, c + p)
        fixed = self.lookup(self.total)
        if self.prefix_log_g is None:
            self.log_s = fixed.log_g
            if switch_after:
                self.prefix, self.prefix_log_g = self.total, fixed.log_g
        else:
            m = self.total[0] - self.prefix[0]
            z = self.total[1] - self.prefix[1]
            p = self.total[2] - self.prefix[2]
            self.log_s = self.prefix_log_g + self.lookup((m, z, p)).log_a
        crossed = fixed.crossed | (4 if self.log_s >= LOG_THRESHOLD else 0)
        near = fixed.near | (4 if abs(self.log_s - LOG_THRESHOLD) <= TOL else 0)
        return crossed, near


class Stream:
    def __init__(self, model: tuple[Callable[[Counts], Fixed], Callable[[Counts], Fixed]]):
        self.passing, self.blocking = Wealth(model[0]), Wealth(model[1])
        self.round = 0
        self.switch_round: int | None = None

    def step(self, m: int, z: int, p: int, errors: int = 0) -> Look:
        self.round += 1
        switch_after = self.switch_round is None and m + p + errors > 0
        if switch_after:
            self.switch_round = self.round
        passed, near_pass = self.passing.step(m + errors, z, p, switch_after)
        blocked, near_block = self.blocking.step(m, z, p + errors, switch_after)
        return Look(passed, blocked, near_pass | near_block)


class Stops(base.Stops):
    """Use stakes 1's first-verdict and near-look bookkeeping for three rules."""

    def __init__(self, cap: int):
        self.active = (1 << len(RULES)) - 1
        self.rounds = [cap] * len(RULES)
        self.outcomes = ["INCONCLUSIVE"] * len(RULES)


@dataclass
class Scenario(base.Scenario):
    mean_switch_round: float | None
    never_switch_share: float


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


def simulate(label: str, n: int) -> Scenario:
    print(f"{label}: {n} streams", file=sys.stderr, flush=True)
    cutoffs = [(minus, 1000 - plus) for minus, plus in SCENARIOS[label]]
    model = directions(MARGIN)
    hist = [[0] * (CAP + 1) for _ in RULES]
    counts: list[dict[str, int]] = [dict.fromkeys(OUTCOMES, 0) for _ in RULES]
    squares = [0] * len(RULES)
    near = [0] * len(RULES)
    switched = switch_sum = 0
    for i in range(n):
        seed = hashlib.sha256(f"stakes-1b|{label}|{i}".encode()).digest()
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
        # Later draws used by another rule cannot switch a stopped S stream.
        if stream.switch_round is not None and stream.switch_round <= stops.rounds[2]:
            switched += 1
            switch_sum += stream.switch_round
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
    return Scenario(n, result, switch_sum / switched if switched else None, (n - switched) / n)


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
    tables.append(
        table(
            "Part 2. First non-tie round through S's own stopping round. "
            "The mean includes only streams with an observed non-tie.",
            ["Scenario", "Mean switch round", "Never switched"],
            [
                [
                    label,
                    "—" if s.mean_switch_round is None else f"{s.mean_switch_round:.2f}",
                    f"{100 * s.never_switch_share:.2f}%",
                ]
                for label, s in scenarios.items()
            ],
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
        "stakes1b_py_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        "stakes1_py_sha256": hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest(),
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
