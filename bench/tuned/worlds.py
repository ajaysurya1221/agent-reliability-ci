"""Reconstructed scenario grid. Truth is the complete-data *loss* (old minus new)."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from functools import cached_property
from hashlib import sha256
from itertools import product
from math import exp
from random import Random
from typing import NamedTuple


@dataclass(frozen=True)
class Scenario:
    family: str
    tasks: int
    margin: F
    loss: F
    flaky: bool = False
    coupled: bool = False
    errors: F = F(0)

    @property
    def name(self) -> str:
        # Margin in points, loss in half-points and error rate in per mille.
        return (
            f"{self.family}-n{self.tasks}-m{int(self.margin * 100)}-l{int(self.loss * 200)}"
            f"-f{int(self.flaky)}-c{int(self.coupled)}-e{int(self.errors * 1000)}"
        )

    @property
    def replicates(self) -> int:
        if self.family == "primary":
            return 100_000 if self.loss == self.margin else 20_000
        if self.loss == self.margin and self.family in ("as-default", "infra-mcar"):
            return 10_000
        if self.loss == self.margin or self.family == "interval-boundary":
            return 20_000
        return 4_000

    @property
    def cap(self) -> int:
        """The single-look comparator's fixed horizon."""
        if self.family in ("as-default", "primary"):
            return 10
        return (400 + self.tasks - 1) // self.tasks

    @cached_property
    def profile(self) -> tuple[F, ...]:
        n = self.tasks
        if self.flaky:
            return tuple(F(1, 10) + F(4 * i, 5 * (n - 1)) for i in range(n))
        high = round(n * F(2, 5))
        low = round(n * F(3, 20))
        middle = n - high - low
        rates = tuple(F(1, 5) + F(7 * i, 10 * (middle - 1)) for i in range(middle))
        return (F(97, 100),) * high + (F(3, 100),) * low + rates

    def candidate(self, old: tuple[F, ...]) -> tuple[F, ...]:
        # Shocks multiply both arms by .6 on .2 of rounds. Scale the difference
        # before the shock so that its unconditional mean is still the stated loss.
        total = self.tasks * self.loss
        if self.family == "shock":
            total /= F(23, 25)
        if self.family == "concentrated":
            rates = list(old)
            for i in sorted(range(self.tasks), key=old.__getitem__, reverse=True):
                removed = min(total, rates[i])
                rates[i] -= removed
                total -= removed
            if total:
                raise ValueError("unreachable concentrated loss")
            return tuple(rates)
        if total < 0:
            return tuple(p - (1 - p) * total / (self.tasks - sum(old)) for p in old)
        return tuple(p * (1 - total / sum(old)) for p in old)

    def fresh_profile(self) -> tuple[F, ...]:
        if self.family != "drift":
            return self.profile
        # Multiply odds by exp(offset). A committed file keeps the unshifted rates.
        target = float(sum(self.profile) / self.tasks) + (0.08 if self.loss else -0.08)
        lo, hi = -10.0, 10.0
        for _ in range(55):
            mid = (lo + hi) / 2
            if (
                sum(1 / (1 + float((1 - p) / p) * exp(-mid)) for p in self.profile) / self.tasks
                < target
            ):
                lo = mid
            else:
                hi = mid
        return tuple(F(1 / (1 + float((1 - p) / p) * exp(-hi))) for p in self.profile)


def primary() -> list[Scenario]:
    return [
        Scenario("primary", n, F(m, 100), F(m * k, 100))
        for n, m, k in product((100, 200), (2, 3), (0, 1, 2))
    ]


