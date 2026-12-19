"""Selection integrity and separation of uncertainty from observed cost."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from bench.night_eval import digest
from bench.night_select import grade, validate
from bench.night_summary import overview, pack


def main_rows() -> list[dict[str, Any]]:
    return [
        dict(
            metrics=dict(
                K10=dict(accuracy=0.8), candidate=dict(accuracy=0.86, mean=19.5, maximum=41)
            ),
            stage=stage,
            shape=shape,
            layout="independent" if stage == "synthetic" else "whole_round_bootstrap",
        )
        for stage, shape in [
            ("primary", "identical"),
            ("transfer", "identical"),
            ("challenge", "swap50"),
            ("synthetic", "loss0"),
        ]
    ]


def test_priority_and_cap() -> None:
    rows = main_rows()
    extra = [dict(metrics=dict(candidate=dict(mean=19.5, maximum=41, supported_overrun=False)))]
    baseline = grade("candidate", rows, extra)
    assert baseline["weighted_gain"] == pytest.approx(0.06)
    for r in rows:
        r["metrics"]["candidate"]["accuracy"] = 1.0
    extra[0]["metrics"]["candidate"].update(mean=21.7, supported_overrun=True)
    assert grade("candidate", rows, extra)["rank"] > baseline["rank"]
    extra[0]["metrics"]["candidate"].update(mean=19.7, supported_overrun=False)
    assert grade("candidate", rows, extra)["rank"] < baseline["rank"]
    rows[0]["metrics"]["candidate"]["mean"] = 20.01
    assert grade("candidate", rows, extra)["rank"] > baseline["rank"]
    rows[0]["metrics"]["candidate"]["maximum"] = 42
    with pytest.raises(ValueError, match="maximum"):
        grade("candidate", rows, extra)


def test_stress_error_threshold_and_upper_bound(tmp_path: Path) -> None:
    metrics = dict(
        mean=19.9,
        maximum=41,
        upper=20.1,
        budget_clear=False,
        supported_overrun=False,
        wrong_upper=dict(PASS=0.014, BLOCK=0.017),
    )
    protocol = dict(candidates=["night_best"], cells=[dict(layout="taskwise")])
    row = dict(
        metrics=dict(night_best=metrics),
        stage="primary",
        layout="taskwise",
        n=200,
        m=2,
        shape="swap_plus_m",
        source="test",
        target=None,
        reps=1000,
    )
    doc: dict[str, Any] = dict(
        protocol=protocol, registration=digest(protocol), rows=[row], eligible_for_ci=False
    )
    doc["report_sha256"] = digest(doc)
    result = overview(doc)
    assert result["over_mean"] == result["supported_overruns"] == 0
    assert result["over_upper"] == result["error_bound_misses"] == 1
    path = tmp_path / "file.gz"
    pack(path, doc)
    assert json.loads(gzip.decompress(path.read_bytes())) == doc
    with pytest.raises(FileExistsError):
        pack(path, doc)
    doc["rows"][0]["reps"] += 1
    with pytest.raises(ValueError, match="unmodified"):
        validate(doc)
