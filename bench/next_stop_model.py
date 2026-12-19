"""Predictable projected products for the stable-baseline experiment.

The candidate is for offline research only. Every sign, stake and retirement is
a deterministic function of completed rounds. The original directional capital
and terminal monitors remain in force. Forecast projection is exact and
maintains a factor floor of one half.
"""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from typing import NamedTuple

from arci import bellman, centered, sparse
from arci import centered_v2 as v8
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import v21
from bench.night_stop_model import (
    HORIZON,
    LOOKS,
    WIDTH,
    Profile,
    Tree,
    features,
    filled,
    keep,
    table,
    tuple_distance,
)

LABEL = "next-stop/1"
# Categorical amplitudes, in twelfths of a paired difference.
AMP = (0, 4, 6, 8, 9, 12)
L = 12


class StakeSpec(NamedTuple):
    """Frozen grid parameters for the two forecasts and the stake tables.

    Mix values are the percentage assigned to the later stake table. Scale
    values apply after mixing. A zero opening stake selects the original
    value. A zero intermittent amplitude estimates the rate from the prefix.
    The first-round recurrence threshold is min_level. The cap parameter
    scales the earlier table's clipping point before exact projection.
    The p and b suffixes refer to the PASS and BLOCK directions.
    """

    selector: int = 1
    min_level: int = 1
    passing: int = 0
    blocking: int = 0
    strict: int = 0
    sporadic: int = 0
    cap: int = 100
    first_p: int = 0
    first_b: int = 0
    second_p: int = 100
    second_b: int = 100
    usual_p: int = 100
    usual_b: int = 100
    shifted_p: int = 100
    shifted_b: int = 100
    flex_p: int = 100
    flex_b: int = 100
    sustained: int = 4
    amplitude: int = 0


class Controller(NamedTuple):
    tasks: int
    points: int
    profile: StakeSpec
    trees: tuple[Tree, ...]
    variant: int
    allowance: tuple[int, int]
    digest: str


def create(
    n: int,
    m: int,
    p: StakeSpec,
    trees: tuple[Tree, ...],
    variant: int,
    allowance: tuple[int, int] = (0, 0),
) -> Controller:
    if len(allowance) != 2 or any(type(k) is not int or not 0 <= k <= 120 for k in allowance):
        raise ValueError("invalid distance allowance")
    if n not in (100, 200) or m not in (2, 3):
        raise ValueError("unsupported design")
    if (
        any(type(z) is not int for z in p)
        or p.selector not in range(7)
        or not 1 <= p.min_level <= 4
    ):
        raise ValueError("invalid support configuration")
    if (
        any(not 0 <= k <= 100 for k in (p.passing, p.blocking, p.strict, p.sporadic))
        or any(not 0 <= k <= 32 for k in (p.first_p, p.first_b))
        or min(p[9:17]) < 1
        or p.cap < 100
        or not 0 < p.sustained < len(AMP)
        or not 0 <= p.amplitude < len(AMP)
    ):
        raise ValueError("invalid pricing configuration")
    if len(trees) != len(LOOKS) or variant not in range(12):
        raise ValueError("invalid continuation configuration")
    for tree in trees:
        if not tree:
            raise ValueError("empty continuation tree")
        for j, q in enumerate(tree):
            if not 0 <= q.feature < 22 or any(
                child not in (-1, -2) and not j < child < len(tree) for child in (q.left, q.right)
            ):
                raise ValueError("invalid continuation tree")
    digest = hash_record(
        dict(
            label=LABEL,
            n=n,
            m=m,
            params=p._asdict(),
            trees=trees,
            variant=variant,
            allowance=allowance,
            start=sparse.INITIAL[n],
            threshold=bellman.TARGET,
            looks=LOOKS,
            amplitudes=AMP,
            horizon=HORIZON,
            tables=[sha256(raw).hexdigest() for raw in source(n, m)],
        )
    )
    return Controller(n, m, p, trees, variant, allowance, digest)


