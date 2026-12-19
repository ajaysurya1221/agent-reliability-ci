"""Independent finite-horizon and terminal-tail checks. No simulation or data."""

from __future__ import annotations

import json
from fractions import Fraction as F
from itertools import product
from math import ceil, comb, prod
from pathlib import Path
from typing import Any

import pytest

from bench import low_limits as ll

P = (F(1, 2), F(1, 8), F(1, 8), F(1, 4))
Q = (F(1, 5), F(1, 5), F(1, 5), F(2, 5))
RECEIPT = Path(ll.__file__).with_suffix(".json")


def simple_test(rounds: int, alpha: F) -> F:
    """Sort full data words, with no likelihood compression or gridding."""
    pairs: list[tuple[F, F]] = []
    for word in product(range(4), repeat=2 * rounds):
        p = prod((P[z] for z in word), start=F(1))
        q = prod((Q[z] for z in word), start=F(1))
        pairs.append((p, q))
    power = F(0)
    for p, q in sorted(pairs, key=lambda pair: pair[0] / pair[1], reverse=True):
        if q >= alpha:
            return power + p * alpha / q
        power += p
        alpha -= q
    raise AssertionError("size is too large")


def exact_stop(rounds: int, lam: F, c: F) -> F:
    """Bellman recursion on the full four-label outcome tree."""
    stop = max(F(0), 1 - lam)
    if rounds == 0:
        return stop
    more = F(0)
    for i, j in product(range(4), repeat=2):
        p = P[i] * P[j]
        q = Q[i] * Q[j]
        more += p * exact_stop(rounds - 1, lam * q / p, c)
    return max(stop, more - c)


def test_grouped_lattice_encloses_full_outcomes() -> None:
    pytest.importorskip("numpy")
    for grid in (8, 64):
        base = ll.group(2, P, Q, grid)
        law = base
        for t in (1, 2, 3):
            for level in (F(1, 40), F(1, 3)):
                lo, hi = ll.fixed(law, level, grid)
                true = simple_test(t, level)
                assert lo <= true <= hi
                assert hi - lo < F(1, 40)
            law = ll.combine(law, base)
        for lam, c in ((F(2), F(1, 100)), (F(1, 3), F(0)), (F(5), F(1, 9))):
            exact = exact_stop(3, lam, c)
            bound = ll.stopping(base.split, lam, c, grid, 3)
            assert exact <= bound <= exact + F(1, 100)
        with pytest.raises(ValueError, match="negative"):
            ll.stopping(base.split, F(1), F(-1), grid)


def test_only_common_support_and_identical_conditional_ties() -> None:
    u = F(1, 4)
    for q in ((F(0), u, u, F(1, 2)), (u, u, u, u)):
        with pytest.raises(ValueError, match="common support"):
            ll.group(1, P, q, 32)
    cell = ll.CELLS[0]
    with pytest.raises(ValueError, match="off the margin"):
        ll.kernel(cell, [[str(x) for x in p] for _, p in cell.types()], 32)


def test_convolution_at_int64_extremes() -> None:
    pytest.importorskip("numpy")
    m = ll.MASS
    for x, y in (([m], [m]), ([1, m - 2, 1], [m - 1, 1]), ([1023, 1024, m - 2047], [1, m - 3, 2])):
        exact = [0] * (len(x) + len(y) - 1)
        for i, a in enumerate(x):
            for j, b in enumerate(y):
                exact[i + j] += a * b
        z = ll.convolve(ll.dense(dict(enumerate(x, -3))), ll.dense(dict(enumerate(y, 4))))
        actual = {z.first + i: v for i, v in enumerate(z.weights.tolist()) if v}
        assert actual == {j: value // m for j, value in enumerate(exact, 1) if value >= m}


def test_ratios_are_outward_even_at_lattice_knots() -> None:
    for grid in (3, ll.GRID):
        for j, r in enumerate(ll.lower_ratios(grid, -50, 50), -50):
            exact = F(grid + 1, grid) ** j
            assert F(r, ll.UNIT) <= exact
            for eps in (0, -1, 1):
                ratio = exact + F(eps, 10**80)
                i, f = ll.split(grid, ratio)
                assert 0 <= f < 1
                assert ratio == F(grid + 1, grid) ** i * (1 + f / grid)


def test_terminal_tails_and_stakes_exactly() -> None:
    receipt = json.loads(RECEIPT.read_text())
    for n, m in product((100, 200), (2, 3)):
        p = F(m, 100)
        for k in range(n * m // 100):
            b = ll.tail(n, m, k)
            assert b == sum(comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k + 1))
            assert b == F(receipt["terminal_pass_tails"][f"{n}/{m}"][k])
            # Independently recurse on each possible equal-interior extremizer
            # with integer binomial weights, avoiding factorials and CDF calls.
            for d in range(k + 1):
                u = n * m // 100 - d
                for r in range(u + 1, n - d + 1):
                    term = total = (r - u) ** r
                    for j in range(k - d):
                        term, rem = divmod(term * (r - j) * u, (j + 1) * (r - u))
                        assert rem == 0
                        total += term
                    assert F(1, 64) + F(63 * total, 64 * r**r) / b <= 1
        with pytest.raises(ValueError, match="unsupported"):
            ll.tail(n, m, n * m // 100)
    with pytest.raises(ValueError, match="unsupported"):
        ll.tail(200, 2, False)


def test_receipt_checks_all_cell_laws_and_common_price() -> None:
    data: dict[str, Any] = json.loads(RECEIPT.read_text())
    parameters = data["inputs"]
    assert len(ll.CELLS) == len(parameters["cells"]) == len(data["results"]) == 24
    price = F(parameters["common_price"])
    assert price >= 0
    total = F(0)
    for cell in ll.CELLS:
        n, m, t = cell.n, cell.points, cell.quarters
        info = parameters["cells"][cell.key]
        assert F(info["lambda"]) >= 0
        types = cell.types()
        null_loss = F(0)
        for (k, p), qraw in zip(types, info["null"], strict=True):
            q = list(map(F, qraw))
            assert min(q) >= 0 and sum(q) == sum(p) == 1
            assert all(bool(x) == bool(y) for x, y in zip(p, q, strict=True))
            assert p[2] * q[3] == p[3] * q[2]
            assert p[0] * p[1] == p[2] * p[3]
            null_loss += k * (q[0] - q[1])
        assert null_loss == F(n * m, 100)
        assert sum(k * (p[0] - p[1]) for k, p in types) == F(n * m * t, 400)
        assert sum(k * (p[0] + p[2]) for k, p in types) == n * (
            F(41, 50) if cell.population == "B" else F(9969, 12500)
        )
        row = data["results"][cell.key]
        assert F(row["alpha"]) == F(1, 40 if n == 100 else 50 if t == 5 else 72)
        total += row["stopping_term_upper"]
    assert ceil(total / 24 + F(19, 2) * price * 10**6) == data["mean_stopping_upper"] == 530064
