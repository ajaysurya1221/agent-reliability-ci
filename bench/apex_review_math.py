"""Independent checks of the near-margin policy, and an account of its error allowance.

Run python -B -m bench.apex_review_math --out NEW.json in the validator environment with
one thread. --quick shrinks every count for tests. --only runs chosen sections and --join
merges such partial receipts. A full run takes about thirty minutes on one core and no
section more than fourteen. Research only: it changes no policy, lock or registration
and reads no scored pack. Streams are seeded from SHA-256 of names under
apex-review/1/math. A full receipt also carries a digest of the counts of the quick run,
which the tests recompute.

The policy under test is bench.slack_stop. For direction s (+1 PASS, -1 BLOCK), margin m,
one common integer stake a and zero-sum shifts u declared before the round, the protocol
(bench/NIGHT_PROTOCOL.md, "Conditional guarantee") multiplies wealth by the product over
tasks of

    F_i = 1 + s (a/64) (D_i + m - u_i) / (1 - s m),    D_i = candidate - baseline.

A verdict needs wealth of at least 40. Initial wealth is 1 and 1 at 100 tasks and 5/9
(PASS) and 4/5 (BLOCK) at 200 tasks, so the bounds are 1/40, 1/40, 1/72 and 1/50.

Sections.

exact. Campaigns through the exact scalar state with complete, partly hidden and
persistent inputs. Before each round the declared bets are read with forecast. The round
is then recomputed here in rationals from the formula above: the zero sum, one stake in
1..63, each factor at a loss, a tie and a gain with a floor of 1/64, the least factor
over every completion of a hidden arm, the product, the wealth and the first crossing
at 40. The terminal rule is replayed by a separate monitor. Two further checks use the
law that generated the round. With the latent labels of hidden arms the adverse product
is at most the latent one. On each direction whose null holds, the mean of the expected
factors is at most one and their product, which is the conditional expectation of the
round product for independent tasks, is at most one.

predictability. For every prefix of a set of campaigns the state is copied and each copy
is given a different next round: all losses, all gains, all ties, random, hidden arms,
and one arm changed with the other kept. The wealth of each copy must equal the wealth
before times the multiplier computed here from the bets read before the round. A fresh
state fed the same rounds must declare the same bets. For the released fast path, which
sees all twenty rounds at once, campaigns that share t rounds and differ afterwards must
agree on whether and how they stopped within t rounds.

laws. Fixed laws with independent tasks and a mean loss of exactly m that are not the
benchmark's: persistent losers and gainers with noise, all loss on a few always-passing
tasks, and the same loss on every task at five levels of discordance. Rates of false
PASS and false BLOCK carry one-sided Clopper-Pearson upper limits.

adversaries. Nature picks each round's law, always at a mean loss of exactly m, from the
two wealths. Each adversary plays the exact state for a few thousand campaigns, the first
of them audited in rationals, and the walker below for many more.

allowance. On the taskwise margin cells of the two primary panels, each direction's
allowance W0/40 is split into the chance of a crossing, the overshoot, wealth left at a
retirement by look, wealth left when the other direction crossed and wealth left at round
20. The compensator, the sum over played rounds of W/40 times one minus the conditional
expectation of the round product under the cell's exact task laws, is what the
arithmetic-geometric step gives away. The parts and the compensator add up to W0/40 in
expectation, and the residual is reported with its standard error. On the matching cells
at 0.5 and 0.75 times the margin, E[min(1, W/40)] at the stop is the credit of a
committed-coin verdict and the most that a final fair bet could reach.

The walker copies the logic of bench.slack_stop_paths.accumulate and keeps what that
function discards: both distances at the stop, the retirement look and the compensator.
It takes rounds from arrays or from an adversary. Rows with an ambiguous floating
comparison are replayed through the exact state, as the released scorer does. It is
checked against the released scorer on the same rounds and against exact replays. Laws,
adversaries and allowance cells all run through it, so every one of them also reports
E[W/40] at the stop, the compensator and their residual against the allowance.

Reading the residual. It has mean zero, but W/40 at a crossing has a heavy tail, so a
sample mean falls short of its expectation more often than its standard error suggests.
The laws with the most discordance show it. A residual far below zero would be the
warning: more wealth than a supermartingale allows. The sign is kept for that reason.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
from importlib import import_module
from math import exp, expm1, inf, log, log1p, sqrt
from pathlib import Path
from random import Random
from typing import Any, NamedTuple

from arci.schema import Verdict
from bench import slack_stop
from bench.edge_stop_features import RADIUS, SIXTEENTHS
from bench.edge_stop_paths import encode_rows
from bench.next_predict import UNIT
from bench.slack_stop_model import (
    HORIZON,
    LOOKS,
    WIDTH,
    Config,
    Observation,
    features,
    first_adjustment,
    observed,
    predictions,
    stake,
)
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read, write

VERSION = "apex-review-math/1"
DOMAIN = "apex-review/1/math"
SCOPE = (
    "Research only. Simulations and exact replays of one frozen offline policy. Rates are "
    "Monte Carlo estimates conditional on the stated laws. The guarantee itself rests on the "
    "analytic argument, which these checks exercise and cannot replace."
)
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
SECTIONS = ("exact", "predictability", "laws", "adversaries", "allowance")
START = {100: (F(1), F(1)), 200: (F(5, 9), F(4, 5))}
GOAL = 40
FLOOR = F(1, 64)
GRAIN = 1000
UNITS = 32 / log(2)
EPS = 1e-7
SIDES = ("PASS", "BLOCK")
KINDS = ("complete", "missing", "persistent")
LAWS = (
    "swap_noise",
    "losers_noise",
    "swap_heavy",
    "few_certain",
    "few_half",
    "few_quarter",
    "few_tenth",
    "thin",
    "mid",
    "wide",
    "high",
    "wild",
)
ADVERSARIES = ("switch", "stalk", "pounce", "bait", "ladder", "burst")
SOURCES = ("an-tool", "oa-tool")
SHAPES = ("uniform_m", "near_below", "half_m")
LEVEL = 0.025

Pair = tuple[int | None, int | None]
Bet = tuple[list[int], int, int]
Row = dict[str, Any]
Sums = defaultdict[str, float]


class Plan(NamedTuple):
    exact: int  # campaigns per design and kind of input
    fuzz: int  # campaigns per design whose every prefix is copied
    bases: int  # campaigns per design whose futures are replaced on the fast path
    laws: int  # campaigns per fixed law and design
    duels: int  # campaigns per adversary and design through the exact state
    audited: int  # of those, recomputed in rationals
    chases: int  # campaigns per adversary and design through the walker
    cells: int  # campaigns per allowance cell
    compared: int  # of those, also scored by the released fast path
    replays: int  # exact replays per batch of the walker
    batch: int


FULL = Plan(1000, 40, 150, 100_000, 5000, 40, 100_000, 100_000, 10_000, 2, 2500)
QUICK = Plan(2, 1, 3, 300, 4, 2, 300, 300, 300, 2, 150)


def seed(*parts: object) -> int:
    name = "/".join([DOMAIN, *map(str, parts)])
    return int.from_bytes(sha256(name.encode()).digest(), "big")


def generator(*parts: object) -> Any:
    np = import_module("numpy")
    return np.random.Generator(np.random.PCG64(seed(*parts)))


def cp_upper(events: int, n: int, delta: float) -> float:
    """One-sided Clopper-Pearson upper limit."""
    if not 0 <= events <= n or n < 1 or not 0 < delta < 1:
        raise ValueError("invalid binomial tail")
    if events == n:
        return 1.0
    if not events:
        return 1 - delta ** (1 / n)
    return float(import_module("scipy.special").betainccinv(events + 1, n - events, delta))


# Rational arithmetic, written from the protocol text only.


def factor(side: int, points: int, units: int, shift: F, diff: int) -> F:
    s, m = 1 - 2 * side, F(points, 100)
    return 1 + s * F(units, 64) * (diff + m - shift) / (1 - s * m)


def options(pair: Pair) -> tuple[int, ...]:
    """Every difference that a pair with hidden arms could hold."""
    old, new = pair
    olds = (0, 1) if old is None else (old,)
    news = (0, 1) if new is None else (new,)
    return tuple(sorted({b - a for a in olds for b in news}))


class Check:
    """What was verified, how often, and every disagreement."""

    def __init__(self) -> None:
        self.counts: Counter[str] = Counter()
        self.bad: Counter[str] = Counter()
        self.failures: list[str] = []
        self.least = F(1)
        self.peak = F(0)  # largest expected round product below one on a true null
        self.drift = 0.0  # largest distance between the walker and the exact state

    def expect(self, ok: bool, kind: str, detail: str = "", weight: int = 1) -> None:
        self.counts[kind] += weight
        if not ok:
            self.bad[kind] += 1
            if len(self.failures) < 20:
                self.failures.append(f"{kind}: {detail}")

    def merge(self, other: Check) -> None:
        self.counts.update(other.counts)
        self.bad.update(other.bad)
        self.failures = (self.failures + other.failures)[:20]
        self.least = min(self.least, other.least)
        self.peak = max(self.peak, other.peak)
        self.drift = max(self.drift, other.drift)

    def row(self) -> Row:
        return dict(
            checks=dict(sorted(self.counts.items())),
            mismatches=sum(self.bad.values()),
            mismatch_kinds=dict(sorted(self.bad.items())),
            failures=list(self.failures),
        )


def table(side: int, points: int, bet: Bet, n: int, check: Check) -> list[tuple[F, F, F]]:
    """Each task's factor at a loss, a tie and a gain, after checking the declared bet."""
    vec, den, units = bet
    sound = type(units) is int and 0 < units < 64 and type(den) is int and den > 0
    check.expect(sound and len(vec) == n, "stake", f"stake {units}, denominator {den}")
    check.expect(sum(vec) == 0, "zero_sum", f"shift numerators sum to {sum(vec)}")
    cache: dict[int, tuple[F, F, F]] = {}
    rows: list[tuple[F, F, F]] = []
    for v in vec:
        if v not in cache:
            shift = F(v, den)
            cache[v] = (
                factor(side, points, units, shift, -1),
                factor(side, points, units, shift, 0),
                factor(side, points, units, shift, 1),
            )
        rows.append(cache[v])
    worst = {v: min(r) for v, r in cache.items()}
    least = min(worst.values())
    check.expect(least >= FLOOR, "floor", f"least factor {least}", n)
    check.counts["pinned"] += sum(worst[v] == FLOOR for v in vec)
    check.counts["shifted"] += sum(v != 0 for v in vec)
    check.least = min(check.least, least)
    return rows