# These four profiles only construct the later of the two stake tables.
# Neither a prior stopping controller nor a prior forecast is used.
BASE = {
    (100, 2): Profile(numerator=2, denominator=3, start_pass=18, persistent_block=110),
    (100, 3): Profile(amplitude=1, start_pass=12, start_block=16, persistent_pass=110),
    (200, 2): Profile(
        amplitude=1,
        interpolate=2,
        passing=90,
        blocking=90,
        start_pass=10,
        start_block=12,
        persistent_block=80,
    ),
    (200, 3): Profile(),
}


class Signal(NamedTuple):
    """Modes are no shift, persistent loss, stable exchange and intermittent exchange."""

    scores: tuple[int, ...]
    mode: int
    amplitude: int
    pos: int
    neg: int
    mass: int
    gains: int


def detect(n: int, m: int, t: int, a: Sequence[int], b: Sequence[int], p: StakeSpec) -> Signal:
    """Identify tasks that repeatedly move away from a stable baseline.

    With enough recurrent gains and losses, permit occasional reversals.
    Otherwise only identical signs on every completed round qualify. A
    one-round signal uses the lower 1/3 amplitude.
    """
    threshold = n * m // 100
    delta = [y - x for x, y in zip(a, b, strict=True)]
    cp, cn = delta.count(t), delta.count(-t)
    eligible = [d if x == 0 or x == t else 0 for x, d in zip(a, delta, strict=True)]
    mode = 0
    amplitude = 0
    positive = cp
    negative = cn
    if t == 0:
        return Signal((0,) * n, 0, 0, 0, 0, 0, 0)
    if t == 1:
        if cp + cn >= 2 * threshold:
            mode = 1 if cn - cp >= threshold else 2
            level = (
                1
                + int(min(cp, cn) >= threshold and cp + cn >= 4 * threshold)
                + int(min(cp, cn) >= 2 * threshold and cp + cn >= 5 * threshold)
            )
            amplitude = int(level >= p.min_level)
        selected = delta
    else:
        q = sum(x > 0 for x in eligible)
        w = sum(x < 0 for x in eligible)
        recurring = sum(x >= 2 for x in eligible)
        strict = cp + cn >= 2 * threshold
        likely = 2 * min(q, w) >= 3 * threshold and (
            2 * recurring >= threshold or (q >= 2 * threshold and t <= 2)
        )
        if p.selector in (5, 6):
            likely = (
                min(q, w) >= threshold
                and q + w >= 3 * threshold
                and (2 * recurring >= threshold or t <= 2)
            )
        stable = strict and (cn - cp >= threshold or 2 * min(cp, cn) >= 3 * threshold)
        if p.selector != 0 and likely and not stable:
            mode = 3
            k = max(
                1 if p.selector in (2, 4, 6) else 2,
                (t + 2) // 3 if p.selector in (3, 4) else (t + 4) // 5,
            )
            selected = [1 if x >= k else -1 if x <= -k else 0 for x in eligible]
            positive, negative = selected.count(1), selected.count(-1)
            ratio = L * sum(max(x, 0) for x in eligible) // max(t * q, 1)
            amplitude = p.amplitude or 2 + sum(ratio >= cut for cut in (7, 9, 11))
        else:
            if strict:
                mode = 1 if cn - cp >= threshold else 2
                amplitude = p.sustained
            selected = [1 if x == t else -1 if x == -t else 0 for x in delta]
    mass = sum(abs(x) for x, s in zip(delta, selected, strict=True) if s)
    gains = sum(x for x, s in zip(delta, selected, strict=True) if s > 0)
    return Signal(
        tuple(x * AMP[amplitude] for x in selected),
        mode,
        amplitude,
        positive,
        negative,
        mass,
        gains,
    )


