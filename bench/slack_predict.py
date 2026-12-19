"""Causal prediction of stable, intermittent and dispersed changes.

This offline policy conditions its per-task mean and variance estimates on a
completed prefix. The empirical prior is held fixed. The signed adjustment
to the mean is a first-order log-growth correction. It affects efficiency
only. Each direction retains a single stake, an exact zero-sum projection,
and a hard positive floor for either possible extreme of every difference.
The parent state supplies conservative completions, decisions and vetoes.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
from math import isqrt
from pathlib import Path
from typing import Any

from arci import bellman, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench import night_stake as base
from bench import v21
from bench.centered_worlds import Result
from bench.edge_predict import bucket, features, transition
from bench.next_predict import UNIT, extra, project
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

VERSION = "slack-predict/1"
SLACK_INPUTS = (
    "bench/slack_predict_lock.json",
    "bench/slack_predict_paths.py",
    "bench/night_stake_lock.json",
)
EXPECTED = "7a0aeeb3107a63b5c01575dbda78c8687f6998b1a67390af2585f18647a74551"
CLASSES = 5
Table = tuple[tuple[tuple[tuple[int, int], ...], ...], ...]
Bet = tuple[Sequence[int], int, int]


@dataclass(frozen=True)
class Controller:
    warm: int
    quiet: int
    active: int
    boost: int
    early: int = 0
    sticky: int = 0
    strong: int = 0
    block: int = 0
    shrink: int = 1
    prior: int = 50
    hedge: int = 100
    floor: int = 2
    cap: int = 52
    kelly: int = 0
    ceiling: int = 52
    intermittent: int = 0

    def __post_init__(self) -> None:
        if any(type(v) is not int or abs(v) > 300 for v in asdict(self).values()):
            raise ValueError("invalid controller")
        if (
            not 1 <= self.floor <= 32
            or not 2 <= self.cap <= 64 - self.floor
            or not all(1 <= v <= self.cap for v in (self.warm, self.quiet, self.active))
            or self.shrink < 0
            or self.prior < 1
            or not 0 <= self.kelly <= 100
            or not 2 <= self.ceiling <= 64 - self.floor
        ):
            raise ValueError("invalid controller support")


def regime(
    t: int,
    nm: int,
    total: Any,
    effect: Any,
    excess: Any,
    fixed: Any,
    skew: Any,
    minimum: Any = min,
    maximum: Any = max,
) -> Any:
    """Completed squared differences minus discordances estimate persistent mass."""
    if t < 2:
        return minimum(4, maximum(0, (100 * total) // nm - 1))
    scale = nm * t * (t - 1)
    chronic = 200 * fixed >= 3 * nm
    active = 1000 * effect >= 4 * scale
    # 0 little persistence, 1 intermittent, 2 stronger recurrence.
    # 3 many unbalanced steady differences, 4 many balanced steady differences.
    recurring = active * (1 + (3 * effect >= 5 * maximum(0, excess)) * 1)
    return (1 - chronic) * recurring + chronic * (3 + (100 * abs(skew) < nm) * 1)


def stake(
    c: Controller,
    n: int,
    m: int,
    t: int,
    side: int,
    dist: Any,
    raw: Any,
    kind: Any,
    gap: Any,
    minimum: Any = min,
    maximum: Any = max,
    root: Any = isqrt,
) -> Any:
    """Match remaining threshold distance to estimated remaining variation."""
    if t == 0:
        return c.warm + 0 * dist
    if t == 1:
        return c.quiet + (kind >= 3) * (c.active - c.quiet)
    variance = maximum(8, ((t - 1) * raw + c.shrink * c.prior) // (t - 1 + c.shrink))
    urgency = root(133000 * dist // (variance * n * (base.HORIZON - t)))
    scale = c.boost + c.early * (10 - t) + c.block * side + c.sticky * (kind >= 3)
    scale = scale + c.strong * (5 * abs(gap) >= 4 * n * m * t)
    scale = scale + c.intermittent * ((kind == 1) | (kind == 2))
    effective = urgency * (100 - c.kelly) + (640 * m // variance) * c.kelly
    cap = c.cap + (kind > 0) * min(0, c.ceiling - c.cap)
    return minimum(cap, maximum(2, (effective * scale + 5000) // 10000))


@dataclass(frozen=True, kw_only=True)
class Policy(v21.Policy):
    config: Controller
    predictions: Table
    cuts: tuple[tuple[int, ...], ...]
    offsets: tuple[tuple[int, ...], ...]


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) not in v21.BANDS:
        raise ValueError("invalid design")
    lock = read(Path(__file__).with_name("slack_predict_lock.json"))
    if lock.get("eligible_for_ci") is not False or sha256(dump(lock)).hexdigest() != EXPECTED:
        raise ValueError("invalid development lock")
    p = lock["profiles"][f"{n}:{points}"]
    c = Controller(**p["controller"])
    cuts = tuple(tuple(row) for row in p["cuts"])
    if len(cuts) != len(base.LOOKS) or any(
        len(row) != 62 or any(type(x) is not int or abs(x) > 48 for x in row) for row in cuts
    ):
        raise ValueError("invalid retirement rule")
    offsets = tuple(tuple(row) for row in p["offsets"])
    if len(offsets) != len(base.LOOKS) or any(
        len(row) != 16 or any(type(x) is not int or abs(x) > 24 for x in row) for row in offsets
    ):
        raise ValueError("invalid retirement adjustment")
    table: Table = tuple(
        tuple(tuple((a, b) for a, b in row) for row in layer) for layer in lock["prior"]
    )
    if len(table) != base.HORIZON or any(
        len(layer) != CLASSES
        or any(
            len(row) != 3 * t + 2
            or any(
                type(a) is not int or type(b) is not int or abs(a) > 256 or not 0 <= b <= 256
                for a, b in row
            )
            for row in layer
        )
        for t, layer in enumerate(table)
    ):
        raise ValueError("invalid empirical forecasts")
    digest = hash_record(
        dict(
            version=VERSION,
            design=(n, points),
            settings=p,
            prior=table,
            looks=base.LOOKS,
            initial=sparse.INITIAL[n],
            target=bellman.TARGET,
            limit=base.HORIZON,
            unit=UNIT,
        )
    )
    return Policy(
        base.HORIZON,
        b"",
        0,
        digest,
        (n, points),
        (),
        (),
        config=c,
        cuts=cuts,
        offsets=offsets,
        predictions=table,
    )


class State(base.State):
    """Compute and freeze both bets immediately after each completed round."""

    def __init__(self, n: int, points: int) -> None:
        self.strategy = policy(n, points)
        super().__init__(n, points)
        self.policy = self.rule = self.strategy

    def _plan(self, prior: tuple[int, int] | None) -> tuple[int, int]:
        t, n, m = self.round, self.tasks, self.points
        if t >= base.HORIZON:
            return 0, 0
        c = self.strategy.config
        x, y = self.wealth_ratios()
        ds = (bellman.distance(*x), bellman.distance(*y))
        control, h = self.control, self.history
        total = self.losses + self.gains
        residual = t * total - sum(v * v for v in h)
        tau = n * max(1, t * (t - 1))
        raw = (1000 * residual + tau // 2) // tau
        variation = sum(v * (t - v) for v in control)
        other = sum((v + w) * (t - v - w) for v, w in zip(control, h, strict=True))
        effect = (t - 1) * total - residual
        shifts = transition(t, control, h)
        if t in base.LOOKS:
            pos = sum(2 * v > t for v in h)
            neg = sum(-2 * v > t for v in h)
            row = base.features(
                n, m, t, self.losses, self.gains, raw, pos, neg, *ds, variation, other
            )
            row += extra(t, n, m, effect, other - variation, row[5], int(ds[1] < ds[0]))
            row += features(t, shifts, ds, row)
            look = base.LOOKS.index(t)
            score = sum(a * b for a, b in zip(row, self.strategy.cuts[look], strict=True))
            if score + 16 * self.strategy.offsets[look][bucket(row)] < 0:
                return 0, 0
        kind = regime(t, n * m, total, effect, other - variation, shifts[0], shifts[1])
        table = self.strategy.predictions[t][kind]
        predictions = []
        for v, w in zip(control, h, strict=True):
            val = 2 * v + w
            key = w if v in (0, t) and w else t + 1 + min(val, 2 * t - val)
            predictions.append(table[t + key])
        self.bets: list[Bet] = []
        for i, sign in enumerate((1, -1)):
            a = stake(c, n, m, t, i, ds[i], raw, kind, 100 * (self.losses - self.gains) - t * n * m)
            values = [6400 * mu - sign * c.hedge * a * variance for mu, variance in predictions]
            vector, scale = project(values, m, sign, a, c.floor)
            self.bets.append((tuple(vector), scale, a))
        return self.bets[0][2], self.bets[1][2]

    def forecast(self, side: int) -> Bet:
        if side not in (0, 1):
            raise ValueError("invalid side")
        if self.held or self.verdict != Verdict.INCONCLUSIVE:
            return (0,) * self.tasks, 1, 0
        return self.bets[side]


def state(n: int, points: int) -> State:
    return State(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 1) -> tuple[Result, int]:
    from .slack_predict_paths import evaluate

    return evaluate(d, old, new, checks)
