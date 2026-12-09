"""Gate-1 core: stakes that are a fixed function of suite size, and the exact interval.

A stake is a/64 with a in 1..32. A stake set is a tuple of such a, mixed with equal
weights, exactly as in gate-0 (PROOF.md), whose shipped stakes are (16, 32) and whose
wide stakes are (4, 8, 16, 32) in this notation. Nothing here reads data.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gate-0"))

import gate0  # noqa: E402
from gate0 import BAR, BLOCK, DELTA_J, GRID, OPEN, PASS, TAU_J  # noqa: E402

UNIT = 64  # stakes are multiples of 1/64
CAP = 32  # no stake above 1/2
SHIPPED = (16, 32)
WIDE = (4, 8, 16, 32)
# 2 ln(40) / v0 with v0 = 1/5 is 36.89; the rule uses 37.
HORIZON = 37
# Candidate rules: multiples c of the planned horizon n*K, written as (numerator, denominator).
CANDIDATES = {
    "scaled_1": ((1, 1),),
    "scaled_2": ((1, 2), (1, 1)),
    "scaled_3": ((1, 2), (1, 1), (2, 1)),
}


def stake_unit(n: int, planned: int, num: int, den: int) -> int:
    """The largest a in 1..CAP with (a/64)^2 * n * planned * num/den <= HORIZON."""
    limit = HORIZON * UNIT * UNIT * den
    a = min(CAP, math.isqrt(limit // (n * planned * num)))
    while a > 1 and a * a * n * planned * num > limit:
        a -= 1
    return max(a, 1)


def stake_set(rule: str, n: int, planned: int) -> tuple[int, ...]:
    """The stakes of a candidate rule for n tasks and a planned number of rounds.

    Stakes that round to the same a are kept once, in ascending order.
    """
    return tuple(sorted({stake_unit(n, planned, num, den) for num, den in CANDIDATES[rule]}))


def crossed(stakes: tuple[int, ...], side: str, j: int, minus: int, zero: int, plus: int) -> bool:
    """Has the equal-weight mixture over stakes a/64 reached BAR at margin j/GRID?

    side "block": factors 1 - q(d + m)/(1 + m). side "pass": factors 1 + q(d + m)/(1 - m).
    """
    pairs = minus + zero + plus
    scale = UNIT * (GRID + j if side == "block" else GRID - j)
    total = 0
    for a in stakes:
        if side == "block":
            lose, same, win = scale + a * (GRID - j), scale - a * j, scale - a * (GRID + j)
        else:
            lose, same, win = scale - a * (GRID - j), scale + a * j, scale + a * (GRID + j)
        total += lose**minus * same**zero * win**plus
    return total >= BAR * len(stakes) * scale**pairs


def log_wealth(
    stakes: tuple[int, ...], side: str, j: int, minus: int, zero: int, plus: int
) -> float:
    """Floating-point estimate, used only to choose where the exact search starts."""
    m = j / GRID
    logs: list[float] = []
    for a in stakes:
        q = a / UNIT
        if side == "block":
            lose, same, win = 1 - q * (m - 1) / (1 + m), 1 - q * m / (1 + m), 1 - q
        else:
            lose, same, win = 1 - q, 1 + q * m / (1 - m), 1 + q * (1 + m) / (1 - m)
        logs.append(minus * math.log(lose) + zero * math.log(same) + plus * math.log(win))
    top = max(logs)
    return top + math.log(sum(math.exp(v - top) for v in logs) / len(logs))


@cache
def endpoints(stakes: tuple[int, ...], minus: int, zero: int, plus: int) -> tuple[int, int]:
    """(lo, hi) on the margin grid for one look, as gate0.endpoints, for stakes a/64."""
    bar = math.log(BAR)
    low, high = -GRID, GRID - 1
    while low < high:
        mid = (low + high + 1) // 2
        if log_wealth(stakes, "block", mid, minus, zero, plus) >= bar:
            low = mid
        else:
            high = mid - 1
    lo = low
    while lo > -GRID and not crossed(stakes, "block", lo, minus, zero, plus):
        lo -= 1
    while lo < GRID - 1 and crossed(stakes, "block", lo + 1, minus, zero, plus):
        lo += 1

    low, high = -GRID + 1, GRID
    while low < high:
        mid = (low + high) // 2
        if log_wealth(stakes, "pass", mid, minus, zero, plus) >= bar:
            high = mid
        else:
            low = mid + 1
    hi = low
    while hi < GRID and not crossed(stakes, "pass", hi, minus, zero, plus):
        hi += 1
    while hi > -GRID + 1 and crossed(stakes, "pass", hi - 1, minus, zero, plus):
        hi -= 1
    return lo, hi


def evaluate(
    base: Sequence[int],
    cand: Sequence[int],
    mask: int,
    n: int,
    stake_sets: dict[str, tuple[int, ...]],
    classical: bool = True,
) -> tuple[dict[str, int], dict[str, tuple[int, int]]]:
    """The two-margin verdict (2 and 5 points) and the interval for every stake set.

    With classical=True the verdicts of gate-0's tost, tost_bonf and run_t are added;
    that needs gate-0's t constants for n and the number of rounds.
    """
    rounds = len(base)
    verdict = dict.fromkeys(stake_sets, OPEN)
    interval = dict.fromkeys(stake_sets, (-GRID, GRID))
    if classical:
        verdict["tost_bonf"] = OPEN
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
        for name, stakes in stake_sets.items():
            lo, hi = endpoints(stakes, minus, zero, plus)
            if verdict[name] == OPEN:
                verdict[name] = BLOCK if lo >= TAU_J else PASS if hi <= DELTA_J else OPEN
            interval[name] = (max(interval[name][0], lo), min(interval[name][1], hi))
        if classical and verdict["tost_bonf"] == OPEN:
            verdict["tost_bonf"] = gate0.tost(
                minus, plus, minus + plus + 2 * cross, n, r + 1, gate0.T_BONF[(n, rounds)]
            )
    if classical:
        squares = minus + plus + 2 * cross
        verdict["tost"] = gate0.tost(minus, plus, squares, n, rounds, gate0.T_SQUARED[n])
        verdict["run_t"] = gate0.run_t(old_totals, new_totals, n)
    return verdict, interval


class Tally:
    """Counts of verdicts and of wrong interval statements, per gate name."""

    def __init__(self) -> None:
        self.splits = 0
        self.gates: dict[str, list[int]] = {}
        self.interval: dict[str, dict[str, int]] = {}

    def add(
        self, verdict: dict[str, int], interval: dict[str, tuple[int, int]], truth: int
    ) -> None:
        self.splits += 1
        for gate, code in verdict.items():
            self.gates.setdefault(gate, [0, 0, 0])[code] += 1
        for name, (lo, hi) in interval.items():
            stats = self.interval.setdefault(
                name, {"claims_more": 0, "claims_less": 0, "lo_sum": 0, "hi_sum": 0}
            )
            stats["claims_more"] += lo >= truth
            stats["claims_less"] += hi <= truth
            stats["lo_sum"] += lo
            stats["hi_sum"] += hi

    def merge(self, other: Tally) -> None:
        self.splits += other.splits
        for gate, counts in other.gates.items():
            mine = self.gates.setdefault(gate, [0, 0, 0])
            for code, count in enumerate(counts):
                mine[code] += count
        for name, stats in other.interval.items():
            mine_stats = self.interval.setdefault(name, dict.fromkeys(stats, 0))
            for field, value in stats.items():
                mine_stats[field] += value

    def row(self, **key: object) -> dict[str, object]:
        return {**key, "splits": self.splits, "gates": self.gates, "interval": self.interval}
