"""Unregistered, exact scalar state for near-margin development.

A common stake per side is fixed from each completed prefix. Projecting
the predicted signed offsets to an exact zero sum preserves the original
conditional null argument. With taskwise conditional independence, AM-GM
bounds the expected product by one. Each per-task multiplier is at least
1/64, even at its least favorable binary outcome. Adverse imputation for
a missing arm only decreases directional wealth. Retirement freezes both
wealths, and the original threshold, capitals and vetoes still apply.
Shared-round scenarios are diagnostics outside that guarantee.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import NamedTuple

from arci import bellman, sparse
from arci.hashing import hash_record
from arci.schema import Verdict
from bench.edge_stop_features import GROUPS, PARAMETERS, RADIUS, SIXTEENTHS, single
from bench.next_predict import project
from bench.next_stop_model import Controller, StakeSpec
from bench.next_stop_model import State as Campaign
from bench.night_stop_model import tuple_distance
from bench.slack_stop_model import (
    HORIZON,
    LOOKS,
    WIDTH,
    Config,
    features,
    first_adjustment,
    observed,
    predictions,
    stake,
)

VERSION = "slack-stop/1"


class Policy(NamedTuple):
    tasks: int
    points: int
    config: Config
    cuts: tuple[tuple[int, ...], ...]
    effects: tuple[int, ...]
    digest: str


def build(
    n: int, m: int, c: Config, cuts: tuple[tuple[int, ...], ...], effects: tuple[int, ...]
) -> Policy:
    if type(n) is not int or n not in (100, 200) or type(m) is not int or m not in (2, 3):
        raise ValueError("requires 100 or 200 tasks and 2 or 3 points")
    if any(type(x) is not int for x in asdict(c).values()):
        raise ValueError("stake profile must use integers")
    support = (
        c.opening,
        c.opening_block,
        c.early,
        c.early_swap,
        c.early + c.early_block,
        c.early_swap + c.early_block,
        c.cap,
        c.plateau,
    )
    if c.floor != 1 or min(support) < 2 or max(support) > 64 - c.floor or not 0 <= c.tilt <= 200:
        raise ValueError("invalid stake or tilt")
    if (
        c.forecast not in (1, 2, 3, 4)
        or not 0 <= c.kelly <= 100
        or not 0 <= c.shrink <= 20
        or not 1 <= c.prior <= 300
    ):
        raise ValueError("invalid predictor")
    max_scale = (
        abs(c.strength)
        + abs(c.block)
        + 9 * abs(c.ramp)
        + abs(c.swap)
        + abs(c.stable)
        + abs(c.extra)
    )
    if abs(c.shift) > 120 or max_scale > 1500:
        raise ValueError("out of range scale")
    if len(cuts) != len(LOOKS) or any(
        len(v) != GROUPS or any(type(z) is not int or not -1 <= z < WIDTH for z in v) for v in cuts
    ):
        raise ValueError("invalid continuation thresholds")
    if len(effects) != PARAMETERS or any(type(z) is not int or abs(z) > 600 for z in effects):
        raise ValueError("invalid adjustment")
    digest = hash_record(
        dict(
            version=VERSION,
            design=(n, m),
            config=asdict(c),
            initial=sparse.INITIAL[n],
            threshold=bellman.TARGET,
            cap=HORIZON,
            looks=LOOKS,
            cut=cuts,
            effects=effects,
            radius=RADIUS,
            scale=SIXTEENTHS,
            predictions=predictions(),
        )
    )
    return Policy(n, m, c, cuts, effects, digest)


def select(condition: bool, x: int, y: int) -> int:
    return x if condition else y


class State(Campaign):
    def __init__(self, p: Policy) -> None:
        self.rule = p
        self._net = 0
        self._rough = 0
        self._snapshot: tuple[int, ...] = ()
        # Only the inherited exact accounting and monitors are used. The two
        # hooks forecast and advance below replace the original stake policy.
        super().__init__(Controller(p.tasks, p.points, StakeSpec(), (), 0, (0, 0), p.digest))

    def stat(self) -> tuple[int, ...]:
        if self.round not in LOOKS or any(self.crossings) or self.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("outside a continuation look")
        return self._snapshot

    def advance(self) -> None:
        n, m, t, c = self.tasks, self.points, self.round, self.rule.config
        if t >= HORIZON:
            self.held = True
            self.actions = (0, 0)
            return
        net = self.losses - self.gains
        self._rough += (net - self._net) ** 2
        self._net = net
        x, y = self._old, self._new
        diff = [u - v for u, v in zip(x, y, strict=True)]
        gains = [b if a == 0 else 0 for a, b in zip(x, y, strict=True)]
        losses = [t - b if a == t else 0 for a, b in zip(x, y, strict=True)]
        old = sum(u * (t - u) for u in x)
        new = sum(u * (t - u) for u in y)
        sq = sum(d * d for d in diff)
        plausible = (
            sum(3 * z >= 2 * t for z in gains) if t >= 3 and c.forecast >= 4 else diff.count(-t)
        )
        self.observation = obs = observed(
            n,
            m,
            t,
            self.losses,
            self.gains,
            sq,
            new - old,
            plausible,
            diff.count(t),
            c.forecast,
            select,
            max,
        )
        distances = tuple_distance(self.wealth_ratios())
        if t in LOOKS:
            z = sum(d * r * (r - 1 if t > 2 else 1) for d, r in zip(diff, self._joint, strict=True))
            data = features(
                n,
                t,
                distances,
                obs,
                self.losses,
                self.gains,
                old,
                new,
                sq,
                diff.count(-t),
                diff.count(t),
                z,
                sum(g >= 2 for g in gains),
                sum(g >= 2 for g in losses),
                gains.count(1),
                losses.count(1),
                sum(0 < a < t for a in x),
                t * self._rough - net * net,
                sum(x),
                sum(0 < a + b < 2 * t for a, b in zip(x, y, strict=True)),
            )
            self._snapshot = tuple(min(32767, max(-32767, w)) for w in data)
            group, distance, terms = single(self._snapshot, t)
            cut = self.rule.cuts[LOOKS.index(t)][group]
            if abs(distance - cut) <= RADIUS:
                cut += sum(self.rule.effects[j] for j in terms) // SIXTEENTHS
            if distance > cut:
                self.held = True
                self.actions = (0, 0)
                return
        self.actions = (
            stake(c, n, m, t, 1, distances[0], obs, select, min, max),
            stake(c, n, m, t, -1, distances[1], obs, select, min, max),
        )

    def forecast(self, side: int) -> tuple[list[int], int, int]:
        if type(side) is not int or side not in (0, 1):
            raise ValueError("invalid side")
        n, m, t, c = self.tasks, self.points, self.round, self.rule.config
        if self.held or self.verdict != Verdict.INCONCLUSIVE or t >= HORIZON:
            return [0] * n, 1, 0
        kind = self.observation.kind
        a = self.actions[side]
        sign = 1 - 2 * side
        pred = predictions()[t][kind]
        values = []
        for x, y in zip(self._old, self._new, strict=True):
            key = y - x if x in (0, t) and y != x else t + 1 + min(x + y, 2 * t - x - y)
            mu, v = pred[t + key]
            if t == 1 and c.forecast >= 4:
                mu, v = first_adjustment(
                    n, m, self.losses, self.gains, kind, mu, v, select, min, max
                )
            values.append(6400 * mu - sign * c.tilt * a * v)
        vec, den = project(values, m, sign, a, c.floor)
        return vec, den, a
