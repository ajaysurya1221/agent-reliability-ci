"""Research challenger for 100 tasks at two percentage points.

Only completed outcomes set the next two common stakes and forecasts. A high
rate of repeated changes suggests a concentrated shift and reduces the early
urgency multiplier. A weak first signal or intermittent regime attenuates
the posterior mean. Both directions retain the signed zero-sum projection,
a positive support floor and their original exact evidence thresholds.

The statistical argument still requires conditional task independence.
Shared-round development draws only assess sensitivity to panel structure.
No registered release policy or CI status.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from math import isqrt
from pathlib import Path
from typing import Any

from arci import bellman, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import night_stake as base
from bench.centered_worlds import Result
from bench.next_predict import UNIT, extra, project, table
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

VERSION = "edge-predict/1"
EDGE_INPUTS = (
    "bench/edge_predict_lock.json",
    "bench/edge_predict_paths.py",
    "bench/next_predict.py",
    "bench/next_predict_paths.py",
    "bench/night_stake_lock.json",
)
EXPECTED = "65d318ae92b2433677fbeb7f5aad59a5472ac188920f6afd985ec7c7507bbc3e"
DESIGN = (100, 2)


@dataclass(frozen=True)
class Controller(base.Config):
    """Integer stake and forecast settings chosen offline."""

    floor: int = 4
    cap: int = 36
    conserve: int = 30
    k0: int = 18
    k1: int = 22
    delta: int = 0
    weight: int = 20
    boost: int = 148
    shrink: int = 1
    slope: int = 1
    active: int = 10
    warm: int = 16
    sluggish: int = 2
    decel: int = 12
    rise: int = 1
    shrinkage: int = 85
    threshold: int = 12

    def __post_init__(self) -> None:
        super().__post_init__()
        if not (1 <= self.floor <= 32 and 2 <= self.conserve <= self.cap <= 64 - self.floor):
            raise ValueError("unsafe stake support")
        if not all(
            1 <= a <= 64 - self.floor for a in (self.k0, self.k0 + self.delta, self.k1, self.warm)
        ):
            raise ValueError("unsafe warm-up")
        if min(self.shrink, self.sluggish) < 0 or not 0 <= self.weight <= 100:
            raise ValueError("invalid calibration")


def band(t: int, count: int, effect: int, noise: int) -> int:
    if t < 2:
        return 3 if count >= 8 else 0
    if 5 * effect < 4 * t * (t - 1):
        return 0
    return 1 if 3 * effect < 5 * noise else 2 if effect < 6 * noise else 3


def stake(c: Controller, t: int, i: int, d: int, raw: int, active: bool, persistent: bool) -> int:
    if not t:
        return c.k0 + i * c.delta
    if t == 1:
        return c.warm if persistent else c.k1
    prior = 50 + (0 if active else 40 * i)
    shrink = c.sluggish if persistent else c.shrink
    var = max(10, ((t - 1) * raw + shrink * prior) // (t - 1 + shrink))
    kelly = 1280 // var
    urgency = isqrt(1330 * d // (var * (base.HORIZON - t)))
    gain = (
        c.boost - c.decel
        if persistent
        else c.boost + c.active * i + (c.rise + i * c.slope) * (10 - t)
    )
    a = ((kelly * c.weight + urgency * (100 - c.weight)) * gain + 5000) // 10000
    return min(c.conserve if active else c.cap, max(2, a))


def transition(t: int, control: Sequence[int], h: Sequence[int]) -> tuple[int, ...]:
    """Count certain flips and the change in each arm's constant-task counts."""
    fixed = sum(x == t for x in h) + sum(x == -t for x in h)
    lost = sum(x == -t for x in h) - sum(x == t for x in h)
    other = [x + y for x, y in zip(control, h, strict=True)]
    down = control.count(t) - other.count(t) - lost
    up = control.count(0) - other.count(0) + lost
    common = sum(0 < x < t and 0 < y < t for x, y in zip(control, other, strict=True))
    return fixed, lost, down, up, common


