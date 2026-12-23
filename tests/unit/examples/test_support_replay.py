"""Reproduce the viewer's synthetic support exercise with the released CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arci.cli import main

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "compare" / "fixture" / "support"


def test_support_scores_and_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    front = (ROOT / "README.md").read_text("utf-8")
    link = "https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/compare/fixture/support"
    (row,) = [line for line in front.splitlines() if f"]({link})" in line]
    for arm in ("baseline.jsonl", "candidate.jsonl"):
        lines = (DATA / arm).read_text("utf-8").splitlines()
        score = sum(json.loads(line)["outcome"] == "pass" for line in lines)
        assert f"both versions passed {score} of {len(lines)} attempts" in row
    # Replay the LF bytes served by Compare even on a CRLF checkout.
    for name in ("rule.yaml", "baseline.jsonl", "candidate.jsonl"):
        (tmp_path / name).write_text((DATA / name).read_text("utf-8"), "utf-8", newline="\n")
    monkeypatch.chdir(tmp_path)
    args = [
        "verdict",
        "rule.yaml",
        "--baseline",
        "baseline.jsonl",
        "--candidate",
        "candidate.jsonl",
        "--json",
        "replay.json",
    ]
    assert main(args) == 0
    replay = (tmp_path / "replay.json").read_text("utf-8")
    assert replay == (DATA / "decision.json").read_text("utf-8")
    assert json.loads(replay)["rule"]["fixed_before_runs"] is False
    assert "This descriptive PASS does not establish" in front
