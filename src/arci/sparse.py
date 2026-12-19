"""Predictable two-regime bets for low-disagreement complete-round gates."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from arci import bellman as dp
from arci.hashing import hash_record

# Continuation costs per 10,000 units of reward, PASS then BLOCK, for
# each of two no-change disagreement models (6% and 1%, respectively).
PRICES = {
    (100, 2): (585, 440, 100, 50),
    (100, 3): (5, 500, 50, 10),
    (200, 2): (20, 290, 10, 10),
    (200, 3): (1, 10, 10, 10),
}
# Keep more capital in reserve at n=200. The unbet portion is discarded,
# so a crossing at 40 remains at least as stringent in each direction.
INITIAL = {100: ((1, 1), (1, 1)), 200: ((5, 9), (4, 5))}
# Once t rounds are complete, retire both sides inside this fraction
# of the registered margin. Check the wider, later band first.
BANDS = ((8, 1, 4), (6, 3, 20))


@dataclass(frozen=True)
class Policy:
    passing: dp.Table
    blocking: dp.Table
    rare_pass: dp.Table
    rare_block: dp.Table
    digest: str

    def actions(
        self,
        *,
        pairs: int,
        points: int,
        completed: int,
        losses: int,
        gains: int,
        prior: tuple[int, int] | None,
        distances: tuple[int, int],
    ) -> tuple[int, int]:
        """All inputs refer to the prefix before the next wager."""
        margin = pairs * points
        gap = abs(100 * (losses - gains) - margin)
        for start, numerator, denominator in BANDS:
            if completed >= start and denominator * gap <= numerator * margin:
                return 0, 0

        # A regression can add losses by itself. Use the opposite counts
        # for the BLOCK model so a true regression need not imply high noise.
        p = self.rare_pass if 100 * (losses + gains) < 2 * pairs else self.passing
        b = self.rare_block if 100 * gains < pairs else self.blocking
        left = dp.CAP - completed
        x, y = distances
        a = p[left][x] if prior is None or prior[0] else 0
        z = b[left][y] if prior is None or prior[1] else 0
        if (not a and y == dp.BINS) or (not z and x == dp.BINS):
            return 0, 0
        return a, z


@lru_cache(maxsize=4)
def tables(n: int, points: int) -> Policy:
    prices = PRICES[n, points]
    passing, blocking, rare_pass, rare_block = (
        dp.solve(n, points, sign, price, disagreement=d)
        for (sign, d), price in zip(((1, 6), (-1, 6), (1, 1), (-1, 1)), prices, strict=True)
    )
    digest = hash_record(
        dict(
            policy="sparse/1",
            tasks=n,
            points=points,
            prices=prices,
            initial=INITIAL[n],
            bands=BANDS,
            cap=dp.CAP,
            resolution=dp.RESOLUTION,
            bins=dp.BINS,
            unit=dp.UNIT,
            threshold=dp.TARGET,
            passing=passing,
            blocking=blocking,
            rare_pass=rare_pass,
            rare_block=rare_block,
        )
    )
    return Policy(passing, blocking, rare_pass, rare_block, digest)
