"""Predictable bets. All fitted objects affect power only, never the null bounds."""

from __future__ import annotations

from fractions import Fraction
from functools import cache
from importlib import import_module
from typing import Any, NamedTuple

from bench import low_policy as previous
from bench import low_train


class Policy(NamedTuple):
    # All coefficients are integers. Mix is the weight on the closer PASS alternative.
    mix: int = 70
    opening: int = 0
    block: int = 0
    price: int = 160
    premium: int = 500
    bonus: int = 0
    terminal: bool = False
    horizon: int = 0
    scale: int = 100
    noise: int = 6
    volatile: int = -1
    recovery: int = 0
    block_bonus: int = 0
    small_mix: int = -1
    volatile_scale: int = -1
    stable_required: int = 5


def opening(n: int, m: int, policy: Policy) -> tuple[int, int]:
    stake = previous.opening(n, m)
    bets = stake + policy.opening, stake + policy.block
    if any(type(x) is not int or not 1 <= x <= 63 for x in bets):
        raise ValueError("invalid opening stake")
    return bets


@cache
def prices(policy: Policy) -> tuple[int, ...]:
    """Cost in ten-thousandths of expected correct decisions per future pair."""
    return tuple(policy.price + policy.premium * (20 - cap) // 11 for cap in range(21))


def decide(
    n: int, m: int, t: int, loss: Any, gain: Any, dp: Any, db: Any, policy: Policy, cap: int
) -> tuple[Any, Any, Any]:
    """Use only the completed prefix. Both wealth distances are in 1/32 bit units."""
    np = import_module("numpy")
    stake, value, posterior = previous.tables(n, m)
    noisy = (gain * 1000 > policy.noise * n * t) * 1
    p = posterior[noisy, t - 1, np.minimum(loss, 320)]
    h = 20 - t - (20 - cap) * policy.horizon // 100
    light = stake[noisy, 0, h, dp].astype(np.int32)
    close = stake[noisy, 1, h, dp].astype(np.int32)
    share = (
        np.where(noisy == 1, policy.volatile, policy.mix) if policy.volatile >= 0 else policy.mix
    )
    if n * m == 200 and policy.small_mix >= 0:
        share = np.where(noisy == 1, share, policy.small_mix)
    scale = policy.scale
    if n * m == 400 and policy.volatile_scale >= 0:
        scale = np.where(noisy == 1, policy.volatile_scale, scale)
    a = ((100 - share) * light + share * close + 50) // 100
    b = stake[noisy, 2, h, db]
    # Compare continuation for BOTH directions, with a premium for underpowered
    # alternatives. The conditional null is independent of this working model.
    vp = value[noisy, 0, h, dp] * p[..., 0] + value[noisy, 1, h, dp] * p[..., 1]
    vb = value[noisy, 2, h, db] * p[..., 2]
    return (
        np.clip((scale * a + 50) // 100, 1, 63),
        b,
        (vp + vb) // 1000
        + policy.bonus * noisy
        + (policy.recovery if (n, m) == (200, 2) else 0) * noisy
        + (policy.block_bonus if (n, m) == (200, 2) else 0) * noisy * (vb > vp),
    )


@cache
def final_menu(
    n: int, m: int, side: int, extended: bool
) -> tuple[tuple[int, int, int, Fraction], ...]:
    """Each option (u,v,b,c) pays c on uL+vG <= b, zero elsewhere."""
    out: list[tuple[int, int, int, Fraction]] = []
    if side == 0:
        for k in range(n * m // 100):
            out.append((1, 0, k, 1 / previous.tail(n, m, k)))
    if extended:
        payoff = import_module("bench.frontier.payoff")
        u, v = ((3, -2), (-3, 4))[side]
        for bound, factor in payoff.levels(n, m, ("pass", "block")[side]):
            out.append((u, v, bound, factor))
    return tuple(out)


@cache
def final_table(n: int, m: int, side: int, extended: bool) -> Any:
    """Choose a bet BEFORE the final observation, using conservative integer bins.

    Each negative action encodes a binary payoff, each positive one a common
    product stake. The working-law scores have no role in actual crossing.
    """
    np = import_module("numpy")
    steps = import_module("bench.low_paths").increments(n, m)[side]
    menu = final_menu(n, m, side, extended)
    table = np.zeros((2, 321), dtype=np.int16)
    for noisy in (0, 1):
        law = low_train.law(n, m, noisy, 3 if side == 0 else 5)
        loss, gain = np.nonzero(law > 1e-16)
        w = law[loss, gain]
        counts = np.stack((loss, n - loss - gain, gain))
        shift = steps[1:] @ counts
        # A downward grid for designing the action. Exact products decide all paths.
        keys = np.floor(shift).astype(int).clip(0, 320) + 321 * np.arange(63)[:, None]
        mass = np.bincount(keys.ravel(), np.broadcast_to(w, keys.shape).ravel(), minlength=63 * 321)
        hit = mass.reshape(63, 321)[:, ::-1].cumsum(1)[:, ::-1]
        best = hit.max(axis=0)
        actions = np.argmax(hit.round(13), axis=0) + 1
        for j, (u, v, bound, factor) in enumerate(menu):
            # Integer certificate of affordability for the ENTIRE distance bin.
            high = (factor.numerator**32 // factor.denominator**32).bit_length() - 1
            score = w[(u * loss + v * gain) <= bound].sum()
            take = (np.arange(321) <= min(319, high)) & (score > best + 1e-13)
            actions[take] = -j - 1
            best[take] = score
        table[noisy] = actions
    table.setflags(write=False)
    return table