def settle(side: int, rows: Sequence[tuple[F, F, F]], pairs: Sequence[Pair], check: Check) -> F:
    """The round product, with every hidden arm completed against this direction."""
    num = den = 1
    hidden = 0
    for r, pair in zip(rows, pairs, strict=True):
        choices = options(pair)
        value = min(r[d + 1] for d in choices)
        if len(choices) > 1:
            hidden += 1
            # Protocol: the least difference for PASS and the greatest for BLOCK.
            named = r[(choices[-1] if side else choices[0]) + 1]
            check.expect(value == named, "adverse_end", f"side {side}, choices {choices}")
        num *= value.numerator
        den *= value.denominator
    check.counts["hidden_pairs"] += hidden
    return F(num, den)


class Monitor:
    """The terminal rule of the protocol, kept apart from the campaign under test."""

    def __init__(self, n: int) -> None:
        self.tasks = n
        self.errored = 0
        self.passes = [0]
        self.flag = False

    def close(self, pairs: Sequence[Pair], wealth: Sequence[F]) -> tuple[Verdict, bool]:
        n = self.tasks
        hidden = sum((a is None) + (b is None) for a, b in pairs)
        self.errored += hidden
        self.passes.append(self.passes[-1] + sum(a == 1 for a, _ in pairs))
        t = len(self.passes) - 1
        k = t // 2
        # More than 5% of arms hidden in one round, or a 20-point move of the baseline.
        self.flag |= 20 * hidden > 2 * n
        self.flag |= t >= 4 and 5 * abs(t * self.passes[k] - k * self.passes[t]) >= n * k * (t - k)
        passed, blocked = wealth[0] >= GOAL, wealth[1] >= GOAL
        if passed and blocked:
            return Verdict.INCONCLUSIVE, True
        if blocked:
            return Verdict.BLOCK, True
        if 20 * self.errored > 2 * n * t:
            return Verdict.ERROR, True
        if passed:
            return (Verdict.INCONCLUSIVE if self.flag else Verdict.PASS), True
        return Verdict.INCONCLUSIVE, False


class World(NamedTuple):
    """Independent tasks. Weights in GRAIN: both pass, loss, gain, both fail."""

    kind: str
    weights: list[tuple[int, int, int, int]]
    hidden: int  # chance in GRAIN that an arm is hidden
    informative: int  # further chance that a failed candidate arm is hidden

    @property
    def net(self) -> int:
        return sum(lose - win for _, lose, win, _ in self.weights)


