"""Development-only predictable Bayesian shrinkage for intermittent changes.

On the current round, only the completed paired history determines the bets.
Each signed posterior mean is rounded once and projected with the locked
Centered v2 kernel. The prior is a working prediction model only.

Let d = new - old, m be the margin and s = +1 for PASS, -1 for BLOCK.
The exact engine multiplies 1 + q (m + d - shift), using one q equal
to s * stake / [64 (1 - s m)] for every task in that direction. Shifts
sum to zero and projection keeps the factors at least 1/2 on the entire
support. Under the directional conditional null the arithmetic mean of
expected factors is at most one. Conditional task independence and AM-GM
then bound expected product growth by one. Each conservative completion
lowers or preserves the product for the already chosen forecasts.
Retirement issues no new directional decision. These arguments do not
establish conditional independence for empirical bootstraps.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import lru_cache
from math import isqrt, prod
from typing import Any

from arci import bellman, centered, centered_v2, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import v21
from bench.centered_worlds import Result
from bench.sparse_arrays import Design

VERSION = "night-shrink-dev/1"
Q = 64


@dataclass(frozen=True)
class Config:
    odds: int = 32
    atom: int = 50
    pass_scale: int = 100
    block_scale: int = 100
    first_p: int = 12
    first_b: int = 19
    prior: int = 2
    boost: int = 100
    ceiling: int = 32
    signal: int = 0
    selective: int = 0
    hedge: int = 0
    taper: int = 0
    warm: int = 0
    uncertain: bool = False
    # Stop if both directional wealth distances exceed a declining threshold.
    start: int = 5
    threshold: int = 160
    decay: int = 3
    gap: int = 0
    gate: int = 6
    dynamic: bool = False
    instability: int = 0
    risk: int = 0
    persistence: int = 0
    separation: int = 0
    bias: int = 0
    interior: int = 0
    knot: int = 6
    stability: int = 0
    guard: int = 0

    def __post_init__(self) -> None:
        for k, v in asdict(self).items():
            if type(v) is not (bool if k in ("dynamic", "uncertain") else int):
                raise ValueError("non-integral parameters")
        if not (
            1 <= self.ceiling <= 32
            and 1 <= self.first_p <= 32
            and 1 <= self.first_b <= 32
            and 0 <= self.warm <= 29
            and self.prior >= 1
            and 0 <= self.taper <= 100
            and min(self.pass_scale, self.block_scale) > 0
            and 2 <= self.start <= 20
            and 0 <= self.hedge <= 64
        ):
            raise ValueError("invalid staking policy")


def _beta(a: int, b: int, u: int, v: int) -> Fraction:
    """Beta-Bernoulli sequence probability with half-unit shape parameters."""
    return Fraction(
        prod(range(a, a + 2 * u, 2)) * prod(range(b, b + 2 * v, 2)),
        prod(range(a + b, a + b + 2 * (u + v), 2)),
    )


@lru_cache(maxsize=64)
def weights(odds: int, atom: int) -> tuple[tuple[int, ...], ...]:
    """Old arm constant and k flips. Uniform task prior over signs.

    Common-rate Beta(1/2,1/2) noise competes with a fixed baseline and a
    candidate flip probability that is either 1 or a Beta(2,1) draw.
    Odds absorb the factor of two from the uniform sign prior on changed
    tasks. At k=0 the directional predictor abstains. The separate variance
    adjustment is applied later, before the exact zero-sum projection.
    """
    if not 0 <= atom <= 100 or odds < 1:
        raise ValueError("invalid prior")
    rows = []
    for t in range(20):
        row = [0]
        for k in range(1, t + 1):
            noise = _beta(1, 1, k, 2 * t - k)
            active = (100 - atom) * _beta(4, 2, k, t - k)
            fixed = atom * int(k == t)
            prediction = (fixed + active * Fraction(k + 2, t + 3)) / (
                fixed + active + 100 * odds * noise
            )
            row.append(round(Q * prediction))
        rows.append(tuple(row))
    return tuple(rows)


def variance(t: int, loss: int, gain: int, squares: int) -> int:
    """Past disagreement after removing estimated persistent signal.

    The average cross-round product of the task's signed differences estimates
    its squared mean under the working stationary model. Clip at zero.
    """
    total = loss + gain
    return total - max(0, squares - total) // (t - 1) if t > 1 else total


@dataclass(frozen=True, kw_only=True)
class Policy(v21.Policy):
    config: Config
    shifts: tuple[tuple[int, ...], ...]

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
    ) -> tuple[int, int]:
        n, t = len(history), completed
        if (n, points) != self.design:
            raise ValueError("wrong design")
        c = self.config
        if t >= self.limit:
            return 0, 0
        margin = n * t * points
        if (
            not c.dynamic
            and t >= c.start
            and min(distances) > c.threshold - c.decay * (t - c.start)
        ):
            return 0, 0
        if c.gap and t >= c.gate and 100 * abs(100 * (losses - gains) - margin) <= margin * c.gap:
            return 0, 0
        if not t:
            return c.first_p, c.first_b
        residual = variance(t, losses, gains, sum(x * x for x in history))

        active = 10000 * (losses + gains - residual) >= c.signal * margin
        cap = c.ceiling if active else 32

        def stake(i: int) -> int:
            if prior is not None and not prior[i]:
                return 0
            # Stabilize inverse-variance bets with a small fixed prior.
            units = 100 * residual + c.prior * n * (6 + i * points)
            scale = c.block_scale if i else c.pass_scale
            suggested = (64 * points * n * (t + c.prior) * scale + 50 * units) // (100 * units)
            needed = 7 * c.boost * distances[i] // (5 * n * points * (self.limit - t))
            if c.warm and t == 1:
                return c.warm + 3 * i
            if c.taper:
                # Approximate minimum terminal z-score in a lognormal model.
                # 64**2 * 2 * ln(2) * 100 / 32, rounded to 17745.
                close = isqrt(17745 * distances[i] * (t + c.prior) // (units * (self.limit - t)))
                suggested = ((100 - c.taper) * suggested + c.taper * close + 50) // 100
            return min(cap, max(1, suggested, needed))

        return stake(0), stake(1)


# Highest-scoring nominees in night_shrink_guard.json, selected before
# scoring the independent development stream. No data files are loaded at runtime.
CHOICES = {
    (100, 2): Config(
        odds=4,
        atom=85,
        pass_scale=85,
        first_p=17,
        first_b=16,
        prior=4,
        ceiling=20,
        signal=45,
        hedge=6,
        warm=14,
        uncertain=True,
        start=3,
        threshold=211,
        decay=6,
        dynamic=True,
        separation=4,
        interior=5,
        knot=5,
    ),
    (100, 3): Config(
        odds=8,
        atom=65,
        pass_scale=115,
        block_scale=125,
        first_p=15,
        first_b=18,
        ceiling=19,
        signal=50,
        hedge=6,
        taper=60,
        warm=14,
        uncertain=True,
        start=6,
        threshold=355,
        decay=9,
        dynamic=True,
        instability=2,
        persistence=-6,
        separation=4,
        bias=10,
        interior=120,
    ),
    (200, 2): Config(
        odds=8,
        atom=65,
        pass_scale=115,
        block_scale=125,
        first_p=15,
        first_b=18,
        ceiling=19,
        signal=50,
        hedge=6,
        taper=60,
        warm=14,
        uncertain=True,
        start=6,
        threshold=356,
        decay=9,
        dynamic=True,
        risk=3,
        persistence=-6,
        separation=6,
        bias=20,
        interior=120,
    ),
    (200, 3): Config(
        odds=8,
        atom=65,
        block_scale=110,
        first_p=15,
        first_b=18,
        ceiling=19,
        signal=50,
        hedge=6,
        taper=60,
        warm=14,
        uncertain=True,
        start=7,
        threshold=348,
        decay=12,
        dynamic=True,
        instability=1,
        risk=6,
        persistence=8,
        separation=6,
        bias=10,
        interior=30,
    ),
}
EXPECTED = {
    (100, 2): "7d180d6878f2ab2a479469d733356f5a4bfe25a4db46559e26c106e502f5d1df",
    (100, 3): "63ba52853f2766b96b9c91fd85aac4235f8be5b299328525ee1bf7f8792a9da0",
    (200, 2): "f4c74cdde2d5d4a07fe01de34cab2eb53d36bcb7a8d93f7d06dab3ec2ab0eeeb",
    (200, 3): "902c85c68dae546ac3b0020958332413148f6945f060f89ee21bb6c430c61690",
}


@lru_cache(maxsize=256, typed=True)
def candidate(n: int, points: int, c: Config) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) not in centered.DESIGNS:
        raise ValueError("unsupported design")
    shifts = weights(c.odds, c.atom)
    digest = hash_record(
        dict(
            version=VERSION,
            design=(n, points),
            cap=20,
            prior=asdict(c),
            floor="1/2",
            q=Q,
            forecasts=shifts,
            weak=weights(512, c.atom) if c.selective else (),
            threshold=bellman.TARGET,
            initial=sparse.INITIAL[n],
            forecast="constant-original-arm,uniform-prior-on-signs,variance-offset/2",
            stake="pooled-repeat-adjusted-inverse-variance-with-deadline/2",
            stop="dynamic-integer-priority-variance-hinge/3",
            missing="directional-bounds",
        )
    )
    return Policy(20, b"", 0, digest, (n, points), (), (), config=c, shifts=shifts)


def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) not in CHOICES:
        raise ValueError("unsupported design")
    result = candidate(n, points, CHOICES[n, points])
    if result.digest != EXPECTED[n, points]:
        raise ValueError("shrinkage policy fingerprint mismatch")
    return result


class State(v21.State):
    """Reuse the exact launch, completion, monitoring and wealth logic."""

    def __init__(self, n: int, points: int, config: Config | None = None) -> None:
        super().__init__(n, points)
        self.shrink = policy(n, points) if config is None else candidate(n, points, config)
        self.policy = self.shrink
        self.actions = self._plan(None)
        self.original = [0] * n
        self.complete = [True] * n

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        if side not in (0, 1):
            raise ValueError("invalid direction")
        a = self.actions[side]
        if not a or self.round >= 20:
            return [0] * self.tasks, 1, 0
        c = self.shrink.config
        t = self.round
        residual = variance(t, self.losses, self.gains, sum(x * x for x in self.history))
        strong = (
            10000 * (self.losses + self.gains - residual)
            >= c.selective * t * self.tasks * self.points
        )
        w = self.shrink.shifts[t] if strong else weights(512, c.atom)[t]
        prediction = [
            w[x]
            if x > 0 and count == 0 and known
            else -w[-x]
            if x < 0 and count == self.round and known
            else -(1 - 2 * side) * c.hedge
            if 0 < count < t and known
            else 0
            for x, count, known in zip(self.history, self.original, self.complete, strict=True)
        ]
        if c.uncertain:
            prediction = [
                x - (1 - 2 * side) * c.hedge * (Q - abs(x)) // Q
                if h and ok and count in (0, t)
                else x
                for x, h, count, ok in zip(
                    prediction, self.history, self.original, self.complete, strict=True
                )
            ]
        vec, den = centered_v2.project(prediction, Q, self.points, a, 1 - 2 * side)
        return vec, den, a

    def retire(self) -> bool:
        """Retire unresolved paths with too little remaining evidence.

        Distances are measured in 1/32 bits of log wealth. The piecewise
        penalties near the decision margin vary with baseline instability.
        These choices affect future sampling alone, never a crossing.
        """
        c = self.shrink.config
        t, n, m = self.round, self.tasks, self.points
        if not c.dynamic or t < c.start:
            return False
        p, b = (bellman.distance(*w) for w in self.wealth_ratios())
        var = variance(t, self.losses, self.gains, sum(x * x for x in self.history))
        effect = self.losses + self.gains - var
        gap = abs(100 * (self.losses - self.gains) - n * m * t)
        flicker = sum(a * (t - a) for a in self.original)
        # Half the fraction of pairs of older baseline runs disagreeing on a task.
        volatility = min(10, max(0, 100 * flicker // (n * t * (t - 1)) - 5))
        quiet = max(0, 10 - 400 * flicker // (n * t * (t - 1)))
        risk = min(15, 100 * var // (n * t)) - 5
        signal = min(8, 200 * effect // (n * t * m))
        separation = min(20, 10 * gap // (n * t * m)) - 10
        distance = min(p, b + c.bias)
        score = (
            distance
            + c.decay * (t - c.start)
            + c.instability * volatility
            + c.risk * risk
            + c.persistence * signal
            - c.separation * separation
            + c.interior * max(0, c.knot - 10 - separation)
            + c.stability * quiet
            + c.guard * quiet * max(0, -2 - separation)
        )
        return score > c.threshold

    def step_pairs(self, pairs: Sequence[centered.Pair]) -> Verdict:
        # The parent takes both forecasts before accessing this round's grades.
        result = super().step_pairs(pairs)
        for j, (old, new) in enumerate(pairs):
            self.original[j] += int(old == 1)
            self.complete[j] &= old is not None and new is not None
        if not self.held and result == Verdict.INCONCLUSIVE and self.retire():
            self.actions = (0, 0)
            self.held = True
        return result


def state(n: int, points: int) -> State:
    return State(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    from bench.night_shrink_paths import evaluate

    return evaluate(d, old, new, policy(d.tasks, d.points), checks)
