"""Gate-0: replay release gates on real agent reruns where the right answer is known.

The protocol is PREREGISTRATION-gate-0.md, one directory up. This file is the main
count. It reads the report files that fetch.py downloaded, and writes four files:

    counts.jsonl    one row per (class, version, setups, planted loss, task set, budget)
    runs.jsonl      per setup and task set: run totals and the per-task pass histogram
    shuffles.jsonl  per setup: the spread of run totals, real and in each shuffled version
    reports.jsonl   per setup and run: how many task ids each list of the report holds

    python gate0.py DATA_DIR OUT_DIR [--workers N]

Every ARCI gate with the shipped stakes is computed by the shipped kernel
(arci.change_rule). The wider-stakes variant uses the integer code in `crossed`,
which the tests compare with the kernel on the shipped stakes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from functools import cache
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from arci.change_rule import Design, FactorGrid, RoundState, Wealth
from arci.schema import Verdict

SEED = "gate-0"
RUNS = 10
GRID = 200  # margins are j/200, half a point apart
TAU_J, DELTA_J, SHIPPED_J = 4, 10, 20  # 2, 5 and 10 points on that grid
BAR = 40
SHIPPED = (2, 1)  # stakes 1/4 and 1/2, written as powers of two
WIDE = (4, 3, 2, 1)  # stakes 1/16, 1/8, 1/4 and 1/2
STAKES = {"shipped": SHIPPED, "wide": WIDE}
Z = 1.959963984540054
# Squared Student t percentiles. T_SQUARED: 97.5th, n - 1 degrees of freedom.
T_SQUARED = {50: Fraction("2.009575") ** 2, 500: Fraction("1.964729") ** 2}
# T_BONF[(n, k)]: the (1 - 0.025/k) percentile, n - 1 degrees of freedom (k looks).
T_BONF = {
    (50, 1): Fraction("2.009575") ** 2,
    (50, 2): Fraction("2.312375") ** 2,
    (50, 3): Fraction("2.478953") ** 2,
    (50, 5): Fraction("2.679952") ** 2,
    (500, 1): Fraction("1.964729") ** 2,
    (500, 2): Fraction("2.248187") ** 2,
    (500, 3): Fraction("2.402079") ** 2,
    (500, 5): Fraction("2.585718") ** 2,
}
# T_RUN[k]: 97.5th percentile, 2k - 2 degrees of freedom (k runs per side).
T_RUN = {2: Fraction("4.302653") ** 2, 3: Fraction("2.776445") ** 2, 5: Fraction("2.306004") ** 2}
TAU, DELTA = Fraction(TAU_J, GRID), Fraction(DELTA_J, GRID)
BLOCK, PASS, OPEN = 0, 1, 2
FILES = ("counts.jsonl", "runs.jsonl", "shuffles.jsonl", "reports.jsonl")
GATES = (
    "drop_any",
    "drop_2pt",
    "drop_5pt",
    "wilson",
    "fisher",
    "sign",
    "sign_peek",
    "tost",
    "tost_peek",
    "tost_bonf",
    "run_t",
    "arci_shipped",
    "arci_2_10",
    "arci_2_5",
    "arci_2_5_wide",
)
# setup -> (scaffold, model, temperature setting), read from the directory name.
SETUPS = {
    "nano-agent-Qwen_Qwen3-32B": ("nano-agent", "qwen3-32b", "default"),
    "nano-agent-Qwen_Qwen3-32B-temp0": ("nano-agent", "qwen3-32b", "temp0"),
    "nano-agent-agentica-org_DeepSWE-Preview": ("nano-agent", "deepswe", "default"),
    "nano-agent-agentica-org_DeepSWE-Preview__temp0": ("nano-agent", "deepswe", "temp0"),
    "nano-agent-mistral_devstral-2512": ("nano-agent", "devstral", "default"),
    "nano-agent-mistral_devstral-2512__temp0": ("nano-agent", "devstral", "temp0"),
    "r2e-gym-Qwen_Qwen3-32B": ("r2e-gym", "qwen3-32b", "default"),
    "r2e-gym-Qwen_Qwen3-32B__temp0": ("r2e-gym", "qwen3-32b", "temp0"),
    "r2e-gym-agentica-org__DeepSWE-preview": ("r2e-gym", "deepswe", "default"),
    "r2e-gym-agentica-org__DeepSWE-preview__temp0": ("r2e-gym", "deepswe", "temp0"),
    "r2e-gym-mistral_devstral-2512": ("r2e-gym", "devstral", "default"),
    "r2e-gym-mistral_devstral-2512__temp0": ("r2e-gym", "devstral", "temp0"),
}


@dataclass(frozen=True)
class Params:
    budgets: tuple[int, ...] = (1, 2, 3, 5)
    splits: int = 200
    subsets: int = 10
    subset_size: int = 50
    shuffles: int = 20  # shuffled versions replayed through every gate
    spread_shuffles: int = 199  # shuffled versions used only for the run-drift test
    losses: tuple[int, ...] = (2, 5, 10)  # planted losses, in points


@dataclass(frozen=True)
class Data:
    tasks: tuple[str, ...]  # sorted; bit i of a run is task i
    runs: dict[str, tuple[int, ...]]  # setup -> one pass bitmask per run index
    # setup -> per run, the length of every "*_ids" list in the report file
    reports: dict[str, tuple[dict[str, int], ...]] = field(default_factory=dict)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def by_hash(items: Iterable[Any], label: str) -> list[Any]:
    """Items in ascending order of SHA-256(label + str(item))."""
    return sorted(items, key=lambda item: digest(f"{label}{item}"))


# --- exact wealth at any margin -------------------------------------------------------


def crossed(stakes: tuple[int, ...], side: str, j: int, minus: int, zero: int, plus: int) -> bool:
    """Has the equal-weight mixture over stakes reached BAR at margin j/GRID?

    side "block" tests "loss <= margin" with factors 1 - q(d + m)/(1 + m);
    side "pass" tests "loss >= margin" with factors 1 + q(d + m)/(1 - m).
    d is new minus old on one pair: -1 (minus), 0 or +1 (plus).
    """
    pairs = minus + zero + plus
    top = max(stakes)
    scale = GRID + j if side == "block" else GRID - j
    total = 0
    for e in stakes:
        s = (1 << e) * scale
        if side == "block":
            lose, same, win = s + GRID - j, s - j, s - GRID - j
        else:
            lose, same, win = s - GRID + j, s + j, s + GRID + j
        total += (lose**minus * same**zero * win**plus) << ((top - e) * pairs)
    return total >= (BAR * len(stakes) * scale**pairs) << (top * pairs)


@cache
def shipped_grid(side: str, j: int) -> FactorGrid:
    m = Fraction(j, GRID)
    return FactorGrid.build(1, -m, -(1 + m) if side == "block" else 1 - m, BAR)


def crossed_shipped(side: str, j: int, minus: int, zero: int, plus: int) -> bool:
    """The same question for the shipped stakes, answered by the shipped kernel."""
    wealth = Wealth(shipped_grid(side, j))
    wealth.advance(((-1, minus), (0, zero), (1, plus)))
    return wealth.crossed


def log_wealth(
    stakes: tuple[int, ...], side: str, j: int, minus: int, zero: int, plus: int
) -> float:
    """Floating-point estimate, used only to choose where the exact search starts."""
    m = j / GRID
    logs: list[float] = []
    for e in stakes:
        q = 1 / (1 << e)
        if side == "block":
            lose, same, win = 1 - q * (m - 1) / (1 + m), 1 - q * m / (1 + m), 1 - q
        else:
            lose, same, win = 1 - q, 1 + q * m / (1 - m), 1 + q * (1 + m) / (1 - m)
        logs.append(minus * math.log(lose) + zero * math.log(same) + plus * math.log(win))
    top = max(logs)
    return top + math.log(sum(math.exp(v - top) for v in logs) / len(logs))


@cache
def endpoints(stakes: tuple[int, ...], minus: int, zero: int, plus: int) -> tuple[int, int]:
    """(lo, hi) on the margin grid for one look at these cumulative counts.

    lo is the largest j in -199..199 whose "block" wealth reached BAR (-200 if none):
    the look supports "loss > lo/200". hi is the smallest j whose "pass" wealth reached
    BAR (200 if none): the look supports "loss < hi/200". Wealth is monotone in j on
    each side (PROOF.md), so a guess plus an exact walk finds the exact answer.
    """

    def exact(side: str, j: int) -> bool:
        if stakes == SHIPPED:
            return crossed_shipped(side, j, minus, zero, plus)
        return crossed(stakes, side, j, minus, zero, plus)

    bar = math.log(BAR)
    low, high = -GRID, GRID - 1  # invariant: float says low crossed, high + 1 not
    while low < high:
        mid = (low + high + 1) // 2
        if log_wealth(stakes, "block", mid, minus, zero, plus) >= bar:
            low = mid
        else:
            high = mid - 1
    lo = low
    while lo > -GRID and not exact("block", lo):
        lo -= 1
    while lo < GRID - 1 and exact("block", lo + 1):
        lo += 1

    low, high = -GRID + 1, GRID
    while low < high:
        mid = (low + high) // 2
        if log_wealth(stakes, "pass", mid, minus, zero, plus) >= bar:
            high = mid
        else:
            low = mid + 1
    hi = low
    while hi < GRID and not exact("pass", hi):
        hi += 1
    while hi > -GRID + 1 and exact("pass", hi - 1):
        hi -= 1
    return lo, hi


# --- gates that are not ARCI ----------------------------------------------------------


def wilson(successes: int, trials: int) -> tuple[float, float]:
    p = successes / trials
    scale = 1 + Z * Z / trials
    centre = (p + Z * Z / (2 * trials)) / scale
    half = Z * math.sqrt(p * (1 - p) / trials + Z * Z / (4 * trials * trials)) / scale
    return centre - half, centre + half


def wilson_block(base: int, cand: int, trials: int) -> bool:
    return wilson(cand, trials)[1] < wilson(base, trials)[0]


def fisher_block(base: int, cand: int, trials: int) -> bool:
    """One-sided Fisher exact test: P(new passes <= observed | margins) < 1/40."""
    if cand >= base:
        return False
    passes, total = base + cand, 2 * trials
    whole = math.comb(total, trials)
    x = cand
    term = math.comb(passes, x) * math.comb(total - passes, trials - x)
    tail = 0
    lowest = max(0, passes - trials)
    while True:
        tail += term
        if 40 * tail >= whole:
            return False
        if x == lowest:
            return True
        # term(x - 1) / term(x); below the mode this ratio is under 1 and keeps falling,
        # so the rest of the tail is at most term * ratio / (1 - ratio).
        up = x * (total - passes - trials + x)
        down = (passes - x + 1) * (trials - x + 1)
        if up < down and 40 * (tail * (down - up) + term * up) < whole * (down - up):
            return True
        term = term * up // down
        x -= 1


@cache
def sign_block(minus: int, plus: int) -> bool:
    """Exact one-sided sign test on discordant pairs: P(X >= minus) < 1/40."""
    if minus <= plus:
        return False
    pairs = minus + plus
    tail = sum(math.comb(pairs, x) for x in range(minus, pairs + 1))
    return 40 * tail < 1 << pairs


def two_margin(loss: Fraction, limit: Fraction) -> int:
    """BLOCK, PASS or OPEN for an estimated loss and a squared half-width `limit`."""
    if loss > TAU and (loss - TAU) ** 2 > limit:
        return BLOCK
    if loss < DELTA and (DELTA - loss) ** 2 > limit:
        return PASS
    return OPEN


def tost(minus: int, plus: int, squares: int, n: int, rounds: int, t_squared: Fraction) -> int:
    """Paired test with the two margins, tasks as the sampling unit.

    Each task's difference is d_t = (new passes - old passes) / rounds. `squares` is
    the sum over tasks of (rounds * d_t) ** 2.
    """
    total = plus - minus
    loss = Fraction(-total, n * rounds)
    variance = Fraction(squares * n - total * total, n * (n - 1) * rounds * rounds)
    return two_margin(loss, t_squared * variance / n)


def run_t(old_totals: Sequence[int], new_totals: Sequence[int], n: int) -> int:
    """Two-margin pooled t test with whole runs as the sampling unit; OPEN for one run."""
    k = len(old_totals)
    if k not in T_RUN:
        return OPEN
    loss = Fraction(sum(old_totals) - sum(new_totals), n * k)
    squares = sum(
        k * sum(t * t for t in totals) - sum(totals) ** 2 for totals in (old_totals, new_totals)
    )  # k times the two sums of squared deviations of the run totals
    pooled = Fraction(squares, k * (2 * k - 2) * n * n)  # pooled variance of a run's pass rate
    return two_margin(loss, T_RUN[k] * pooled * 2 / k)


# --- one comparison -------------------------------------------------------------------


@cache
def shipped_design(n: int) -> Design:
    return Design(n, Fraction(SHIPPED_J, GRID), "none")


CODE = {Verdict.BLOCK: BLOCK, Verdict.PASS: PASS, Verdict.INCONCLUSIVE: OPEN}


def evaluate(
    base: Sequence[int], cand: Sequence[int], mask: int, n: int
) -> tuple[dict[str, int], dict[str, tuple[int, int]], int]:
    """Every gate's verdict, each interval's (lo, hi), and old passes minus new passes.

    base[r] and cand[r] are the pass bitmasks of round r + 1. A sequential gate stops
    at its first BLOCK or PASS; the interval keeps narrowing over all rounds.
    """
    rounds = len(base)
    state = RoundState(shipped_design(n))
    verdict = dict.fromkeys(GATES, OPEN)
    interval = dict.fromkeys(STAKES, (-GRID, GRID))
    minus = plus = cross = 0
    old_totals: list[int] = []
    new_totals: list[int] = []
    won_before: list[int] = []
    lost_before: list[int] = []
    for r in range(rounds):
        old, new = base[r] & mask, cand[r] & mask
        lost, won = old & ~new, new & ~old
        for won_then, lost_then in zip(won_before, lost_before, strict=True):
            cross += (won & won_then).bit_count() + (lost & lost_then).bit_count()
            cross -= (won & lost_then).bit_count() + (lost & won_then).bit_count()
        won_before.append(won)
        lost_before.append(lost)
        minus += lost.bit_count()
        plus += won.bit_count()
        old_totals.append(old.bit_count())
        new_totals.append(new.bit_count())
        zero = n * (r + 1) - minus - plus

        now = CODE[state.advance(lost.bit_count(), won.bit_count(), new.bit_count(), 0, {}, 0)]
        if verdict["arci_shipped"] == OPEN:
            verdict["arci_shipped"] = now
        for name, stakes in STAKES.items():
            lo, hi = endpoints(stakes, minus, zero, plus)
            gates = (
                (("arci_2_5", DELTA_J), ("arci_2_10", SHIPPED_J))
                if name == "shipped"
                else (("arci_2_5_wide", DELTA_J),)
            )
            for gate, delta in gates:
                if verdict[gate] == OPEN:
                    verdict[gate] = BLOCK if lo >= TAU_J else PASS if hi <= delta else OPEN
            interval[name] = (max(interval[name][0], lo), min(interval[name][1], hi))
        # The shipped rule read off the interval must agree with the shipped RoundState.
        lo, hi = interval["shipped"]
        derived = BLOCK if lo >= SHIPPED_J else PASS if hi <= SHIPPED_J else OPEN
        if derived != now:
            raise AssertionError("interval and shipped RoundState disagree")

        if verdict["sign_peek"] == OPEN and sign_block(minus, plus):
            verdict["sign_peek"] = BLOCK
        squares = minus + plus + 2 * cross
        if verdict["tost_peek"] == OPEN:
            verdict["tost_peek"] = tost(minus, plus, squares, n, r + 1, T_SQUARED[n])
        if verdict["tost_bonf"] == OPEN:
            verdict["tost_bonf"] = tost(minus, plus, squares, n, r + 1, T_BONF[(n, rounds)])

    trials = n * rounds
    base_total, cand_total = sum(old_totals), sum(new_totals)
    drop = base_total - cand_total
    verdict["drop_any"] = BLOCK if drop > 0 else PASS
    verdict["drop_2pt"] = BLOCK if 50 * drop >= trials else PASS
    verdict["drop_5pt"] = BLOCK if 20 * drop >= trials else PASS
    verdict["wilson"] = BLOCK if wilson_block(base_total, cand_total, trials) else PASS
    verdict["fisher"] = BLOCK if fisher_block(base_total, cand_total, trials) else PASS
    verdict["sign"] = BLOCK if sign_block(minus, plus) else PASS
    if verdict["sign_peek"] == OPEN:
        verdict["sign_peek"] = PASS
    verdict["tost"] = tost(minus, plus, minus + plus + 2 * cross, n, rounds, T_SQUARED[n])
    verdict["run_t"] = run_t(old_totals, new_totals, n)
    return verdict, interval, drop


# --- splits, task sets, shuffles and planted losses -----------------------------------


def splits_same(setup: str, k: int, params: Params) -> list[tuple[tuple[int, ...], ...]]:
    """Class A and B: (old runs, new runs) drawn from one setup's ten runs."""
    if k == 1:
        return [((b,), (c,)) for b in range(RUNS) for c in range(RUNS) if b != c]
    found: list[tuple[tuple[int, ...], ...]] = []
    for i in range(params.splits):
        order = by_hash(range(RUNS), f"{SEED}|A|{setup}|k={k}|i={i}|run=")
        found.append((tuple(order[:k]), tuple(order[k : 2 * k])))
    return found