def features(
    t: int, data: Any, d: Any, existing: Any, minimum: Any = min, maximum: Any = max
) -> tuple[Any, ...]:
    """Nonlinear terms shared by the exact prefix and vector implementations."""
    stable, fixed, down, up, unstable = data
    d0, d1 = d
    near = minimum(d0, d1)
    lead = (d1 < d0) * 1
    k = existing[3] + 12
    gap = existing[2] + 12
    loss = minimum(32, maximum(-24, 8 * down // t))
    gain = minimum(32, maximum(-24, 8 * up // t))
    diffuse = maximum(0, loss - gain)
    idle = maximum(0, 12 - abs(loss) - abs(gain))
    thin = maximum(0, 12 - k)
    uncertain = maximum(0, 16 - abs(fixed) * 4)
    drift = (176 - near) // 4
    short = maximum(0, 12 - gap)
    multi = minimum(24, minimum(maximum(0, loss), maximum(0, gain)))
    return (
        minimum(stable * 3, 30),
        minimum(24, maximum(-24, 6 * fixed)),
        minimum(20, 5 * abs(fixed)),
        loss,
        gain,
        abs(loss),
        abs(gain),
        minimum(diffuse, 36),
        idle,
        multi,
        minimum(32, 8 * unstable // t),
        minimum(24, abs(loss - gain)),
        minimum(32, maximum(0, loss - 14)),
        minimum(24, maximum(0, 10 - abs(loss - gain - 14))),
        loss * lead,
        gain * lead,
        idle * lead,
        minimum(24, stable * 4) * lead,
        (k - 12) * drift // 16,
        unstable * drift // 32,
        drift * lead,
        (gap - 12) * lead,
        thin * short // 8,
        uncertain * short // 16,
        (gap - 12) * short // 12,
        existing[16] * short // 12,
        drift * short // 12,
        thin * uncertain // 12,
        abs(loss + gain) * drift // 32,
        maximum(0, thin * drift // 12),
        minimum(32, maximum(0, (near - 137) // 2)),
        minimum(24, maximum(0, 18 - near // 4)),
    )


def bucket(x: Any) -> Any:
    """Stable flips, residual noise, movement in constant tasks and leading side."""
    return (
        (x[30] >= 9) * 8 + (x[3] + 12 >= 7) * 4 + (abs(x[33]) + abs(x[34]) >= 10) * 2 + (x[6] > 0)
    )


@dataclass(frozen=True, kw_only=True)
class Policy(base.Policy):
    config: Controller
    offsets: tuple[tuple[int, ...], ...]

    def actions(
        self,
        *,
        history: Sequence[int],
        points: int,
        completed: int,
        losses: int,
        gains: int,
        prior: tuple[int, int] | None,
        distances: tuple[int, int],
        variation: int | None = None,
        other: int | None = None,
        control: Sequence[int] | None = None,
    ) -> tuple[int, int]:
        n, m, t = len(history), points, completed
        if (
            (n, m) != DESIGN
            or control is None
            or len(control) != n
            or variation is None
            or other is None
        ):
            raise ValueError("complete prefix required")
        if t >= self.limit:
            return 0, 0
        hi = sum(2 * x > t for x in history)
        lo = sum(-2 * x > t for x in history)
        residual = t * (losses + gains) - sum(x * x for x in history)
        effect = (t - 1) * (losses + gains) - residual
        tau = max(1, t * (t - 1))
        raw = (10 * residual + tau // 2) // tau
        d0, d1 = distances
        if t in base.LOOKS:
            row = base.features(n, m, t, losses, gains, raw, hi, lo, d0, d1, variation, other)
            row += extra(t, n, m, effect, other - variation, row[5], int(d1 < d0))
            row += features(t, transition(t, control, history), distances, row)
            score = sum(a * b for a, b in zip(row, self.cuts[base.LOOKS.index(t)], strict=True))
            score += 16 * self.offsets[base.LOOKS.index(t)][bucket(row)]
            if score < 0:
                return 0, 0
        active = hi + lo >= 4
        persistent = band(t, hi + lo, effect, max(0, other - variation)) != 0
        return (
            stake(self.config, t, 0, d0, raw, active, persistent),
            stake(self.config, t, 1, d1, raw, active, persistent),
        )


def fingerprint(profile: dict[str, Any]) -> str:
    return hash_record(
        dict(
            version=VERSION,
            design=DESIGN,
            profile=profile,
            predictions=table(),
            initial=sparse.INITIAL[100],
            threshold=bellman.TARGET,
            cap=base.HORIZON,
            looks=base.LOOKS,
            unit=UNIT,
        )
    )


@lru_cache(maxsize=1, typed=True)
def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) != DESIGN:
        raise ValueError("expected 100 tasks at two points")
    profile = read(Path(__file__).with_name("edge_predict_lock.json"))
    if profile.get("eligible_for_ci") is not False or sha256(dump(profile)).hexdigest() != EXPECTED:
        raise ValueError("unexpected configuration")
    config = Controller(**profile["controller"])
    cuts = tuple(tuple(v) for v in profile["cut"])
    if len(cuts) != len(base.LOOKS) or any(
        len(row) != 62 or any(type(x) is not int or abs(x) > 48 for x in row) for row in cuts
    ):
        raise ValueError("invalid retirement coefficients")
    offsets = tuple(tuple(v) for v in profile["offset"])
    if len(offsets) != len(base.LOOKS) or any(
        len(row) != 16 or any(type(x) is not int or abs(x) > 24 for x in row) for row in offsets
    ):
        raise ValueError("invalid retirement adjustment")
    return Policy(
        base.HORIZON,
        b"",
        0,
        fingerprint(profile),
        DESIGN,
        (),
        (),
        config=config,
        cuts=cuts,
        offsets=offsets,
    )


class State(base.State):
    def __init__(self, n: int, points: int) -> None:
        self.strategy = policy(n, points)
        super().__init__(n, points)
        self.rule = self.policy = self.strategy

    def _plan(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        # base.State records the forthcoming control labels before the bets
        # are applied. This immutable snapshot is taken only at the last look.
        self.prefix = tuple(self.control)
        t = self.round
        variation = sum(x * (t - x) for x in self.prefix)
        other = sum((x + y) * (t - x - y) for x, y in zip(self.prefix, self.history, strict=True))
        self.noise = max(0, other - variation)
        x, y = self.wealth_ratios()
        return self.strategy.actions(
            history=self.history,
            points=self.points,
            completed=t,
            losses=self.losses,
            gains=self.gains,
            prior=prior,
            distances=(bellman.distance(*x), bellman.distance(*y)),
            variation=variation,
            other=other,
            control=self.prefix,
        )

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        if side not in (0, 1):
            raise ValueError("invalid side")
        t, a = self.round, self.actions[side]
        if not a or self.held or self.verdict != Verdict.INCONCLUSIVE or t >= self.rule.limit:
            return [0] * self.tasks, 1, 0
        effect = sum(x * x for x in self.history) - self.losses - self.gains
        count = self.losses + self.gains
        kind = band(t, count, effect, self.noise)
        c = self.strategy.config
        strength = c.shrinkage if kind == 1 else 100
        if t == 1 and count < c.threshold:
            strength = 60
        sign = 1 - 2 * side
        rows = table()[t][kind]
        scores = []
        for x, y in zip(self.prefix, self.history, strict=True):
            mixed = 2 * x + y
            key = y if x in (0, t) and y else t + 1 + min(mixed, 2 * t - mixed)
            mu, v = rows[t + key]
            scores.append(64 * strength * mu - sign * 100 * a * v)
        offsets, den = project(scores, self.points, sign, a, c.floor)
        return offsets, den, a


def state(n: int, points: int) -> State:
    return State(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 1) -> tuple[Result, int]:
    from .edge_predict_paths import evaluate

    return evaluate(d, old, new, checks)
