"""Best oracle found for ARCI's betting kernel on 72 near-margin alternatives.

Run python -B -m bench.apex_kernel --out NEW.json in the validator environment with one
thread. It needs NumPy and SciPy and takes about 12 CPU-minutes. Pass --check OLD.json
to recompute everything and compare. Nothing is simulated and no random stream is opened.

Scope. The 72 taskwise stress alternatives without swaps: 24 panel designs at a mean
loss of 0.5, 0.75 or 1.25 times the margin. Tasks are independent, rounds are
independent, and task i loses or gains with the exact probabilities of
bench.margin_information.task_law. Only the correct direction is followed: PASS below
the margin and BLOCK above it.

State. The distance d = 32 log2(40 / wealth) starts from arci.sparse.INITIAL, a verdict
needs d <= 0, and at most 20 rounds are played. A round costs two launches after one
discovery launch, so a mean of 20 launches is a mean of 9.5 rounds.

Oracle. The law of the cell is known. Rounds are independent, so (round, d) is a
sufficient state and no history-dependent rule can do better inside the same kernel.
For a price c per round

    U_t(d) = max(R(d), max_a E[1{d' <= 0} + 1{d' > 0} U_{t+1}(d')] - c),  U_20 = R,

with R = 0. The smallest c >= 0 whose rule has mean rounds at most 9.5 is located
exactly, as the kink of a convex dual (see budgeted). "power" and "rounds" belong to
that rule, followed forward on the same grid without simulation. Mean rounds move in
steps as c moves, so that rule can leave budget unused. "level" adds c times the unused
budget. It is the value of one coin between the two rules that meet at that price, and
no rule on this grid with the same bets and mean budget exceeds it. Comparisons use it.

Variants, by their names in the report.
a    One common stake 1..63 and zero shifts. The round factor depends on the loss and
     gain counts (L, G) only, and their joint law is exact. Stake 0 wastes a round and
     is never needed.
b    The same with oracle shifts: the mean difference of each task, centered and
     projected by bench.next_predict.project so that every factor stays at or above
     1/64. The round log factor is then a sum over tasks and its law is built by
     convolution. Stake 63 leaves no room for a shift and keeps the exact law.
c    Variant a plus the round factors (1 - pi) + pi * product for pi in 1/4, 1/2, 3/4
     and a subset of stakes. A convex combination of valid round factors is valid.
all  Every bet of a, b and c and the same mixtures of the shifted bets, chosen freely
     in each state. An addition to the brief. The largest family searched.
coin Variant a with the committed-coin credit R(d) = min(1, 2^(-d/32)) at any stop.
     A labelled secondary. Its level is expected credit, not a deterministic verdict.
initial_one  Variant a at 200 tasks with initial wealth one. A labelled sensitivity.
forced  Variant a without stopping for futility: exactly 9 or 10 rounds unless 40 is
     reached, and the coin between two neighbouring horizons that spends a mean of 9.5.
looks  Variant a when a stop for futility is allowed only after 2, 3, 4, 5, 7, 9, 12
     or 16 completed rounds, the looks of the near-margin policy. An addition.
free  Variant a with no price: the 20-round cap alone.
equal_cost  Variant a at the mean rounds that the near-margin policy spent in the cell.

What the figures are. Each is the best rule found inside one family of predictable
bets, for one alternative at a time, with knowledge no policy has. Variant b fixes
the shifts and does not search over them, and the list of families is not exhaustive.
So these are oracles for the architecture and not proofs of a limit. No single policy
attains 72 of them together. The opposite direction, the error and baseline monitors
and the cost of learning the law are left out, and each could only lower a figure.

Numerics. U is kept on a grid of step STEP up to TOP, with linear interpolation. An
increment x from a grid point is split between the two neighbouring points, which is
the same interpolation. The crossing probability from each grid point is exact for the
round law. The point d = 0 stands for a distance just above zero. Beyond TOP the value
at TOP is used. Tails of (L, G) below TAIL in total are dropped and the rest is
renormalized. The convolution for b uses a lattice of SIZE points per stake, each task
atom split between two lattice points with its mean kept.

Checks, all on variant a. Every cell: the level under a coarser and a finer grid, and
with the exact round law replaced by the convolution at zero shifts. The first panel of
each design: the level under a higher TOP, and a bracket that uses no interpolation.
Its lower end is a rule that rounds wealth down to a grid of step FINE after every
round, which real wealth can follow. Its upper end rounds wealth up, which no real
rule can beat. The interpolated level should lie inside.

Comparison. Correct-decision counts of the near-margin policy and of K10 are read from
the scored pack for comparison only. Nothing here was tuned on them. Each carries Monte
Carlo error of about 0.2 points per cell, and the oracle figures carry none.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections.abc import Callable, Sequence
from fractions import Fraction as F
from hashlib import sha256
from importlib import import_module
from math import ceil, floor, fsum, log2, sqrt
from pathlib import Path
from typing import Any, NamedTuple

from arci import sparse
from bench import margin_information as mi
from bench.next_predict import UNIT, project
from bench.slack_stop_model import LOOKS
from bench.tuned.archive import dump, read, write

VERSION = "apex-kernel/1"
HERE = Path(__file__).parent
PACK = HERE / "slack_scored.json.gz"
SCORED = "f2801c1a1786ac93358aa2696d46c9402dd62340240cc4b421347186b10231ee"
REPORT = "2382faa0ad85ffada6759718167ebeb4847bf49ca31bda45e718cca976769aca"
HORIZON = 20
BUDGET = 9.5
TARGET = 40
RESOLUTION = 32
STEP = 0.5
TOP = 512.0
STEPS = (1.0, 0.25)
HIGHER = 1024.0
FINE = 1 / 32
STAKES = tuple(range(1, 64))
MIX = (25, 50, 75)
MIX_STAKES = (8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 63)
TAIL = 1e-12
TIE = 1e-12
GAP = 1e-11
LIMIT = 200
SIZE = 1 << 15
REACH = 16.0
NOISE = 1e-15
DRIFT = 1e-8
PLACES = 6
FAMILY = F(1, 20)
FIGURES = (
    "a",
    "b",
    "c",
    "all",
    "coin",
    "looks",
    "initial_one",
    "forced_9",
    "forced_10",
    "forced_level",
    "free",
    "equal_cost",
)
SCOPE = (
    "Offline calculation on the taskwise stress laws without swaps. Each figure is the best "
    "rule found for one alternative by an oracle that knows its law. It is not a proof of a "
    "limit, no single policy attains all of them, and it promises nothing about field "
    "performance or release eligibility."
)
Types = Sequence[tuple[int, F, F]]
Atoms = list[tuple[Any, Any]]
Label = tuple[int, int, int]
Key = tuple[str, int, int, str]
Row = dict[str, Any]


class Kernel(NamedTuple):
    """Round laws of every action on one distance grid."""

    step: float
    cross: Any
    zero: Any
    far: Any
    spectrum: Any
    labels: tuple[Label, ...]


class Rule(NamedTuple):
    """Value at the start and the stake and stop tables that attain it."""

    value: float
    act: Any
    stop: Any


class Outcome(NamedTuple):
    power: float
    rounds: float
    credit: float


def start(n: int, sign: int) -> float:
    """Distance of the initial wealth of one direction from 40."""
    num, den = sparse.INITIAL[n][0 if sign == 1 else 1]
    return RESOLUTION * log2(TARGET * den / num)


def factors(points: int, sign: int, stakes: Sequence[int]) -> Any:
    """Distance gained per task with zero shifts, for a difference of -1, 0 and 1."""
    np = import_module("numpy")
    den = 64 * (100 - sign * points)
    return np.array(
        [
            [RESOLUTION * log2((den + sign * a * (100 * d + points)) / den) for d in (-1, 0, 1)]
            for a in stakes
        ]
    )


def count_law(types: Types, tail: float = TAIL) -> tuple[Any, Any, Any, float]:
    """Joint law of the loss and gain counts of one round, then its far tails are dropped."""
    np = import_module("numpy")
    n = sum(count for count, _, _ in types)
    joint = np.zeros((n + 1, n + 1))
    joint[0, 0] = 1.0
    for count, loss, gain in types:
        lose, win = float(loss), float(gain)
        if min(lose, win) < 0 or lose + win > 1:
            raise ValueError("invalid task law")
        if lose + win == 0:
            continue
        for _ in range(count):
            moved = joint * (1 - lose - win)
            moved[1:] += lose * joint[:-1]
            moved[:, 1:] += win * joint[:, :-1]
            joint = moved
    flat = joint.ravel()
    order = np.argsort(-flat, kind="stable")
    cut = int(np.searchsorted(np.cumsum(flat[order]), 1 - tail)) + 1
    kept = np.sort(order[:cut][flat[order[:cut]] > 0])
    mass = flat[kept]
    dropped = fsum(flat[order[cut:]].tolist())
    return kept // (n + 1), kept % (n + 1), mass / mass.sum(), dropped


def exact_atoms(types: Types, points: int, sign: int, stakes: Sequence[int]) -> tuple[Atoms, float]:
    """Distance gained in a round by each zero-shift stake, on the atoms of (L, G)."""
    n = sum(count for count, _, _ in types)
    losses, gains, mass, dropped = count_law(types)
    logs = factors(points, sign, stakes)
    ties = n - losses - gains
    return [(losses * a + ties * b + gains * c, mass) for a, b, c in logs], dropped


def mixed(atoms: Atoms, labels: Sequence[Label]) -> tuple[Atoms, list[Label]]:
    """The factors (1 - pi) + pi * product for every pi in MIX and unmixed stake in MIX_STAKES."""
    np = import_module("numpy")
    out: Atoms = []
    names: list[Label] = []
    for percent in MIX:
        for (x, p), (whole, stake, turned) in zip(atoms, labels, strict=True):
            if whole == 100 and stake in MIX_STAKES:
                y = np.logaddexp2(log2(1 - percent / 100), log2(percent / 100) + x / RESOLUTION)
                out.append((RESOLUTION * y, p))
                names.append((percent, stake, turned))
    return out, names


def offsets(types: Types, points: int, sign: int, stake: int) -> list[float]:
    """Oracle shift of each type: its mean difference, centered and projected to the floor."""
    scores: list[int] = []
    for count, loss, gain in types:
        scores += [round((gain - loss) * UNIT)] * count
    values, den = project(scores, points, sign, stake, 1)
    if sum(values):
        raise ArithmeticError("shifts do not sum to zero")
    out: list[float] = []
    at = 0
    for count, _, _ in types:
        out.append(values[at] / den)
        at += count
    return out


def shifted_atoms(
    types: Types,
    points: int,
    sign: int,
    stake: int,
    shifts: Sequence[float],
    size: int = SIZE,
) -> tuple[Any, Any, float]:
    """Law of the distance gained in a round with one shift per type, by convolution.

    Each task moves the sum from its tie value by one of two amounts. Every amount is
    split between two points of a lattice with its mean kept, and the lattice law is the
    inverse transform of the product of the task transforms. The third value returned is
    the error of the lattice mean, which would reveal mass wrapped around the lattice.
    """
    np = import_module("numpy")
    margin = points / 100
    bet = sign * stake / (64 * (1 - sign * margin))
    const = mean = var = reach = 0.0
    moves: list[tuple[int, tuple[tuple[float, float], ...]]] = []
    for (count, loss, gain), shift in zip(types, shifts, strict=True):
        low, tie, high = (1 + bet * (d + margin - shift) for d in (-1, 0, 1))
        if min(low, tie, high) < (1 - 1e-9) / 64:
            raise ArithmeticError("factor below the floor")
        const += count * RESOLUTION * log2(tie)
        pair = tuple(
            (float(p), RESOLUTION * log2(v / tie)) for p, v in ((loss, low), (gain, high)) if p
        )
        if pair:
            first = sum(p * x for p, x in pair)
            mean += count * first
            var += count * (sum(p * x * x for p, x in pair) - first * first)
            reach = max(reach, *(abs(x) for _, x in pair))
            moves.append((count, pair))
    if not moves:
        return np.array([const]), np.array([1.0]), 0.0
    delta = (2 * REACH * sqrt(var) + 4 * reach) / size
    freq = np.arange(size // 2 + 1)
    roots = np.exp(-2j * np.pi * np.arange(size) / size)
    total = np.ones(size // 2 + 1, dtype=complex)
    for count, pair in moves:
        phi = np.full(size // 2 + 1, 1 - sum(p for p, _ in pair), dtype=complex)
        for p, x in pair:
            low = floor(x / delta)
            part = x / delta - low
            phi += p * (1 - part) * roots[(low * freq) % size]
            phi += p * part * roots[((low + 1) * freq) % size]
        while count:
            if count & 1:
                total *= phi
            count >>= 1
            if count:
                phi = phi * phi
    law = np.fft.irfft(total, size)
    origin = floor(mean / delta) - size // 2
    index = origin + (np.arange(size) - origin) % size
    keep = law > NOISE
    mass = law[keep] / law[keep].sum()
    x = const + delta * index[keep]
    return x, mass, abs(float(mass @ x) - const - mean)


def build(
    atoms: Atoms,
    labels: Sequence[Label],
    step: float = STEP,
    top: float = TOP,
    rounding: int = 0,
) -> Kernel:
    """Split every increment between two grid points and tabulate what each action does.

    From grid point j an increment with lattice floor k reaches 40 when k >= j. Otherwise
    it lands between points j - k - 1 and j - k. cross is the probability of reaching 40,
    zero the mass given to point 0, far the mass that leaves the top of the grid, and
    spectrum the transform of the remaining weights, indexed by k modulo twice the size.

    A negative rounding moves every increment down to the grid instead and drops what
    leaves the top. A rule on that grid can be played with real wealth by never counting
    more than the grid says. A positive rounding moves every increment up, which no real
    rule can beat because more wealth is never worse.
    """
    np = import_module("numpy")
    size = round(top / step)
    if size < 2 or size * step != top or len(atoms) != len(labels):
        raise ValueError("invalid grid or labels")
    width = 2 * size + 4
    low = np.zeros((len(atoms), width))
    high = np.zeros((len(atoms), width))
    for row, (x, p) in enumerate(atoms):
        at = np.clip(np.asarray(x) / step, -(size + 1), size + 1)
        base = np.floor(at)
        part = at - base
        if rounding:
            part = np.ceil(part) if rounding > 0 else np.zeros_like(part)
        index = base.astype(np.int64) + size + 1
        low[row] = np.bincount(index, p * (1 - part), width)
        high[row] = np.bincount(index + 1, p * part, width)
    both = low + high
    above = np.cumsum(both[:, ::-1], axis=1)[:, ::-1]
    zero = high[:, size + 1 : 2 * size + 2]
    cross = above[:, size + 1 : 2 * size + 2] - zero
    far = np.cumsum(both, axis=1)[:, : size + 1]
    if rounding < 0:
        far = np.zeros_like(far)
    ring = np.concatenate([both[:, size + 1 : 2 * size + 1], both[:, 1 : size + 1]], axis=1)
    return Kernel(step, cross, zero, far, np.fft.rfft(ring, axis=1), tuple(labels))


def credit(k: Kernel) -> Any:
    """Committed-coin credit at each grid point: the chance that 40U is below the wealth."""
    np = import_module("numpy")
    return np.minimum(1.0, 2.0 ** (-k.step * np.arange(k.cross.shape[1]) / RESOLUTION))


def split(k: Kernel, distance: float) -> tuple[int, float]:
    at = distance / k.step
    low = floor(at)
    if not 0 <= low < k.cross.shape[1] - 1:
        raise ValueError("start outside the grid")
    return low, at - low


def solve(
    k: Kernel,
    distance: float,
    price: float,
    *,
    horizon: int = HORIZON,
    reward: Any = None,
    futility: bool = True,
    looks: Sequence[int] | None = None,
) -> Rule:
    """Backward induction for one price per round. Ties go to stopping and to low stakes.

    Without futility the rule stops only at 40 or at the horizon. With looks it may also
    stop after the listed numbers of completed rounds and at no other time.
    """
    np = import_module("numpy")
    size = k.cross.shape[1] - 1
    rest = np.zeros(size + 1) if reward is None else reward
    value = rest.copy()
    act = np.zeros((horizon, size + 1), dtype=np.int64)
    stop = np.zeros((horizon, size + 1), dtype=bool)
    padded = np.zeros(2 * size)
    for t in range(horizon - 1, -1, -1):
        padded[1 : size + 1] = value[1:]
        moved = np.fft.irfft(k.spectrum * np.fft.rfft(padded), 2 * size, axis=1)[:, : size + 1]
        total = k.cross + moved + k.zero * value[0] + k.far * value[size]
        best = total.max(axis=0)
        act[t] = (total >= best - TIE).argmax(axis=0)
        go = best - price
        if futility and (looks is None or t in looks):
            stop[t] = go <= rest + TIE
        value = np.where(stop[t], rest, go)
    low, part = split(k, distance)
    return Rule(float((1 - part) * value[low] + part * value[low + 1]), act, stop)


def follow(
    k: Kernel,
    rule: Rule,
    distance: float,
    reward: Any = None,
    trace: list[tuple[float, float]] | None = None,
) -> Outcome:
    """Carry the starting mass forward under a rule. The adjoint of the backward step.

    trace receives, for each round that is played at all, the probability of playing it
    and the probability of reaching 40 in it.
    """
    np = import_module("numpy")
    size = k.cross.shape[1] - 1
    mass = np.zeros(size + 1)
    low, part = split(k, distance)
    mass[low], mass[low + 1] = 1 - part, part
    power = rounds = paid = 0.0
    for act, stop in zip(rule.act, rule.stop, strict=True):
        if reward is not None:
            paid += float(mass[stop] @ reward[stop])
        mass = np.where(stop, 0.0, mass)
        live = np.flatnonzero(mass)
        if not len(live):
            break
        chosen = act[live]
        playing, reached = float(mass.sum()), float(mass[live] @ k.cross[chosen, live])
        rounds += playing
        power += reached
        if trace is not None:
            trace.append((playing, reached))
        used, place = np.unique(chosen, return_inverse=True)
        spread = np.zeros((len(used), 2 * size))
        spread[place, live] = mass[live]
        moved = (np.fft.rfft(spread, axis=1) * np.conj(k.spectrum[used])).sum(axis=0)
        after = np.zeros(size + 1)
        after[1:] = np.fft.irfft(moved, 2 * size)[1 : size + 1]
        after[0] = mass[live] @ k.zero[chosen, live]
        after[size] += mass[live] @ k.far[chosen, live]
        mass = np.maximum(after, 0.0)
    if reward is not None:
        paid += float(mass @ reward)
    return Outcome(power, rounds, power + paid)


class Budgeted(NamedTuple):
    """Rule at the smallest feasible price, and the dual value at the exact budget."""

    price: float
    rule: Outcome
    level: float
    evaluations: int
    tables: Rule


def budgeted(
    k: Kernel,
    distance: float,
    *,
    budget: float = BUDGET,
    horizon: int = HORIZON,
    reward: Any = None,
    looks: Sequence[int] | None = None,
    guess: float = 0.0,
) -> Budgeted:
    """Smallest price per round whose rule spends at most the budget.

    g(c) = max over rules of [credit - c * rounds] + c * budget is convex and piecewise
    linear, and each evaluation gives a value and the slope budget - rounds. Its minimum
    is the best credit of any coin between rules with mean rounds equal to the budget.
    The tangents at a price that overspends and at one that does not meet at a price in
    between, at a value that no g can go below. When g there equals that value, no other
    rule is optimal in between: that price is the smallest feasible one, the feasible rule
    is optimal from there on and the common value is the minimum of g.
    """

    def run(price: float) -> tuple[Outcome, Rule]:
        rule = solve(k, distance, price, horizon=horizon, reward=reward, looks=looks)
        return follow(k, rule, distance, reward), rule

    over, tables = run(0.0)
    if over.rounds <= budget:
        return Budgeted(0.0, over, over.credit, 1, tables)
    low, high, count = 0.0, max(guess, 0.0) * 33 / 32 or 1 / 64, 2
    under, tables = run(high)
    while under.rounds > budget:
        low, over, high = high, under, 2 * high
        under, tables = run(high)
        count += 1
    while True:
        left, right = budget - over.rounds, budget - under.rounds
        start_value = over.credit + low * left
        end_value = under.credit + high * right
        at = (end_value - start_value + left * low - right * high) / (left - right)
        at = min(max(at, low), high)
        level = start_value + left * (at - low)
        if at in (low, high) or count >= LIMIT:
            return Budgeted(at, under, level, count, tables)
        out, rule = run(at)
        count += 1
        if out.credit + at * (budget - out.rounds) <= level + GAP:
            return Budgeted(at, under, level, count, tables)
        if out.rounds > budget:
            low, over = at, out
        else:
            high, under, tables = at, out, rule


def forced(k: Kernel, distance: float, budget: float = BUDGET) -> Row:
    """No stop for futility: exactly h rounds unless 40 is reached, for h = 9, 10 and up.

    level is the crossing probability of a coin between two neighbouring horizons whose
    mean rounds equal the budget, or of the full horizon when even that spends less.
    """
    out: Row = {}
    before = Outcome(0.0, 0.0, 0.0)
    for horizon in range(9, HORIZON + 1):
        now = follow(k, solve(k, distance, 0.0, horizon=horizon, futility=False), distance)
        if horizon in (9, 10):
            out[f"rounds_{horizon}"] = dict(power=places(now.power), rounds=places(now.rounds))
        if now.rounds > budget and horizon > 9:
            weight = (budget - before.rounds) / (now.rounds - before.rounds)
            level = (1 - weight) * before.power + weight * now.power
            return dict(**out, level=places(level), horizons=[horizon - 1, horizon])
        before = now
    return dict(**out, level=places(before.power), horizons=[HORIZON, HORIZON])


def bracket(
    atoms: Atoms,
    labels: Sequence[Label],
    distance: float,
    price: float,
    step: float,
    budget: float = BUDGET,
) -> tuple[float, float]:
    """Bounds on the best level with real wealth, free of interpolation.

    Below: two rules on the grid that rounds wealth down, at prices whose mean rounds lie
    on either side of the budget, and a coin between them that spends it exactly. Above:
    the dual value on the grid that rounds wealth up, at the given price. Any price gives
    valid bounds, and the price of the interpolated grid gives close ones.
    """
    safe = build(atoms, labels, step, TOP, -1)
    begin = ceil(distance / step) * step

    def run(at: float) -> Outcome:
        return follow(safe, solve(safe, begin, at), begin)

    near = other = run(price)
    over, at, ratio = near.rounds > budget, price, 51 / 50
    while (other.rounds > budget) == over and at:
        near = other
        at = at * ratio if over else (at / ratio if at > 1e-9 else 0.0)
        ratio *= ratio
        other = run(at)
    low = other.power
    if (other.rounds > budget) != over:
        weight = (budget - near.rounds) / (other.rounds - near.rounds)
        low = (1 - weight) * near.power + weight * other.power
    begin = floor(distance / step) * step
    high = solve(build(atoms, labels, step, TOP, 1), begin, price).value + price * budget
    return low, high


def places(x: float, digits: int = PLACES) -> float:
    return round(float(x), digits)


def join(*kernels: Kernel) -> Kernel:
    """One kernel that offers the actions of several on the same grid."""
    np = import_module("numpy")
    if len({(k.step, k.cross.shape[1]) for k in kernels}) != 1:
        raise ValueError("kernels on different grids")
    return Kernel(
        kernels[0].step,
        np.concatenate([k.cross for k in kernels]),
        np.concatenate([k.zero for k in kernels]),
        np.concatenate([k.far for k in kernels]),
        np.concatenate([k.spectrum for k in kernels]),
        tuple(name for k in kernels for name in k.labels),
    )


def convolved(types: Types, points: int, sign: int, stake: int, shifts: Sequence[float]) -> Any:
    x, p, error = shifted_atoms(types, points, sign, stake, shifts)
    if error > DRIFT:
        raise ArithmeticError("lattice law lost its mean")
    return x, p


def limits(hits: int, reps: int, level: F) -> tuple[float, float]:
    """One-sided Clopper-Pearson limits, each at the given level and rounded outward."""
    stats = import_module("scipy.stats")
    if not 0 <= hits <= reps or reps < 1 or not 0 < level < 1:
        raise ValueError("invalid Monte Carlo counts")
    ticks = 10**PLACES
    low = float(stats.beta.ppf(float(level), hits, reps - hits + 1)) if hits else 0.0
    high = float(stats.beta.ppf(1 - float(level), hits + 1, reps - hits)) if hits < reps else 1.0
    return floor(low * ticks) / ticks, ceil(high * ticks) / ticks


def inputs() -> tuple[mi.Profiles, dict[Key, Row]]:
    """Pinned task histograms and the 72 taskwise alternatives of the scored pack."""
    profiles = read(Path(mi.__file__).with_suffix(".json"))["profiles"]
    raw = gzip.decompress(PACK.read_bytes())
    if sha256(dump(profiles)).hexdigest() != mi.PROFILES or sha256(raw).hexdigest() != SCORED:
        raise ValueError("unexpected task counts or scored pack")
    study = json.loads(raw)
    rows = {
        (r["source"], r["n"], r["m"], r["shape"]): r
        for r in study["rows"]
        if r["study"] == "stress" and r["layout"] == "taskwise" and r["shape"] in mi.SHAPES
    }
    if study["report_sha256"] != REPORT or len(rows) != 72:
        raise ValueError("unexpected scored study")
    return profiles, rows


def laws(spec: Row, counts: list[list[int]]) -> list[tuple[int, F, F]]:
    """Loss and gain probability of each task type, checked against the registered cell."""
    n, margin = spec["n"], F(spec["m"], 100)
    loss = margin * mi.SHAPES[spec["shape"]] / 4
    rate = F(sum(c * (2 * h + d) for c, _, d, h in counts), sum(2 * c * t for c, t, _, _ in counts))
    out: list[tuple[int, F, F]] = []
    for c, t, d, h in counts:
        law = mi.task_law(t, d, h, loss / rate)
        out.append((c, law[0], law[1]))
    if (
        spec["swap_pairs"]
        or F(*spec["thinning"]) != loss / rate
        or F(spec["loss"]) != loss
        or spec["target"] != (1 if loss < margin else -1)
        or sum(c for c, _, _ in out) != n
        or sum(c * (lose - win) for c, lose, win in out) != n * loss
    ):
        raise ValueError("law differs from the registered cell")
    return out


def entry(k: Kernel, distance: float, found: Budgeted, *, profile: bool = False) -> Row:
    """Stored form of a budgeted rule.

    opening is its bet at the grid point nearest the start. With profile, playing and
    reached give for rounds 1 to 20 the probability of playing the round and of reaching
    40 in it. They sum to rounds and to power.
    """
    out = found.rule
    first = found.tables.act[0][round(distance / k.step)]
    row: Row = dict(
        power=places(out.power),
        rounds=places(out.rounds),
        price=places(found.price, 9),
        level=places(found.level),
        opening=list(k.labels[int(first)]),
    )
    if profile:
        trace: list[tuple[float, float]] = []
        follow(k, found.tables, distance, trace=trace)
        trace += [(0.0, 0.0)] * (HORIZON - len(trace))
        row["playing"] = [places(x) for x, _ in trace]
        row["reached"] = [places(y) for _, y in trace]
    return row


def cell(spec: Row, counts: list[list[int]], error: F, wide: bool = False) -> Row:
    """Every variant for one alternative. wide adds the higher grid top and the bracket."""
    n, points, sign = spec["n"], spec["m"], spec["target"]
    types = laws(spec, counts)
    direction = "PASS" if sign == 1 else "BLOCK"
    distance = start(n, sign)
    plain: list[Label] = [(100, a, 0) for a in STAKES]
    exact, dropped = exact_atoms(types, points, sign, STAKES)
    if dropped > 2 * TAIL:
        raise ArithmeticError("too much mass dropped")
    base = build(exact, plain)
    found = budgeted(base, distance)
    guess = found.price
    free = follow(base, solve(base, distance, 0.0), distance)
    coin = budgeted(base, distance, reward=credit(base), guess=guess)
    timed = budgeted(base, distance, looks=LOOKS, guess=guess)
    spent = (spec["metrics"]["slack"]["mean"] - 1) / 2
    equal = budgeted(base, distance, budget=spent, guess=guess)

    none = [0.0] * len(types)
    still: Atoms = [convolved(types, points, sign, a, none) for a in STAKES]
    moved: Atoms = [
        convolved(types, points, sign, a, offsets(types, points, sign, a)) for a in STAKES[:-1]
    ]
    turned: list[Label] = [(100, a, 1) for a in STAKES[:-1]]
    with_shift = build(moved, turned)
    both_ways = join(with_shift, build(exact[-1:], plain[-1:]))
    extra = build(*mixed(exact, plain))
    extra_shift = build(*mixed(moved, turned))
    blend = join(base, extra)
    everything = join(base, with_shift, extra, extra_shift)
    shift = budgeted(both_ways, distance, guess=guess)
    mix = budgeted(blend, distance, guess=guess)
    union = budgeted(everything, distance, guess=guess)

    checks: Row = {}
    for step in STEPS:
        other = budgeted(build(exact, plain, step), distance, guess=guess)
        checks[f"step_{step:g}"] = places(other.level)
    checks["convolution"] = places(budgeted(build(still, plain), distance, guess=guess).level)
    if wide:
        other = budgeted(build(exact, plain, STEP, HIGHER), distance, guess=guess)
        checks[f"top_{HIGHER:g}"] = places(other.level)

    hits, reps = spec["methods"]["K10"][direction], spec["reps"]
    spent_at = spec["methods"]["slack"]["launch_hist"]
    low, high = limits(hits, reps, error)
    row: Row = dict(
        source=spec["source"],
        n=n,
        m=points,
        shape=spec["shape"],
        direction=direction,
        loss=spec["loss"],
        thinning="/".join(map(str, spec["thinning"])),
        start=places(distance),
        dropped=float(f"{dropped:.2e}"),
        slack=dict(
            correct=places(spec["methods"]["slack"][direction] / reps),
            launches=places(spec["metrics"]["slack"]["mean"]),
            playing=[places(sum(spent_at[1 + 2 * t :]) / reps) for t in range(1, HORIZON + 1)],
        ),
        k10=dict(correct=places(hits / reps), low=low, high=high),
        a=entry(base, distance, found, profile=True),
        b=entry(both_ways, distance, shift),
        c=entry(blend, distance, mix),
        all=entry(everything, distance, union),
        coin=dict(entry(base, distance, coin), credit=places(coin.rule.credit)),
        looks=entry(base, distance, timed),
        forced=forced(base, distance),
        free=dict(power=places(free.power), rounds=places(free.rounds)),
        equal_cost=dict(entry(base, distance, equal), budget=places(spent)),
        checks=checks,
    )
    if n == 200:
        row["initial_one"] = entry(base, start(100, sign), budgeted(base, start(100, sign)))
    if wide:
        ticks = 10**PLACES
        below, above = bracket(exact, plain, distance, guess, FINE)
        row["bracket"] = dict(
            step=FINE, low=floor(below * ticks) / ticks, high=ceil(above * ticks) / ticks
        )
    return row


def figure(row: Row, name: str) -> float | None:
    """The oracle figure of one variant in a row, or None where the variant does not apply."""
    if name.startswith("forced_"):
        part = row["forced"]
        return part["level"] if name == "forced_level" else part["rounds_" + name[7:]]["power"]
    if name == "free":
        return row["free"]["power"]
    return row[name]["level"] if name in row else None


def summarize(rows: list[Row]) -> Row:
    """Equal-weight means over cells and counts of cells where K10 is above or below."""

    def mean(values: Sequence[float]) -> float:
        return places(fsum(values) / len(values))

    out: Row = dict(
        cells=len(rows),
        slack=mean([r["slack"]["correct"] for r in rows]),
        k10=mean([r["k10"]["correct"] for r in rows]),
        slack_launches=mean([r["slack"]["launches"] for r in rows]),
        variants={},
    )
    for name in FIGURES:
        pairs = [(r, x) for r in rows if (x := figure(r, name)) is not None]
        if pairs:
            out["variants"][name] = dict(
                cells=len(pairs),
                oracle=mean([x for _, x in pairs]),
                minus_k10=mean([x - r["k10"]["correct"] for r, x in pairs]),
                minus_slack=mean([x - r["slack"]["correct"] for r, x in pairs]),
                k10_above=sum(r["k10"]["correct"] > x for r, x in pairs),
                k10_above_supported=sum(r["k10"]["low"] > x for r, x in pairs),
                k10_below_supported=sum(r["k10"]["high"] < x for r, x in pairs),
                slack_above=sum(r["slack"]["correct"] > x for r, x in pairs),
            )
    return out


def groups(rows: list[Row]) -> Row:
    keys: dict[str, Callable[[Row], str]] = dict(
        design=lambda r: f"{r['n']}:{r['m']}",
        shape=lambda r: r["shape"],
        design_shape=lambda r: f"{r['n']}:{r['m']}/{r['shape']}",
        source=lambda r: r["source"],
    )
    out: Row = dict(all=summarize(rows))
    for name, key in keys.items():
        out[name] = {
            label: summarize([r for r in rows if key(r) == label])
            for label in sorted({key(r) for r in rows})
        }
    return out


def sensitivity(rows: list[Row]) -> Row:
    """Largest and mean shift of the level of variant (a) under each numerical change."""

    def name_of(r: Row) -> str:
        return "/".join(str(r[k]) for k in ("source", "n", "m", "shape"))

    out: Row = {}
    for name in sorted({k for r in rows for k in r["checks"]}):
        gaps = [(r["checks"][name] - r["a"]["level"], r) for r in rows if name in r["checks"]]
        worst = max(gaps, key=lambda g: abs(g[0]))
        out[name] = dict(
            cells=len(gaps),
            largest=places(worst[0]),
            largest_cell=name_of(worst[1]),
            mean=places(fsum(g for g, _ in gaps) / len(gaps)),
            mean_abs=places(fsum(abs(g) for g, _ in gaps) / len(gaps)),
        )
    held = [r for r in rows if "bracket" in r]
    if held:
        out["bracket"] = dict(
            cells=len(held),
            step=FINE,
            inside=sum(
                r["bracket"]["low"] <= r["a"]["level"] <= r["bracket"]["high"] for r in held
            ),
            widest=places(max(r["bracket"]["high"] - r["bracket"]["low"] for r in held)),
            most_below=places(max(r["a"]["level"] - r["bracket"]["low"] for r in held)),
            most_above=places(max(r["bracket"]["high"] - r["a"]["level"] for r in held)),
        )
    return out


def report(only: Sequence[Key] | None = None, progress: Callable[[str], None] | None = None) -> Row:
    """All 72 cells, or the listed ones for a spot check."""
    profiles, scored = inputs()
    cells = sorted(scored)
    first = {(n, m): min(k[0] for k in cells if k[1:3] == (n, m)) for _, n, m, _ in cells}
    error = FAMILY / len(cells)
    rows: list[Row] = []
    for key in cells if only is None else only:
        spec = scored[key]
        wide = first[key[1], key[2]] == key[0]
        rows.append(cell(spec, profiles[f"{key[0]}/{key[1]}"], error, wide))
        if progress is not None:
            r = rows[-1]
            progress(
                f"{len(rows)} {'/'.join(map(str, key))} a {r['a']['level']:.4f} "
                f"all {r['all']['level']:.4f} coin {r['coin']['level']:.4f} "
                f"K10 {r['k10']['correct']:.4f} slack {r['slack']['correct']:.4f}"
            )
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        scored_sha256=SCORED,
        scored_report=REPORT,
        profiles_sha256=mi.PROFILES,
        method=dict(
            horizon=HORIZON,
            mean_rounds=BUDGET,
            step=STEP,
            top=TOP,
            stakes=[STAKES[0], STAKES[-1]],
            mix_percent=list(MIX),
            mix_stakes=list(MIX_STAKES),
            tail=TAIL,
            tie=TIE,
            gap=GAP,
            lattice_size=SIZE,
            lattice_reach=REACH,
            lattice_mean_error_below=DRIFT,
            looks=list(LOOKS),
            check_steps=list(STEPS),
            check_top=HIGHER,
            bracket_step=FINE,
        ),
        fields=dict(
            power="crossing probability of the rule at the smallest feasible price",
            rounds="mean paired rounds of that rule",
            price="that price per round, nine decimals",
            level="best credit at a mean of exactly the budget, by a coin between two rules",
            opening="mix percent, stake and shift flag of the first bet",
            playing="probability that each of rounds 1 to 20 is played",
            reached="probability of reaching 40 in each round",
            credit="expected committed-coin credit of the rule, crossings included",
            dropped="mass of (L, G) removed before renormalization",
            checks="level of variant a under another grid step, a higher grid top, or the "
            "convolution law with zero shifts",
            bracket="bounds on the level of variant a with real wealth: low from a rule on a "
            "grid that rounds wealth down, high from a grid that rounds it up",
            forced="rounds_9 and rounds_10 play exactly that many rounds unless 40 is reached; "
            "level is a coin between the two listed horizons at the mean budget",
            budget="mean rounds of the near-margin policy in the cell, the budget of equal_cost",
            slack="scored correct rate, mean launches and round profile of the near-margin policy",
            k10="scored correct rate of K10 and its one-sided limits",
        ),
        confidence="K10 limits are one-sided Clopper-Pearson at 5% family error over 72 cells, "
        "one family for the lower and one for the upper limits, rounded outward.",
        units="Probabilities as fractions with six decimals. Launches are 1 + 2 * rounds.",
        sensitivity=sensitivity(rows),
        summary=groups(rows),
        rows=rows,
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--check", type=Path)
    args = cli.parse_args()
    if args.check:
        if report() != read(args.check):
            raise SystemExit("stored report does not reproduce")
        print("72 cells reproduce")
    elif args.out.exists():
        raise SystemExit("refusing to overwrite an existing report")
    else:
        write(args.out, report(progress=lambda line: print(line, flush=True)))


if __name__ == "__main__":
    main()
