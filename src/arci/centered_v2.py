"""Versioned, finite-horizon directional policies for centered-v2.

Only forecasts of the next round are projected. The threshold and products
are evaluated with integer arithmetic independently of the training model.
"""

from __future__ import annotations

from base64 import b85decode
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import lcm
from zlib import decompress

from arci import bellman as dp
from arci import centered as ct
from arci import sparse
from arci.hashing import hash_record

PREVIEW = False
VERSION = "centered/2"
REGIMES = 12
WIDTH = dp.BINS + 1


def bucket(
    n: int, points: int, sign: int, t: int, loss: int, gain: int, matched: int, positive: int
) -> int:
    """Bucket the past. Discount recurring tasks only after two observations."""
    if not t:
        return 2
    active = 100 * matched >= 2 * points * n
    offset = 0
    if active:
        offset = 6 if 400 * positive >= 2 * points * n else 3
    if t >= 2 and active:
        noise = loss + gain - matched * t
    else:
        noise = loss + gain if sign == 1 else 2 * gain
    if t >= 2 and 7 * n * t <= 200 * noise < 11 * n * t:
        return 9 + offset // 3
    return offset + int(400 * noise >= 5 * n * t) + int(200 * noise >= 7 * n * t)


def project(
    scores: Sequence[int], denominator: int, points: int, stake: int, sign: int
) -> tuple[list[int], int]:
    """Euclidean projection onto zero-sum shifts with a directional upper bound."""
    if sign not in (1, -1) or not 1 <= stake <= 32 or not scores or denominator < 1:
        raise ValueError("invalid projection")
    if stake == 32:
        return [0] * len(scores), 1
    counts = Counter(sign * s for s in scores)
    # In units of the input numerators. All tasks removed from the free
    # set are pinned at the upper face. Equal forecasts remain equal.
    top = Fraction((100 - sign * points) * (32 - stake) * denominator, 100 * stake)
    remaining = len(scores)
    total = sum(x * c for x, c in counts.items())
    for x in sorted(counts, reverse=True):
        shift = (total + (len(scores) - remaining) * top) / remaining
        if x - shift <= top:
            break
        total -= counts[x] * x
        remaining -= counts[x]
    else:
        raise ArithmeticError("empty projection")
    unit = lcm(top.denominator, shift.denominator)
    values = {x: sign * int(unit * min(top, x - shift)) for x in counts}
    return [values[sign * x] for x in scores], denominator * unit


def forecast(
    history: Sequence[int], t: int, points: int, action: int, sign: int
) -> tuple[Sequence[int], int, int]:
    """Decode the predictable action into shifts, denominator and a grid stake."""
    if not 0 <= action <= 128:
        raise ValueError("invalid table action")
    if action <= 32:
        return [0] * len(history), 1, action
    mode, index = divmod(action - 1, 32)
    a = index + 1
    if mode == 3:
        scores: Sequence[int] = history
        den = t + 2
    else:
        scale, den = ((1, 3) if t == 1 else (3, 4)) if mode == 1 else (1, 1)
        scores = (
            [scale if x == t else -scale if x == -t else 0 for x in history]
            if t
            else [0] * len(history)
        )
    vec, d = project(scores, den, points, a, sign)
    return vec, d, a


@dataclass(frozen=True)
class Policy:
    limit: int
    data: bytes
    band: int
    digest: str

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
        t = completed
        n = len(history)
        if t >= self.limit:
            return 0, 0
        if self.band:
            margin = points * n * t
            gap = abs(100 * (losses - gains) - margin)
            if any(
                t >= start and 100 * den * gap <= self.band * num * margin
                for start, num, den in sparse.BANDS
            ):
                return 0, 0
        pos = history.count(t) if t else 0
        matched = pos + (history.count(-t) if t else 0)

        def action(i: int) -> int:
            if prior is not None and prior[i] == 0:
                return 0
            k = bucket(n, points, 1 - 2 * i, t, losses, gains, matched, pos)
            return self.data[((t * 2 + i) * REGIMES + k) * WIDTH + distances[i]]

        a, b = action(0), action(1)
        if (not a and distances[1] == dp.BINS) or (not b and distances[0] == dp.BINS):
            return 0, 0
        return a, b


def decode(n: int, points: int, limit: int, band: int, encoded: str) -> Policy:
    raw = decompress(b85decode(encoded))
    if (n, points) not in ct.DESIGNS or not 16 <= limit <= 20 or band not in (0, 50, 100, 150, 200):
        raise ValueError("invalid v8 design")
    if len(raw) != limit * 2 * REGIMES * WIDTH or max(raw) > 128:
        raise ValueError("invalid v8 table")
    digest = hash_record(
        dict(
            version=VERSION,
            n=n,
            points=points,
            limit=limit,
            band=band,
            schedule=sparse.BANDS,
            initial=sparse.INITIAL[n],
            threshold=dp.TARGET,
            unit=dp.UNIT,
            bins=dp.BINS,
            resolution=dp.RESOLUTION,
            regimes=REGIMES,
            states="noise-1.25-3.5-split5.5-after2:persistent-2m:gain-m/2",
            floor="1/2",
            missing="bounds-zero-increment",
            forecasts="zero,stable-1/3-3/4,stable-1,shrink-t+2;directional-projection",
            table=encoded,
        )
    )
    return Policy(limit, raw, band, digest)


@lru_cache(maxsize=4)
def tables(n: int, points: int) -> Policy:
    from arci._v8_tables import TABLES

    limit, band, expected, encoded = TABLES[n, points]
    policy = decode(n, points, limit, band, encoded)
    if policy.digest != expected:
        raise ValueError("v8 policy fingerprint mismatch")
    return policy


def stop_limit(n: int, points: int) -> int:
    return tables(n, points).limit
