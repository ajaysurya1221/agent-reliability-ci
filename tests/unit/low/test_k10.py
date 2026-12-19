"""Exercise the calibration receipt and the actual installed comparator on fixtures."""

from __future__ import annotations

import json
from hashlib import sha256
from itertools import product
from typing import Any

import pytest

from bench import apex_review_resim as bridge
from bench import low_k10 as k10
from bench import night_k10
from bench.low_stats import DIAGNOSTICS
from bench.sparse_arrays import Design
from bench.v21_compare import gate


def test_calibration_receipt() -> None:
    doc = json.loads(k10.PATH.read_bytes())
    assert (
        sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        == k10.PIN
    )
    assert doc["domain"] == "low-disagreement/1/calibration"
    assert doc["draws_per_cell"] == 200_000
    assert doc["order"] == ["BLOCK", "INCONCLUSIVE", "PASS"]
    assert k10.NAMES == DIAGNOSTICS
    cells = doc["cells"]
    assert len(cells) == len({c["boundary_sha256"] for c in cells.values()}) == 8
    for pop, n, m in product("BD", (100, 200), (2, 3)):
        key = f"{pop}/{n}/{m}"
        row = cells[key]
        seed = json.dumps([doc["domain"], key, "boundary"], separators=(",", ":"))
        assert row["seed"] == sha256(seed.encode()).hexdigest()
        other = cells[f"{'D' if pop == 'B' else 'B'}/{n}/{m}"]
        critical = row["critical_milli"]
        counts = row["counts"]
        assert all(sum(x) == 200_000 and min(x) >= 0 for x in counts.values())
        for name, label, direction, denominator in (
            ("pass_025", "uniform", 2, 40),
            ("pass_contract", "contract", 2, 40 if n == 100 else 72),
            ("block_contract", "both", 0, 40 if n == 100 else 50),
        ):
            assert critical["shared"][name] == max(
                critical["law"][name], other["critical_milli"]["law"][name]
            )
            assert counts["previous_" + name][direction] * denominator > 200_000
            for scope in ("law", "shared"):
                assert counts[label + "_" + scope][direction] * denominator <= 200_000
        for scope in ("law", "shared"):
            assert (
                counts["uniform_" + scope][0] == counts["contract_" + scope][0] == counts["K10"][0]
            )
            assert counts["both_" + scope][2] == counts["contract_" + scope][2]
    with pytest.raises(FileExistsError):
        k10.main(["--calibrate"])


def test_inclusive_pass_strict_block() -> None:
    np: Any = pytest.importorskip("numpy")
    values = np.array([2.0, 2.0] + [0] * 38)
    assert k10.fit_critical(values, 40, block=False) == 2001
    assert k10.fit_critical(values, 40, block=True) == 2000
    with pytest.raises(ValueError, match="non-numeric"):
        k10.fit_critical(np.array([np.nan]), 40, block=False)


def test_domain_and_shapes() -> None:
    assert not k10.score_all(dict(family="concentrated_boundary", population="B"), None, None)
    assert not k10.score(dict(family="loss_curve", population="A"), None, None, None)
    spec = dict(family="loss_curve", population="B", n=100, m=2)
    with pytest.raises(ValueError, match="unsupported"):
        k10.score_all(dict(spec, n=50), None, None)
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    a = np.zeros((2, 10, 100), dtype=bool)
    for invalid in (a[:, :9], a.astype(float), np.ma.asarray(a), a[:0]):
        with pytest.raises(ValueError, match="arm"):
            k10.score_all(spec, invalid, invalid)


@pytest.mark.parametrize(("pop", "n", "m"), [("B", 200, 2), ("D", 100, 3)])
def test_installed_single_look(pop: str, n: int, m: int) -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    d = Design(pop, n, m)
    spec = dict(family="loss_curve", population=pop, n=n, m=m)
    old = np.zeros((8, 20, n), dtype=bool)
    old[:, :, : 4 * n // 5] = True
    new = old.copy()
    new[1, 0, : n // 2] = False  # Welch pretest
    old[2] = new[2] = True  # rare branch
    new[3, :, : n * m // 100] = False  # exact margin
    # A constant arm with 44 passing cases trips the floating pretest.
    old[7, :, 44:] = False
    new[7, :, 44 - n * m // 100 :] = False
    for i, loss in enumerate((28, 29, 54) if n == 200 else (21, 22, 42), 4):
        col = np.arange(loss)
        new[i, col % 10, col] = False
    raw = night_k10.score(d, old, new, gate()).verdict
    assert raw[7] == 1
    assert np.array_equal(k10.raw_only(d, old, new), raw)
    actual = k10.score(spec, old, new, raw)
    assert tuple(actual) == DIAGNOSTICS
    assert any((leg != raw).any() for leg in actual.values())
    new[:, 10:] = ~new[:, 10:]
    after = k10.score_all(spec, old, new)
    assert np.array_equal(after["K10"], raw)
    with pytest.raises(ArithmeticError, match="comparator mismatch"):
        k10.score(spec, old, new, raw + 1)
    cell = json.loads(k10.PATH.read_bytes())["cells"][f"{pop}/{n}/{m}"]
    normal = bridge.constants()[0]
    for scope in ("law", "shared"):
        z = cell["critical_milli"][scope]
        for label, pair in (
            ("uniform", (z["pass_025"] / 1000, normal)),
            ("contract", (z["pass_contract"] / 1000, normal)),
            ("both", (z["pass_contract"] / 1000, z["block_contract"] / 1000)),
        ):
            expected = [
                bridge.at_levels(a[:10], b[:10], d.margin, pair).verdict
                for a, b in zip(old, new, strict=True)
            ]
            name = label + "_" + scope
            assert np.array_equal(after[name], expected)
            assert np.array_equal(actual[name], expected)
