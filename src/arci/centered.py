"""Predictable per-task shifts and exact complete-round betting products.

The current task's labels never determine its shift or the common stake.
Only the two directional lower and upper completions depend on missingness.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

from arci import bellman as dp
from arci import sparse
from arci.hashing import hash_record

K0 = 4
MODELS = (5, 10, 15, 20, 30, 40, 50, 60, 80, 100, 120)  # per thousand
PASS_PRICES = (10, 10, 10, 10, 10, 100, 600, 600, 500, 500, 400)
BLOCK_PRICES = (10, 50, 200, 500, 600, 600, 500, 500, 400, 400, 300)
VARIANTS = ("centered", "ladder", "persistent", "budget", "stable")
# Frozen before any outcome of a registered campaign is observed.
DESIGNS = {
    (100, 2): ("stable", 20),
    (100, 3): ("stable", 16),
    (200, 2): ("stable", 20),
    (200, 3): ("stable", 19),
}

Pair = tuple[int | None, int | None]


def stable_counts(history: Sequence[int], completed: int, points: int) -> tuple[int, int]:
    """Count tasks disagreeing in a single direction on every attempted round."""
    if completed < 1:
        return 0, 0
    positive = history.count(completed)
    total = positive + history.count(-completed)
    return (total, positive) if 100 * total >= 2 * points * len(history) else (0, 0)


def prediction(
    history: Sequence[int], completed: int, points: int, variant: str
) -> tuple[Sequence[int], int]:
    """Return the vector of predictable numerators and their common denominator."""
    if variant != "stable":
        return history, completed + K0
    active, _ = stable_counts(history, completed, points)
    if not active:
        return [0] * len(history), 1
    if completed == 1:
        return history, 3
    return [3 if s == completed else -3 if s == -completed else 0 for s in history], 4


def weak_prefix(
    history: Sequence[int],
    points: int,
    completed: int,
    ratios: tuple[tuple[int, int], tuple[int, int]],
) -> bool:
    """Optional early futility can only end a campaign without a claim."""
    if (len(history), points, completed) != (100, 2, 3):
        return False
    active, positive = stable_counts(history, completed, points)
    x, y = (1, 2) if positive >= 2 else (9, 8)
    return bool(active) and all(num * y < x * den for num, den in ratios)


def model(count: int, pairs: int) -> int:
    """Nearest geometric midpoint on the registered scale. Ties go up."""
    if not pairs:
        return MODELS.index(60)
    target = (1000 * count) ** 2
    for j, (x, y) in enumerate(pairwise(MODELS)):
        if target < x * y * pairs**2:
            return j
    return len(MODELS) - 1


@dataclass(frozen=True)
class Policy:
    passing: tuple[dp.Table, ...]
    blocking: tuple[dp.Table, ...]
    variant: str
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
        pairs = completed * len(history)
        margin = points * pairs
        gap = abs(100 * (losses - gains) - margin)
        for start, numerator, denominator in sparse.BANDS:
            if completed >= start and denominator * gap <= numerator * margin:
                return 0, 0
        if self.variant in ("centered", "stable"):
            repeated, positive = (0, 0)
            if self.variant == "stable" and completed >= 2:
                repeated, positive = stable_counts(history, completed, points)
            i = int(100 * (losses + gains - completed * repeated) >= 2 * pairs)
            j = int(100 * (gains - completed * positive) >= pairs)
        else:
            discordant, positive = losses + gains, gains
            if self.variant in ("persistent", "budget"):
                discordant -= sum(max(0, abs(s) - 1) for s in history)
                positive -= sum(max(0, s - 1) for s in history)
            i, j = model(discordant, pairs), model(2 * positive, pairs)
        x, y = distances
        left = dp.CAP - completed
        a = self.passing[i][left][x] if prior is None or prior[0] else 0
        b = self.blocking[j][left][y] if prior is None or prior[1] else 0
        if (not a and y == dp.BINS) or (not b and x == dp.BINS):
            return 0, 0
        return a, b


@lru_cache(maxsize=8)
def _ladder(
    n: int, points: int, multiplier: int
) -> tuple[tuple[dp.Table, ...], tuple[dp.Table, ...]]:
    def solve(sign: int, prices: tuple[int, ...]) -> tuple[dp.Table, ...]:
        return tuple(
            dp.solve(n, points, sign, multiplier * price, per_thousand=d)
            for d, price in zip(MODELS, prices, strict=True)
        )

    return solve(1, PASS_PRICES), solve(-1, BLOCK_PRICES)


@lru_cache(maxsize=16)
def tables(n: int, points: int, variant: str = "centered") -> Policy:
    if (n, points) not in DESIGNS or variant not in VARIANTS:
        raise ValueError("unknown centered design")
    if variant in ("centered", "stable"):
        old = sparse.tables(n, points)
        passing, blocking = (old.rare_pass, old.passing), (old.rare_block, old.blocking)
        source = old.digest
        if variant == "stable":
            source = hash_record(
                dict(
                    raw=source,
                    persistent_at="2m",
                    first="1/3",
                    later="3/4",
                    table_adjustment="remove-stable-after-two",
                    futility=(100, 2, 3, 2, "1/2", "9/8"),
                )
            )
    else:
        scale = 2 if variant == "budget" else 1
        passing, blocking = _ladder(n, points, scale)
        source = hash_record(
            dict(
                models=MODELS,
                start=60,
                switch="geometric-ties-up",
                fees=(PASS_PRICES, BLOCK_PRICES),
                multiplier=scale,
            )
        )
    digest = hash_record(
        dict(
            version="centered/1",
            tasks=n,
            points=points,
            variant=variant,
            source=source,
            unit=dp.UNIT,
            bins=dp.BINS,
            resolution=dp.RESOLUTION,
            threshold=dp.TARGET,
            cap=dp.CAP,
            initial=sparse.INITIAL[n],
            bands=sparse.BANDS,
            k0=K0,
            floor="1/2",
            missing="bounds-zero-increment",
            passing=passing,
            blocking=blocking,
        )
    )
    return Policy(passing, blocking, variant, digest)


def registration(n: int, points: int) -> str:
    variant, limit = DESIGNS[n, points]
    return hash_record(dict(policy=tables(n, points, variant).digest, stop_after=limit))


def capped(
    history: Sequence[int], denominator: int, points: int, actions: tuple[int, int]
) -> tuple[int, int]:
    """Largest allowed common stakes on the 1/64 grid with a 1/2 factor floor."""
    n = len(history)
    total = sum(history)
    q = n * denominator
    up = n * max(history) - total
    down = total - n * min(history)
    p_base = q * (100 - points)
    b_base = q * (100 + points)
    return (
        min(actions[0], 32 * p_base // (p_base + 100 * up)),
        min(actions[1], 32 * b_base // (b_base + 100 * down)),
    )


def factor(
    history: Sequence[int],
    denominator: int,
    points: int,
    a: int,
    sign: int,
    differences: Sequence[int],
) -> tuple[int, int]:
    """Exact numerator and denominator. Group repeated integer factors."""
    if not a:
        return 1, 1
    n = len(history)
    q, total = n * denominator, sum(history)
    base = dp.UNIT * (100 - sign * points) * q
    product = 1
    for (s, d), count in Counter(zip(history, differences, strict=True)).items():
        y = 100 * (q * d - n * s + total) + points * q
        product *= (base + sign * a * y) ** count
    return product, base**n
