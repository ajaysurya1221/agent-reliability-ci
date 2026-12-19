"""Independent re-simulation of the near-margin study and supplementary K10 comparators.

Run python -B -m bench.apex_review_resim --out NEW.json in the validator environment with
one thread. --quick shrinks every count for tests. --only runs chosen sections and --join
merges such partial receipts. A full run takes about twenty-two minutes on one core and no
section more than seven. Research only: it changes no policy, lock or registration. The
scored pack is read to compare and nothing is tuned on it. Streams are seeded from SHA-256
of names under apex-review/1/resim.

Generator. The stress laws are rebuilt here from their description and bench.night_stress
is not called. A campaign is twenty rounds. In a round each task takes one historical
pair of its panel in a random orientation, so that the baseline gets one member and the
candidate the other. The taskwise layout draws the round and the orientation per task and
the whole-round layouts draw them once per round. A swap shape then makes the candidate
fail the first 2mn tasks that always passed and pass the first 2mn tasks that never
passed, in panel order. Every candidate pass is finally removed independently with
probability loss/rate, where rate is the panel's pass rate and loss is 0.5, 0.75, 1 or
1.25 times the margin. task_laws gives the exact four-outcome law of every task, whose
mean loss equals the nominal one exactly. The historical cell is the whole-round
bootstrap with no change.

Sections.

resim. Fresh campaigns of chosen cells through bench.slack_stop.score and the K10 leg
bench.night_k10.score. Every rate, the paired gap and the mean launch count are compared
with the scored pack. A difference beyond 3.5 standard errors is flagged. Rare counts
use the exact conditional binomial test on the same scale. A flagged cell is run again
with twice the campaigns on a second stream, a flagged historical cell also through the
study's own bootstrap on a third stream, and the flag stands only if everything from the
generator here still differs from everything from the study's.

bootstrap. The historical cell that missed its guard, through the bootstrap written here
and through the study's own bootstrap, on two fresh streams of equal size. The two are
compared with each other, which no earlier draw can bias, and pooled for the cell's gap.

k10. The vectorized K10 leg and the copy written here against the installed agentstats
gate, campaign by campaign: benchmark shapes, other confidence levels, endpoints placed
on both sides of the six-decimal rounding of the package, and arms that are constant
over the ten runs.

matched. Taskwise cells only. For each design the smallest critical value, not below the
package's, whose false PASS and false BLOCK rates are at most 2.5% on every margin cell
of the design (matched), and the same with one value per direction (sides). Then the
correct rate of K10 at those values on the alternatives without swaps, next to plain K10
and the policy on the same draws. At 200 tasks also K10 at the policy's own levels, 1/72
for PASS and 1/50 for BLOCK, as normal quantiles (levels) and raised until every margin
cell keeps them (levels_matched). The values are read from the scores of the margin
campaigns and verified by deciding the same campaigns again as the package would.

curve. From the scored pack only: the pooled gap on the 432 alternatives as the share of
swap cells moves from 0 to 1 with the composition inside each half fixed, and the share
at which the gap is zero.

K10 copy. With ten runs per arm every quantity of the package is a ratio of integers. In
passes out of 10n, the distance is candidate minus baseline plus the margin, the
fixed-cases standard error is sqrt(sum c(20 - c) / 19) for the pooled passes c of a
case, and an arm fails the overdispersion pretest when 9 (10 sum r^2 - t^2) exceeds the
chi-square cut times sum s(10 - s), for run totals r, their sum t and case totals s. A
failed pretest replaces the interval by Welch's on the run rates. The gate compares the
endpoints after rounding to six decimals, which moves both comparisons by half a unit of
the sixth decimal. Rare outcomes, ties and constant arms are left to the package.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from fractions import Fraction
from functools import cache
from hashlib import sha256
from importlib import import_module
from math import copysign, floor, sqrt
from pathlib import Path
from typing import Any, NamedTuple
from unittest.mock import patch

from bench import night_k10, slack_stop
from bench.centered_worlds import draw as bootstrap
from bench.centered_worlds import panel_array
from bench.next_summary import unpack
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read, write
from bench.tuned.fast_validator import reference
from bench.v21_compare import gate, sources

VERSION = "apex-review-resim/1"
DOMAIN = "apex-review/1/resim"
SCOPE = (
    "Monte Carlo checks conditional on previously used historical panels. Standard errors "
    "cover simulation noise only. The matched comparators hold K10 to an error rate on the "
    "taskwise margin cells of this benchmark and to nothing else. No release, pilot or live "
    "call follows from this receipt."
)
PACK = Path(__file__).with_name("slack_scored.json.gz")
SECTIONS = ("resim", "bootstrap", "k10", "matched", "curve")
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ROUNDS = 20
HIST = 42
# Mean loss in quarters of the margin, without and with balanced swaps.
QUARTERS = {"half_m": 2, "near_below": 3, "uniform_m": 4, "near_above": 5}
SWAPS = {"swap_half_m": 2, "swap_near_below": 3, "swap_plus_m": 4, "swap_near_above": 5}
LAYOUTS = ("taskwise", "whole_round", "whole_round_bootstrap")
FLAG = 3.5
RARE = 60
ORDER = ("BLOCK", "INC", "PASS")
Row = dict[str, Any]
Levels = tuple[float, float]


class Cell(NamedTuple):
    stage: str
    source: str
    n: int
    m: int
    shape: str
    layout: str

    @property
    def label(self) -> str:
        return "/".join(str(v) for v in self)


class Law(NamedTuple):
    swaps: int
    thin: Fraction
    target: int | None


class Plan(NamedTuple):
    resim: int
    historical: int
    audit: int
    band: int
    boundary: int
    alternative: int
    batch: int
    designs: tuple[tuple[int, int], ...]
    panels: int
    full: bool


FULL = Plan(50_000, 300_000, 20, 12, 60_000, 30_000, 2000, DESIGNS, 7, True)
QUICK = Plan(240, 360, 1, 2, 400, 160, 200, ((100, 2), (200, 2)), 2, False)
MISS = Cell("transfer", "oa-tool-from201", 100, 2, "identical", "whole_round_bootstrap")


def quiet(_: str) -> None:
    return None


def r6(x: float) -> float:
    return round(float(x), 6) + 0.0


# Panels, laws and the generator.


@cache
def pairs(source: str, n: int) -> Any:
    """Historical outcomes of the first n tasks as booleans [round, arm, task]."""
    np = import_module("numpy")
    rounds = sources()[source].subset(n).rounds
    if not rounds or any(set(a + b) - {"0", "1"} for a, b in rounds):
        raise ValueError("expected complete binary rounds")
    data = np.array([[[c == "1" for c in arm] for arm in pair] for pair in rounds], dtype=bool)
    if data.shape != (len(rounds), 2, n):
        raise ValueError("expected paired rounds over the same tasks")
    data.setflags(write=False)
    return data


def panels(n: int) -> list[tuple[str, str]]:
    """Stage and name of every panel with at least n tasks, primary panels first."""
    names = [k for k, h in sources().items() if len(h.tasks) >= n]
    return [("primary" if k in ("oa-tool", "an-tool") else "transfer", k) for k in names]


def law(c: Cell) -> Law:
    """Swap count, thinning probability and correct direction, from the description."""
    if c.layout not in LAYOUTS or (c.shape == "identical") != (c.layout == LAYOUTS[2]):
        raise ValueError("unknown layout")
    if c.shape == "identical":
        return Law(0, Fraction(0), 1)
    swap = c.shape in SWAPS
    quarters = (SWAPS if swap else QUARTERS)[c.shape]
    margin = Fraction(c.m, 100)
    data = pairs(c.source, c.n)
    rate = Fraction(int(data.sum()), data.size)
    count = 2 * margin * c.n if swap else Fraction(0)
    thin = quarters * margin / 4 / rate
    if count.denominator != 1 or not 0 < thin < 1:
        raise ValueError("infeasible law")
    return Law(int(count), thin, 1 if quarters < 4 else -1 if quarters > 4 else None)


def stable(data: Any, count: int) -> tuple[Any, Any]:
    """The first tasks, in panel order, that always passed and that never passed."""
    np = import_module("numpy")
    always = np.flatnonzero(data.all(axis=(0, 1)))[:count]
    never = np.flatnonzero(~data.any(axis=(0, 1)))[:count]
    if min(len(always), len(never)) < count:
        raise ValueError("too few stable tasks")
    return always, never


def task_laws(c: Cell) -> list[tuple[Fraction, Fraction, Fraction, Fraction]]:
    """Exact chances of (loss, gain, both pass, neither) per task, in every layout."""
    data = pairs(c.source, c.n)
    spec = law(c)
    always, never = (set(x.tolist()) for x in stable(data, spec.swaps))
    out: list[tuple[Fraction, Fraction, Fraction, Fraction]] = []
    for i in range(c.n):
        both = Fraction(int((data[:, 0, i] & data[:, 1, i]).sum()), len(data))
        loss = gain = Fraction(int((data[:, 0, i] != data[:, 1, i]).sum()), 2 * len(data))
        if i in always:
            loss, gain, both = Fraction(1), Fraction(0), Fraction(0)
        elif i in never:
            loss, gain, both = Fraction(0), Fraction(1), Fraction(0)
        neither = 1 - loss - gain - both
        keep = 1 - spec.thin
        out.append((loss + both * spec.thin, gain * keep, both * keep, neither + gain * spec.thin))
    return out


def mean_loss(c: Cell) -> Fraction:
    return sum((loss - gain for loss, gain, _, _ in task_laws(c)), Fraction(0)) / c.n


def stream(*parts: object) -> Any:
    np = import_module("numpy")
    key = "/".join((DOMAIN, *(str(p) for p in parts)))
    seed = int.from_bytes(sha256(key.encode("ascii")).digest(), "big")
    return np.random.Generator(np.random.PCG64(seed))


def generate(c: Cell, rng: Any, size: int, rounds: int = ROUNDS) -> tuple[Any, Any]:
    """Baseline and candidate outcomes [campaign, round, task] of one cell."""
    np = import_module("numpy")
    data = pairs(c.source, c.n)
    spec = law(c)
    shape = (size, rounds, c.n if c.layout == "taskwise" else 1)
    chosen = rng.integers(len(data), size=shape, dtype=np.int16)
    turned = rng.integers(2, size=shape, dtype=np.int8)
    tasks = np.arange(c.n)
    old = data[chosen, turned, tasks]
    new = data[chosen, 1 - turned, tasks]
    if spec.swaps:
        always, never = stable(data, spec.swaps)
        new[:, :, always] = False
        new[:, :, never] = True
    if spec.thin:
        cut, scale = spec.thin.numerator, spec.thin.denominator
        new &= rng.integers(scale, size=new.shape, dtype=np.int32) >= cut
    return old, new


def sizes(reps: int, batch: int) -> Iterator[int]:
    for start in range(0, reps, batch):
        yield min(batch, reps - start)


# The installed gate and the copy of its ten-run computation.


def _no_table(*_: object) -> dict[str, object]:
    return {}


@cache
def package() -> tuple[Any, Any, Any, Any]:
    if import_module("agentstats").__version__ != "0.14.0":
        raise ValueError("expected agentstats 0.14.0")
    names = ("gate", "policy", "records", "reliability")
    modules = [import_module("agentstats." + k) for k in names]
    return modules[0], modules[1], modules[2], modules[3]


@cache
def constants() -> tuple[float, float]:
    """The package's normal critical value at 95% and its pretest cut for ten runs."""
    stats = import_module("scipy.stats")
    return float(stats.norm.ppf(0.975)), float(stats.chi2.isf(0.05, 9))


