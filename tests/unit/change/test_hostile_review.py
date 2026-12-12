"""Regression cases from the first review of the 3.5 campaign."""

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from arci.change_rule import ChangeDecision, markdown_label
from arci.cli import main
from tests.unit.blind.v35.cli_support import Campaign, invoke, status


@pytest.mark.parametrize("option", ["--markdown", "--json"])
def test_case_alias_cannot_overwrite_evidence(tmp_path: Path, option: str) -> None:
    c = Campaign(tmp_path, ["TT"])
    status(c.run("--max-launches", "1"), 2)
    alias = c.path.with_name(c.path.name.upper())
    if not alias.exists():
        pytest.skip("requires a case-insensitive filesystem")
    assert alias.samefile(c.path)
    outside = tmp_path / "report"
    evidence = alias / "discovery" / "baseline.exit"
    original = evidence.read_bytes()
    other = "--json" if option == "--markdown" else "--markdown"
    assert c.report(other, outside, option, evidence).returncode == 3
    assert not outside.exists()
    assert evidence.read_bytes() == original


def test_case_alias_of_campaign_root_refuses_both_outputs(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["TT"])
    status(c.run("--max-launches", "1"), 2)
    alias = c.path.with_name(c.path.name.upper())
    if not alias.exists():
        pytest.skip("requires a case-insensitive filesystem")
    outside = tmp_path / "report"
    status(c.report("--markdown", outside, "--json", alias), 3)
    assert not outside.exists()


@pytest.mark.parametrize(("fault", "expected"), [("SIGINT", 130), ("SIGTERM", 143), ("io", 3)])
def test_manifest_finalization_failure(tmp_path: Path, fault: str, expected: int) -> None:
    root = tmp_path / "campaign"
    driver = """
import signal, sys
from arci import change
from arci.cli import main

def interrupt(*args, **kwargs):
    if sys.argv[1] == 'io':
        raise OSError('manifest write failed')
    signal.raise_signal(getattr(signal, sys.argv[1]))
change.write_manifest = interrupt
sys.exit(main(['check-change', '--example', '--out-dir', sys.argv[2], '--max-launches', '1']))
"""
    result = subprocess.run(
        [sys.executable, "-c", driver, fault, str(root)], capture_output=True, timeout=30
    )
    assert result.returncode == expected
    assert b"Traceback" not in result.stderr
    transcript = (root / "verdict.txt").read_text()
    assert "VERDICT: INCONCLUSIVE (exit 2)" in transcript
    if fault == "io":
        assert "manifest write failed" in transcript and "VERDICT: ERROR (exit 3)" in transcript
    else:
        assert "the campaign was cancelled" in transcript
    assert invoke(tmp_path, "change-report", root).returncode == 3


def test_manifest_replace_failure_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from arci.change_manifest import write_manifest

    def fail(src: Path, dst: Path) -> None:
        assert src.parent == tmp_path and dst == tmp_path / "manifest.json"
        assert json.loads(src.read_bytes())["stop_reason"] == "budget"
        raise OSError("replace failed")

    monkeypatch.setattr("arci.change_manifest.os.replace", fail)
    transcript = tmp_path / "verdict.txt"
    transcript.write_text("VERDICT: INCONCLUSIVE (exit 2)\n")
    with pytest.raises(OSError, match="replace failed"):
        write_manifest(tmp_path, verdict_line=transcript.read_text().strip(), stop_reason="budget")
    assert list(tmp_path.iterdir()) == [transcript]


def test_round_feasibility_allows_seven_errors(tmp_path: Path) -> None:
    tasks = ["a", "b"]
    rule_path = tmp_path / "rule.yaml"
    rule_path.write_text(
        yaml.safe_dump(
            dict(
                schema_version="arci-change/2",
                suite_id="round-errors",
                tasks=tasks,
                fixed_before_runs=True,
                cluster="round",
                margin="999/1000",
                max_rounds=4,
                max_errored_pairs=7,
                floor=None,
                critical=[],
                critical_margin="0",
            )
        )
    )
    inputs: list[str] = []
    for arm in ("baseline", "candidate"):
        path = tmp_path / (arm + ".csv")
        rows = ["round,task_id,outcome"]
        for r in range(1, 5):
            for i, task in enumerate(tasks):
                outcome = "error" if arm == "baseline" else "pass"
                if r == 4 and i == 1 and arm == "baseline":
                    outcome = "fail"
                rows.append(f"{r},{task},{outcome}")
        path.write_text("\n".join(rows) + "\n")
        inputs.extend([f"--{arm}", str(path)])
    dest = tmp_path / "decision.json"
    assert main(["verdict", str(rule_path), *inputs, "--json", str(dest)]) == 0
    decision = ChangeDecision.model_validate_json(dest.read_bytes())
    assert decision.stopped_at_round == 4
    assert float(decision.history[-1].main_pass.wealth) == pytest.approx(84.1738)


def test_verified_statistical_error_report(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["EE"])
    status(c.run("--cluster", "none", "--margin", "1/2", "--max-rounds", "10"), 3)
    replay = tmp_path / "replay.json"
    status(c.replay(1, "--json", replay), 3)
    assert replay.read_bytes() == (c.path / "round-001/decision.json").read_bytes()
    data = tmp_path / "report.json"
    output = status(c.report("--json", data), 3)
    assert data.exists(), output
    report = json.loads(data.read_bytes())
    assert (report["verdict"], report["rounds"], report["stop_reason"]) == ("ERROR", 1, "error")
    assert "2 errored pairs" in report["explanation"]
    assert "2 errored pairs" in status(c.report(), 3)


def test_zero_round_replay_command(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["TT"])
    status(c.run("--max-launches", "1"), 2)
    md = status(c.report(), 2)
    cmd = re.search(r"`(arci change-report [^`]+)`", md)
    assert cmd and "arci verdict" not in md
    assert status(invoke(c.path, *shlex.split(cmd[1])[1:]), 2) == md


def test_markdown_escapes_critical_rows_and_reasons(tmp_path: Path) -> None:
    task = "**checkout**"
    c = Campaign(tmp_path, ["LW"], ids=[task, "control"])
    status(c.run("--critical", task, "--max-rounds", "50"), 1)
    path = tmp_path / "verdict.md"
    terminal = status(c.replay(13, "--markdown", path), 1)
    assert f"Critical task {task}" in terminal and f"Critical BLOCK {task}" in terminal
    md = path.read_text()
    assert task not in md
    # The reason, the critical row and, escaped the same way, the per-task warning of
    # record 0038: the task lost all 13 rounds.
    assert md.count("checkout") == 3
    assert f"  {markdown_label(task)}: 13 losses, 0 wins" in md.splitlines()
