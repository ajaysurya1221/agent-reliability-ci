"""Chooses the bets of the random-cases rule: which cases to draw, and what to stake on them.

Nothing here can break the error limit: case_accounts.py checks and pays every bet. This file only
decides how fast a verdict comes. It keeps six guesses about the change and learns from the results
which of them fits, and how each case behaves:

- nothing changed, some cases are broken now, or many cases became a little worse,
- each of them with the old results at face value, or as if they could belong to any other case.

For PASS it bets as if the first guess were true, for BLOCK as if one of the others were. It draws a
case more often if its results are less certain, because only these can move a balance much.

The numbers are floats, but only with operations that give the same bits on every computer (see
case_numbers.py). They are part of the format arci-change/11: another way to choose the bets would
need another format, because arci change-report proposes them again from the results.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from math import fsum, sqrt
from operator import mul
from typing import NamedTuple

from arci.case_accounts import SCALE, Pair, Plan, Tickets
from arci.case_numbers import exp, log, log1p, power

# How often a case passes: almost never, in ten steps, or almost always.
_RATES = (0.00005, *((i + 0.5) / 10 for i in range(10)), 0.99995)
_FIRST_GUESS = (0.18, *(0.034,) * 10, 0.48)
_KINDS = (0.5, 0.34, 0.16)  # nothing changed, broken cases, many cases a little worse
_TRUST = (0.87, 0.13)  # the old results belong to their case, or could belong to any
_GUESSES = len(_KINDS) * len(_TRUST)
_NOTHING = len(_TRUST)  # so many guesses, the first ones, say that nothing changed
_MOST_OLD = 10  # more old results of one case than this count as this many
_FLOOR = 0.00008  # no result of a pair is ever believed to be less likely than this

Law = tuple[float, float, float, float]  # chances of the results, at 2 * old + new
_Row = tuple[float, float, float]  # share of the cases, chance of a lost and of a won pair


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return fsum(map(mul, a, b))


def _clip(x: float, low: float, high: float) -> float:
    return low if x < low else high if x > high else x


def _shares(scores: Sequence[float]) -> list[float]:
    """The chances of guesses with these log scores."""
    best = max(scores)
    values = [exp(x - best) for x in scores]
    total = fsum(values)
    return [v / total for v in values]


def _old_record(passes: int, runs: int) -> tuple[int, int]:
    """Limits how much old results count. This also bounds the work for each case."""
    if runs <= _MOST_OLD:
        return passes, runs
    return (2 * _MOST_OLD * passes + runs) // (2 * runs), _MOST_OLD


class _Guess(NamedTuple):
    """What one guess says about a case: possible laws of a pair, and how likely each one is."""

    laws: tuple[Law, ...]
    start: dict[tuple[int, int], list[float]]  # by the old record of the case


def _guesses(records: Counter[tuple[int, int]], margin: float) -> list[_Guess]:
    likely = {(a, n): [power(p, a) * power(1 - p, n - a) for p in _RATES] for a, n in records if n}
    # How often the pass rates occur in this suite, learned from the old results.
    prior = list(_FIRST_GUESS)
    for _ in range(48):
        mass = [[0.055] for _ in _RATES]
        for key, chance in likely.items():
            weights = list(map(mul, prior, chance))
            share = records[key] / fsum(weights)
            for column, w in zip(mass, weights, strict=True):
                column.append(share * w)
        sums = [fsum(column) for column in mass]
        total = fsum(sums)
        prior = [v / total for v in sums]

    def worse(p: float, odds: float) -> float:
        return p / (p + odds * (1 - p)) if 0.001 < p < 0.999 else p

    # The odds that make every case a little worse until the loss is twice the margin.
    low, high = 1.0, 50.0
    for _ in range(22):
        odds = (low + high) / 2
        if fsum(w * (p - worse(p, odds)) for w, p in zip(prior, _RATES, strict=True)) < 2 * margin:
            low = odds
        else:
            high = odds
    # The chance that a case is broken. Cases that pass more often lose more.
    rate = 2 * margin / fsum(w * power(p, 7) for w, p in zip(prior, _RATES, strict=True))
    broken = [_clip(rate * power(p, 6), 1e-7, 0.85) for p in _RATES]

    found: list[_Guess] = []
    for kind in range(len(_KINDS)):
        shapes: list[tuple[int, float, float, float]] = []  # place in the grid, chance, old, new
        for j, p in enumerate(_RATES):
            gone = broken[j] if kind == 1 else 0.0
            shapes.append((j, prior[j] * (1 - gone), p, worse(p, low) if kind == 2 else p))
            if gone:
                shapes.append((j, prior[j] * gone, p, _RATES[0]))
        laws = tuple(((1 - p) * (1 - q), (1 - p) * q, p * (1 - q), p * q) for _, _, p, q in shapes)
        for trusted in (True, False):
            start: dict[tuple[int, int], list[float]] = {}
            for key in records:
                chance = likely.get(key) if trusted else None
                weights = [w * (chance[j] if chance else 1.0) for j, w, _, _ in shapes]
                total = fsum(weights)
                start[key] = [w / total for w in weights]
            found.append(_Guess(laws, start))
    return found


class _Record:
    """What is known about a case. Cases with the same results share one."""

    __slots__ = ("key", "law", "state")

    def __init__(
        self,
        key: tuple[tuple[int, int], int, int, int],
        state: Sequence[list[float]],
        guesses: Sequence[_Guess],
    ) -> None:
        self.key = key
        self.state = state
        self.law: list[Law] = []
        for weights, guess in zip(state, guesses, strict=True):
            a, b, c, d = (_dot(weights, column) for column in zip(*guess.laws, strict=True))
            self.law.append((a, b, c, d))


def _best_stake(rows: Sequence[_Row], d: float) -> tuple[float, float]:
    """A good first stake for these laws, and the growth of the balance that it aims at."""
    left, right = 1e-8, 1.0
    average = target = 0.0
    for _ in range(17):
        target = sqrt(left * right)
        average = shift = 0.0
        for w, a, b in rows:
            low, high = 1e-10, 1.0e5
            g = c = 0.0
            for _ in range(18):
                g = sqrt(low * high)
                c = a / g - b / (g + 2)
                if log1p(c) + a * log(g / (g + 1)) + b * log1p(1 / (g + 1)) > target:
                    low = g
                else:
                    high = g
            average += w * g
            shift += w * ((g + 1) / (1 + c) - g)
        if shift > d:
            left = target
        else:
            right = target
    return d / (average + d), target


def _plans(rows: Sequence[tuple[float, list[Law]]], cases: int, margin: float) -> tuple[Plan, Plan]:
    """The stakes of both sides. They stay the same for the whole campaign."""
    same = [(w, law[0][2], law[0][1]) for w, law in rows]
    broken = [(w, law[_NOTHING][1], law[_NOTHING][2]) for w, law in rows]
    high, _ = _best_stake(same, 1 - margin)
    first, growth = _best_stake(broken, 1 + margin)
    # A broken case must be found first. This is the part of that work done at a typical verdict.
    learned = 1.7 / (1.7 + cases * growth)
    plans: list[Plan] = []
    for best in (high, first + learned * max(0.0, high - first)):
        stake = _clip(1.055 * best, min(0.65, margin), 0.965)
        stakes = (stake, 0.46 * stake, 0.12 * stake)
        whole = tuple(int(_clip(b * SCALE + 0.5, 1, SCALE - 1)) for b in stakes)
        plans.append(Plan(whole, (91, 7, 2)))
    return plans[0], plans[1]


def _draw_shares(rows: Sequence[_Row], target: float) -> list[float]:
    """About the best chances to draw the cases with if only one side mattered."""
    sizes = [w for w, _, _ in rows]
    g = [sqrt(max(1e-12, a + b - (a - b) * (a - b))) for _, a, b in rows]
    z = target / _dot(g, sizes)
    g = [v * z * (v * z + 0.025) / (v * z + 0.4) for v in g]
    z = target / _dot(g, sizes)
    for _ in range(5):
        for i, (_, a, b) in enumerate(rows):
            x = _clip(g[i] * z, 1e-10, 1e8)
            h = log1p(a / x - b / (x + 2)) + a * log(x / (x + 1)) + b * log1p(1 / (x + 1))
            g[i] = x * exp(0.64 * log(max(1e-18, h)))
        z = target / _dot(g, sizes)
    found: list[float] = []
    for v, (_, a, b) in zip(g, rows, strict=True):
        x = _clip(v * z, 1e-10, 1e8)
        found.append((x + 1) * exp(a * log(x / (x + 1)) + b * log1p(1 / (x + 1))))
    total = _dot(found, sizes)
    return [v / total for v in found]


def _cash_shares(rows: Sequence[_Row], chances: Sequence[float], target: float) -> list[float]:
    """How to spread the money that is not at stake, for these chances and one stake."""
    sizes = [w for w, _, _ in rows]
    mean = fsum(w * (1 + b - a) for w, a, b in rows)
    g: list[float] = []
    for r, (_, a, b) in zip(chances, rows, strict=True):
        z = r * (target + mean)
        g.append(max(1e-10, a * z, (1 - b) * z - 1, z - 1 + a - b))
    for _ in range(6):  # Newton steps with one multiplier for the common limit
        slope = intercept = 0.0
        work: list[tuple[float, float]] = []
        for x, r, (w, a, b) in zip(g, chances, rows, strict=True):
            h, j, k = 1 / x, 1 / (x + 1), 1 / (x + 2)
            f = a * h + (1 - a - b) * j + b * k
            inverse = 1 / (a * h * h + (1 - a - b) * j * j + b * k * k)
            t = inverse / r
            y = x + f * inverse
            slope += w * t
            intercept += w * y
            work.append((y, t))
        level = (intercept - target) / slope
        g = [
            _clip(y - level * t, max(1e-12, 0.15 * x), min(1.0e10, 5 * x + 0.005))
            for x, (y, t) in zip(g, work, strict=True)
        ]
    z = target / _dot(g, sizes)
    return [v * z for v in g]


def _tickets(values: Sequence[float]) -> tuple[int, ...]:
    return tuple(max(1, int(_clip(v, 0.0, 1e10) * SCALE + 0.5)) for v in values)


class Strategy:
    """Learns from the results and proposes the next tickets."""

    def __init__(self, margin: Fraction, old: Sequence[tuple[int, int]]) -> None:
        """old has the passes and the runs of the old version for each case."""
        if not any(runs for _, runs in old):
            raise ValueError("at least one old result is needed")
        records = [_old_record(passes, runs) for passes, runs in old]
        m = _clip(margin.numerator / margin.denominator, 0.00001, 0.99)
        self._cases = len(old)
        counted = Counter(records)
        self._guesses = _guesses(counted, m)
        self._score = [log(x * y) for x in _KINDS for y in _TRUST]
        self._known: dict[tuple[tuple[int, int], int, int, int], _Record] = {}
        for old_record in counted:
            key = (old_record, 0, 0, 0)
            state = [guess.start[old_record] for guess in self._guesses]
            self._known[key] = _Record(key, state, self._guesses)
        self._records = [self._known[old_record, 0, 0, 0] for old_record in records]
        rows = [(n / self._cases, self._known[key, 0, 0, 0].law) for key, n in counted.items()]
        self.plans = _plans(rows, self._cases, m)
        price = (1 - m, 1 + m)
        self._targets = [
            [_clip(d * ((SCALE - b) / b), 1.0e-5, 1.0e5) for b in plan.stakes]
            for d, plan in zip(price, self.plans, strict=True)
        ]

    def likely_law(self, case: int, point: float) -> Law:
        """A law that fits the old results of a case if nothing changed. For the plan's forecast.

        A point between 0 and 1 picks one of the possible laws, each as often as it is likely.
        """
        guess = self._guesses[0]
        for weight, law in zip(guess.start[self._records[case].key[0]], guess.laws, strict=True):
            point -= weight
            if point < 0:
                return law
        return guess.laws[-1]

    def propose(self) -> Tickets:
        """Tickets from all results so far. Cases with the same results form one group."""
        place: dict[int, int] = {}
        found: list[_Record] = []
        group: list[int] = []
        for record in self._records:
            g = place.setdefault(id(record), len(found))
            if g == len(found):
                found.append(record)
            group.append(g)
        counts = Counter(group)
        belief = _shares(self._score)
        same = fsum(belief[:_NOTHING])
        # Draw mostly for the side that is ahead.
        lead = power(same, 3) / (power(same, 3) + power(1 - same, 3))
        views = (_shares(self._score[:_NOTHING]), _shares(self._score[_NOTHING:]))
        rows: tuple[list[_Row], list[_Row]] = ([], [])
        for g, record in enumerate(found):
            for side, view in enumerate(views):
                laws = record.law[_NOTHING:] if side else record.law[:_NOTHING]
                loses = _dot(view, [law[2 - side] for law in laws])
                wins = _dot(view, [law[1 + side] for law in laws])
                rows[side].append(
                    (
                        counts[g] / self._cases,
                        _FLOOR + (1 - 3 * _FLOOR) * loses,
                        _FLOOR + (1 - 3 * _FLOOR) * wins,
                    )
                )
        shares = [
            _draw_shares(row, targets[0]) for row, targets in zip(rows, self._targets, strict=True)
        ]
        chances = [0.01 + 0.99 * (lead * x + (1 - lead) * y) for x, y in zip(*shares, strict=True)]
        cash = [
            _tickets(_cash_shares(row, chances, target))
            for row, targets in zip(rows, self._targets, strict=True)
            for target in targets
        ]
        return Tickets(tuple(group), _tickets(chances), tuple(cash))

    def observe(self, case: int, pair: Pair) -> None:
        """Learn from one pair. A lost pair says nothing about the case."""
        if pair is None:
            return
        old, new = pair
        result = 2 * old + new
        record = self._records[case]
        for i, law in enumerate(record.law):
            self._score[i] += log(law[result])
        old_record, a, b, n = record.key
        key = (old_record, a + old, b + new, n + 1)
        if key not in self._known:
            state = [
                [w * law[result] / seen[result] for w, law in zip(weights, guess.laws, strict=True)]
                for weights, seen, guess in zip(
                    record.state, record.law, self._guesses, strict=True
                )
            ]
            self._known[key] = _Record(key, state, self._guesses)
        self._records[case] = self._known[key]
