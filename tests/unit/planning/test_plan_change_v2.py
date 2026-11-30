"""Seeded scenario projections for the actual combined rule in record 0025."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from arci.cli import main
from arci.stats import wilson


def invoke(*args: str) -> int:
    return main(["plan", "change", *args])


def test_joint_law_and_intervals_reproduce(capsys: pytest.CaptureFixture[str]) -> None:
    args = [
        "--tasks",
        "2",
        "--baseline-rate",
        "1/2",
        "--candidate-rate",
        "1/2",
        "--agreement",
        "1",
        "--cluster",
        "round",
        "--floor",
        "1/2",
        "--simulations",
        "250",
        "--seed",
        "17",
        "--max-rounds",
        "79,84",
        "--target-verdict",
        "PASS",
        "--format",
        "json",
    ]
    assert invoke(*args) == 0
    output = capsys.readouterr().out
    assert invoke(*args) == 0 and capsys.readouterr().out == output
    plan = json.loads(output)
    assert plan["schema"] == "arci.plan.change.v2" and "independent" in plan["assumptions"]
    assert plan["rule"]["seed"] == 17 and plan["rule"]["block_threshold"] == 80
    for row in plan["scenarios"][0]["rows"]:
        from fractions import Fraction

        assert row["status"] == "estimated"
        assert row["floors"]["never_differs_pass_round"] == 79
        assert sum(Fraction(row[key]) for key in ("PASS", "BLOCK", "INCONCLUSIVE")) == 1
        for key in ("PASS", "BLOCK", "INCONCLUSIVE"):
            count = 250 * Fraction(row[key])
            assert count.denominator == 1
            assert row["wilson_95"][key] == pytest.approx(wilson(int(count), 250))
    assert plan["scenarios"][0]["target"]["status"] == "not met"


@pytest.mark.parametrize("target,status", [("1/2", "met"), ("1", "undetermined")])
def test_target_status_and_stops(
    target: str, status: str, capsys: pytest.CaptureFixture[str]
) -> None:
    args = [
        "--tasks",
        "20",
        "--baseline-rate",
        "0",
        "--candidate-rate",
        "1",
        "--floor",
        "1/2",
        "--simulations",
        "40",
        "--max-rounds",
        "4",
        "--target-verdict",
        "PASS",
        "--target-probability",
        target,
    ]
    assert invoke(*args, "--format", "json") == 0
    plan = json.loads(capsys.readouterr().out)
    scenario = plan["scenarios"][0]
    assert scenario["target"]["status"] == status
    assert scenario["rows"][0]["PASS"] == "1"
    assert scenario["rows"][0]["expected_launches"] == "3"
    assert invoke(*args) == 0
    md = capsys.readouterr().out
    assert "95% Wilson interval" in md and "estimated [" in md and "seed 25" in md


def test_round_cap_and_work_limit(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--tasks", "20", "--baseline-rate", "1", "--candidate-rate", "1", "--cluster", "round"]
    assert invoke(*args, "--simulations", "3", "--format", "json") == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["rule"]["caps"] == [79]
    row = plan["scenarios"][0]["rows"][0]
    assert row["PASS"] == "1" and row["expected_launches"] == "159"
    assert invoke(*args, "--simulations", "200000") == 3
    assert "200000000 simulated pairs" in capsys.readouterr().err


def test_refusals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert invoke("--critical", "unknown") == 3
    assert (
        "critical tasks are not projected: full-gate verdict probabilities "
        "would be wrong without them" in capsys.readouterr().err
    )
    raw: dict[str, Any] = {
        "schema_version": "arci-change/2",
        "suite_id": "pilot",
        "tasks": ["t"],
        "cluster": "none",
        "floor": None,
        "critical": [],
        "critical_margin": "0",
        "fixed_before_runs": True,
    }
    (tmp_path / "rule.yaml").write_text(yaml.safe_dump(raw))
    assert invoke("--pilot", str(tmp_path)) == 3
    assert "pilot projection is not available for rule v2" in capsys.readouterr().err
    assert invoke("--pilot", str(tmp_path), "--floor", "0.3") == 3
