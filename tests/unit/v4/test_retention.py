"""Frozen development roster and paired stream forecast audit."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from bench import ledger_bounds as audit
from bench.v4 import retention as r
from bench.v4.independent import encode

FROZEN = "74a24ee5e01b6f043ea0c2a855b66a3f247a14302df5afb4da59ee975544b169"


def archived() -> audit.Row:
    doc: audit.Row = json.loads(Path(r.__file__).with_name("retention-dev.json").read_bytes())
    return doc


def test_plan_and_distinct_occurrences() -> None:
    assert r.DOMAIN == "arci-v4-development/natural-retention/1"
    spec = r.plan()
    assert sha256(encode(spec)).hexdigest() == FROZEN
    assert spec["streams"] == 2000 and spec["width"] == 432
    assert spec["forecast"]["streams"] == 60000
    assert spec["power_alpha"] == 0.015 / 162
    keys = {r.seed(s, i) for s in ("stress", "low") for i in range(432)}
    assert len(keys) == 864
    for section in ("transport", "historical", "other"):
        with pytest.raises(ValueError):
            r.seed(section, 0)
    for i in (-1, 432, True):
        with pytest.raises(ValueError):
            r.seed("low", i)


def test_original_strict_gate_boundaries() -> None:
    np = pytest.importorskip("numpy")
    lower = np.array(
        [
            [-0.01, 0.01, 0.01],
            [-0.009, -0.01, 0.01],
            [0.01, 0, 0.01],
            [0.01, 0, 0.01],
            [0.01, 0.001, 0],
        ]
    )
    upper = np.array(
        [
            [0.01, 0.02, 0.02],
            [0.01, 0.009, 0.02],
            [0.02, 0.01, 0.02],
            [0.02, 0.009, 0.02],
            [0.02, 0.009, 0.02],
        ]
    )
    v = r.events("low", lower, upper)
    assert v["raw_superiority"].tolist() == [True, False, False, False, True]
    assert v["raw_parity"].tolist() == [False, False, False, True, False]
    assert v["all_power"].tolist() == [False, False, False, True, False]
    assert r.events("stress", lower, upper)["all_power"].tolist() == [
        False,
        False,
        False,
        False,
        True,
    ]


def test_full_bernstein_support() -> None:
    np = pytest.importorskip("numpy")
    # Even constant observed streams retain the full range term in the bound.
    totals = np.array([[0, -432 * 2000]], np.int64)
    squares = np.array([[0, 432**2 * 2000]], np.int64)
    lo, hi = r.limits(totals, squares, 2000)
    for i in range(2):
        delta = audit.penalty(int(totals[0, i]), int(squares[0, i]), 2000, 864, 0.015 / 162)
        assert lo[0, i] == pytest.approx(-i - delta / 432)
        assert hi[0, i] == pytest.approx(-i + delta / 432)
    assert lo[0, 0] < -0.01
    with pytest.raises(ValueError):
        r.limits(totals, np.zeros_like(squares), 2000)


def test_receipt_all_stream_moments_and_charges() -> None:
    doc = archived()
    assert doc["plan_sha256"] == sha256(encode(doc["plan"])).hexdigest() == FROZEN
    assert doc["stage"] == "development"
    for k in ("eligible_for_selection", "qualified", "live_authorized", "eligible_for_ci"):
        assert doc[k] is False
    assert set(doc["sections"]) == {"stress", "low"}
    for section, report in doc["sections"].items():
        result = report["cohort"]
        assert result["streams"] == len(report["stream_deltas"]) == 2000
        assert len(result["cells"]) == 432
        assert report["prefix"] <= 0 and report["maximum"] <= 41 and result["max_excess"] <= 60
        assert sum(result["routes"].values()) == 864000
        for i, row in enumerate(result["cells"]):
            assert row["index"] == i
            for name in ("candidate", "apex", "prior"):
                hist = row["hist"] if name == "candidate" else report["other_histograms"][name][i]
                assert len(hist) == 42 and sum(hist) == 2000 and not hist[1] and not any(hist[::2])
                assert sum(x * j for j, x in enumerate(hist)) == row["launches"][name]
        all_rows = result["groups"]["all"]
        assert all_rows["K10"]["launches"] == 20 * 864000
        assert all_rows["candidate"]["launches"] <= 20 * 864000
        assert all_rows["prior"]["launches"] <= all_rows["apex"]["launches"]
        for j, key in enumerate(r.COLUMNS[section]):
            baseline = {"retention": "apex", "vs_K10": "K10", "vs_prior": "prior"}[key]
            values = [entry[j] for entry in report["stream_deltas"]]
            sums, squares = sum(values), sum(x * x for x in values)
            assert sums == all_rows["candidate"]["correct"] - all_rows[baseline]["correct"]
            limits = result["limits"][key]
            assert limits["sum"] == sums and limits["squares"] == squares
            for n, saved in ((2000, limits), (60000, report["forecast"]["same_rates"][key])):
                k = n // 2000
                radius = audit.penalty(k * sums, k * squares, n, 864, 0.015 / 162) / 432
                assert saved["lower"] == pytest.approx(sums / 864000 - radius)
                if "upper" in saved:
                    assert saved["upper"] == pytest.approx(sums / 864000 + radius)
        checks = report["checks"]
        assert checks["retention"] == (result["limits"]["retention"]["lower"] > -0.01)
        if section == "stress":
            assert checks["lead"] == (result["limits"]["vs_K10"]["lower"] > 0)
        else:
            assert checks["raw_parity_or_lead"] == (result["classification"] != "unresolved")
            assert checks["lead_prior"] == (result["limits"]["vs_prior"]["lower"] > 0)
        predictive = report["forecast"]["predictive"]
        assert predictive.keys() == checks.keys()
        for item in predictive.values():
            assert item["predictive_pass"] == item["simulated_passes"] / r.SIMULATIONS
            assert 0 <= item["mc_lower"] <= item["predictive_pass"] <= item["mc_upper"] <= 1
        if section == "low":
            assert predictive["raw_parity_or_lead"]["simulated_passes"] == (
                predictive["raw_parity"]["simulated_passes"]
                + predictive["raw_superiority"]["simulated_passes"]
            )
    pooled = [item["forecast"]["predictive"]["all_power"] for item in doc["sections"].values()]
    audit.match(doc["joint_pooled_forecast"], r.historical.joint(pooled), "pooled forecast")


def test_rebuild_cohort_arithmetic() -> None:
    pytest.importorskip("scipy")
    grid = r.confirmation.roster()
    for name, section in archived()["sections"].items():
        r.confirmation.validate_cohort(name, grid[name], section["cohort"], 2000)
