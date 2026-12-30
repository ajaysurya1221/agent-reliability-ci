"""The numbers behind the picture on arcievals.com/research/random-launch-order/.

    PYTHONPATH=.:src python compare/public-site/launch-order/draws.py --write

The picture shows T07, one recorded campaign of the live test in bench/random_order/live. In each of
its 40 rounds, the first launch ran in easy conditions and the second one in hard ones. Both sides
were the same version, so each launch can stand for the old or for the new one, and the real loss
is 0. This script gives the launches to the two sides in 400 random orders and asks ARCI's own code
for the verdicts, with a limit of 10 points and up to 40 rounds. The orders come from one fixed
seed, and the page shows them in this sequence. No order is left out.

T07 is one of two campaigns of this kind, and the one in which the random-order rule does better.
The other one is T02. It gets the same 400 orders here, and the page gives its totals, too.

The picture was made after the live test, to explain the idea. It is no part of that test.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import Any

from bench.random_order.live.design import PASS, Reading
from bench.random_order.live.forecast import End, coins, in_order, random_order, standard

ROOT = Path(__file__).parents[3]
LAUNCHES = ROOT / "bench/random_order/live/result/launches.csv"
SAVED = Path(__file__).with_name("draws.json")

CAMPAIGN = "T07"
OTHER = "T02"  # the only other campaign with the hard launch in second place
SEED = 1
DRAWS = 400
READING = Reading("limit of 10 points", 0, Fraction(1, 10), PASS)
RULES = ("random_order", "default_rule")

Recorded = list[list[tuple[int, int]]]  # by round and task, the first and the second launch


def halves(campaign: str) -> Recorded:
    """For each round, whether each task passed in the first launch and in the second one."""
    with LAUNCHES.open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file) if row["launch"].startswith(campaign + "/")]
    wanted = [
        (f"{campaign}/{number}/{turn}", kind)
        for number in range(1, 41)
        for turn, kind in ((1, "easy"), (2, "hard"))
    ]
    if [(row["launch"], row["kind"]) for row in rows] != wanted:
        raise ValueError(f"{campaign} is not 40 rounds of an easy and then a hard launch")
    passed = [[int(answer == "P") for answer in row["answers"]] for row in rows]
    return [
        list(zip(first, second, strict=True))
        for first, second in zip(passed[::2], passed[1::2], strict=True)
    ]


def orders() -> list[list[bool]]:
    """True if the old version runs first in this round."""
    return coins(Random(SEED), DRAWS)


def judged(recorded: Recorded, old_first: Sequence[bool]) -> dict[str, Any]:
    rounds = in_order(recorded, old_first)
    return {
        "first": "".join("O" if old else "N" for old in old_first),
        "random_order": list(random_order(READING, old_first, rounds)),
        "default_rule": list(standard(READING, old_first, rounds)),
    }


def total(ends: Iterable[End]) -> dict[str, int]:
    said = Counter(verdict for verdict, _ in ends)
    return {verdict: said[verdict] for verdict in ("PASS", "INCONCLUSIVE", "BLOCK")}


def totals(draws: Sequence[dict[str, Any]]) -> dict[str, dict[str, int]]:
    return {rule: total(draw[rule] for draw in draws) for rule in RULES}


def everything() -> dict[str, Any]:
    recorded, other = halves(CAMPAIGN), halves(OTHER)
    fixed = [True] * len(recorded)
    draws = [judged(recorded, order) for order in orders()]
    return {
        "about": "Campaign T07 of the live test. O: the old version ran first, N: the new one. "
        "other_campaign: the totals of T02, the other campaign of this kind, with the same orders.",
        "tasks": len(recorded[0]),
        "limit": str(READING.margin),
        "passed_in_first_launch": [sum(first for first, _ in pairs) for pairs in recorded],
        "passed_in_second_launch": [sum(second for _, second in pairs) for pairs in recorded],
        "old_version_always_first": {
            "default_rule": list(standard(READING, fixed, in_order(recorded, fixed)))
        },
        "seed": SEED,
        "totals": totals(draws),
        "other_campaign": {
            "name": OTHER,
            "totals": totals([judged(other, order) for order in orders()]),
        },
        "draws": draws,
    }


def text(found: dict[str, Any]) -> str:
    """One line for each number and each draw, so that a change is easy to see."""
    draws = ",\n".join("  " + json.dumps(draw) for draw in found["draws"])
    lines = [f" {json.dumps(k)}: {json.dumps(v)}" for k, v in found.items() if k != "draws"]
    return "{\n" + ",\n".join(lines) + ',\n "draws": [\n' + draws + "\n ]\n}\n"


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        raise SystemExit("Usage: python compare/public-site/launch-order/draws.py --write")
    found = everything()
    SAVED.write_text(text(found), encoding="utf-8", newline="\n")
    print("Wrote", SAVED.name, json.dumps([found["totals"], found["other_campaign"]]))
