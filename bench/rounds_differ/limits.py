"""Further simulations of record 0032: where the "rounds differ" flag is weak, and why.

Run with ``python -m bench.rounds_differ.limits``. ``--quick`` runs a tenth of the
campaigns. ``--table NAME`` prints one table. Every cell has its own seed, printed in its
row. The campaign, the rule and the flag are those of `simulate.py`, next to this file.

- ``null-large``: four cells of the null table with 40,000 campaigns each, to count how
  often the flag fires among the campaigns that reach round 4.
- ``loss-only``: nothing shifts and no pair gains, so few pairs differ. First the exact
  chance of the flag when a given number of losses falls at random among the rounds (no
  simulation), then campaigns with the rule's own stopping.
- ``no-stopping``: the shifts of the detection table, with every planned round drawn. A
  wrong statement and the flag are counted twice for the same campaign: at the round where
  the rule stops it, and after the last planned round.
- ``mixed``: some tasks lose in every round and as many gain in every round. The other
  tasks are alike and shift as in the detection table. Each mixed row follows a row with
  the same share of differing pairs and all tasks alike.
- ``drift``: the loss chance moves in equal steps from the first planned round to the last.
- ``bad-round``: the loss chance is raised in one round and in no other.

In the last three tables the gain chance is half the share of differing pairs. The share of
a mixed row counts the pairs of the fixed tasks.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import comb, factorial
from random import Random

from arci.change_rounds import rounds_differ
from bench.rounds_differ.simulate import LossChance, long_run_loss, percent, run_plan

CAMPAIGNS = 4000
LARGE = 10  # the null tables run this many times more campaigns
QUICK_DIVISOR = 10
SEED = 322_000
TABLES = ("null-large", "loss-only", "no-stopping", "mixed", "drift", "bad-round")


def points(value: Fraction) -> str:
    return f"{float(100 * value):g}"


@dataclass(frozen=True)
class Tally:
    """Counts over the campaigns of one cell."""

    campaigns: int
    long_enough: int  # the stopped campaign ran 4 rounds or more
    evaluated: int  # the flag was evaluated on the rounds of the stopped campaign
    flagged: int  # ... and it fired
    wrong: int  # a wrong statement by the round where the campaign stopped
    wrong_and_flagged: int
    flagged_at_cap: int  # the flag on every planned round (cells without stopping only)
    wrong_at_cap: int  # a wrong statement at any planned round end (the same cells)


def tally(
    seed: int,
    campaigns: int,
    tasks: int,
    cap: int,
    loss_in: LossChance,
    gain: Fraction,
    *,
    truth: Fraction | None = None,
    stop: bool = True,
    fixed: int = 0,
) -> Tally:
    rng = Random(seed)
    long_enough = evaluated = flagged = wrong = both = flagged_at_cap = wrong_at_cap = 0
    for _ in range(campaigns):
        campaign = run_plan(
            rng, tasks, cap, loss_in, float(gain), truth=truth, stop=stop, fixed=fixed
        )
        result = rounds_differ(campaign.rounds[: campaign.stopped_at])
        fired = result is not None and result.fired
        long_enough += campaign.stopped_at >= 4
        evaluated += result is not None
        flagged += fired
        wrong += campaign.wrong
        both += fired and campaign.wrong
        if not stop:
            at_cap = rounds_differ(campaign.rounds)
            flagged_at_cap += at_cap is not None and at_cap.fired
            wrong_at_cap += campaign.wrong_at > 0
    return Tally(
        campaigns, long_enough, evaluated, flagged, wrong, both, flagged_at_cap, wrong_at_cap
    )


def steady(loss: Fraction) -> LossChance:
    chance = float(loss)
    return lambda rng, round_number: chance


def shifting(loss: Fraction, shift: Fraction) -> LossChance:
    """Plus or minus `shift` with equal chance, drawn once for each round."""
    up, down = float(loss + shift), float(max(Fraction(0), loss - shift))
    return lambda rng, round_number: up if rng.random() < 0.5 else down


def drifting(loss: Fraction, change: Fraction, cap: int) -> LossChance:
    """From `loss - change / 2` in round 1 to `loss + change / 2` in the last planned round."""
    chances = [float(loss + change * (Fraction(k, cap - 1) - Fraction(1, 2))) for k in range(cap)]
    return lambda rng, round_number: chances[round_number - 1]


def one_bad_round(loss: Fraction, bad_round: int, extra: Fraction) -> LossChance:
    usual, raised = float(loss), float(loss + extra)
    return lambda rng, round_number: raised if round_number == bad_round else usual


# --- nothing shifts ----------------------------------------------------------------


def null_large(campaigns: int, seed: int) -> None:
    print("| Tasks | Differing | Cap | Seed | Campaigns | Reached round 4 | Flag | Of evaluated |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|")
    cells = ((500, 10, 10), (500, 20, 10), (500, 20, 5), (96, 10, 20))
    for index, (tasks, percent_differing, cap) in enumerate(cells):
        half = Fraction(percent_differing, 200)
        t = tally(seed + index, campaigns * LARGE, tasks, cap, steady(half), half)
        print(
            f"| {tasks} | {percent_differing}% | {cap} | {seed + index} | {t.campaigns} | "
            f"{percent(t.long_enough, t.campaigns)} | {percent(t.flagged, t.campaigns)} | "
            f"{t.flagged} of {t.evaluated} ({percent(t.flagged, t.evaluated)}) |"
        )


def partitions(total: int, parts: int, largest: int) -> Iterator[tuple[int, ...]]:
    """Ways to write `total` as `parts` numbers from `largest` down to 0, largest first."""
    if parts == 0:
        if total == 0:
            yield ()
        return
    for first in range(min(total, largest), -1, -1):
        if first * parts < total:
            return
        for rest in partitions(total - first, parts - 1, first):
            yield (first, *rest)


def loss_only_chance(tasks: int, rounds: int, losses: int) -> Fraction:
    """Exact chance of the flag: `losses` losses and no gain, in `rounds` rounds of `tasks`.

    Pairs are alike and independent, so given their number the losses fall on any pairs of
    the campaign with equal chance. The order of the rounds does not change the statistic,
    so each set of round counts is taken once and weighted by its number of orders.
    """
    fired = 0
    for counts in partitions(losses, rounds, tasks):
        result = rounds_differ([(lost, tasks - lost, 0) for lost in counts])
        if result is not None and result.fired:
            ways = factorial(rounds)
            for repeats in Counter(counts).values():
                ways //= factorial(repeats)
            for lost in counts:
                ways *= comb(tasks, lost)
            fired += ways
    return Fraction(fired, comb(rounds * tasks, losses))


EXACT_ROUNDS = (4, 5, 6, 8)
EXACT_TASKS = (20, 96, 500)


def loss_only(campaigns: int, seed: int) -> None:
    print("Exact chance of the flag, given the number of losses (no gain, nothing shifts)\n")
    print("| Rounds | Losses | " + " | ".join(f"{tasks} tasks" for tasks in EXACT_TASKS) + " |")
    print("|---:|---:|" + "---:|" * len(EXACT_TASKS))
    largest = Fraction(0)
    for rounds in EXACT_ROUNDS:
        for losses in range(rounds, 2 * rounds + 1):
            chances = [loss_only_chance(tasks, rounds, losses) for tasks in EXACT_TASKS]
            largest = max(largest, *chances)
            shares = " | ".join(f"{float(100 * chance):.2f}%" for chance in chances)
            print(f"| {rounds} | {losses} | {shares} |")
    print(f"\nLargest: {float(100 * largest):.2f}%.\n")
    print("Campaigns with the rule's own stopping (no gain, nothing shifts)\n")
    print("| Tasks | Loss chance | Cap | Seed | Campaigns | Flag evaluated | Flag |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    cells = [(96, loss, cap) for loss in (1, 2) for cap in (4, 5, 10, 20)]
    for index, (tasks, percent_loss, cap) in enumerate(cells):
        loss = Fraction(percent_loss, 100)
        t = tally(seed + index, campaigns * LARGE, tasks, cap, steady(loss), Fraction(0))
        print(
            f"| {tasks} | {percent_loss}% | {cap} | {seed + index} | {t.campaigns} | "
            f"{percent(t.evaluated, t.campaigns)} | {percent(t.flagged, t.campaigns)} |"
        )


# --- something shifts --------------------------------------------------------------


def no_stopping(campaigns: int, seed: int) -> None:
    print(
        "| Tasks | Differing | Cap | Shift | Seed | Wrong, stopped | Wrong, every round | "
        "Flag, stopped | Flag, every round |"
    )
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    cells = [
        (differing, cap, shift) for differing in (5, 10) for cap in (5, 10, 20) for shift in (2, 3)
    ]
    for index, (percent_differing, cap, shift_points) in enumerate(cells):
        differing, shift = Fraction(percent_differing, 100), Fraction(shift_points, 100)
        t = tally(
            seed + index,
            campaigns,
            500,
            cap,
            shifting(differing / 2, shift),
            differing / 2,
            truth=long_run_loss(differing, shift),
            stop=False,
        )
        print(
            f"| 500 | {percent_differing}% | {cap} | {shift_points} | {seed + index} | "
            f"{percent(t.wrong, t.campaigns)} | {percent(t.wrong_at_cap, t.campaigns)} | "
            f"{percent(t.flagged, t.campaigns)} | {percent(t.flagged_at_cap, t.campaigns)} |"
        )


def mixed(campaigns: int, seed: int) -> None:
    print(
        "| Tasks | Cap | Shift | Always lose | Always gain | Other tasks: loss, gain | "
        "Differing | Seed | Flag | Wrong statement |"
    )
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    # Tasks, cap, shift, fixed tasks on each side, loss (and gain) chance of the others.
    cells = ((500, 20, 2, 15, 2), (96, 20, 3, 3, 3))
    index = 0
    for tasks, cap, shift_points, fixed, percent_rate in cells:
        rate, shift = Fraction(percent_rate, 100), Fraction(shift_points, 100)
        differing = Fraction(2 * fixed, tasks) + 2 * rate * Fraction(tasks - 2 * fixed, tasks)
        for fixed_now, rate_now in ((0, differing / 2), (fixed, rate)):
            t = tally(
                seed + index,
                campaigns,
                tasks,
                cap,
                shifting(rate_now, shift),
                rate_now,
                truth=Fraction(0),
                fixed=fixed_now,
            )
            print(
                f"| {tasks} | {cap} | {shift_points} | {fixed_now} | {fixed_now} | "
                f"{points(rate_now)}% | {points(differing)}% | {seed + index} | "
                f"{percent(t.flagged, t.campaigns)} | {percent(t.wrong, t.campaigns)} |"
            )
            index += 1


def drift(campaigns: int, seed: int) -> None:
    print("| Tasks | Cap | Loss chance, first to last round | Seed | Flag | 4 rounds or more |")
    print("|---:|---:|---:|---:|---:|---:|")
    base = Fraction(5, 100)
    cells = [
        (tasks, cap, change) for tasks in (96, 500) for cap in (10, 20) for change in (4, -4, 8, -8)
    ]
    for index, (tasks, cap, change_points) in enumerate(cells):
        change = Fraction(change_points, 100)
        t = tally(seed + index, campaigns, tasks, cap, drifting(base, change, cap), base)
        print(
            f"| {tasks} | {cap} | {points(base - change / 2)}% to {points(base + change / 2)}% | "
            f"{seed + index} | {percent(t.flagged, t.campaigns)} | "
            f"{percent(t.long_enough, t.campaigns)} |"
        )


def bad_round(campaigns: int, seed: int) -> None:
    print("| Tasks | Cap | Bad round | Loss chance raised by | Seed | Flag | 4 rounds or more |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    base = Fraction(5, 100)
    cells = (
        (96, 10, 2, 5),
        (96, 10, 2, 10),
        (96, 10, 2, 20),
        (96, 20, 5, 10),
        (500, 10, 2, 10),
        (500, 20, 2, 5),
        (500, 20, 5, 5),
    )
    for index, (tasks, cap, which, extra_points) in enumerate(cells):
        loss_in = one_bad_round(base, which, Fraction(extra_points, 100))
        t = tally(seed + index, campaigns, tasks, cap, loss_in, base)
        print(
            f"| {tasks} | {cap} | {which} | {extra_points} points | {seed + index} | "
            f"{percent(t.flagged, t.campaigns)} | {percent(t.long_enough, t.campaigns)} |"
        )


PRINTERS: dict[str, Callable[[int, int], None]] = {
    "null-large": null_large,
    "loss-only": loss_only,
    "no-stopping": no_stopping,
    "mixed": mixed,
    "drift": drift,
    "bad-round": bad_round,
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--quick", action="store_true", help="a tenth of the campaigns")
    parser.add_argument("--campaigns", type=int, default=None, help="campaigns for each cell")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--table", choices=(*TABLES, "all"), default="all")
    args = parser.parse_args(argv)
    campaigns: int = CAMPAIGNS // QUICK_DIVISOR if args.quick else CAMPAIGNS
    if args.campaigns is not None:
        campaigns = args.campaigns
    if campaigns < 1:
        parser.error("--campaigns must be positive")
    names = TABLES if args.table == "all" else (args.table,)
    for number, name in enumerate(names):
        if number:
            print()
        # Seeds of each table start 100 above those of the table before it.
        print(f"Table {name}: {campaigns} campaigns for each cell unless a row says more\n")
        PRINTERS[name](campaigns, args.seed + 100 * TABLES.index(name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