def splits_change(old: str, new: str, k: int, params: Params) -> list[tuple[tuple[int, ...], ...]]:
    """Class C: old runs from one setup, new runs from another."""
    if k == 1:
        return [((b,), (c,)) for b in range(RUNS) for c in range(RUNS)]
    found: list[tuple[tuple[int, ...], ...]] = []
    for i in range(params.splits):
        label = f"{SEED}|C|{old}|{new}|k={k}|i={i}"
        found.append(
            (
                tuple(by_hash(range(RUNS), f"{label}|old|run=")[:k]),
                tuple(by_hash(range(RUNS), f"{label}|new|run=")[:k]),
            )
        )
    return found


def task_sets(data: Data, params: Params) -> list[tuple[str, int, tuple[int, ...]]]:
    """(name, mask, task indices): every task, then the fixed subsets."""
    index = {task: i for i, task in enumerate(data.tasks)}
    everything = tuple(range(len(data.tasks)))
    sets = [("all", (1 << len(data.tasks)) - 1, everything)]
    for s in range(params.subsets):
        chosen = by_hash(data.tasks, f"{SEED}|subset|{s}|")[: params.subset_size]
        members = tuple(sorted(index[task] for task in chosen))
        sets.append((f"s{s}", sum(1 << i for i in members), members))
    return sets


