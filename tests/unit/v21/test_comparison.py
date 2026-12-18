"""Check the paired comparisons by counting wins, misses and exposure independently."""

from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from math import log, sqrt
from pathlib import Path

import pytest

from bench.v21 import policy
from bench.v21_compare import COLUMNS, aggregate, fingerprints
from bench.v21_worlds import SHAPES, grid

REPORT = Path(__file__).resolve().parents[3] / "bench" / "v21_results.json"


@pytest.mark.usefixtures("archived_float_sums")
def test_development_inventory_and_costs() -> None:
    study = json.loads(REPORT.read_bytes())
    assert study["eligible_for_ci"] is False
    assert study["columns"] == list(COLUMNS)
    assert study["versions"]["agentstats"] == "0.14.0"
    assert study["hashes"] == fingerprints()
    rows = study["rows"]
    initial = json.loads(REPORT.with_name("v21_initial.json").read_bytes())
    assert initial["policies"] == study["initial_policies"]
    assert Counter(r["stage"] for r in rows) == {
        "primary": 32,
        "transfer": 64,
        "challenge": 48,
        "synthetic": 360,
    }
    assert len({(r["source"], r["n"], r["m"], r["shape"]) for r in rows}) == 504
    assert sum(r["reps"] for r in rows) == 792000
    assert study["summary"] == aggregate(rows)
    for r, old in zip(rows, initial["rows"], strict=True):
        assert old["draws"] == r["draws"]
        for method, record in old["methods"].items():
            # The last two fields are paired wins/losses against the
            # selected candidate, so they change after refinement.
            key = "initial" if method == "v21" else method
            assert record[:8] == r["methods"][key][:8]
        n, m, s = r["n"], r["m"], r["shape"]
        assert n in (100, 200) and m in (2, 3)
        assert study["policies"][f"{n}:{m}"] == policy(n, m).digest
        if r["stage"] == "synthetic":
            assert (r["source"], s, r["target"]) in {(d.cell, k, y) for d, k, y in grid(n, m)}
        else:
            assert r["target"] == SHAPES[s]
        assert r["exact_checks"]["v21"] >= 8
        assert r["exact_checks"]["K10"] >= 1
        assert set(r["methods"]) == {
            "v21",
            "initial",
            "v8",
            "v7",
            "v7_20",
            "K10",
            "Tango",
            "Tango10",
        }
        for method, values in r["methods"].items():
            passed, blocked, inc, cost, p95, peak, above, right, won, lost = values
            assert passed + blocked + inc == r["reps"]
            assert min(passed, blocked, inc, above) >= 0 and above <= r["reps"]
            assert 2 <= cost <= peak <= 41 and 2 <= p95 <= peak
            if method == "K10":
                assert peak == cost == 20
            if method == "v21":
                assert peak <= 1 + 2 * policy(n, m).limit and peak % 2
            if r["target"] is None:
                assert right is won is lost is None
            else:
                assert right == (passed if r["target"] == 1 else blocked)
                assert r["methods"]["v21"][7] - right == won - lost
                assert won <= r["reps"] - right and lost <= right


def test_retrospective_cost_samples_are_separate() -> None:
    original = json.loads(REPORT.read_bytes())
    seen = {r["draws"] for r in original["rows"]}
    selected = {
        (f"{r['source']}-n{r['n']}-m{r['m']}", r["shape"]): r["methods"]["v21"][3]
        for r in original["rows"]
        if r["methods"]["v21"][3] >= 19.4
    }
    cost = json.loads(REPORT.with_name("v21_cost.json").read_bytes())
    followup = json.loads(REPORT.with_name("v21_followup.json").read_bytes())
    assert not cost["eligible_for_ci"] and not followup["eligible_for_ci"]
    assert cost["family"] == 504 and cost["alpha"] == 0.015
    assert cost["minimum"] == 19.4 and cost["reps"] == 30000
    assert cost["source_sha256"] == sha256(REPORT.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert (
        cost["code_sha256"]
        == sha256(REPORT.with_name("v21_cost.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    )
    assert len(selected) == len(cost["rows"]) == 11
    for row in cost["rows"]:
        assert row["draws"] not in seen and row["draws"] != followup["draws"]
        seen.add(row["draws"])
        assert selected.pop((row["design"], row["shape"])) == row["old_mean"]
        assert row["exact_checks"] >= 120
        assert sum(row["histogram"]) == 30000
        assert row["mean"] == sum(i * x for i, x in enumerate(row["histogram"])) / 30000
        assert row["upper"] == row["mean"] + 38 * sqrt(log(504 / 0.015) / 60000)
    assert followup["draws"] not in seen
    assert followup["reps"] == sum(followup["histogram"]) == 100000
    assert followup["initial_mean"] > 20
