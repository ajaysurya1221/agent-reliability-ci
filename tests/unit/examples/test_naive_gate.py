from __future__ import annotations

import runpy
from pathlib import Path

import pytest

from arci.cli import main

SCRIPT = Path(__file__).resolve().parents[3] / "examples" / "naive_gate" / "simulate.py"


def test_threshold_gate_ships_what_arci_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["main"](tmp_path) == 0
    assert "ships in 906 of 1000 simulated runs" in capsys.readouterr().out
    rule = tmp_path / "rule.yaml"
    baseline, candidate = str(tmp_path / "baseline.csv"), str(tmp_path / "candidate.csv")
    assert (
        main(["verdict-rule", "--tasks", baseline, "--max-rounds", "12", "--out", str(rule)]) == 0
    )
    capsys.readouterr()
    assert main(["verdict", str(rule), "--baseline", baseline, "--candidate", candidate]) == 1
    out = capsys.readouterr().out
    assert "VERDICT: BLOCK (exit 1)" in out
    # README: BLOCK at round 4 of 12, and task-00 lost in all four rounds.
    assert "| 4 | 200 |" in out and out.split("| 4 | 200 |")[1].splitlines()[0].endswith("BLOCK |")
    assert "| task-00 | 4 | 4 | 0 | 4 | 0 | 0 | 0 |" in out
