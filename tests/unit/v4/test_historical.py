"""Development-only freeze, ledger, paired assurance and accounting checks."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from bench import ledger_bounds as audit
from bench.v4 import historical as h
from bench.v4.independent import encode

FROZEN = "54d864d7489fc42d5dd84b6add0596bcc717998a002afbbd6dbd326f44b42ffd"


def test_fixed_design() -> None:
    spec = h.plan()
    assert h.key() == FROZEN
    assert spec["domain"] == "arci-v4-development/historical-precision/1"
    assert spec["streams"] == 60000 and spec["positions"] == 144
    assert spec["controls"]["rule"] == "bellman-5"
    assert spec["forecast"]["streams"] == 300000
    assert spec["power_alpha"] == 0.015 / 162 and spec["cost_alpha"] == 0.015 / 1084


def test_independent_charges_do_not_clip_natural_apex() -> None:
    np = pytest.importorskip("numpy")
    tape = np.zeros((1, 3, 28), dtype=np.uint8)
    tape[0, :, 0] = 41
    tape[0, :, 1] = [2, 0, 2]
    tape[0, :, 2] = [0, 1, 2]
    tape[0, :, 4:16] = 6
    tape[0, 2, 16:] = 7
    tape[0, 0, 16:] = 5 * np.arange(9, 21) + 1
    tape[0, 0, 16 + 9] = 92
    tape[0, 1, 16:] = 6
    # Local 3 launches, local 37, then prior clipped at 19. Every natural
    # Apex run is 41 and K10 has no effect on inference or credit.
    records, ledger = h.project(tape, np.array([[2, 0, 1]]))
    assert records[0].tolist() == [[37, 2, 0, 41, 2], [19, 1, 1, 41, 0], [3, 2, 2, 41, 2]]
    assert ledger == dict(
        routes=dict(prior=1, local=2, direct=0), prefix=0, window=17, maximum=37, launches=59
    )
    tape[0, 0, 2] = 255
    with pytest.raises(ArithmeticError):
        h.project(tape, np.array([[2, 0, 1]]))


def test_scaled_guard_is_the_original_rule() -> None:
    np = pytest.importorskip("numpy")
    rows = np.array(
        [[0, 300000, 0], [22000, 258000, 20000], [300000, 0, 0], [1, 1, 299998]], dtype=np.int64
    )
    limits = h.projected_lower(rows, True)
    for row, x in zip(rows.tolist(), limits, strict=True):
        losses, _, wins = row
        assert x == pytest.approx(h.d.guard(wins, losses, h.FUTURE)["lower"])
    endpoint = np.array([[500, 2000, 275000, 20500, 2000]], dtype=np.int64)
    total = -2 * 500 - 2000 + 20500 + 2 * 2000
    squares = 4 * 500 + 2000 + 20500 + 4 * 2000
    lower = h.projected_lower(endpoint, False)[0]
    assert lower == pytest.approx(
        (total / h.FUTURE - audit.penalty(total, squares, h.FUTURE, 4, h.d.POWER)) / 2
    )
    with pytest.raises(ValueError):
        h.projected_lower(endpoint, True)
    with pytest.raises(ValueError):
        h.projected_lower(rows - 1, True)


def test_unknown_dependence() -> None:
    bounds = h.joint(
        [
            dict(predictive_pass=0.98, mc_lower=0.96, mc_upper=0.99),
            dict(predictive_pass=0.94, mc_lower=0.93, mc_upper=0.95),
        ]
    )
    assert bounds["union_floor"] == pytest.approx(0.92)
    assert bounds["marginal_ceiling"] == 0.94
    assert bounds["mc_union_floor"] == pytest.approx(0.89)
    assert bounds["mc_marginal_ceiling"] == 0.95


def receipt() -> audit.Row:
    raw = Path(h.__file__).with_name("historical-dev.json").read_bytes()
    result: audit.Row = json.loads(raw)
    return result


def test_complete_historical_archive() -> None:
    result = receipt()
    assert sha256(encode(result["plan"])).hexdigest() == result["plan_sha256"] == FROZEN
    assert result["stage"] == "development"
    for k in ("eligible_for_ci", "eligible_for_selection", "qualified", "live_authorized"):
        assert result[k] is False
    blocks = result["blocks"]
    assert [b["start"] for b in blocks] == list(range(0, h.STREAMS, h.BLOCK))
    for field in ("draws_sha256", "order_sha256", "records_sha256", "tape_sha256"):
        assert len({b[field] for b in blocks}) == len(blocks)
    for b in blocks:
        ledger = b["ledger"]
        assert ledger["maximum"] <= 41 and ledger["prefix"] <= 0 and ledger["window"] <= 60
        assert sum(ledger["routes"].values()) == h.BLOCK * h.WIDTH
    assert sum(b["ledger"]["launches"] for b in blocks) == result["totals"]["candidate"]["launches"]
    rows = result["cells"]
    grid = h.d.cells(h.SECTION)
    names = ("candidate", "K10", "natural_apex")
    for i, (row, c) in enumerate(zip(rows, grid, strict=True)):
        assert row["index"] == i and row["design"] == c
        for name in names:
            hist = row[name]["hist"]
            assert len(hist) == 42 and sum(hist) == sum(row[name]["counts"]) == h.STREAMS
            assert sum(j * v for j, v in enumerate(hist)) == row[name]["launches"]
            if name == "K10":
                assert hist[20] == h.STREAMS
            else:
                assert not any(hist[::2]) and not hist[1]
        for field, left, right in (
            ("vs_K10", "candidate", "K10"),
            ("vs_natural", "candidate", "natural_apex"),
            ("natural_vs_K10", "natural_apex", "K10"),
        ):
            pair = row[field]
            table = pair["verdict_pairs"]
            assert list(map(sum, table)) == row[left]["counts"]
            assert list(map(sum, zip(*table, strict=True))) == row[right]["counts"]
            target = c["target"] + 1
            assert pair["wins"] == row[left]["counts"][target] - table[target][target]
            assert pair["losses"] == row[right]["counts"][target] - table[target][target]
            assert pair["wins"] + pair["losses"] + pair["ties"] == h.STREAMS
        p = row["vs_K10"]
        audit.match(row["guard"], h.d.guard(p["wins"], p["losses"], h.STREAMS), "guard")
        assert row["forecast"]["same_rates_lower"] == pytest.approx(
            h.d.guard(5 * p["wins"], 5 * p["losses"], h.FUTURE)["lower"]
        )
    for name in names:
        assert result["totals"][name]["correct"] == sum(
            r[name]["counts"][1 + r["design"]["target"]] for r in rows
        )
        assert result["totals"][name]["launches"] == sum(r[name]["launches"] for r in rows)
    assert set(result["endpoints"]) == set(audit.ENDPOINTS)
    for key, ep in result["endpoints"].items():
        hits = [
            r["guard"]
            for r in rows
            if r["design"]["stage"] + "/endpoint/" + r["design"]["shape"] == key
        ]
        width = ep["per_stream"]
        hist = ep["difference_hist"]
        assert width == len(hits) and len(hist) == 2 * width + 1 and sum(hist) == h.STREAMS
        assert sum(t["wins"] - t["losses"] for t in hits) == ep["sum"]
        assert sum((j - width) * v for j, v in enumerate(hist)) == ep["sum"]
        assert sum((j - width) ** 2 * v for j, v in enumerate(hist)) == ep["squares"]
        radius = audit.penalty(ep["sum"], ep["squares"], h.STREAMS, 2 * width, h.d.POWER)
        assert ep["lower"] == pytest.approx((ep["sum"] / h.STREAMS - radius) / width)
    items = [r["forecast"] for r in rows] + [e["forecast"] for e in result["endpoints"].values()]
    audit.match(result["projection"]["power"], h.joint(items), "aggregate assurance")


def test_archived_cost_and_predictive_model() -> None:
    pytest.importorskip("scipy")
    doc = receipt()
    for row in doc["cells"]:
        hist = row["candidate"]["hist"]
        assert row["cost_upper"] == pytest.approx(audit.cost_upper(hist, h.STREAMS))
        assert row["same_rates_cost_upper"] == pytest.approx(
            audit.cost_upper([x * 5 for x in hist], h.FUTURE)
        )
    row = doc["cells"][24]
    p = row["vs_K10"]
    audit.match(row["forecast"], h.forecast([p["losses"], p["ties"], p["wins"]], 24), "forecast")
