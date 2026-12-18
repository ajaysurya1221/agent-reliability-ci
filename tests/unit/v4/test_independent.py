"""Small synthetic checks and archive consistency, with no evaluation draws."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from bench.frontier import competitor, study
from bench.sparse_arrays import Design
from bench.v4 import draw, independent


def test_unscored_row_still_funds_the_next_deadline() -> None:
    np = pytest.importorskip("numpy")
    cells = [
        dict(family="loss_curve", n=200, m=2, population="B", quarters=3, target=1),
        dict(family="loss_curve", n=100, m=2, population="D", quarters=5, target=-1),
        dict(family="missing", n=100, m=2, population="D"),
    ]
    tape = np.zeros((1, 3, 13), np.uint8)
    tape[0, :, 0] = [1, 0, 255]
    # Unscored row 2 earns 17 credits at cost 3. Row 0 clears exactly at
    # deadline 18 for 37 launches. Row 1 gets the cold deadline of 9.
    tape[0, 2, 1:] = 7
    tape[0, 0, 1:] = np.arange(9, 21) * 5 + 1
    tape[0, 0, 18 - 8] = 92
    tape[0, 1, 1:] = 45
    groups = {
        "all": [1, 40],
        "q3": [0, 20],
        "q5": [1, 20],
        "B200m2q3": [0, 20],
        "D100m2q5": [1, 20],
    }
    audit = dict(all_launches=60, groups=groups)
    result = independent.summarize(cells, tape, np.array([[2, 0, 1]]), audit)
    assert (result["n"], result["launches"], result["window"]) == (3, 59, 17)
    assert result["groups"]["all"] == dict(
        n=2, correct=2, launches=56, wrong=0, errors=0, paired_K10=[1, 1]
    )
    reversed_order = independent.summarize(cells, tape, np.array([[0, 1, 2]]), audit)
    assert reversed_order["groups"]["all"]["correct"] == 1
    assert result["order_sha256"] != reversed_order["order_sha256"]
    groups["D100m2q5"] = [0, 20]
    with pytest.raises(ArithmeticError, match="raw K10"):
        independent.summarize(cells, tape, np.array([[2, 0, 1]]), audit)


def test_synthetic_batch_keeps_the_same_rows_across_deadlines() -> None:
    np = pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    spec = study.roster("mixed")[0][0]
    d = Design("oof-" + spec["population"], spec["n"], spec["m"])
    seed = study.seed("v4-independent-unit", spec["key"])
    tape, digest = independent.batch((spec, seed, 2))
    old, new, masks = draw.sample(spec, d, np.random.default_rng(seed), 2)
    assert masks is None
    expected = sha256(independent.encode([spec["key"], seed, 2, False]))
    for a in (old, new):
        expected.update(np.packbits(a).tobytes())
    assert expected.digest() == digest
    for i in range(2):
        rows = draw.pairs(old, new, masks, i)
        assert tape[i, 1:].tolist() == [
            competitor.reference(d.tasks, d.points, cap, rows) for cap in range(9, 21)
        ]


def test_reject_changed_input(tmp_path: Path) -> None:
    file = tmp_path / "input"
    file.write_bytes(b"abc\r\n")
    signature = sha256(b"abc\n").hexdigest()
    assert independent.pinned(file, signature) == b"abc\n"
    file.write_bytes(b"ABC\r\n")
    with pytest.raises(ValueError, match="changed development input"):
        independent.pinned(file, signature)


def test_archive_all_raw_counts_and_ledger_invariants() -> None:
    raw = Path(independent.__file__).with_name("independent-dev.json").read_bytes()
    data = json.loads(raw)
    assert data["stage"] == "development" and data["index"] == 78002
    assert data["qualified"] is data["live_authorized"] is False
    assert data["sources"] == independent.PINS
    assert data["sections"].keys() == independent.RECEIPTS.keys()
    campaigns = 0
    for section, report in data["sections"].items():
        saved = independent.source(section)
        assert report["input_sha256"] == independent.RECEIPTS[section]
        assert report["roster_sha256"] == independent.ROSTERS[section]
        assert report["streams"] == saved["streams"]
        assert report["banks"] == saved["banks"] == len(report["panels"])
        for src, found in zip(saved["panels"], report["panels"], strict=True):
            campaigns += found["n"]
            assert found["K10"] == src["baselines"]["K10"]
            assert found["K10"]["all_launches"] == found["n"] * 20 >= found["launches"]
            assert found["window"] <= 60 and found["prefix"] <= 0 and found["maximum"] <= 41
            assert found["groups"].keys() == found["K10"]["groups"].keys()
            for key, group in found["groups"].items():
                hits, cost = found["K10"]["groups"][key]
                assert cost == 20 * group["n"]
                assert group["correct"] - hits == group["paired_K10"][0]
                assert group["correct"] + group["wrong"] + group["errors"] <= group["n"]
    assert campaigns == 954624