def shuffled(data: Data, setup: str, version: int) -> tuple[int, ...]:
    """Each task's ten outcomes moved between runs; run totals lose any shared drift."""
    runs = data.runs[setup]
    out = [0] * RUNS
    for i, task in enumerate(data.tasks):
        order = by_hash(range(RUNS), f"{SEED}|shuffle|{version}|{setup}|{task}|run=")
        for j, source in enumerate(order):
            out[j] |= (runs[source] >> i & 1) << i
    return tuple(out)


def flip_draws(data: Data, setup: str, k: int, i: int, run: int) -> list[int]:
    """One 64-bit draw per task for new-side run `run` of split i at budget k."""
    label = f"{SEED}|flip|{setup}|k={k}|i={i}|"
    return [int(digest(f"{label}{task}|run={run}")[:16], 16) for task in data.tasks]


def passes(runs: Sequence[int], mask: int) -> int:
    return sum((run & mask).bit_count() for run in runs)


def flip_limit(points: int, n: int, total_passes: int) -> int | None:
    """Largest draw that flips, for a planted loss of `points`; None when it is skipped.

    A pass is flipped with probability f = (points/100) / (pass rate over all ten runs),
    so the planted loss is `points` on average over the runs. Setups whose pass rate on
    the task set is under twice the loss are skipped.
    """
    trials = RUNS * n
    if total_passes * 100 < 2 * points * trials:
        return None
    return (points * trials * (1 << 64) - 1) // (100 * total_passes)


