"""Two remaining pairs, 200 tasks and a two-point PASS margin. Development only.

A single deterministic action serves all six working laws. The posterior can
only see prior counts. Thresholds use integer capital. A final wager
with no modeled support retires. No draws, registered seeds or campaign results are read.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
from importlib import import_module
from typing import NamedTuple

from bench.frontier import control, payoff
from bench.frontier.design.reserve import floor
from bench.frontier.design.two_rounds import product
from bench.frontier.online import CANDIDATE
from bench.low_limits import Cell, atoms
from bench.v4 import cone_lp, reserve

DOMAIN = "arci-robust-lab/two-pair-mixture/1"
CELLS = tuple(Cell(p, 200, 2, q) for p in ("D", "B") for q in (2, 3, 5))
PASS = tuple(i for i, c in enumerate(CELLS) if c.quarters < 4)
UNIT = 1 << 64
DEN = UNIT**2
Point = tuple[int, int]
Weights = tuple[int, ...]
Prefix = tuple[Point, ...]


@cache
def law(cell: Cell) -> dict[Point, int]:
    """Sub-probability in units of 2^-64. Only round after exact convolution."""
    if cell not in CELLS:
        raise ValueError("unsupported working law")
    weights = {(0, 0): 1}
    den = 1
    for count, types in cell.types():
        base, table = atoms(count, types)
        den *= base
        mix: dict[Point, int] = defaultdict(int)
        for i, row in enumerate(table):
            for j, p in enumerate(row):
                if p:
                    for (loss, gain), mass in weights.items():
                        mix[i + loss, j + gain] += p * mass
        weights = dict(mix)
    if (
        sum(weights.values()) != den
        or sum((loss - g) * p for (loss, g), p in weights.items()) != cell.quarters * den
    ):
        raise ArithmeticError("invalid count distribution")
    out = {key: m * UNIT // den for key, m in weights.items() if m * UNIT >= den}
    if not 0 <= UNIT - sum(out.values()) < 20301:
        raise ArithmeticError("mass loss exceeds one tick per atom")
    return out


@cache
def support() -> dict[Point, Weights]:
    keys = sorted(set().union(*(law(c) for c in CELLS)))
    return {key: tuple(law(c).get(key, 0) for c in CELLS) for key in keys}


def check(point: Point) -> None:
    if len(point) != 2 or any(type(i) is not int or i < 0 for i in point) or sum(point) > 200:
        raise ValueError("invalid counts")


def update(weights: Weights, point: Point) -> Weights:
    """Use lower-rounded likelihoods. Zero weights decline the overlay."""
    check(point)
    mass = support().get(point, (0,) * len(CELLS))
    return tuple(a * b for a, b in zip(weights, mass, strict=True))


def posterior(prefix: Prefix) -> Weights:
    if not 7 <= len(prefix) <= 18:
        raise ValueError("exactly two remaining pairs required for a 9..20 deadline")
    weights = (1,) * len(CELLS)
    for point in prefix:
        weights = update(weights, point)
    return weights


class Event(NamedTuple):
    cost: F
    u: int
    v: int
    bound: int
    hits: Weights


@cache
def events() -> tuple[Event, ...]:
    """Use exactly the registered binary terminal menu, with rational prices."""
    out: list[Event] = []
    for u, v, b, factor in control.final_menu(200, 2, 0, True):
        hits = tuple(
            sum(p for (loss, g), p in law(c).items() if u * loss + v * g <= b) for c in CELLS
        )
        out.append(Event(1 / factor, u, v, b, hits))
    return tuple(sorted(out))


@dataclass(frozen=True)
class Action:
    name: str
    opening: F
    stake: int
    table: payoff.Payoff | None
    cushion: F = field(init=False)

    def __post_init__(self) -> None:
        if type(self.opening) is not F or not 0 < self.opening < 1:
            raise ValueError("require exact normalized capital")
        if type(self.stake) is not int or not 0 <= self.stake < 64:
            raise ValueError("invalid common stake")
        t = self.table
        if t is None:
            object.__setattr__(self, "cushion", F(0))
            return
        if self.stake != 0 or t.direction != "pass" or t.mean != 4 or len(t.rows) != 201:
            raise ValueError("wrong PASS opportunity")
        paid = reserve.Purchase(self.opening, t)
        object.__setattr__(self, "cushion", floor(t, paid.wealth))

    def capital(self, point: Point) -> Point:
        """Return exact next numerator and denominator, before checking crossing."""
        check(point)
        if self.table is None:
            u, v = product("pass", self.stake, *point)
            return self.opening.numerator * u, self.opening.denominator * v
        t = self.cushion
        x, y = t.numerator, t.denominator
        loss, gain = point
        value = self.table.rows[gain][loss]
        return x * self.table.scale + (y - x) * value, y * self.table.scale


def tables(weights: Weights, wealth: F) -> Iterator[tuple[str, payoff.Payoff]]:
    np = import_module("numpy")
    total = sum(weights[k] for k in PASS)
    if not total:
        return
    fit = np.zeros((201, 201))
    for point, mass in support().items():
        fit[point] = sum(weights[k] * mass[k] for k in PASS) / (total * UNIT)
    for exponent in (0.35, 0.7, 1.0):
        yield f"mixture-LP-{exponent}", cone_lp.propose("pass", fit, wealth, exponent)
    for cut, factor in payoff.levels(200, 2, "pass"):
        if 1 / factor - F(1, 1 << 48) < wealth:
            table = payoff.terminal(200, 2, "pass", cut)
            if table.normalizer <= wealth:
                yield f"RESERVE-{cut}", table


class Score(NamedTuple):
    name: str
    hit: Weights
    extra: Weights
    utility: int


def affordable(x: int, y: int, costs: list[F]) -> int:
    """Number of terminal events affordable before seeing the final pair."""
    if not 0 <= x < y:
        raise ValueError("expected subthreshold wealth")
    lo, hi = 0, len(costs)
    while lo < hi:
        mid = (lo + hi) // 2
        c = costs[mid]
        if c.numerator * y <= c.denominator * x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def score(action: Action, weights: Weights, fee: int, table: dict[Point, tuple[int, ...]]) -> Score:
    hit = [0] * len(CELLS)
    extra = [0] * len(CELLS)
    costs = [v.cost for v in events()]
    for point, mass in support().items():
        x, y = action.capital(point)
        if x >= y:
            for i, p in enumerate(mass):
                hit[i] += p * UNIT
            continue
        choice = table[point][affordable(x, y, costs)]
        if choice < 0:
            continue
        event = events()[choice]
        for i, p in enumerate(mass):
            hit[i] += p * event.hits[i]
            extra[i] += p
    gain = sum(weights[i] * hit[i] for i in PASS)
    cost = sum(w * (UNIT + p) for w, p in zip(weights, extra, strict=True))
    return Score(action.name, tuple(hit), tuple(extra), 10000 * gain - fee * UNIT * cost)


def continuation(weights: Weights, point: Point, fee: int) -> tuple[int, ...]:
    """Best terminal event or retirement at each number of affordable prices."""
    post = update(weights, point)
    best = 0
    choices = [-1]
    for i, event in enumerate(events()):
        value = 10000 * sum(post[k] * event.hits[k] for k in PASS) - fee * UNIT * sum(post)
        if value > best:
            best = value
            choices.append(i)
        else:
            choices.append(choices[-1])
    return tuple(choices)


def error_ticks(i: int) -> int:
    return 2 * UNIT * (UNIT - sum(law(CELLS[i]).values()))


def protects(new: Score, base: Score, *, adverse: bool = False) -> bool:
    """Require strict evidence of no PASS power loss on all four modeled alternatives."""
    if adverse and any(
        new.hit[k] + error_ticks(k) > base.hit[k] for k in range(len(CELLS)) if k not in PASS
    ):
        return False
    return all(new.hit[k] >= base.hit[k] + error_ticks(k) for k in PASS)


def analyze(prefix: Prefix, wealth: F) -> dict[str, object]:
    if type(wealth) is not F or not 0 < wealth < 1:
        raise ValueError("require exact normalized capital")
    weights = posterior(prefix)
    if not sum(weights[k] for k in PASS):
        raise ValueError("no modeled PASS support, leave prior rule alone")
    fee = control.prices(CANDIDATE)[len(prefix) + 2]
    terminal = {point: continuation(weights, point, fee) for point in support()}

    def rank(a: Action) -> Score:
        return score(a, weights, fee, terminal)

    base = max(
        (rank(Action(f"product-{i}", wealth, i, None)) for i in range(64)), key=lambda a: a.utility
    )
    alternatives = [base]
    digest = sha256(DOMAIN.encode())
    for name, table in tables(weights, wealth):
        digest.update(table.digest.encode())
        alternatives.append(rank(Action(name, wealth, 0, table)))
    best = max(alternatives, key=lambda a: a.utility)
    safe = max([base, *(a for a in alternatives[1:] if protects(a, base))], key=lambda a: a.utility)

    strict = max(
        [base, *(a for a in alternatives[1:] if protects(a, base, adverse=True))],
        key=lambda a: a.utility,
    )

    def summarize(a: Score) -> dict[str, object]:
        return dict(
            action=a.name,
            would_retire=a.utility <= 0,
            value=a.utility / (10000 * DEN * sum(weights)),
            cells={
                cell.key: dict(
                    crossing=a.hit[i] / DEN,
                    mass_gap_ticks=error_ticks(i),
                    score_ticks=a.hit[i],
                    pair_ticks=a.extra[i],
                    extra_pairs=1 + a.extra[i] / UNIT,
                    delta_pp=100 * (a.hit[i] - base.hit[i]) / DEN,
                )
                for i, cell in enumerate(CELLS)
            },
        )

    return dict(
        opening=str(wealth),
        prefix=prefix,
        fee=fee,
        menu_sha256=digest.hexdigest(),
        baseline=summarize(base),
        unrestricted=summarize(best),
        protected=summarize(safe),
        adverse_guard=summarize(strict),
    )


def main() -> None:
    rows = [
        analyze(prefix, F(1, k)) for prefix in (((3, 0),) * 7, ((5, 2),) * 7) for k in (4, 8, 16)
    ]
    print(
        json.dumps(
            dict(
                stage="analytic-development",
                domain=DOMAIN,
                qualified=False,
                live_authorized=False,
                rows=rows,
            ),
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
