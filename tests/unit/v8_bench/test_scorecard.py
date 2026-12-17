"""Paired v8 scorecard invariants, reproducibility and comparator oracles."""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from math import log, sqrt
from typing import Any

import pytest

from bench.centered_dev import SETS
from bench.centered_worlds import POWER, Result, independent, tango
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read
from bench.v8_calibration import OUT, calibrated
from bench.v8_comparators import METHODS, PROTOCOL, REPS, STAGES, jobs, pin
from bench.v8_compare import REGISTRATION, ROOT, bounds, identity, matched, score_reference, verdict
from bench.v8_stress import COUPLED, CURVE, SHAPES, expected_loss, make

HAS_NUMPY = pytest.mark.skipif(find_spec("numpy") is None, reason="isolated validator only")
VALIDATOR = pytest.mark.skipif(find_spec("agentstats") is None, reason="isolated validator only")


def test_inventory() -> None:
    assert [len(jobs(x)) for x in STAGES] == [32, 64, 8]
    assert sum(len(jobs(x)) * REPS for x in STAGES) == 10_400_000
    plan = read(PROTOCOL)
    assert sha256(dump(plan)).hexdigest() == REGISTRATION
    streams = {j.name: f"{j.stream:032x}" for stage in STAGES for j in jobs(stage)}
    assert len(set(streams.values())) == 104 and plan["seeds"] == streams
    with pytest.raises(ValueError):
        jobs("tune")


@VALIDATOR
def test_packages_and_source_hashes() -> None:
    assert pin() == REGISTRATION


@pytest.mark.usefixtures("archived_float_sums")
def test_published_receipts() -> None:
    locked = identity(ROOT / "v8_lock.json")
    data: dict[str, list[dict[str, Any]]] = {}
    for stage in STAGES:
        doc = read(ROOT / ("v8_" + stage + ".json"))
        assert doc["registration"] == REGISTRATION and doc["lock_sha256"] == locked
        assert doc["stage"] == stage
        data[stage] = doc["cells"]
        for c in data[stage]:
            checks = c["checks"]
            assert checks["v8"] == 100 and checks["v7"] >= 50
            assert checks["Tango"] == checks["Tango10"] == 50
            assert checks["K7"] == checks["K10"] == 5
    assert verdict(data, locked) == read(ROOT / "v8_confirm.json")["scorecard"]


@VALIDATOR
def test_published_boundary_intervals() -> None:
    for c in read(ROOT / "v8_boundary.json")["cells"]:
        for row in c["results"].values():
            for side in ("PASS", "BLOCK"):
                lo, hi = bounds(row[side], c["reps"])
                assert row[side + "_lower"] == pytest.approx(lo, abs=1e-12)
                assert row[side + "_upper"] == pytest.approx(hi, abs=1e-12)


def test_published_diagnostics() -> None:
    doc = read(ROOT / "v8_stress.json")
    assert doc["lock_sha256"] == identity(ROOT / "v8_lock.json")
    assert len(doc["cells"]) == 8
    hashes: set[str] = set()
    for c in doc["cells"]:
        assert set(c["complete"]) == set(SHAPES)
        assert set(c["missing"]) == {"mcar_1pct", "mcar_6pct", "selective"}
        for row in c["complete"].values():
            hashes.add(row["draw_sha256"])
            for method in ("v8", "v7", "sparse", "Tango", "K10"):
                r = row[method]
                assert sum(r[k] for k in ("PASS", "BLOCK", "INC")) == doc["reps"]
        for row in c["missing"].values():
            for method in ("v8", "v7"):
                assert sum(row[method]["counts"].values()) == doc["missing_reps"]
    assert len(hashes) == len(doc["cells"]) * len(SHAPES)


def fixture() -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {s: [] for s in STAGES}
    for stage in STAGES:
        for j in jobs(stage):
            rows: dict[str, dict[str, Any]] = {}
            for k in (*METHODS, "v8"):
                cost = 19 if k in ("v7", "v8") else 14 if k == "K7" else 20
                right = 85000 if k == "v8" else 84000
                if stage == "boundary":
                    right = 1200
                passed = right if POWER.get(j.shape, 1) == 1 else 0
                row = dict(
                    PASS=passed,
                    BLOCK=right - passed,
                    INC=REPS - right,
                    correct=right,
                    only_selected=0 if k == "v8" else 1000,
                    only_other=0,
                    mean_launches=cost,
                    maximum=cost,
                    above20=0,
                    p95=cost,
                    launch_histogram={str(cost): REPS},
                    mean_upper=cost + 38 * sqrt(log(96 / 0.025) / (2 * REPS)),
                )
                rows[k] = row
            result[stage].append(
                dict(
                    stage=stage,
                    cell=j.name,
                    shape=j.shape,
                    design=j.d.name,
                    reps=REPS,
                    draw_sha256=j.name,
                    lock_sha256="fixture",
                    results=rows,
                )
            )
    return result