class Call(NamedTuple):
    verdict: int
    method: str


def installed(
    old: Any, new: Any, margin: Fraction, conf: float | None = None, *, full: bool = False
) -> Call:
    """The installed gate on two arms [run, task]. None keeps the package's own level."""
    judge, policy, records, reliability = package()

    def attempts(arm: str, runs: Any) -> list[Any]:
        return [
            records.Attempt(case=str(i), passed=bool(v), arm=arm, run=r)
            for r, row in enumerate(runs.tolist(), 1)
            for i, v in enumerate(row)
        ]

    tier = policy.Tier("benchmark", runs=1, require={"no_regression": float(margin)})
    plan = policy.Policy("curated", None, {"benchmark": tier})
    args = (tier, plan, attempts("candidate", new), attempts("baseline", old))
    extra = {} if conf is None else {"conf": conf}
    if full:
        out = judge.evaluate(*args, **extra)
    else:
        # The pass@k table of 4000 resamples is not used by this requirement.
        with patch.object(reliability, "summarize", _no_table):
            out = judge.evaluate(*args, **extra)
    verdict = {"PASS": 1, "FAIL": -1, "INCONCLUSIVE": 0}[out["overall"]]
    return Call(verdict, str(out["comparison"]["method"]))


def confidence(z: float) -> float | None:
    """Two-sided level of a critical value. None is the package's own 95%."""
    if z == constants()[0]:
        return None
    return float(2 * import_module("scipy.stats").norm.cdf(z) - 1)


def at_levels(old: Any, new: Any, margin: Fraction, levels: Levels) -> Call:
    """PASS from the interval at the first critical value, BLOCK from that at the second."""
    first = installed(old, new, margin, confidence(levels[0]))
    if levels[0] == levels[1] or first.verdict == 1:
        return first
    second = installed(old, new, margin, confidence(levels[1]))
    return Call(-1 if second.verdict == -1 else 0, second.method)


class Parts(NamedTuple):
    distance: Any  # candidate minus baseline passes plus the margin, in passes out of 10n
    fixed: Any  # standard error of the fixed-cases interval in the same unit
    welch: Any  # standard error of Welch's interval in the same unit
    df: Any
    shock: Any  # an arm fails the overdispersion pretest in exact arithmetic
    constant: Any  # an arm never varies within a case, so rounding decides its pretest
    special: Any  # rare outcomes or a tied pretest: always left to the package


