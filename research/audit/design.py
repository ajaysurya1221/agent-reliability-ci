"""Design calculations and adversarial examples. No data or network access."""

from __future__ import annotations

import json
from fractions import Fraction as F
from math import ceil, comb, log, sqrt

from arci.per_task import flagged, task_evalue

PANELS = 81_920
GATES = 4
CLUSTERS = 96


def tail(n: int, k: int, p: F) -> F:
    return sum((comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1)), F(0))


def sign_p(wins: int, losses: int) -> F:
    if min(wins, losses) < 0:
        raise ValueError("negative counts")
    n = wins + losses
    return min(F(1), 2 * tail(n, max(wins, losses), F(1, 2)))


def warning_risk(tasks: int, rounds: int) -> tuple[F, F]:
    """One task with fair latent differences. Every latent gain is missing."""
    if min(tasks, rounds) < 1:
        raise ValueError("need finite positive inventory")
    ties = {i: F(1) for i in range(1, tasks)}
    naive, conservative = F(0), F(0)
    for loss in range(rounds + 1):
        mass = F(comb(rounds, loss), 2**rounds)
        if 0 in flagged({0: task_evalue(loss, 0), **ties}):
            naive += mass
        if 0 in flagged({0: task_evalue(loss, rounds - loss), **ties}):
            conservative += mass
    return naive, conservative


def powered_n(separation: float) -> int:
    # Paired success differences lie in [-1, 1]. Union bound over four endpoints.
    if not 0 < separation < 1:
        raise ValueError("specify a difference in proportions")
    return ceil(2 * (sqrt(log(GATES / 0.05)) + sqrt(log(GATES / 0.1))) ** 2 / separation**2)


def offline_gate(gain: int, *, vs_c1: bool) -> bool:
    """Use a conservative rational radius of .0104 on 81,920 paired scores."""
    if type(gain) is not int or abs(gain) > PANELS:
        raise ValueError("invalid paired gain count")
    floor = F(-1 if vs_c1 else 1, 50)
    return F(gain, PANELS) - F(104, 10000) > floor


def design() -> dict[str, object]:
    cutoff = next(
        i for i in range(CLUSTERS // 2 + 1, CLUSTERS + 1) if sign_p(i, CLUSTERS - i) <= F(1, 20)
    )
    calls = CLUSTERS * 2 * 8 * 4
    inputs, outputs = calls * 1024, calls * 256
    return {
        "status": "proposal",
        "qualified": False,
        "live_authorized": False,
        "eligible_for_ci": False,
        "confirmation": {
            "panels_per_direction": PANELS,
            "minimum_n": powered_n(0.02),
            "hoeffding_radius": sqrt(2 * log(GATES / 0.05) / PANELS),
            "decision_radius": 0.0104,
            "min_net_vs_released": next(
                i for i in range(0, PANELS + 1) if offline_gate(i, vs_c1=False)
            ),
            "min_net_vs_c1": next(
                i for i in range(-1000, PANELS + 1) if offline_gate(i, vs_c1=True)
            ),
        },
        "warning_stress": {
            "tasks": 100,
            "rounds": 32,
            "observed_and_conservative": [float(x) for x in warning_risk(100, 32)],
        },
        "randomized_server": {
            "pairs": CLUSTERS,
            "sign_cutoff_if_no_ties": cutoff,
            "directional_power_70_if_no_ties": float(tail(CLUSTERS, cutoff, F(7, 10))),
            "calls_max": calls,
            "input_tokens_max": inputs,
            "output_tokens_max": outputs,
            "standard_usd_max_before_tax": float((inputs * F(3, 4) + outputs * F(9, 2)) / 10**6),
        },
    }


if __name__ == "__main__":
    print(json.dumps(design(), indent=2))
