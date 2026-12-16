"""Predict continuation from integer bins of completed paired rounds.

The first stage is a monotone cut on distance to the nearer boundary in
each direction, recurrence pattern and baseline volatility stratum. A
regularized second stage adds small, shared adjustments, in sixteenths of
a distance unit. No raw task labels or empirical panel IDs enter either
mapping. Both scorers use this specification.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable
from typing import Any, NamedTuple

NAMES = (
    "pass_distance",
    "block_distance",
    "mode",
    "net_loss",
    "disagreements",
    "baseline_variation",
    "variation_change",
    "pair_ratio",
    "paired_variation",
    "strict_gains",
    "strict_losses",
    "loss_on_shared_successes",
    "repeated_gains",
    "repeated_losses",
    "excess_single_losses",
    "unstable_baselines",
    "net_variation",
    "baseline_successes",
    "affected_tasks",
)
FEATURES = len(NAMES)
NOISE = (14, 26, 38, 49, 60, 75, 96)
KINDS = 9
GROUPS = KINDS * 2 * 2 * (len(NOISE) + 1)
TERMS = 39
PARAMETERS = TERMS * 100
SIXTEENTHS = 16
RADIUS = 68


class Encoding(NamedTuple):
    group: Any
    distance: Any
    effects: tuple[Any, ...]


def encode(
    fields: tuple[Any, ...],
    t: int,
    bucket: Callable[[Any, tuple[int, ...]], Any],
    choose: Callable[[Any, Any, Any], Any],
) -> Encoding:
    (
        a,
        z,
        mode,
        net,
        _,
        baseline,
        growth,
        ratio,
        paired,
        gain,
        loss,
        z2,
        plus,
        minus,
        rare,
        unstable,
        rough,
        passed,
        affected,
    ) = fields
    # The losses on tasks often passed by both arms distinguish a diffuse
    # effect from a set of stable substitutions. Ignore that distinction
    # when pairing removes most of the independent-arm variation.
    indicator = growth + z2
    sparse = mode == 0
    recurrent = (gain >= 3) & (loss >= 3)
    swap = (mode == 2) | (mode == 3)
    plain = choose(indicator > 45, 2, choose(indicator > 6, 1, 0))
    signal = choose(sparse, plain, choose(swap, choose(recurrent, 5, 4), 3))
    signal = choose((plus >= 3) & (minus >= 3) & sparse, 4, signal)
    signal = choose((loss >= 4) & (loss - gain >= 3), 3, signal)
    signal = choose((signal == 0) & (indicator < -10), 6, signal)
    signal = choose((signal == 1) & (rare >= 4), 7, signal)
    signal = choose((ratio < 52) | (baseline > 125), 8, signal)
    noise = bucket(baseline, NOISE)
    cell = 2 * (2 * signal + (z < a)) + (passed < 79)
    group = cell * (len(NOISE) + 1) + noise
    distance = choose(a < z, a, z)

    # Share residual fits across groups by pooling pairs of coarse bins.
    # Each component has at most ten levels, so the interaction takes
    # values 0 through 99. The period is determined by the look itself.
    material = choose(
        mode == 0, choose(a >= z, 1, 0), choose(mode == 1, 2, choose(mode == 2, 3, 4))
    )
    cohort = choose((ratio < 50) | (baseline > 120), 5, material)
    rate = bucket(passed, (72, 76, 77, 78, 79, 80, 82, 85))
    rho = bucket(ratio, (48, 81, 95, 104, 118, 149))
    trajectory = bucket(rough, (17, 36, 51, 81, 131))
    spread = bucket(paired, (18, 32, 47, 62, 79, 115))
    mark = bucket(indicator, (-12, 0, 12, 27, 47, 65, 95))
    weak = bucket(rare * 10 // t, (-4, 0, 4, 10, 21, 32))
    strong = bucket(10 * (loss - gain), (-20, 0, 20, 30, 40, 50))
    volatile = bucket(unstable * 80 // (t + 10), (16, 31, 44, 54, 63, 75, 91))
    exposed = bucket(affected, (5, 10, 15, 20, 25, 30))
    irregular = bucket(plus + minus, (1, 3, 5, 7, 9, 11))
    other = bucket(choose(a > z, a, z), (150, 190, 230, 270, 310))
    drift = bucket(10 * net // t, (-5, 5, 15, 25, 35, 45))
    period = 0 if t == 2 else 1 if t <= 4 else 2 if t <= 7 else 3
    interactions = (
        10 * cohort + noise,
        10 * cohort + rho,
        10 * cohort + rate,
        10 * cohort + spread,
        10 * cohort + exposed,
        10 * cohort + mark,
        10 * cohort + weak,
        10 * cohort + strong,
        10 * cohort + drift,
        10 * cohort + volatile,
        10 * cohort + trajectory,
        10 * cohort + irregular,
        10 * cohort + other,
        10 * mark + weak,
        10 * noise + spread,
        10 * noise + rho,
        10 * rate + volatile,
        10 * cohort + period,
        10 * volatile + period,
        10 * exposed + period,
        10 * irregular + period,
        10 * rate + period,
        10 * drift + period,
        10 * drift + weak,
        10 * drift + mark,
        10 * weak + irregular,
        10 * strong + noise,
        10 * rate + noise,
        10 * rho + spread,
        10 * noise + trajectory,
        10 * bucket(affected - unstable, (0, 2, 4, 6, 8, 10, 14)) + weak,
        10 * drift + trajectory,
        10 * drift + spread,
        10 * strong + mark,
        10 * mark + rho,
        10 * mark + irregular,
        10 * drift + rate,
        10 * irregular + exposed,
        10 * weak + exposed,
    )
    return Encoding(group, distance, tuple(100 * j + k for j, k in enumerate(interactions)))


def single(fields: tuple[int, ...], t: int) -> Encoding:
    return encode(
        fields, t, lambda x, cuts: bisect_left(cuts, x), lambda cond, x, y: x if cond else y
    )
