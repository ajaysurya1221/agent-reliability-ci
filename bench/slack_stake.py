"""Digital hedge approximation with conservative early spending and exact products."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from math import isqrt
from pathlib import Path
from typing import Any

from arci import bellman, centered, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import night_stake as base
from bench import v21
from bench.centered_worlds import Result
from bench.next_predict import UNIT, extra, project
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

VERSION = "small-effect-hedge/1"
SLACK_INPUTS = (
    "bench/slack_stake_lock.json",
    "bench/slack_stake_paths.py",
)
LOCK = Path(__file__).with_name("slack_stake_lock.json")
EXPECTED = "bc13858c14ca0087faca2a052cc530fe768a1710e0488d7e7c98a739f4a17109"


@dataclass(frozen=True)
class Config:
    first: int = 6
    plus: int = 3
    second: int = 12
    plain: int = 14
    trigger: int = 3
    warm: int = 72
    adjust: int = 6
    prior: int = 50
    shrink: int = 2
    pool: int = 0
    mix: int = 0
    tail: int = 50
    boost: int = 118
    block: int = 12
    slope: int = 0
    cap: int = 48
    guarded: int = 30
    floor: int = 3

    def __post_init__(self) -> None:
        if any(type(v) is not int for v in asdict(self).values()):
            raise ValueError("integer stakes required")
        if not 1 <= self.floor <= 32 or not all(
            1 <= x <= 64 - self.floor
            for x in (
                self.first,
                self.first + self.plus,
                self.plain,
                self.plain + self.plus,
                self.second,
                self.cap,
                self.guarded,
            )
        ):
            raise ValueError("unsafe support")
        if (
            not 0 <= self.pool <= 100
            or not 0 <= self.mix <= 100
            or self.tail < 1
            or self.shrink < 0
            or not 0 <= self.warm <= 100
            or not 1 <= self.trigger <= 8
            or self.adjust < 0
        ):
            raise ValueError("invalid hedge parameters")


def stake(
    c: Config,
    n: int,
    m: int,
    t: int,
    side: int,
    distance: int,
    raw: int,
    control: int,
    amp: int,
    count: int,
) -> int:
    if t == 0:
        return c.first + c.plus * side
    if t == 1:
        return c.second if count >= c.trigger * (n * m // 100) else c.plain + c.plus * side
    prior = c.prior + 10 * m * side
    var = max(10, ((t - 1) * raw + c.shrink * prior) // (t - 1 + c.shrink))
    var = max(10, (var * (100 - c.pool) + c.pool * (control + 5 * m + 10 * m * side)) // 100)
    # Approximate the inverse Mills ratio of the remaining capital fraction.
    # The distance and conditional variance estimates affect only the next bet.
    hedge = isqrt(177446 * distance * distance // ((distance + c.tail) * n * var * (20 - t)))
    growth = 640 * m // var
    boost = c.boost + (c.block if side else 0) + c.slope * (10 - t)
    a = ((hedge * (100 - c.mix) + growth * c.mix) * boost + 5000) // 10000
    return min(c.guarded if amp > 50 else c.cap, max(a, 1))


@dataclass(frozen=True, kw_only=True)
class Policy(v21.Policy):
    config: Config
    cuts: tuple[tuple[int, ...], ...]


def from_profile(n: int, m: int, profile: dict[str, Any]) -> Policy:
    if type(n) is not int or type(m) is not int or (n, m) not in v21.BANDS:
        raise ValueError("unsupported design")
    c = Config(**profile["config"])
    cuts = tuple(tuple(row) for row in profile["cut"])
    if len(cuts) != len(base.LOOKS) or any(
        len(row) != 60 or any(type(x) is not int or abs(x) > 96 for x in row) for row in cuts
    ):
        raise ValueError("invalid integer continuation scores")
    ident = hash_record(
        dict(
            version=VERSION,
            design=(n, m),
            config=asdict(c),
            cuts=cuts,
            initial=sparse.INITIAL[n],
            threshold=bellman.TARGET,
            looks=base.LOOKS,
            horizon=base.HORIZON,
        )
    )
    return Policy(20, b"", 0, ident, (n, m), (), (), config=c, cuts=cuts)


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) not in v21.BANDS:
        raise ValueError("unsupported design")
    doc = read(LOCK)
    if sha256(dump(doc)).hexdigest() != EXPECTED or doc["eligible_for_ci"] is not False:
        raise ValueError("unrecognized calibration")
    profile = doc["profiles"][f"{n}:{points}"]
    strategy = from_profile(n, points, profile)
    if doc["version"] != VERSION or profile["digest"] != strategy.digest:
        raise ValueError("inconsistent policy digest")
    return strategy


class State(v21.State):
    """Freeze both projected bets at the previous look, before collecting either arm."""

    def __init__(self, selected: Policy) -> None:
        self.strategy = self.rule = selected
        self.control = [0] * selected.design[0]
        self.offsets: list[int] = []
        self.row: tuple[int, ...] = ()
        super().__init__(*selected.design)
        self.policy = selected

    def step_pairs(self, pairs: Sequence[centered.Pair]) -> Verdict:
        # Only _plan uses the updated control. Both shifts and both bets
        # for this observation have already been cached at the prior look.
        before = self.control
        if len(pairs) == self.tasks:
            self.control = [v + int(a == 1) for v, (a, _) in zip(before, pairs, strict=True)]
        try:
            return super().step_pairs(pairs)
        except (ValueError, TypeError):
            self.control = before
            raise

    def _plan(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        n, m, t = self.tasks, self.points, self.round
        if t >= 20:
            return 0, 0
        c = self.strategy.config
        d0, d1 = (bellman.distance(*v) for v in self.wealth_ratios())
        h = n * m // 100
        x = self.control
        y = [a + b for a, b in zip(x, self.history, strict=True)]
        pairs = list(zip(x, y, strict=True))
        cutoff = (t + 1) // 2 if t > 2 else t
        marks = (
            [int(a == 0 and b >= cutoff) - int(a == t and b <= t - cutoff) for a, b in pairs]
            if t
            else [0] * n
        )
        pos, neg = marks.count(1), marks.count(-1)
        count = pos + neg
        high = sum(a == 0 and b == t for a, b in pairs)
        low = sum(a == t and b == 0 for a, b in pairs)
        certain = high + low
        total = t * (self.losses + self.gains) - sum(z * z for z in self.history)
        repeat = (t - 1) * (self.losses + self.gains) - total
        if t < 2:
            amp = c.warm if count >= c.trigger * h else 0
        elif count >= h and 2 * repeat >= t * (t - 1) * h:
            mass = sum(z * v for z, v in zip(marks, self.history, strict=True))
            amp = min(100, 100 * mass // (t * count) + (c.adjust if certain >= h else -8))
        else:
            amp = 0
        self.offsets = [v * amp * (UNIT // 100) for v in marks]
        tau = n * max(1, t * (t - 1))
        raw = (1000 * total + tau // 2) // tau
        variation = sum(a * (t - a) for a in x)
        control = (2000 * variation + tau // 2) // tau
        if t in base.LOOKS:
            other = sum(a * (t - a) for a in y)
            row = base.features(
                n, m, t, self.losses, self.gains, raw, pos, neg, d0, d1, variation, other
            )
            lead = int(d1 < d0)
            row += extra(t, n, m, repeat, other - variation, row[5], lead)
            z = t * n * m
            fixed = min(8, 100 * certain // (n * m))
            down = min(32, max(-16, 400 * (x.count(t) - y.count(t) - low + high) // z))
            up = min(32, max(-16, 400 * (x.count(0) - y.count(0) + low - high) // z))
            net = max(-24, min(24, 4 * (100 * (self.losses - self.gains) - z) // z))
            slack = d1 - d0
            closer = min(d0, d1)
            both = max(0, closer - 150) // 5
            var = row[3] + 12
            shift = int(row[24] >= 12)
            unstable = sum(0 < a < t and 0 < b < t for a, b in pairs)
            lost = sum(a == t and b == t - 1 for a, b in pairs)
            gained = sum(a == t - 1 and b == t for a, b in pairs)
            rare = min(32, 600 * lost // z)
            contrast = max(-16, min(32, 600 * (lost - gained) // z))
            # New failures on otherwise stable tasks differ from noisy
            # columns where both arms change. Use only already completed pairs.
            signed = sum(a == t and b * 2 >= t and b < t for a, b in pairs)
            signed -= sum(b == t and a * 2 >= t and a < t for a, b in pairs)
            sparse_change = min(32, max(-16, 600 * signed // z))
            row += (
                fixed * 4,
                down,
                up,
                abs(up),
                abs(down),
                min(32, 400 * unstable // z),
                net,
                abs(net),
                max(-net, 0),
                min(24, abs(slack) // 8),
                both,
                (closer - 160) * lead // 4,
                max(0, 12 - var) * max(0, 4 - abs(net)) // 2,
                (var - 12) * max(0, 4 - abs(net)) // 2,
                min(32, 100 * sum(map(abs, self.history)) // z),
                (var - 12) * shift,
                net * shift,
                max(0, 24 - abs(slack) // 4),
                max(-24, min(24, d0 // 5 - 32)),
                max(-24, min(24, d1 // 5 - 32)),
                rare,
                contrast,
                abs(contrast),
                contrast * lead,
                max(0, 8 - rare),
                int(lost == 0) * 16,
                sparse_change,
                abs(sparse_change),
                abs(sparse_change - 8),
                max(0, 12 - abs(sparse_change)) * int(fixed < 2),
            )
            self.row = row
            if (
                sum(
                    a * b for a, b in zip(row, self.strategy.cuts[base.LOOKS.index(t)], strict=True)
                )
                < 0
            ):
                return 0, 0
        return stake(c, n, m, t, 0, d0, raw, control, amp, count), stake(
            c, n, m, t, 1, d1, raw, control, amp, count
        )

    def forecast(self, side: int) -> tuple[Sequence[int], int, int]:
        if side not in (0, 1):
            raise ValueError("invalid side")
        a = self.actions[side]
        if not a or self.held or self.verdict != Verdict.INCONCLUSIVE:
            return [0] * self.tasks, 1, 0
        shifts, den = project(
            self.offsets, self.points, 1 - 2 * side, a, self.strategy.config.floor
        )
        return shifts, den, a


def state(n: int, points: int) -> State:
    return State(policy(n, points))


def score_with(
    d: Design, old: Any, new: Any, selected: Policy, checks: int = 1
) -> tuple[Result, int]:
    from bench import slack_stake_paths as fast

    np = import_module("numpy")
    if selected.design != (d.tasks, d.points) or type(checks) is not int or checks < 0:
        raise ValueError("invalid policy or audit size")
    data = fast.encode(d, old, new)
    verdict, times, idx, edge = fast.roll(d.tasks, d.points, data, selected.config)
    features = fast.features(d.tasks, d.points, data, idx)
    cuts = np.asarray(selected.cuts, np.int32)[:, None, :] @ features
    stop = np.where(cuts[:, 0] < 0, np.asarray(base.LOOKS)[:, None], 20).min(0)
    verdict[stop < times] = 0
    launches = 1 + 2 * np.minimum(times, stop)
    audit = edge.copy()
    audit[np.linspace(0, len(old) - 1, min(len(old), checks), dtype=int)] = True
    for i in np.flatnonzero(audit):
        st = State(selected)
        for a, b in zip(old[i], new[i], strict=True):
            st.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
            if st.verdict != Verdict.INCONCLUSIVE or any(st.crossings):
                break
            if (
                not edge[i]
                and st.round in base.LOOKS
                and st.row != tuple(features[base.LOOKS.index(st.round), :, i])
            ):
                raise ArithmeticError("continuation feature mismatch")
            if st.held:
                break
        exact = (
            {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[st.verdict],
            1 + 2 * st.round,
        )
        if not edge[i] and exact != (verdict[i], launches[i]):
            raise ArithmeticError("scalar parity failure")
        verdict[i], launches[i] = exact
    return Result(verdict, launches), int(audit.sum())


def score(d: Design, old: Any, new: Any, checks: int = 1) -> tuple[Result, int]:
    return score_with(d, old, new, policy(d.tasks, d.points), checks)
