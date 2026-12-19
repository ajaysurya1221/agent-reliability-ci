"""Contracts for the read-only research checks on committed observations."""

from __future__ import annotations

from fractions import Fraction as F
from math import comb
from typing import Any

import pytest

from research.audit.challenge import challenge, oracle, z_counterexample


@pytest.fixture(scope="module")
def facts() -> dict[str, Any]:
    return challenge()


def test_oracle_randomizes_at_the_crossing() -> None:
    # Under Q=1/2 the first atom uses 1/4, then take half of the next.
    assert oracle(2, F(1, 2), F(1, 4), F(1, 2)) == F(9, 16) + F(3, 16)
    for n in range(1, 9):
        for i in range(n):
            level = F(sum(comb(n, j) for j in range(i + 1)), 2**n)
            expected = F(sum(comb(n, j) * 2 ** (n - j) for j in range(i + 1)), 3**n)
            assert oracle(n, F(1, 2), F(1, 3), level) == expected
    with pytest.raises(ValueError):
        oracle(10, F(1, 2), F(1, 2), F(1, 40))


def test_limits_and_streams(facts: dict[str, Any]) -> None:
    limits = facts["limits"]
    assert limits["fixed_ppm"]["10"] == [396452, 396471]
    assert limits["stopping_upper_ppm"] == 530064
    assert len(limits["independent_q"]) == 16
    assert min(x["relative_gap"] for x in limits["independent_q"].values()) < 0.0001
    selection = facts["selection"]
    rows = selection["studies"]
    mix = rows["mixed"]
    assert (mix["streams_per_panel"], mix["scored"], mix["admissions"]) == (800, 345600, 345600)
    assert (mix["hybrid"], mix["K10"], mix["launches"]) == (149716, 146283, 6695038)
    assert selection["hoeffding_lower"] == pytest.approx(0.38993556)
    assert selection["hurdle"] > mix["hybrid"] / mix["scored"]
    assert rows["transfer"]["in_development"] and not rows["transport"]["in_development"]
    assert (rows["outside"]["scored"], rows["outside"]["admissions"]) == (6144, 60416)
    assert sum(s["launches"] for s in rows.values()) == 18712496
    assert all(s["maximum"] <= 41 and s["prefix"] <= 0 and s["window"] <= 60 for s in rows.values())


def test_dev_is_separate_from_selection(facts: dict[str, Any]) -> None:
    k = facts["k10"]
    assert k["dev_draws_per_split"] == 20000
    cells = k["mixed_14400_per_cell"]
    assert len(cells) == 24
    p = [v for v in cells.values() if v["side"] == "PASS"]
    b = [v for v in cells.values() if v["side"] == "BLOCK"]
    assert len(p) == 16 and len(b) == 8
    assert min(x["raw_minus_upper"] for x in p) > 0
    assert min(x["dev_raw_lower_minus_upper_ppm"] for x in p) == 1774
    assert sum(x["dev_raw_boundary_lower_ratio"] > 1 for x in p) == 15
    assert max(x["dev_raw_boundary_ratio"] for x in b) < 1
    assert k["dev_fitted_above_target_24"] == {"PASS": 11, "BLOCK": 12}


def test_exact_exceptions_and_simulated_z(facts: dict[str, Any]) -> None:
    assert z_counterexample() == F(11, 20) ** 5 > F(1, 40)
    data = facts["levers"]
    assert data["z_boundary_mean"] == pytest.approx(0.02739791666667)
    assert data["z_boundary_max"] == 0.035875
    group = data["groups"]["regression 1/20 R5"]
    assert group["lower_when_coupled"] == 1
    assert group["coupled"]["power"] > group["independent"]["power"]
    evidence = facts["counterexamples"]
    assert evidence["block"]["coupled"] < evidence["block"]["independent"]
    assert evidence["sure_loss_pairs"] == {"default": 20, "grid": 10}
