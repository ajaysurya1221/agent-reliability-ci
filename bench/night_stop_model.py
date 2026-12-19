"""Predictable action schedules and integer-valued continuation features.

Only prior rounds enter a feature. Every surviving action still uses the
original projected, zero-sum, single-stake product with factor floor 1/2.
The learned controller can only decline further bets.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from typing import Any, NamedTuple

from arci import bellman, centered, sparse
from arci import centered_v2 as v8
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import v21

HORIZON = 20
BINS = bellman.BINS
WIDTH = BINS + 1
# Stages start only after the corresponding number of *completed* rounds.
LOOKS = (3, 5, 7, 9, 12, 16)
LABEL = "night-stop/1"


class Profile(NamedTuple):
    # Select a repeated sign if |past net count| / t exceeds num/den.
    numerator: int = 1
    denominator: int = 2
    # Use the v8 forecast class unless explicitly using a common amplitude.
    amplitude: int = 0
    # Preserve, recompute or substitute the high-noise continuation rows.
    interpolate: int = 1
    # Multipliers in percent for t>=2 stakes except last two looks.
    passing: int = 100
    blocking: int = 100
    # Optional changes to warm-up stakes and later persistence bets.
    start_pass: int = 0
    start_block: int = 0
    persistent_pass: int = 100
    persistent_block: int = 100
    # In t=1 and later buckets distinguish recurrence by margin units.
    threshold: int = 200


def matched(profile: Profile, x: int, t: int) -> bool:
    return profile.denominator * abs(x) > profile.numerator * t


def regime(
    profile: Profile,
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
    if t == 0:
        return 2
    active = 10000 * (positive + negative) >= profile.threshold * points * n
    group = 0 if not active else 1 if 100 * (negative - positive) >= points * n else 2
    noise = 2 * gains if side else losses + gains
    if t >= 2 and active:
        noise = losses + gains - mass
    if t >= 2 and 7 * n * t <= 200 * noise < 11 * n * t:
        return 9 + group * v21.STEPS + 200 * noise // (n * t) - 7
    return 3 * group + int(400 * noise >= 5 * n * t) + int(200 * noise >= 7 * n * t)


class ActionPlan(NamedTuple):
    profile: Profile
    data: bytes
    fingerprint: str


def filled(raw: bytes) -> bytes:
    """Replace historical retirement with the nearest active distance."""
    last = next((v for v in raw if v), 32)
    result = bytearray(raw)
    for d, value in enumerate(raw):
        if value:
            last = value
        else:
            result[d] = last
    return bytes(result)


@lru_cache(maxsize=16)
def table(n: int, m: int, profile: Profile) -> ActionPlan:
    base = v8.tables(n, m)
    if (
        profile.numerator < 0
        or profile.numerator >= profile.denominator
        or profile.amplitude not in (0, 1, 2)
        or profile.interpolate not in (0, 1, 2)
        or min(profile.start_pass, profile.start_block) < 0
        or max(profile.start_pass, profile.start_block) > 32
    ):
        raise ValueError("unsupported action specification")
    raw = bytearray()
    for t in range(HORIZON):
        # For designs with a 19-look source, duplicate its third look.
        prior = t if t < 3 else t + base.limit - HORIZON
        for side in (0, 1):
            pos = ((2 * prior + side) * v8.REGIMES) * WIDTH
            rows = [
                filled(base.data[pos + j * WIDTH : pos + (j + 1) * WIDTH])
                for j in range(v8.REGIMES)
            ]
            for j in range(v21.REGIMES):
                if j < 9:
                    source = rows[j]
                    group = j // 3
                else:
                    group, step = divmod(j - 9, v21.STEPS)
                    mid, high = rows[9 + group], rows[2 + 3 * group]
                    if profile.interpolate == 1:
                        source = bytes(
                            v21.blend(a, b, step) for a, b in zip(mid, high, strict=True)
                        )
                    else:
                        source = mid if not profile.interpolate else high
                start = profile.start_block if side else profile.start_pass
                if t == 0 and start:
                    source = bytes([start]) * WIDTH
                if t >= 2:
                    scale = profile.blocking if side else profile.passing
                    if group:
                        scale = profile.persistent_block if side else profile.persistent_pass
                    if t >= HORIZON - 2:
                        scale = 100
                    if scale != 100 or (group and profile.amplitude):
                        out = bytearray()
                        for value in source:
                            kind, index = divmod(value - 1, 32)
                            if group and profile.amplitude:
                                kind = profile.amplitude
                            out.append(
                                kind * 32 + min(32, max(1, ((index + 1) * scale + 50) // 100))
                            )
                        source = bytes(out)
                raw.extend(source)
    if not raw or min(raw) < 1 or max(raw) > 96:
        raise ValueError("invalid forecast")
    fingerprint = hash_record(
        dict(
            version=LABEL,
            source=base.digest,
            profile=profile._asdict(),
            horizon=HORIZON,
            regimes=v21.REGIMES,
            table=sha256(raw).hexdigest(),
            initial=sparse.INITIAL[n],
        )
    )
    return ActionPlan(profile, bytes(raw), fingerprint)


ORIGINAL_FEATURES = (
    "pass_distance",
    "block_distance",
    "nearest",
    "gap",
    "absolute_gap",
    "discord",
    "residual",
    "two_gains",
    "variable_gains",
    "persistent_mass",
    "net_persistent",
    "persistent_gains",
    "persistent_losses",
    "stable_mass",
    "stable_net",
    "volatility",
    "pair_ratio",
    "paired_volatility",
)
SHIFT_FEATURES = (
    *ORIGINAL_FEATURES,
    "variance_growth",
    "support_growth",
    "support_direction",
)
FEATURES = (*SHIFT_FEATURES, "rare_losses")


def features(
    n: int,
    m: int,
    t: int,
    passing: Any,
    blocking: Any,
    loss: Any,
    gain: Any,
    pos: Any,
    neg: Any,
    all_pos: Any,
    all_neg: Any,
    mass: Any,
    squares: Any,
    variation: Any,
    excess: Any,
    unstable: Any,
    directional: Any,
    rare: Any,
) -> tuple[Any, ...]:
    """Quantized features shared by scalar scoring and model development.

    Variation is the sum of unordered within-task discordances of the baseline
    and candidate labels. For paired differences the analogous count is
    t*(loss+gain) minus the sum of squared task histories. Their ratio measures
    how much variation paired sampling removes. Support growth counts tasks
    with both outcomes on the candidate minus those on the baseline. The
    directional feature counts fully passing minus fully failing tasks lost,
    discounting deterministic switches. The raw differences change sign under
    swapping the arms, before the final integer quantization.
    """
    if t < 2:
        raise ValueError("need at least two completed rounds")
    count = n * t
    margin = m * count
    gap = (100 * (loss - gain) - margin) * 32 // margin
    discord = loss + gain
    diff = t * discord - squares
    return (
        passing,
        blocking,
        (passing + blocking - abs(passing - blocking)) // 2,
        gap,
        abs((100 * (loss - gain) - margin) * 32) // margin,
        1000 * discord // count,
        1000 * (discord - mass) // count,
        2000 * gain // count,
        2000 * (gain - t * all_pos) // count,
        1000 * mass // count,
        1000 * (neg - pos) // n,
        1000 * pos // n,
        1000 * neg // n,
        1000 * (all_pos + all_neg) // n,
        1000 * (all_neg - all_pos) // n,
        1000 * variation // (count * (t - 1)),
        100 * diff // (variation + 1),
        1000 * diff // (count * (t - 1)),
        1000 * excess // (count * (t - 1)),
        1000 * unstable // count,
        1000 * (directional - 2 * (all_neg - all_pos)) // count,
        1000 * rare // count,
    )


class Node(NamedTuple):
    feature: int
    threshold: int
    left: int
    right: int


Tree = tuple[Node, ...]


def keep(tree: Tree, row: Sequence[int]) -> bool:
    j = 0
    while j >= 0:
        q = tree[j]
        j = q.left if row[q.feature] <= q.threshold else q.right
    return j == -1


@dataclass(frozen=True, kw_only=True)
class Controller(v21.Policy):
    spec: Profile
    trees: tuple[Tree, ...]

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
        n = len(history)
        if (n, points) != self.design:
            raise ValueError("mismatched design")
        t = completed
        if t >= self.limit:
            return (0, 0)
        if prior is not None and not all(prior):
            raise ValueError("stopped")
        signs = [x for x in history if matched(self.spec, x, t)]
        pos = sum(x > 0 for x in signs)
        neg = len(signs) - pos
        mass = sum(abs(x) for x in signs)

        def choose(i: int) -> int:
            k = regime(self.spec, n, points, i, t, losses, gains, pos, neg, mass)
            return self.data[((2 * t + i) * v21.REGIMES + k) * WIDTH + distances[i]]

        return choose(0), choose(1)


def create(n: int, m: int, spec: Profile, trees: tuple[Tree, ...]) -> Controller:
    plan = table(n, m, spec)
    if len(trees) != len(LOOKS):
        raise ValueError("invalid tree schedule")
    for tree in trees:
        if not tree:
            raise ValueError("empty decision tree")
        for j, node in enumerate(tree):
            if not (0 <= node.feature < len(FEATURES)) or any(
                child not in (-1, -2) and not j < child < len(tree)
                for child in (node.left, node.right)
            ):
                raise ValueError("invalid continuation tree")
    # Preserve the recorded digests for earlier fits without supplementary features.
    last = max(q.feature for tree in trees for q in tree)
    columns = next(x for x in (ORIGINAL_FEATURES, SHIFT_FEATURES, FEATURES) if last < len(x))
    digest = hash_record(dict(plan=plan.fingerprint, features=columns, looks=LOOKS, trees=trees))
    return Controller(HORIZON, plan.data, 0, digest, (n, m), (), (), spec=spec, trees=trees)


class State(v21.State):
    """An exact paired campaign. A continuation decision can only abstain."""

    def __init__(self, controller: Controller) -> None:
        n, m = controller.design
        super().__init__(n, m)
        self.policy = controller
        self.controller = controller
        self._positive = [0] * n
        self._negative = [0] * n
        self.actions = controller.actions(
            history=self.history,
            points=m,
            completed=0,
            losses=0,
            gains=0,
            prior=None,
            distances=tuple_distance(self.wealth_ratios()),
        )

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        t = self.round
        score = [
            (t if x > 0 else -t) if matched(self.controller.spec, x, t) else 0 for x in self.history
        ]
        return v8.forecast(score, t, self.points, self.actions[side], 1 - 2 * side)

    def stat(self) -> tuple[int, ...]:
        t = self.round
        before = sum(x * (t - x) for x in self._negative)
        after = sum(x * (t - x) for x in self._positive)
        lost_passes = self._negative.count(t) - self._positive.count(t)
        lost_fails = self._negative.count(0) - self._positive.count(0)
        # Net excess of occasional candidate losses on otherwise perfect
        # tasks. Balanced, frequent changes contribute less to this statistic.
        low = t - max(1, t // 5)
        rare = sum(
            (x == t and y >= low) - (y == t and x >= low)
            for x, y in zip(self._negative, self._positive, strict=True)
        )
        history = self.history
        signs = [x for x in history if matched(self.controller.spec, x, t)]
        pos = sum(x > 0 for x in signs)
        return features(
            self.tasks,
            self.points,
            t,
            *tuple_distance(self.wealth_ratios()),
            self.losses,
            self.gains,
            pos,
            len(signs) - pos,
            history.count(t),
            history.count(-t),
            sum(abs(x) for x in signs),
            sum(x * x for x in history),
            before + after,
            after - before,
            lost_passes + lost_fails,
            lost_passes - lost_fails,
            rare,
        )

    def step_pairs(self, pairs: Sequence[centered.Pair]) -> Verdict:
        data = tuple(pairs)
        result = super().step_pairs(data)
        for j, (old, new) in enumerate(data):
            self._positive[j] += new == 1
            self._negative[j] += old == 1
        if result == Verdict.INCONCLUSIVE and not self.held and self.round in LOOKS:
            index = LOOKS.index(self.round)
            if not keep(self.controller.trees[index], self.stat()):
                self.actions = (0, 0)
                self.held = True
        return result


def tuple_distance(wealth: tuple[tuple[int, int], tuple[int, int]]) -> tuple[int, int]:
    return bellman.distance(*wealth[0]), bellman.distance(*wealth[1])
