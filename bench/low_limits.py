"""Certified offline simple-null limits for the 24 diffuse D/B alternatives.

Only the optional multiplier search uses floating-point optimization. See LOW_LIMITS.md
for the proof, scope and reproduction commands. No study, panel or draw is an input.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from functools import cache, lru_cache
from importlib import import_module
from math import ceil, comb, floor, lcm, log, log1p
from pathlib import Path
from typing import Any, NamedTuple

MASS = 1 << 36
VALUE = 1 << 26
UNIT = 1 << 80
TICKS = 10**6
GRID = 192
HORIZON = 20
MEAN = F(19, 2)
Law = tuple[F, F, F, F]
Row = dict[str, Any]


class Cell(NamedTuple):
    population: str
    n: int
    points: int
    quarters: int

    @property
    def key(self) -> str:
        return f"{self.population}/{self.n}/{self.points}/{self.quarters}"

    @property
    def margin(self) -> F:
        return F(self.points, 100)

    @property
    def level(self) -> F:
        return F(1, 40 if self.n == 100 else 72 if self.quarters < 4 else 50)

    def types(self) -> list[tuple[int, Law]]:
        """Ordered labels are loss, gain, both succeed, both fail."""
        n = self.n
        groups = (
            [(4 * n // 5, F(9969, 10000)), (n // 5, F(0))]
            if self.population == "D"
            else [(4 * n // 5, F(1)), (n // 25, F(1, 2)), (4 * n // 25, F(0))]
        )
        theta = self.margin * self.quarters / 4
        thin = n * theta / sum(k * old for k, old in groups)
        out: list[tuple[int, Law]] = []
        for k, old in groups:
            new = old * (1 - thin)
            out.append((k, (old * (1 - new), (1 - old) * new, old * new, (1 - old) * (1 - new))))
        if sum(k for k, _ in out) != n or sum(k * (p[0] - p[1]) for k, p in out) != n * theta:
            raise ArithmeticError("incorrect alternative")
        return out


CELLS = tuple(
    Cell(z, n, m, t) for z in ("D", "B") for n in (100, 200) for m in (2, 3) for t in (2, 3, 5)
)


def _cdf(n: int, mean: int, k: int) -> F:
    """Binomial CDF at k with per-trial probability mean/n."""
    return F(sum(comb(n, j) * mean**j * (n - mean) ** (n - j) for j in range(k + 1)), n**n)


@lru_cache(maxsize=None, typed=True)
def tail(n: int, m: int, k: int) -> F:
    """Certified supremum of Pr(losses <= k) on the diffuse study PASS null.

    m is in percentage points. This helper verifies ALL extremal shapes for
    independent tasks, including non-identical task laws. See LOW_LIMITS.md.
    """
    if (
        any(type(x) is not int for x in (n, m, k))
        or n not in (100, 200)
        or m not in (2, 3)
        or not 0 <= k < n * m // 100
    ):
        raise ValueError("unsupported terminal design or cut")
    mean = n * m // 100
    value = _cdf(n, mean, k)
    for ones in range(k + 1):
        for varying in range(mean - ones + 1, n - ones + 1):
            if _cdf(varying, mean - ones, k - ones) > value:
                raise ArithmeticError("a heterogeneous extremizer beats the binomial")
    return value


class Mass(NamedTuple):
    first: int
    weights: Any


class Kernel(NamedTuple):
    split: Mass
    p: Mass
    q: Mass


def atoms(k: int, law: Law) -> tuple[int, list[list[int]]]:
    """Exact common denominator and masses indexed by loss and gain counts."""
    x, y, a, b = law
    den = lcm(x.denominator, y.denominator, (a + b).denominator)
    xx, yy, zz = int(den * x), int(den * y), int(den * (a + b))
    loss = [comb(k, i) * xx**i for i in range(k + 1)]
    gain = [yy**i for i in range(k + 1)]
    tie = [zz**i for i in range(k + 1)]
    table = [
        [loss[i] * comb(k - i, j) * gain[j] * tie[k - i - j] for j in range(k - i + 1 if yy else 1)]
        for i in range(k + 1 if xx else 1)
    ]
    if sum(map(sum, table)) != den**k:
        raise ArithmeticError("incorrect trinomial mass")
    return den**k, table


@cache
def point(grid: int, j: int) -> F:
    return F(grid + 1, grid) ** j


def split(grid: int, ratio: F) -> tuple[int, F]:
    """The floating index is a hint. Bracketing and the split are rational."""
    j = floor(log(float(ratio)) / log1p(1 / grid))
    while point(grid, j) > ratio:
        j -= 1
    while point(grid, j + 1) <= ratio:
        j += 1
    low = point(grid, j)
    return j, (ratio - low) * grid / low


def dense(weights: dict[int, int]) -> Mass:
    np = import_module("numpy")
    first = min(weights)
    return Mass(
        first, np.array([weights.get(i, 0) for i in range(first, max(weights) + 1)], dtype=np.int64)
    )


def group(k: int, p: Law, q: Law, grid: int) -> Kernel:
    if (
        min(*p, *q) < 0
        or sum(p) != 1
        or sum(q) != 1
        or any(bool(x) != bool(y) for x, y in zip(p, q, strict=True))
        or p[2] * q[3] != p[3] * q[2]
    ):
        raise ValueError("expected common support and equal conditional ties")
    pd, pt = atoms(k, p)
    qd, qt = atoms(k, q)
    a: dict[int, int] = defaultdict(int)
    b: dict[int, int] = defaultdict(int)
    c: dict[int, int] = defaultdict(int)
    for prow, qrow in zip(pt, qt, strict=True):
        for x, y in zip(prow, qrow, strict=True):
            u, v = x * MASS // pd, y * MASS // qd
            if u == v == 0:
                continue
            j, f = split(grid, F(y * pd, x * qd))
            # Floor both submasses. Lost mass is accounted for at full value.
            up, den = f.numerator, f.denominator
            a[j] += x * MASS * (den - up) // (pd * den)
            a[j + 1] += x * MASS * up // (pd * den)
            b[j] += u
            c[j] += v
    return Kernel(dense(a), dense(b), dense(c))


def convolve(a: Mass, b: Mass) -> Mass:
    """Floor the exact product/S. Each high/low convolution fits int64."""
    np = import_module("numpy")
    high = np.convolve(a.weights >> 10, b.weights)
    low = np.convolve(a.weights & 1023, b.weights)
    values = (high + (low >> 10)) >> 26
    kept = np.flatnonzero(values)
    if not len(kept):
        raise ArithmeticError("lattice too diffuse")
    start = int(kept[0])
    return Mass(a.first + b.first + start, values[start : int(kept[-1]) + 1])


def combine(a: Kernel, b: Kernel) -> Kernel:
    return Kernel(convolve(a.split, b.split), convolve(a.p, b.p), convolve(a.q, b.q))


def kernel(cell: Cell, witness: list[list[str]], grid: int) -> Kernel:
    groups: list[Kernel] = []
    loss = F(0)
    for (k, p), row in zip(cell.types(), witness, strict=True):
        x, y, both, neither = map(F, row)
        q = (x, y, both, neither)
        loss += k * (x - y)
        if q != p:
            groups.append(group(k, p, q, grid))
    if loss != cell.n * cell.margin:
        raise ValueError("witness is off the margin")
    result = groups[0]
    for other in groups[1:]:
        result = combine(result, other)
    return result


def lower_ratios(grid: int, first: int, last: int) -> list[int]:
    """Return floor-directed integer lower bounds on UNIT * lattice ratio."""
    lo, hi = min(first, 0), max(last, 0)
    values = [UNIT] * (hi - lo + 1)
    for j in range(1, hi + 1):
        values[j - lo] = values[j - lo - 1] * (grid + 1) // grid
    for j in range(-1, lo - 1, -1):
        values[j - lo] = values[j - lo + 1] * grid // (grid + 1)
    return values[first - lo : last - lo + 1]


def fixed(k: Kernel, level: F, grid: int) -> tuple[F, F]:
    """Bracket the optimal randomized power with the single simple null."""
    # Lower: bin both P and Q by the same observable. Charge all missing Q.
    p, q = k.p, k.q
    pvals, qvals = p.weights.tolist(), q.weights.tolist()
    available = MASS * level - (MASS - sum(qvals))
    taken = F(0)
    if available >= 0:
        for j in range(min(p.first, q.first), max(p.first + len(pvals), q.first + len(qvals))):
            x = pvals[j - p.first] if 0 <= j - p.first < len(pvals) else 0
            y = qvals[j - q.first] if 0 <= j - q.first < len(qvals) else 0
            if y > available:
                taken += x * available / y
                break
            taken += x
            available -= y
    # Upper: Jensen split, lower the cost of retained atoms, give omitted mass
    # free power. Fractional knapsack in nondecreasing ratio order.
    a = k.split
    weights = a.weights.tolist()
    r = lower_ratios(grid, a.first, a.first + len(weights) - 1)
    remaining = MASS * UNIT * level
    upper = F(MASS - sum(weights))
    for mass, ratio in zip(weights, r, strict=True):
        if mass * ratio > remaining:
            upper += remaining / ratio
            break
        upper += mass
        remaining -= mass * ratio
    if not 0 <= taken <= upper <= MASS:
        raise ArithmeticError("invalid fixed-round enclosure")
    return taken / MASS, upper / MASS


def stopping(a: Mass, lam: F, c: F, grid: int, horizon: int = HORIZON) -> F:
    """Outward bound on W_0(1), excluding the additive dual terms."""
    np = import_module("numpy")
    if min(lam, c, horizon) < 0:
        raise ValueError("negative dual multiplier or horizon")
    low, high = -12 * grid, 10 * grid
    rates = lower_ratios(grid, low, high)
    stop = np.array(
        [max(0, VALUE - VALUE * lam.numerator * r // (UNIT * lam.denominator)) for r in rates],
        dtype=np.int64,
    )
    v = stop
    below = max(-a.first, 0)
    above = max(0, a.first + len(a.weights) - 1)
    missing = MASS - int(a.weights.sum())
    if missing < 0 or int(a.weights.min()) < 0:
        raise ArithmeticError("invalid subprobability")
    charge = min(VALUE, floor(VALUE * c))
    for _ in range(horizon):
        pad = np.pad(v, (below, above), constant_values=(VALUE, v[-1]))
        sums = np.correlate(pad, a.weights, "valid")[below + a.first : below + a.first + len(v)]
        mean = (sums + missing * VALUE + MASS - 1) // MASS
        v = np.maximum(stop, mean - charge)
    return F(int(v[-low]), VALUE)


def proposal() -> Row:
    """Untrusted optimizer. Only the rational outputs matter to certification."""
    from bench import apex_limits as old
    from bench.margin_information import witness

    np = import_module("numpy")
    nulls: dict[str, list[list[str]]] = {}
    kernels: list[old.Kernel] = []
    for cell in CELLS:
        _, tasks = witness(cell.types(), cell.margin)
        nulls[cell.key] = [[str(x) for x in task.q] for task in tasks]
        a = kernel(cell, nulls[cell.key], 64).split
        kernels.append(
            old.kernel(a.first, a.weights / a.weights.sum(), log1p(1 / 64), low=-12, high=10)
        )

    def objective(x: Any) -> tuple[float, Any]:
        c = float(x[0]) * 0.02
        costs: list[float] = []
        rounds: list[float] = []
        grad: list[float] = []
        for cell, k, scale in zip(CELLS, kernels, x[1:], strict=True):
            lam = float(scale) * 6
            result = old.rule(k, lam, c, 0.0)
            costs.append(lam * float(cell.level) + result.start)
            rounds.append(result.rounds)
            grad.append(6 * (float(cell.level) - result.level) / len(CELLS))
        mean = sum(costs) / len(CELLS) + float(MEAN) * c
        return mean, np.array([0.02 * (float(MEAN) - sum(rounds) / len(CELLS)), *grad])

    size = len(CELLS) + 1
    out = import_module("scipy.optimize").minimize(
        objective,
        np.ones(size),
        jac=True,
        bounds=[(0, None)] * size,
        method="L-BFGS-B",
        options={"maxiter": 55, "ftol": 1e-12},
    )
    return {
        "common_price": f"{out.x[0] * 0.02:.8f}",
        "cells": {
            cell.key: {"lambda": f"{scale * 6:.8f}", "null": nulls[cell.key]}
            for cell, scale in zip(CELLS, out.x[1:], strict=True)
        },
    }


def certify(inputs: Row, grid: int = GRID) -> Row:
    c = F(inputs["common_price"])
    rows: dict[str, Row] = {}
    for cell in CELLS:
        given = inputs["cells"][cell.key]
        lam = F(given["lambda"])
        one = kernel(cell, given["null"], grid)
        two = combine(one, one)
        four = combine(two, two)
        eight = combine(four, four)
        ten = combine(eight, two)
        by_horizon: Row = {}
        for t, k in ((9, combine(eight, one)), (10, ten), (20, combine(ten, ten))):
            lo, hi = fixed(k, cell.level, grid)
            by_horizon[str(t)] = [floor(lo * TICKS), ceil(hi * TICKS)]
        term = lam * cell.level + stopping(one.split, lam, c, grid)
        rows[cell.key] = {
            "alpha": str(cell.level),
            "fixed": by_horizon,
            "stopping_term_upper": ceil(term * TICKS),
        }
    count = len(rows)
    means = {
        t: [
            floor(F(sum(r["fixed"][t][0] for r in rows.values()), count)),
            ceil(F(sum(r["fixed"][t][1] for r in rows.values()), count)),
        ]
        for t in ("9", "10", "20")
    }
    bound = MEAN * c * TICKS + F(sum(r["stopping_term_upper"] for r in rows.values()), count)
    return {
        "version": "low-limits/1",
        "grid": grid,
        "units_per_one": TICKS,
        "max_rounds": HORIZON,
        "mean_rounds_at_most": str(MEAN),
        "terminal_pass_tails": {
            f"{n}/{m}": [str(tail(n, m, k)) for k in range(n * m // 100)]
            for n in (100, 200)
            for m in (2, 3)
        },
        "inputs": inputs,
        "results": rows,
        "mean_fixed": means,
        "mean_stopping_upper": min(TICKS, ceil(bound)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group_args = parser.add_mutually_exclusive_group(required=True)
    group_args.add_argument("--out", type=Path)
    group_args.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        saved = json.loads(args.check.read_text(encoding="utf-8"))
        report = certify(saved["inputs"])
        if report != saved:
            raise ValueError("certificate differs from replay")
    else:
        report = certify(proposal())
        with args.out.open("x", encoding="utf-8", newline="\n") as file:
            json.dump(report, file, sort_keys=True, indent=2)
            file.write("\n")
    print(report["mean_fixed"], report["mean_stopping_upper"])


if __name__ == "__main__":
    main()