def world(kind: str, n: int, m: int, rng: Random) -> World:
    """A random task population whose mean loss is a known multiple of the margin."""
    if kind not in KINDS:
        raise ValueError("unknown kind of input")
    k, unit = n * m // 100, n * m * GRAIN // 100
    num, den = rng.choice(((-2, 1), (0, 1), (1, 2), (1, 1), (1, 1), (1, 1), (2, 1), (4, 1)))
    net = unit * num // den
    rows: list[list[int]] = []
    fixed = 0
    if kind == "persistent":
        gainers = rng.choice((0, k, 2 * k))
        losers = gainers + rng.choice((0, k, 2 * k))
        sometimes = rng.choice((0, k))
        rows += [[0, GRAIN, 0, 0] for _ in range(losers)]
        rows += [[0, 0, GRAIN, 0] for _ in range(gainers)]
        rows += [[GRAIN // 4, 3 * GRAIN // 4, 0, 0] for _ in range(sometimes)]
        rows += [[0, 0, 3 * GRAIN // 4, GRAIN // 4] for _ in range(sometimes)]
        fixed = len(rows)
    for _ in range(n - fixed):
        style = rng.randrange(20)
        if style < 12:
            rows.append([GRAIN, 0, 0, 0])
        elif style < 15:
            rows.append([0, 0, 0, GRAIN])
        else:
            d = rng.choice((20, 50, 100, 200))
            low = rng.choice((0, (GRAIN - 2 * d) // 2))
            rows.append([GRAIN - 2 * d - low, d, d, low])
    rest = net - sum(r[1] - r[2] for r in rows)
    free = list(range(fixed, n))
    rng.shuffle(free)
    reach = rng.choice((len(free), max(1, len(free) // 4), min(len(free), 4 * k)))
    column = 1 if rest > 0 else 2
    left = abs(rest)
    while left:
        moved = 0
        share = -(-left // reach)
        for j in free[:reach]:
            r = rows[j]
            step = min(share, left, r[0] + r[3])
            first = min(step, r[0])
            r[0] -= first
            r[3] -= step - first
            r[column] += step
            left -= step
            moved += step
        if not moved:
            reach = len(free)
            if all(rows[j][0] + rows[j][3] == 0 for j in free):
                raise ArithmeticError("no room for the requested mean")
    order = list(range(n))
    rng.shuffle(order)
    hidden = rng.choice((5, 15, 30)) if kind == "missing" else 0
    informative = rng.choice((0, 60)) if kind == "missing" else 0
    built = World(
        kind, [(rows[j][0], rows[j][1], rows[j][2], rows[j][3]) for j in order], hidden, informative
    )
    if built.net != net or any(min(r) < 0 or sum(r) != GRAIN for r in built.weights):
        raise ArithmeticError("the population misses its mean")
    return built


def play(w: World, rng: Random) -> list[Pair]:
    out: list[Pair] = []
    for both, lose, win, _ in w.weights:
        r = rng.randrange(GRAIN)
        out.append(
            (1, 1)
            if r < both
            else (1, 0)
            if r < both + lose
            else (0, 1)
            if r < both + lose + win
            else (0, 0)
        )
    return out


def mask(w: World, pairs: Sequence[Pair], rng: Random) -> list[Pair]:
    if not w.hidden and not w.informative:
        return list(pairs)
    out: list[Pair] = []
    for a, b in pairs:
        x = None if rng.randrange(GRAIN) < w.hidden else a
        y = None if rng.randrange(GRAIN) < w.hidden + (w.informative if b == 0 else 0) else b
        out.append((x, y))
    return out


def running(s: Any) -> bool:
    return not s.held and s.verdict == Verdict.INCONCLUSIVE


def declared(s: Any) -> tuple[Bet, Bet]:
    return s.forecast(0), s.forecast(1)


def agrees(wealth: F, ratio: tuple[int, int]) -> bool:
    return wealth.numerator * ratio[1] == ratio[0] * wealth.denominator


def null_sides(net: int, unit: int) -> tuple[bool, bool]:
    """PASS tests a mean loss of at least the margin, BLOCK one of at most the margin."""
    return net >= unit, net <= unit


def expectation(
    rows: Sequence[tuple[F, F, F]], laws: Sequence[tuple[int, int]], exact: bool, check: Check
) -> None:
    """The mean and the product of the expected factors on a direction whose null holds."""
    num = den = 1
    total = F(0)
    for (lose, win), r in zip(laws, rows, strict=True):
        e = (lose * r[0] + (GRAIN - lose - win) * r[1] + win * r[2]) / GRAIN
        total += e
        num *= e.numerator
        den *= e.denominator
    n = len(rows)
    check.expect(total <= n, "null_mean", f"mean of expected factors {total / n}")
    if exact:
        check.expect(total == n, "margin_mean", f"mean at the margin {total / n}")
    check.expect(num <= den, "null_product", f"expected product {num / den}")
    if num == den:
        check.counts["null_product_one"] += 1
    elif num < den and num * check.peak.denominator > check.peak.numerator * den:
        check.peak = F(num, den)


def campaign(n: int, m: int, w: World, rng: Random, check: Check) -> str:
    """One campaign through the exact state, with every round recomputed in rationals."""
    s = slack_stop.state(n, m)
    wealth = list(START[n])
    monitor = Monitor(n)
    unit = n * m * GRAIN // 100
    laws = [(lose, win) for _, lose, win, _ in w.weights]
    held = null_sides(w.net, unit)
    check.expect(agrees(wealth[0], s.wealth_ratios()[0]), "initial")
    check.expect(agrees(wealth[1], s.wealth_ratios()[1]), "initial")
    while True:
        bets = declared(s)
        latent = play(w, rng)
        shown = mask(w, latent, rng)
        for side in (0, 1):
            rows = table(side, m, bets[side], n, check)
            if held[side]:
                expectation(rows, laws, w.net == unit, check)
            seen = settle(side, rows, shown, check)
            if w.hidden or w.informative:
                check.expect(seen <= settle(side, rows, latent, Check()), "adverse_latent")
            wealth[side] *= seen
        s.step_pairs(shown)
        check.counts["rounds"] += 1
        check.counts["factors"] += 2 * n
        check.counts["hidden_arms"] += sum((a is None) + (b is None) for a, b in shown)
        ratios = s.wealth_ratios()
        for side in (0, 1):
            check.expect(agrees(wealth[side], ratios[side]), "wealth", f"round {s.round}")
        verdict, stop = monitor.close(shown, wealth)
        crossed = (wealth[0] >= GOAL, wealth[1] >= GOAL)
        check.expect(s.crossings == crossed, "crossing", f"round {s.round}")
        check.expect(s.verdict == verdict, "verdict", f"{s.verdict} against {verdict}")
        if stop:
            check.expect(not running(s), "first_crossing", f"round {s.round}")
        elif not running(s):
            late = s.round in LOOKS or s.round == HORIZON
            check.expect(s.held and late, "retirement", f"round {s.round}")
        if not running(s):
            break
    check.expect(s.round <= HORIZON and 2 * s.round + 1 <= 2 * HORIZON + 1, "cap")
    check.expect(all(a == 0 for _, _, a in declared(s)), "frozen", "a stake after the stop")
    try:
        s.step_pairs(play(w, rng))
        check.expect(False, "frozen", "a round was accepted after the stop")
    except ValueError:
        check.expect(True, "frozen")
    if s.verdict != Verdict.INCONCLUSIVE:
        return s.verdict.name
    if any(crossed):
        return "HELD_CROSSING"
    return "HORIZON" if s.round == HORIZON else "RETIRED"


def exact_section(plan: Plan, progress: Callable[[str], None]) -> Row:
    rows: list[Row] = []
    total = Check()
    for n, m in DESIGNS:
        check = Check()
        outcomes: Counter[str] = Counter()
        for kind in KINDS:
            rng = Random(seed("exact", n, m, kind))
            for _ in range(plan.exact):
                outcomes[campaign(n, m, world(kind, n, m, rng), rng, check)] += 1
        rows.append(
            dict(
                n=n,
                m=m,
                campaigns=plan.exact * len(KINDS),
                outcomes=dict(sorted(outcomes.items())),
                least_factor=str(check.least),
                largest_null_product_below_one=round(float(check.peak), 12),
                **check.row(),
            )
        )
        total.merge(check)
        progress(
            f"exact {n}:{m} {rows[-1]['checks']['rounds']} rounds, {rows[-1]['mismatches']} bad"
        )
    return dict(
        formula="F = 1 + s (a/64) (D + m - u) / (1 - s m), threshold 40, floor 1/64",
        inputs=list(KINDS),
        rows=rows,
        campaigns=sum(r["campaigns"] for r in rows),
        least_factor=str(total.least),
        largest_null_product_below_one=round(float(total.peak), 12),
        **total.row(),
    )


# Predictability.


def variants(w: World, n: int, rng: Random) -> list[tuple[str, list[Pair]]]:
    base = play(w, rng)
    flip = [rng.randrange(2) for _ in range(n)]
    bits = [(int(a or 0), int(b or 0)) for a, b in base]
    return [
        ("all_losses", [(1, 0)] * n),
        ("all_gains", [(0, 1)] * n),
        ("all_pass", [(1, 1)] * n),
        ("all_fail", [(0, 0)] * n),
        ("random", base),
        (
            "hidden",
            [
                (None if rng.randrange(8) == 0 else a, None if rng.randrange(8) == 0 else b)
                for a, b in base
            ],
        ),
        ("all_hidden", [(None, None)] * n),
        ("baseline_changed", [(a ^ f, b) for (a, b), f in zip(bits, flip, strict=True)]),
        ("candidate_changed", [(a, b ^ f) for (a, b), f in zip(bits, flip, strict=True)]),
    ]


def fuzz(n: int, m: int, w: World, rng: Random, check: Check) -> None:
    """Copy the state at every prefix and give each copy a different next round."""
    s = slack_stop.state(n, m)
    history: list[list[Pair]] = []
    record: list[tuple[Bet, Bet]] = []
    while running(s):
        bets = declared(s)
        before = s.wealths()
        frozen = (s.wealth_ratios(), s.round, s.actions, s.losses, s.gains)
        check.expect(declared(s) == bets, "repeatable", f"round {s.round}")
        tables = [table(side, m, bets[side], n, Check()) for side in (0, 1)]
        for name, pairs in variants(w, n, rng):
            c = deepcopy(s)
            check.expect(declared(c) == bets, "copy_bets", f"{name} at round {s.round}")
            c.step_pairs(pairs)
            ratios = c.wealth_ratios()
            for side in (0, 1):
                want = before[side] * settle(side, tables[side], pairs, Check())
                check.expect(agrees(want, ratios[side]), "copy_wealth", f"{name}, round {s.round}")
        same = frozen == (s.wealth_ratios(), s.round, s.actions, s.losses, s.gains)
        check.expect(same and declared(s) == bets, "untouched", f"round {s.round}")
        check.counts["prefixes"] += 1
        record.append(bets)
        history.append(mask(w, play(w, rng), rng))
        s.step_pairs(history[-1])
    fresh = slack_stop.state(n, m)
    for bets, pairs in zip(record, history, strict=True):
        check.expect(running(fresh) and declared(fresh) == bets, "replay_bets")
        fresh.step_pairs(pairs)
    same = (fresh.held, fresh.verdict, fresh.round) == (s.held, s.verdict, s.round)
    check.expect(same and fresh.wealth_ratios() == s.wealth_ratios(), "replay_stop")


def lookahead(n: int, m: int, bases: int, check: Check) -> None:
    """Campaigns sharing t rounds must agree on any stop within t rounds, on both fast paths."""
    np = import_module("numpy")
    rng = generator("lookahead", n, m)
    laws = natures(n, m)
    names = ("swap_noise", "wide", "thin", "few_half", "mid")
    parts = [fixed(laws[names[j % len(names)]], 1, rng) for j in range(2 * bases)]
    old, new = (np.concatenate([p[i] for p in parts[:bases]]) for i in (0, 1))
    other = [np.concatenate([p[i] for p in parts[bases:]]) for i in (0, 1)]
    flip = rng.integers(2, size=old.shape, dtype=np.int8).astype(bool)
    ones, zeros = np.ones_like(old), np.zeros_like(old)
    futures = [
        (ones, zeros),
        (zeros, ones),
        (ones, ones),
        (other[0], other[1]),
        (old ^ flip, new),
        (old, new ^ flip),
    ]
    left, right = [old], [new]
    tags: list[int] = []
    for t in range(1, HORIZON):
        for a, b in futures:
            left.append(np.concatenate((old[:, :t], a[:, t:]), axis=1))
            right.append(np.concatenate((new[:, :t], b[:, t:]), axis=1))
            tags.append(t)
    a, b = np.concatenate(left), np.concatenate(right)
    d = Design("review", n, m)
    released, _ = slack_stop.score(d, a, b, 0)
    mine = walk(d, a, b)
    same = np.array_equal(released.verdict, mine.verdict)
    check.expect(same and np.array_equal(released.launches, mine.launches), "walker_agrees")
    for name, result in (("released", released), ("walker", mine)):
        verdict, launches = result.verdict.reshape(-1, bases), result.launches.reshape(-1, bases)
        for j, t in enumerate(tags, 1):
            early = launches[0] <= 2 * t + 1
            agree = (launches[j] <= 2 * t + 1) == early
            agree &= ~early | ((launches[j] == launches[0]) & (verdict[j] == verdict[0]))
            check.expect(bool(agree.all()), f"shared_prefix_{name}", f"cut {t}", bases)
            check.counts[f"stopped_within_prefix_{name}"] += int(early.sum())
    check.counts["fast_rows"] += len(a)


def predictability_section(plan: Plan, progress: Callable[[str], None]) -> Row:
    rows: list[Row] = []
    total = Check()
    for n, m in DESIGNS:
        check = Check()
        rng = Random(seed("fuzz", n, m))
        for j in range(plan.fuzz * len(KINDS)):
            fuzz(n, m, world(KINDS[j % len(KINDS)], n, m, rng), rng, check)
        lookahead(n, m, plan.bases, check)
        rows.append(dict(n=n, m=m, campaigns=plan.fuzz * len(KINDS), **check.row()))
        total.merge(check)
        progress(f"predictability {n}:{m} {check.counts['prefixes']} prefixes")
    return dict(
        next_rounds=[
            name for name, _ in variants(world("complete", 100, 2, Random(0)), 100, Random(0))
        ],
        rows=rows,
        **total.row(),
    )


# Laws at the margin and adversaries.


class Nature(NamedTuple):
    """Independent task laws at a mean loss of exactly the margin, chosen from the wealths."""

    name: str
    modes: tuple[str, ...]
    loss: Any  # (modes, tasks): chance in GRAIN that the candidate alone fails
    gain: Any  # (modes, tasks): chance in GRAIN that the candidate alone passes
    base: Any  # (tasks,): a tie is a joint pass here and a joint failure elsewhere
    roll: Any  # (modes,): tasks by which the law moves every round
    choose: Callable[[Any], Any]  # distances (2, rows) to the mode of each row


def _first(dist: Any) -> Any:
    return (dist[0] != dist[0]) * 1


def _high(dist: Any) -> Any:
    """One when either wealth is at least 5."""
    return (dist.min(0) <= 96) * 1


def _stalk(dist: Any) -> Any:
    """Less variance as the leading wealth nears 40: below 1.25, below 10, above."""
    near = dist.min(0)
    return (near <= 160) * 1 + (near <= 64) * 1


def _ladder(dist: Any) -> Any:
    """Four steps down in variance: leading wealth below 1.6, below 5, below 16.8, above."""
    near = dist.min(0)
    return (near <= 150) * 1 + (near <= 96) * 1 + (near <= 40) * 1


def _low(dist: Any) -> Any:
    """One when both wealths are below 0.52."""
    return (dist.min(0) > 200) * 1


def natures(n: int, m: int) -> dict[str, Nature]:
    """Fixed laws and adversaries. Every mode has a mean loss of exactly m points."""
    np = import_module("numpy")
    k = n * m // 100
    passing = [j for j in range(n) if j % 5]
    failing = [j for j in range(n) if not j % 5]

    def flat(lose: int, win: int) -> tuple[Any, Any]:
        return np.full(n, lose, np.int16), np.full(n, win, np.int16)

    def few(count: int, chance: int) -> tuple[Any, Any]:
        loss, gain = flat(0, 0)
        loss[passing[:count]] = chance
        return loss, gain

    def swap(noise: int, every: int) -> tuple[Any, Any]:
        loss, gain = flat(0, 0)
        taken = {*passing[: 2 * k], *failing[:k]}
        rest = [j for j in range(n) if j not in taken][::every]
        loss[rest] = gain[rest] = noise
        loss[passing[: 2 * k]] = GRAIN
        gain[failing[:k]] = GRAIN
        return loss, gain

    def lone(noise: int) -> tuple[Any, Any]:
        loss, gain = flat(noise, noise)
        loss[passing[:k]], gain[passing[:k]] = GRAIN, 0
        return loss, gain

    tables = dict(
        swap_noise=swap(20, 3),
        losers_noise=lone(30),
        swap_heavy=swap(150, 1),
        few_certain=few(k, GRAIN),
        few_half=few(2 * k, GRAIN // 2),
        few_quarter=few(4 * k, GRAIN // 4),
        few_tenth=few(10 * k, GRAIN // 10),
        thin=flat(10 * m, 0),
        mid=flat(40 + 5 * m, 40 - 5 * m),
        calm=flat(50 + 5 * m, 50 - 5 * m),
        wide=flat(150 + 5 * m, 150 - 5 * m),
        high=flat(300 + 5 * m, 300 - 5 * m),
        wild=flat(450 + 5 * m, 450 - 5 * m),
    )
    base = np.array([bool(j % 5) for j in range(n)])

    def blend(
        name: str, modes: tuple[str, ...], roll: tuple[int, ...], choose: Callable[[Any], Any]
    ) -> Nature:
        loss = np.stack([tables[x][0] for x in modes])
        gain = np.stack([tables[x][1] for x in modes])
        net = (loss.astype(np.int64) - gain).sum(1)
        if (net != n * m * GRAIN // 100).any() or (loss + gain > GRAIN).any() or loss.min() < 0:
            raise ArithmeticError("a law misses the margin")
        return Nature(name, modes, loss, gain, base, np.array(roll), choose)

    out = {name: blend(name, (name,), (0,), _first) for name in LAWS}
    out["switch"] = blend("switch", ("wide", "few_certain"), (0, 0), _high)
    out["stalk"] = blend("stalk", ("wide", "mid", "thin"), (0, 0, 0), _stalk)
    out["pounce"] = blend("pounce", ("thin", "wide"), (0, 0), _high)
    out["bait"] = blend("bait", ("swap_noise", "swap_noise"), (0, 3 * k + 1), _high)
    out["ladder"] = blend("ladder", ("high", "wide", "calm", "thin"), (0, 0, 0, 0), _ladder)
    out["burst"] = blend("burst", ("calm", "wild"), (0, 0), _low)
    return out


def chances(w: Nature, t: int, dist: Any) -> tuple[Any, Any]:
    """Loss and gain chances (rows, tasks) of round t given the distances."""
    np = import_module("numpy")
    mode = w.choose(dist)
    n = w.loss.shape[1]
    cols = (np.arange(n) - (w.roll[mode] * t)[:, None]) % n
    return w.loss[mode[:, None], cols], w.gain[mode[:, None], cols]


def sample(w: Nature, lose: Any, win: Any, rng: Any) -> tuple[Any, Any]:
    """Baseline and candidate labels of one round with the given chances."""
    np = import_module("numpy")
    r = rng.integers(GRAIN, size=lose.shape, dtype=np.int16)
    lost, won = r < lose, (r >= lose) & (r < lose + win)
    tie = ~(lost | won) & w.base
    return lost | tie, won | tie


def fixed(w: Nature, count: int, rng: Any) -> tuple[Any, Any]:
    """Twenty rounds of a law with one mode that does not move."""
    np = import_module("numpy")
    if len(w.modes) != 1 or w.roll[0]:
        raise ValueError("not a fixed law")
    r = rng.integers(GRAIN, size=(count, HORIZON, w.loss.shape[1]), dtype=np.int16)
    lost, won = r < w.loss[0], (r >= w.loss[0]) & (r < w.loss[0] + w.gain[0])
    tie = ~(lost | won) & w.base
    return lost | tie, won | tie


def span(num: int, den: int) -> float:
    """32 log2(40 / wealth), the fast path's distance."""
    return UNITS * (log(GOAL * den) - log(num))


# The walker.


class Trace(NamedTuple):
    verdict: Any  # 1 PASS, -1 BLOCK, 0 neither
    launches: Any
    look: Any  # completed rounds at a retirement, 0 otherwise
    distance: Any  # (2, campaigns): 32 log2(40 / wealth) at the stop
    crossed: Any  # (2, campaigns): wealth of at least 40 at the stop
    slack: Any  # (2, campaigns): sum over played rounds of wealth / 40 times (1 - rho)
    plain: Any  # (2, campaigns): the same sum had every shift been zero at the same stakes
    peak: float  # largest log rho, at most zero up to rounding
    replayed: int


class _Live:
    """Arrays of the campaigns still running."""

    def __init__(self, np: Any, count: int, n: int) -> None:
        self.ids: Any = np.arange(count)
        self.dist: Any = np.array(
            [np.full(count, span(w.numerator, w.denominator)) for w in START[n]]
        )
        self.x: Any = np.zeros((count, n), np.int16)
        self.y: Any = self.x.copy()
        self.joint: Any = self.x.copy()
        self.loss: Any = np.zeros(count, np.int32)
        self.gain: Any = self.loss.copy()
        self.rough: Any = self.loss.copy()
        self.cum: Any = np.zeros((count, HORIZON + 1), np.int32)
        self.veto: Any = np.zeros(count, bool)

    def keep(self, mask: Any) -> None:
        for name in ("ids", "x", "y", "joint", "loss", "gain", "rough", "cum", "veto"):
            setattr(self, name, getattr(self, name)[mask])
        self.dist = self.dist[:, mask]


class _View(NamedTuple):
    ix: Any
    old: Any
    new: Any
    diff: Any
    squared: Any
    pos: Any
    neg: Any
    obs: Observation


def _view(np: Any, n: int, m: int, t: int, c: Config, live: _Live) -> _View:
    x, y = live.x, live.y
    ix = np.ceil(live.dist).clip(0, WIDTH - 1).astype(np.int64)
    old = (x * (t - x)).sum(1, dtype=np.int32)
    new = (y * (t - y)).sum(1, dtype=np.int32)
    diff = x - y
    squared = (diff * diff).sum(1, dtype=np.int32)
    pos = (diff == -t).sum(1, dtype=np.int32)
    neg = (diff == t).sum(1, dtype=np.int32)
    plausible = (
        ((x == 0) & (3 * y >= 2 * t)).sum(1, dtype=np.int32) if t >= 3 and c.forecast >= 4 else pos
    )
    obs = observed(
        n,
        m,
        t,
        live.loss,
        live.gain,
        squared,
        new - old,
        plausible,
        neg,
        c.forecast,
        np.where,
        np.maximum,
    )
    return _View(ix, old, new, diff, squared, pos, neg, obs)


def _retire(np: Any, n: int, t: int, live: _Live, v: _View, cut: Any, effects: Any) -> Any:
    x, y, joint = live.x, live.y, live.joint
    z = v.diff * joint * (joint - 1 if t > 2 else 1)
    pos = np.where(x == 0, y, 0)
    neg = np.where(x == t, t - y, 0)
    values = np.clip(
        features(
            n,
            t,
            (v.ix[0], v.ix[1]),
            v.obs,
            live.loss,
            live.gain,
            v.old,
            v.new,
            v.squared,
            v.pos,
            v.neg,
            z.sum(1),
            (pos >= 2).sum(1),
            (neg >= 2).sum(1),
            (pos == 1).sum(1),
            (neg == 1).sum(1),
            ((x > 0) & (x < t)).sum(1),
            t * live.rough - (live.loss - live.gain) ** 2,
            x.sum(1),
            ((x + y > 0) & (x + y < 2 * t)).sum(1),
        ),
        -32767,
        32767,
    )
    group, nearest, terms = encode_rows(values, t)
    gap = cut[group] - nearest
    change = np.zeros(len(gap), np.int32)
    for term in terms:
        change += effects[term]
    return gap + np.where(abs(gap) <= RADIUS, change // SIXTEENTHS, 0) < 0


def _wager(
    np: Any, n: int, m: int, s: int, row: Any, counts: Any, score: Any, a: Any, floor: int
) -> tuple[Any, Any]:
    """Log growth of each row in distance units, and each group's factor at a tie minus one."""
    base = 1 - s * m / 100
    top = base * ((64 - floor) / a - 1)
    bound = top[row]
    val = np.where(bound > 0, s * score, 0)
    size = counts.sum(1)

    def group(z: Any) -> Any:
        return np.bincount(row, weights=z, minlength=len(a))

    offset = group(val * size) / n
    for _ in range(64):
        pin = val - offset[row] > bound + 1e-13
        if not pin.any():
            break
        held = group(pin * size)
        nxt = (group(np.where(pin, 0, size * val)) + held * top) / (n - held)
        settled = np.max(np.abs(nxt - offset)) < 1e-13
        offset = nxt
        if settled:
            break
    else:
        raise ArithmeticError("projection did not converge")
    shifted = np.minimum(bound, val - offset[row])
    unit = a[row] / (64 * base)
    tie = unit * (s * m / 100 - shifted)
    growth = group(
        counts[:, 0] * np.log1p(tie - s * unit)
        + counts[:, 1] * np.log1p(tie)
        + counts[:, 2] * np.log1p(tie + s * unit)
    )
    return UNITS * growth, tie


def walk(
    d: Design,
    old: Any,
    new: Any,
    *,
    nature: Nature | None = None,
    rng: Any = None,
    mean: Any = None,
) -> Trace:
    """The released fast path, keeping the wealth at the stop.

    With nature, old and new are scratch arrays and each round is drawn from the law that
    the adversary picks from the current distances. With nature, or with mean, the expected
    difference of each task under a fixed law, the compensator of both directions is kept.
    """
    np = import_module("numpy")
    p = slack_stop.policy(d.tasks, d.points)
    n, m, c = d.tasks, d.points, p.config
    count = len(old)
    if (
        not count
        or old.dtype.kind != "b"
        or new.dtype.kind != "b"
        or old.shape != new.shape
        or old.shape != (count, HORIZON, n)
    ):
        raise ValueError("expected complete Boolean arrays")
    cuts, effects = np.asarray(p.cuts, np.int32), np.asarray(p.effects, np.int32)
    forecasts = [np.asarray(rows, np.int32) for rows in predictions()]
    live = _Live(np, count, n)
    verdict = np.zeros(count, np.int8)
    launches = np.full(count, 2 * HORIZON + 1, np.int16)
    look = np.zeros(count, np.int8)
    final = np.zeros((2, count))
    crossed = np.zeros((2, count), bool)
    slack = np.zeros((2, count))
    plain = np.zeros((2, count))
    edge = np.zeros(count, bool)
    peak = -inf

    def root(z: Any) -> Any:
        return np.sqrt(z).astype(np.int32)

    for t in range(HORIZON):
        view = _view(np, n, m, t, c, live)
        if t in LOOKS:
            retire = _retire(np, n, t, live, view, cuts[LOOKS.index(t)], effects)
            if retire.any():
                rows = live.ids[retire]
                launches[rows], look[rows] = 2 * t + 1, t
                final[:, rows] = live.dist[:, retire]
                live.keep(~retire)
                if not len(live.ids):
                    break
                view = _view(np, n, m, t, c, live)
        if nature is not None:
            lose, win = chances(nature, t, live.dist)
            old[live.ids, t], new[live.ids, t] = sample(nature, lose, win, rng)
            mean = (win - lose) / GRAIN
        a, b = old[live.ids, t], new[live.ids, t]
        x, y, diff = live.x, live.y, view.diff
        mixed = x + y
        key = np.where(
            ((x == 0) | (x == t)) & (diff != 0), -diff, t + 1 + np.minimum(mixed, 2 * t - mixed)
        ).astype(np.int64)
        delta = b.astype(np.int16) - a
        width, size = 3 * t + 2, len(live.ids)
        code = (width * np.arange(size)[:, None] + key + t) * 3 + delta + 1
        matrix = np.bincount(code.ravel(), minlength=3 * width * size).reshape(size, width, 3)
        row, col = np.nonzero(matrix.any(2))
        counts = matrix[row, col]
        pred = forecasts[t][view.obs.kind[row], col]
        if t == 1 and c.forecast >= 4:
            pred[:, 0], pred[:, 1] = first_adjustment(
                n,
                m,
                live.loss[row],
                live.gain[row],
                view.obs.kind[row],
                pred[:, 0],
                pred[:, 1],
                np.where,
                np.minimum,
                np.maximum,
            )
        for i in (0, 1):
            sign = 1 - 2 * i
            act = stake(
                c, n, m, t, sign, view.ix[i], view.obs, np.where, np.minimum, np.maximum, root
            )
            raw = (6400 * pred[:, 0] - sign * c.tilt * act[row] * pred[:, 1]) / UNIT
            growth, tie = _wager(np, n, m, sign, row, counts, raw, act, c.floor)
            if mean is not None:
                dense = np.zeros((size, width))
                dense[row, col] = tie
                unit = act / (64 * (1 - sign * m / 100))
                drift = sign * unit[:, None] * mean
                rho = np.log1p(np.take_along_axis(dense, key + t, 1) + drift).sum(1)
                bare = np.log1p(drift + sign * unit[:, None] * (m / 100)).sum(1)
                share = np.exp(-live.dist[i] / UNITS)
                slack[i, live.ids] += share * -np.expm1(rho)
                plain[i, live.ids] += share * -np.expm1(bare)
                peak = max(peak, float(rho.max()))
            live.dist[i] -= growth
            w = live.dist[i]
            if not np.isfinite(w).all():
                raise ArithmeticError("nonfinite wealth")
            near = (w >= -EPS) & (w <= WIDTH - 1 + EPS) & (abs(w - np.rint(w)) < EPS)
            edge[live.ids] |= near
        live.x += a
        live.y += b
        live.joint += a & b
        live.rough += delta.sum(1, dtype=np.int32) ** 2
        live.loss += (delta < 0).sum(1, dtype=np.int32)
        live.gain += (delta > 0).sum(1, dtype=np.int32)
        live.cum[:, t + 1] = live.cum[:, t] + a.sum(1, dtype=np.int32)
        if t >= 3:
            k = (t + 1) // 2
            moved = 5 * abs((t + 1) * live.cum[:, k] - k * live.cum[:, t + 1])
            live.veto |= moved >= n * k * (t + 1 - k)
        left, right = live.dist <= 0
        done = left | right
        if done.any():
            rows = live.ids[done]
            call = (left & ~right & ~live.veto).astype(np.int8) - (right & ~left)
            verdict[rows], launches[rows] = call[done], 2 * t + 3
            final[:, rows] = live.dist[:, done]
            crossed[0, rows], crossed[1, rows] = left[done], right[done]
            live.keep(~done)
            if not len(live.ids):
                break
    final[:, live.ids] = live.dist
    trace = Trace(verdict, launches, look, final, crossed, slack, plain, peak, int(edge.sum()))
    for i in np.flatnonzero(edge).tolist():
        played = (int(launches[i]) - 1) // 2
        put(trace, i, replay(n, m, old[i], new[i], nature, rng, mean, played))
    return trace


class Stop(NamedTuple):
    verdict: int
    launches: int
    look: int
    distance: tuple[float, float]
    crossed: tuple[bool, bool]
    slack: tuple[float, float]
    plain: tuple[float, float]


def put(trace: Trace, i: int, stop: Stop) -> None:
    trace.verdict[i], trace.launches[i], trace.look[i] = stop.verdict, stop.launches, stop.look
    trace.distance[:, i], trace.crossed[:, i] = stop.distance, stop.crossed
    trace.slack[:, i], trace.plain[:, i] = stop.slack, stop.plain


def replay(
    n: int,
    m: int,
    old: Any,
    new: Any,
    nature: Nature | None = None,
    rng: Any = None,
    mean: Any = None,
    played: int = HORIZON,
) -> Stop:
    """One campaign through the exact state. Rounds from played on come from the adversary."""
    np = import_module("numpy")
    s = slack_stop.state(n, m)
    slack = [0.0, 0.0]
    plain = [0.0, 0.0]
    while running(s):
        t = s.round
        if nature is not None:
            dist = np.array([[span(*r)] for r in s.wealth_ratios()])
            lose, win = chances(nature, t, dist)
            mean = (win[0] - lose[0]) / GRAIN
            if t >= played:
                a, b = sample(nature, lose, win, rng)
                old[t], new[t] = a[0], b[0]
        if mean is not None:
            for side, (num, den) in enumerate(s.wealth_ratios()):
                vec, scale, units = s.forecast(side)
                sign = 1 - 2 * side
                unit = units / (64 * (1 - sign * m / 100))
                means = mean.tolist()
                rho = sum(
                    log1p(sign * unit * (e + m / 100 - v / scale))
                    for e, v in zip(means, vec, strict=True)
                )
                bare = sum(log1p(sign * unit * (e + m / 100)) for e in means)
                share = exp(log(num) - log(den) - log(GOAL))
                slack[side] += share * -expm1(rho)
                plain[side] += share * -expm1(bare)
        s.step_pairs(
            list(zip(old[t].astype(int).tolist(), new[t].astype(int).tolist(), strict=True))
        )
    ratios = s.wealth_ratios()
    crossed = s.crossings
    retired = s.held and not any(crossed) and s.round < HORIZON
    verdict = {Verdict.PASS: 1, Verdict.BLOCK: -1}.get(s.verdict, 0)
    return Stop(
        verdict,
        2 * s.round + 1,
        s.round if retired else 0,
        (span(*ratios[0]), span(*ratios[1])),
        crossed,
        (slack[0], slack[1]),
        (plain[0], plain[1]),
    )


def confirm(
    d: Design,
    old: Any,
    new: Any,
    trace: Trace,
    rows: Sequence[int],
    check: Check,
    mean: Any = None,
    nature: Nature | None = None,
) -> int:
    """Compare rows of a trace of recorded rounds with the exact state."""
    bad = 0
    for i in rows:
        stop = replay(d.tasks, d.points, old[i], new[i], nature, None, mean)
        same = (stop.verdict, stop.launches, stop.look) == (
            int(trace.verdict[i]),
            int(trace.launches[i]),
            int(trace.look[i]),
        )
        same &= stop.crossed == (bool(trace.crossed[0, i]), bool(trace.crossed[1, i]))
        for side in (0, 1):
            gap = abs(stop.distance[side] - float(trace.distance[side, i]))
            check.drift = max(check.drift, gap)
            same &= gap < 1e-6
            same &= abs(stop.slack[side] - float(trace.slack[side, i])) < 1e-9
            same &= abs(stop.plain[side] - float(trace.plain[side, i])) < 1e-9
        bad += not same
    return bad


def spread(count: int, k: int) -> list[int]:
    return sorted({j * (count - 1) // max(1, k - 1) for j in range(min(k, count))})


# Validity.


def rate(events: int, n: int, bound: F, delta: float, joint: float) -> Row:
    upper, wide = cp_upper(events, n, delta), cp_upper(events, n, joint)
    return dict(
        events=events,
        rate=round(events / n, 6),
        upper=round(upper, 6),
        joint_upper=round(wide, 6),
        bound=str(bound),
        share_of_bound=round(events / n / float(bound), 4),
        upper_within=upper <= bound,
        joint_upper_within=wide <= bound,
    )


def errors(n: int, tally: Sums, joint: float) -> Row:
    count = int(tally["campaigns"])
    bounds = [w / GOAL for w in START[n]]
    return dict(
        campaigns=count,
        mean_launches=round(tally["launches"] / count, 4),
        false_pass=rate(int(tally["PASS/verdicts"]), count, bounds[0], LEVEL, joint),
        false_block=rate(int(tally["BLOCK/verdicts"]), count, bounds[1], LEVEL, joint),
        pass_crossings=int(tally["PASS/crossings"]),
        block_crossings=int(tally["BLOCK/crossings"]),
    )


def pursue(n: int, m: int, w: Nature, count: int, plan: Plan, check: Check) -> Sums:
    """A law or an adversary against the walker, checked against both released engines."""
    np = import_module("numpy")
    d = Design("review", n, m)
    rng = generator("pursue", w.name, n, m)
    sums: Sums = defaultdict(float)
    peak = -inf
    for offset in range(0, count, plan.batch):
        size = min(plan.batch, count - offset)
        old = np.zeros((size, HORIZON, n), bool)
        new = old.copy()
        trace = walk(d, old, new, nature=w, rng=rng)
        peak = max(peak, trace.peak)
        if offset < plan.compared:
            # Rounds after a stop were never drawn. They cannot matter to a predictable rule.
            released, _ = slack_stop.score(d, old, new, 0)
            same = np.array_equal(released.verdict, trace.verdict)
            same &= np.array_equal(released.launches, trace.launches)
            check.expect(bool(same), "walker_agrees", f"{w.name} {n}:{m}", size)
        bad = confirm(d, old, new, trace, spread(size, plan.replays), check, nature=w)
        check.expect(not bad, "walker_exact", f"{w.name} {n}:{m}", plan.replays)
        check.counts["replayed_edges"] += trace.replayed
        tally_trace(n, trace, sums)
    check.expect(peak <= 1e-12, "compensator_sign", f"{w.name} {n}:{m} log rho {peak}")
    sums["peak"] = peak
    return sums


def duel(n: int, m: int, w: Nature, plan: Plan, check: Check) -> Sums:
    """An adversary against the exact state. The first campaigns are audited in rationals."""
    np = import_module("numpy")
    rng = generator("duel", w.name, n, m)
    tally: Sums = defaultdict(float)
    for j in range(plan.duels):
        s = slack_stop.state(n, m)
        wealth = list(START[n])
        audit = j < plan.audited
        modes: set[int] = set()
        while running(s):
            dist = np.array([[span(*r)] for r in s.wealth_ratios()])
            modes.add(int(w.choose(dist)[0]))
            lose, win = chances(w, s.round, dist)
            a, b = sample(w, lose, win, rng)
            pairs: list[Pair] = list(
                zip(a[0].astype(int).tolist(), b[0].astype(int).tolist(), strict=True)
            )
            if audit:
                laws = list(zip(lose[0].tolist(), win[0].tolist(), strict=True))
                bets = declared(s)
                for side in (0, 1):
                    rows = table(side, m, bets[side], n, check)
                    expectation(rows, laws, True, check)
                    wealth[side] *= settle(side, rows, pairs, check)
            s.step_pairs(pairs)
            if audit:
                ratios = s.wealth_ratios()
                for side in (0, 1):
                    check.expect(agrees(wealth[side], ratios[side]), "wealth", f"{w.name}")
        tally["campaigns"] += 1
        tally["PASS/verdicts"] += s.verdict == Verdict.PASS
        tally["BLOCK/verdicts"] += s.verdict == Verdict.BLOCK
        tally["PASS/crossings"] += s.crossings[0]
        tally["BLOCK/crossings"] += s.crossings[1]
        tally["launches"] += 2 * s.round + 1
        tally["switched"] += len(modes) > 1
    return tally


def wealth_row(n: int, sums: Sums) -> Row:
    """E[W/40] at the stop against the allowance, per direction, with the compensator."""
    out: Row = dict(largest_log_rho=round(sums["peak"], 12))
    for i, side in enumerate(SIDES):
        full = split(n, i, sums)
        kept = ("allowance", "total", "total_se", "compensator", "compensator_with_zero_shifts")
        out[side] = {k: full[k] for k in (*kept, "residual", "residual_se", "shares")}
    return out


def family() -> float:
    """Error given to each of the rates of the laws and adversaries sections together."""
    return 0.05 / (2 * len(DESIGNS) * (len(LAWS) + 2 * len(ADVERSARIES)))


def residuals(blocks: Sequence[Row]) -> Row:
    """Residuals of the allowance identity in standard errors, kept with their sign.

    A residual far below zero would mean more wealth than a supermartingale allows. One far
    above zero means that the sample missed wealth. W/40 at a crossing has a heavy tail, most
    of all under a law with much discordance, so the sample mean falls short more often than
    its standard error suggests.
    """
    ratios = [
        b[side]["residual"] / max(b[side]["residual_se"], 1e-12) for b in blocks for side in SIDES
    ]
    return dict(
        largest_residual_in_standard_errors=round(max(abs(z) for z in ratios), 3),
        lowest_residual_in_standard_errors=round(min(ratios), 3),
        highest_residual_in_standard_errors=round(max(ratios), 3),
    )


def summary(rows: list[Row]) -> Row:
    """What the rows of a validity section say together. A function of the rows alone."""
    kinds = ("false_pass", "false_block")
    worst = {s: max(rows, key=lambda r, s=s: r[s]["share_of_bound"]) for s in kinds}
    walked = [r["wealth"] for r in rows if "wealth" in r]
    names = ("law", "adversary", "engine", "n", "m")
    return dict(
        confidence=f"One-sided Clopper-Pearson upper limits. upper is at {LEVEL} for each rate "
        f"alone. joint_upper divides 0.05 over the {round(0.05 / family())} rates of the laws "
        "and adversaries sections.",
        bounds={
            str(n): dict(PASS=str(w[0] / GOAL), BLOCK=str(w[1] / GOAL)) for n, w in START.items()
        },
        rates_above_bound=sum(r[s]["rate"] > float(F(r[s]["bound"])) for r in rows for s in kinds),
        upper_limits_above_bound=sum(not r[s]["upper_within"] for r in rows for s in kinds),
        joint_upper_limits_above_bound=sum(
            not r[s]["joint_upper_within"] for r in rows for s in kinds
        ),
        largest_share_of_bound={
            s: {k: r[k] for k in names if k in r} | r[s] for s, r in worst.items()
        },
        largest_log_rho=max(w["largest_log_rho"] for w in walked),
        **residuals(walked),
        mean_launches_above_20=[
            {k: r[k] for k in (*names, "mean_launches") if k in r}
            for r in rows
            if r["mean_launches"] > 20
        ],
    )


def digest(rows: list[Row], check: Check) -> Row:
    return summary(rows) | dict(largest_walker_drift=round(check.drift, 12), **check.row())


def laws_section(plan: Plan, progress: Callable[[str], None]) -> Row:
    check = Check()
    rows: list[Row] = []
    for n, m in DESIGNS:
        every = natures(n, m)
        for name in LAWS:
            sums = pursue(n, m, every[name], plan.laws, plan, check)
            rows.append(
                dict(law=name, n=n, m=m, **errors(n, sums, family()), wealth=wealth_row(n, sums))
            )
            progress(f"law {name} {n}:{m} " + brief(rows[-1]))
    return dict(rows=rows, **digest(rows, check))


def adversaries_section(plan: Plan, progress: Callable[[str], None]) -> Row:
    check = Check()
    rows: list[Row] = []
    for n, m in DESIGNS:
        every = natures(n, m)
        for name in ADVERSARIES:
            tally = duel(n, m, every[name], plan, check)
            rows.append(
                dict(
                    adversary=name,
                    engine="exact_state",
                    n=n,
                    m=m,
                    **errors(n, tally, family()),
                    campaigns_that_switched_law=int(tally["switched"]),
                )
            )
            progress(f"exact state {name} {n}:{m} " + brief(rows[-1]))
            sums = pursue(n, m, every[name], plan.chases, plan, check)
            rows.append(
                dict(
                    adversary=name,
                    engine="walker",
                    n=n,
                    m=m,
                    **errors(n, sums, family()),
                    wealth=wealth_row(n, sums),
                )
            )
            progress(f"walker {name} {n}:{m} " + brief(rows[-1]))
    modes = {name: list(natures(100, 2)[name].modes) for name in ADVERSARIES}
    audit = dict(
        least_factor=str(check.least),
        largest_null_product_below_one=round(float(check.peak), 12),
    )
    return dict(modes=modes, rows=rows, rational_audit=audit, **digest(rows, check))


def brief(row: Row) -> str:
    return (
        f"{row['false_pass']['events']} PASS and {row['false_block']['events']} BLOCK "
        f"of {row['campaigns']}, {row['mean_launches']} launches"
    )


# Allowance.


def stress_cell(source: str, n: int, m: int, shape: str) -> tuple[Row, Any, Any]:
    """A taskwise stress cell of the benchmark, its panel and each task's expected difference."""
    stress = import_module("bench.night_stress")
    d = Design(source, n, m)
    data = stress.panel(source, n)
    rate_ = F(int(data.sum()), data.size)
    disagreement = F(int((data[:, 0] != data[:, 1]).sum()), data.size // 2)
    spec: Row = dict(
        stage="primary",
        source=source,
        n=n,
        m=m,
        shape=shape,
        layout="taskwise",
        **stress.law(d, shape, rate_, disagreement),
    )
    thin = spec["thinning"][0] / spec["thinning"][1]
    # A random orientation of a historical pair gives both arms the task's pooled rate.
    # Thinning removes a candidate pass with chance thin, so E[D_i] = -thin * rate_i.
    mean = -thin * data.reshape(-1, n).mean(0)
    return spec, data, mean


def moments(values: Any) -> tuple[float, float]:
    return float(values.sum()), float((values * values).sum())


def tally_trace(n: int, trace: Trace, sums: Sums) -> None:
    """Add one batch to the sums behind the split of both allowances."""
    np = import_module("numpy")
    any_cross = trace.crossed[0] | trace.crossed[1]
    retired = trace.look > 0
    end = ~any_cross & ~retired
    sums["campaigns"] += len(trace.verdict)
    sums["launches"] += int(trace.launches.sum())
    sums["both_crossed"] += int((trace.crossed[0] & trace.crossed[1]).sum())
    sums["withheld_pass"] += int(
        (trace.crossed[0] & ~trace.crossed[1] & (trace.verdict != 1)).sum()
    )
    for i, side in enumerate(SIDES):
        x = np.exp(-trace.distance[i] / UNITS)
        own = trace.crossed[i]
        sums[f"{side}/verdicts"] += int((trace.verdict == 1 - 2 * i).sum())
        sums[f"{side}/crossings"] += int(own.sum())
        sums[f"{side}/overshoot"] += float(((x - 1) * own).sum())
        sums[f"{side}/other"] += float((x * (any_cross & ~own)).sum())
        sums[f"{side}/horizon"] += float((x * end).sum())
        for t in LOOKS:
            sums[f"{side}/retired/{t}"] += float((x * (trace.look == t)).sum())
        coin = np.minimum(1, x)
        sums[f"{side}/coin_retired"] += float((coin * retired).sum())
        sums[f"{side}/coin_horizon"] += float((coin * end).sum())
        for name, values in (("total", x), ("coin", coin), ("closed", x + trace.slack[i])):
            first, second = moments(values)
            sums[f"{side}/{name}"] += first
            sums[f"{side}/{name}/squares"] += second
        sums[f"{side}/slack"] += float(trace.slack[i].sum())
        sums[f"{side}/plain"] += float(trace.plain[i].sum())
    for t in LOOKS:
        sums[f"retired/{t}"] += int((trace.look == t).sum())


def error_of(sums: Sums, key: str) -> float:
    count = sums["campaigns"]
    mean = sums[key] / count
    return sqrt(max(0.0, sums[f"{key}/squares"] / count - mean * mean) / count)


def split(n: int, i: int, sums: Sums) -> Row:
    """One direction's allowance at the margin, as probabilities and as shares of W0/40."""
    side, count = SIDES[i], sums["campaigns"]
    budget = float(START[n][i] / GOAL)
    parts = dict(
        crossing=sums[f"{side}/crossings"] / count,
        overshoot=sums[f"{side}/overshoot"] / count,
        retired=sum(sums[f"{side}/retired/{t}"] for t in LOOKS) / count,
        other_direction_crossed=sums[f"{side}/other"] / count,
        round_20=sums[f"{side}/horizon"] / count,
    )
    total = sums[f"{side}/total"] / count
    slack = sums[f"{side}/slack"] / count
    plain = sums[f"{side}/plain"] / count
    return dict(
        allowance=round(budget, 6),
        verdict_rate=round(sums[f"{side}/verdicts"] / count, 6),
        parts={k: round(v, 6) for k, v in parts.items()},
        retired_by_look={str(t): round(sums[f"{side}/retired/{t}"] / count, 6) for t in LOOKS},
        total=round(total, 6),
        total_se=round(error_of(sums, f"{side}/total"), 6),
        compensator=round(slack, 6),
        compensator_with_zero_shifts=round(plain, 6),
        residual=round(budget - total - slack, 6),
        residual_se=round(error_of(sums, f"{side}/closed"), 6),
        coin=round(sums[f"{side}/coin"] / count, 6),
        shares={k: round(v / budget, 4) for k, v in (parts | dict(compensator=slack)).items()},
    )


def alternative(n: int, sums: Sums) -> Row:
    """What a committed coin or a final fair bet could add where PASS is correct."""
    count = sums["campaigns"]
    crossing = sums["PASS/crossings"] / count
    coin = sums["PASS/coin"] / count
    return dict(
        correct=round(sums["PASS/verdicts"] / count, 6),
        pass_crossing=round(crossing, 6),
        coin=round(coin, 6),
        coin_se=round(error_of(sums, "PASS/coin"), 6),
        most_added=round(coin - crossing, 6),
        added_at_retirement=round(sums["PASS/coin_retired"] / count, 6),
        added_by_retirement_look={
            str(t): round(sums[f"PASS/retired/{t}"] / count, 6) for t in LOOKS
        },
        added_at_round_20=round(sums["PASS/coin_horizon"] / count, 6),
        added_when_block_crossed=round(sums["PASS/other"] / count, 6),
        false_block=round(sums["BLOCK/verdicts"] / count, 6),
        block_coin=round(sums["BLOCK/coin"] / count, 6),
        block_allowance=round(float(START[n][1] / GOAL), 6),
    )


def allowance_cell(source: str, n: int, m: int, shape: str, plan: Plan, check: Check) -> Row:
    np = import_module("numpy")
    stress = import_module("bench.night_stress")
    spec, data, mean = stress_cell(source, n, m, shape)
    d = Design(source, n, m)
    rng = generator("allowance", source, n, m, shape)
    sums: Sums = defaultdict(float)
    peak = -inf
    for offset in range(0, plan.cells, plan.batch):
        size = min(plan.batch, plan.cells - offset)
        old, new = stress.draw(spec, data, rng, size)
        at_margin = shape == "uniform_m"
        trace = walk(d, old, new, mean=mean if at_margin else None)
        peak = max(peak, trace.peak)
        if offset < plan.compared:
            released, _ = slack_stop.score(d, old, new, 0)
            same = np.array_equal(released.verdict, trace.verdict)
            same &= np.array_equal(released.launches, trace.launches)
            check.expect(bool(same), "walker_agrees", f"{source} {n}:{m} {shape}", size)
        bad = confirm(
            d, old, new, trace, spread(size, plan.replays), check, mean if at_margin else None
        )
        check.expect(not bad, "walker_exact", f"{source} {n}:{m} {shape}", plan.replays)
        check.counts["replayed_edges"] += trace.replayed
        tally_trace(n, trace, sums)
    count = sums["campaigns"]
    row: Row = dict(
        source=source,
        n=n,
        m=m,
        shape=shape,
        loss=spec["loss"],
        campaigns=int(count),
        mean_launches=round(sums["launches"] / count, 4),
        retired_share={str(t): round(sums[f"retired/{t}"] / count, 6) for t in LOOKS},
    )
    if shape == "uniform_m":
        check.expect(peak <= 1e-12, "compensator_sign", f"log rho {peak}")
        row |= dict(
            both_crossed=int(sums["both_crossed"]),
            withheld_pass=int(sums["withheld_pass"]),
            largest_log_rho=round(peak, 12),
            PASS=split(n, 0, sums),
            BLOCK=split(n, 1, sums),
        )
    else:
        row |= alternative(n, sums)
    return row


def allowance_section(plan: Plan, progress: Callable[[str], None]) -> Row:
    check = Check()
    margin: list[Row] = []
    below: list[Row] = []
    for source in SOURCES:
        for n, m in DESIGNS:
            for shape in SHAPES:
                row = allowance_cell(source, n, m, shape, plan, check)
                (margin if shape == "uniform_m" else below).append(row)
                progress(f"allowance {source} {n}:{m} {shape} {row['mean_launches']}")
    return dict(
        units="Probabilities and expectations of wealth / 40. A direction's parts are the chance "
        "of its own crossing, the overshoot E[(W/40 - 1); crossing], and W/40 left at a "
        "retirement, when only the other direction crossed, and at round 20. total is their "
        "sum, E[W/40] at the stop. compensator is what the round products give away in "
        "expectation. residual is allowance - total - compensator and has mean zero. shares "
        "are fractions of the allowance. coin is E[min(1, W/40)] at the stop.",
        margin=margin,
        below_margin=below,
        **residuals(margin),
        largest_walker_drift=round(check.drift, 12),
        **check.row(),
    )


# Receipt.


def quiet(_: str) -> None:
    """No progress lines."""


def report(
    plan: Plan, only: Sequence[str] = SECTIONS, progress: Callable[[str], None] | None = None
) -> Row:
    if not only or set(only) - set(SECTIONS) or len(set(only)) != len(only):
        raise ValueError("unknown or repeated section")
    say = progress or quiet
    runs: dict[str, Callable[[Plan, Callable[[str], None]], Row]] = dict(
        exact=exact_section,
        predictability=predictability_section,
        laws=laws_section,
        adversaries=adversaries_section,
        allowance=allowance_section,
    )
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        domain=DOMAIN,
        policy={f"{n}:{m}": slack_stop.policy(n, m).digest for n, m in DESIGNS},
        plan=plan._asdict(),
        quick=plan != FULL,
        sections={name: runs[name](plan, say) for name in SECTIONS if name in only},
    )


def join(parts: Sequence[Row]) -> Row:
    """Merge partial receipts of one plan and one policy."""
    head = {k: v for k, v in parts[0].items() if k != "sections"}
    sections: Row = {}
    for part in parts:
        if {k: v for k, v in part.items() if k != "sections"} != head:
            raise ValueError("receipts of different runs")
        if set(sections) & set(part["sections"]):
            raise ValueError("a section appears twice")
        sections |= part["sections"]
    # Summaries are functions of the rows. Recomputing them keeps parts written earlier current.
    for name in ("laws", "adversaries"):
        if name in sections:
            sections[name] = sections[name] | summary(sections[name]["rows"])
    if "allowance" in sections:
        sections["allowance"] = sections["allowance"] | residuals(sections["allowance"]["margin"])
    return head | dict(sections={name: sections[name] for name in SECTIONS if name in sections})


def integers(x: Any, path: str = "") -> list[tuple[str, int]]:
    """Every integer of a receipt with its place. Booleans and decimals are left out."""
    if isinstance(x, bool):
        return []
    if isinstance(x, int):
        return [(path, x)]
    if isinstance(x, dict):
        return [z for k in sorted(x) for z in integers(x[k], f"{path}/{k}")]
    if isinstance(x, list):
        return [z for i, v in enumerate(x) for z in integers(v, f"{path}/{i}")]
    return []


def fingerprint(doc: Row) -> str:
    """A digest of the counts of a receipt, which do not depend on the last digit of a float."""
    return sha256(dump(integers(doc["sections"]))).hexdigest()


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--quick", action="store_true")
    cli.add_argument("--only", default=",".join(SECTIONS))
    cli.add_argument("--join", type=Path, nargs="+")
    args = cli.parse_args(argv)
    if args.out.exists():
        raise SystemExit("refusing to overwrite an existing receipt")
    if args.join:
        doc = join([read(path) for path in args.join])
    else:
        plan = QUICK if args.quick else FULL
        doc = report(plan, args.only.split(","), lambda line: print(line, flush=True))
    if not doc["quick"] and list(doc["sections"]) == list(SECTIONS):
        # Ties the stored receipt to this code: tests recompute the quick counts.
        doc["quick_integers_sha256"] = fingerprint(report(QUICK))
    write(args.out, doc)


if __name__ == "__main__":
    main()
