"""Finite adaptive-null upper certificates on the two difficult 0.75x alternatives.

Read BOUNDS.md for the convexity argument and limits. Only the dual price proposal
uses a floating-point solver. Certification needs no simulated or scored draws.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from fractions import Fraction as F
from importlib import import_module
from math import ceil, floor, log1p
from pathlib import Path
from typing import Any

from bench import low_limits as ll
from bench.frontier.bounds_k10 import FOCUS, PIN, inputs, witness

# Rounded scenarios near PR 95's observed means, not population cost guarantees.
BUDGETS = {"D": ("9.5", "10.32", "20"), "B": ("7.8", "9.5", "20")}
GRID = 192
Group = tuple[int, ll.Law, ll.Law]
Menu = dict[str, list[Group]]


def shift(q: ll.Law, loss: F, gain: F) -> ll.Law:
    """Change the discordant probabilities and keep the conditional tie law."""
    x, y, a, b = q
    scale = 1 - (loss + gain) / (a + b)
    return (x + loss, y + gain, a * scale, b * scale)


def menu(cell: ll.Cell) -> Menu:
    if cell not in FOCUS:
        raise ValueError("expected a 200-task focus cell")
    base = [(n, p, q) for (n, p), (_, q) in zip(cell.types(), witness(cell), strict=True)]
    cases: Menu = {"tilt": base}
    n, p, q = base[0]
    # Opposing shifts within the high baseline group preserve the exact null.
    cases["split"] = [(n // 2, p, shift(q, F(i, 500), F(0))) for i in (-1, 1)] + base[1:]
    # Concentrate one extra expected loss in the first two high-baseline tasks.
    cases["concentrated"] = [
        (2, p, shift(q, F(1, 2), F(0))),
        (n - 2, p, shift(q, F(-1, n - 2), F(0))),
        *base[1:],
    ]
    for direction in (-1, 1):
        if cell.population == "D":
            for scale in (1000, 5000, 20000):
                delta = F(direction, scale)
                cases[f"ties/{delta}"] = [(n, p, shift(q, delta, delta)), *base[1:]]
        else:
            m, v, w = base[1]
            for scale in (1000, 5000, 20000):
                delta = F(direction, scale)
                cases[f"exchange/{delta}"] = [
                    (n, p, shift(q, delta, F(0))),
                    (m, v, shift(w, -n * delta / (2 * m), n * delta / (2 * m))),
                    *base[2:],
                ]
            for scale in (100, 500):
                delta = F(direction, scale)
                cases[f"ties/{delta}"] = [base[0], (m, v, shift(w, delta, delta)), *base[2:]]
    return cases


def kernel(cell: ll.Cell, groups: list[Group], grid: int) -> ll.Kernel:
    # Verify the full ordered P, including split groups, before using any witness.
    if any(n < 1 for n, _, _ in groups) or [p for n, p, _ in groups for _ in range(n)] != [
        p for n, p in cell.types() for _ in range(n)
    ]:
        raise ValueError("changed alternative")
    if sum(n * (q[0] - q[1]) for n, _, q in groups) != cell.n * cell.margin:
        raise ValueError("off-margin witness")
    factors = [ll.group(n, p, q, grid) for n, p, q in groups if p != q]
    result = factors[0]
    for factor in factors[1:]:
        result = ll.combine(result, factor)
    return result


def symmetrized(n: int, p: ll.Law, fixed: int, active: int, q: ll.Law, grid: int) -> ll.Mass:
    """Split Q/P after a hidden uniform permutation of task assignments.

    Among n tasks, force 'fixed' losses, let 'active' tasks have law q, and
    force ties on the rest with P conditional tie law. See BOUNDS.md.
    """
    if (
        min(*p, *q, fixed, active, n - fixed - active) < 0
        or sum(p) != 1
        or sum(q) != 1
        or not p[0]
        or not p[2] + p[3]
        or any(y and not x for x, y in zip(p, q, strict=True))
        or p[2] * q[3] != p[3] * q[2]
    ):
        raise ValueError("invalid symmetrized law")
    pd, pt = ll.atoms(n, p)
    qd, qt = ll.atoms(active, q)
    split: dict[int, int] = {}
    for i, row in enumerate(qt, fixed):
        for j, y in enumerate(row):
            x = pt[i][j]
            if not y or x * ll.MASS < pd:
                # Includes the Q/P = 0 case. Pay one in the missing mass.
                continue
            k, u = ll.split(grid, F(y * pd, x * qd))
            for at, weight in ((k, 1 - u), (k + 1, u)):
                part = x * ll.MASS * weight.numerator // (pd * weight.denominator)
                split[at] = split.get(at, 0) + part
    return ll.dense(split)


def concentrated(cell: ll.Cell, grid: int) -> dict[str, ll.Mass]:
    groups = witness(cell)
    n, p = cell.types()[0]
    q = groups[0][1]
    rest = [
        (count, alt, null)
        for (count, alt), (_, null) in zip(cell.types()[1:], groups[1:], strict=True)
        if alt != null
    ]
    suffix = [ll.group(k, alt, null, grid).split for k, alt, null in rest]
    result: dict[str, ll.Mass] = {}
    for fixed in range(1, floor(n * q[0]) + 1):
        active = n - fixed
        x = (n * q[0] - fixed) / active
        y = n * q[1] / active
        replacement = shift(q, x - q[0], y - q[1])
        if fixed + active * (replacement[0] - replacement[1]) != n * (q[0] - q[1]):
            raise ArithmeticError("invalid concentrated null")
        law = symmetrized(n, p, fixed, active, replacement, grid)
        for extra in suffix:
            law = ll.convolve(law, extra)
        result[f"hidden/{fixed}"] = law
    return result


def chords(v: Any, grid: int) -> Any:
    """Tighten pointwise upper values with secants of the true convex value."""
    np = import_module("numpy")
    scale = 1 << 30
    ds = [1 << i for i in range(len(v).bit_length()) if (2 << i) < len(v)]
    for d in (*ds, *reversed(ds)):
        # The underlying function is nonincreasing, so this preserves bounds
        # and lets us safely round the larger left coefficient upwards.
        v = np.minimum.accumulate(v)
        ratio = ll.point(grid, d)
        left = ceil(scale * ratio / (1 + ratio))
        interp = (left * v[: -2 * d] + (scale - left) * v[2 * d :] + scale - 1) // scale
        v[d:-d] = np.minimum(v[d:-d], interp)
    return v


def adaptive(
    actions: Sequence[ll.Mass], lam: F, price: F, grid: int, horizon: int = ll.HORIZON
) -> F:
    """Upper-bound robust stopping value, before adding alpha and budget terms."""
    np = import_module("numpy")
    if not actions or min(lam, price, horizon) < 0 or grid <= 0:
        raise ValueError("invalid adaptive problem")
    low, high = -12 * grid, 10 * grid
    rates = ll.lower_ratios(grid, low, high)
    stop = np.array(
        [
            max(0, ll.VALUE - ll.VALUE * lam.numerator * r // (ll.UNIT * lam.denominator))
            for r in rates
        ],
        dtype=np.int64,
    )
    charge = min(ll.VALUE, floor(price * ll.VALUE))
    prepared: list[tuple[int, list[tuple[int, int]]]] = []
    for action in actions:
        weights: list[int] = action.weights.tolist()
        missing = ll.MASS - sum(weights)
        if missing < 0 or any(type(x) is not int or x < 0 for x in weights):
            raise ValueError("invalid subprobability")
        shifts = [(i, x) for i, x in enumerate(weights, action.first) if x]
        prepared.append((missing, shifts))
    v = stop
    for _ in range(horizon):
        robust = np.full_like(v, ll.VALUE)
        for missing, shifts in prepared:
            # Sparse integer convolution. Below the grid pay one, above use
            # the value at the last knot. Products and sums are at most 2^62.
            total = np.full_like(v, missing * ll.VALUE)
            for i, w in shifts:
                if i < 0:
                    total[:-i] += w * ll.VALUE
                    total[-i:] += w * v[:i]
                elif i > 0:
                    total[:-i] += w * v[i:]
                    total[-i:] += w * v[-1]
                else:
                    total += w * v
            mean = (total + ll.MASS - 1) // ll.MASS
            robust = np.minimum(robust, mean)
        v = chords(np.maximum(stop, robust - charge), grid)
    return F(int(v[-low]), ll.VALUE)


def proposal() -> ll.Row:
    """Find multipliers on the simple witness alone. Accuracy affects tightness only."""
    from bench import apex_limits as old

    terms: ll.Row = {}
    for cell in FOCUS:
        raw = kernel(cell, menu(cell)["tilt"], GRID).split
        k = old.kernel(
            raw.first, raw.weights / raw.weights.sum(), log1p(1 / GRID), low=-12, high=10
        )
        terms[cell.key] = {}
        for budget in BUDGETS[cell.population]:
            _, (lam, price, _) = old.descend(
                k,
                float(cell.level),
                (*old.START[:2], 0.0),
                null_budget=False,
                budget=float(budget),
            )
            terms[cell.key][budget] = [f"{lam:.9f}", f"{price:.9f}"]
    return terms


def certify(terms: ll.Row) -> ll.Row:
    rows: ll.Row = {}
    pooled = inputs()
    original = json.loads(
        (Path(__file__).parents[1] / "low_limits.json").read_text(encoding="ascii")
    )
    savings = 0
    for cell in FOCUS:
        kernels = {k: kernel(cell, g, GRID) for k, g in menu(cell).items()}
        hidden = concentrated(cell, GRID)
        actions = [k.split for k in kernels.values()]
        actions.extend(hidden.values())
        base = pooled["cells"][cell.key]
        common = [base["lambda"], pooled["common_price"]]
        row: ll.Row = {}
        for label in (*BUDGETS[cell.population], "common"):
            lam, price = map(F, common if label == "common" else terms[cell.key][label])
            extra = lam * cell.level + (0 if label == "common" else price * F(label))
            simple = ll.stopping(actions[0], lam, price, GRID)
            upper = adaptive(actions, lam, price, GRID)
            if upper > simple:
                raise ArithmeticError("adaptive bound exceeded simple bound")
            row[label] = dict(
                simple_upper=ceil((simple + extra) * ll.TICKS),
                adaptive_upper=ceil((upper + extra) * ll.TICKS),
            )
        rows[cell.key] = dict(actions=[*kernels, *hidden], bounds=row)
        if row["common"]["simple_upper"] != original["results"][cell.key]["stopping_term_upper"]:
            raise ValueError("inconsistent parent term")
        savings += row["common"]["simple_upper"] - row["common"]["adaptive_upper"]
    # The other 22 terms and the original common price are unchanged.
    return dict(
        version="low-frontier/adaptive-bounds/1",
        units_per_one=ll.TICKS,
        parent_sha256=PIN,
        grid=GRID,
        horizon=ll.HORIZON,
        terms=terms,
        cells=rows,
        pooled_upper=original["mean_stopping_upper"] - savings // 24,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--check", type=Path)
    args = parser.parse_args()
    prior = args.check.read_text(encoding="ascii") if args.check else None
    terms = json.loads(prior)["terms"] if prior is not None else proposal()
    data = json.dumps(certify(terms), indent=2, sort_keys=True) + "\n"
    if prior is not None:
        if prior != data:
            raise ValueError("adaptive certificate differs from replay")
    else:
        with args.out.open("x", encoding="ascii", newline="\n") as fh:
            fh.write(data)
    print(data)


if __name__ == "__main__":
    main()
