"""Ceilings on the correct-decision rate of any contract-valid test near the margin.

Run python -B -m bench.apex_limits --out NEW.json in the validator environment with one
thread. It needs NumPy and SciPy and takes several CPU-minutes. Pass --check OLD.json
to recompute every figure from the recorded multipliers without any search.

Scope. The 72 taskwise stress alternatives without swaps: 24 panel designs at a mean
loss of 0.5, 0.75 or 1.25 times the margin. Tasks are independent, rounds are
independent, and each task-round pair has the exact four-outcome law P_i of
bench.margin_information.task_law. No policy is run and nothing is simulated.

Class of tests. Seen only through "declares the correct direction", a contract-valid
policy is a stopping time T <= 20 on completed rounds with an event A known at T. It
may use both labels of every pair, the whole history and private randomness. The
contract gives Q(A) <= alpha under every null Q with independent tasks and a mean loss
at the margin, where alpha is the bound of the correct direction: 1/40 at 100 tasks,
1/72 for PASS and 1/50 for BLOCK at 200 tasks. A mean of at most 20 launches in this
cell gives E_P[T] <= 9.5. K10 is outside the class. It spends ten rounds and is not
held to alpha.

Two nulls. "thinned" is the benchmark's own margin cell, the same panel thinned at the
margin. It is a benchmark setting, so E_Q[T] <= 9.5 holds there as well. "tilted" is the
product law of bench.margin_information.witness, the closest null in relative entropy.
It is not a benchmark setting and carries no budget. Both have the support of P.

Bound. Let rho be the one-round ratio, the product over tasks of Q_i/P_i at the observed
outcomes, and r_t the product of the first t of them. Under P it is a martingale with
mean one, Q(A) = E_P[r_T 1_A] and E_Q[T] is the sum over t < 20 of E_P[r_t 1{T > t}].
For any lam, cp, cq >= 0, adding the three slack terms and maximizing over (T, A) gives

    P(A) <= lam alpha + 9.5 cp + 9.5 cq + W_0(1),
    W_20(r) = max(0, 1 - lam r),
    W_t(r) = max(W_20(r), E_P[W_{t+1}(r rho)] - cp - cq r).

W_0(1) is the value of an optimal stopping problem. Rounds are independent, so r_t is a
Markov chain in the policy's own filtration and neither history nor randomization can
beat it. Every choice of multipliers is a valid bound. A poor search loses tightness
and nothing else. cq is zero for the tilted null and for the labelled variant of the
thinned null without its budget.

Numerical error is pushed upward. By induction every W_t is convex, nonincreasing and
between zero and one.
(i) Each per-task ratio is split between its two neighbours on the lattice
    exp(step * integers) with its mean unchanged. Given the true ratios the split
    ratios are independent with the true means, so their product rho' satisfies
    E[rho' | rho] = rho. Conditional Jensen gives E W(r rho') >= E W(r rho) for convex
    W, and induction on t shows that the value of the split chain dominates W_t.
(ii) rho' and r share one lattice. The chain started at one never leaves it, so the
    recursion needs no interpolation.
(iii) The grid is finite. Below it W is replaced by one and above it by its value at
    the top point. The lower tail of rho' is valued at one and its upper tail is moved
    down to the last kept point. W is nonincreasing and at most one, so each
    replacement can only raise the result, and the recursion is monotone.
(iv) Floating point is not enclosed by intervals. Lattice weights and FFT products are
    accurate to about 1e-13. Every round adds GUARD, and the reported value adds
    ALLOWANCE before it is rounded up at six decimals.

Search. The dual is convex in the multipliers. A forward pass of the rule that attains
W on the lattice gives its exact subgradient: alpha minus the level, and 9.5 minus the
mean rounds under P and under Q. L-BFGS-B runs on a coarse lattice and is polished on a
finer one. The multipliers are then rounded to five significant digits and recorded.
Each reported bound is a single evaluation at the recorded multipliers on the finest
lattice, so it can be checked without trusting the search. At the optimum lam is the
ceiling's gain per unit of level and cp its gain per round of mean budget.

Comparison. Counts of the near-margin policy and of K10 are read from the scored pack
for comparison only. Nothing here was tuned on them. K10 gets a one-sided
Clopper-Pearson lower limit at family error 1/20 over the 72 cells. A cell is flagged
when that limit exceeds the ceiling. No contract-valid policy can match K10 there, up
to that Monte Carlo error. The margin block of a row holds the rates of the same call
in the thinned margin cell. Where K10's limit there exceeds alpha, K10 is measurably
outside the class.

What a ceiling is not. It is an oracle bound for one alternative at a time. The test
may know P exactly and has to respect one null only. No single policy attains 72
ceilings together, so a ceiling above K10 does not show that K10 can be matched.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections.abc import Callable, Iterator, Sequence
from fractions import Fraction as F
from hashlib import sha256
from importlib import import_module
from math import ceil, exp, floor, inf, log
from pathlib import Path
from typing import Any, NamedTuple

from bench import margin_information as mi
from bench.tuned.archive import dump, read, write

VERSION = "apex-limits/1"
HERE = Path(__file__).parent
PACK = HERE / "slack_scored.json.gz"
SCORED = "f2801c1a1786ac93358aa2696d46c9402dd62340240cc4b421347186b10231ee"
REPORT = "2382faa0ad85ffada6759718167ebeb4847bf49ca31bda45e718cca976769aca"
HORIZON = 20
BUDGET = F(19, 2)
STEPS = (1 / 250, 1 / 1000, 1 / 4000)
LOW, HIGH = -20.0, 12.0
TAIL = 1e-13
GUARD = 1e-13
ALLOWANCE = 1e-7
TICKS = 10**6
FAMILY = F(1, 20)
START = (5.0, 0.02, 0.02)
NULLS = ("thinned_no_null_budget", "thinned", "tilted")
SCOPE = (
    "Offline calculation on the taskwise stress laws without swaps. Each ceiling is an "
    "oracle bound for one alternative and one null. It limits every contract-valid policy "
    "and promises nothing about attainability, field performance or release eligibility."
)
Masses = Sequence[F]
Types = Sequence[tuple[int, Masses, Masses]]
Row = dict[str, Any]


class Kernel(NamedTuple):
    """One-round law of the split ratio and the grid it acts on."""

    step: float
    r: Any
    origin: int
    weights: Any
    offset: int
    dropped: float
    below: int
    above: int
    back: tuple[int, Any]
    ahead: tuple[int, Any]


class Rule(NamedTuple):
    """Envelope at r = 1 and the lattice rule that attains it."""

    start: float
    power: float
    level: float
    rounds: float
    null_rounds: float


def split(ratio: float, step: float) -> tuple[tuple[int, float], ...]:
    """Move one atom to its two lattice neighbours and keep its mean."""
    if not ratio > 0 or not step > 0:
        raise ValueError("expected a positive ratio and step")
    k = floor(log(ratio) / step)
    while exp(k * step) > ratio:
        k -= 1
    while exp((k + 1) * step) <= ratio:
        k += 1
    a, b = exp(k * step), exp((k + 1) * step)
    up = (ratio - a) / (b - a)
    return ((k, 1.0 - up), (k + 1, up)) if up > 0 else ((k, 1.0),)


def task(p: Masses, q: Masses, step: float) -> dict[int, float]:
    """Lattice law of Q/P for one task under P. Equal supports keep its mean at one."""
    if (
        len(p) != len(q)
        or min(*p, *q) < 0
        or sum(p) != 1
        or sum(q) != 1
        or any((x == 0) != (y == 0) for x, y in zip(p, q, strict=True))
    ):
        raise ValueError("expected two laws with one support")
    out: dict[int, float] = {}
    for x, y in zip(p, q, strict=True):
        if x:
            for k, w in split(float(y / x), step):
                out[k] = out.get(k, 0.0) + float(x) * w
    return out


def one_round(types: Types, step: float) -> tuple[int, Any]:
    """Exact convolution over independent tasks. Returns the first index and the law."""
    np = import_module("numpy")
    first, law = 0, np.ones(1)
    for count, p, q in types:
        atoms = task(p, q, step)
        low, high = min(atoms), max(atoms)
        if count < 1:
            raise ValueError("expected a positive multiplicity")
        if low == high == 0:
            continue
        for _ in range(count):
            wider = np.zeros(len(law) + high - low)
            for k, w in atoms.items():
                wider[k - low : k - low + len(law)] += w * law
            first, law = first + low, wider
    return first, law


def kernel(
    first: int, law: Any, step: float, *, low: float = LOW, high: float = HIGH, tail: float = TAIL
) -> Kernel:
    """Cut both tails upward and prepare the transforms of both passes."""
    np, fft = import_module("numpy"), import_module("scipy.fft")
    if not low < 0 < high or not 0 <= tail < 0.25 or abs(float(law.sum()) - 1) > 1e-9:
        raise ValueError("invalid grid or law")
    start = int(np.searchsorted(np.cumsum(law), tail))
    stop = len(law) - int(np.searchsorted(np.cumsum(law[::-1]), tail))
    weights = law[start:stop].copy()
    weights[-1] += law[stop:].sum()
    offset = first + start
    lo, hi = floor(low / step), ceil(high / step)
    size = hi - lo + 1
    below, above = max(0, -offset), max(0, offset + len(weights) - 1)
    back = fft.next_fast_len(size + below + above, real=True)
    ahead = fft.next_fast_len(size + len(weights) - 1, real=True)
    return Kernel(
        step,
        np.exp(step * np.arange(lo, hi + 1)),
        -lo,
        weights,
        offset,
        float(law[:start].sum()),
        below,
        above,
        (back, np.conj(fft.rfft(weights, back))),
        (ahead, fft.rfft(weights, ahead)),
    )


def backward(
    k: Kernel, lam: float, cp: float, cq: float, horizon: int = HORIZON
) -> Iterator[tuple[Any, Any]]:
    """Yield the envelope of W_t on the grid and its continuation set, last round first."""
    np, fft = import_module("numpy"), import_module("scipy.fft")
    if not min(lam, cp, cq) >= 0 or horizon < 0:
        raise ValueError("expected nonnegative multipliers")
    size, (length, spectrum) = len(k.r), k.back
    shift = k.below + k.offset
    stop = np.maximum(0.0, 1.0 - lam * k.r)
    gain = k.dropped + GUARD - cp - cq * k.r
    v = stop
    for _ in range(horizon):
        padded = np.concatenate((np.ones(k.below), v, np.full(k.above, v[-1])))
        mean = fft.irfft(fft.rfft(padded, length) * spectrum, length)[shift : shift + size]
        ahead = mean + gain
        go = ahead > stop
        v = np.minimum(1.0, np.where(go, ahead, stop))
        yield v, go


def envelope(k: Kernel, lam: float, cp: float, cq: float, horizon: int = HORIZON) -> float:
    """Upper bound on W_0(1)."""
    v = max(0.0, 1.0 - lam)
    for values, _ in backward(k, lam, cp, cq, horizon):
        v = float(values[k.origin])
    return v


def rule(k: Kernel, lam: float, cp: float, cq: float, horizon: int = HORIZON) -> Rule:
    """Follow the lattice rule forward under P. Mass leaving the grid is scored as in backward."""
    np, fft = import_module("numpy"), import_module("scipy.fft")
    steps = list(backward(k, lam, cp, cq, horizon))[::-1]
    size, width, (length, spectrum) = len(k.r), len(k.weights), k.ahead
    declare = lam * k.r < 1.0
    source, target = max(0, -k.offset), max(0, k.offset)
    kept = max(0, min(size + width - 1 - source, size - target))
    mass = np.zeros(size)
    mass[k.origin] = 1.0
    power = level = rounds = null_rounds = 0.0
    for _, go in steps:
        halted = np.where(go | ~declare, 0.0, mass)
        power += float(halted.sum())
        level += float(halted @ k.r)
        moving = np.where(go, mass, 0.0)
        rounds += float(moving.sum())
        null_rounds += float(moving @ k.r)
        spread = fft.irfft(fft.rfft(moving, length) * spectrum, length)[: size + width - 1]
        spread = np.maximum(spread, 0.0)
        mass = np.zeros(size)
        mass[target : target + kept] = spread[source : source + kept]
        mass[-1] += float(spread[source + kept :].sum())
        power += float(spread[:source].sum()) + k.dropped * float(moving.sum())
    power += float(mass[declare].sum())
    level += float(mass[declare] @ k.r[declare])
    start = float(steps[0][0][k.origin]) if steps else max(0.0, 1.0 - lam)
    return Rule(start, power, level, rounds, null_rounds)


def dual(
    k: Kernel, alpha: float, x: Sequence[float], *, budget: float, horizon: int
) -> tuple[float, tuple[float, float, float]]:
    """The bound at multipliers x = (lam, cp, cq) and one subgradient."""
    lam, cp, cq = x
    out = rule(k, lam, cp, cq, horizon)
    value = lam * alpha + budget * (cp + cq) + out.start
    return value, (alpha - out.level, budget - out.rounds, budget - out.null_rounds)


def descend(
    k: Kernel,
    alpha: float,
    start: Sequence[float],
    *,
    null_budget: bool,
    budget: float = float(BUDGET),
    horizon: int = HORIZON,
    calls: int = 150,
    rounds: int = 2,
) -> tuple[float, tuple[float, float, float]]:
    """Minimize the dual. The best evaluated point is returned, whatever the optimizer reports."""
    np, optimize = import_module("numpy"), import_module("scipy.optimize")
    free = 3 if null_budget else 2
    if len(start) != 3 or min(start) < 0 or (start[2] and not null_budget):
        raise ValueError("invalid starting multipliers")
    best: list[Any] = [inf, tuple(float(v) for v in start)]

    def objective(z: Any, scale: Any) -> tuple[float, Any]:
        x = [float(v) for v in z * scale] + [0.0] * (3 - free)
        value, slope = dual(k, alpha, x, budget=budget, horizon=horizon)
        if value < best[0]:
            best[:] = [value, (x[0], x[1], x[2])]
        return value, np.array(slope[:free]) * scale

    scale = np.array([v or d for v, d in zip(start, START, strict=True)][:free])
    for _ in range(rounds):
        before = best[0]
        point = np.array(best[1][:free])
        scale = np.where(point > 0, point, scale)
        optimize.minimize(
            objective,
            point / scale,
            args=(scale,),
            jac=True,
            method="L-BFGS-B",
            bounds=[(0.0, None)] * free,
            options=dict(maxfun=calls, ftol=1e-15, gtol=1e-12),
        )
        if before - best[0] < 1e-9:
            break
    return best[0], best[1]


def certify(k: Kernel, alpha: F, texts: Sequence[str], *, budget: F = BUDGET) -> int:
    """One evaluation at recorded multipliers. Millionths, rounded up."""
    lam, cp, cq = (float(t) for t in texts)
    value = lam * float(alpha) + float(budget) * (cp + cq) + envelope(k, lam, cp, cq)
    return min(TICKS, ceil((value + ALLOWANCE) * TICKS))


def record(x: Sequence[float]) -> list[str]:
    return [f"{v:.5g}" for v in x]


def places(x: F, *, up: bool | None = None) -> str:
    """Six decimals: rounded up, down, or half up when up is None."""
    if x < 0:
        raise ValueError("expected a nonnegative quantity")
    scaled = x * TICKS
    ticks = ceil(scaled) if up else floor(scaled) if up is False else floor(scaled + F(1, 2))
    return f"{ticks // TICKS}.{ticks % TICKS:06d}"


def lower(hits: int, reps: int, level: F) -> int:
    """One-sided Clopper-Pearson lower limit in millionths, rounded down and re-checked."""
    stats = import_module("scipy.stats")
    if not 0 <= hits <= reps or reps < 1 or not 0 < level < 1:
        raise ValueError("invalid Monte Carlo counts")
    if hits == 0:
        return 0
    ticks = floor(float(stats.beta.ppf(float(level), hits, reps - hits + 1)) * TICKS)
    if not float(stats.binom.sf(hits - 1, reps, ticks / TICKS)) <= float(level):
        raise ArithmeticError("lower limit is not conservative")
    return ticks


def inputs() -> tuple[mi.Profiles, list[Row]]:
    """Pinned task histograms and the taskwise stress rows of the scored pack."""
    profiles = read(Path(mi.__file__).with_suffix(".json"))["profiles"]
    raw = gzip.decompress(PACK.read_bytes())
    if sha256(dump(profiles)).hexdigest() != mi.PROFILES or sha256(raw).hexdigest() != SCORED:
        raise ValueError("unexpected task counts or scored pack")
    study = json.loads(raw)
    rows = [r for r in study["rows"] if r["study"] == "stress" and r["layout"] == "taskwise"]
    if study["report_sha256"] != REPORT or len(rows) != 192:
        raise ValueError("unexpected scored study")
    return profiles, rows


def laws(spec: Row, margin_spec: Row, counts: list[list[int]]) -> dict[str, list[Any]]:
    """The alternative paired with each null, after exact checks against the registered cell."""
    n, margin = spec["n"], F(spec["m"], 100)
    loss = margin * mi.SHAPES[spec["shape"]] / 4
    rate = F(sum(c * (2 * h + d) for c, _, d, h in counts), sum(2 * c * t for c, t, _, _ in counts))
    alt = [(c, mi.task_law(t, d, h, loss / rate)) for c, t, d, h in counts]
    null = [mi.task_law(t, d, h, margin / rate) for _, t, d, h in counts]
    if (
        spec["swap_pairs"]
        or margin_spec["swap_pairs"]
        or margin_spec["shape"] != "uniform_m"
        or any(margin_spec[k] != spec[k] for k in ("source", "n", "m"))
        or F(*spec["thinning"]) != loss / rate
        or F(*margin_spec["thinning"]) != margin / rate
        or F(spec["loss"]) != loss
        or spec["target"] != (1 if loss < margin else -1)
        or margin_spec["target"] is not None
        or sum(c for c, _ in alt) != n
        or sum(c * (p[0] - p[1]) for c, p in alt) != n * loss
        or sum(c * (q[0] - q[1]) for (c, _), q in zip(alt, null, strict=True)) != n * margin
    ):
        raise ValueError("law differs from the registered cell")
    _, tilted = mi.witness(alt, margin)
    thinned = [(c, p, q) for (c, p), q in zip(alt, null, strict=True)]
    return dict(thinned=thinned, tilted=[(t.multiplicity, t.p, t.q) for t in tilted])


def solve(kernels: Sequence[Kernel], alpha: F, name: str, start: Sequence[float]) -> list[str]:
    """Multipliers for one null: search on the first lattice and polish on the second."""
    coarse, fine = kernels[0], kernels[1]
    wide = name == "thinned"
    _, x = descend(coarse, float(alpha), start, null_budget=wide)
    _, x = descend(fine, float(alpha), x, null_budget=wide, calls=12, rounds=1)
    return record(x)


def ceilings(
    spec: Row, margin_spec: Row, counts: list[list[int]], stored: Row | None = None
) -> dict[str, Row]:
    """Bounds for one cell at each level. Recorded multipliers replace the search."""
    n = spec["n"]
    passed = spec["target"] == 1
    main = F(1, 40 if n == 100 else 72 if passed else 50)
    levels = [main] if n == 100 else [main, F(1, 40)]
    types = laws(spec, margin_spec, counts)
    grids = {
        key: [
            kernel(*one_round(v, step), step) for step in (STEPS if stored is None else STEPS[2:])
        ]
        for key, v in types.items()
    }
    out: dict[str, Row] = {}
    hints: dict[str, Sequence[float]] = {}
    for alpha in levels:
        bounds: dict[str, Row] = {}
        for name in NULLS:
            ks = grids[name.split("_")[0]]
            if stored is not None:
                texts = stored[str(alpha)]["bounds"][name]["multipliers"]
            elif name == "thinned":
                # The plain solution stays optimal while the null budget is slack.
                texts = bounds["thinned_no_null_budget"]["multipliers"]
                lam, cp, cq = (float(t) for t in texts)
                if rule(ks[1], lam, cp, cq).null_rounds > float(BUDGET) - 0.25:
                    wide = solve(ks, alpha, name, (lam, cp, cq))
                    if certify(ks[-1], alpha, wide) < certify(ks[-1], alpha, texts):
                        texts = wide
            else:
                texts = solve(ks, alpha, name, hints.get(name, (*START[:2], 0.0)))
            if len(texts) != 3 or (name != "thinned" and float(texts[2])):
                raise ValueError("invalid multipliers")
            hints[name] = [float(t) for t in texts]
            ticks = certify(ks[-1], alpha, texts)
            bounds[name] = dict(bound=places(F(ticks, TICKS)), multipliers=list(texts))
        best = min(("thinned", "tilted"), key=lambda key: (bounds[key]["bound"], key))
        out[str(alpha)] = dict(
            alpha=str(alpha), bound=bounds[best]["bound"], null=best, bounds=bounds
        )
    return out


def cell(
    spec: Row, margin_spec: Row, counts: list[list[int]], level: F, stored: Row | None = None
) -> Row:
    """One alternative: ceilings, measured rates, the flag and the same call at the margin."""
    passed = spec["target"] == 1
    direction = "PASS" if passed else "BLOCK"
    reps = spec["reps"]
    if margin_spec["reps"] != reps:
        raise ValueError("unexpected Monte Carlo counts")
    found = ceilings(spec, margin_spec, counts, stored)
    main = next(iter(found.values()))
    arci, k10 = (spec["methods"][key][direction] for key in ("slack", "K10"))
    edge = {key: margin_spec["methods"][key][direction] for key in ("slack", "K10")}
    limit, edge_limit = lower(k10, reps, level), lower(edge["K10"], reps, level)
    row = dict(
        source=spec["source"],
        n=spec["n"],
        m=spec["m"],
        shape=spec["shape"],
        direction=direction,
        loss=spec["loss"],
        thinning=str(F(*spec["thinning"])),
        **main,
        reps=reps,
        slack_hits=arci,
        k10_hits=k10,
        slack=places(F(arci, reps)),
        k10=places(F(k10, reps)),
        k10_lower=places(F(limit, TICKS)),
        flagged=F(limit, TICKS) > F(main["bound"]),
        k10_estimate_above_bound=F(k10, reps) > F(main["bound"]),
        slack_estimate_above_bound=F(arci, reps) > F(main["bound"]),
        margin=dict(
            slack_hits=edge["slack"],
            k10_hits=edge["K10"],
            slack=places(F(edge["slack"], reps)),
            k10=places(F(edge["K10"], reps)),
            k10_lower=places(F(edge_limit, TICKS)),
            k10_estimate_above_alpha=F(edge["K10"], reps) > F(main["alpha"]),
            k10_exceeds_alpha=F(edge_limit, TICKS) > F(main["alpha"]),
        ),
    )
    if len(found) == 2:
        row["sensitivity"] = found["1/40"]
    return row


def average(rows: list[Row], pick: Callable[[Row], F], *, up: bool | None = None) -> str:
    return places(sum((pick(r) for r in rows), F(0)) / len(rows), up=up)


def part(name: str) -> Callable[[Row], F]:
    return lambda r: F(r["bounds"][name]["bound"])


def summarize(rows: list[Row]) -> Row:
    """Equal weight per cell. Ceilings round up and measured rates round half up."""
    out: Row = dict(
        cells=len(rows),
        bound=average(rows, lambda r: F(r["bound"]), up=True),
        slack=average(rows, lambda r: F(r["slack_hits"], r["reps"])),
        k10=average(rows, lambda r: F(r["k10_hits"], r["reps"])),
        k10_lower=average(rows, lambda r: F(r["k10_lower"]), up=False),
        flagged=sum(r["flagged"] for r in rows),
        k10_estimate_above_bound=sum(r["k10_estimate_above_bound"] for r in rows),
        slack_estimate_above_bound=sum(r["slack_estimate_above_bound"] for r in rows),
        tilted_is_smaller=sum(r["null"] == "tilted" for r in rows),
        k10_margin_estimate_above_alpha=sum(r["margin"]["k10_estimate_above_alpha"] for r in rows),
        k10_margin_exceeds_alpha=sum(r["margin"]["k10_exceeds_alpha"] for r in rows),
        **{key: average(rows, part(key), up=True) for key in NULLS},
    )
    wide = [r for r in rows if "sensitivity" in r]
    if wide:
        out["sensitivity"] = dict(
            cells=len(wide),
            alpha="1/40",
            bound=average(wide, lambda r: F(r["sensitivity"]["bound"]), up=True),
            bound_at_contract_alpha=average(wide, lambda r: F(r["bound"]), up=True),
            slack=average(wide, lambda r: F(r["slack_hits"], r["reps"])),
            k10=average(wide, lambda r: F(r["k10_hits"], r["reps"])),
            k10_estimate_above_bound=sum(
                F(r["k10_hits"], r["reps"]) > F(r["sensitivity"]["bound"]) for r in wide
            ),
        )
    return out


def groups(rows: list[Row]) -> dict[str, Row]:
    keys: dict[str, Callable[[Row], str]] = dict(
        design=lambda r: f"{r['n']}:{r['m']}",
        shape=lambda r: r["shape"],
        design_shape=lambda r: f"{r['n']}:{r['m']}/{r['shape']}",
        source=lambda r: r["source"],
    )
    out: dict[str, Row] = dict(all=summarize(rows))
    for name, key in keys.items():
        out[name] = {
            label: summarize([r for r in rows if key(r) == label])
            for label in sorted({key(r) for r in rows})
        }
    return out


def report(stored: Row | None = None, progress: Callable[[str], None] | None = None) -> Row:
    """All 72 cells. With a stored report, reuse its multipliers and search nothing."""
    profiles, scored = inputs()
    by = {(r["source"], r["n"], r["m"], r["shape"]): r for r in scored}
    cells = sorted(k for k in by if k[3] in mi.SHAPES)
    old = (
        {}
        if stored is None
        else {(r["source"], r["n"], r["m"], r["shape"]): r for r in stored["rows"]}
    )
    if len(cells) != 72 or len(by) != 192 or (stored is not None and set(old) != set(cells)):
        raise ValueError("unexpected study size")
    level = FAMILY / len(cells)
    rows: list[Row] = []
    for key in cells:
        prior = old.get(key)
        kept = None
        if prior is not None:
            kept = {prior["alpha"]: prior}
            if "sensitivity" in prior:
                kept["1/40"] = prior["sensitivity"]
        rows.append(
            cell(by[key], by[(*key[:3], "uniform_m")], profiles[f"{key[0]}/{key[1]}"], level, kept)
        )
        if progress is not None:
            progress(f"{len(rows)}/72 {'/'.join(map(str, key))} {rows[-1]['bound']}")
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        scored_sha256=SCORED,
        scored_report=REPORT,
        profiles_sha256=mi.PROFILES,
        method=dict(
            horizon=HORIZON,
            mean_rounds=str(BUDGET),
            lattice_steps=[str(F(s).limit_denominator(10**6)) for s in STEPS],
            log_ratio_grid=[LOW, HIGH],
            tail=TAIL,
            guard=GUARD,
            allowance=ALLOWANCE,
            multipliers=["lam", "cp", "cq"],
        ),
        confidence="One-sided Clopper-Pearson lower limits at 5% family error over 72 K10 "
        "estimates, rounded down. The margin limits are a second family of the same size.",
        units="Probabilities as six-decimal fractions. Ceilings round up. Multipliers are exact "
        "decimal inputs of the recorded evaluation.",
        flagged=sum(r["flagged"] for r in rows),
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
        stored = read(args.check)
        if report(stored) != stored:
            raise SystemExit("recorded ceilings do not reproduce")
        print(f"{len(stored['rows'])} cells reproduce from their recorded multipliers")
    elif args.out.exists():
        raise SystemExit("refusing to overwrite an existing report")
    else:
        write(args.out, report(progress=lambda line: print(line, flush=True)))


if __name__ == "__main__":
    main()
