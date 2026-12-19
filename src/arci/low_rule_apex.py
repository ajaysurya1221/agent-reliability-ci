"""The four selected Apex profiles, used before and outside Bellman routing.

All forecasts and continuation cuts consume only the completed prefix. A
stopped process is never restarted. Betting offsets are integer projections
with zero sum and a per-task multiplier floor of 1/64.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from collections.abc import Sequence
from math import gcd, isqrt
from typing import NamedTuple

from arci.low_rule_tables import Config, profile, tables

LOOKS = (2, 3, 4, 5, 7, 9, 12, 16)
FUTILITY = (6, 8, 10, 11, 13, 14, 15, 17, 18, 19)
UNIT = 6400 * 256
Pair = tuple[int | None, int | None]


class Bet(NamedTuple):
    stake: int
    offsets: tuple[int, ...] = ()
    denominator: int = 1


class Observation(NamedTuple):
    kind: int
    raw: int
    mode: int
    plain: bool


def _observe(
    n: int, m: int, t: int, loss: int, gain: int, squared: int, delta: int, gplus: int, gminus: int
) -> Observation:
    """Rates in thousandths for the selected forecast family (4)."""
    total = loss + gain
    k = 2 * m * n // 100
    if t == 1:
        level = 3 if gain >= k - 1 and loss >= k - 1 and total >= 2 * k else 0
        return Observation(level, 0, level, False)
    tau = n * t * (t - 1)
    signal = squared - total
    noise = max(0, delta)
    raw = (1000 * (t * total - squared) + tau // 2) // tau
    kind = 1 if 3 * signal < 5 * noise else (2 if signal < 6 * noise else 3)
    if 10000 * signal < 40 * m * tau:
        kind = 0
    balanced = gminus >= k - 1 and 2 * gplus >= k - 1
    mode = 0 if kind == 0 else (2 if balanced else (1 if kind == 3 else 3))
    plain = 1000 * delta < 4 * m * tau and 100 * abs(loss - gain) < m * n * t
    return Observation(4 if balanced else kind, raw, mode, plain)


def _stake(c: Config, n: int, m: int, t: int, side: int, d: int, obs: Observation) -> int:
    if t == 1:
        return (c.early_swap if obs.kind > 0 else c.early) + c.early_block * side
    v = max(12, (4 * (t - 1) * obs.raw + c.shrink * c.prior) // (4 * (t - 1) + c.shrink))
    scale = (
        c.strength
        + c.block * side
        + c.ramp * (10 - t)
        + (c.swap if obs.mode > 0 else 0)
        + (c.stable if obs.plain else 0)
        + (c.extra if obs.mode == 3 else 0)
    )
    z = max(1, d + c.shift)
    urge = isqrt(scale * scale * z * 4 // (v * n * (20 - t)))
    stake = ((100 - c.kelly) * urge + c.kelly * (1280 * m // v) + 100) // 200
    return max(2, min(stake, c.plateau if obs.mode > 0 else c.cap))


def _project(scores: list[int], points: int, sign: int, stake: int) -> Bet:
    """Pin the extreme forecasts, then re-center the remaining active set."""
    if stake == 63:
        return Bet(stake)
    counts = Counter(sign * x for x in scores)
    top = UNIT * (100 - sign * points) * (63 - stake)
    scale = 100 * stake
    count = len(scores)
    free = sum(x * k for x, k in counts.items())
    for x in sorted(counts, reverse=True):
        delta = free * scale + top * (len(scores) - count)
        if x * scale * count - delta <= top * count:
            break
        free -= x * counts[x]
        count -= counts[x]
    else:
        raise ArithmeticError("empty forecast projection")
    values = {x: sign * min(top * count, x * scale * count - delta) for x in counts}
    den = UNIT * scale * count
    common = gcd(den, *values.values())
    return Bet(stake, tuple(values[sign * x] // common for x in scores), den // common)


def _bucket(x: int, cuts: tuple[int, ...]) -> int:
    return bisect_left(cuts, x)


def _encoding(fields: tuple[int, ...], t: int) -> tuple[int, tuple[int, ...]]:
    """Continuation cell and 39 residual interactions, in training order."""
    (
        a,
        z,
        mode,
        net,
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
    indicator = growth + z2
    if mode == 0:
        signal = 2 if indicator > 45 else (1 if indicator > 6 else 0)
        if plus >= 3 and minus >= 3:
            signal = 4
    elif mode == 1:
        signal = 3
    else:
        signal = 5 if gain >= 3 and loss >= 3 else 4
    if loss >= 4 and loss - gain >= 3:
        signal = 3
    if signal == 0 and indicator < -10:
        signal = 6
    if signal == 1 and rare >= 4:
        signal = 7
    if ratio < 52 or baseline > 125:
        signal = 8
    noise = _bucket(baseline, (14, 26, 38, 49, 60, 75, 96))
    cell = 2 * (2 * signal + (z < a)) + (passed < 79)
    group = cell * 8 + noise

    cohort = int(a >= z) if mode == 0 else mode + 1
    if ratio < 50 or baseline > 120:
        cohort = 5
    rate = _bucket(passed, (72, 76, 77, 78, 79, 80, 82, 85))
    rho = _bucket(ratio, (48, 81, 95, 104, 118, 149))
    trajectory = _bucket(rough, (17, 36, 51, 81, 131))
    spread = _bucket(paired, (18, 32, 47, 62, 79, 115))
    mark = _bucket(indicator, (-12, 0, 12, 27, 47, 65, 95))
    weak = _bucket(rare * 10 // t, (-4, 0, 4, 10, 21, 32))
    strong = _bucket(10 * (loss - gain), (-20, 0, 20, 30, 40, 50))
    volatile = _bucket(unstable * 80 // (t + 10), (16, 31, 44, 54, 63, 75, 91))
    exposed = _bucket(affected, (5, 10, 15, 20, 25, 30))
    irregular = _bucket(plus + minus, (1, 3, 5, 7, 9, 11))
    other = _bucket(max(a, z), (150, 190, 230, 270, 310))
    drift = _bucket(10 * net // t, (-5, 5, 15, 25, 35, 45))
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
        10 * _bucket(affected - unstable, (0, 2, 4, 6, 8, 10, 14)) + weak,
        10 * drift + trajectory,
        10 * drift + spread,
        10 * strong + mark,
        10 * mark + rho,
        10 * mark + irregular,
        10 * drift + rate,
        10 * irregular + exposed,
        10 * weak + exposed,
    )
    return group, tuple(100 * j + k for j, k in enumerate(interactions))


class Prior:
    """Task-ordered cumulative state for the prior and the first two local bets."""

    def __init__(self, n: int, m: int):
        self.n = n
        self.m = m
        self.policy = profile(n, m)
        if self.policy.config.forecast != 4 or self.policy.config.floor != 1:
            raise ValueError("unsupported Apex profile")
        self.old = [0] * n
        self.new = [0] * n
        self.joint = [0] * n
        self.rough = 0
        self.net = 0

    def opening(self) -> tuple[Bet, Bet]:
        c = self.policy.config
        return Bet(c.opening), Bet(c.opening_block)

    def _forecast(
        self, t: int, side: int, obs: Observation, stake: int, loss: int, gain: int
    ) -> Bet:
        n, m = self.n, self.m
        pred = tables().forecasts[t][obs.kind]
        sign = 1 - 2 * side
        scores: list[int] = []
        for x, y in zip(self.old, self.new, strict=True):
            key = y - x if x in (0, t) and y != x else t + 1 + min(x + y, 2 * t - x - y)
            mu, v = pred[t + key]
            if t == 1 and obs.kind > 0 and mu != 0:
                k = 2 * n * m // 100
                amount = gain if mu > 0 else loss
                strength = 210 if 100 * (loss + gain) >= 4 * n * m + 3 * n else 151
                raw = min(215, strength * k // max(amount, 1))
                mu = raw if mu > 0 else -raw
                v = (256 - raw) * raw // 256
            scores.append(6400 * mu - sign * self.policy.config.tilt * stake * v)
        return _project(scores, m, sign, stake)

    def advance(
        self, t: int, row: Sequence[Pair], loss: int, gain: int, dp: int, db: int
    ) -> tuple[Bet, Bet] | None:
        n, m = self.n, self.m
        for i, (a, b) in enumerate(row):
            self.old[i] += a == 1
            self.new[i] += b == 1
            self.joint[i] += a == b == 1
        x, y = self.old, self.new
        net = loss - gain
        self.rough += (net - self.net) ** 2
        self.net = net
        diff = [a - b for a, b in zip(x, y, strict=True)]
        gains = [b if a == 0 else 0 for a, b in zip(x, y, strict=True)]
        old = sum(a * (t - a) for a in x)
        new = sum(b * (t - b) for b in y)
        sq = sum(d * d for d in diff)
        plausible = sum(3 * g >= 2 * t for g in gains) if t >= 3 else diff.count(-t)
        obs = _observe(n, m, t, loss, gain, sq, new - old, plausible, diff.count(t))
        if t in LOOKS:
            losses = [t - b if a == t else 0 for a, b in zip(x, y, strict=True)]
            z = sum(d * r * (r - 1 if t > 2 else 1) for d, r in zip(diff, self.joint, strict=True))
            den = (n // 100) * t * (t - 1)
            f = n // 100
            variation = t * (loss + gain) - sq
            fields = (
                dp,
                db,
                obs.mode,
                net // f,
                20 * old // den,
                10 * (new - old) // den,
                100 * variation // (old + new + 1),
                10 * variation // den,
                diff.count(-t) // f,
                diff.count(t) // f,
                10 * z // (den * max(1, t - 2)),
                sum(g >= 2 for g in gains) // f,
                sum(r >= 2 for r in losses) // f,
                (losses.count(1) - gains.count(1)) // f,
                sum(0 < a < t for a in x) // f,
                10 * (t * self.rough - net * net) // den,
                sum(x) // (f * t),
                sum(0 < a + b < 2 * t for a, b in zip(x, y, strict=True)) // f,
            )
            group, terms = _encoding(tuple(min(32767, max(-32767, w)) for w in fields), t)
            cut = self.policy.cuts[LOOKS.index(t)][group]
            distance = min(dp, db)
            if abs(distance - cut) <= 68:
                cut += sum(self.policy.effects[j] for j in terms) // 16
            if distance > cut:
                return None
        elif t in FUTILITY:
            cell = 2 * int(obs.mode > 0) + int(db < dp)
            if min(dp, db) > self.policy.futility[FUTILITY.index(t)][cell]:
                return None
        a = _stake(self.policy.config, n, m, t, 0, dp, obs)
        b = _stake(self.policy.config, n, m, t, 1, db, obs)
        return self._forecast(t, 0, obs, a, loss, gain), self._forecast(t, 1, obs, b, loss, gain)
