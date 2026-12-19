"""Offline, positional, synthetic panels. No importer or production verdicts.

Task j always occupies position j in each one-based, complete round. The
caller supplies independent fresh latent pairs with stable task laws.
A registration digest records the mathematical design, not the provenance
of a source or whether somebody tried multiple campaigns.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt
from typing import ClassVar, Literal

from .terminal import LEVEL, hinge_threshold, simplex_pvalue

Method = Literal["released", "c1", "c2", "terminal", "hinge", "simplex"]
Label = Literal["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"]
FIXED = ("terminal", "hinge", "simplex")
DEFAULT = (Fraction(1, 4), Fraction(1, 2))
THRESHOLD = 1 / LEVEL


def _rational(value: object) -> bool:
    return isinstance(value, Fraction)


@dataclass(frozen=True)
class Design:
    tasks: int
    rounds: int
    margin: Fraction
    pilot: Fraction
    method: Method
    max_errors: int = 0

    def __post_init__(self) -> None:
        if any(type(n) is not int or n < 1 for n in (self.tasks, self.rounds)):
            raise ValueError("tasks and rounds must be positive integers")
        if not _rational(self.margin) or not 0 < self.margin < 1:
            raise ValueError("margin must be a Fraction strictly between zero and one")
        if not _rational(self.pilot) or not 0 <= self.pilot <= 1:
            raise ValueError("pilot disagreement must be a Fraction in [0,1]")
        if self.method not in (*FIXED, "released", "c1", "c2"):
            raise ValueError("unknown method")
        if type(self.max_errors) is not int or not 0 <= self.max_errors <= self.n:
            raise ValueError("invalid error tolerance")

    @property
    def n(self) -> int:
        return self.tasks * self.rounds

    def stake(self, disagreement: Fraction) -> Fraction:
        """C1 design heuristic, also used as the starting stake for C2.

        Use 7.38 as a fixed approximation to 2 log 40. The variance proxy is
        disagreement minus squared margin, floored at the boundary's smallest
        possible variance. Guess quality affects power, not test validity.
        """
        variance = max(disagreement, self.margin) - self.margin**2
        square = Fraction(369, 50 * self.n) * (64 * (1 - self.margin)) ** 2 / variance
        k = isqrt(square.numerator // square.denominator)
        return Fraction(max(1, min(63, k)), 64)

    @property
    def digest(self) -> str:
        fields = [
            "audit-exact/1",
            self.method,
            self.tasks,
            self.rounds,
            str(self.margin),
            str(self.pilot),
            self.max_errors,
            str(LEVEL),
            str(self.stake(self.pilot)),
        ]
        return hashlib.sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class Round:
    number: int
    differences: tuple[int | None, ...]

    def validate(self, number: int, tasks: int) -> None:
        if type(self.number) is not int or self.number != number:
            raise ValueError("rounds must be numbered from one in order")
        if type(self.differences) is not tuple or len(self.differences) != tasks:
            raise ValueError("incomplete or malformed task roster")
        if any(d is not None and (type(d) is not int or abs(d) > 1) for d in self.differences):
            raise ValueError("differences must be -1, 0, 1 or None")


@dataclass(frozen=True)
class Look:
    round: int
    stakes: tuple[Fraction, ...]
    # Wealth for product rules, p-values for the simplex rule.
    pass_value: Fraction
    block_value: Fraction
    pass_hit: bool
    block_hit: bool
    errors: int
    label: Label


@dataclass(frozen=True)
class Result:
    design: Design
    looks: tuple[Look, ...]
    qualified: ClassVar[bool] = False
    live_authorized: ClassVar[bool] = False
    eligible_for_ci: ClassVar[bool] = False

    @property
    def last(self) -> Look:
        return self.looks[-1]


def _multiplier(row: Round, q: Fraction, t: Fraction, sign: int) -> Fraction:
    # Test change <= t for sign +1, change >= t for sign -1.
    # Missing grades always contribute the worst directional factor.
    slope = sign * q / (1 + sign * t)
    return (
        (1 - q) ** row.differences.count(None)
        * (1 + slope * (-1 - t)) ** row.differences.count(-1)
        * (1 - slope * t) ** row.differences.count(0)
        * (1 + slope * (1 - t)) ** row.differences.count(1)
    )


def _side(
    design: Design, sign: int, products: list[Fraction], increments: list[Fraction]
) -> tuple[Fraction, bool]:
    if design.method == "simplex":
        # One independent complete-round multiplier per observation, never
        # cumulative wealth. AM-GM bounds each latent expectation by one.
        # Even dependent missingness can only increase this p-value pointwise.
        value = simplex_pvalue(tuple(increments))
        return value, value <= LEVEL
    wealth = sum(products, Fraction(0)) / len(products)
    if design.method == "hinge":
        p = (1 - sign * design.margin) / 2
        critical = hinge_threshold(design.n, p, design.stake(design.pilot))
        return wealth, wealth > critical
    return wealth, wealth >= THRESHOLD


def _look(
    design: Design,
    number: int,
    stakes: tuple[Fraction, ...],
    errors: int,
    passing: tuple[Fraction, bool],
    blocking: tuple[Fraction, bool],
) -> Look:
    p, ph = passing
    b, bh = blocking
    label: Label
    if errors > design.max_errors:
        label = "ERROR"
    elif ph and bh:
        # Independently merged directions may both signal on different
        # extreme rounds. Neither assertion is made in that case.
        if design.method != "simplex":
            raise ArithmeticError("simultaneous product crossing")
        label = "INCONCLUSIVE"
    elif ph:
        label = "PASS"
    elif bh:
        label = "BLOCK"
    else:
        label = "INCONCLUSIVE"
    return Look(number, stakes, p, b, ph, bh, errors, label)


def _replay(design: Design, panel: tuple[Round, ...]) -> Result:
    if type(panel) is not tuple or not 1 <= len(panel) <= design.rounds:
        raise ValueError("require at least one round and no more than the registered cap")
    if design.method in FIXED and len(panel) != design.rounds:
        raise ValueError("require the exact precommitted horizon")
    for i, row in enumerate(panel, 1):
        row.validate(i, design.tasks)

    stakes = DEFAULT if design.method == "released" else (design.stake(design.pilot),)
    p = [Fraction(1)] * len(stakes)
    b = p.copy()
    pass_factors: list[Fraction] = []
    block_factors: list[Fraction] = []
    errors = discordant = 0
    looks: list[Look] = []
    for row in panel:
        if design.method == "c2":
            # One round of pilot pseudo-observations. Only previous complete
            # rounds affect this round's shared stake.
            rate = (design.tasks * design.pilot + discordant) / (design.tasks * row.number)
            stakes = (design.stake(rate),)
        for j, q in enumerate(stakes):
            pf = _multiplier(row, q, -design.margin, 1)
            bf = _multiplier(row, q, -design.margin, -1)
            if design.method == "simplex":
                pass_factors.append(pf)
                block_factors.append(bf)
            else:
                p[j] *= pf
                b[j] *= bf
        errors += row.differences.count(None)
        discordant += design.tasks - row.differences.count(0)
        if design.method in FIXED and row.number < design.rounds:
            continue
        look = _look(
            design,
            row.number,
            stakes,
            errors,
            _side(design, 1, p, pass_factors),
            _side(design, -1, b, block_factors),
        )
        looks.append(look)
        if look.label != "INCONCLUSIVE":
            break
    return Result(design, tuple(looks))


class Session:
    """Single-use local guard. It cannot prevent a caller starting another session."""

    def __init__(self, design: Design) -> None:
        self._design = design
        self._spent = False

    def finish(self, panel: tuple[Round, ...]) -> Result:
        if self._spent:
            raise RuntimeError("a session cannot be rescored")
        self._spent = True
        return _replay(self._design, panel)


def lower_change(design: Design, panel: tuple[Round, ...], *, denominator: int = 10000) -> Fraction:
    """C12: conservative 97.5% running lower bound on candidate minus baseline.

    Invert exactly the PASS bets through the first stop. The stake path does
    not depend on the candidate change t. Each factor is nonincreasing in t,
    so a bound above the truth implies a crossing at the truth. One grid,
    one direction, no retuning. Include the registered boundary even off-grid.
    """
    if design.method in FIXED:
        raise ValueError("no anytime bound for a single-look rule")
    if type(denominator) is not int or denominator < 1:
        raise ValueError("grid denominator must be a positive integer")
    replay = _replay(design, panel)
    if replay.last.label == "ERROR":
        raise ValueError("no bound for a failed campaign")

    def crossed(t: Fraction) -> bool:
        products = [Fraction(1)] * len(replay.last.stakes)
        for row, look in zip(panel[: replay.last.round], replay.looks, strict=True):
            for j, q in enumerate(look.stakes):
                products[j] *= _multiplier(row, q, t, 1)
            if sum(products, Fraction(0)) >= THRESHOLD * len(products):
                return True
        return False

    lo, hi = -denominator, denominator
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if crossed(Fraction(mid, denominator)):
            lo = mid
        else:
            hi = mid
    bound = Fraction(lo, denominator)
    if replay.last.pass_hit:
        bound = max(bound, -design.margin)
    return bound