# --- counting -------------------------------------------------------------------------


class Tally:
    def __init__(self) -> None:
        self.splits = 0
        self.drop_sum = 0
        self.gates = {gate: [0, 0, 0] for gate in GATES}
        self.interval = {
            name: {"claims_more": 0, "claims_less": 0, "lo_sum": 0, "hi_sum": 0, "width": {}}
            for name in STAKES
        }

    def add(
        self, verdict: dict[str, int], interval: dict[str, tuple[int, int]], drop: int, truth: int
    ) -> None:
        self.splits += 1
        self.drop_sum += drop
        for gate, code in verdict.items():
            self.gates[gate][code] += 1
        for name, (lo, hi) in interval.items():
            stats = self.interval[name]
            stats["claims_more"] += lo >= truth
            stats["claims_less"] += hi <= truth
            stats["lo_sum"] += lo
            stats["hi_sum"] += hi
            stats["width"][hi - lo] = stats["width"].get(hi - lo, 0) + 1

    def row(self, **key: Any) -> dict[str, Any]:
        interval = {
            name: {**stats, "width": sorted(stats["width"].items())}
            for name, stats in self.interval.items()
        }
        return {
            **key,
            "splits": self.splits,
            "drop_sum": self.drop_sum,
            "gates": self.gates,
            "interval": interval,
        }


