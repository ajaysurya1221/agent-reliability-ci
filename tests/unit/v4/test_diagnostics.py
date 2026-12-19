"""Coverage, paired arithmetic and scalar parity on disjoint development test draws."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arci.launch_ledger import limit
from bench import ledger_bounds, low_replay
from bench.frontier import study
from bench.sparse_arrays import Design
from bench.v4 import diagnostics as d
from bench.v4 import draw, scalar


def test_original_denominators_and_scope() -> None:
    assert d.POWER == 0.015 / 162
    assert d.DIRECTION == 0.015 / 712
    for n, denominators in ((100, [40, 40]), (200, [72, 50])):
        boundary = dict(n=n, target=None)
        counts = [0, 1000, 0, 0]
        tails = d.tails("boundary", boundary, counts, 1000)
        assert [x["code"] for x in tails] == [2, 0]
        assert [x["denominator"] for x in tails] == denominators
        assert all(x["upper"] == pytest.approx(1 - d.DIRECTION**0.001) for x in tails)
        for target, code in ((1, 0), (-1, 2)):
            law = dict(n=n, target=target, layout="taskwise")
            assert [x["code"] for x in d.tails("stress", law, counts, 1000)] == [code]
            law["layout"] = "mixture50"
            assert d.tails("stress", law, counts, 1000) == []
    assert d.guard(0, 0, 10000)["noninferior"]
    assert not d.guard(0, 0, 1000)["noninferior"]
    assert d.guard(37, 91, 10000)["delta"] == pytest.approx(-0.0054)


def test_cold_and_enabled_banks_match_separate_scalar_passes() -> None:
    np = pytest.importorskip("numpy")
    spec = d.cells("boundary")[0]
    design = Design("oof-" + spec["population"], spec["n"], spec["m"])
    seed = study.seed("arci-v4-diagnostics-unit/1")
    data, _ = d.batch(("boundary", spec, seed, 16))
    old, new, masks = draw.sample(spec, design, np.random.default_rng(seed), 16)
    order = np.random.default_rng(seed + 1).permutation(16).reshape(1, 16)
    tape = data[None, :, :]
    packed, route = d.paths(tape, order)
    assert sum(route.values()) == 16
    assert route["direct"] > 0 and route["local"] >= 2
    stream = scalar.Stream(d.VARIANT, d.GATE)
    for active, forced in ((packed, False), (tape[:, :, 4:16], True)):
        paid, code, cut = low_replay.project(active, order)
        assert not cut.any()
        credit = 0
        for pos in order[0]:
            rows = draw.pairs(old, new, masks, int(pos))
            if forced:
                out = scalar.run(design, rows, (limit(credit) - 1) // 2, "direct", d.VARIANT)
                credit = out.settle(credit)
            else:
                out = stream.step(design, rows)
            assert out == (paid[0, pos], code[0, pos])
    tape[0, 0, 3] = 2
    with pytest.raises(ValueError, match="routing"):
        d.paths(tape, order)


def test_rehearsal_archive() -> None:
    raw = Path(d.__file__).with_name("diagnostics-dev.json").read_bytes()
    doc = json.loads(raw)
    assert doc["domain"] == d.DOMAIN and doc["stage"] == "development"
    assert doc["variant"] == "bellman-5" and doc["gate"] == 5
    for name in ("qualified", "live_authorized", "eligible_for_selection", "eligible_for_ci"):
        assert doc[name] is False
    assert doc["power_alpha"] == d.POWER and doc["direction_alpha"] == d.DIRECTION
    assert doc["sources"] == d.PINS
    assert d.overview(doc["sections"]) == doc["summary"]
    assert sum(v["n"] for v in doc["summary"]["directions"].values()) == 712
    for section, n in d.SIZES.items():
        saved = doc["sections"][section]
        grid = d.cells(section)
        assert saved["streams"] == n
        assert sum(saved["routes"].values()) == len(grid) * n
        assert saved["roster_sha256"] == d.ROSTERS[section]
        for key in ("routed", "enabled") if section == "boundary" else ("routed",):
            report = saved[key]
            assert report["campaigns"] == n * len(grid)
            assert report["prefix"] <= 0 and report["window"] <= 60 and report["maximum"] <= 41
            assert report["launches"] == sum(row["launches"] for row in report["cells"])
            for i, (cell, row) in enumerate(zip(grid, report["cells"], strict=True)):
                assert row["index"] == i and sum(row["counts"]) == n
                for tail in row["directions"]:
                    assert tail["n"] == n and tail["events"] == row["counts"][tail["code"]]
                    assert tail["within"] == (tail["upper"] <= 1 / tail["denominator"])
                if section == "historical":
                    pair = row["guard"]
                    code = cell["target"] + 1
                    assert pair["wins"] - pair["losses"] == row["counts"][code] - row["K10"][code]
                    ledger_bounds.match(
                        pair, d.guard(pair["wins"], pair["losses"], n), "paired limit"
                    )
    endpoints = doc["sections"]["historical"]["routed"]["endpoints"]
    assert set(endpoints) == set(ledger_bounds.ENDPOINTS)
    for item in endpoints.values():
        width = item["per_stream"]
        n = d.SIZES["historical"]
        penalty = ledger_bounds.penalty(item["sum"], item["squares"], n, 2 * width, d.POWER)
        assert item["lower"] == pytest.approx((item["sum"] / n - penalty) / width)
        assert item["superior"] == (item["lower"] > 0)


def test_every_archived_direction() -> None:
    pytest.importorskip("scipy")
    doc = json.loads(Path(d.__file__).with_name("diagnostics-dev.json").read_bytes())
    for section, n in d.SIZES.items():
        saved = doc["sections"][section]
        for key in ("routed", "enabled") if section == "boundary" else ("routed",):
            for cell, row in zip(d.cells(section), saved[key]["cells"], strict=True):
                ledger_bounds.match(
                    row["directions"], d.tails(section, cell, row["counts"], n), "tail"
                )
