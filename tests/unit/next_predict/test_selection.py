"""Connect the development selection results to the recorded policies."""

from __future__ import annotations

import json
from pathlib import Path

from bench import next_predict as method


def test_selection_coverage_and_linkage() -> None:
    root = Path(__file__).resolve().parents[3] / "bench"
    report = json.loads((root / "next_predict_development.json").read_bytes())
    assert not report["eligible_for_ci"] and report["version"] == method.VERSION
    assert report["training"]["domain"] != report["selection"]["domain"]
    designs = report["designs"]
    assert set(designs) == {"100:2", "100:3", "200:2", "200:3"}
    assert sum(d["training_cells"] for d in designs.values()) == 508 + 384
    assert sum(d["selection_cells"] for d in designs.values()) == 508 + 576
    for k, d in designs.items():
        n, m = map(int, k.split(":"))
        assert method.policy(n, m).digest == d["policy"]
        assert len(d["adjustment"]) == 6
    for measure in ("half", "three", "primary", "challenge", "unchanged", "transfer"):
        weighted = measure in ("unchanged", "transfer")
        size = {k: (5 if k.startswith("100") else 3) if weighted else 1 for k in designs}
        value = sum(d["selection_metrics"][measure] * size[k] for k, d in designs.items()) / sum(
            size.values()
        )
        assert 0 <= value <= 1 and abs(value - report["summary"][measure]) < 1e-12
    for label in ("peak", "stress_peak"):
        assert (
            max(d["selection_metrics"][label] for d in designs.values()) == report["summary"][label]
        )
