"""Research-only stakes from estimated variation and remaining time.

Both directions retain the original initial wealth and integer threshold.
A larger, predeclared range of common stakes has its own strictly positive
factor floor. All policy choices are functions of completed rounds.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from math import isqrt, lcm
from pathlib import Path
from typing import Any

from arci import bellman, centered, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import v21
from bench.centered_worlds import Result
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

VERSION = "night-stake/1"
LOOKS = (3, 5, 7, 10, 14, 17)
HORIZON = 20
NIGHT_INPUTS = ("bench/night_stake_lock.json",)
LOCK = Path(__file__).with_name("night_stake_lock.json")
EXPECTED = "7610724d3bd64540089803624ee18fd8f7c2bac5b6b28cc3459616bdcb9111b7"


@dataclass(frozen=True)
class Config:
    weight: int = 40
    floor: int = 8
    boost: int = 112
    k0: int = 12
    k1: int = 14
    cap: int = 40
    shrink: int = 2
    conserve: int = 28
    amp: int = 100

    def __post_init__(self) -> None:
        if any(type(x) is not int for x in asdict(self).values()):
            raise ValueError("integer calibration required")
        if (
            (self.conserve != 0 and not 2 <= self.conserve <= 64)
            or not 1 <= self.boost <= 500
            or self.shrink > 100
        ):
            raise ValueError("unsafe parameter range")
        if not (1 <= self.floor <= 32 and 2 <= self.cap <= 64 - self.floor):
            raise ValueError("invalid support floor")
        if min(self.k0, self.k1) < 1 or max(self.k0, self.k1) + 4 > 64 - self.floor:
            raise ValueError("invalid warm-up stake")
        if not 0 <= self.weight <= 100 or not 0 <= self.amp <= 100 or self.shrink < 0:
            raise ValueError("invalid calibration")


@dataclass(frozen=True, kw_only=True)
class Policy(v21.Policy):
    config: Config
    cuts: tuple[tuple[int, ...], ...]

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
        t, n, m = completed, len(history), points
        if (n, m) != self.design:
            raise ValueError("wrong design")
        if t >= HORIZON:
            return (0, 0)
        hi = sum(2 * x > t for x in history)
        lo = sum(-2 * x > t for x in history)
        total = t * (losses + gains) - sum(x * x for x in history)
        tau = max(1, t * (t - 1)) * n
        raw = (1000 * total + tau // 2) // tau
        d0, d1 = distances
        if t in LOOKS:
            if variation is None or other is None:
                raise ValueError("arm variation required")
            row = features(n, m, t, losses, gains, raw, hi, lo, d0, d1, variation, other)
            coef = self.cuts[LOOKS.index(t)]
            if sum(a * b for a, b in zip(row, coef, strict=True)) < 0:
                return (0, 0)
        active = 100 * (hi + lo) >= 2 * m * n
        return (
            stake(self.config, n, m, t, 0, d0, raw, active),
            stake(self.config, n, m, t, 1, d1, raw, active),
        )


def project(
    history: Sequence[int], t: int, points: int, sign: int, a: int, c: Config
) -> tuple[list[int], int]:
    """Project three prediction levels onto the capped zero-sum plane.

    Work in signed coordinates. First subtract the common mean. If the
    highest group is pinned, solve again on the two remaining groups.
    The lowest group absorbs the residue exactly.
    """
    if sign not in (-1, 1) or not 0 < a <= 64 - c.floor:
        raise ValueError("invalid action")
    n = len(history)
    signs = [int(2 * sign * x > t) - int(-2 * sign * x > t) for x in history]
    high, low = signs.count(1), signs.count(-1)
    if not t or 100 * (high + low) < (4 if t == 1 else 2) * points * n or max(high, low) == n:
        return [0] * n, 1
    amp = Fraction(3, 8) if t == 1 else Fraction(c.amp, 100)
    top = Fraction((100 - sign * points) * (64 - c.floor - a), 100 * a)
    mid = amp * (low - high) / n
    hi = min(top, mid + amp)
    if hi < mid + amp:
        mid = min(top, (amp * low - hi * high) / (n - high))
    lo = -(high * hi + (n - high - low) * mid) / low if low else Fraction()
    den = lcm(hi.denominator, mid.denominator, lo.denominator)
    coords = [sign * int(den * x) for x in (lo, mid, hi)]
    return [coords[1 + j] for j in signs], den


def stake(c: Config, n: int, m: int, t: int, i: int, d: int, raw: int, active: bool) -> int:
    if t < 2:
        return (c.k0 if not t else c.k1) + 4 * i
    prior = 50 + (0 if active else 20 * m * i)
    variance = max(10, ((t - 1) * raw + c.shrink * prior) // (t - 1 + c.shrink))
    kelly = 640 * m // variance
    urgency = isqrt((133000 * d) // (variance * n * (HORIZON - t)))
    action = ((kelly * c.weight + urgency * (100 - c.weight)) * c.boost + 5000) // 10000
    cap = min(c.conserve, c.cap) if active and c.conserve else c.cap
    return min(cap, max(2, action))


def features(
    n: int,
    m: int,
    t: int,
    loss: int,
    gain: int,
    raw: int,
    pos: int,
    neg: int,
    d0: int,
    d1: int,
    variation: int,
    other: int,
) -> tuple[int, ...]:
    scale = t * m * n
    offset = abs((loss - gain) * 100 - scale)
    gap = min(32, 16 * offset // scale)
    # The effective variance is in thousandths. Persistent effects
    # contribute less than equally many independent changes.
    noise = min(32, raw // 5)
    flips = min(32, 400 * (pos + neg) // (m * n))
    unbalanced = min(16, 400 * abs(pos - neg) // (m * n))
    lead = int(d1 < d0)
    near = min(d0, d1)
    v = min(32, 400 * variation // (t * (t - 1) * n))
    low = max(0, 12 - noise)
    asymmetry = max(-16, min(16, 400 * (other - variation) // (t * (t - 1) * n)))
    skew = max(-16, min(16, (400 * (neg - pos) // (n * m))))
    return (
        16,
        (176 - near) // 4,
        gap - 12,
        noise - 12,
        flips,
        unbalanced,
        16 * lead,
        (noise - 12) * lead,
        min(32, 400 * gain // (n * t)) - 12,
        low,
        low * lead,
        min(16, v) - 8,
        min(24, max(0, v - 16)),
        max(0, 10 - gap),
        (flips - unbalanced) * lead,
        max(0, 16 - flips),
        asymmetry,
        abs(asymmetry),
        skew,
        min(16, v) * lead,
        max(0, 10 - gap) * lead,
        (noise - 12) * int(flips < 8),
        (gap - 12) * int(flips < 8),
        (gap - 12) * int(noise < 10),
    )


class State(v21.State):
    def __init__(self, n: int, points: int) -> None:
        self.rule = policy(n, points)
        self.control = [0] * n
        super().__init__(n, points)
        self.policy = self.rule

    def _plan(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        x, y = self.wealth_ratios()
        return self.rule.actions(
            history=self.history,
            points=self.points,
            completed=self.round,
            losses=self.losses,
            gains=self.gains,
            prior=prior,
            distances=(bellman.distance(*x), bellman.distance(*y)),
            variation=sum(x * (self.round - x) for x in self.control),
            other=sum(
                (x + y) * (self.round - x - y)
                for x, y in zip(self.control, self.history, strict=True)
            ),
        )

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        if side not in (0, 1):
            raise ValueError("invalid direction")
        a = self.actions[side]
        if not a:
            return [0] * self.tasks, 1, 0
        vec, den = project(self.history, self.round, self.points, 1 - 2 * side, a, self.rule.config)
        return vec, den, a

    def step_pairs(self, pairs: Sequence[centered.Pair]) -> Verdict:
        # The previous plan, including both bets, is fixed. This statistic
        # can enter only the following look. A missing arm adds no success.
        previous = self.control
        if len(pairs) == self.tasks:
            self.control = [x + int(a == 1) for x, (a, _) in zip(previous, pairs, strict=True)]
        try:
            return super().step_pairs(pairs)
        except (ValueError, TypeError):
            self.control = previous
            raise


def state(n: int, points: int) -> State:
    return State(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    from bench.night_stake_paths import evaluate

    return evaluate(d, old, new, checks)


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) not in v21.BANDS:
        raise ValueError("expected 100/200 tasks and 2/3 points")
    inputs = read(LOCK)
    if sha256(dump(inputs)).hexdigest() != EXPECTED or inputs["eligible_for_ci"] is not False:
        raise ValueError("unexpected stake lock")
    profile = inputs["profiles"][f"{n}:{points}"]
    config = Config(**profile["config"])
    cuts: tuple[tuple[int, ...], ...] = tuple(tuple(v) for v in profile["cut"])
    if len(cuts) != len(LOOKS) or any(
        len(v) != 24 or any(type(x) is not int or abs(x) > 48 for x in v) for v in cuts
    ):
        raise ValueError("invalid retirement coefficients")
    digest = hash_record(
        dict(
            design=(n, points),
            version=VERSION,
            config=asdict(config),
            cuts=cuts,
            looks=LOOKS,
            initial=sparse.INITIAL[n],
            threshold=bellman.TARGET,
            horizon=HORIZON,
        )
    )
    return Policy(HORIZON, b"", 0, digest, (n, points), (), (), config=config, cuts=cuts)
