"""The two simulation tables of record 0032 ("rounds differ" flag of the interval rule).

Run with ``python -m bench.rounds_differ.simulate``. ``--quick`` runs 200 campaigns for
each cell instead of 4000. ``--table null`` or ``--table detection`` prints one table.
`limits.py`, next to this file, holds the further simulations of the record.

A campaign has N task pairs for each round and a cap of K rounds. The rule is the interval
rule with its default margins (block above 2 points, pass below 5 points) and the stake its
N and K give. After every round the two crossings that decide the verdict are asked of the
kernel (`arci.change_interval.crossed`), and the campaign ends at its first BLOCK or PASS
round end, or at the cap. The flag is then computed once, on the rounds that were run, by
`arci.change_rounds.rounds_differ`. No pair errors.

Null table: every pair of every round is a loss with chance v/2, a gain with chance v/2 and
a tie otherwise, where v is the share of differing pairs. Nothing shifts between rounds, so
every flag is a false alarm. The flag is counted for each candidate minimum of differing
pairs for each round (1, 2, 3 and 5).

Detection table: as the null, but in each round one shift is added to the loss chance of
every pair. The shift is +s or -s with equal chance, drawn once for each round. A loss
chance below zero is set to zero; this happens in six rows (v = 5%, s = 3 points), and the
long-run mean loss there is 0.25 points instead of 0. A wrong statement is a lower limit at
or above the long-run mean loss, or an upper limit at or below it, at any round end that was
run. Round ends after the campaign stopped are not counted; `limits.py` counts them too.

Outcomes are drawn with `random.Random` and floating-point chances. Every decision of the
rule and of the flag is exact.
"""

from __future__ import annotations

import argparse
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from random import Random

from arci.change_interval import GRID, crossed, stake_unit
from arci.change_rounds import MIN_DIFFERING_PER_ROUND, RoundCounts, rounds_differ
from arci.schema import Verdict

BLOCK_ABOVE_J = 4  # 2 points
PASS_BELOW_J = 10  # 5 points
CAMPAIGNS = 4000
QUICK_CAMPAIGNS = 200
SEED = 320_000
CANDIDATES: tuple[int, ...] = (1, 2, 3, 5)
FALSE_ALARM_BAR = Fraction(3, 200)  # 1.5%
CAPS = (5, 10, 20)
NULL_TASKS = (20, 50, 96, 500)
NULL_DIFFERING = (Fraction(2, 100), Fraction(5, 100), Fraction(10, 100), Fraction(20, 100))
DETECTION_TASKS = (96, 500)
DETECTION_DIFFERING = (Fraction(5, 100), Fraction(10, 100))
SHIFTS = (Fraction(1, 200), Fraction(1, 100), Fraction(2, 100), Fraction(3, 100))


def binomial(rng: Random, n: int, p: float) -> int:
    """Successes in n trials with chance p each, drawn by the gaps between successes."""
    if p <= 0.0:
        return 0
    if p >= 1.0:
        return n
    log_fail = math.log1p(-p)
    count = 0
    position = int(math.log(1.0 - rng.random()) / log_fail)
    while position < n:
        count += 1
        position += 1 + int(math.log(1.0 - rng.random()) / log_fail)
    return count


def draw_round(rng: Random, tasks: int, loss: float, gain: float) -> RoundCounts:
    """Losses, ties and gains of one round of independent pairs of one kind."""
    losses = binomial(rng, tasks, loss)
    gains = binomial(rng, tasks - losses, gain / (1.0 - loss)) if loss < 1.0 else 0
    return losses, tasks - losses - gains, gains


# The loss chance of every pair in one round, given the round number (from 1). It may draw
# from the generator, and it is asked once for each round, before the round is drawn.
LossChance = Callable[[Random, int], float]


@dataclass(frozen=True)
class Campaign:
    rounds: tuple[RoundCounts, ...]  # every round that was drawn
    verdict: Verdict  # the first BLOCK or PASS, or INCONCLUSIVE at the cap
    stopped_at: int  # the round of that verdict, or the cap
    wrong_at: int  # first round end with a limit on the wrong side of the truth, or 0

    @property
    def wrong(self) -> bool:
        """A wrong statement at a round end that the stopped campaign reaches."""
        return 0 < self.wrong_at <= self.stopped_at


def long_run_loss(differing: Fraction, shift: Fraction) -> Fraction:
    """Mean over the two shifts of the loss chance, floored at zero, minus the gain chance."""
    base = differing / 2
    return (max(Fraction(0), base + shift) + max(Fraction(0), base - shift)) / 2 - base