def parts(d: Design, old: Any, new: Any) -> Parts:
    np = import_module("numpy")
    a, b = old[:, :10], new[:, :10]
    if a.shape != b.shape or a.shape[1:] != (10, d.tasks) or a.dtype != bool or b.dtype != bool:
        raise ValueError("expected two complete boolean arms of ten runs")
    cut = constants()[1]
    units = 10 * d.tasks

    def arm(x: Any) -> tuple[Any, Any, Any, Any]:
        cases = x.sum(axis=1, dtype=np.int64)
        runs = x.sum(axis=2, dtype=np.int64)
        total = runs.sum(axis=1)
        # Both are 90 n^2 times the variance they stand for.
        observed = 10 * (runs * runs).sum(axis=1) - total * total
        predicted = (cases * (10 - cases)).sum(axis=1)
        return cases, total, observed, predicted

    ca, ta, oa, pa = arm(a)
    cb, tb, ob, pb = arm(b)
    pooled = ca + cb
    fixed = np.sqrt((pooled * (20 - pooled)).sum(axis=1) / 19)
    gaps = (9 * oa - cut * pa, 9 * ob - cut * pb)
    x, y = oa.astype(np.float64), ob.astype(np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        df = np.where(x + y > 0, 9 * (x + y) ** 2 / (x * x + y * y), 9.0)
    constant = (pa == 0) | (pb == 0)
    tied = (np.abs(gaps[0]) <= 1e-9 * pa) | (np.abs(gaps[1]) <= 1e-9 * pb)
    rare = np.minimum(ta + tb, 2 * units - ta - tb) < 10
    return Parts(
        distance=tb - ta + int(d.margin * units),
        fixed=fixed,
        welch=np.sqrt((x + y) / 9),
        df=df,
        shock=(gaps[0] > 0) | (gaps[1] > 0),
        constant=constant,
        special=rare | (tied & ~constant),
    )


class Decision(NamedTuple):
    verdict: Any  # the package's decision: PASS 1, BLOCK -1, neither 0
    exact: Any  # the same with the pretest of a constant arm in exact arithmetic
    asked: int  # campaigns passed to the package
    shocks: int  # constant arms on which rounding alone made the package use Welch
    methods: tuple[str, ...]  # interval methods the package reported when asked


def decide(d: Design, old: Any, new: Any, p: Parts, levels: Levels | None = None) -> Decision:
    """K10 with the PASS and BLOCK critical values given, or the package's own."""
    np = import_module("numpy")
    stats = import_module("scipy.stats")
    z = levels or (constants()[0], constants()[0])
    units = 10 * d.tasks
    halves: list[Any] = []
    for value in z:
        half = value * p.fixed
        if p.shock.any():
            tail = float(stats.norm.sf(value))
            half[p.shock] = stats.t.isf(tail, p.df[p.shock]) * p.welch[p.shock]
        halves.append(half)
    # round(low, 6) >= -m and round(high, 6) < -m, in passes.
    shift = 0.5e-6 * units
    low = p.distance - halves[0] + shift
    high = p.distance + halves[1] + shift
    exact = np.where(low >= 0, 1, np.where(high < 0, -1, 0)).astype(np.int8)
    fuzz = 1e-9 * units
    ask = np.flatnonzero(p.special | p.constant | (np.abs(low) <= fuzz) | (np.abs(high) <= fuzz))
    verdict = exact.copy()
    shocks = 0
    methods: list[str] = []
    for i in ask:
        call = at_levels(old[i, :10], new[i, :10], d.margin, z)
        verdict[i] = call.verdict
        methods.append(call.method)
        if p.constant[i] and not p.special[i]:
            shocks += int(call.method == "welch" and not p.shock[i])
        else:
            exact[i] = call.verdict
    return Decision(verdict, exact, len(ask), shocks, tuple(methods))


def scores(d: Design, p: Parts) -> tuple[Any, Any]:
    """Per campaign: PASS holds for critical values up to the first, BLOCK below the second."""
    np = import_module("numpy")
    stats = import_module("scipy.stats")
    shift = 0.5e-6 * 10 * d.tasks
    out: list[Any] = []
    for value in (p.distance + shift, -p.distance - shift):
        with np.errstate(divide="ignore", invalid="ignore"):
            z = np.where(p.fixed > 0, value / p.fixed, np.where(value > 0, np.inf, -np.inf))
        if p.shock.any():
            t = value[p.shock] / p.welch[p.shock]
            side = stats.norm.isf(stats.t.sf(np.abs(t), p.df[p.shock]))
            z[p.shock] = np.where(t >= 0, side, -side)
        out.append(z)
    return out[0], out[1]


def rounding(passes: int, n: int) -> bool:
    """Whether ten equal run rates have a nonzero deviation in the package's arithmetic."""
    rate = sum([1.0] * passes + [0.0] * (n - passes)) / n
    return sum([rate] * 10) / 10 != rate


# Counts of one cell and their comparison with the scored pack.


@cache
def pack() -> Row:
    return unpack(PACK)


@cache
def scored_rows() -> dict[str, Row]:
    keys = ("stage", "source", "n", "m", "shape", "layout")
    return {"/".join(str(r[k]) for k in keys): r for r in pack()["rows"]}


def registered(c: Cell, rng: Any, size: int) -> tuple[Any, Any]:
    """The study's own whole-round bootstrap, used only to recheck a flagged historical cell."""
    panel = panel_array(sources()[c.source].subset(c.n))
    return bootstrap(Design(c.source, c.n, c.m), c.shape, panel, rng, size)


def simulate(
    c: Cell,
    reps: int,
    batch: int,
    tag: str,
    variants: dict[str, Levels] | None = None,
    draw: Callable[[Cell, Any, int], tuple[Any, Any]] | None = None,
) -> Row:
    """Fresh campaigns through the policy, the K10 leg, the copy and K10 at other levels.

    The joint table counts campaigns by 3 (policy + 1) + comparator + 1 with PASS 1, BLOCK -1
    and neither 0. The target is the correct verdict, or 0 where neither is correct."""
    np = import_module("numpy")
    d = Design(c.source, c.n, c.m)
    rng = stream(tag, c.label)
    joint = np.zeros(9, dtype=np.int64)
    launches = np.zeros(HIST, dtype=np.int64)
    exact = np.zeros(3, dtype=np.int64)
    others = {k: np.zeros(9, dtype=np.int64) for k in variants or {}}
    notes: Counter[str] = Counter(
        copy_mismatches=0, constant_arms=0, rounding_shocks=0, rounding_flips=0, asked=0
    )
    for size in sizes(reps, batch):
        old, new = (draw or generate)(c, rng, size)
        p = parts(d, old, new)
        plain = decide(d, old, new, p)
        leg = night_k10.score(d, old, new, gate()).verdict
        policy, _ = slack_stop.score(d, old, new, checks=1)
        code = 3 * (policy.verdict.astype(np.int64) + 1) + 1
        joint += np.bincount(code + leg, minlength=9)
        spent = np.bincount(policy.launches.astype(np.int64), minlength=HIST)
        if len(spent) != HIST:
            raise ArithmeticError("more than 41 launches")
        launches += spent
        exact += np.bincount(plain.exact.astype(np.int64) + 1, minlength=3)
        notes.update(
            copy_mismatches=int((plain.verdict != leg).sum()),
            constant_arms=int(p.constant.sum()),
            rounding_shocks=plain.shocks,
            rounding_flips=int((plain.verdict != plain.exact).sum()),
            asked=plain.asked,
        )
        for name, levels in (variants or {}).items():
            other = decide(d, old, new, p, levels).verdict
            others[name] += np.bincount(code + other, minlength=9)
    if joint.sum() != reps:
        raise ArithmeticError("lost campaigns")
    spec = law(c)
    return dict(
        cell=c.label,
        campaigns=reps,
        swaps=spec.swaps,
        thinning=[spec.thin.numerator, spec.thin.denominator],
        target=spec.target or 0,
        joint=joint.tolist(),
        launches=launches.tolist(),
        k10_exact=exact.tolist(),
        variants={k: v.tolist() for k, v in others.items()},
        **notes,
    )


def marginals(joint: Sequence[int]) -> Row:
    """Verdict counts of the policy (rows) and of the comparator (columns) of a joint table."""
    return dict(
        slack=dict(zip(ORDER, (sum(joint[3 * i : 3 * i + 3]) for i in range(3)), strict=True)),
        K10=dict(zip(ORDER, (sum(joint[i::3]) for i in range(3)), strict=True)),
    )


def paired(joint: Sequence[int], target: int) -> tuple[int, int]:
    """Campaigns only the policy decided correctly, and only the comparator."""
    good = target + 1
    wins = sum(joint[3 * good + k] for k in range(3) if k != good)
    losses = sum(joint[3 * s + good] for s in range(3) if s != good)
    return wins, losses


def moments(hist: Sequence[int]) -> tuple[int, float, float]:
    total = sum(hist)
    mean = sum(i * v for i, v in enumerate(hist)) / total
    return total, mean, sum(v * (i - mean) ** 2 for i, v in enumerate(hist)) / total


def measure(x: float, y: float, se: float, z: float) -> Row:
    return dict(
        mine=r6(x),
        scored=r6(y),
        difference=r6(x - y),
        se=r6(se),
        z=round(z, 3) + 0.0,
        flag=abs(z) > FLAG,
    )


def proportions(x: int, n: int, y: int, k: int) -> Row:
    """Mine x of n against the scored y of k, pooled z or the exact conditional test."""
    pooled = (x + y) / (n + k)
    se = sqrt(pooled * (1 - pooled) * (1 / n + 1 / k))
    difference = x / n - y / k
    events = (x, y) if 2 * (x + y) <= n + k else (n - x, k - y)
    if se == 0:
        z = 0.0
    elif sum(events) < RARE:
        stats = import_module("scipy.stats")
        p = float(stats.binomtest(events[0], sum(events), n / (n + k)).pvalue)
        z = copysign(float(stats.norm.isf(p / 2)), difference) if p < 1 else 0.0
    else:
        z = difference / se
    return measure(x / n, y / k, se, z)


def contrast(x: float, vx: float, y: float, vy: float) -> Row:
    se = sqrt(vx + vy)
    return measure(x, y, se, (x - y) / se if se else 0.0)


def gap(joint: Sequence[int], target: int) -> tuple[float, float]:
    """Paired difference in correct decisions and the variance of that estimate."""
    total = sum(joint)
    wins, losses = paired(joint, target)
    delta = (wins - losses) / total
    return delta, ((wins + losses) / total - delta * delta) / total


def compare(mine: Row, scored: Row, *, policy: bool = True) -> Row:
    """Every rate, the mean launch count and the paired gap against the scored cell."""
    theirs = scored["joint"]["slack"]["K10"]
    a, b = marginals(mine["joint"]), marginals(theirs)
    n, k = mine["campaigns"], scored["reps"]
    methods = ("slack", "K10") if policy else ("K10",)
    out = {
        f"{name}_{side}": proportions(a[name][side], n, b[name][side], k)
        for name in methods
        for side in ("PASS", "BLOCK")
    }
    if policy:
        (_, x, vx), (_, y, vy) = (
            moments(mine["launches"]),
            moments(scored["methods"]["slack"]["launch_hist"]),
        )
        out["slack_mean_launches"] = contrast(x, vx / n, y, vy / k)
        if mine["target"]:
            out["gap"] = contrast(*gap(mine["joint"], mine["target"]), *gap(theirs, mine["target"]))
    return out


def digest(rows: Sequence[Row]) -> Row:
    """How many comparisons, which were flagged and how large the differences were."""
    checks = [(r["cell"], k, v) for r in rows for k, v in r["checks"].items()]
    worst = max(checks, key=lambda item: abs(item[2]["z"]))
    return dict(
        comparisons=len(checks),
        flagged=[f"{cell}:{key}" for cell, key, v in checks if v["flag"]],
        largest=dict(cell=worst[0], metric=worst[1], z=worst[2]["z"]),
        mean_square_z=r6(sum(v["z"] ** 2 for _, _, v in checks) / len(checks)),
    )


def scored_summary(row: Row) -> Row:
    joint = row["joint"]["slack"]["K10"]
    return dict(
        campaigns=row["reps"],
        joint=joint,
        mean_launches=r6(moments(row["methods"]["slack"]["launch_hist"])[1]),
    )


# Section resim.


def resim_cells(plan: Plan) -> list[tuple[Cell, int]]:
    if not plan.full:
        names = (
            ("near_below", "taskwise"),
            ("swap_half_m", "taskwise"),
            ("uniform_m", "whole_round"),
        )
        cells = [Cell("primary", "oa-tool", 100, 2, *x) for x in names]
    else:
        cells = [
            Cell("primary", source, n, m, shape, "taskwise")
            for source in ("oa-tool", "an-tool")
            for n, m in DESIGNS
            for shape in ("near_below", "half_m")
        ]
        cells += [Cell("primary", "an-tool", n, m, "near_above", "taskwise") for n, m in DESIGNS]
        cells += [
            Cell("primary", "oa-tool", n, m, "swap_half_m", "taskwise")
            for n, m in ((100, 2), (200, 3))
        ]
        cells += [
            Cell("primary", "oa-tool", n, 2, "uniform_m", layout)
            for n in (100, 200)
            for layout in ("taskwise", "whole_round")
        ]
    return [(c, plan.resim) for c in cells] + [(MISS, plan.historical)]


def specification() -> Row:
    """The laws derived here against those registered for all stress cells of the pack."""
    stress = [r for r in pack()["rows"] if r["study"] == "stress"]
    same = exact = compared = 0
    for r in stress:
        if r["layout"] == "mixture50":
            continue
        compared += 1
        c = Cell(r["stage"], r["source"], r["n"], r["m"], r["shape"], r["layout"])
        spec = law(c)
        same += [spec.swaps, spec.thin.numerator, spec.thin.denominator, spec.target] == [
            r["swap_pairs"],
            *r["thinning"],
            r["target"],
        ]
        exact += mean_loss(c) == Fraction(r["loss"])
    return dict(stress_cells=len(stress), compared=compared, same_law=same, exact_loss=exact)


def pooled(runs: Sequence[Row]) -> Row:
    """Counts of several runs of one cell added up."""
    joint = [sum(r["joint"][i] for r in runs) for i in range(9)]
    return dict(
        campaigns=sum(joint),
        target=runs[0]["target"],
        joint=joint,
        launches=[sum(r["launches"][i] for r in runs) for i in range(HIST)],
    )


def as_scored(run: Row) -> Row:
    """A run in the layout of a scored row, to stand on the other side of a comparison."""
    return dict(
        reps=sum(run["joint"]),
        joint=dict(slack=dict(K10=run["joint"])),
        methods=dict(slack=dict(launch_hist=run["launches"])),
    )


def as_run(scored: Row, target: int) -> Row:
    return dict(
        campaigns=scored["reps"],
        target=target,
        joint=scored["joint"]["slack"]["K10"],
        launches=scored["methods"]["slack"]["launch_hist"],
    )


def outline(run: Row) -> Row:
    out = marginals(run["joint"]) | dict(
        campaigns=sum(run["joint"]),
        joint=run["joint"],
        mean_launches=r6(moments(run["launches"])[1]),
    )
    if run["target"]:
        delta, variance = gap(run["joint"], run["target"])
        out |= dict(gap=r6(delta), gap_se=r6(sqrt(variance)))
    return out


def recheck(c: Cell, reps: int, plan: Plan, first: Row) -> Row:
    """A flagged cell again: twice the campaigns on a second stream of the generator here
    and, for a historical cell, as many from the study's own bootstrap on a third stream.
    Everything from this generator is then compared with everything from the study's."""
    theirs = scored_rows()[c.label]
    second = simulate(c, 2 * reps, plan.batch, "recheck")
    out: Row = dict(
        cell=c.label,
        flagged=[k for k, v in first["checks"].items() if v["flag"]],
        second=outline(second) | dict(checks=compare(second, theirs)),
    )
    mine = pooled([first, second])
    study = [as_run(theirs, first["target"])]
    if c.layout == LAYOUTS[2]:
        fresh = simulate(c, 2 * reps, plan.batch, "recheck/registered", draw=registered)
        out["registered"] = outline(fresh) | dict(checks=compare(fresh, theirs))
        out["fresh"] = outline(pooled([first, second, fresh]))
        study.append(fresh)
    other = pooled(study)
    checks = compare(mine, as_scored(other))
    return out | dict(
        mine=outline(mine),
        study=outline(other),
        checks=checks,
        stands=any(v["flag"] for v in checks.values()),
    )


def resim_section(plan: Plan, say: Callable[[str], None]) -> Row:
    rows: list[Row] = []
    rechecks: list[Row] = []
    for c, reps in resim_cells(plan):
        mine = simulate(c, reps, plan.batch, "cells")
        theirs = scored_rows()[c.label]
        rows.append(
            mine
            | marginals(mine["joint"])
            | dict(
                mean_launches=r6(moments(mine["launches"])[1]),
                scored=scored_summary(theirs),
                checks=compare(mine, theirs),
            )
        )
        worst = max(abs(v["z"]) for v in rows[-1]["checks"].values())
        say(f"resim {c.label}: {reps} campaigns, largest |z| {worst:.2f}")
        if worst > FLAG:
            rechecks.append(recheck(c, reps, plan, rows[-1]))
            again = max(abs(v["z"]) for v in rechecks[-1]["checks"].values())
            say(f"resim {c.label}: rechecked, largest pooled |z| {again:.2f}")
    keys = ("copy_mismatches", "constant_arms", "rounding_shocks", "rounding_flips")
    return dict(
        campaigns=sum(r["campaigns"] for r in rows),
        specification=specification(),
        cells=rows,
        **digest(rows),
        rechecks=rechecks,
        **{k: sum(r[k] for r in rows) for k in keys},
    )


# Section bootstrap.


def bootstrap_section(plan: Plan, say: Callable[[str], None]) -> Row:
    """The historical miss cell through the bootstrap here and through the study's own."""
    reps = 8 * plan.historical
    mine = simulate(MISS, reps, plan.batch, "bootstrap/mine")
    theirs = simulate(MISS, reps, plan.batch, "bootstrap/registered", draw=registered)
    checks = compare(mine, as_scored(theirs))
    both = pooled([mine, theirs])
    scored = scored_rows()[MISS.label]
    worst = max(abs(v["z"]) for v in checks.values())
    say(f"bootstrap {MISS.label}: {reps} campaigns each, largest |z| {worst:.2f}")
    return dict(
        cell=MISS.label,
        campaigns=2 * reps,
        mine=outline(mine),
        registered=outline(theirs),
        checks=checks,
        differs=worst > FLAG,
        pooled=outline(both),
        scored=outline(as_run(scored, both["target"])),
        against_scored=compare(both, scored),
        copy_mismatches=mine["copy_mismatches"] + theirs["copy_mismatches"],
    )


# Section k10.

AUDIT_LEVELS: dict[str, Levels] = {"wide": (2.1, 2.1), "policy_200": (2.2, 2.05)}
THETAS = (0.5, 0.9, 1.1, 1.5)


def band_checks(d: Design, old: Any, new: Any, p: Parts, limit: int) -> tuple[int, int]:
    """Critical values that put an endpoint just inside and just outside the rounding."""
    np = import_module("numpy")
    stats = import_module("scipy.stats")
    shift = 0.5e-6 * 10 * d.tasks
    checks = wrong = 0
    usable = np.flatnonzero(~p.special & ~p.constant & (p.fixed > 0))
    chosen = [*usable[~p.shock[usable]][:limit], *usable[p.shock[usable]][:limit]]
    for i in chosen:
        one = Parts(*(x[i : i + 1] for x in p))
        for sign in (1, -1):
            for theta in THETAS:
                value = float(sign * p.distance[i] + sign * theta * shift)
                if p.shock[i]:
                    t = value / float(p.welch[i])
                    z = float(stats.norm.isf(stats.t.sf(t, float(p.df[i]))))
                else:
                    z = value / float(p.fixed[i])
                if not 0.3 < z < 5:
                    continue
                mine = decide(d, old[i : i + 1], new[i : i + 1], one, (z, z))
                call = installed(old[i, :10], new[i, :10], d.margin, confidence(z))
                checks += 1
                wrong += int(mine.exact[0] != call.verdict or mine.verdict[0] != call.verdict)
    return checks, wrong


def random_audit(d: Design, plan: Plan) -> Row:
    """Benchmark shapes of both primary panels in two layouts, one gate call per campaign."""
    counts: Counter[str] = Counter(
        campaigns=0, leg_mismatches=0, copy_mismatches=0, bridge_checks=0, bridge_mismatches=0
    )
    counts.update(level_checks=0, level_mismatches=0, band_checks=0, band_mismatches=0, full=0)
    methods: Counter[str] = Counter()
    verdicts: Counter[str] = Counter(dict.fromkeys(ORDER, 0))
    shapes = (*QUARTERS, *SWAPS)
    for source in ("oa-tool", "an-tool"):
        for shape in shapes if plan.full else ("near_below", "swap_near_above"):
            for layout in LAYOUTS[:2]:
                c = Cell("primary", source, d.tasks, d.points, shape, layout)
                old, new = generate(c, stream("k10", c.label), plan.audit, rounds=10)
                p = parts(d, old, new)
                leg = night_k10.score(d, old, new, gate()).verdict
                mine = decide(d, old, new, p)
                other = {k: decide(d, old, new, p, v).verdict for k, v in AUDIT_LEVELS.items()}
                for i in range(plan.audit):
                    whole = plan.full and not counts["full"]
                    call = installed(old[i], new[i], d.margin, full=whole)
                    counts.update(
                        campaigns=1,
                        full=int(whole),
                        leg_mismatches=int(call.verdict != leg[i]),
                        copy_mismatches=int(call.verdict != mine.verdict[i]),
                    )
                    methods[call.method] += 1
                    verdicts[ORDER[call.verdict + 1]] += 1
                    if i % 4 == 0:
                        ref = reference(gate(), old[i], new[i], d.margin)
                        counts.update(bridge_checks=1, bridge_mismatches=int(ref != call.verdict))
                    for name, levels in AUDIT_LEVELS.items():
                        at = at_levels(old[i], new[i], d.margin, levels).verdict
                        counts.update(level_checks=1, level_mismatches=int(at != other[name][i]))
                if layout == "taskwise" and shape in ("near_below", "swap_near_above"):
                    done, wrong = band_checks(d, old, new, p, plan.band)
                    counts.update(band_checks=done, band_mismatches=wrong)
    return dict(**counts, methods=dict(sorted(methods.items())), verdicts=dict(verdicts))


def constant_audit(d: Design, plan: Plan) -> Row:
    """Both arms constant over the ten runs: the candidate loses the last j baseline passes."""
    np = import_module("numpy")
    n = d.tasks
    limit = 2 * d.points * n // 100 + 1
    first = 3 * n // 5 if plan.full else 4 * n // 5 + 2
    span = range(first, 19 * n // 20 + 1) if plan.full else range(first, first + 4, 3)
    rows: dict[int, Row] = {
        j: dict(losses=j, shock=dict.fromkeys(ORDER, 0), none=dict.fromkeys(ORDER, 0), exact="")
        for j in range(limit + 1)
    }
    counts: Counter[str] = Counter(
        campaigns=0, leg_mismatches=0, copy_mismatches=0, method_mismatches=0, shocks=0, flips=0
    )
    for passes in span:
        for j in range(limit + 1):
            old = np.zeros((1, 10, n), dtype=bool)
            new = np.zeros((1, 10, n), dtype=bool)
            old[:, :, :passes] = True
            new[:, :, : passes - j] = True
            call = installed(old[0], new[0], d.margin)
            mine = decide(d, old, new, parts(d, old, new))
            leg = night_k10.score(d, old, new, gate()).verdict
            fired = rounding(passes, n) or rounding(passes - j, n)
            # Without a shock the package keeps the fixed-cases interval of the j changed cases.
            expected = "welch" if fired else "fixed_cases"
            counts.update(
                campaigns=1,
                leg_mismatches=int(leg[0] != call.verdict),
                copy_mismatches=int(mine.verdict[0] != call.verdict),
                method_mismatches=int(call.method != expected),
                shocks=int(call.method == "welch"),
                flips=int(mine.exact[0] != call.verdict),
            )
            rows[j]["shock" if call.method == "welch" else "none"][ORDER[call.verdict + 1]] += 1
            label = ORDER[int(mine.exact[0]) + 1]
            if rows[j]["exact"] not in ("", label):
                raise ArithmeticError("the exact rule should depend on the losses only")
            rows[j]["exact"] = label
    return dict(**counts, rows=list(rows.values()))


def k10_section(plan: Plan, say: Callable[[str], None]) -> Row:
    out: Row = dict(
        levels={k: list(v) for k, v in AUDIT_LEVELS.items()},
        rounding_pass_counts={
            str(n): [s for s in range(n + 1) if rounding(s, n)] for n in (100, 200)
        },
        designs={},
    )
    for n, m in plan.designs:
        d = Design("audit", n, m)
        row = dict(random=random_audit(d, plan), constant=constant_audit(d, plan))
        out["designs"][f"{n}:{m}"] = row
        say(
            f"k10 {n}:{m}: {row['random']['campaigns']} random and "
            f"{row['constant']['campaigns']} constant campaigns, "
            f"{row['random']['leg_mismatches'] + row['constant']['leg_mismatches']} mismatches"
        )
    rows = list(out["designs"].values())
    keys = ("leg_mismatches", "copy_mismatches")
    return out | dict(
        campaigns=sum(r[k]["campaigns"] for r in rows for k in ("random", "constant")),
        **{k: sum(r[part][k] for r in rows for part in ("random", "constant")) for k in keys},
    )


# Section matched.


def smallest(start: float, fits: Callable[[float], bool]) -> float:
    """The start if it fits, else the first multiple of 0.001 above it that does."""
    if fits(start):
        return start
    k = floor(start * 1000) + 1
    while not fits(k / 1000):
        k += 1
        if k > 6000:
            raise ArithmeticError("no critical value below six fits")
    return k / 1000


def needed(score: Any, allowed: int) -> float:
    """The critical value has to exceed this for at most `allowed` campaigns to remain."""
    np = import_module("numpy")
    return float(np.partition(score, len(score) - allowed - 1)[len(score) - allowed - 1])


def boundary_scores(c: Cell, plan: Plan) -> tuple[Any, Any]:
    np = import_module("numpy")
    d = Design(c.source, c.n, c.m)
    rng = stream("matched/boundary", c.label)
    up: list[Any] = []
    down: list[Any] = []
    for size in sizes(plan.boundary, 2 * plan.batch):
        old, new = generate(c, rng, size, rounds=10)
        a, b = scores(d, parts(d, old, new))
        up.append(a)
        down.append(b)
    return np.concatenate(up), np.concatenate(down)


def boundary_counts(c: Cell, plan: Plan, variants: dict[str, Levels]) -> Row:
    """The same campaigns again, decided as the package decides at each pair of levels."""
    np = import_module("numpy")
    d = Design(c.source, c.n, c.m)
    rng = stream("matched/boundary", c.label)
    counts = {k: np.zeros(3, dtype=np.int64) for k in ("K10", *variants)}
    notes: Counter[str] = Counter(copy_mismatches=0, constant_arms=0, rounding_shocks=0)
    for size in sizes(plan.boundary, 2 * plan.batch):
        old, new = generate(c, rng, size, rounds=10)
        p = parts(d, old, new)
        plain = decide(d, old, new, p)
        leg = night_k10.score(d, old, new, gate()).verdict
        counts["K10"] += np.bincount(leg.astype(np.int64) + 1, minlength=3)
        notes.update(
            copy_mismatches=int((plain.verdict != leg).sum()),
            constant_arms=int(p.constant.sum()),
            rounding_shocks=plain.shocks,
        )
        for name, levels in variants.items():
            other = decide(d, old, new, p, levels).verdict
            counts[name] += np.bincount(other.astype(np.int64) + 1, minlength=3)
    return dict(
        cell=c.label,
        campaigns=plan.boundary,
        counts={k: dict(zip(ORDER, v.tolist(), strict=True)) for k, v in counts.items()},
        **notes,
    )


def limits(n: int) -> dict[str, tuple[Fraction | None, Fraction | None]]:
    """Largest false PASS and false BLOCK rates each variant has to keep on a margin cell."""
    both = (Fraction(1, 40), Fraction(1, 40))
    out: dict[str, tuple[Fraction | None, Fraction | None]] = dict(matched=both, sides=both)
    if n == 200:
        out |= dict(levels=(None, None), levels_matched=(Fraction(1, 72), Fraction(1, 50)))
    return out


def calibrate(n: int, m: int, cells: Sequence[Cell], plan: Plan) -> tuple[dict[str, Levels], Row]:
    """Critical values from the scores of the margin cells, then verified by recounting."""
    stats = import_module("scipy.stats")
    z0 = constants()[0]
    table = {c.label: boundary_scores(c, plan) for c in cells}
    quarter = floor(Fraction(1, 40) * plan.boundary)
    need = {
        k: dict(PASS=needed(up, quarter), BLOCK=needed(down, quarter))
        for k, (up, down) in table.items()
    }

    def fits(z: Levels, limit: tuple[Fraction | None, Fraction | None]) -> bool:
        for up, down in table.values():
            if limit[0] is not None and (up >= z[0]).sum() > floor(limit[0] * plan.boundary):
                return False
            if limit[1] is not None and (down > z[1]).sum() > floor(limit[1] * plan.boundary):
                return False
        return True

    nominal = (float(stats.norm.isf(1 / 72)), float(stats.norm.isf(1 / 50)))
    rule = limits(n)
    one = smallest(z0, lambda z: fits((z, z), rule["matched"]))
    variants: dict[str, Levels] = dict(
        matched=(one, one),
        sides=(
            smallest(z0, lambda z: fits((z, z0), (rule["sides"][0], None))),
            smallest(z0, lambda z: fits((z0, z), (None, rule["sides"][1]))),
        ),
    )
    if n == 200:
        tight = rule["levels_matched"]
        variants["levels"] = nominal
        variants["levels_matched"] = (
            smallest(nominal[0], lambda z: fits((z, nominal[1]), (tight[0], None))),
            smallest(nominal[1], lambda z: fits((nominal[0], z), (None, tight[1]))),
        )
    # Constant arms and rounding can move a few decisions away from the scores.
    passes = 0
    while True:
        passes += 1
        rows = [boundary_counts(c, plan, variants) for c in cells]
        moved = False
        for name, limit in rule.items():
            over = [
                side
                for i, side in enumerate(("PASS", "BLOCK"))
                if (cap := limit[i]) is not None
                and any(r["counts"][name][side] > floor(cap * plan.boundary) for r in rows)
            ]
            if over:
                moved = True
                z = variants[name]
                both = name == "matched"
                step = [floor(v * 1000 + 1e-9) / 1000 + 0.001 for v in z]
                variants[name] = (
                    step[0] if both or "PASS" in over else z[0],
                    step[1] if both or "BLOCK" in over else z[1],
                )
        if not moved:
            break
        if passes > 8:
            raise ArithmeticError("the critical values did not settle")
    worst = max(
        ((k, side) for k in need for side in ("PASS", "BLOCK")), key=lambda x: need[x[0]][x[1]]
    )
    up, down = table[worst[0]]
    score = up if worst[1] == "PASS" else down
    at = need[worst[0]][worst[1]]
    density = float(((score > at - 0.05) & (score < at + 0.05)).sum()) / (len(score) * 0.1)
    for row in rows:
        row["needed"] = {k: r6(v) for k, v in need[row["cell"]].items()}
        theirs = scored_rows()[row["cell"]]
        mine = dict(
            campaigns=row["campaigns"], joint=[0, 0, 0, *row["counts"]["K10"].values(), 0, 0, 0]
        )
        row["scored"] = marginals(theirs["joint"]["slack"]["K10"])["K10"] | dict(
            campaigns=theirs["reps"]
        )
        row["checks"] = compare(mine | dict(target=0), theirs, policy=False)
    info = dict(
        campaigns=plan.boundary,
        verification_passes=passes,
        package=r6(z0),
        critical={k: dict(PASS=r6(v[0]), BLOCK=r6(v[1])) for k, v in variants.items()},
        binding=dict(cell=worst[0], direction=worst[1], needed=r6(at)),
        binding_se=r6(sqrt(0.025 * 0.975 / plan.boundary) / density) if density else 0.0,
        cells=rows,
        worst={
            name: {
                side: r6(max(r["counts"][name][side] for r in rows) / plan.boundary)
                for side in ("PASS", "BLOCK")
            }
            for name in ("K10", *variants)
        },
    )
    return variants, info


def summarize(rows: Sequence[Row], names: Sequence[str]) -> Row:
    """Equal-weight means over cells of the correct rates and of the paired gaps."""
    count = len(rows)
    correct: dict[str, float] = dict.fromkeys(("slack", "K10", *names), 0.0)
    gaps: dict[str, list[float]] = {k: [0.0, 0.0] for k in ("K10", *names)}
    for r in rows:
        good = ORDER[r["target"] + 1]
        both = marginals(r["joint"])
        correct["slack"] += both["slack"][good] / r["campaigns"] / count
        correct["K10"] += both["K10"][good] / r["campaigns"] / count
        for k, joint in (("K10", r["joint"]), *((k, r["variants"][k]) for k in names)):
            if k != "K10":
                correct[k] += marginals(joint)["K10"][good] / r["campaigns"] / count
            delta, variance = gap(joint, r["target"])
            gaps[k][0] += delta / count
            gaps[k][1] += variance / count**2
    return dict(
        cells=count,
        correct={k: r6(v) for k, v in correct.items()},
        gaps={k: dict(gap=r6(v[0]), se=r6(sqrt(v[1]))) for k, v in gaps.items()},
        mean_launches=r6(sum(moments(r["launches"])[1] for r in rows) / count),
    )


def scored_gap(rows: Sequence[Row]) -> Row:
    """The same equal-weight gap from the scored pack, for the same cells."""
    pairs_ = [gap(scored_rows()[r["cell"]]["joint"]["slack"]["K10"], r["target"]) for r in rows]
    count = len(pairs_)
    return dict(
        gap=r6(sum(x for x, _ in pairs_) / count),
        se=r6(sqrt(sum(v for _, v in pairs_)) / count),
    )


def matched_section(plan: Plan, say: Callable[[str], None]) -> Row:
    out: Row = dict(designs={})
    everything: list[Row] = []
    margins: list[Row] = []
    for n, m in plan.designs:
        chosen = panels(n)[: plan.panels]
        variants, info = calibrate(
            n, m, [Cell(s, k, n, m, "uniform_m", "taskwise") for s, k in chosen], plan
        )
        say(f"matched {n}:{m}: critical values {info['critical']}")
        rows: list[Row] = []
        for stage, source in chosen:
            for shape in ("half_m", "near_below", "near_above"):
                c = Cell(stage, source, n, m, shape, "taskwise")
                mine = simulate(c, plan.alternative, plan.batch, "matched/alternative", variants)
                rows.append(mine | dict(checks=compare(mine, scored_rows()[c.label])))
        names = list(variants)
        out["designs"][f"{n}:{m}"] = dict(
            boundary=info,
            alternatives=dict(
                campaigns=plan.alternative,
                summary=summarize(rows, names) | dict(scored=scored_gap(rows)),
                by_effect={
                    shape: summarize([r for r in rows if f"/{shape}/" in r["cell"]], names)
                    for shape in ("half_m", "near_below", "near_above")
                },
                cells=rows,
            ),
        )
        everything += rows
        margins += info["cells"]
        say(f"matched {n}:{m}: {out['designs'][f'{n}:{m}']['alternatives']['summary']}")
    groups = {
        "all": everything,
        "100": [r for r in everything if "/100/" in r["cell"]],
        "200": [r for r in everything if "/200/" in r["cell"]],
    }
    out["pooled"] = {
        k: summarize(v, ["matched", "sides", *(["levels", "levels_matched"] if k == "200" else [])])
        | dict(scored=scored_gap(v))
        for k, v in groups.items()
        if v
    }
    keys = ("copy_mismatches", "constant_arms", "rounding_shocks", "rounding_flips")
    return out | dict(
        alternatives=digest(everything) | {k: sum(r[k] for r in everything) for k in keys},
        boundaries=digest(margins)
        | {k: sum(r[k] for r in margins) for k in keys if k != "rounding_flips"},
    )


# Section curve.


def half(rows: Sequence[Row]) -> tuple[float, float, float, float]:
    """Mean gap, its variance and both mean correct rates over equally weighted cells."""
    count = len(rows)
    stats = [gap(r["joint"]["slack"]["K10"], r["target"]) for r in rows]
    rates = [
        tuple(
            marginals(r["joint"]["slack"]["K10"])[k][ORDER[r["target"] + 1]] / r["reps"]
            for k in ("slack", "K10")
        )
        for r in rows
    ]
    return (
        sum(x for x, _ in stats) / count,
        sum(v for _, v in stats) / count**2,
        sum(a for a, _ in rates) / count,
        sum(b for _, b in rates) / count,
    )


def crossing(rows: Sequence[Row]) -> Row:
    """Both halves of a set of alternatives and the swap share at which the gap is zero."""
    plain = half([r for r in rows if not r["shape"].startswith("swap_")])
    swap = half([r for r in rows if r["shape"].startswith("swap_")])
    spread = swap[0] - plain[0]
    share = -plain[0] / spread
    se = sqrt(swap[0] ** 2 * plain[1] + plain[0] ** 2 * swap[1]) / spread**2
    return dict(
        cells=len(rows),
        no_swap=dict(gap=r6(plain[0]), se=r6(sqrt(plain[1])), slack=r6(plain[2]), k10=r6(plain[3])),
        swap=dict(gap=r6(swap[0]), se=r6(sqrt(swap[1])), slack=r6(swap[2]), k10=r6(swap[3])),
        break_even=r6(share),
        break_even_se=r6(se),
        curve=[
            dict(
                share=i / 10,
                gap=r6(i / 10 * swap[0] + (1 - i / 10) * plain[0]),
                se=r6(sqrt((i / 10) ** 2 * swap[1] + (1 - i / 10) ** 2 * plain[1])),
                slack=r6(i / 10 * swap[2] + (1 - i / 10) * plain[2]),
                k10=r6(i / 10 * swap[3] + (1 - i / 10) * plain[3]),
            )
            for i in range(11)
        ],
    )


def curve_section(plan: Plan, say: Callable[[str], None]) -> Row:
    rows = [r for r in pack()["rows"] if r["study"] == "stress" and r["target"] is not None]
    edge = [
        r
        for r in pack()["rows"]
        if r["study"] == "stress" and r["layout"] == "taskwise" and r["shape"] == "uniform_m"
    ]
    out = dict(
        pack=pack()["report_sha256"],
        alternatives=crossing(rows),
        by_design={
            f"{n}:{m}": crossing([r for r in rows if (r["n"], r["m"]) == (n, m)])
            for n, m in DESIGNS
        },
        by_layout={
            k: crossing([r for r in rows if r["layout"] == k])
            for k in ("taskwise", "mixture50", "whole_round")
        },
        taskwise_margin={
            f"{n}:{m}": {
                name: {
                    side: r6(
                        max(
                            r["methods"][name][side] / r["reps"]
                            for r in edge
                            if (r["n"], r["m"]) == (n, m)
                        )
                    )
                    for side in ("PASS", "BLOCK")
                }
                for name in ("slack", "K10")
            }
            for n, m in DESIGNS
        },
    )
    for row in (out["by_design"] | out["by_layout"]).values():
        del row["curve"]
    say(f"curve: break-even swap share {out['alternatives']['break_even']}")
    del plan
    return out


# Receipt.


def report(
    plan: Plan, only: Sequence[str] = SECTIONS, progress: Callable[[str], None] | None = None
) -> Row:
    if not only or set(only) - set(SECTIONS) or len(set(only)) != len(only):
        raise ValueError("unknown or repeated section")
    say = progress or quiet
    runs: dict[str, Callable[[Plan, Callable[[str], None]], Row]] = dict(
        resim=resim_section,
        bootstrap=bootstrap_section,
        k10=k10_section,
        matched=matched_section,
        curve=curve_section,
    )
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        domain=DOMAIN,
        scored=pack()["report_sha256"],
        policy={f"{n}:{m}": slack_stop.policy(n, m).digest for n, m in DESIGNS},
        plan={k: list(map(list, v)) if k == "designs" else v for k, v in plan._asdict().items()},
        quick=plan != FULL,
        sections={name: runs[name](plan, say) for name in SECTIONS if name in only},
    )


def join(parts_: Sequence[Row]) -> Row:
    """Merge partial receipts of one plan."""
    head = {k: v for k, v in parts_[0].items() if k != "sections"}
    sections: Row = {}
    for part in parts_:
        if {k: v for k, v in part.items() if k != "sections"} != head:
            raise ValueError("receipts of different runs")
        if set(sections) & set(part["sections"]):
            raise ValueError("a section appears twice")
        sections |= part["sections"]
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