def rows_same(data: Data, params: Params, setup: str, version: str) -> list[dict[str, Any]]:
    """Class A for one setup: version "real" or "shuffle-N"."""
    runs = data.runs[setup] if version == "real" else shuffled(data, setup, int(version[8:]))
    rows: list[dict[str, Any]] = []
    for name, mask, members in task_sets(data, params):
        for k in params.budgets:
            tally = Tally()
            for old, new in splits_same(setup, k, params):
                tally.add(
                    *evaluate([runs[r] for r in old], [runs[r] for r in new], mask, len(members)),
                    0,
                )
            rows.append(
                tally.row(
                    **{"class": "A", "version": version, "old": setup, "new": setup},
                    loss=0,
                    set=name,
                    n=len(members),
                    k=k,
                )
            )
    return rows


def rows_planted(data: Data, params: Params, setup: str) -> list[dict[str, Any]]:
    """Class B for one setup: class A's real splits with passes flipped on the new side."""
    runs = data.runs[setup]
    sets = task_sets(data, params)
    limits = {
        (name, points): flip_limit(points, len(members), passes(runs, mask))
        for name, mask, members in sets
        for points in params.losses
    }
    tallies = {
        (name, points, k): Tally()
        for (name, points), limit in limits.items()
        if limit is not None
        for k in params.budgets
    }
    for k in params.budgets:
        for i, (old, new) in enumerate(splits_same(setup, k, params)):
            draws = [flip_draws(data, setup, k, i, run) for run in new]
            for name, mask, members in sets:
                for points in params.losses:
                    limit = limits[(name, points)]
                    if limit is None:
                        continue
                    flipped = [
                        runs[run] & ~sum(1 << t for t in members if draw[t] <= limit)
                        for run, draw in zip(new, draws, strict=True)
                    ]
                    tallies[(name, points, k)].add(
                        *evaluate([runs[r] for r in old], flipped, mask, len(members)), 2 * points
                    )
    sizes = {name: len(members) for name, _, members in sets}
    return [
        tally.row(
            **{"class": "B", "version": "real", "old": setup, "new": setup},
            loss=points,
            set=name,
            n=sizes[name],
            k=k,
        )
        for (name, points, k), tally in tallies.items()
    ]


