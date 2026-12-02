"""Prospective paired simulation specified in SPEC.md. All round numbers are one-based."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import sys
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from functools import cache, partial
from pathlib import Path
from statistics import NormalDist
from typing import TypeVar

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.float64]
Ints = NDArray[np.int32]
Bools = NDArray[np.bool_]
BLOCK_SIZE = 10_000
MAX_R = 150
TASKS = 12
MUS = (-300, -200, -110, -100, -90, 0, 100)
SHARES = (0, 5, 20, 50, 100)
GUESSES = (5, 20, 50)
TUNED = ("F", "P4", "O4")
RIVALS = (*TUNED, "B4")
ARCI = ("A0", "A1", "A2")
DESIGNS = (*RIVALS, *ARCI)
PASS, INCONCLUSIVE, BLOCK = 1, 0, -1
REGISTERED = {"calibrate": 100_000, "plan": 20_000, "audit": 200_000, "evaluate": 20_000}
AUDIT_ALPHA = 0.05 / 420
CRITICAL = NormalDist().inv_cdf(1 - 0.05 / 144)


@dataclass(frozen=True)
class Truth:
    mu: int  # units of 1/1000
    s: int  # units of 1/100
    layout: str

    @property
    def key(self) -> str:
        return f"mu={self.mu}|s={self.s}|{self.layout}"

    @property
    def right(self) -> int:
        return PASS if self.mu > -100 else BLOCK if self.mu < -100 else INCONCLUSIVE

    def thresholds(self) -> tuple[Ints, Ints]:
        mu, s = self.mu / 1000, self.s / 100
        q = abs(mu) + (1 - abs(mu)) * s
        minus, plus = (q - mu) / 2, (q + mu) / 2
        low_minus, low_plus = minus, plus
        if self.layout == "split":
            low_minus = 2 * min(minus, 0.5)
            low_tie = 2 * min(1 - q, 0.5 - low_minus / 2)
            low_plus = 1 - low_minus - low_tie
        minus_counts = (round(100_000 * low_minus), round(100_000 * (2 * minus - low_minus)))
        plus_counts = (round(100_000 * low_plus), round(100_000 * (2 * plus - low_plus)))
        return (
            np.repeat(np.array(minus_counts, dtype=np.int32), 6),
            100_000 - np.repeat(np.array(plus_counts, dtype=np.int32), 6),
        )


TRUTHS = tuple(Truth(*args) for args in itertools.product(MUS, SHARES, ("same", "split")))
BOUNDARY = tuple(t for t in TRUTHS if t.mu == -100)
PLANNING = tuple(t for t in TRUTHS if t.layout == "same" and t.s in GUESSES and t.mu in (0, -200))


def generator(phase: str, truth: Truth, block: int) -> np.random.Generator:
    digest = hashlib.sha256(f"forward-3|{phase}|{truth.key}|{block}".encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(digest[:16], "big")))


def draw_counts(phase: str, truth: Truth, block: int, cap: int) -> tuple[Ints, Ints]:
    draws = generator(phase, truth, block).integers(
        0, 100_000, size=(BLOCK_SIZE, MAX_R, TASKS), dtype=np.int32
    )
    draws = draws[:, :cap]
    low, high = truth.thresholds()

    # Round-major contiguous storage makes every subsequent look a contiguous vector.
    def cumulative(mask: Bools) -> Ints:
        counts = np.sum(mask, axis=2, dtype=np.int32).T.copy()
        np.cumsum(counts, axis=0, dtype=np.int32, out=counts)
        return counts

    return cumulative(draws < low), cumulative(draws >= high)


def auxiliary_draws(
    phase: str, truth: Truth, block: int, minus: Ints, plus: Ints
) -> tuple[Floats, Ints]:
    """Draw once in stream-major order. Every candidate cap uses the same prefix."""
    u = generator(f"u|{phase}", truth, block).random(BLOCK_SIZE)
    untied = minus + plus
    ties = np.empty((untied.shape[1], len(untied)), dtype=np.int64)
    ties[:, 0] = TASKS - untied[0]
    ties[:, 1:] = (TASKS - (untied[1:] - untied[:-1])).T
    flips = generator(f"tie|{phase}", truth, block).binomial(ties, 0.5)
    yes = plus + np.cumsum(flips.T, axis=0, dtype=np.int32)
    return u, yes


def tango(minus: Ints, ties: Ints, plus: Ints) -> Floats:
    n = minus + ties + plus
    d, q = (plus - minus) / n, (plus + minus) / n
    b = -0.1
    linear = q + d * b
    constant = d * b - (1 - q) * b**2
    fitted = np.clip((linear + np.sqrt(np.maximum(0, linear**2 - 4 * constant))) / 2, 0.1, 1)
    return np.round(np.sqrt(n.astype(np.float64)) * (d - b) / np.sqrt(fitted - b**2), 9)


def scores(minus: Ints, plus: Ints) -> Floats:
    n = TASKS * np.arange(1, len(minus) + 1, dtype=np.int32)[:, None]
    return tango(minus, n - minus - plus, plus)


@cache
def looks(design: str, size: int) -> tuple[int, ...]:
    if design == "F":
        return (size,)
    return tuple(sorted({(j * size + 3) // 4 for j in range(1, 5)}))


@cache
def blind_cutoff(size: int) -> float:
    return NormalDist().inv_cdf(1 - 0.025 / len(looks("B4", size)))


def shaped(z: Floats, design: str, size: int) -> Iterable[tuple[int, Floats]]:
    for r in looks(design, size):
        row = z[r - 1]
        if design == "O4":
            row = row / (1 / math.sqrt(r / size))
        yield r, row


@dataclass(frozen=True)
class Plan:
    design: str
    guess: int
    marked: bool

    @property
    def key(self) -> str:
        return f"{self.design}|s={self.guess}"


@dataclass(frozen=True)
class RivalPlan(Plan):
    R: int
    c_plus: float
    c_minus: float


@dataclass(frozen=True)
class ArciPlan(Plan):
    cap: int
    bar: int
    k_plus: int | None
    k_minus: int | None


@dataclass
class Stops:
    verdict: Ints
    rounds: Ints


def rival(z: Floats, design: str, size: int, cutoffs: Sequence[float] | Floats) -> Stops:
    verdict = np.zeros(z.shape[1], dtype=np.int32)
    rounds = np.full(z.shape[1], size, dtype=np.int32)
    for r, row in shaped(z, design, size):
        active = verdict == INCONCLUSIVE
        passed = active & (row > cutoffs[0])
        blocked = active & ~passed & (-row > cutoffs[1])
        verdict[passed], verdict[blocked] = PASS, BLOCK
        rounds[passed | blocked] = r
    return Stops(verdict, rounds)


def factors(direction: int, stake: Fraction) -> tuple[Fraction, Fraction, Fraction]:
    one = Fraction(1)
    if direction == PASS:
        return one - stake, one + stake / 9, one + 11 * stake / 9
    return one + 9 * stake / 11, one - stake / 11, one - stake


FACTORS = {d: tuple(factors(d, Fraction(1, denom)) for denom in (4, 2)) for d in (PASS, BLOCK)}
LOGS = {d: [tuple(map(math.log, fs)) for fs in stakes] for d, stakes in FACTORS.items()}


def log_evidence(direction: int, m: Ints, t: Ints, p: Ints) -> Floats:
    a, b = LOGS[direction]
    first = m * a[0] + t * a[1] + p * a[2]
    second = m * b[0] + t * b[1] + p * b[2]
    return np.logaddexp(first, second) - math.log(2)


@cache
def exact_crossing(direction: int, m: int, t: int, p: int, bar: int) -> bool:
    return sum(a**m * b**t * c**p for a, b, c in FACTORS[direction]) >= 2 * bar


def crossing(
    evidence: Floats, direction: int, m: Ints, t: Ints, p: Ints, bar: int
) -> tuple[Bools, Bools]:
    threshold = math.log(bar)
    crossed = evidence >= threshold
    near = np.abs(evidence - threshold) <= 1e-9
    for i in np.flatnonzero(near):
        crossed[i] = exact_crossing(direction, int(m[i]), int(t[i]), int(p[i]), bar)
    return crossed, near


def a1_final(w_plus: Floats, w_minus: Floats, u: Floats) -> Ints:
    decisive = np.maximum(w_plus, w_minus) >= 40 * u
    return np.where(decisive, np.where(w_plus >= w_minus, PASS, BLOCK), INCONCLUSIVE).astype(
        np.int32
    )


@cache
def critical_counts(n: int) -> tuple[int | None, int | None]:
    """Walk the exact masses of Bin(n, 9/20), in units of 20**(-n)."""
    denominator = 20**n
    mass = 11**n
    lower = 0
    k_minus = None
    for k in range(n + 1):
        # lower sums i < k, so denominator - lower includes k.
        if 20 * k >= 9 * n + 20 and 80 * (denominator - lower) <= denominator:
            return k, k_minus
        lower += mass
        if 20 * k <= 9 * n - 20 and 80 * lower <= denominator:
            k_minus = k
        mass = mass * (n - k) * 9 // ((k + 1) * 11)
    return None, k_minus


def a2_final(yes: Ints, n: int) -> Ints:
    k_plus, k_minus = critical_counts(n)
    verdict = np.zeros_like(yes)
    if k_plus is not None:
        verdict[yes >= k_plus] = PASS
    if k_minus is not None:
        verdict[yes <= k_minus] = BLOCK
    return verdict


def arci(
    minus: Ints, plus: Ints, u: Floats, yes: Ints, caps: dict[str, set[int]]
) -> Iterable[tuple[str, int, Stops, int]]:
    """Yield cap-specific verdicts. Only regular bar crossings persist to later rounds."""
    for bar, designs in ((40, ("A0", "A1")), (80, ("A2",))):
        last = max((r for d in designs for r in caps.get(d, ())), default=0)
        verdict = np.zeros(minus.shape[1], dtype=np.int32)
        rounds = np.zeros_like(verdict)
        near_looks = 0
        for r in range(1, last + 1):
            active = np.flatnonzero(verdict == INCONCLUSIVE)
            m, p = minus[r - 1, active], plus[r - 1, active]
            t = TASKS * r - m - p
            log_plus, log_minus = log_evidence(PASS, m, t, p), log_evidence(BLOCK, m, t, p)
            passed, near_pass = crossing(log_plus, PASS, m, t, p, bar)
            blocked, near_block = crossing(log_minus, BLOCK, m, t, p, bar)
            near_looks += int(np.count_nonzero(near_pass | near_block))
            verdict[active[passed]] = PASS
            verdict[active[blocked & ~passed]] = BLOCK
            rounds[active[passed | blocked]] = r
            for design in designs:
                if r not in caps.get(design, ()):
                    continue
                at_cap = verdict.copy()
                if design != "A0":
                    pending = ~(passed | blocked)
                    indices = active[pending]
                    if design == "A1":
                        at_cap[indices] = a1_final(
                            np.exp(log_plus[pending]), np.exp(log_minus[pending]), u[indices]
                        )
                    else:
                        at_cap[indices] = a2_final(yes[r - 1, indices], TASKS * r)
                yield design, r, Stops(at_cap, np.where(rounds == 0, r, rounds)), near_looks


def phase_sizes(scale: float) -> dict[str, int]:
    return {
        phase: BLOCK_SIZE * max(1, round(size * scale / BLOCK_SIZE))
        for phase, size in REGISTERED.items()
    }


def rank_index(streams: int) -> int:
    return 2300 * streams // REGISTERED["calibrate"]


def calibrate(truth: Truth, streams: int) -> Floats:
    # Retain only the largest k observations per direction, including multiplicities.
    k = rank_index(streams) + 1
    retained = np.full((len(TUNED), MAX_R, 2, k), -np.inf)
    for block in range(streams // BLOCK_SIZE):
        z = scores(*draw_counts("calibrate", truth, block, MAX_R))
        for i, design in enumerate(TUNED):
            for size in range(1, MAX_R + 1):
                rows = [row for _, row in shaped(z, design, size)]
                extremes = (np.maximum.reduce(rows), -np.minimum.reduce(rows))
                for side, values in enumerate(extremes):
                    top = retained[i, size - 1, side]
                    candidates = np.concatenate((top, values))
                    candidates.partition(-k)
                    top[:] = candidates[-k:]
    return retained.min(axis=-1)


@dataclass
class PlanningCounts:
    right: NDArray[np.int64]
    near_threshold_looks: dict[str, int]


def planning_counts(truth: Truth, streams: int, cuts: Floats) -> PlanningCounts:
    counts = np.zeros((len(DESIGNS), MAX_R), dtype=np.int64)
    caps = {design: set(range(1, MAX_R + 1)) for design in ARCI}
    near_total: dict[str, int] = {design: 0 for design in ARCI}
    for block in range(streams // BLOCK_SIZE):
        minus, plus = draw_counts("plan", truth, block, MAX_R)
        u, yes = auxiliary_draws("plan", truth, block, minus, plus)
        for design, cap, stopped, near in arci(minus, plus, u, yes, caps):
            counts[DESIGNS.index(design), cap - 1] += np.count_nonzero(
                stopped.verdict == truth.right
            )
            if cap == MAX_R:
                near_total[design] += near
        z = scores(minus, plus)
        for i, design in enumerate(RIVALS):
            for size in range(1, MAX_R + 1):
                stopped = rival(z, design, size, cuts[i, size - 1])
                counts[i, size - 1] += np.count_nonzero(stopped.verdict == truth.right)
    return PlanningCounts(counts, near_total)


def choose_plans(
    counts: dict[Truth, PlanningCounts], streams: int, cuts: Floats
) -> tuple[list[RivalPlan], list[ArciPlan]]:
    rivals: list[RivalPlan] = []
    variants: list[ArciPlan] = []
    for i, design in enumerate(DESIGNS):
        for guess in GUESSES:
            right = np.minimum(
                counts[Truth(0, guess, "same")].right[i],
                counts[Truth(-200, guess, "same")].right[i],
            )
            eligible = np.flatnonzero(5 * right >= 4 * streams)
            marked = eligible.size == 0
            size = MAX_R if marked else int(eligible[0]) + 1
            if design in ARCI:
                critical = critical_counts(TASKS * size) if design == "A2" else (None, None)
                variants.append(
                    ArciPlan(design, guess, marked, size, 80 if design == "A2" else 40, *critical)
                )
            else:
                cp, cm = cuts[i, size - 1]
                rivals.append(RivalPlan(design, guess, marked, size, float(cp), float(cm)))
    return rivals, variants


@cache
def audit_upper(x: int, n: int) -> float:
    if x == n:
        return 1.0
    if x == 0:
        return -math.expm1(math.log(AUDIT_ALPHA) / n)
    # Start at the mass at x and sum downwards relative to it. Throughout this
    # bracket p >= x/n, so these relative masses decrease and never overflow.
    js = np.arange(x, 0, -1, dtype=np.float64)
    ratios = js / (n - js + 1)
    log_choose = math.lgamma(n + 1) - math.lgamma(x + 1) - math.lgamma(n - x + 1)
    target = math.log(AUDIT_ALPHA)
    lo, hi = x / n, 1.0
    for _ in range(55):
        p = (lo + hi) / 2
        if p in (hi, lo):
            break
        log_mass = log_choose + x * math.log(p) + (n - x) * math.log1p(-p)
        log_cdf = log_mass + math.log1p(float(np.cumprod(ratios * ((1 - p) / p)).sum()))
        if log_cdf > target:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


@dataclass(frozen=True)
class Counts:
    PASS: int = 0
    BLOCK: int = 0
    INCONCLUSIVE: int = 0
    sum_rounds: int = 0

    def including(self, stops: Stops) -> Counts:
        passed = int(np.count_nonzero(stops.verdict == PASS))
        blocked = int(np.count_nonzero(stops.verdict == BLOCK))
        return Counts(
            self.PASS + passed,
            self.BLOCK + blocked,
            self.INCONCLUSIVE + len(stops.verdict) - passed - blocked,
            self.sum_rounds + int(stops.rounds.sum(dtype=np.int64)),
        )


@dataclass
class Moment:
    total: int = 0
    squares: int = 0

    def add(self, values: Ints) -> None:
        self.total += int(values.sum(dtype=np.int64))
        self.squares += int(np.square(values, dtype=np.int64).sum())


@dataclass
class PairCounts:
    arci: Counts = field(default_factory=Counts)
    rival: Counts = field(default_factory=Counts)
    near_threshold_looks: int = 0


@dataclass
class Trial:
    counts: PairCounts = field(default_factory=PairCounts)
    X1: Moment = field(default_factory=Moment)
    X2: Moment = field(default_factory=Moment)
    G: Moment = field(default_factory=Moment)

    def add(self, a: Stops, v: Stops, truth: Truth) -> None:
        # Integer tenths preserve the paired sums and sums of squares across blocks.
        self.X1.add(10 * a.rounds - 9 * v.rounds)
        self.X2.add(10 * v.rounds - 9 * a.rounds)
        if truth.right != INCONCLUSIVE:
            self.G.add((a.verdict == truth.right).astype(np.int32) - (v.verdict == truth.right))


def block_stops(
    truth: Truth, phase: str, streams: int, rivals: list[RivalPlan], variants: list[ArciPlan]
) -> Iterable[tuple[dict[str, Stops], dict[str, int]]]:
    caps = {d: {p.cap for p in variants if p.design == d} for d in ARCI}
    rival_max = max(plan.R for plan in rivals)
    for block in range(streams // BLOCK_SIZE):
        minus, plus = draw_counts(phase, truth, block, MAX_R)
        u, yes = auxiliary_draws(phase, truth, block, minus, plus)
        z = scores(minus[:rival_max], plus[:rival_max])
        stops = {p.key: rival(z, p.design, p.R, (p.c_plus, p.c_minus)) for p in rivals}
        snapshots = {(d, r): (v, near) for d, r, v, near in arci(minus, plus, u, yes, caps)}
        near_counts: dict[str, int] = {}
        for variant in variants:
            stops[variant.key], near_counts[variant.key] = snapshots[variant.design, variant.cap]
        yield stops, near_counts


def pairings(rivals: list[RivalPlan], variants: list[ArciPlan]) -> Iterable[tuple[str, str, str]]:
    for a in variants:
        for v in rivals:
            if a.guess == v.guess:
                yield f"{a.key} vs {v.key}", a.key, v.key


@dataclass
class Evaluation:
    counts: dict[str, Counts]
    near_threshold_looks: dict[str, int]
    trials: dict[str, Trial]


def compare(
    truth: Truth, streams: int, rivals: list[RivalPlan], variants: list[ArciPlan]
) -> Evaluation:
    pairs = list(pairings(rivals, variants))
    trials = {key: Trial() for key, _, _ in pairs}
    counts = {p.key: Counts() for p in (*rivals, *variants)}
    near = {a.key: 0 for a in variants}
    for stops, block_near in block_stops(truth, "evaluate", streams, rivals, variants):
        for key, v in stops.items():
            counts[key] = counts[key].including(v)
        for key, number in block_near.items():
            near[key] += number
        for key, a, v in pairs:
            trials[key].add(stops[a], stops[v], truth)
    for key, a, v in pairs:
        trials[key].counts = PairCounts(counts[a], counts[v], near[a])
    return Evaluation(counts, near, trials)


@dataclass(frozen=True)
class DirectionAudit:
    count: int
    rate: float
    upper: float


@dataclass(frozen=True)
class Audit:
    PASS: DirectionAudit
    BLOCK: DirectionAudit
    near_threshold_looks: int | None


def audited(counts: Counts, streams: int, near: int | None) -> Audit:
    def direction(x: int) -> DirectionAudit:
        return DirectionAudit(x, x / streams, audit_upper(x, streams))

    return Audit(direction(counts.PASS), direction(counts.BLOCK), near)


def audit_truth(
    truth: Truth, streams: int, rivals: list[RivalPlan], variants: list[ArciPlan]
) -> dict[str, Audit]:
    counts = {p.key: Counts() for p in (*rivals, *variants)}
    near = {p.key: 0 for p in variants}
    for stops, block_near in block_stops(truth, "audit", streams, rivals, variants):
        for key, v in stops.items():
            counts[key] = counts[key].including(v)
        for key, number in block_near.items():
            near[key] += number
    return {key: audited(row, streams, near.get(key)) for key, row in counts.items()}


@dataclass(frozen=True)
class Interval:
    estimate: float
    se: float
    lower: float
    upper: float
    variance: float


def interval(moments: Sequence[Moment], n: int, unit: int) -> Interval:
    # Each truth has the same n. Subtract the two large integers before division.
    k = len(moments)
    estimate = sum(m.total for m in moments) / (k * n * unit)
    numerator = sum(n * m.squares - m.total**2 for m in moments)
    variance = numerator / (n**2 * (n - 1) * (k * unit) ** 2)
    se = math.sqrt(variance)
    return Interval(estimate, se, estimate - CRITICAL * se, estimate + CRITICAL * se, variance)


def decision(x1: Interval, x2: Interval, gap: Interval) -> str:
    if x1.upper <= 0 and gap.lower >= -0.02:
        return "arci_wins"
    if x2.upper <= 0 and gap.upper <= 0.02:
        return "arci_loses"
    return "trade_off"


def overall(qualified_outcomes: Sequence[str]) -> str:
    if "arci_loses" in qualified_outcomes:
        return "arci_loses"
    if qualified_outcomes and all(o == "arci_wins" for o in qualified_outcomes):
        return "arci_wins"
    return "trade_off"


@dataclass(frozen=True)
class Means:
    mean_rounds: float
    right_verdict_rate: float | None


@dataclass(frozen=True)
class PairMeans:
    arci: Means
    rival: Means


def means(trials: dict[Truth, Trial], n: int) -> PairMeans:
    def method(rows: Iterable[tuple[Truth, Counts]]) -> Means:
        rounds = right = truths_with_right = 0
        for truth, counts in rows:
            rounds += counts.sum_rounds
            if truth.right != INCONCLUSIVE:
                right += counts.PASS if truth.right == PASS else counts.BLOCK
                truths_with_right += 1
        rate = right / (n * truths_with_right) if truths_with_right else None
        return Means(rounds / (n * len(trials)), rate)

    return PairMeans(
        method((t, v.counts.arci) for t, v in trials.items()),
        method((t, v.counts.rival) for t, v in trials.items()),
    )


@dataclass(frozen=True)
class HeadToHead:
    truths: dict[str, PairCounts]
    overall: PairMeans
    by_s: dict[str, PairMeans]
    by_mu: dict[str, PairMeans]
    by_layout: dict[str, PairMeans]
    X1: Interval
    X2: Interval
    G: Interval
    saving_percent: float
    outcome: str


def summarize(trials: dict[Truth, Trial], n: int) -> HeadToHead:
    def groups(
        labels: Iterable[str | int], key: Callable[[Truth], str | int]
    ) -> dict[str, PairMeans]:
        return {
            str(label): means({t: v for t, v in trials.items() if key(t) == label}, n)
            for label in labels
        }

    x1 = interval([v.X1 for v in trials.values()], n, 10)
    x2 = interval([v.X2 for v in trials.values()], n, 10)
    gap = interval([v.G for t, v in trials.items() if t.right != INCONCLUSIVE], n, 1)
    both = means(trials, n)
    return HeadToHead(
        {t.key: v.counts for t, v in trials.items()},
        both,
        groups(SHARES, lambda t: t.s),
        groups(MUS, lambda t: t.mu),
        groups(("same", "split"), lambda t: t.layout),
        x1,
        x2,
        gap,
        100 * (1 - both.arci.mean_rounds / both.rival.mean_rounds),
        decision(x1, x2, gap),
    )


@dataclass(frozen=True)
class Qualification:
    worst_pass_upper: float
    worst_block_upper: float
    passes_audit: bool


@dataclass(frozen=True)
class AuditedRival(RivalPlan, Qualification):
    c_plus_hex: str
    c_minus_hex: str


@dataclass(frozen=True)
class AuditedArci(ArciPlan, Qualification):
    pass


@dataclass(frozen=True)
class Reading:
    cond1: bool
    cond2: bool
    cond3: bool
    qualified_comparisons: int
    losses_removed: int
    losses_added: int
    outcomes_changed: int
    cap_above_90_percent: bool
    outcome: str


def reading_rule(
    variant: str, caps: dict[str, int], passes: dict[str, bool], outcomes: dict[str, str]
) -> Reading:
    cond1 = all(passes[f"{variant}|s={g}"] for g in GUESSES)
    cap_pairs = [(caps[f"{variant}|s={g}"], caps[f"A0|s={g}"]) for g in GUESSES]
    cond2 = all(100 * cap <= 85 * base for cap, base in cap_pairs)
    above_90 = any(100 * cap > 90 * base for cap, base in cap_pairs)
    removed = added = changed = qualified = 0
    for g in GUESSES:
        for design in TUNED:
            rival_key = f"{design}|s={g}"
            if passes[rival_key]:
                base = outcomes[f"A0|s={g} vs {rival_key}"]
                result = outcomes[f"{variant}|s={g} vs {rival_key}"]
                qualified += 1
                changed += base != result
                removed += base == "arci_loses" and result != "arci_loses"
                added += base != "arci_loses" and result == "arci_loses"
    cond3 = removed >= 3 and added == 0
    if above_90 or changed == 0:
        outcome = "does_not_help"
    elif cond1 and cond2 and cond3:
        outcome = "helps"
    else:
        outcome = "unclear"
    return Reading(cond1, cond2, cond3, qualified, removed, added, changed, above_90, outcome)


@dataclass(frozen=True)
class Report:
    python_version: str
    numpy_version: str
    forward3_sha256: str
    sizes: dict[str, int]
    scale: float
    calibration_index_descending: int
    plans: dict[str, AuditedRival | AuditedArci]
    audit: dict[str, dict[str, Audit]]
    head_to_heads: dict[str, HeadToHead]
    evaluate: dict[str, dict[str, Counts]]
    near_threshold_looks: dict[str, dict[str, dict[str, int]]]
    reading_rule: dict[str, Reading]
    overall_outcome: dict[str, str]


Result = TypeVar("Result")


def phase_map(
    pool: ThreadPoolExecutor, phase: str, truths: Sequence[Truth], fn: Callable[[Truth], Result]
) -> dict[Truth, Result]:
    results: dict[Truth, Result] = {}
    for truth, result in zip(truths, pool.map(fn, truths), strict=True):
        results[truth] = result
        print(f"{phase} {truth.key}", file=sys.stderr, flush=True)
    return results


def simulate(scale: float, jobs: int) -> Report:
    sizes = phase_sizes(scale)
    # Each truth owns its RNG and accumulators. Threads share the immutable cutoffs.
    with ThreadPoolExecutor(max_workers=min(jobs, 8)) as pool:
        tuned_cuts = np.maximum.reduce(
            list(
                phase_map(
                    pool, "calibrate", BOUNDARY, partial(calibrate, streams=sizes["calibrate"])
                ).values()
            )
        )
        blind = np.array([blind_cutoff(r) for r in range(1, MAX_R + 1)])
        cuts = np.concatenate((tuned_cuts, np.stack((blind, blind), axis=-1)[None, :, :]))
        counts = phase_map(
            pool, "plan", PLANNING, partial(planning_counts, streams=sizes["plan"], cuts=cuts)
        )
        rivals, variants = choose_plans(counts, sizes["plan"], cuts)
        audits = phase_map(
            pool,
            "audit",
            BOUNDARY,
            partial(audit_truth, streams=sizes["audit"], rivals=rivals, variants=variants),
        )
        trials = phase_map(
            pool,
            "evaluate",
            TRUTHS,
            partial(compare, streams=sizes["evaluate"], rivals=rivals, variants=variants),
        )

    audited_plans: dict[str, AuditedRival | AuditedArci] = {}
    audits_by_plan: dict[str, dict[str, Audit]] = {}
    for plan in (*rivals, *variants):
        rows = {t.key: methods[plan.key] for t, methods in audits.items()}
        audits_by_plan[plan.key] = rows
        worst_pass = max(a.PASS.upper for a in rows.values())
        worst_block = max(a.BLOCK.upper for a in rows.values())
        qualification = Qualification(
            worst_pass, worst_block, max(worst_pass, worst_block) <= 0.025
        )
        if isinstance(plan, RivalPlan):
            audited_plans[plan.key] = AuditedRival(
                **asdict(plan),
                **asdict(qualification),
                c_plus_hex=plan.c_plus.hex(),
                c_minus_hex=plan.c_minus.hex(),
            )
        else:
            audited_plans[plan.key] = AuditedArci(**asdict(plan), **asdict(qualification))
    heads = {
        key: summarize({t: row.trials[key] for t, row in trials.items()}, sizes["evaluate"])
        for key, _, _ in pairings(rivals, variants)
    }
    caps = {a.key: a.cap for a in variants}
    passes = {key: plan.passes_audit for key, plan in audited_plans.items()}
    outcomes = {key: head.outcome for key, head in heads.items()}
    evaluate = {
        p.key: {t.key: row.counts[p.key] for t, row in trials.items()} for p in (*rivals, *variants)
    }
    near = {
        "plan": {t.key: row.near_threshold_looks for t, row in counts.items()},
        "audit": {
            t.key: {
                k: a.near_threshold_looks
                for k, a in rows.items()
                if a.near_threshold_looks is not None
            }
            for t, rows in audits.items()
        },
        "evaluate": {t.key: row.near_threshold_looks for t, row in trials.items()},
    }
    qualified_overall = {
        d: overall(
            [
                outcomes[key]
                for key, _, v in pairings(rivals, [p for p in variants if p.design == d])
                if passes[v]
            ]
        )
        for d in ARCI
    }
    return Report(
        platform.python_version(),
        np.__version__,
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        sizes,
        scale,
        rank_index(sizes["calibrate"]),
        audited_plans,
        audits_by_plan,
        heads,
        evaluate,
        near,
        {d: reading_rule(d, caps, passes, outcomes) for d in ("A1", "A2")},
        qualified_overall,
    )


def markdown(report: Report) -> str:
    lines: list[str] = []

    def table(caption: str, headers: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
        def cell(value: object) -> str:
            if value is None:
                return "—"
            if isinstance(value, float):
                return f"{value:.9f}".rstrip("0").rstrip(".")
            return str(value)

        lines.extend(
            [
                caption,
                "",
                "| " + " | ".join(headers) + " |",
                "| " + " | ".join(["---"] * len(headers)) + " |",
            ]
        )
        lines.extend("| " + " | ".join(map(cell, row)) + " |" for row in rows)
        lines.append("")

    table(
        "Plans and worst one-sided audit bounds.",
        (
            "Design",
            "Guess s",
            "R",
            "ARCI cap",
            "c+",
            "c-",
            "ARCI bar",
            "k+",
            "k-",
            "Marked",
            "Passes audit",
            "PASS upper",
            "BLOCK upper",
        ),
        (
            (
                p.design,
                p.guess / 100,
                p.R if isinstance(p, RivalPlan) else None,
                p.cap if isinstance(p, ArciPlan) else None,
                p.c_plus if isinstance(p, RivalPlan) else None,
                p.c_minus if isinstance(p, RivalPlan) else None,
                p.bar if isinstance(p, ArciPlan) else None,
                p.k_plus if isinstance(p, ArciPlan) else None,
                p.k_minus if isinstance(p, ArciPlan) else None,
                p.marked,
                p.passes_audit,
                p.worst_pass_upper,
                p.worst_block_upper,
            )
            for p in report.plans.values()
        ),
    )
    table(
        "Directional audit by method and boundary truth.",
        (
            "Design",
            "Guess s",
            "R or cap",
            "Truth",
            "PASS count",
            "PASS rate",
            "PASS upper",
            "BLOCK count",
            "BLOCK rate",
            "BLOCK upper",
        ),
        (
            (
                p.design,
                p.guess / 100,
                p.R if isinstance(p, RivalPlan) else p.cap,
                truth.replace("|", r"\|"),
                a.PASS.count,
                a.PASS.rate,
                a.PASS.upper,
                a.BLOCK.count,
                a.BLOCK.rate,
                a.BLOCK.upper,
            )
            for k, p in report.plans.items()
            for truth, a in report.audit[k].items()
        ),
    )
    table(
        "Head-to-head measures with ARCI round savings relative to the rival.",
        (
            "Head-to-head",
            "ARCI rounds",
            "Rival rounds",
            "Saving (%)",
            "ARCI right rate",
            "Rival right rate",
            "Gap (points)",
            "X1 upper (rounds)",
            "X2 upper (rounds)",
            "Gap lower (points)",
            "Gap upper (points)",
            "Outcome",
        ),
        (
            (
                k.replace("|", r"\|"),
                h.overall.arci.mean_rounds,
                h.overall.rival.mean_rounds,
                h.saving_percent,
                h.overall.arci.right_verdict_rate,
                h.overall.rival.right_verdict_rate,
                100 * h.G.estimate,
                h.X1.upper,
                h.X2.upper,
                100 * h.G.lower,
                100 * h.G.upper,
                h.outcome,
            )
            for k, h in report.head_to_heads.items()
        ),
    )
    table(
        "Reading rule for the two terminal checks.",
        (
            "Variant",
            "All pass audit",
            "All caps ≤85%",
            "Loss condition",
            "Qualified tuned rivals",
            "Losses removed",
            "Losses added",
            "Outcomes changed",
            "Any cap >90%",
            "Outcome",
        ),
        (
            (
                d,
                r.cond1,
                r.cond2,
                r.cond3,
                r.qualified_comparisons,
                r.losses_removed,
                r.losses_added,
                r.outcomes_changed,
                r.cap_above_90_percent,
                r.outcome,
            )
            for d, r in report.reading_rule.items()
        ),
    )
    lines.extend(
        ["Overall outcome: " + ", ".join(f"{d} {o}" for d, o in report.overall_outcome.items()), ""]
    )
    for k, h in report.head_to_heads.items():
        for label, groups in (("100s", h.by_s), ("1000μ", h.by_mu), ("Layout", h.by_layout)):
            table(
                f"{k}, by {label}.",
                (label, "ARCI rounds", "Rival rounds", "ARCI right rate", "Rival right rate"),
                (
                    (
                        v,
                        m.arci.mean_rounds,
                        m.rival.mean_rounds,
                        m.arci.right_verdict_rate,
                        m.rival.right_verdict_rate,
                    )
                    for v, m in groups.items()
                ),
            )
    return "\n".join(lines)


def write_report(report: Report, out: Path) -> None:
    # Round only for publication. JSON's float parser visits every nested float,
    # leaving integer counts, boolean flags, and exact hexadecimal cutoffs intact.
    raw = json.dumps(asdict(report), allow_nan=False)
    rounded = json.loads(raw, parse_float=lambda token: round(float(token), 9))
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(
        json.dumps(rounded, sort_keys=True, indent=1) + "\n", encoding="utf-8"
    )
    (out / "results.md").write_text(markdown(report), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if not math.isfinite(args.scale) or args.scale <= 0 or args.jobs < 1:
        parser.error("scale must be finite and positive, and jobs must be positive")
    write_report(simulate(args.scale, args.jobs), args.out)


if __name__ == "__main__":
    main()
