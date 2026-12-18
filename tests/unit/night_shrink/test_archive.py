"""Check the development receipts without importing validation dependencies."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import pytest

from bench.night_shrink import VERSION, policy
from bench.night_shrink_bench import DOMAIN, inputs
from bench.v21_compare import COLUMNS, aggregate
from bench.v21_worlds import SHAPES, grid

ROOT = Path(__file__).resolve().parents[3] / "bench"


def test_winners_are_from_stress_aware_calibration() -> None:
    initial = (ROOT / "night_shrink_calibration.json").read_bytes().replace(b"\r\n", b"\n")
    joint = json.loads((ROOT / "night_shrink_joint.json").read_bytes())
    assert not joint["eligible_for_ci"] and joint["domain"] != DOMAIN
    assert joint["source"] == sha256(initial).hexdigest()
    assert 18 < joint["cost"] <= 19.25
    assert len(joint["results"]) == 4
    guard = json.loads((ROOT / "night_shrink_guard.json").read_bytes())
    assert not guard["eligible_for_ci"] and guard["domain"] == joint["domain"]
    assert (
        guard["source"]
        == sha256(
            (ROOT / "night_shrink_joint.json").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
    )
    for group, earlier, final in zip(
        joint["results"], json.loads(initial)["results"], guard["results"], strict=True
    ):
        assert len(group) == 2
        assert all(row["metrics"]["peak"] <= joint["cost"] for row in group)
        assert all(row["source"] in [x["config"] for x in earlier] for row in group)
        best = max(group, key=lambda row: row["score"])
        p = policy(best["n"], best["m"])
        assert len(final) == 1 and final[0]["source"] == best["config"]
        assert final[0]["score"] >= best["score"]
        assert final[0]["metrics"]["peak"] <= joint["cost"]
        assert asdict(p.config) == final[0]["config"]


@pytest.mark.usefixtures("archived_float_sums")
def test_comparison_is_paired_and_disjoint_from_reference() -> None:
    receipt = json.loads((ROOT / "night_shrink_results.json").read_bytes())
    old = json.loads((ROOT / "v21_results.json").read_bytes())
    assert not receipt["eligible_for_ci"] and receipt["domain"] == DOMAIN
    assert receipt["versions"]["agentstats"] == "0.14.0"
    assert receipt["hashes"] == inputs() and receipt["version"] == VERSION
    assert receipt["columns"] == list(COLUMNS)
    rows = receipt["rows"]
    assert receipt["summary"] == aggregate(rows)
    assert Counter(r["stage"] for r in rows) == {
        "primary": 32,
        "transfer": 64,
        "challenge": 48,
        "synthetic": 360,
    }
    assert len({(r["source"], r["n"], r["m"], r["shape"]) for r in rows}) == 504
    assert not ({r["draws"] for r in rows} & {r["draws"] for r in old["rows"]})
    for r in rows:
        n, m, size = r["n"], r["m"], r["reps"]
        assert receipt["policies"][f"{n}:{m}"] == policy(n, m).digest
        if r["stage"] == "synthetic":
            assert (r["source"], r["shape"], r["target"]) in {
                (d.cell, k, y) for d, k, y in grid(n, m)
            }
        else:
            assert SHAPES[r["shape"]] == r["target"]
        assert set(r["methods"]) == {"v21", "shrink", "K10"}
        for name, row in r["methods"].items():
            assert r["exact_checks"][name] >= (1 if name == "K10" else 8)
            passed, blocked, held, mean, p95, peak, over, right, win, loss = row
            assert min(passed, blocked, held) >= 0 and passed + blocked + held == size
            if name == "K10":
                assert p95 == peak == mean == 20 and over == 0
            else:
                assert 2 < mean <= peak <= 41 and p95 % 2 and peak % 2
            if r["target"] is None:
                assert right is win is loss is None
            else:
                assert right == (passed if r["target"] == 1 else blocked)
                assert r["methods"]["shrink"][7] - right == win - loss
                assert 0 <= win <= size - right and 0 <= loss <= right