def run_plan(
    rng: Random,
    tasks: int,
    cap: int,
    loss_in: LossChance,
    gain: float,
    *,
    truth: Fraction | None = None,
    stop: bool = True,
    fixed: int = 0,
) -> Campaign:
    """One campaign of the interval rule at its default margins.

    `tasks` pairs for each round. `fixed` of them lose in every round and `fixed` more gain
    in every round; each other pair is a loss with the chance `loss_in` gives for the round
    and a gain with chance `gain`. With `stop` the campaign ends as the rule ends it: at
    its first BLOCK, else its first PASS, else the cap. Without it every planned round is
    drawn, and the verdict and `stopped_at` still say where the rule would have ended.
    `truth` is the mean loss that a wrong statement is measured against; None counts none.
    """
    stake = stake_unit(tasks, cap)
    low_j = high_j = 0
    if truth is not None:
        low_j, high_j = math.ceil(truth * GRID), math.floor(truth * GRID)
    rounds: list[RoundCounts] = []
    losses = ties = gains = 0
    stopped_at = wrong_at = 0
    verdict = Verdict.INCONCLUSIVE
    while len(rounds) < cap and not (stop and stopped_at):
        drawn = draw_round(rng, tasks - 2 * fixed, loss_in(rng, len(rounds) + 1), gain)
        counts = (drawn[0] + fixed, drawn[1], drawn[2] + fixed)
        rounds.append(counts)
        losses += counts[0]
        ties += counts[1]
        gains += counts[2]
        # The running lower limit is at or above a margin exactly when the BLOCK side has
        # crossed at that margin at some round end, and likewise for the upper limit.
        if not stopped_at:
            if crossed("block", BLOCK_ABOVE_J, stake, losses, ties, gains):
                verdict = Verdict.BLOCK
            elif crossed("pass", PASS_BELOW_J, stake, losses, ties, gains):
                verdict = Verdict.PASS
            if verdict is not Verdict.INCONCLUSIVE:
                stopped_at = len(rounds)
        if (
            truth is not None
            and not wrong_at
            and (
                crossed("block", low_j, stake, losses, ties, gains)
                or crossed("pass", high_j, stake, losses, ties, gains)
            )
        ):
            wrong_at = len(rounds)
    return Campaign(tuple(rounds), verdict, stopped_at or len(rounds), wrong_at)


def run_campaign(
    rng: Random,
    tasks: int,
    cap: int,
    differing: Fraction,
    shift: Fraction = Fraction(0),
    *,
    count_wrong: bool = False,
) -> Campaign:
    """One campaign of pairs that are alike, with the rule's own stopping.

    Every pair gains with chance v/2. It loses with chance v/2, plus or minus `shift`: the
    sign is drawn once for each round. Nothing is drawn for a shift of zero.
    """
    base = float(differing / 2)
    up, down = base + float(shift), max(0.0, base - float(shift))

    def loss_in(rng: Random, round_number: int) -> float:
        if shift == 0:
            return base
        return up if rng.random() < 0.5 else down

    truth = long_run_loss(differing, shift) if count_wrong else None
    return run_plan(rng, tasks, cap, loss_in, base, truth=truth)


def percent(count: int, total: int) -> str:
    return f"{100 * count / total:.2f}%" if total else "n/a"


@dataclass(frozen=True)
class NullCell:
    tasks: int
    differing: Fraction
    cap: int
    seed: int
    campaigns: int
    evaluated: dict[int, int]
    fired: dict[int, int]


def null_cell(tasks: int, differing: Fraction, cap: int, seed: int, campaigns: int) -> NullCell:
    rng = Random(seed)
    evaluated = dict.fromkeys(CANDIDATES, 0)
    fired = dict.fromkeys(CANDIDATES, 0)
    for _ in range(campaigns):
        campaign = run_campaign(rng, tasks, cap, differing)
        for minimum in CANDIDATES:
            result = rounds_differ(campaign.rounds, min_differing_per_round=minimum)
            if result is not None:
                evaluated[minimum] += 1
                fired[minimum] += result.fired
    return NullCell(tasks, differing, cap, seed, campaigns, evaluated, fired)


def null_table(campaigns: int, seed: int) -> list[NullCell]:
    cells: list[NullCell] = []
    for tasks in NULL_TASKS:
        for differing in NULL_DIFFERING:
            for cap in CAPS:
                cells.append(null_cell(tasks, differing, cap, seed + len(cells), campaigns))
    return cells


def choose_minimum(cells: Sequence[NullCell]) -> int | None:
    """The smallest candidate whose false-alarm share is at most 1.5% in every cell."""
    for minimum in CANDIDATES:
        if all(Fraction(c.fired[minimum], c.campaigns) <= FALSE_ALARM_BAR for c in cells):
            return minimum
    return None


