"""Fixed integer tables and the Bellman-5 policy for an admitted horizon.

The only learned objects are in low_rule_data, including the rational terminal
menu. No fitting or floating point is used during decision or replay.
"""

from __future__ import annotations

import base64
import hashlib
import json
import zlib
from functools import cache
from struct import unpack_from
from typing import NamedTuple

from arci.low_rule_data import PACKED, TABLES_SHA256

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
BINS = 321
STAKE = 2 * 3 * 21 * BINS
WEIGHT = 2 * 20 * BINS * 3
STRIDE = 3 * STAKE + 2 * (WEIGHT + 2 * 2 * 2 * BINS)
ACTIONS_SHA256 = "aeb502d9569090be1312954e2a805acb39d1d6ed2fcaa4646f93d6a8cfca59b1"
BLOCK_SHA256 = "c95b2fd0c8afeb9c3900c6a3c03bc2a7f276b3ad4139540e0969193803088107"

Event = tuple[int, int, int, int, int]
Matrix = tuple[tuple[int, ...], ...]
Forecasts = tuple[tuple[tuple[tuple[int, int], ...], ...], ...]


class Config(NamedTuple):
    floor: int
    opening: int
    opening_block: int
    early: int
    early_swap: int
    strength: int
    block: int
    swap: int
    ramp: int
    shift: int
    shrink: int
    prior: int
    kelly: int
    cap: int
    plateau: int
    tilt: int
    forecast: int
    early_block: int
    stable: int
    extra: int


class Profile(NamedTuple):
    config: Config
    cuts: Matrix
    effects: tuple[int, ...]
    futility: Matrix
    menu: tuple[tuple[Event, ...], ...]


class Tables(NamedTuple):
    actions: bytes
    block: bytes
    profiles: tuple[Profile, ...]
    forecasts: Forecasts


def decode(raw: bytes) -> Tables:
    """Bind both binary arrays and the full configuration before parsing it."""
    if hashlib.sha256(raw).hexdigest() != TABLES_SHA256:
        raise ValueError("low-disagreement policy digest mismatch")
    index = len(DESIGNS) * STRIDE
    end = index + 2 * 21 * BINS
    actions, block = raw[:index], raw[index:end]
    if (
        hashlib.sha256(actions).hexdigest() != ACTIONS_SHA256
        or hashlib.sha256(block).hexdigest() != BLOCK_SHA256
    ):
        raise ValueError("low-disagreement array digest mismatch")
    info = json.loads(raw[end:])
    profiles = tuple(
        Profile(
            Config(**p["config"]),
            tuple(map(tuple, p["cuts"])),
            tuple(p["effects"]),
            tuple(map(tuple, p["futility"])),
            tuple(tuple((u, v, b, x, y) for u, v, b, x, y in side) for side in p["menu"]),
        )
        for p in info["profiles"]
    )
    forecasts = tuple(
        tuple(tuple((mean, var) for mean, var in stack) for stack in row)
        for row in info["forecasts"]
    )
    return Tables(actions, block, profiles, forecasts)


@cache
def tables() -> Tables:
    try:
        raw = zlib.decompress(base64.b64decode(b"".join(PACKED.split()), validate=True))
    except (ValueError, zlib.error) as exc:
        raise ValueError("invalid low-disagreement table encoding") from exc
    return decode(raw)


def profile(n: int, m: int) -> Profile:
    return tables().profiles[DESIGNS.index((n, m))]


def opening(n: int, m: int) -> int:
    return {2: 26, 3: 22, 4: 20, 6: 17}[n * m // 100]


def _ceil_log(x: int, y: int) -> int:
    bits = max(0, x.bit_length() - y.bit_length())
    return min(320, bits + (x > y << bits))


def distance(num: int, den: int) -> int:
    """Conservative ceil(32 log2(40/wealth)), clipped at 320.

    Shift both operands by the same power of two and enclose the result
    with integer ratios. Only an ambiguous bin needs the full powers.
    """
    if num <= 0 or den <= 0:
        raise ValueError("distance requested after terminal settlement")
    target = 40 * den
    if num >= target:
        return 0
    if target >= num << 10:
        return 320
    shift = max(0, num.bit_length() - 40)
    if shift:
        a, b = target >> shift, num >> shift
        lower = _ceil_log(a**32, (b + 1) ** 32)
        upper = _ceil_log((a + 1) ** 32, b**32)
        if lower == upper:
            return lower
    return _ceil_log(target**32, num**32)


def choose(
    n: int,
    m: int,
    t: int,
    loss: int,
    gain: int,
    dp: int,
    db: int,
    cap: int,
) -> tuple[int, int] | None:
    """Return committed stakes for the next pair or retire both sides.

    Distances, posterior weights and scores affect continuation only.
    Negative actions are terminal event IDs, indexed from one.
    """
    if not 2 <= t < cap <= 20 or cap < 9 or not 0 <= dp < BINS or not 0 <= db < BINS:
        raise ValueError("invalid low-disagreement prefix")
    packed = tables()
    raw = packed.actions
    base = DESIGNS.index((n, m)) * STRIDE
    noisy = int(1000 * gain > 6 * n * t)
    h = cap - t

    def index(side: int, d: int) -> int:
        return ((noisy * 3 + side) * 21 + h) * BINS + d

    a, b, c = index(0, dp), index(1, dp), index(2, db)
    address = ((noisy * 20 + t - 1) * BINS + min(loss, 320)) * 6
    w0, w1, w2 = unpack_from("<3H", raw, base + 3 * STAKE + address)

    def value(i: int) -> int:
        return int(unpack_from("<H", raw, base + STAKE + 2 * i)[0])

    vp = value(a) * w0 + value(b) * w1
    vb = value(c) * w2
    score = (vp + vb) // 1000
    price = 190 + 700 * (20 - cap) // 11
    if noisy and m == 2:
        if n == 200:
            score += 40 + 80 * int(vb > vp)
        if vb > vp:
            price = 190
    if score < price:
        return None
    if h == 1:
        end = base + 3 * STAKE + 2 * WEIGHT

        def last(j: int, d: int) -> int:
            # Extended menu comes after both unextended sides.
            i = ((2 + j) * 2 + noisy) * BINS + d
            return int(unpack_from("<h", raw, end + 2 * i)[0])

        return last(0, dp), last(1, db)
    share = 35 if noisy else (46 if n * m == 200 else 80)
    scale = 100 if n * m == 400 and noisy else 96
    stake = ((100 - share) * raw[base + a] + share * raw[base + b] + 50) // 100
    block = (
        packed.block[((n // 100 - 1) * 21 + h) * BINS + db] if noisy and m == 2 else raw[base + c]
    )
    return max(1, min(63, (stake * scale + 50) // 100)), block
