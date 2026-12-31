"""The numbers behind the picture on arcievals.com/research/random-case-draw/.

    PYTHONPATH=.:src python compare/public-site/case-draw/draws.py --write

The picture shows change B of bench/case_history/miro: two versions of one real project, 106 tasks
and 40 recorded launches of each version. In the recording, the two versions passed almost equally
often. So with a limit of 10 points, the default of `arci check-change`, PASS is right.

This script plays 100 comparisons and asks ARCI's own code for the verdicts. In a comparison with
Random Case Draw, each drawn task gets the two results that it had in one recorded round, picked at
random. The older rules get whole recorded rounds, also picked at random, and each round keeps the
order in which its launches really ran. All draws come from one fixed seed, and the page shows them
in this sequence. No comparison is left out.

We made these comparisons for the picture. The tables of bench/random_cases cover all changes.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from random import Random
from statistics import fmean
from typing import Any

from arci.change_random_cases import CaseCampaign, build_rule, usual_pairs
from bench.case_history.miro import report as miro
from bench.random_cases.settings import Recorded
from bench.random_order.campaigns import PASS, begun, real_rounds
from bench.random_order.live.design import Reading
from bench.random_order.live.forecast import random_order, standard

SAVED = Path(__file__).with_name("draws.json")
CHANGE = "B"
SEED = 1
DRAWS = 100
READING = Reading("limit of 10 points", 0, Fraction(1, 10), PASS)
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def recorded() -> tuple[list[str], list[str], int, list[bool]]:
    """The launches of both versions, one letter for each task. First come the tasks that always
    ended the same way in all 80 launches, then the others, each kind in the order of the file."""
    data, times = miro.read(miro.HERE / "launches.csv"), begun()
    old, new = miro.CHANGES[CHANGE]
    tasks = sorted(data[old], key=lambda task: len(set(data[old][task] + data[new][task])))
    same = sum(len(set(data[old][task] + data[new][task])) == 1 for task in tasks)
    launches = [
        ["".join(row) for row in zip(*(data[v][t] for t in tasks), strict=True)] for v in (old, new)
    ]
    first = [a < b for a, b in zip(times[old], times[new], strict=True)]
    return launches[0], launches[1], same, first


def one_task_at_a_time(old: Sequence[str], new: Sequence[str], chance: Random) -> dict[str, Any]:
    results = Recorded(old, new, together=True)
    rule = build_rule(
        "picture",
        {f"task-{task:03d}": (results.old(task, chance), 1) for task in range(results.cases)},
        margin=str(READING.margin),
        max_pairs=usual_pairs(str(READING.margin)),
        pairs_at_once=1,
        draw_seed=f"{chance.getrandbits(256):064x}",
    )
    state, drawn = CaseCampaign(rule), Counter[int]()
    while group := state.draw():
        drawn.update(one.case for one in group)
        state.settle(results.group(group, chance))
    return {
        "drawn": "".join(DIGITS[drawn[task]] for task in range(results.cases)),
        "random_cases": [state.verdict.value, state.pairs],
    }


def everything() -> dict[str, Any]:
    old, new, same, first = recorded()
    chance, draws = Random(SEED), list[dict[str, Any]]()
    for _ in range(DRAWS):
        rounds, order = real_rounds(old, new, first, chance, chance)
        pairs = [
            [(int(a == "P"), int(b == "P")) for a, b in zip(*one, strict=True)] for one in rounds
        ]
        draws.append(
            {
                **one_task_at_a_time(old, new, chance),
                "random_order": list(random_order(READING, order, pairs)),
                "default_rule": list(standard(READING, order, pairs)),
            }
        )
    rules = ("random_cases", "random_order", "default_rule")
    passed = [sum(launch.count("P") for launch in side) for side in (old, new)]
    return {
        "about": "Change B of bench/case_history/miro. drawn: how often each task was drawn, one "
        "digit for each task. random_cases: the verdict and the number of pairs of single runs. "
        "random_order, default_rule: the verdict and the number of rounds with all tasks.",
        "tasks": len(old[0]),
        "always_the_same": same,
        "passed_of_4240": passed,
        "limit": str(READING.margin),
        "seed": SEED,
        "verdicts": {rule: dict(Counter(one[rule][0] for one in draws)) for rule in rules},
        "on_average": {rule: round(fmean(one[rule][1] for one in draws), 2) for rule in rules},
        "draws": draws,
    }


def text(found: dict[str, Any]) -> str:
    """One line for each number and each draw, so that a change is easy to see."""
    draws = ",\n".join("  " + json.dumps(draw) for draw in found["draws"])
    lines = [f" {json.dumps(k)}: {json.dumps(v)}" for k, v in found.items() if k != "draws"]
    return "{\n" + ",\n".join(lines) + ',\n "draws": [\n' + draws + "\n ]\n}\n"


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        raise SystemExit("Usage: python compare/public-site/case-draw/draws.py --write")
    found = everything()
    SAVED.write_text(text(found), encoding="utf-8", newline="\n")
    print("Wrote", SAVED.name, json.dumps([found["verdicts"], found["on_average"]]))
