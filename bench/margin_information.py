"""Retrospective information check on 72 independent taskwise thinning laws.

Run python -m bench.margin_information --out NEW.json with the pinned local
Gate 2 history. The receipt includes compressed task types for shallow
checkouts. The analysis uses only completed paired rounds. Discovery has the
same law under both hypotheses and supplies no distinguishing information.
No other input, including a training sample, may identify the hypothesis.

P is one panel's taskwise law at 0.5, 0.75 or 1.25 times the margin, with
fresh independent rounds. Q is a product across the same ordered tasks, with
mean loss exactly at the margin. Each task gets its own four-label law. As
in night_information, the KL chain rule and binary data processing give

    kl(s || alpha) <= E_P[T] sum_i KL(P_i || Q_i)    for s >= alpha,

where s is the probability of the correct directional call and alpha bounds
that call under Q. Expected cost 1 + 2 E_P[T] <= 20 at this particular P
allows 9.5 paired rounds. This necessary condition alone does not give a
procedure, exploit a hard horizon, or guarantee simultaneous performance.

To see how tight the choice of Q is, write x = old - new. For positive
u_i(x) = a_i + b x, apply -log(y) >= 1-y to y = u_i Q_i/P_i on the
support of P_i. Including omitted nonnegative u_i Q_i terms gives

    KL(P_i || Q_i) >= E_Pi log(u_i) + 1 - a_i - b E_Qi x.

After summing, replace sum_i E_Qi x by n times the margin. This lower
bound holds for every boundary witness, even one charging unseen outcomes.
The chosen sign of b also makes the inequality valid on the directional
null half-space. A near-equality witness uses Q_i close to P_i/u_i.
We verify feasibility and bound the divergence in exact rational arithmetic.
Identical task laws share one calculation weighted by their multiplicity.
The two tie outcomes retain their conditional probabilities under P_i.

Compare the ceiling with a separate simultaneous one-sided K10 lower bound.
The dual check also compares the empirical K10 proportion with the ceiling
from even the best product witness. This second check is descriptive.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from math import ceil, floor, isqrt, lcm
from pathlib import Path
from typing import Any, NamedTuple

from bench import night_information as ni
from bench.night_information import Law
from bench.tuned.archive import dump

SCORED = "34f93419822d1becaeb40120da52f97d48184ee6f6cf18165e3e97daf45fe1bd"
PROFILES = "a2ea6d4b9914d2d8b30a609b45814b734f64bedd87ba47f486cbe774aa5abdcc"
SHAPES = {"half_m": 2, "near_below": 3, "near_above": 5}
GRID = 10**10
PRECISION = 10**16
X = (1, -1, 0, 0)
Profiles = dict[str, list[list[int]]]
Row = dict[str, Any]


class Task(NamedTuple):
    multiplicity: int
    p: Law
    q: Law
    intercept: F


def scored() -> Row:
    raw = gzip.decompress(Path(__file__).with_name("next_scored.json.gz").read_bytes())
    if sha256(raw).hexdigest() != SCORED:
        raise ValueError("unexpected scored study")
    return json.loads(raw)


def profiles(study: Row) -> Profiles:
    """Extract task histograms from the same pinned historical binary pairs."""
    from bench.v21_compare import sources

    panels = sources()
    if study["protocol"]["panels"] != {
        key: sha256(dump([h.tasks, h.rounds])).hexdigest() for key, h in panels.items()
    }:
        raise ValueError("panel hash mismatch")
    out: Profiles = {}
    for key, h in sorted(panels.items()):
        for n in (100, 200):
            if len(h.tasks) < n:
                continue
            hist = Counter(
                (
                    sum(a[j] != b[j] for a, b in h.rounds),
                    sum(a[j] == b[j] == "1" for a, b in h.rounds),
                )
                for j in range(n)
            )
            out[f"{key}/{n}"] = [
                [count, len(h.rounds), d, both] for (d, both), count in sorted(hist.items())
            ]
    return out


def task_law(rounds: int, discordant: int, both: int, thin: F) -> Law:
    """Randomly orient a historical pair, then independently thin candidate passes."""
    if not 0 < thin < 1 or rounds < 1 or min(discordant, both) < 0 or discordant + both > rounds:
        raise ValueError("invalid empirical law")
    d, h = F(discordant, 2 * rounds), F(both, rounds)
    return d + h * thin, d * (1 - thin), h * (1 - thin), 1 - 2 * d - h + d * thin


def tilt(p: Law, b: int) -> tuple[int, int, int]:
    """Bisect sum P/(a+b*x) = 1 on a grid, using integer cross-products."""
    if abs(b) * 2 >= GRID:
        raise ValueError("tilt outside supported bracket")
    den = lcm(*(x.denominator for x in p))
    loss, gain = int(p[0] * den), int(p[1] * den)
    tie = den - loss - gain
    lo, hi = GRID - abs(b), GRID + abs(b)
    while hi - lo > 1:
        a = (lo + hi) // 2
        u = a * a - b * b
        if GRID * (loss * a * (a - b) + gain * a * (a + b) + tie * u) > den * a * u:
            lo = a
        else:
            hi = a
    return hi, loss * GRID**2 // (den * (hi + b)), gain * GRID**2 // (den * (hi - b))


def witness(types: list[tuple[int, Law]], margin: F) -> tuple[F, list[Task]]:
    """Choose the common tilt. Repair the tiny aggregate residual exactly."""
    n = sum(count for count, _ in types)
    target = n * margin * GRID

    def excess(b: int) -> F:
        total = 0
        for count, p in types:
            _, x, y = tilt(p, b)
            total += count * (x - y)
        return total - target

    lo, hi = 1 - GRID // 2, GRID // 2 - 1
    if not types or excess(lo) < 0 or excess(hi) > 0:
        raise ValueError("boundary outside supported bracket")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if excess(mid) > 0:
            lo = mid
        else:
            hi = mid
    extra = excess(lo) / GRID
    fix = max(range(len(types)), key=lambda i: types[i][1][0])
    tasks = []
    for i, (count, p) in enumerate(types):
        a, x, y = tilt(p, lo)
        loss = F(x, GRID) - (extra / count if i == fix else 0)
        gain = F(y, GRID)
        scale = (1 - loss - gain) / (p[2] + p[3])
        q = (loss, gain, p[2] * scale, p[3] * scale)
        if (
            min(q) < 0
            or sum(q) != 1
            or any((u == 0) != (v == 0) for u, v in zip(p, q, strict=True))
        ):
            raise ArithmeticError("invalid boundary support")
        tasks.append(Task(count, p, q, F(a, GRID)))
    if sum(t.multiplicity * (t.q[0] - t.q[1]) for t in tasks) != n * margin:
        raise ArithmeticError("null is off the decision boundary")
    return F(lo, GRID), tasks


def divergence(p: tuple[F, ...], q: tuple[F, ...]) -> F:
    """Upper bound KL(P||Q). A zero P mass contributes zero, even at a common zero."""
    if not p or len(p) != len(q) or min(*p, *q) < 0 or sum(p) != 1 or sum(q) != 1:
        raise ValueError("invalid probability vector")
    value = F(0)
    for x, y in zip(p, q, strict=True):
        if x:
            if not y:
                raise ValueError("infinite divergence")
            value += x * ni.log_interval(x / y)[1]
    return value


def bracket(tasks: list[Task], b: F, margin: F) -> tuple[F, F]:
    """Outward rounding at each type avoids accumulating huge rational denominators."""
    low = high = 0
    for count, p, q, intercept in tasks:
        dual = 1 - intercept - b * margin
        for mass, sign in zip(p, X, strict=True):
            dual += mass * ni.log_interval(intercept + sign * b)[0]
        low += floor(count * dual * PRECISION)
        high += ceil(count * divergence(p, q) * PRECISION)
    if not 0 < low <= high:
        raise ArithmeticError("invalid information interval")
    return F(low, PRECISION), F(high, PRECISION)


def k10_lower(hits: int, reps: int, cells: int) -> F:
    """One-sided Hoeffding with family error 1/20, rounded down to eight places."""
    if not 0 <= hits <= reps or min(reps, cells) < 1:
        raise ValueError("invalid Monte Carlo counts")
    upper = ni.log_interval(F(20 * cells))[1] / (2 * reps)
    ticks = 10**8
    error = 1 + isqrt(floor(ticks**2 * upper))
    return F(max(0, hits * ticks // reps - error), ticks)


def cell(r: Row, counts: list[list[int]]) -> Row:
    if (
        r["study"] != "stress"
        or r["layout"] != "taskwise"
        or r["swap_pairs"] != 0
        or r["shape"] not in SHAPES
    ):
        raise ValueError("outside diagnostic scope")
    n, m = r["n"], r["m"]
    margin = F(m, 100)
    loss = margin * SHAPES[r["shape"]] / 4
    passed = loss < margin
    direction = "PASS" if passed else "BLOCK"
    alpha = F(1, 40 if n == 100 else 72 if passed else 50)
    thinning = F(*r["thinning"])
    types = [(count, task_law(t, d, h, thinning)) for count, t, d, h in counts]
    if (
        sum(c for c, _ in types) != n
        or sum(c * (p[0] - p[1]) for c, p in types) != n * loss
        or F(r["loss"]) != loss
        or r["target"] != (1 if passed else -1)
    ):
        raise ValueError("alternative differs from the registered law")
    b, tasks = witness(types, margin)
    if (b < 0) != passed:
        raise ArithmeticError("tilt disagrees with direction")
    low, high = bracket(tasks, b, margin)
    power, _ = ni.bounds(ni.ROUNDS * high, alpha)
    hits, reps = r["methods"]["K10"][direction], r["reps"]
    observed = F(hits, reps)
    lower = k10_lower(hits, reps, 72)
    needed = 1 + 2 * max(F(0), ni.binary_lower(lower, alpha)) / high if lower > alpha else F(1)
    compatible = (
        observed <= alpha
        or divergence((observed, 1 - observed), (alpha, 1 - alpha)) <= ni.ROUNDS * low
    )
    return dict(
        source=r["source"],
        n=n,
        m=m,
        shape=r["shape"],
        direction=direction,
        thinning=str(thinning),
        alpha=str(alpha),
        beta=str(b),
        round_kl_lower=ni.decimal(low, 16, upper=False),
        round_kl_upper=ni.decimal(high, 16, upper=True),
        power_upper=power,
        k10_hits=hits,
        reps=reps,
        k10_lower=ni.decimal(lower, 8, upper=False),
        k10_lower_all_power=ni.decimal(k10_lower(hits, reps, 896), 8, upper=False),
        ruled_out=F(power) < lower,
        k10_estimate_within_optimal_kl_ceiling=compatible,
        launch_floor_at_k10_lower=ni.decimal(needed, 8, upper=False),
    )


def report(data: Profiles | None = None) -> Row:
    study = scored()
    if data is None:
        data = profiles(study)
    if sha256(dump(data)).hexdigest() != PROFILES:
        raise ValueError("unexpected empirical task counts")
    rows = [
        cell(r, data[f"{r['source']}/{r['n']}"])
        for r in study["rows"]
        if r["layout"] == "taskwise" and r["shape"] in SHAPES
    ]
    if len(rows) != 72 or sum(r["target"] is not None for r in study["rows"]) != 896:
        raise ValueError("unexpected study size")
    return dict(
        version="margin-information/1",
        eligible_for_ci=False,
        scope="Retrospective taskwise, no-swap stress only. Separate Monte Carlo family. "
        "An inconclusive information bound cannot establish attainability or field performance.",
        scored_sha256=SCORED,
        scored_report=study["report_sha256"],
        source_sha256=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        log_source_sha256=sha256(
            Path(ni.__file__).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        profiles=data,
        profile_order=["tasks", "pairs", "discordant", "both_pass"],
        assumptions="Independent task pairs and fresh rounds. No distinguishing side information. "
        "One uninformative discovery. At most 9.5 expected paired rounds per alternative.",
        units="Natural logarithms. Power and K10 bounds are fractions. "
        "Launch floors apply to the K10 lower bound. Each task uses its own four-label law.",
        confidence="One-sided Hoeffding at 5% family error over 72 K10 estimates. "
        "The all_power column instead protects all 896 power cells for retrospective selection.",
        ruled_out=sum(r["ruled_out"] for r in rows),
        rows=rows,
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    result = report()
    with args.out.open("xb") as f:
        f.write(dump(result) + b"\n")


if __name__ == "__main__":
    main()
