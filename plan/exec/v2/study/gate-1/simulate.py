"""Gate-1 simulation on hand-made task pass rates. No real data is read.

Every comparison draws fresh, independent runs from fixed per-task pass rates: K old
runs and K new runs for K planned rounds. The planted loss sits exactly on a boundary
(0, 2, 5 or 10 points). It is spread evenly over all passes, or it falls only on a fixed
tenth of the tasks. The output shows how often each stake rule decides and how often its
interval makes a wrong statement, and applies the rule in SELECTION.md.

    python simulate.py [--out DIR] [--workers N] [--scale X]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import core  # isort: skip (puts gate-0 on sys.path)
import boundary  # isort: skip

# Twenty tasks' worth of pass rates each, repeated over the suite.
PATTERN_GATE0 = boundary.PATTERN
# Mean 0.2: 12 tasks never pass, 2 always pass, 6 are flaky.
PATTERN_LOW = (0, 0.1, 0, 1, 0, 0.5, 0, 0.2, 0, 0, 0.3, 0, 1, 0, 0.5, 0, 0.4, 0, 0, 0)
# Mean 0.65: 4 tasks never pass, 10 always pass, 6 are flaky.
PATTERN_HIGH = (1, 0.6, 1, 0, 1, 0.2, 1, 0.7, 1, 0, 1, 0.5, 1, 0, 1, 0.4, 1, 0.6, 1, 0)
# Mean 0.5: 16 of 20 tasks pass 30% to 70% of the time; a pair of runs disagrees on 37%.
PATTERN_FLAKY = (
    *(0.3, 0.5, 1, 0.7, 0.4, 0, 0.6, 0.5, 0.3, 0.7),
    *(0.4, 0.6, 1, 0.5, 0.3, 0, 0.7, 0.4, 0.6, 0.5),
)
# Mean 0.57: 14 tasks are fixed, 5 are nearly fixed, 1 is a coin; a pair disagrees on 5%.
PATTERN_STEADY = (1, 0, 1, 0.95, 0, 1, 0.05, 1, 0, 1, 0.5, 0, 1, 0.95, 1, 0, 0.05, 1, 0, 0.95)
PATTERNS = {
    "gate0": PATTERN_GATE0,
    "low": PATTERN_LOW,
    "high": PATTERN_HIGH,
    "flaky": PATTERN_FLAKY,
    "steady": PATTERN_STEADY,
}

SIZES = (50, 200, 500)
ROUNDS = (1, 2, 3, 5, 10)
LOSSES = (0, 2, 5, 10)
SPREADS = ("even", "concentrated")
CLASSICAL = {(n, k) for n in (50, 500) for k in (1, 2, 3, 5)}  # gate-0 has t constants here
ORACLE_STAKES = (3, 5, 7, 9, 11, 14, 18, 24, 32)
# Comparisons per cell, by suite size and planned rounds.
REPS = {
    50: {1: 4000, 2: 4000, 3: 4000, 5: 4000, 10: 2000},
    200: {1: 2000, 2: 2000, 3: 2000, 5: 1000, 10: 500},
    500: {1: 1000, 2: 1000, 3: 1000, 5: 1000, 10: 500},
}
CHUNK = 250  # comparisons per job; the seeds depend on it, the number of workers does not

LINE = Fraction(1, 100)  # SELECTION.md rule 1: at most 1.0% wrong statements per side
NEAR = Fraction(3, 1000)  # cells this close to the line are listed
SLACK = Fraction(3, 100)  # rule 2: 10-point blocks at n=50, K=5 may trail shipped by 3 points
TIE = Fraction(1, 100)  # headline scores within one point are a tie
SIDES = ("claims_more", "claims_less")
INTERVALS = ("shipped", "wide", *core.CANDIDATES)

Job = tuple[str, int, int, int, str, int, int]


def task_rates(pattern: str, n: int) -> list[Fraction]:
    """The pass rate of each of n tasks, exact."""
    cycle = [Fraction(str(rate)) for rate in PATTERNS[pattern]]
    return [cycle[i % len(cycle)] for i in range(n)]


def hit_tasks(rates: list[Fraction]) -> list[int]:
    """The fixed tenth that carries a concentrated loss: highest pass rate, then lowest index."""
    order = sorted((i for i, rate in enumerate(rates) if rate > 0), key=lambda i: (-rates[i], i))
    return sorted(order[: len(rates) // 10])


def new_rates(rates: list[Fraction], points: int, spread: str) -> list[Fraction] | None:
    """Pass rates of the new side with exactly `points` expected loss; None if impossible."""
    loss = Fraction(points, 100) * len(rates)  # expected passes lost per run
    hit = range(len(rates)) if spread == "even" else hit_tasks(rates)
    flip = loss / sum(rates[i] for i in hit)
    if flip > 1:
        return None
    out = list(rates)
    for i in hit:
        out[i] = rates[i] * (1 - flip)
    return out


def disagreement(rates: list[Fraction]) -> float:
    """The share of tasks on which two independent runs differ."""
    return float(sum(2 * rate * (1 - rate) for rate in rates) / len(rates))


def sampler(rates: list[Fraction]) -> tuple[int, list[tuple[int, float]]]:
    """(bits of the tasks that always pass, (bit, rate) for the tasks that sometimes do)."""
    sure = sum(1 << i for i, rate in enumerate(rates) if rate == 1)
    return sure, [(1 << i, float(rate)) for i, rate in enumerate(rates) if 0 < rate < 1]


def draw(rng: random.Random, sure: int, flaky: list[tuple[int, float]]) -> int:
    """One fresh run as a bit mask of passed tasks."""
    return sure + sum(bit for bit, rate in flaky if rng.random() < rate)


def oracle_logs() -> list[tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """Per oracle stake: log factors (lost, same, won) at the 2-point and 5-point margins."""
    out = []
    for a in ORACLE_STAKES:
        q = a / core.UNIT
        m = core.TAU_J / core.GRID
        block = (1 - q * (m - 1) / (1 + m), 1 - q * m / (1 + m), 1 - q)
        m = core.DELTA_J / core.GRID
        passed = (1 - q, 1 + q * m / (1 - m), 1 + q * (1 + m) / (1 - m))
        out.append((tuple(map(math.log, block)), tuple(map(math.log, passed))))
    return out


ORACLE_LOGS = oracle_logs()
LOG_BAR = math.log(core.BAR)


def oracle_verdicts(base: list[int], cand: list[int], n: int) -> list[int]:
    """The two-margin verdict of every single oracle stake, in floating point."""
    counts = []
    minus = plus = 0
    for r, (old, new) in enumerate(zip(base, cand, strict=True)):
        minus += (old & ~new).bit_count()
        plus += (new & ~old).bit_count()
        counts.append((minus, n * (r + 1) - minus - plus, plus))
    verdicts = []
    for block, passed in ORACLE_LOGS:
        verdict = core.OPEN
        for lost, same, won in counts:
            if lost * block[0] + same * block[1] + won * block[2] >= LOG_BAR:
                verdict = core.BLOCK
            elif lost * passed[0] + same * passed[1] + won * passed[2] >= LOG_BAR:
                verdict = core.PASS
            if verdict != core.OPEN:
                break
        verdicts.append(verdict)
    return verdicts


def stake_sets(n: int, planned: int) -> dict[str, tuple[int, ...]]:
    """The shipped and wide stakes and the three candidates for this suite and budget."""
    sets = {"shipped": core.SHIPPED, "wide": core.WIDE}
    sets.update({rule: core.stake_set(rule, n, planned) for rule in core.CANDIDATES})
    return sets


def chunk(job: Job) -> tuple[Job, core.Tally, list[list[int]]]:
    """Simulate one chunk of comparisons of one cell."""
    pattern, n, planned, points, spread, reps, index = job
    rng = random.Random(f"gate-1|sim|{pattern}|{n}|{planned}|{points}|{spread}|{index}")
    rates = task_rates(pattern, n)
    changed = new_rates(rates, points, spread)
    assert changed is not None
    old_side, new_side = sampler(rates), sampler(changed)
    sets = stake_sets(n, planned)
    classical = (n, planned) in CLASSICAL
    mask = (1 << n) - 1
    core.endpoints.cache_clear()
    tally = core.Tally()
    oracle = [[0, 0, 0] for _ in ORACLE_STAKES]
    for _ in range(reps):
        old = [draw(rng, *old_side) for _ in range(planned)]
        new = [draw(rng, *new_side) for _ in range(planned)]
        tally.add(*core.evaluate(old, new, mask, n, sets, classical), 2 * points)
        for counts, verdict in zip(oracle, oracle_verdicts(old, new, n), strict=True):
            counts[verdict] += 1
    return job, tally, oracle


def cells() -> list[tuple[str, int, int, int, str]]:
    """Every cell of the grid. With no loss the two spreads are the same, so one is run."""
    return [
        (pattern, n, planned, points, spread)
        for pattern in PATTERNS
        for n in SIZES
        for planned in ROUNDS
        for points in LOSSES
        for spread in (SPREADS if points else SPREADS[:1])
    ]


def simulate(workers: int, scale: float) -> list[dict[str, Any]]:
    """Run the whole grid and return one row per cell."""
    jobs: list[Job] = []
    skipped = set()
    for cell in cells():
        pattern, n, planned, points, spread = cell
        if new_rates(task_rates(pattern, n), points, spread) is None:
            skipped.add(cell)
            continue
        reps = max(CHUNK, round(REPS[n][planned] * scale / CHUNK) * CHUNK)
        jobs += [(*cell, CHUNK, index) for index in range(reps // CHUNK)]
    jobs.sort(key=lambda job: (-job[1] * job[2], job))  # the slow chunks first
    tallies: dict[tuple[str, int, int, int, str], core.Tally] = {}
    oracles: dict[tuple[str, int, int, int, str], list[list[int]]] = {}
    started = time.monotonic()
    with Pool(workers) as pool:
        for done, (job, tally, oracle) in enumerate(pool.imap_unordered(chunk, jobs), 1):
            tallies.setdefault(job[:5], core.Tally()).merge(tally)
            mine = oracles.setdefault(job[:5], [[0, 0, 0] for _ in ORACLE_STAKES])
            for counts, more in zip(mine, oracle, strict=True):
                for code, count in enumerate(more):
                    counts[code] += count
            if done % 200 == 0:
                print(f"{done}/{len(jobs)} chunks, {time.monotonic() - started:.0f}s", flush=True)
    rows = []
    for cell in cells():
        pattern, n, planned, points, spread = cell
        key = {"pattern": pattern, "n": n, "K": planned, "loss": points, "spread": spread}
        if cell in skipped:
            rows.append({**key, "reps": 0, "skipped": "flip probability above 1"})
            continue
        row = tallies[cell].row(**key)
        row["reps"] = row.pop("splits")
        row["stakes"] = {name: list(stakes) for name, stakes in stake_sets(n, planned).items()}
        by_stake = {str(a): counts for a, counts in zip(ORACLE_STAKES, oracles[cell], strict=True)}
        best = max(ORACLE_STAKES, key=lambda a: (by_stake[str(a)][core.BLOCK], -a))
        row["oracle"] = {"best_stake": best, "block": by_stake[str(best)][core.BLOCK]}
        row["oracle"]["by_stake"] = by_stake
        rows.append(row)
    return rows


def share(count: int, reps: int) -> Fraction:
    """A count as an exact share of the comparisons."""
    return Fraction(count, reps)


def percent(value: Fraction) -> float:
    """A share as a percentage, rounded for the output files."""
    return round(float(value) * 100, 3)


def cell_key(row: dict[str, Any]) -> dict[str, Any]:
    """The fields that name a cell."""
    return {field: row[field] for field in ("pattern", "n", "K", "loss", "spread")}


def select(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply SELECTION.md to the grid, mechanically."""
    run = [row for row in rows if row["reps"]]
    names: dict[str, Any] = {}
    for name in INTERVALS:
        failing, near = [], []
        worst = Fraction(0)
        for row in run:
            for side in SIDES:
                wrong = share(row["interval"][name][side], row["reps"])
                worst = max(worst, wrong)
                entry = {**cell_key(row), "side": side, "reps": row["reps"]}
                entry["wrong"] = row["interval"][name][side]
                entry["wrong_percent"] = percent(wrong)
                if wrong > LINE:
                    failing.append(entry)
                if abs(wrong - LINE) <= NEAR:
                    near.append(entry)
        behind = []
        scores = {}
        for row in run:
            if (row["n"], row["K"]) == (50, 5) and row["loss"] == 10:
                mine = share(row["gates"][name][core.BLOCK], row["reps"])
                ref = share(row["gates"]["shipped"][core.BLOCK], row["reps"])
                if mine < ref - SLACK:
                    entry = {**cell_key(row), "block_percent": percent(mine)}
                    behind.append({**entry, "shipped_block_percent": percent(ref)})
            if (row["n"], row["K"], row["loss"], row["spread"]) == (500, 5, 5, "even"):
                scores[row["pattern"]] = share(row["gates"][name][core.BLOCK], row["reps"])
        names[name] = {
            "candidate": name in core.CANDIDATES,
            "eligible": not failing and not behind,
            "rule_1_failing_cells": failing,
            "rule_1_worst_wrong_percent": percent(worst),
            "rule_1_cells_within_0.3_points_of_line": near,
            "rule_2_failing_cells": behind,
            "block_5pt_even_n500_K5_percent": {p: percent(v) for p, v in scores.items()},
            "score_percent": percent(min(scores.values())),
            "score": min(scores.values()),
        }
    eligible = [name for name in core.CANDIDATES if names[name]["eligible"]]
    headline = "none"
    if eligible:
        top = max(names[name]["score"] for name in eligible)
        tied = [name for name in eligible if top - names[name]["score"] <= TIE]
        headline = min(tied, key=lambda name: (len(core.CANDIDATES[name]), -names[name]["score"]))
    for stats in names.values():
        del stats["score"]
    patterns = {
        pattern: {
            str(n): {
                "mean_rate": round(float(sum(task_rates(pattern, n)) / n), 4),
                "pair_disagreement": round(disagreement(task_rates(pattern, n)), 4),
            }
            for n in SIZES
        }
        for pattern in PATTERNS
    }
    return {
        "rule": "SELECTION.md",
        "headline": headline,
        "eligible_candidates": eligible,
        "names": names,
        "cells_run": len(run),
        "cells_skipped": [cell_key(row) for row in rows if not row["reps"]],
        "patterns": patterns,
    }