def rows_change(data: Data, params: Params, old_setup: str, new_setup: str) -> list[dict[str, Any]]:
    """Class C for one ordered pair of setups that differ in one factor."""
    rows: list[dict[str, Any]] = []
    for name, mask, members in task_sets(data, params):
        for k in params.budgets:
            tally = Tally()
            for old, new in splits_change(old_setup, new_setup, k, params):
                tally.add(
                    *evaluate(
                        [data.runs[old_setup][r] for r in old],
                        [data.runs[new_setup][r] for r in new],
                        mask,
                        len(members),
                    ),
                    0,
                )
            rows.append(
                tally.row(
                    **{"class": "C", "version": "real", "old": old_setup, "new": new_setup},
                    loss=None,
                    set=name,
                    n=len(members),
                    k=k,
                )
            )
    return rows


def one_factor_pairs(setups: dict[str, tuple[str, str, str]]) -> list[tuple[str, str]]:
    """Ordered pairs of setups that differ in exactly one of scaffold, model, temperature."""
    return [
        (a, b)
        for a in setups
        for b in setups
        if sum(x != y for x, y in zip(setups[a], setups[b], strict=True)) == 1
    ]


def run_rows(data: Data, params: Params) -> list[dict[str, Any]]:
    """Run totals and the per-task pass histogram, per setup and task set."""
    rows: list[dict[str, Any]] = []
    for setup, runs in data.runs.items():
        for name, mask, members in task_sets(data, params):
            histogram = [0] * (RUNS + 1)
            for t in members:
                histogram[sum(run >> t & 1 for run in runs)] += 1
            totals = [(run & mask).bit_count() for run in runs]
            rows.append(
                {
                    "setup": setup,
                    "set": name,
                    "n": len(members),
                    "run_totals": totals,
                    "task_passes": histogram,
                }
            )
    return rows


