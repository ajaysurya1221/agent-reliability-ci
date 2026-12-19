"""Offline four-task wave experiments. No pilot, runner, or decision path."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from random import Random
from typing import Any

from arci import bellman
from arci.hashing import hash_record
from bench.tuned.archive import write

WIDTH = 4
VERSION = "paired-wave/1"
DRAWS = 2000
Pair = tuple[int | None, int | None]


@lru_cache(maxsize=4)
def tables(tasks: int, points: int) -> bellman.Policy:
    """Separate tables with one increment per independent four-pair wave."""
    if tasks not in (100, 200) or points not in (2, 3):
        raise ValueError("unregistered wave campaign")
    # The trinomial proxy assumes all four differences in each wave coincide.
    # The table chooses bets only. A zero action at an unreachable grid cell
    # falls back to the largest admissible stake. No futility in this study.
    waves = tasks // WIDTH
    passing, blocking = [bellman.solve(waves, points, sign, 0, disagreement=1) for sign in (1, -1)]
    digest = hash_record(
        dict(
            version=VERSION,
            tasks=tasks,
            width=WIDTH,
            points=points,
            horizon=bellman.CAP,
            target=bellman.TARGET,
            unit=bellman.UNIT,
            resolution=bellman.RESOLUTION,
            fallback=32,
            passing=passing,
            blocking=blocking,
        )
    )
    return bellman.Policy(passing, blocking, digest)


def sums(pairs: Sequence[Pair], sign: int) -> tuple[int, ...]:
    """Complete each arm against the tested direction, then sum within waves."""
    if sign not in (1, -1) or not pairs or len(pairs) % WIDTH:
        raise ValueError("expected complete fixed-width waves")
    result: list[int] = []
    for first in range(0, len(pairs), WIDTH):
        diff = 0
        for baseline, candidate in pairs[first : first + WIDTH]:
            for grade in (baseline, candidate):
                if grade is not None and (type(grade) is not int or grade not in (0, 1)):
                    raise ValueError("expected binary outcome or missing arm")
            b = int(sign > 0) if baseline is None else baseline
            c = int(sign < 0) if candidate is None else candidate
            diff += c - b
        result.append(diff)
    return tuple(result)


def factor(points: int, sign: int, stake: int, total: int) -> tuple[int, int]:
    """Return numerator and denominator for one wave, not four task bets."""
    if sign not in (1, -1) or points not in (2, 3) or not 1 <= stake <= 32 or abs(total) > WIDTH:
        raise ValueError("invalid wave bet")
    base = WIDTH * bellman.UNIT * (100 - sign * points)
    return base + sign * stake * (100 * total + WIDTH * points), base


@lru_cache(maxsize=16384)
def _product(
    points: int, sign: int, stake: int, counts: tuple[tuple[int, int], ...]
) -> tuple[int, int]:
    numerator = denominator = 1
    for total, count in counts:
        a, b = factor(points, sign, stake, total)
        numerator *= a**count
        denominator *= b**count
    return numerator, denominator


class Monitor:
    """Single-direction exact crossing diagnostic with complete-round looks."""

    def __init__(self, tasks: int, points: int, sign: int) -> None:
        if sign not in (1, -1):
            raise ValueError("invalid direction")
        policy = tables(tasks, points)
        self.table = policy.passing if sign == 1 else policy.blocking
        self.sign = sign
        self.tasks = tasks
        self.points = points
        self.rounds = 0
        self.num = self.den = 1
        self.crossed = False

    def update(self, pairs: Sequence[Pair]) -> bool:
        if len(pairs) != self.tasks:
            raise ValueError("wrong number of tasks")
        return self.update_counts(tuple(sorted(Counter(sums(pairs, self.sign)).items())))

    def update_counts(self, counts: tuple[tuple[int, int], ...]) -> bool:
        if self.crossed or self.rounds >= bellman.CAP:
            raise ValueError("monitor has stopped")
        if any(type(v) is not int or type(n) is not int or n < 0 for v, n in counts) or (
            sum(n for _, n in counts) != self.tasks // WIDTH
        ):
            raise ValueError("invalid wave counts")
        x = bellman.distance(self.num, self.den)
        stake = self.table[bellman.CAP - self.rounds][x] or 32
        a, b = _product(self.points, self.sign, stake, counts)
        self.num *= a
        self.den *= b
        self.rounds += 1
        self.crossed = self.num >= bellman.TARGET * self.den
        return self.crossed


def simulated(tasks: int, points: int, loss: int, draws: int) -> dict[str, Any]:
    """Independent waves, perfectly correlated tasks inside each wave."""
    if loss not in (0, points, 2 * points) or draws <= 0:
        raise ValueError("invalid simulation cell")
    seed = f"{VERSION}/{tasks}/{points}/{loss}"
    random = Random(seed)
    n = tasks // WIDTH
    counts: Counter[str] = Counter()
    invalid: Counter[str] = Counter()
    launches = 0
    for _ in range(draws):
        passing, blocking = Monitor(tasks, points, 1), Monitor(tasks, points, -1)
        wrong_unit = ""
        up = down = False
        for _ in range(bellman.CAP):
            # Each common outcome is replicated four times. Probabilities are
            # 1/200 + loss/100, 1/200 and the remaining probability for ties.
            losses = wins = 0
            for _ in range(n):
                u = random.randrange(200)
                losses += u < 1 + 2 * loss
                wins += u == 199
            row = ((-WIDTH, losses), (0, n - losses - wins), (WIDTH, wins))
            up = passing.update_counts(row)
            down = blocking.update_counts(row)
            # A deliberately invalid ablation. Multiplying four task bets
            # per wave with the same predictable stakes yields W_wave**4.
            if not wrong_unit:
                for direction, monitor in (("pass", passing), ("block", blocking)):
                    # Filter well below 40**(1/4) before large integer powers.
                    if monitor.num > 2 * monitor.den and (
                        monitor.num**WIDTH >= bellman.TARGET * monitor.den**WIDTH
                    ):
                        wrong_unit = direction
                        break
            if up or down:
                if up and down:
                    raise AssertionError("ambiguous crossing")
                break
        counts["pass" if up else "block" if down else "unresolved"] += 1
        invalid[wrong_unit or "unresolved"] += 1
        launches += 1 + 2 * passing.rounds
    return dict(
        tasks=tasks,
        points=points,
        loss_pp=loss,
        seed=seed,
        draws=draws,
        policy_sha256=tables(tasks, points).digest,
        pass_count=counts["pass"],
        block_count=counts["block"],
        unresolved=counts["unresolved"],
        invalid_repeated_pass_count=invalid["pass"],
        invalid_repeated_block_count=invalid["block"],
        mean_launch_equivalents=launches / draws,
    )


def clean_bound(points: int, horizon: int = bellman.CAP) -> Fraction:
    """Upper bound on clean power for a different, incident-average null."""
    if points not in (2, 3) or horizon <= 0:
        raise ValueError("invalid bound")
    p = Fraction(points, 80)
    return min(Fraction(1), Fraction(1, bellman.TARGET) / (1 - p) ** horizon)


def run(draws: int = DRAWS) -> dict[str, Any]:
    return dict(
        version=VERSION,
        scope="Offline conditional wave experiment, no release verdict or budget match.",
        width=WIDTH,
        cap_rounds=bellman.CAP,
        max_launch_equivalents=1 + 2 * bellman.CAP,
        assumption="Independent waves given the pre-round environment, "
        "identical differences within a wave.",
        invalid_control="Identical stakes, multiplying each perfectly correlated "
        "wave factor four times.",
        clean_power_upper_if_average_outage_null={str(m): float(clean_bound(m)) for m in (2, 3)},
        spent_microusd=0,
        cells=[
            simulated(n, m, loss, draws)
            for n in (100, 200)
            for m in (2, 3)
            for loss in (0, m, 2 * m)
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    write(args.out, run())