@lru_cache(maxsize=4)
def source(n: int, m: int) -> tuple[bytes, bytes]:
    """Fill prior retirements so only the new continuation rule can stop."""
    v = sparse.tables(n, m)
    a = bytearray()
    for t in range(20):
        for grid in (v.rare_pass, v.passing, v.rare_block, v.blocking):
            a.extend(filled(bytes(grid[20 - t])))
    b = table(n, m, BASE[n, m])
    return bytes(a), bytes((x - 1) % 32 + 1 for x in b.data)


def stake(
    n: int,
    m: int,
    t: int,
    p: StakeSpec,
    signal: Signal,
    loss: int,
    gain: int,
    distance: int,
    side: int,
) -> int:
    """Blend the two grids, then cap stake and project shifts separately."""
    bank, other = source(n, m)
    mode = signal.mode
    amp = AMP[signal.amplitude]
    gross = loss + gain
    adjusted = 2 * gain
    if t >= 2 and mode:
        gross -= (signal.mass * amp + 6) // 12 if mode == 3 else signal.mass
        adjusted -= 2 * ((signal.gains * amp + 6) // 12 if mode == 3 else signal.gains)
    raw = adjusted if side else gross
    high = int(100 * raw >= 2 * n * t)
    first = bank[((2 * t + side) * 2 + high) * WIDTH + distance]
    if not t:
        return (p.first_b if side else p.first_p) or first
    if t >= 2 and mode:
        raw = gross
    group = min(mode, 2)
    band = 200 * raw // (n * t)
    bucket = (
        9 + 4 * group + band - 7
        if t >= 2 and 7 <= band < 11
        else 3 * group + int(400 * raw >= 5 * n * t) + int(band >= 7)
    )
    second = other[((2 * t + side) * v21.REGIMES + bucket) * WIDTH + distance]
    blend = p.blocking if side else p.passing
    if t == 1:
        scale = p.second_b if side else p.second_p
    elif mode == 3:
        blend = p.sporadic
        scale = p.flex_b if side else p.flex_p
    elif mode:
        blend = p.strict
        scale = p.shifted_b if side else p.shifted_p
    else:
        scale = p.usual_b if side else p.usual_p
    if t >= 18:
        scale = 100
    action = ((first * (100 - blend) + second * blend) * scale + 5000) // 10000
    pos, neg = (signal.neg, signal.pos) if side else (signal.pos, signal.neg)
    upper = (n * int(pos > 0) + neg - pos) * amp
    top = (100 + (m if side else -m)) * L * n
    cap = 32 * top // (top + 100 * upper)
    return max(1, min(action, 32, cap * p.cap // 100))


class State:
    """Exact campaign. No arm of the current round is read before the bets."""

    def __init__(self, policy: Controller) -> None:
        self.policy = policy
        self.tasks = n = policy.tasks
        self.points = policy.points
        self.spec = policy.profile
        self.variant = policy.variant
        self.trees = policy.trees
        self._old = [0] * n
        self._new = [0] * n
        self._joint = [0] * n
        self.history = [0] * n
        self._capital = list(sparse.INITIAL[n])
        self.baseline = [0]
        self.losses = self.gains = self.errored_arms = self.round = 0
        self.flags: tuple[str, ...] = ()
        self.held = False
        self.verdict = Verdict.INCONCLUSIVE
        self.advance()

    def wealth_ratios(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return self._capital[0], self._capital[1]

    def wealths(self) -> tuple[Fraction, Fraction]:
        return Fraction(*self._capital[0]), Fraction(*self._capital[1])

    @property
    def crossings(self) -> tuple[bool, bool]:
        a, b = self._capital
        return a[0] >= bellman.TARGET * a[1], b[0] >= bellman.TARGET * b[1]

    def stat(self) -> tuple[int, ...]:
        """Quantize a completed prefix for continuation.

        The old feature vector supplies distances, direction and residual
        variation. Modes occupy the two old persistence columns at the same
        split point. Variants replace the growth columns by one-sided counts
        or joint-pass moments, and can substitute estimates of baseline
        variation for the paired-volatility column.
        """
        t = self.round
        if t < LOOKS[0]:
            raise ValueError("too few completed rounds for a continuation look")
        left, right = self._old, self._new
        old = sum(x * (t - x) for x in left)
        new = sum(x * (t - x) for x in right)
        lost = left.count(t) - right.count(t)
        won = left.count(0) - right.count(0)
        low = t - max(1, t // 5)
        rare = sum(
            (x == t and y >= low) - (y == t and x >= low) for x, y in zip(left, right, strict=True)
        )
        q = self.signal
        x = list(
            features(
                self.tasks,
                self.points,
                t,
                *tuple_distance(self.wealth_ratios()),
                self.losses,
                self.gains,
                q.pos,
                q.neg,
                self.history.count(t),
                self.history.count(-t),
                q.mass,
                sum(z * z for z in self.history),
                old + new,
                new - old,
                lost + won,
                lost - won,
                rare,
            )
        )
        # Give a promising diffuse effect more time when the candidate's
        # variance growth and losses on usually successful tasks agree.
        # This adjusts a stopping threshold only. Wealth is unchanged.
        if any(self.policy.allowance) and q.mode == 0 and x[16] > 48:
            m = self.points
            z = sum((a - b) * r * (r - 1) for a, b, r in zip(left, right, self._joint, strict=True))
            signal = 1000 * z // (self.tasks * t * (t - 1) * (t - 2)) + x[18]
            delta = 0
            if x[3] >= 0:
                delta = self.policy.allowance[1] * min(
                    100, max(0, (signal - 18 * m) * 100 // (10 * m))
                )
            elif x[3] < -12 and x[15] - x[18] <= 55:
                delta = self.policy.allowance[0] * min(
                    100, max(0, (9 * m - signal) * 100 // (8 * m))
                )
            x[2] = max(0, x[2] - delta // 100)
        if self.variant:
            x[9] = int(q.mode > 0) * 10 * self.points
            x[13] = int(q.mode != 3) * 10 * self.points
        if self.variant == 2:
            shifted = sum(
                a - b
                for a, b in zip(left, right, strict=True)
                if (a == t or b == t) and abs(a - b) <= max(1, t // 2)
            )
            thin = sum(
                (a == t and 0 < b < t) - (b == t and 0 < a < t)
                for a, b in zip(left, right, strict=True)
            )
            x[18] = 1000 * shifted // (self.tasks * t)
            x[19] = 1000 * thin // (self.tasks * t)
        if self.variant >= 3:
            # If both arms often pass, a rare loss can signal a diffuse
            # change. Count ordered tuples of one discordance and k
            # distinct common passes, for k=1,2,3. With i.i.d. paired
            # rounds these estimate loss times the kth power of the
            # common-pass probability. This model motivates stopping
            # features only. Validity requires no such moment estimates.
            z1 = sum((a - b) * j for a, b, j in zip(left, right, self._joint, strict=True))
            z2 = sum(
                (a - b) * j * (j - 1) for a, b, j in zip(left, right, self._joint, strict=True)
            )
            z3 = sum(
                (a - b) * j * (j - 1) * (j - 2)
                for a, b, j in zip(left, right, self._joint, strict=True)
            )
            x[18] = 1000 * z2 // (self.tasks * t * (t - 1) * (t - 2))
            x[19] = 1000 * z1 // (self.tasks * t * (t - 1))
            x[21] = 1000 * z3 // (self.tasks * t * (t - 1) * (t - 2) * (t - 3)) if t > 3 else x[18]
        if self.variant in (4, 5):
            x[17] = max(0, x[17] - max(x[18], 0))
        if self.variant >= 6:
            baseline = x[15] - 1000 * (new - old) // (self.tasks * t * (t - 1))
            stable = sum(0 < a < t for a in left) * 500 // self.tasks
            if self.variant == 6:
                x[17] = baseline
            elif self.variant == 7:
                x[17] = stable
            elif self.variant == 8:
                x[17] = (baseline + stable) // 2
            elif self.variant == 9:
                x[17] = (baseline + x[17]) // 2
            elif self.variant == 10:
                x[17] = (
                    sum(0 < a + b < 2 * t for a, b in zip(left, right, strict=True))
                    * 500
                    // self.tasks
                )
            elif self.variant == 11:
                x[17] = (2 * baseline + stable + x[17]) // 4
        if self.variant == 4:
            x[3] = 2 * x[3] + (x[18] - self.points * 10) * 32 // (self.points * 10)
        if self.variant == 5 and q.mode == 1:
            x[3] = 1
        return tuple(x)

    def advance(self) -> None:
        self.signal = detect(self.tasks, self.points, self.round, self._old, self._new, self.spec)
        if self.round >= HORIZON or (
            self.round in LOOKS and not keep(self.trees[LOOKS.index(self.round)], self.stat())
        ):
            self.held = True
            self.actions = (0, 0)
            return
        d = tuple_distance(self.wealth_ratios())
        self.actions = tuple(
            stake(
                self.tasks,
                self.points,
                self.round,
                self.spec,
                self.signal,
                self.losses,
                self.gains,
                x,
                i,
            )
            for i, x in enumerate(d)
        )

    def forecast(self, side: int) -> tuple[list[int], int, int]:
        if self.held or self.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("campaign stopped")
        if side not in (0, 1):
            raise ValueError("invalid side")
        a = self.actions[side]
        scores, scale = v8.project(self.signal.scores, L, self.points, a, 1 - 2 * side)
        return scores, scale, a

    def step_pairs(self, pairs: Sequence[centered.Pair]) -> Verdict:
        if self.held or self.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("campaign stopped")
        bets = self.forecast(0), self.forecast(1)
        data = [(a, b) for a, b in pairs]
        if len(data) != self.tasks:
            raise ValueError("expected one pair per task")
        if any(
            x is not None and (type(x) is not int or x not in (0, 1)) for row in data for x in row
        ):
            raise ValueError("expected binary labels or None")
        lower = [(b or 0) - (a if a is not None else 1) for a, b in data]
        upper = [(b if b is not None else 1) - (a or 0) for a, b in data]
        for side, (scores, den, a) in enumerate(bets):
            num, scale = centered.factor(
                scores, den, self.points, a, 1 - 2 * side, lower if not side else upper
            )
            x, y = self._capital[side]
            self._capital[side] = (x * num, y * scale)
        missing = success = 0
        for j, (a, b) in enumerate(data):
            self._old[j] += a == 1
            self._new[j] += b == 1
            self._joint[j] += a == b == 1
            success += a == 1
            missing += (a is None) + (b is None)
            if a is not None and b is not None:
                self.history[j] += b - a
                self.losses += a > b
                self.gains += b > a
        self.errored_arms += missing
        self.baseline.append(self.baseline[-1] + success)
        self.round += 1
        t = self.round
        if missing * v21.ERROR_DENOMINATOR > 2 * self.tasks and v21.ERROR_FLAG not in self.flags:
            self.flags += (v21.ERROR_FLAG,)
        k = t // 2
        if (
            t >= 4
            and v21.BASELINE_FLAG not in self.flags
            and 5 * abs(t * self.baseline[k] - k * self.baseline[t]) >= self.tasks * k * (t - k)
        ):
            self.flags += (v21.BASELINE_FLAG,)
        passed, blocked = self.crossings
        if passed and blocked:
            self.held = True
        elif blocked:
            self.verdict = Verdict.BLOCK
        elif self.errored_arms * v21.ERROR_DENOMINATOR > 2 * self.tasks * t:
            self.verdict = Verdict.ERROR
        elif passed:
            if self.flags:
                self.held = True
            else:
                self.verdict = Verdict.PASS
        else:
            self.advance()
        return self.verdict
