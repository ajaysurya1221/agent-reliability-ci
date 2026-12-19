"""Predictable stakes and nuisance forecasts for the slack study."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
from typing import Any, NamedTuple

from bench.next_predict import Q, beta, table

HORIZON = 20
LOOKS = (2, 3, 4, 5, 7, 9, 12, 16)
WIDTH = 321


@dataclass(frozen=True)
class Config:
    floor: int = 1
    opening: int = 12
    opening_block: int = 15
    early: int = 16
    early_swap: int = 13
    strength: int = 400
    block: int = 25
    swap: int = 0
    ramp: int = 0
    shift: int = 0
    # Weight on the variance prior, in fourths of a paired round.
    shrink: int = 2
    prior: int = 54
    kelly: int = 0
    cap: int = 43
    plateau: int = 31
    tilt: int = 100
    forecast: int = 3
    early_block: int = 0
    stable: int = 0
    extra: int = 0


class Observation(NamedTuple):
    kind: Any
    raw: Any
    mode: Any
    plain: Any


def observed(
    n: int,
    m: int,
    t: int,
    loss: Any,
    gain: Any,
    squared: Any,
    delta: Any,
    gplus: Any,
    gminus: Any,
    forecast: int,
    choose: Any,
    maximum: Any,
) -> Observation:
    """Estimates from previous rounds only. All rates are per thousand."""
    c = loss + gain
    k = 2 * m * n // 100
    raw = 0 * loss
    if not t:
        return Observation(raw, raw, raw, raw)
    if t == 1:
        level = choose((gain >= k - 1) & (loss >= k - 1) & (c >= 2 * k), 3, 0)
        if forecast == 1:
            level = choose(c >= 2 * k, 3, 0)
        return Observation(level, raw, level, raw)
    tau = n * t * (t - 1)
    signal = squared - c
    noise = maximum(0, delta)
    raw = (1000 * (t * c - squared) + tau // 2) // tau
    kind = choose(3 * signal < 5 * noise, 1, choose(signal < 6 * noise, 2, 3))
    kind = choose(10000 * signal < 40 * m * tau, 0, kind)
    balanced = (gminus >= k - 1) & (2 * gplus >= k - 1)
    mode = choose(kind == 0, 0, choose(balanced, 2, choose(kind == 3, 1, 3)))
    if forecast >= 2:
        kind = choose(balanced, 4, kind)
    plain = (1000 * delta < 4 * m * tau) & (100 * abs(loss - gain) < m * n * t)
    return Observation(kind, raw, mode, plain)


@lru_cache(maxsize=1)
def predictions() -> tuple[tuple[tuple[tuple[int, int], ...], ...], ...]:
    rows = []
    for t, stack in enumerate(table()):
        jump = []
        for key, (mean, v) in zip(range(-t, 2 * t + 2), stack[3], strict=True):
            if t >= 2 and 0 < abs(key) <= t:
                k = abs(key)
                # Stable gains may occasionally revert. A stable loss is predicted
                # only after disjoint Bernoulli histories in the two arms.
                mu = F(0)
                if key > 0:
                    alt = beta(64, 2, k, t - k)
                    mu = alt * F(k + 32, t + 33) / (alt + 3 * beta(1, 1, k, 2 * t - k))
                elif k == t:
                    mu = F(-1) / (1 + 3 * beta(1, 1, t, t))
                mean = round(mu * Q)
                if mean:
                    v = round(abs(mu) * (1 - abs(mu)) * Q)
            jump.append((mean, v))
        rows.append((*stack, tuple(jump)))
    return tuple(rows)


def first_adjustment(
    n: int,
    m: int,
    loss: Any,
    gain: Any,
    kind: Any,
    mu: Any,
    v: Any,
    choose: Any,
    minimum: Any,
    maximum: Any,
) -> tuple[Any, Any]:
    k = 2 * n * m // 100
    amount = choose(mu > 0, gain, loss)
    strength = choose(100 * (loss + gain) >= 4 * n * m + 3 * n, 210, 151)
    raw = minimum(215, strength * k // maximum(amount, 1))
    adj = choose(mu > 0, raw, -raw)
    served = (kind > 0) & (mu != 0)
    return choose(served, adj, mu), choose(served, (Q - raw) * raw // Q, v)


def stake(
    c: Config,
    n: int,
    m: int,
    t: int,
    sign: int,
    d: Any,
    obs: Observation,
    choose: Any,
    minimum: Any,
    maximum: Any,
    root: Callable[[Any], Any] = isqrt,
) -> Any:
    """Diffusion-inspired distance-to-go sizing with a volatility estimate."""
    if not t:
        return 0 * d + (c.opening if sign > 0 else c.opening_block)
    if t == 1:
        return choose(obs.kind > 0, c.early_swap, c.early) + c.early_block * int(sign < 0)
    b = int(sign < 0)
    v = maximum(12, (4 * (t - 1) * obs.raw + c.shrink * c.prior) // (4 * (t - 1) + c.shrink))
    scale = (
        c.strength
        + c.block * b
        + c.ramp * (10 - t)
        + choose(obs.mode > 0, c.swap, 0)
        + choose(obs.plain, c.stable, 0)
        + choose(obs.mode == 3, c.extra, 0)
    )
    z = maximum(1, d + c.shift)
    urge = root((scale * scale * z * 4) // (v * n * (HORIZON - t)))
    a = ((100 - c.kelly) * urge + c.kelly * ((1280 * m) // v) + 100) // 200
    return maximum(2, minimum(a, choose(obs.mode > 0, c.plateau, c.cap)))


def features(
    n: int,
    t: int,
    dist: tuple[Any, Any],
    obs: Observation,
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
    den = t * (t - 1)
    diff = t * (loss + gain) - squared
    f = n // 100
    return (
        *dist,
        obs.mode,
        (loss - gain) // f,
        (loss + gain) // f,
        20 * old // (f * den),
        10 * (new - old) // (f * den),
        100 * diff // (old + new + 1),
        10 * diff // (f * den),
        strict_pos // f,
        strict_neg // f,
        10 * z // (f * den * max(1, t - 2)),
        shifted_pos // f,
        shifted_neg // f,
        (rare_neg - rare_pos) // f,
        unstable // f,
        10 * rough // (f * den),
        successes // (f * t),
        affected // f,
    )
