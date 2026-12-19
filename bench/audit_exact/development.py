"""Reproduce a paired synthetic development comparison with no evaluation inputs.

Run python -B -m bench.audit_exact.development from the source checkout.
Cases and pilot values are fixed here, before any outcomes are generated.
No command-line choice of seeds, cases, parameters or policies is accepted.
"""

from __future__ import annotations

import json
from collections import Counter
from fractions import Fraction as F
from random import Random

from .replay import Design, Method, Round, Session

METHODS: tuple[Method, ...] = ("released", "c1", "c2", "terminal", "hinge", "simplex")
SEED = "arci-audit/synthetic-development/1"
REPLICATES = 2048
TASKS, ROUNDS = 89, 5
PILOT = F(9, 50)  # externally specified unchanged-law disagreement at p=0.9
MARGIN = F(1, 20)


def _panel(rng: Random, loss: F, sparse: bool) -> tuple[Round, ...]:
    # In the sparse boundary challenge, four tasks always lose, 84 always
    # tie and one loses with probability .45. Overall mean loss is 4.45/89.
    if sparse:
        return tuple(
            Round(i, (-1,) * 4 + (0,) * 84 + (-int(rng.randrange(100) < 45),))
            for i in range(1, ROUNDS + 1)
        )
    # Independent Bernoulli arms, p_A=.90, p_B=.90-loss, fresh per pair.
    candidate = 90 - int(loss * 100)
    return tuple(
        Round(
            i,
            tuple(
                int(rng.randrange(100) < candidate) - int(rng.randrange(100) < 90)
                for _ in range(TASKS)
            ),
        )
        for i in range(1, ROUNDS + 1)
    )


def _case(name: str, loss: F, plans: tuple[Design, ...]) -> dict[str, object]:
    rng = Random(SEED + "/" + name)
    counts = {d.method: Counter[str]() for d in plans}
    for _ in range(REPLICATES):
        panel = _panel(rng, loss, name == "sparse_boundary")
        for d in plans:
            last = Session(d).finish(panel).last
            c = counts[d.method]
            c[last.label] += 1
            c["double_hit"] += int(last.pass_hit and last.block_hit)
            c["pairs"] += last.round * d.tasks
            c["launches"] += 2 * last.round + 1
    return {
        "loss": str(loss),
        "methods": {
            method: {
                k: c[k]
                for k in (
                    "PASS",
                    "BLOCK",
                    "INCONCLUSIVE",
                    "ERROR",
                    "double_hit",
                    "pairs",
                    "launches",
                )
            }
            for method, c in counts.items()
        },
    }


def main() -> None:
    plans = tuple(Design(TASKS, ROUNDS, MARGIN, PILOT, m) for m in METHODS)
    scenarios = (
        ("unchanged", F(0)),
        ("boundary", MARGIN),
        ("regression", 2 * MARGIN),
        ("sparse_boundary", MARGIN),
    )
    print(
        json.dumps(
            {
                "stage": "synthetic_development",
                "qualified": False,
                "live_authorized": False,
                "eligible_for_ci": False,
                "seed": SEED,
                "campaigns_per_case": REPLICATES,
                "tasks": TASKS,
                "rounds": ROUNDS,
                "margin": str(MARGIN),
                "pilot": str(PILOT),
                "fixed_q": str(plans[0].stake(PILOT)),
                "designs": {d.method: d.digest for d in plans},
                "cases": {name: _case(name, loss, plans) for name, loss in scenarios},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