# --- input and output -----------------------------------------------------------------


def load(directory: Path, manifest: Path) -> Data:
    """Read the report files, checking each against the registered SHA-256."""
    resolved: dict[str, list[set[str] | None]] = {}
    sizes: dict[str, list[dict[str, int]]] = {}
    universe: set[str] = set()
    lines = manifest.read_text(encoding="utf-8").splitlines()
    for line in lines:
        sha, name, _size, _source = line.split("  ", 3)
        body = (directory / name).read_bytes()
        if hashlib.sha256(body).hexdigest() != sha:
            raise SystemExit(f"hash mismatch: {name}")
        setup, run = name.rsplit("/run-", 1)
        report = json.loads(body)
        lists = {
            key: value
            for key, value in report.items()
            if key.endswith("_ids") and isinstance(value, list)
        }
        for value in lists.values():
            universe.update(value)
        runs = resolved.setdefault(setup, [None] * RUNS)
        number = int(run.removesuffix(".json"))
        if runs[number] is not None:
            raise SystemExit(f"run listed twice: {name}")
        runs[number] = set(report["resolved_ids"])
        sizes.setdefault(setup, [{}] * RUNS)[number] = {k: len(v) for k, v in lists.items()}
    complete = all(run is not None for runs in resolved.values() for run in runs)
    if sorted(resolved) != sorted(SETUPS) or not complete:
        raise SystemExit("manifest does not list ten runs for each registered setup")
    tasks = tuple(sorted(universe))
    index = {task: i for i, task in enumerate(tasks)}
    return Data(
        tasks,
        {
            setup: tuple(sum(1 << index[task] for task in run or ()) for run in runs)
            for setup, runs in resolved.items()
        },
        {setup: tuple(runs) for setup, runs in sizes.items()},
    )


