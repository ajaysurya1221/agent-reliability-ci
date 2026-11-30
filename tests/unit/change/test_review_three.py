"""Regression cases from the third review of the 3.5 campaign."""

import json
import shlex
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from arci.change_manifest import stage_evidence
from arci.change_report import build_report
from arci.cli import main
from tests.unit.blind.v35.cli_support import PYTHON, Campaign, status
from tests.unit.change.test_review_two import reseal


@pytest.mark.parametrize(
    "fault", ["different-task", "missing-task", "missing-snapshot", "wrong-round"]
)
def test_discovery_registration(tmp_path: Path, fault: str) -> None:
    c = Campaign(tmp_path, ["WWWW"])
    status(c.run("--provenance", "--margin", "1/2"), 0)
    raw = c.path / "discovery/baseline.jsonl"
    snapshot = raw.with_suffix(".snapshot.jsonl")
    data = raw.read_bytes()
    if fault == "missing-snapshot":
        raw.unlink()
        snapshot.unlink()
    else:
        if fault == "different-task":
            data = data.replace(b"case-000", b"other-id")
        elif fault == "missing-task":
            data = b"".join(data.splitlines(keepends=True)[1:])
        else:
            data = data.replace(b'"round": 0', b'"round": 1')
        raw.write_bytes(data)
        snapshot.write_bytes(data)
    reseal(c.path)
    artifact = tmp_path / "evidence"
    stage_evidence(c.path, artifact, include_launch_output=False)
    assert main(["change-report", str(artifact)]) == 3


def test_optional_numeric_round_directory(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["WWWW"])
    status(c.run("--provenance", "--margin", "1/2"), 0)
    extra = c.path / "round-099"
    extra.mkdir()
    (extra / "marker").write_text("optional log")
    reseal(c.path)
    artifact = tmp_path / "evidence"
    stage_evidence(c.path, artifact, include_launch_output=False)
    assert build_report(c.path) == build_report(artifact)
    assert build_report(c.path).rounds == 2
    # An evidence file at the same location still makes the history invalid.
    (extra / "baseline.exit").write_text("0\n")
    reseal(c.path)
    assert main(["change-report", str(c.path)]) == 3


@pytest.mark.parametrize("v2", [False, True], ids=["released-v1", "v2"])
def test_omitted_pair_cap(tmp_path: Path, v2: bool) -> None:
    tasks = [f"t{i}" for i in range(20)]
    rule: dict[str, object] = dict(
        schema_version="arci-outcomes/1",
        suite_id="cap",
        fixed_before_runs=True,
        tasks=tasks,
        margin="1/100",
    )
    if v2:
        rule.update(
            schema_version="arci-change/2",
            cluster="none",
            floor=None,
            critical=[],
            critical_margin="0",
        )
    path = tmp_path / "rule.yaml"
    path.write_text(json.dumps(rule))
    ties = tmp_path / "ties.csv"
    ties.write_text(
        "round,task_id,outcome\n" + "".join(f"{r},{t},pass\n" for r in range(1, 44) for t in tasks)
    )
    out = tmp_path / "decision.json"
    args = [
        "verdict",
        str(path),
        "--baseline",
        str(ties),
        "--candidate",
        str(ties),
        "--json",
        str(out),
    ]
    assert main(args) == (0 if v2 else 3)
    if v2:
        decision = json.loads(out.read_bytes())
        assert decision["rule"]["max_rounds"] == decision["stopped_at_round"] == 43
        assert decision["rule"]["max_errored_pairs"] == 9
    path.write_text(json.dumps(rule | {"max_rounds": 43}))
    assert main(args) == 0


@pytest.mark.parametrize(("failed_launch", "timeout"), [(1, False), (2, False), (2, True)])
def test_cleanup_failure_with_priced_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failed_launch: int, timeout: bool
) -> None:
    confirmations = 0

    def confirm(pgid: int) -> None:
        nonlocal confirmations
        confirmations += 1
        if confirmations == failed_launch:
            raise ValueError("could not confirm launch process group stopped")

    monkeypatch.setattr("arci.change._confirm_group_stopped", confirm)
    suite = Path(__file__).resolve().parents[1] / "blind/v35/cost_suite.py"
    if timeout:
        driver = tmp_path / "timed_suite.py"
        driver.write_text(
            "import os, runpy, sys, time\n"
            "runpy.run_path(sys.argv.pop(1), run_name='__main__')\n"
            "if os.environ['ARCI_CHANGE_ROUND'] == '1': time.sleep(30)\n"
        )
        command = [str(PYTHON), "-S", str(driver), str(suite), "{out}", "top"]
    else:
        command = [str(PYTHON), "-S", str(suite), "{out}", "top"]
    cmd = shlex.join(command)
    root = tmp_path / "campaign"
    assert (
        main(
            [
                "check-change",
                "--baseline",
                cmd,
                "--candidate",
                cmd,
                "--format",
                "claude-plugin-eval",
                "--max-cost-usd",
                "20",
                "--timeout-seconds",
                "2",
                "--out-dir",
                str(root),
            ]
        )
        == 3
    )
    artifact = tmp_path / "evidence"
    stage_evidence(root, artifact, include_launch_output=False)
    for folder in (root, artifact):
        report = build_report(folder)
        assert report.verdict == "ERROR" and "cleanup failed" in report.explanation
        assert report.budget and report.budget.launches == failed_launch
        assert report.budget.cost_usd is None
    transcript = root / "verdict.txt"
    transcript.write_text(
        transcript.read_text().replace('"cost_usd": null', f'"cost_usd": "{2 * failed_launch - 1}"')
    )
    reseal(root)
    with pytest.raises(ValueError, match="inconsistent actual spend"):
        build_report(root)


def test_sigint_at_final_unmask(tmp_path: Path) -> None:
    script = """
import signal, sys
from arci.cli import main
original = signal.pthread_sigmask
def unmask(how, mask):
    if how == signal.SIG_SETMASK and signal.getsignal(signal.SIGINT) == signal.default_int_handler:
        signal.raise_signal(signal.SIGINT)
    return original(how, mask)
signal.pthread_sigmask = unmask
sys.exit(main(['check-change', '--example', '--max-launches', '1', '--out-dir', sys.argv[1]]))
"""
    root = tmp_path / "campaign"
    proc = subprocess.run(
        [sys.executable, "-c", script, str(root)], capture_output=True, timeout=30
    )
    assert build_report(root).verdict == "INCONCLUSIVE"
    # The caller's handler owns SIGINT once restored. A signal queued between
    # sigpending() and unmasking can surface there even after the manifest is sealed.
    if b"Traceback" in proc.stderr:
        assert b"pthread_sigmask" in proc.stderr and proc.stderr.rstrip().endswith(
            b"KeyboardInterrupt"
        )
        assert proc.returncode in (-signal.SIGINT, 128 + signal.SIGINT)
    else:
        assert proc.returncode == 128 + signal.SIGINT
