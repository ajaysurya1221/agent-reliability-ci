"""Offline Centered 2.1 pilot. No production registration, seal or CI status.

The 2.0 rule supplies historical estimates of crossing values. Our changed
policy chooses only *which* predictable action to take and when to retire.
The existing state still evaluates the exact integer products, conservative
completions, vetoes and disjoint directional budgets.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256

from arci import bellman, centered, sparse
from arci import centered_v2 as v8
from arci.change_tuned import BASELINE_FLAG, ERROR_DENOMINATOR, ERROR_FLAG
from arci.hashing import hash_record
from arci.schema import Verdict

VERSION = "centered/2.1-dev"
EXPECTED = {
    (100, 2): "999707880ae8804ebdf0a2c1094f0983d48d36e0a6091c8bc3d58f9a663e8b6e",
    (100, 3): "d29d5bce5706f9c471711d3c8280905fd0f445444cee91c44faa2e9f9efbafc3",
    (200, 2): "552926a73dfd0c3731a8dd28c56556d3babf8cce3d27947f75e126b633a08497",
    (200, 3): "e8cfc3b67617a8eab277e66164e599bfb486dd59311fc225babfa70c911a2963",
}
# Percentage of margin regarded as too close to call, after 6, 8, 10, 12 rounds.
BANDS = {
    (100, 2): (15, 50, 60, 60),
    (100, 3): (40, 40, 60, 60),
    (200, 2): (30, 40, 60, 60),
    (200, 3): (15, 20, 40, 40),
}
# A direction retires if it has less than 40 * 2**(-(cutoff-1)/32)
# wealth at or after the indicated look.
CUTOFF = {(100, 2): (4, 205), (100, 3): (5, 245), (200, 2): (5, 255), (200, 3): (5, 280)}
STEPS = 4
REGIMES = 9 + 3 * STEPS


def regime(
    n: int,
    points: int,
    side: int,
    t: int,
    losses: int,
    gains: int,
    positive: int,
    negative: int,
    mass: int,
) -> int:
    if not t:
        return 2
    pairs = n * t
    matched = positive + negative
    persistent = 100 * matched >= 2 * points * n
    # Excess persistent losses at least as large as the margin stay
    # on the loss branch even if several tasks have also improved.
    kind = 0 if not persistent else 1 if 100 * (negative - positive) >= points * n else 2
    noise = losses + gains if side == 0 else 2 * gains
    if t >= 2 and persistent:
        noise = losses + gains - mass
    if t >= 2 and 7 * pairs <= 200 * noise < 11 * pairs:
        return 9 + kind * STEPS + (200 * noise) // pairs - 7
    return 3 * kind + int(400 * noise >= 5 * pairs) + int(200 * noise >= 7 * pairs)


def blend(middle: int, high: int, step: int) -> int:
    """Interpolate stakes across four half-point bins. Remain on the same grid.

    Zero at the archived discontinuity is replaced by the high-noise action
    only where that table would still continue. Never average forecast IDs.
    """
    if not middle or not high:
        return high
    mode, a = divmod(middle - 1, 32)
    other, b = divmod(high - 1, 32)
    if mode != other:
        return middle if 2 * step < STEPS else high
    return mode * 32 + 1 + ((STEPS - step) * a + step * b + STEPS // 2) // STEPS


@dataclass(frozen=True)
class Policy(v8.Policy):
    design: tuple[int, int]
    schedule: tuple[int, ...]
    noisy: tuple[int, ...] = ()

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
        t = completed
        n = len(history)
        if (n, points) != self.design:
            raise ValueError("wrong design")
        if t >= self.limit:
            return (0, 0)
        if t >= 6:
            margin = n * t * points
            # Discount perfectly persistent gains. Remaining gains estimate
            # how much background disagreement is competing with the signal.
            uncertain = gains - t * history.count(t)
            bands = (
                self.noisy if self.band and 200 * uncertain >= self.band * n * t else self.schedule
            )
            pct = bands[min(len(bands) - 1, (t - 6) // 2)]
            if 100 * abs(100 * (losses - gains) - margin) <= pct * margin:
                return (0, 0)
        pos = sum(2 * x > t for x in history)
        neg = sum(-2 * x > t for x in history)
        mass = sum(abs(x) for x in history if 2 * abs(x) > t)

        def pick(i: int) -> int:
            if prior is not None and not prior[i]:
                return 0
            k = regime(n, points, i, t, losses, gains, pos, neg, mass)
            return self.data[((2 * t + i) * REGIMES + k) * v8.WIDTH + distances[i]]

        a, b = pick(0), pick(1)
        if (not a and distances[1] == bellman.BINS) or (not b and distances[0] == bellman.BINS):
            return (0, 0)
        return (a, b)


@lru_cache(maxsize=4, typed=True)
def initial_policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) not in BANDS:
        raise ValueError("requires 100 or 200 tasks and 2 or 3 points")
    base = v8.tables(n, points)
    start, cutoff = CUTOFF[n, points]
    schedule = BANDS[n, points]
    result = bytearray()
    for t in range(base.limit):
        for i in (0, 1):
            offset = (2 * t + i) * v8.REGIMES * v8.WIDTH
            raw = base.data[offset : offset + v8.REGIMES * v8.WIDTH]

            def row(k: int, source: bytes = raw) -> bytes:
                return source[k * v8.WIDTH : (k + 1) * v8.WIDTH]

            for j in range(REGIMES):
                if j < 9:
                    values = row(j)
                else:
                    kind, step = divmod(j - 9, STEPS)
                    middle = row(9 + kind)
                    if (n, points) == (100, 2):
                        high = row(2 + 3 * kind)
                        values = bytes(blend(a, b, step) for a, b in zip(middle, high, strict=True))
                    else:
                        values = middle
                if t >= start:
                    values = values[:cutoff] + bytes(v8.WIDTH - cutoff)
                result.extend(values)
    if max(result) > 96:
        raise ValueError("unsupported forecast")
    digest = hash_record(
        dict(
            version=VERSION,
            source=base.digest,
            algorithm="strict-majority/net-at-margin/half-point-linear",
            schedule=schedule,
            retire=(start, cutoff),
            table=sha256(result).hexdigest(),
        )
    )
    if digest != EXPECTED[n, points]:
        raise ValueError("v2.1 fingerprint mismatch")
    return Policy(base.limit, bytes(result), 0, digest, (n, points), schedule)


REFINED = {
    (100, 2): ((30, 35, 35), (30, 40, 50, 60), 5),
    (100, 3): ((30, 40, 45), (40, 50, 60, 70), 7),
    (200, 2): ((20, 30, 55), (40, 50, 60, 70), 7),
    (200, 3): ((25, 30, 35), (15, 25, 35, 45), 4),
}


REFINED_HASH = {
    (100, 2): "d503741dcd443e45bd7a2941e4ac0b1be2eb2b05c6895fa041b47eb98c3919d2",
    (100, 3): "e68beb365e5929040a6af9d6a83b3a469dc5a01cd66fb192be06f0e982d0987c",
    (200, 2): "1cd04bbf7b7f7c66f31d3e8bb35c61cdbd78c0908fa07859c30884a216b88033",
    (200, 3): "97e72fefdb01d0fe03d7b9192e6ecbfc8189dba0b09c0c0ed9d2106faafb63d9",
}


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Policy:
    base = initial_policy(n, points)
    routine, noisy, trigger = REFINED[n, points]
    digest = hash_record(
        dict(
            initial=base.digest,
            algorithm="unfixed-gains",
            routine=routine,
            noisy=noisy,
            trigger=trigger,
        )
    )
    if digest != REFINED_HASH[n, points]:
        raise ValueError("refined schedule fingerprint mismatch")
    return Policy(base.limit, base.data, trigger, digest, (n, points), routine, noisy)


class State:
    """A single deterministic research path. No public CI rule or record."""

    def __init__(self, n: int, points: int, *, initial: bool = False) -> None:
        self.policy = initial_policy(n, points) if initial else policy(n, points)
        self.tasks, self.points = n, points
        self.round = self.errored_arms = self.losses = self.gains = 0
        self.history = [0] * n
        self.baseline = [0]
        self.flags: tuple[str, ...] = ()
        self.held = False
        self.verdict = Verdict.INCONCLUSIVE
        self._capital = list(sparse.INITIAL[n])
        self.actions = self._plan(None)

    def _plan(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        return self.policy.actions(
            history=self.history,
            points=self.points,
            completed=self.round,
            losses=self.losses,
            gains=self.gains,
            prior=prior,
            distances=(bellman.distance(*self._capital[0]), bellman.distance(*self._capital[1])),
        )

    def wealth_ratios(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return self._capital[0], self._capital[1]

    def wealths(self) -> tuple[Fraction, Fraction]:
        return Fraction(*self._capital[0]), Fraction(*self._capital[1])

    @property
    def crossings(self) -> tuple[bool, bool]:
        p, b = self._capital
        return p[0] >= bellman.TARGET * p[1], b[0] >= bellman.TARGET * b[1]

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        # Only the completed prefix enters a forecast. A signed strict
        # majority resists occasional reversals on persistent tasks.
        t = self.round
        stable = [t if 2 * x > t else -t if -2 * x > t else 0 for x in self.history]
        return v8.forecast(stable, t, self.points, self.actions[side], 1 - 2 * side)

    def step_pairs(self, pairs: Sequence[centered.Pair]) -> Verdict:
        if self.held or self.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("campaign stopped")
        bets = self.forecast(0), self.forecast(1)
        if len(pairs) != self.tasks:
            raise ValueError("expected one pair per task")
        lower: list[int] = []
        upper: list[int] = []
        history = self.history.copy()
        missing = success = losses = gains = 0
        for j, (old, new) in enumerate(pairs):
            if any(x is not None and (type(x) is not int or x not in (0, 1)) for x in (old, new)):
                raise ValueError("expected binary labels or None")
            lower.append((new or 0) - (old if old is not None else 1))
            upper.append((new if new is not None else 1) - (old or 0))
            success += old == 1
            missing += int(old is None) + int(new is None)
            if old is not None and new is not None:
                history[j] += new - old
                losses += old > new
                gains += old < new
        for i, (vec, scale, stake) in enumerate(bets):
            a, b = self._capital[i]
            x, y = centered.factor(
                vec, scale, self.points, stake, 1 - 2 * i, lower if i == 0 else upper
            )
            self._capital[i] = a * x, b * y
        self.round += 1
        t = self.round
        self.history = history
        self.errored_arms += missing
        self.losses += losses
        self.gains += gains
        self.baseline.append(self.baseline[-1] + success)
        if missing * ERROR_DENOMINATOR > 2 * self.tasks and ERROR_FLAG not in self.flags:
            self.flags += (ERROR_FLAG,)
        k = t // 2
        if (
            t >= 4
            and BASELINE_FLAG not in self.flags
            and 5 * abs(t * self.baseline[k] - k * self.baseline[t]) >= self.tasks * k * (t - k)
        ):
            self.flags += (BASELINE_FLAG,)
        passed, blocked = self.crossings
        if passed and blocked:
            self.held = True
        elif blocked:
            self.verdict = Verdict.BLOCK
        elif self.errored_arms * ERROR_DENOMINATOR > 2 * self.tasks * t:
            self.verdict = Verdict.ERROR
        elif passed:
            if self.flags:
                self.held = True
            else:
                self.verdict = Verdict.PASS
        else:
            self.actions = self._plan(self.actions)
            self.held = self.actions == (0, 0)
        return self.verdict


def state(n: int, points: int) -> State:
    return State(n, points)