def test_family_coverage_and_decisions() -> None:
    data = fixture()
    scores = verdict(data, "fixture")
    assert scores["preview_scorecard"] and scores["leadership"]
    assert scores["shapes"]["identical"]["K10"]["lower"] == pytest.approx(
        0.01 - sqrt(2 * log(360) / 800000)
    )
    assert scores["primary"]["v7"]["lower"] == pytest.approx(0.01 - sqrt(2 * log(360) / 3200000))
    assert scores["max_upper"] == pytest.approx(19.24410715598)
    for c in data["confirm"]:
        r = c["results"]["Tango"]
        r.update(
            PASS=85000 if POWER[c["shape"]] == 1 else 0,
            BLOCK=85000 if POWER[c["shape"]] == -1 else 0,
            INC=15000,
            correct=85000,
            only_selected=0,
        )
    scores = verdict(data, "fixture")
    assert scores["preview_scorecard"] and not scores["leadership"]
    # Mean 19.8 passes a naive mean-only check and fails the registered bound.
    r = data["transfer"][0]["results"]["v8"]
    r.update(
        launch_histogram={"19": 60000, "21": 40000},
        maximum=21,
        above20=40000,
        p95=21,
        mean_launches=19.8,
        mean_upper=19.8 + 38 * sqrt(log(96 / 0.025) / (2 * REPS)),
    )
    scores = verdict(data, "fixture")
    assert not scores["preview_scorecard"] and len(scores["cost_upper_failures"]) == 1


def test_missing_mismatched_or_reused_data_fails() -> None:
    data = fixture()
    with pytest.raises(ValueError):
        verdict(data, "different")
    r = data["boundary"][0]["results"]["K7"]
    r["p95"] = 17
    with pytest.raises(ValueError, match="p95"):
        verdict(data, "fixture")
    r["p95"] = 14
    data["confirm"][0]["draw_sha256"] = data["transfer"][0]["draw_sha256"]
    with pytest.raises(ValueError, match="duplicate"):
        verdict(data, "fixture")
    data["confirm"][0]["results"]["Tango"]["only_other"] += 1
    with pytest.raises(ValueError, match="paired"):
        verdict(data, "fixture")
    data["confirm"].pop()
    with pytest.raises(ValueError, match="incomplete"):
        verdict(data, "fixture")


@HAS_NUMPY
def test_counts_and_mismatched_launches() -> None:
    np = import_module("numpy")
    x = Result(np.array([1, 0, 1, -1]), np.array([3, 5, 41, 7]))
    y = Result(np.array([-1, 1, 1, 0]), np.array([20] * 4))
    data = matched(dict(selected=x, K10=y), 1)
    assert data["K10"]["only_selected"] == data["K10"]["only_other"] == 1
    assert data["v8"]["above20"] == 1
    x.launches[1] = 4
    with pytest.raises(ValueError, match="invalid ARCI cost"):
        matched(dict(selected=x, K10=y), 1)


@VALIDATOR
def test_exact_bounds() -> None:
    assert bounds(2698, 100_000)[0] == pytest.approx(0.0255991808038)
    assert bounds(0, 100_000)[0] == 0
    assert bounds(100_000, 100_000)[1] == 1


@HAS_NUMPY
@pytest.mark.parametrize("setting", SETS)
def test_each_score_schedule(setting: tuple[int, int]) -> None:
    n, m = setting
    d = Design("synthetic", n, m)
    np = import_module("numpy")
    rng = np.random.default_rng(513)
    multiplier = read(OUT)["design"][f"{n}:{m}"]["multiplier"]
    for noise in (1, 6):
        a, b = independent(d, noise, rng, 64)
        losses, gains = (a & ~b).sum(2), (b & ~a).sum(2)
        fixed = calibrated(d, losses, gains, multiplier)
        assert max(fixed.launches) <= 20
        for threshold, res in ((None, tango(d, losses, gains)), (multiplier, fixed)):
            for i in range(len(a)):
                expected = score_reference(d, a[i], b[i], threshold)
                assert expected == (res.verdict[i], res.launches[i])


@HAS_NUMPY
def test_shapes_and_coupling() -> None:
    np = import_module("numpy")
    d = Design("test", 100, 2)
    panel = np.zeros((32, 2, d.tasks), bool)
    panel[:, :, :80] = True
    assert len(CURVE) == 11
    for shape in SHAPES:
        a, b = make(d, panel, shape, np.random.default_rng(522), 50)
        assert a.shape == b.shape == (50, 20, 100)
        assert a.mean() - b.mean() == pytest.approx(expected_loss(d, panel, shape), abs=0.012)
        if shape == COUPLED[-1]:
            assert not (~a & b).any()
        if shape == CURVE[-1]:
            assert float(a.mean() - b.mean()) == pytest.approx(0.05, abs=0.005)
        if shape == "partial_swap":
            assert 2.5 < ((a & ~b).sum(2)).mean() < 3.5
        if shape == "flaky_only":
            assert (a[:, :, 50:] & b[:, :, 50:]).all()
    with pytest.raises(ValueError):
        make(d, panel, "unregistered", np.random.default_rng(522), 50)
