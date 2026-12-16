"""Offline predictable shifts for stable and intermittent paired changes.

Completed paired differences estimate persistent signal from cross-round
products. The change in arm variability estimates remaining intermittent
noise. Their ratio selects a working prior for flip frequency. Only completed
rounds enter forecasts, stake choice or retirement. Predictions need not be
calibrated for validity. Integer zero-sum projection, a common directional
stake and a strictly positive support floor preserve the existing conditional
product proof under task independence. No CI registration or field claim.

For each task let h sum signed differences over t completed pairs. Summing
h squared minus its discordance count estimates t(t-1) times the squared
mean difference. A task with fixed baseline and flip probability p contributes
p squared after normalization. The increase in candidate Bernoulli variation
estimates p(1-p). Their ratio, first term over total, estimates p in a common
flip model. Pooling, clipping and binning are prediction heuristics only.
The signed variance adjustment is a first-order correction to expected log
growth and uses the same predeclared stake on every task within a side.

"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import gcd, prod
from pathlib import Path
from typing import Any

from arci import bellman, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import night_stake as base
from bench.centered_worlds import Result
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

VERSION = "next-predict/1"
NEXT_INPUTS = (
    "bench/next_predict_lock.json",
    "bench/next_predict_paths.py",
    "bench/night_stake_lock.json",
)
EXPECTED = "79a128febd178edd579c8f5004fc763ab6656f34036e74f8e498d0021923f314"
Q = 256
UNIT = 6400 * Q
Tables = tuple[tuple[tuple[tuple[int, int], ...], ...], ...]


def beta(a: int, b: int, k: int, r: int) -> F:
    """Probability of a Bernoulli sequence under Beta(a/2,b/2)."""
    return F(
        prod(range(a, a + 2 * k, 2)) * prod(range(b, b + 2 * r, 2)),
        prod(range(a + b, a + b + 2 * (k + r), 2)),
    )


@lru_cache(maxsize=1)
def table() -> Tables:
    """Mean and variance of each task difference in units of 1/256.

    The null mixture has a common Bernoulli rate with a Jeffreys prior.
    A constant original arm allows a second hypothesis in which candidate
    flips have a common task-specific rate. A stable alternative includes
    a point mass on certain flips. The prior odds absorb the two signs.
    No directional prediction is made for a task without any observed flip.
    """
    rows = []
    for t in range(base.HORIZON):
        bands = []
        for kind in range(4):
            vals = []
            for key in range(-t, 2 * t + 2):
                directional = 0 < abs(key) <= t
                k = abs(key) if abs(key) <= t else key - t - 1
                mu = F(0)
                v = (
                    F((2 * k + 1) * (4 * t - 2 * k + 1), 2 * (2 * t + 1) * (2 * t + 2))
                    if k
                    else F(0)
                )
                if directional and kind:
                    a, b, fixed = ((10, 10, 0), (15, 5, 0), (8, 2, 80))[kind - 1]
                    null = 600 * beta(1, 1, k, 2 * t - k)
                    mixed = (100 - fixed) * beta(a, b, k, t - k)
                    atom = F(fixed * int(k == t))
                    total = null + mixed + atom
                    mu = (
                        (mixed * F(2 * k + a, 2 * t + a + b) + atom) / total
                        if t > 1
                        else F(38, 100)
                    )
                    v = mu * (1 - mu) + v * null / total
                vals.append((round(Q * mu) * (1 if key >= 0 else -1), round(Q * v)))
            bands.append(tuple(vals))
        rows.append(tuple(bands))
    return tuple(rows)


def project(
    scores: Sequence[int], points: int, sign: int, stake: int, floor: int
) -> tuple[list[int], int]:
    """Exact upper projection in signed coordinates with zero-sum offsets."""
    if sign not in (1, -1) or not 0 < stake <= 64 - floor < 64 or not scores:
        raise ValueError("invalid projection")
    n = len(scores)
    if stake == 64 - floor:
        return [0] * n, 1
    counts = Counter(sign * x for x in scores)
    top = UNIT * (100 - sign * points) * (64 - floor - stake)
    scale = 100 * stake
    count = n
    free = sum(x * k for x, k in counts.items())
    for x in sorted(counts, reverse=True):
        # Solve the zero-sum equation with all higher forecasts pinned.
        delta = free * scale + top * (n - count)
        if x * scale * count - delta <= top * count:
            break
        free -= x * counts[x]
        count -= counts[x]
    else:
        raise ArithmeticError("empty active set")
    values = {x: sign * min(top * count, x * scale * count - delta) for x in counts}
    den = UNIT * scale * count
    common = gcd(den, *values.values())
    return [values[sign * x] // common for x in scores], den // common


def extra(
    t: int, n: int, m: int, effect: int, excess: int, unbalanced: int, lead: int
) -> tuple[int, ...]:
    tau = n * m * t * (t - 1)
    repeat = max(0, min(32, 800 * effect // tau))
    change = max(0, min(24, 800 * excess // tau))
    mixed = max(0, min(repeat, change, 24 - repeat))
    unchanged = max(0, 12 - change - repeat)
    return repeat, change, mixed, max(0, mixed - unbalanced), unchanged, unchanged * lead


@dataclass(frozen=True)
class Policy(base.Policy):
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
    ) -> tuple[int, int]:
        t, n = completed, len(history)
        if (n, points) != self.design:
            raise ValueError("design mismatch")
        if t >= self.limit:
            return 0, 0
        hi = sum(2 * x > t for x in history)
        lo = sum(-2 * x > t for x in history)
        total = losses + gains
        residual = t * total - sum(x * x for x in history)
        tau = n * max(1, t * (t - 1))
        raw = (1000 * residual + tau // 2) // tau
        d0, d1 = distances
        if t in base.LOOKS:
            if variation is None or other is None:
                raise ValueError("complete prefix needed")
            row = base.features(n, points, t, losses, gains, raw, hi, lo, d0, d1, variation, other)
            row += extra(
                t, n, points, (t - 1) * total - residual, other - variation, row[5], int(d1 < d0)
            )
            if sum(a * b for a, b in zip(row, self.cuts[base.LOOKS.index(t)], strict=True)) < 0:
                return 0, 0
        active = 100 * (hi + lo) >= 2 * points * n
        return (
            base.stake(self.config, n, points, t, 0, d0, raw, active),
            base.stake(self.config, n, points, t, 1, d1, raw, active),
        )


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or n not in (100, 200) or points not in (2, 3):
        raise ValueError("unsupported design")
    document = read(Path(__file__).with_name("next_predict_lock.json"))
    if (
        document.get("eligible_for_ci") is not False
        or sha256(dump(document)).hexdigest() != EXPECTED
    ):
        raise ValueError("unexpected configuration")
    locked = document["profiles"][f"{n}:{points}"]
    config = base.Config(**locked["rule"])
    cuts = tuple(tuple(row) for row in locked["cut"])
    if len(cuts) != len(base.LOOKS) or any(
        len(row) != 30 or any(type(x) is not int or abs(x) > 48 for x in row) for row in cuts
    ):
        raise ValueError("invalid retirement coefficients")
    digest = hash_record(
        dict(
            version=VERSION,
            design=(n, points),
            profile=locked,
            predictions=table(),
            initial=sparse.INITIAL[n],
            threshold=bellman.TARGET,
            cap=base.HORIZON,
            looks=base.LOOKS,
            unit=UNIT,
        )
    )
    return Policy(base.HORIZON, b"", 0, digest, (n, points), (), (), config=config, cuts=cuts)


class State(base.State):
    def __init__(self, n: int, points: int) -> None:
        self.prefix: tuple[int, ...] = ()
        super().__init__(n, points)
        self.rule = policy(n, points)
        self.policy = self.rule
        self.actions = self._plan(None)

    def _plan(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        # The parent collects the forthcoming baseline before applying bets.
        # Freeze an immutable copy now, at the previous completed look.
        self.prefix = tuple(self.control)
        return super()._plan(prior)

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        if side not in (0, 1):
            raise ValueError("invalid direction")
        a = self.actions[side]
        n, m, t = self.tasks, self.points, self.round
        if not a or self.held or self.verdict != Verdict.INCONCLUSIVE or t >= self.rule.limit:
            return [0] * n, 1, 0
        effect = sum(x * x for x in self.history) - self.losses - self.gains
        variation = sum(x * (t - x) for x in self.prefix)
        other = sum((x + y) * (t - x - y) for x, y in zip(self.prefix, self.history, strict=True))
        noise = max(0, other - variation)
        if t < 2:
            kind = 3 if 100 * (self.losses + self.gains) >= 4 * m * n else 0
        elif 10000 * effect < 40 * n * m * t * (t - 1):
            kind = 0
        else:
            kind = 1 if 3 * effect < 5 * noise else 2 if effect < 6 * noise else 3
        predictions = table()[t][kind]
        sign = 1 - 2 * side
        scores = []
        for x, y in zip(self.prefix, self.history, strict=True):
            count = 2 * x + y
            key = y if x in (0, t) and y else t + 1 + min(count, 2 * t - count)
            mu, v = predictions[t + key]
            scores.append(6400 * mu - sign * 100 * a * v)
        vec, den = project(scores, m, sign, a, self.rule.config.floor)
        return vec, den, a


def state(n: int, points: int) -> State:
    return State(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    from .next_predict_paths import evaluate

    return evaluate(d, old, new, checks)