def reference() -> list[Scenario]:
    """97 scenarios from the December 15 report, with documented reconstruction defaults."""
    rows: list[Scenario] = []
    for n in (20, 50):

        def add(
            family: str,
            losses: tuple[int, ...],
            *,
            margin: int = 20,
            errors: int = 0,
            flaky: bool = False,
            coupled: bool = False,
            n: int = n,
        ) -> None:
            for loss in losses:
                rows.append(
                    Scenario(
                        family, n, F(margin, 200), F(loss, 200), flaky, coupled, F(errors, 1000)
                    )
                )

        for flaky, coupled in product((False, True), repeat=2):
            add("core", (30, 20, 10, 0, -10), flaky=flaky, coupled=coupled)
        add("concentrated", (30, 20, 10))
        add("shock", (20, 10, 0))
        add("drift", (24, 0))
        for errors in (8, 30):
            add("infra", (24,), errors=errors)
        add("infra", (22,), errors=45)
        for errors in (5, 10, 20):
            add("infra-mcar", (20, 0), errors=errors)
        add("interval-boundary", (19,))
        if n == 50:
            add("margin5", (20, 10, 5, 0), margin=10)
            add("interval-boundary", (9,), margin=10)
    for size, m in product((100, 200), (4, 6)):
        rows.extend(
            Scenario("as-default", size, F(m, 200), F(loss, 200)) for loss in (2 * m, m, m // 2, 0)
        )
    return rows


def seed(stage: str, scenario: Scenario, index: int) -> int:
    """A per-replicate stream. Neither the cap nor the selected procedures enter it."""
    key = f"arci-tuned/1|{stage}|{scenario.name}|{index}"
    return int.from_bytes(sha256(key.encode("ascii")).digest(), "big")


class Round(NamedTuple):
    old: str
    new: str


class Sample(NamedTuple):
    rounds: tuple[Round, ...]
    committed: tuple[str, ...]


class Counts(NamedTuple):
    losses: int
    gains: int
    known_losses: int
    known_gains: int
    missing_both: int

    @property
    def errors(self) -> int:
        return self.known_losses + self.known_gains + self.missing_both


def counts(row: Round) -> Counts:
    """The untouched arm's observed bit narrows the range of a partial pair."""
    pairs = dict.fromkeys(product("01?", repeat=2), 0)
    for pair in zip(row.old, row.new, strict=True):
        pairs[pair] += 1
    return Counts(
        pairs["1", "0"],
        pairs["0", "1"],
        pairs["1", "?"] + pairs["?", "0"],
        pairs["0", "?"] + pairs["?", "1"],
        pairs["?", "?"],
    )


class World:
    """One uniform variate per pair, with the desired within-pair joint probabilities."""

    def __init__(self, s: Scenario) -> None:
        self.scenario = s
        old = s.fresh_profile()
        new = s.candidate(old)
        self.tables: list[list[tuple[float, float, float]]] = []
        for multiple in (F(1), F(3, 5)):
            table: list[tuple[float, float, float]] = []
            for x, y in zip(old, new, strict=True):
                p, q = x * multiple, y * multiple
                both = p * q if not s.coupled else (3 * p * q + 7 * min(p, q)) / 10
                table.append((float(both), float(p), float(p + q - both)))
            self.tables.append(table)
        self.mcar = float(s.errors) if s.family == "infra-mcar" else 0.0
        self.eligible = [F(1, 10) <= p <= F(95, 100) for p in old]
        self.mnar = 0.0
        if s.family == "infra":
            pool = sum(1 - p for p, eligible in zip(new, self.eligible, strict=True) if eligible)
            self.mnar = float(s.errors * s.tasks / pool)
            if self.mnar > 1:
                raise ValueError("not enough candidate failures for MNAR errors")

    def draw(self, stage: str, index: int, cap: int) -> Sample:
        s = self.scenario
        uniform = Random(seed(stage, s, index)).random
        committed: tuple[str, ...] = ()
        if s.family in ("as-default", "drift"):
            committed = tuple(
                "".join("1" if uniform() < p else "0" for p in s.profile) for _ in range(5)
            )
        rounds: list[Round] = []
        for _ in range(cap):
            shock = s.family == "shock" and uniform() < 0.2
            old: list[str] = []
            new: list[str] = []
            for i, (both, p, either) in enumerate(self.tables[int(shock)]):
                u = uniform()
                a = "1" if u < p else "0"
                b = "1" if u < both or p <= u < either else "0"
                if self.mcar:
                    if uniform() < self.mcar:
                        a = "?"
                    if uniform() < self.mcar:
                        b = "?"
                elif self.mnar and self.eligible[i] and b == "0" and uniform() < self.mnar:
                    b = "?"
                old.append(a)
                new.append(b)
            rounds.append(Round("".join(old), "".join(new)))
        return Sample(tuple(rounds), committed)