def spread(totals: Sequence[int]) -> int:
    """RUNS * (RUNS - 1) times the sample variance of the run totals, as an integer."""
    return RUNS * sum(t * t for t in totals) - sum(totals) ** 2


def rows_spread(data: Data, params: Params, setup: str) -> list[dict[str, Any]]:
    """Spread of run totals over all tasks: real, then each shuffled version in order."""
    versions = [shuffled(data, setup, v) for v in range(params.spread_shuffles)]
    return [
        {
            "class": "S",
            "setup": setup,
            "spread": spread([run.bit_count() for run in data.runs[setup]]),
            "shuffled_spread": [spread([run.bit_count() for run in runs]) for runs in versions],
        }
    ]


def work(job: tuple[Data, Params, str, tuple[str, ...]]) -> list[dict[str, Any]]:
    data, params, kind, args = job
    if kind == "S":
        return rows_spread(data, params, *args)
    if kind == "A":
        return rows_same(data, params, *args)
    if kind == "B":
        return rows_planted(data, params, *args)
    return rows_change(data, params, *args)


def jobs(
    data: Data, params: Params, setups: dict[str, tuple[str, str, str]]
) -> list[tuple[Data, Params, str, tuple[str, ...]]]:
    versions = ["real", *(f"shuffle-{v}" for v in range(params.shuffles))]
    found: list[tuple[Data, Params, str, tuple[str, ...]]] = []
    found += [(data, params, "A", (setup, version)) for setup in setups for version in versions]
    found += [(data, params, "B", (setup,)) for setup in setups]
    found += [(data, params, "C", pair) for pair in one_factor_pairs(setups)]
    found += [(data, params, "S", (setup,)) for setup in setups]
    return found


def lines(rows: Iterable[dict[str, Any]]) -> str:
    """Canonical text: one compact JSON object per line, keys sorted, lines sorted."""
    return "".join(
        sorted(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in rows)
    )


def count(
    data: Data, params: Params, setups: dict[str, tuple[str, str, str]], workers: int
) -> tuple[str, str, str, str]:
    """The four output texts: counts, runs, shuffles and reports."""
    todo = jobs(data, params, setups)
    if workers > 1:
        with Pool(workers) as pool:
            parts = pool.map(work, todo, chunksize=1)
    else:
        parts = [work(job) for job in todo]
    rows = [row for part in parts for row in part]
    return (
        lines(row for row in rows if row["class"] != "S"),
        lines(run_rows(data, params)),
        lines(row for row in rows if row["class"] == "S"),
        lines(
            {"setup": setup, "run": run, "ids": ids}
            for setup, runs in data.reports.items()
            for run, ids in enumerate(runs)
        ),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--manifest", type=Path, default=Path(__file__).with_name("MANIFEST.sha256")
    )
    args = parser.parse_args(argv)
    data = load(args.data, args.manifest)
    if len(data.tasks) != 500:
        raise SystemExit(f"expected 500 tasks, found {len(data.tasks)}")
    texts = count(data, Params(), SETUPS, args.workers)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in zip(FILES, texts, strict=True):
        (args.out / name).write_text(text, encoding="utf-8")
        print(f"{hashlib.sha256(text.encode('utf-8')).hexdigest()}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
