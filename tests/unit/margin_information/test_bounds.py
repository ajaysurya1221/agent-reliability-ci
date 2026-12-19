"""Independent decimal verification of the retrospective product-law diagnostic."""

from __future__ import annotations

import json
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as F
from pathlib import Path
from typing import Any

import pytest

from bench import margin_information as info


def receipt() -> dict[str, Any]:
    return json.loads(Path(info.__file__).with_suffix(".json").read_bytes())


def value(x: F) -> D:
    return D(x.numerator) / x.denominator


def binary(s: D, alpha: D) -> D:
    return s * (s / alpha).ln() + ((1 - s) * ((1 - s) / (1 - alpha)).ln() if s < 1 else 0)


def test_replay_without_git_history() -> None:
    document = receipt()
    data = document["profiles"]
    assert info.report(data) == document
    assert len(data) == 12 and len(document["rows"]) == 72
    assert document["ruled_out"] == 0 and document["eligible_for_ci"] is False
    assert sum(r["power_upper"] == "1.00000000" for r in document["rows"]) == 2
    assert max(D(r["launch_floor_at_k10_lower"]) for r in document["rows"]) == D("16.21002864")
    data["clinc/100"][0][0] += 1
    with pytest.raises(ValueError, match="task counts"):
        info.report(data)


def empirical(total: int, discordant: int, both: int, thin: F) -> info.Law:
    """Enumerate the two orientations and whether a new success is suppressed."""
    counts = [
        (1, 1, 2 * both),
        (0, 0, 2 * (total - both - discordant)),
        (1, 0, discordant),
        (0, 1, discordant),
    ]
    dist = {(a, b): F(0) for a, b, _ in counts}
    for a, b, count in counts:
        for mask, prob in ((True, thin), (False, 1 - thin)):
            dist[a, 0 if mask else b] += F(count, 2 * total) * prob
    return dist[1, 0], dist[0, 1], dist[1, 1], dist[0, 0]


def verify_witness(row: dict[str, Any], counts: list[list[int]]) -> tuple[D, D]:
    thin = F(row["thinning"])
    types = [(num, empirical(t, d, h, thin)) for num, t, d, h in counts]
    margin = F(row["m"], 100)
    b, tasks = info.witness(types, margin)
    assert b == F(row["beta"]) and (b < 0) == (row["direction"] == "PASS")
    assert sum(t.multiplicity for t in tasks) == row["n"]
    assert sum(k * (p[0] - p[1]) for k, p in types) == (
        row["n"] * margin * {"half_m": 2, "near_below": 3, "near_above": 5}[row["shape"]] / 4
    )
    assert sum(k * (q[0] - q[1]) for k, _, q, _ in tasks) == row["n"] * margin
    assert len({q[0] - q[1] for _, _, q, _ in tasks}) > 1
    primal = dual = D(0)
    for (num, expected), (k, p, q, a) in zip(types, tasks, strict=True):
        assert (k, p) == (num, expected)
        assert min(*p, *q) >= 0 and sum(p) == sum(q) == 1 and a > abs(b)
        assert p[2] * q[3] == p[3] * q[2]
        dual += k * value(1 - a - b * margin)
        for left, right, x in zip(p, q, (1, -1, 0, 0), strict=True):
            assert bool(left) == bool(right)
            if left:
                primal += k * value(left) * value(left / right).ln()
                dual += k * value(left) * value(a + b * x).ln()
    lo, hi = D(row["round_kl_lower"]), D(row["round_kl_upper"])
    assert 0 < lo <= dual <= primal <= hi
    assert hi - lo < D("1e-13")
    return lo, hi


def test_all_tasks_ceilings_and_simultaneous_comparisons() -> None:
    document = receipt()
    scores = {
        (r["source"], r["n"], r["m"], r["shape"]): r
        for r in info.scored()["rows"]
        if r["layout"] == "taskwise" and not r["swap_pairs"] and r["target"] is not None
    }
    assert len(scores) == 72
    with localcontext() as ctx:
        ctx.prec = 60
        for row in document["rows"]:
            n, source = row["n"], row["source"]
            raw = scores.pop((source, n, row["m"], row["shape"]))
            lo, hi = verify_witness(row, document["profiles"][f"{source}/{n}"])
            direction = "PASS" if raw["target"] == 1 else "BLOCK"
            alpha = D(1) / (40 if n == 100 else 72 if direction == "PASS" else 50)
            assert alpha == value(F(row["alpha"]))
            assert raw["methods"]["K10"][direction] == row["k10_hits"]
            assert raw["reps"] == row["reps"] == 50000
            observed = D(row["k10_hits"]) / row["reps"]
            for column, family in (("k10_lower", 72), ("k10_lower_all_power", 896)):
                radius = (D(20 * family).ln() / (2 * row["reps"])).sqrt()
                assert 0 <= observed - radius - D(row[column]) < D("1e-8")
            lower, s = D(row["k10_lower"]), D(row["power_upper"])
            assert row["k10_estimate_within_optimal_kl_ceiling"]
            assert alpha < lower < observed < s <= 1
            assert binary(observed, alpha) <= D("9.5") * lo
            if s < 1:
                assert binary(s, alpha) > D("9.5") * hi
            assert binary(s - D("1e-8"), alpha) <= D("9.5") * hi
            cost = 1 + 2 * binary(lower, alpha) / hi
            assert 0 <= cost - D(row["launch_floor_at_k10_lower"]) < D("1e-8")
    assert not scores


def test_zero_mass_and_scope_guards() -> None:
    point = (F(0), F(1))
    assert info.divergence(point, point) == 0
    assert info.divergence(point, (F(1, 2), F(1, 2))) >= F(69, 100)
    with pytest.raises(ValueError, match="infinite"):
        info.divergence(point, point[::-1])
    with pytest.raises(ValueError, match="outside diagnostic scope"):
        info.cell({"study": "stress", "layout": "whole_round"}, [])
    with pytest.raises(ValueError, match="outside diagnostic scope"):
        info.cell({"study": "stress", "layout": "taskwise", "swap_pairs": 4}, [])
    with pytest.raises(ValueError, match="invalid Monte Carlo"):
        info.k10_lower(11, 10, 72)
    assert info.k10_lower(0, 50000, 72) == 0
