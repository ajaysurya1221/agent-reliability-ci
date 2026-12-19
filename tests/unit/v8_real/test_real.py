"""Check historical alignment and v8 chronology without fetching any Git object."""

from __future__ import annotations

from hashlib import sha256

import pytest

from bench.tuned.archive import dump, read
from bench.tuned.competitor import COMPARATOR
from bench.tuned.worlds import Round
from bench.tuned_history import History
from bench.v8_real import LOCK, RECEIPT, ROOT, TOOLS, historical_receipt, replay


def test_nested_results_match_both_historical_comparators_and_lock() -> None:
    data = read(ROOT / "v8_real_results.json")
    archived = historical_receipt()
    lock = read(LOCK)
    assert data["diagnostic_only"] and data["comparator"] == COMPARATOR
    assert data["historical_receipt_sha256"] == RECEIPT
    assert data["lock_sha256"] == sha256(dump(lock)).hexdigest()
    assert data["source_commit"] == archived["source"]["commit"]
    for key in ("baseline_manifest_sha256", "change_manifest_sha256"):
        assert data[key] == archived["source"][key]
    assert len(data["cells"]) == 8
    for name in TOOLS:
        cells = [row for row in data["cells"] if row["change"] == name]
        assert len(cells) == 4
        for n in (100, 200):
            assert len({row["prefix_sha256"] for row in cells if row["tasks"] == n}) == 1
        for row, old in zip(cells, archived["changes"][name]["replays"], strict=True):
            for key in ("tasks", "margin_points", "first_10", "first_20", "K10"):
                assert row[key] == old[key]
            assert row["v7"] == old["centered"] and row["K10"]["launches"] == 20
            policy = lock["policies"][f"{row['tasks']}:{row['margin_points']}"]
            latest = row["v8"]
            assert latest["stake"] == "centered/2:" + policy["digest"]
            assert 1 <= latest["rounds"] <= policy["limit"]
            assert latest["launches"] == 1 + 2 * latest["rounds"]


def test_first_crossing_missing_candidates_and_trailing_rows() -> None:
    tasks = [f"t{i:03d}" for i in range(100)]
    loss = Round("1" * 100, "0" * 100)
    gain = Round("0" * 100, "1" * 100)
    error = Round("1" * 100, "?" * 100)
    digest = read(LOCK)["policies"]["100:2"]["digest"]
    for first, expected in ((loss, "BLOCK"), (gain, "PASS"), (error, "ERROR")):
        source = History(tasks, [first, *([gain] * 19), error])
        answer = replay(source, 2, digest)
        assert answer["verdict"] == expected and answer["launches"] == 3
    with pytest.raises(ValueError, match="lock"):
        replay(History(tasks, [loss] * 20), 2, "unregistered")
    with pytest.raises(ValueError, match="unsupported"):
        replay(History(tasks, [gain] * 19), 2, digest)
    with pytest.raises(ValueError, match="task count"):
        replay(History(tasks, [gain] * 19 + [Round("0" * 100, "1" * 99)]), 2, digest)
    with pytest.raises(ValueError, match="paired history"):
        replay(History(tasks, [gain] * 19 + [Round("?" * 100, "0" * 100)]), 2, digest)