def print_null(cells: Sequence[NullCell]) -> None:
    print("| Tasks | Differing | Cap | Seed | " + " | ".join(f"m = {m}" for m in CANDIDATES) + " |")
    print("|---:|---:|---:|---:|" + "---:|" * len(CANDIDATES))
    for c in cells:
        shares = " | ".join(
            f"{percent(c.fired[m], c.campaigns)} ({percent(c.evaluated[m], c.campaigns)})"
            for m in CANDIDATES
        )
        print(f"| {c.tasks} | {float(100 * c.differing):g}% | {c.cap} | {c.seed} | {shares} |")
    worst = " | ".join(
        percent(max(c.fired[m] for c in cells), cells[0].campaigns) for m in CANDIDATES
    )
    print(f"| largest | | | | {worst} |")
    print()
    print(
        f"{cells[0].campaigns} campaigns for each cell. Each entry: share of campaigns with "
        "the flag (share of campaigns where it was evaluated)."
    )
    chosen = choose_minimum(cells)
    if cells[0].campaigns < CAMPAIGNS:
        # With few campaigns the 1.5% bar is a handful of campaigns, and noise decides.
        print(
            f"The choice of m needs the full run of {CAMPAIGNS} campaigns for each cell. "
            f"This run would give: {'none' if chosen is None else chosen}."
        )
        return
    if chosen is None:
        print("No candidate keeps every cell at or below 1.5%.")
        return
    print(f"Smallest m with every cell at or below 1.5%: {chosen}.")
    # Optional stopping selects the campaigns that reach four rounds. Show its effect.
    print()
    print(f"Cells where more than 1.5% of the evaluated campaigns have the flag, m = {chosen}:")
    for c in cells:
        fired, evaluated = c.fired[chosen], c.evaluated[chosen]
        if evaluated and Fraction(fired, evaluated) > FALSE_ALARM_BAR:
            print(
                f"- {c.tasks} tasks, {float(100 * c.differing):g}% differing, cap {c.cap}: "
                f"{fired} of {evaluated} ({percent(fired, evaluated)})"
            )


@dataclass(frozen=True)
class DetectionCell:
    tasks: int
    differing: Fraction
    cap: int
    shift: Fraction
    seed: int
    campaigns: int
    flagged: int
    wrong: int
    wrong_and_flagged: int
    blocked: int
    long_enough: int  # campaigns with at least 4 rounds


def detection_cell(
    tasks: int,
    differing: Fraction,
    cap: int,
    shift: Fraction,
    seed: int,
    campaigns: int,
    minimum: int,
) -> DetectionCell:
    rng = Random(seed)
    flagged = wrong = both = blocked = long_enough = 0
    for _ in range(campaigns):
        campaign = run_campaign(rng, tasks, cap, differing, shift, count_wrong=True)
        result = rounds_differ(campaign.rounds, min_differing_per_round=minimum)
        fired = result is not None and result.fired
        flagged += fired
        wrong += campaign.wrong
        both += fired and campaign.wrong
        blocked += campaign.verdict is Verdict.BLOCK
        long_enough += len(campaign.rounds) >= 4
    return DetectionCell(
        tasks, differing, cap, shift, seed, campaigns, flagged, wrong, both, blocked, long_enough
    )


def detection_table(campaigns: int, seed: int, minimum: int) -> list[DetectionCell]:
    cells: list[DetectionCell] = []
    for tasks in DETECTION_TASKS:
        for differing in DETECTION_DIFFERING:
            for cap in CAPS:
                for shift in SHIFTS:
                    cells.append(
                        detection_cell(
                            tasks, differing, cap, shift, seed + len(cells), campaigns, minimum
                        )
                    )
    return cells


def print_detection(cells: Sequence[DetectionCell], minimum: int) -> None:
    print(
        "| Tasks | Differing | Cap | Shift | Seed | Flag | Wrong statement | Wrong and flagged "
        "| BLOCK | 4 rounds or more |"
    )
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in cells:
        print(
            f"| {c.tasks} | {float(100 * c.differing):g}% | {c.cap} | "
            f"{float(100 * c.shift):g} | {c.seed} | {percent(c.flagged, c.campaigns)} | "
            f"{percent(c.wrong, c.campaigns)} | {c.wrong_and_flagged} of {c.wrong} | "
            f"{percent(c.blocked, c.campaigns)} | {percent(c.long_enough, c.campaigns)} |"
        )
    print()
    print(
        f"{cells[0].campaigns} campaigns for each cell. Shift in percentage points. "
        f"Minimum differing pairs for each round: {minimum}."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--quick", action="store_true", help="200 campaigns for each cell")
    parser.add_argument("--campaigns", type=int, default=None, help="campaigns for each cell")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--table", choices=("null", "detection", "both"), default="both")
    parser.add_argument(
        "--min-differing",
        type=int,
        default=MIN_DIFFERING_PER_ROUND,
        help="minimum differing pairs for each round, for the detection table",
    )
    args = parser.parse_args(argv)
    campaigns: int = QUICK_CAMPAIGNS if args.quick else CAMPAIGNS
    if args.campaigns is not None:
        campaigns = args.campaigns
    if campaigns < 1:
        parser.error("--campaigns must be positive")
    if args.table in ("null", "both"):
        print("Null table\n")
        print_null(null_table(campaigns, args.seed))
    if args.table == "both":
        print()
    if args.table in ("detection", "both"):
        print("Detection table\n")
        # Seeds of the detection table start 1000 above those of the null table.
        print_detection(
            detection_table(campaigns, args.seed + 1000, args.min_differing), args.min_differing
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
