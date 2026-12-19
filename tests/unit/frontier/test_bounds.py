"""Independent small-tree, symmetric-witness and K10 receipt checks."""

from __future__ import annotations

import json
from fractions import Fraction as F
from itertools import permutations, product
from math import prod
from typing import Any

import pytest

from bench import low_limits as ll
from bench.frontier import bounds as b
from bench.frontier import bounds_k10 as diag

P = F(1, 4), F(1, 4), F(1, 2), F(0)
Q = F(1, 2), F(1, 4), F(1, 4), F(0)
R = F(3, 8), F(1, 8), F(1, 2), F(0)


def exact_trees(horizon: int) -> list[tuple[F, F, F]]:
    """All deterministic policies, null chooses its law again at every prefix."""
    trees = [(F(0), F(0), F(0)), (F(1), F(1), F(0))]
    if horizon:
        for children in product(exact_trees(horizon - 1), repeat=3):
            power = sum((P[i] * kids[0] for i, kids in enumerate(children)), F(0))
            size = max(
                sum((q[i] * kids[1] for i, kids in enumerate(children)), F(0)) for q in (Q, R)
            )
            cost = 1 + sum((P[i] * kids[2] for i, kids in enumerate(children)), F(0))
            trees.append((power, size, cost))
    return trees


def test_adaptive_covers_all_small_trees_and_is_below_simple() -> None:
    pytest.importorskip("numpy")
    grid = 32
    menu = [ll.group(1, P, q, grid).split for q in (Q, R)]
    trees = exact_trees(2)
    assert len(trees) == 1002
    for lam, price in product((F(3, 5), F(1), F(7, 4)), (F(0), F(1, 100))):
        value = max(p - lam * q - price * t for p, q, t in trees)
        bound = b.adaptive(menu, lam, price, grid, 2)
        assert value <= bound <= min(ll.stopping(a, lam, price, grid, 2) for a in menu)
    with pytest.raises(ValueError, match="invalid adaptive"):
        b.adaptive([], F(1), F(0), 5)
    with pytest.raises(ValueError, match="subprobability"):
        b.adaptive([ll.dense({0: ll.MASS + 1})], F(1), F(0), 5)


def test_secants_on_exact_convex_functions() -> None:
    np = pytest.importorskip("numpy")
    grid = 5
    f = [max(F(0), 1 - ll.point(grid, i)) for i in range(-20, 20)]
    v = np.array([int(x * ll.VALUE) + 1 if x < 1 else ll.VALUE for x in f], dtype=np.int64)
    v[20:25] = ll.VALUE
    out = b.chords(v, grid)
    assert (out <= v).all() and out[20] < v[20]
    assert all(F(int(y), ll.VALUE) >= x for x, y in zip(f, out, strict=True))


def test_hidden_assignment_versus_full_mixture_of_labeled_data() -> None:
    pytest.importorskip("numpy")
    # All three roles differ. Every component has independent task observations.
    p = F(1, 4), F(1, 8), F(1, 8), F(1, 2)
    q = F(1, 5), F(1, 5), F(3, 25), F(12, 25)
    constant = F(1), F(0), F(0), F(0)
    tie = F(0), F(0), F(1, 5), F(4, 5)
    perms = list(permutations((q, constant, tie)))
    grid = 128
    law = b.symmetrized(3, p, 1, 1, q, grid)
    for lam in (F(1, 2), F(1), F(2)):
        reward = F(0)
        for word in product(range(4), repeat=3):
            px = prod((p[i] for i in word), start=F(1))
            qx = sum(
                (
                    prod((role[i] for role, i in zip(perm, word, strict=True)), start=F(1))
                    for perm in perms
                ),
                F(0),
            ) / len(perms)
            reward += max(F(0), px - lam * qx)
        upper = b.adaptive([law], lam, F(0), grid, 1)
        assert reward <= upper <= reward + F(1, 1000)
    with pytest.raises(ValueError, match="symmetrized"):
        b.symmetrized(3, p, 3, 1, q, grid)


def test_every_product_witness_and_hypothesis() -> None:
    for cell in diag.FOCUS:
        for groups in b.menu(cell).values():
            assert sum(n for n, _, _ in groups) == 200
            assert sum(n * (p[0] - p[1]) for n, p, _ in groups) == 3
            assert sum(n * (q[0] - q[1]) for n, _, q in groups) == 4
            assert all(sum(q) == 1 and min(q) >= 0 for _, _, q in groups)
    cell = diag.FOCUS[0]
    groups = b.menu(cell)["tilt"]
    n, p, q = groups[0]
    with pytest.raises(ValueError, match="off-margin"):
        b.kernel(cell, [(n, p, p), *groups[1:]], 16)
    with pytest.raises(ValueError, match="alternative"):
        b.kernel(cell, [(n - 1, p, q), *groups[1:]], 16)


def test_exact_coupled_draw_and_order() -> None:
    np = pytest.importorskip("numpy")

    class Cycle:
        @staticmethod
        def integers(den: int, size: tuple[int, ...], dtype: Any) -> Any:
            assert den == 4
            return np.broadcast_to(np.arange(den, dtype=dtype), size)

    u = F(1, 4)
    old, new = diag.draw([(4, (u, u, u, u))], 1, Cycle())
    assert old[0, 0].tolist() == [True, True, False, False]
    assert new[0, 0].tolist() == [False, True, True, False]


def test_report_honors_spending_and_same_null() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    evidence = json.loads((diag.HERE / "bounds_k10.json").read_bytes())
    upper = json.loads((diag.HERE / "bounds.json").read_bytes())
    for cell in diag.FOCUS:
        scenarios = evidence["cells"][cell.key]
        for name in diag.SCENARIOS:
            for test in scenarios[name]["methods"].values():
                assert sum(test["counts"]) == diag.DRAWS
                for pos, key in ((0, "block_interval"), (2, "pass_interval")):
                    assert test[key] == diag.interval(test["counts"][pos], diag.DRAWS)
        assert evidence["ten_round_comparison"][cell.key] == diag.same_witness(cell, scenarios)
        assert scenarios["witness"]["methods"]["K10"]["pass_interval"][0] > ll.TICKS / 40
        rows = upper["cells"][cell.key]["bounds"]
        assert all(0 <= x["adaptive_upper"] <= x["simple_upper"] for x in rows.values())
        values = [rows[label]["adaptive_upper"] for label in b.BUDGETS[cell.population]]
        assert values == sorted(values)
