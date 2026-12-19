"""Disjoint development seeds, inclusive PASS, strict BLOCK, and installed K10 checks."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bench import apex_review_resim as bridge
from bench import low_k10, low_limits
from bench.frontier import bounds_k10
from bench.sparse_arrays import Design
from bench.v4 import k10

RECEIPT = Path(k10.__file__).with_name("k10-dev.json")


def test_complete_receipt_and_distinct_development_streams() -> None:
    raw = RECEIPT.read_text(encoding="ascii")
    expected = "d73a7b59e9c5d46a866a1c19e78c0635ccfbff033194ae6eca94c40cdd98acac"
    assert sha256(raw.encode("ascii")).hexdigest() == expected
    data = json.loads(raw)
    assert not data["qualified"] and not data["live_authorized"]
    assert data["sources"] == k10.PINS and data["package"] == k10.PACKAGE
    assert data["domain"] == k10.DOMAIN != bounds_k10.DOMAIN
    assert data["draws_per_split"] == k10.DRAWS
    assert data["launches"] == 20
    assert set(data["cells"]) == {cell.key for cell in low_limits.CELLS}
    seeds: set[str] = set()
    tapes: set[str] = set()
    for cell in low_limits.CELLS:
        row = data["cells"][cell.key]
        assert row["correct"] == ("PASS" if cell.quarters < 4 else "BLOCK")
        assert row["target_denominators"][row["correct"]] == cell.level.denominator
        for split in k10.SPLITS:
            sample = row[split]
            assert sample["seed"] == k10.seed(cell, split)
            seeds.add(sample["seed"])
            tapes.add(sample["tape_sha256"])
            for name in k10.ORDER:
                item = sample[name]
                if split == "calibration":
                    assert item["count"] * row["target_denominators"][name] <= k10.DRAWS
                    assert 1 <= item["critical_milli"] <= 6000
                    continue
                gap = item["matched"] - item["raw"]
                assert gap == item["matched_only"] - item["raw_only"]
                low, high = item["matched_minus_raw_interval"]
                assert low <= gap * 1_000_000 / k10.DRAWS <= high
                for method in ("raw", "matched"):
                    low, high = item[method + "_interval"]
                    assert 0 <= low <= item[method] * 1_000_000 / k10.DRAWS <= high <= 1_000_000
    assert len(seeds) == len(tapes) == 72
    with pytest.raises(ValueError, match="split"):
        k10.seed(low_limits.CELLS[0], "evaluation")


def test_strict_ties_and_journal_intervals() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    values = np.array([2.0, 2.0] + [0.0] * 38)
    assert low_k10.fit_critical(values, 40, block=True) == 2000
    assert low_k10.fit_critical(values, 40, block=False) == 2001
    assert k10.interval(0, 10)[0] == 0 and k10.interval(10, 10)[1] == 1_000_000
    with pytest.raises(ValueError):
        k10.interval(1, 0)


def test_package_parity_on_special_and_constant_paths() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    k10.check_sources()
    d = Design("D", 100, 2)
    old = np.zeros((4, 10, 100), dtype=bool)
    old[0] = True
    old[1:, :, :44] = True
    new = old.copy()
    new[1, :, 42:44] = False
    new[2, 0, :40] = False
    new[3, :, 24:44] = False
    parts = k10.parts(d, old, new)
    assert parts.special[0] and parts.constant.all()
    z = bridge.constants()[0]
    levels = {"K10": (z, z), "matched": (2.25, 1.8)}
    results = k10.score(d, old, new, parts, levels["matched"])
    for key, pair in levels.items():
        for i in range(len(old)):
            assert results[key][i] == bridge.at_levels(old[i], new[i], d.margin, pair).verdict


def test_small_deterministic_split_replay() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    cell = low_limits.Cell("B", 200, 2, 5)
    first = k10.evaluate(cell, draws=400)
    assert first == k10.evaluate(cell, draws=400)
    assert first["target_denominators"] == {"PASS": 72, "BLOCK": 50}
    assert first["correct"] == "BLOCK"