def readme(rows: list[dict[str, Any]], selection: dict[str, Any]) -> str:
    """A short page with the key cells, written from the grid."""
    columns = (*INTERVALS, "tost_bonf", "oracle")
    lines = [
        "# Gate-1 simulation: key cells",
        "",
        "Written by `simulate.py`; do not edit. The full grid is in [grid.json](grid.json)",
        "and the rule of [SELECTION.md](../SELECTION.md) is applied in",
        "[selection.json](selection.json).",
        "",
        "Share of comparisons blocked, in percent, with five planned rounds and an evenly",
        "spread loss. `oracle` is not a method: it is the best single stake for that cell,",
        "picked after the fact on the same draws, so it reads a little high.",
        "",
        "| Pattern | Tasks | Loss | " + " | ".join(f"`{name}`" for name in columns) + " |",
        "|---|---|---|" + "---|" * len(columns),
    ]
    for row in rows:
        picked = (row["K"], row["spread"]) == (5, "even") and row["loss"] in (5, 10)
        if not picked or row["n"] not in (500, 50) or not row["reps"]:
            continue
        values = []
        for name in columns:
            if name == "oracle":
                block = row["oracle"]["block"]
                values.append(f"{100 * block / row['reps']:.1f} (a={row['oracle']['best_stake']})")
            else:
                values.append(f"{100 * row['gates'][name][core.BLOCK] / row['reps']:.1f}")
        cells_text = " | ".join(values)
        lines.append(f"| {row['pattern']} | {row['n']} | {row['loss']} pt | {cells_text} |")
    lines += [
        "",
        "## Selection",
        "",
        "| Name | Worst wrong-statement share | Cells over 1.0% | Behind shipped (rule 2) |"
        " Min 5-point block share, 500 tasks | Eligible |",
        "|---|---|---|---|---|---|",
    ]
    for name, stats in selection["names"].items():
        verdict = "yes" if stats["eligible"] else "no"
        verdict = verdict if stats["candidate"] else "not a candidate"
        lines.append(
            f"| `{name}` | {stats['rule_1_worst_wrong_percent']:.2f}% |"
            f" {len(stats['rule_1_failing_cells'])} | {len(stats['rule_2_failing_cells'])} |"
            f" {stats['score_percent']:.1f}% |"
            f" {verdict} |"
        )
    reps = sorted({row["reps"] for row in rows if row["reps"]})
    lines += [
        "",
        f"Headline: **{selection['headline']}**.",
        "",
        f"{selection['cells_run']} cells were run with {reps[0]:,} to {reps[-1]:,} comparisons",
        f"each; {len(selection['cells_skipped'])} cells were skipped because the loss cannot",
        "fit on a tenth of the tasks. With 1,000 comparisons a share near 1% is known to",
        "about 0.3 points; `selection.json` lists the cells that close to the line.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "sim")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--scale", type=float, default=1.0, help="multiply every cell's reps")
    args = parser.parse_args()
    started = time.monotonic()
    rows = simulate(args.workers, args.scale)
    selection = select(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    grid = "[\n" + ",\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n]\n"
    (args.out / "grid.json").write_text(grid, encoding="utf-8")
    text = json.dumps(selection, indent=1, sort_keys=True) + "\n"
    (args.out / "selection.json").write_text(text, encoding="utf-8")
    (args.out / "README.md").write_text(readme(rows, selection), encoding="utf-8")
    for name, stats in selection["names"].items():
        print(
            name,
            "eligible" if stats["eligible"] else "not eligible",
            f"worst wrong {stats['rule_1_worst_wrong_percent']}%",
            f"score {stats['score_percent']}%",
        )
    print(f"headline: {selection['headline']} ({time.monotonic() - started:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
