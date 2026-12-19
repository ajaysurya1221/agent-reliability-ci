"""Finite cone action generator for the offline 200-task, two-point study.

LP solutions nominate actions. Only full-triangle integer certificates price them.
No data, evaluation indices or simulated outcomes are inputs.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from fractions import Fraction
from functools import cache
from importlib import import_module
from math import comb
from typing import Any

from bench.frontier.payoff import Payoff
from bench.v4.reserve import envelope

N, MEAN = 200, 4
L, G = 22, 10  # Dimensions of the reduced LP (loss first).
SIZE = L * G


def _index(side: str, loss: int, gain: int) -> int | None:
    """A zero tail on the adverse axis and a plateau on the favorable axis."""
    if side == "pass":
        return loss * G + min(gain, G - 1) if loss < L else None
    if side == "block":
        return min(loss, L - 1) * G + gain if gain < G else None
    raise ValueError("invalid side")


@cache
def constraints(side: str) -> tuple[Any, int]:
    """Return cone and mean inequalities. Pricing rows come last."""
    sparse = import_module("scipy.sparse")
    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []
    size = 0

    def emit(entries: list[tuple[int | None, float]]) -> None:
        nonlocal size
        for col, val in entries:
            if col is not None and val:
                rows.append(size)
                cols.append(col)
                vals.append(val)
        size += 1

    sign = 1 if side == "pass" else -1
    for j in range(L):
        for g in range(G):
            x = _index(side, j, g)
            loss = _index(side, j + 1, g)
            gain = _index(side, j, g + 1)
            emit([(loss, 1), (gain, 1), (x, -2)])
            emit([(_index(side, j + 1, g + 1), 1), (x, -1)])
            emit([(loss, sign), (x, -sign)])
            emit([(gain, -sign), (x, sign)])
    first = size
    emit([(_index(side, MEAN, 0), 1)])
    for d in range(MEAN):
        u = MEAN - d
        for h in range(u + 1, N - d + 1):
            den = h**h
            masses = [comb(h, k) * u**k * (h - u) ** (h - k) for k in range(min(h + 1, L - d))]
            row = [(_index(side, d + k, 0), x / den) for k, x in enumerate(masses)]
            emit([*row, (_index(side, L, 0), (den - sum(masses)) / den)])
    if rows[-1] + 1 - first != 1 + MEAN * (N - MEAN):
        raise ArithmeticError("missing price constraints")
    return sparse.csr_matrix((vals, (rows, cols)), shape=(size, SIZE)), first


def certify(side: str, proposal: Any) -> Payoff:
    """Round, restore monotonicity and close under both local inequalities."""
    np = import_module("numpy")
    raw = np.asarray(proposal, dtype=float).reshape(L, G)
    if not np.isfinite(raw).all() or raw.max() > 1 + 1e-6 or raw.min() < -1e-6:
        raise ArithmeticError("out of bounds LP solution")
    step = 1 if side == "block" else -1
    monotone = np.maximum.accumulate(raw[::step, ::-step], axis=0)
    monotone = np.maximum.accumulate(monotone, axis=1)[::step, ::-step]
    if abs(monotone - raw).max() > 1e-5:
        raise ArithmeticError("large monotonicity defect")
    scale = 1 << 36
    values = np.rint(np.clip(monotone, 0, 1) * scale).astype(np.int64).ravel().tolist()

    def at(j: int, g: int) -> int:
        ix = _index(side, j, g)
        return 0 if ix is None else values[ix]

    rows = tuple(tuple(at(j, g) for j in range(N - g + 1)) for g in range(N + 1))
    return envelope(MEAN, side, rows, scale)


def propose(side: str, law: Any, wealth: Fraction, exponent: float) -> Payoff:
    """Maximize a piecewise linear proxy for x**exponent over the cone.

    The proxy only chooses a shape. The actual continuation and retirement
    problem uses a separate Bellman recursion including the unmodified
    deterministic 0/1 reward. Scale by 1/C when using any proposed shape.
    """
    np = import_module("numpy")
    sparse = import_module("scipy.sparse")
    opt = import_module("scipy.optimize")
    if not 0 < wealth < 1 or not 0 < exponent <= 1:
        raise ValueError("invalid LP parameters")
    a, first = constraints(side)
    p = law[:L, :G].ravel()
    support = np.flatnonzero(p > 1e-11)
    n = len(support)
    knot = [0.0, *(2.0**k for k in range(-10, 1))] if exponent < 1 else [0.0, 1.0]
    mask = sparse.eye(SIZE, format="csr")[support]
    eye = sparse.eye(n, format="csr")
    lhs = [sparse.hstack([a, sparse.csr_matrix((a.shape[0], n))])]
    budget = np.zeros(a.shape[0])
    budget[first:] = float(wealth) * (1 - 1e-5)
    rhs = [budget]
    for lo, hi in itertools.pairwise(knot):
        slope = (hi**exponent - lo**exponent) / (hi - lo)
        lhs.append(sparse.hstack([-slope * mask, eye]))
        rhs.append(np.full(n, lo**exponent - lo * slope))
    result = opt.linprog(
        np.r_[np.zeros(SIZE), -p[support]],
        A_ub=sparse.vstack(lhs).tocsr(),
        b_ub=np.concatenate(rhs),
        bounds=(0, 1),
        method="highs",
    )
    if not result.success:
        raise ArithmeticError(result.message)
    table = certify(side, result.x[:SIZE])
    if table.normalizer > wealth:
        raise ArithmeticError("LP proposal failed exact budget check")
    return table


def proposals(side: str, law: Any) -> Iterator[Payoff]:
    """Freeze one common opportunity set before comparing coin regimes."""
    for denominator in (2, 3, 4, 6, 8, 12, 16, 24, 32, 50, 72, 128):
        for exponent in (0.35, 0.70, 1.0):
            yield propose(side, law, Fraction(1, denominator), exponent)
