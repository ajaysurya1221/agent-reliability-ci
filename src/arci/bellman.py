"""Immutable, cost-aware betting tables for the registered 20-round campaign.

The working distribution and rounded dynamic program choose stakes only. Tests
of a null use exact observed wealth, never the model or its value function.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from functools import lru_cache
from math import comb
from struct import Struct

from arci.hashing import hash_record

CAP = 20
UNIT = 64
BINS = 320
RESOLUTION = 32
TARGET = 40
SCALE = 10**9
LOG_SCALE = 10**12

# Per-round continuation penalties, in ten-thousandths of a correct decision.
PRICES = {
    (100, 2): (205, 185),
    (100, 3): (430, 390),
    (200, 2): (395, 360),
    (200, 3): (510, 650),
}

Row = tuple[int, ...]
Table = tuple[Row, ...]


def validate(n: int, margin: Fraction, cap: int, cluster: str, *, name: str = "bellman") -> None:
    if cluster != "none" or cap != CAP or (n, 100 * margin) not in PRICES:
        raise ValueError(
            f"--rule {name} requires 100 or 200 tasks, --margin .02 or .03, "
            "--max-rounds 20 and --cluster none"
        )


def _counts(
    n: int, points: int, sign: int, disagreement: int = 0, per_thousand: int = 0
) -> list[tuple[int, int, int]]:
    """Trinomial reference counts. Prune tails smaller than 1e-14."""
    # PASS models unchanged arms, BLOCK models a loss of 2m. Probabilities
    # in thousandths sum to 1,000 and the nominal disagreements are .22
    # and .22 + 1.2m, respectively.
    down, up = (110, 110) if sign == 1 else (110 + 16 * points, 110 - 4 * points)
    if disagreement:
        # Sparse models specify no-change disagreement in percentage points.
        # The regression moves probability 2m from ties into losses.
        up = disagreement * 5
        down = up + (20 * points if sign == -1 else 0)
    scale = 1000
    if per_thousand:
        if disagreement or not 0 < per_thousand <= 1000 - 20 * points:
            raise ValueError("invalid working model")
        scale = 2000
        up = per_thousand
        down = up + (40 * points if sign == -1 else 0)
    zero = scale - down - up
    cutoff = scale**n // 10**14
    counts: list[tuple[int, int, int]] = []
    for total in range(n + 1):
        weight = comb(n, total) * zero ** (n - total)
        if weight * (down + up) ** total <= cutoff:
            continue
        for loss in range(total + 1):
            gain = total - loss
            mass = weight * comb(total, loss) * down**loss * up**gain
            if mass > cutoff:
                counts.append((loss, gain, mass))
    return counts


def _kernel(n: int, points: int, sign: int, a: int, counts: list[tuple[int, int, int]]) -> Row:
    """Approximate log-wealth shifts, interpolated and normalized to SCALE."""
    with localcontext(Context(prec=40)):

        def gain_bits(d: int) -> int:
            factor = 1 + Decimal(sign * a * (100 * d + points)) / (UNIT * (100 - sign * points))
            return round(factor.ln() * RESOLUTION * LOG_SCALE / Decimal(2).ln())

        low, neutral, high = (gain_bits(d) for d in (-1, 0, 1))
    weights = [0] * (2 * BINS + 1)
    for losses, gains, mass in counts:
        delta = low * losses + neutral * (n - losses - gains) + high * gains
        index, rem = divmod(delta, LOG_SCALE)
        if index < -BINS:
            weights[0] += mass * LOG_SCALE
        elif index >= BINS:
            weights[-1] += mass * LOG_SCALE
        else:
            weights[BINS + index] += mass * (LOG_SCALE - rem)
            weights[BINS + index + 1] += mass * rem
    total = sum(weights)
    rounded = [(w * SCALE + total // 2) // total for w in weights]
    rounded[rounded.index(max(rounded))] += SCALE - sum(rounded)
    return tuple(rounded)


def _pack(row: Row) -> int:
    return int.from_bytes(b"".join(x.to_bytes(8, "little") for x in row), "little")


_slice = Struct(f"<{BINS + 1}Q")


def _expectations(values: Row, kernel: int) -> Row:
    """Exact convolution by integer multiplication with 64-bit coefficients.

    Each dot product is <= SCALE squared < 2**64, so no carry enters
    a neighboring coefficient. Read out only distances 0 through BINS.
    """
    padded = (SCALE,) * BINS + values + (values[-1],) * BINS
    result = _pack(padded) * kernel
    return _slice.unpack(
        (result >> (128 * BINS) & ((1 << (64 * (BINS + 1))) - 1)).to_bytes(_slice.size, "little")
    )


@lru_cache(maxsize=96)
def _kernels(
    n: int, points: int, sign: int, disagreement: int = 0, per_thousand: int = 0
) -> tuple[int, ...]:
    counts = _counts(n, points, sign, disagreement, per_thousand)
    return tuple(_pack(_kernel(n, points, sign, a, counts)) for a in range(1, 33))


def solve(
    n: int, points: int, sign: int, price: int, *, disagreement: int = 0, per_thousand: int = 0
) -> Table:
    """V_h = max(0, max_a E[V_{h-1}] - price), indexed by rounds left."""
    kernels = _kernels(n, points, sign, disagreement, per_thousand)
    values = (SCALE,) + (0,) * BINS
    table: list[Row] = [(0,) * (BINS + 1)]
    fee = price * (SCALE // 10000)
    for _ in range(CAP):
        best = [SCALE] + [0] * BINS
        actions = [0] * (BINS + 1)
        for a, kernel in enumerate(kernels, 1):
            scores = _expectations(values, kernel)
            for x in range(1, BINS + 1):
                value = scores[x] // SCALE - fee
                if value > best[x]:
                    best[x], actions[x] = value, a
        values = tuple(best)
        table.append(tuple(actions))
    return tuple(table)


def _ceil_log(top: int, bottom: int) -> int:
    bits = max(0, top.bit_length() - bottom.bit_length())
    return min(BINS, bits + (top > bottom << bits))


def distance(num: int, den: int) -> int:
    """Clipped ceil(32 log2(40/wealth)) using rigorous integer bounds."""
    if min(num, den) <= 0:
        raise ValueError("wealth must be positive")
    target = TARGET * den
    if num >= target:
        return 0
    if target >= num << 10:
        return BINS
    shift = max(0, num.bit_length() - 40)
    if shift:
        a, b = target >> shift, num >> shift
        low = _ceil_log(a**RESOLUTION, (b + 1) ** RESOLUTION)
        high = _ceil_log((a + 1) ** RESOLUTION, b**RESOLUTION)
        if low == high:
            return low
    return _ceil_log(target**RESOLUTION, num**RESOLUTION)


@dataclass(frozen=True)
class Policy:
    passing: Table
    blocking: Table
    digest: str


@lru_cache(maxsize=4)
def tables(n: int, points: int) -> Policy:
    prices = PRICES[n, points]
    passing = solve(n, points, 1, prices[0])
    blocking = solve(n, points, -1, prices[1])
    digest = hash_record(
        dict(
            policy="bellman/1",
            tasks=n,
            points=points,
            prices=prices,
            cap=CAP,
            resolution=RESOLUTION,
            unit=UNIT,
            threshold=TARGET,
            passing=passing,
            blocking=blocking,
        )
    )
    return Policy(passing, blocking, digest)
