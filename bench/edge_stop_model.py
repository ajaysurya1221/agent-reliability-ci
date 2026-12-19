"""Previsible variance tilt and bounded-horizon retirement for 100 tasks.

The original pair law, directional opening capitals, factor floor of one
half and threshold of 40 still apply. This controller's new forecasts and
retirements are functions solely of completed rounds. No campaign panel,
scenario or individual task identity enters a policy input.

For signed stake eta the per-task factor is 1 + eta * (margin + change
- offset), with exact zero-sum offsets. Given the completed prefix, the
corresponding directional null makes the arithmetic mean of the expected
factors at most one. Under conditional independence across tasks their
product bounds the round's expected wealth multiplier by one (AM-GM).
Adverse completion of missing grades only decreases that multiplier.
Retiring merely freezes both wealth processes. Ville's inequality then
gives the original 1/40 bound in each direction. Shared round shocks can
violate this factorization. Mean launch cost is measured empirically.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from arci import centered_v2
from arci.hashing import hash_record
from arci.schema import Verdict
from bench.edge_stop_features import GROUPS, PARAMETERS, RADIUS, SIXTEENTHS, single
from bench.next_stop_model import Controller, StakeSpec, create
from bench.next_stop_model import State as Original
from bench.night_stop_model import LOOKS as OLD_LOOKS
from bench.night_stop_model import Node, tuple_distance

LABEL = "edge-stop/1"
LOOKS = (2, 3, 4, 5, 7, 9, 12, 16)
SCALE = 4096
WIDTH = 321


class Exposure(NamedTuple):
    profile: StakeSpec
    left: int
    right: int


class Policy(NamedTuple):
    exposure: Exposure
    cuts: tuple[tuple[int, ...], ...]
    effects: tuple[int, ...]
    base: Controller
    digest: str


def build(
    exposure: Exposure, cuts: tuple[tuple[int, ...], ...], effects: tuple[int, ...]
) -> Policy:
    if any(type(a) is not int or not 0 <= a <= 48 for a in exposure[1:]):
        raise ValueError("invalid variance tilt")
    if len(cuts) != len(LOOKS) or any(
        len(q) != GROUPS or any(type(a) is not int or not -1 <= a < WIDTH for a in q) for q in cuts
    ):
        raise ValueError("invalid continuation thresholds")
    if len(effects) != PARAMETERS or any(type(z) is not int or abs(z) > 600 for z in effects):
        raise ValueError("invalid correction coefficients")
    # The delegated controller never retires before the original horizon.
    active = tuple((Node(0, 0, -1, -1),) for _ in OLD_LOOKS)
    base = create(100, 2, exposure.profile, active, 0)
    key = hash_record(
        dict(
            version=LABEL,
            base=base.digest,
            schedule=LOOKS,
            scale=SCALE,
            tilt=exposure[1:],
            cuts=cuts,
            effects=effects,
            radius=RADIUS,
            units=SIXTEENTHS,
        )
    )
    return Policy(exposure, cuts, effects, base._replace(digest=key), key)


def observations(
    t: int,
    dist: tuple[Any, Any],
    mode: Any,
    loss: Any,
    gain: Any,
    old: Any,
    new: Any,
    squared: Any,
    strict_pos: Any,
    strict_neg: Any,
    z: Any,
    shifted_pos: Any,
    shifted_neg: Any,
    rare_pos: Any,
    rare_neg: Any,
    unstable: Any,
    rough: Any,
    successes: Any,
    affected: Any,
) -> tuple[Any, ...]:
    """Integer statistics. The same arithmetic is used for batches and exact paths."""
    den = t * (t - 1)
    variation = old + new
    diff = t * (loss + gain) - squared
    return (
        *dist,
        mode,
        loss - gain,
        loss + gain,
        20 * old // den,
        10 * (new - old) // den,
        100 * diff // (variation + 1),
        10 * diff // den,
        strict_pos,
        strict_neg,
        10 * z // (den * max(1, t - 2)),
        shifted_pos,
        shifted_neg,
        rare_neg - rare_pos,
        unstable,
        10 * rough // den,
        successes // t,
        affected,
    )


class State(Original):
    def __init__(self, p: Policy) -> None:
        self.controller = p
        self._last_net = 0
        self._squared_net = 0
        super().__init__(p.base)

    def snapshot(self) -> tuple[int, ...]:
        t = self.round
        if t not in LOOKS:
            raise ValueError("outside retirement schedule")
        a, b = self._old, self._new
        delta = [v - w for v, w in zip(a, b, strict=True)]
        pos = [w if v == 0 else 0 for v, w in zip(a, b, strict=True)]
        neg = [t - w if v == t else 0 for v, w in zip(a, b, strict=True)]
        z = sum(d * j * (j - 1 if t > 2 else 1) for d, j in zip(delta, self._joint, strict=True))
        row = observations(
            t,
            tuple_distance(self.wealth_ratios()),
            self.signal.mode,
            self.losses,
            self.gains,
            sum(v * (t - v) for v in a),
            sum(w * (t - w) for w in b),
            sum(d * d for d in delta),
            delta.count(-t),
            delta.count(t),
            z,
            sum(y >= 2 for y in pos),
            sum(y >= 2 for y in neg),
            pos.count(1),
            neg.count(1),
            sum(0 < v < t for v in a),
            t * self._squared_net - self._last_net**2,
            sum(a),
            sum(0 < v + w < 2 * t for v, w in zip(a, b, strict=True)),
        )
        return tuple(max(-32767, min(32767, z)) for z in row)

    def forecast(self, side: int) -> tuple[list[int], int, int]:
        if side not in (0, 1) or self.round < 2 or self.signal.mode or self.held:
            return super().forecast(side)
        if self.verdict != Verdict.INCONCLUSIVE:
            return super().forecast(side)
        # A volatile baseline task receives a lower signed offset. The
        # projection redistributes the difference across all other tasks and
        # enforces the existing directional cap even at the maximum stake.
        stake = self.actions[side]
        sign = 1 - 2 * side
        tilt = self.controller.exposure.right if side else self.controller.exposure.left
        raw = [-sign * tilt * stake if 0 < v < self.round else 0 for v in self._old]
        scores, unit = centered_v2.project(raw, SCALE, 2, stake, sign)
        return scores, unit, stake

    def advance(self) -> None:
        delta = self.losses - self.gains
        self._squared_net += (delta - self._last_net) ** 2
        self._last_net = delta
        super().advance()
        if self.round in LOOKS and not self.held:
            group, distance, index = single(self.snapshot(), self.round)
            cut = self.controller.cuts[LOOKS.index(self.round)][group]
            if abs(cut - distance) <= RADIUS:
                cut += sum(self.controller.effects[j] for j in index) // SIXTEENTHS
            if distance > cut:
                self.held = True
                self.actions = (0, 0)
