from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from arci import change
from arci.cli import main
from arci.convert import neutral_jsonl
from arci.hashing import hash_bytes
from arci.importers import claude_plugin_eval, promptfoo
from tests.unit.change.test_promptfoo_format import campaign as promptfoo_campaign
from tests.unit.change.test_promptfoo_format import launches


def test_finished_pilot_accepts_error_verdict_text_in_task_id(tmp_path: Path) -> None:
    task = "exercise VERDICT: ERROR output"
    stub = """\
import json, os, sys

output, loss_task = sys.argv[1:]
candidate = os.environ["ARCI_CHANGE_ARM"] == "candidate"
number = int(os.environ["ARCI_CHANGE_ROUND"])
with open(output, "w", encoding="utf-8") as rows:
    for task in (loss_task, "tie one", "tie two"):
        outcome = "fail" if candidate and task == loss_task else "pass"
        print(json.dumps(dict(task_id=task, outcome=outcome, round=number)), file=rows)
"""
    command = shlex.join([sys.executable, "-c", stub, "{out}", task])
    root = tmp_path / "pilot"
    code = change.check_change(
        baseline=command,
        candidate=command,
        fmt="jsonl",
        margin="1/2",
        max_rounds=5,
        timeout_seconds=10,
        out_dir=str(root),
        plan_only=False,
    )
    assert code == 2
    assert f"  {task}: 5 losses" in (root / "verdict.txt").read_text().splitlines()
    assert (
        main(["plan", "change", "--pilot", str(root), "--margin", "1/2", "--max-rounds", "5"]) == 0
    )


def test_promptfoo_sigint_transcript_matches_stdout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    def interrupt_before_first_round(*args: object) -> None:
        signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(change, "run_rounds", interrupt_before_first_round)
    assert promptfoo_campaign(tmp_path) == 130
    assert launches(tmp_path) == ["0 baseline"]
    stdout = capsysbinary.readouterr().out
    marker = b"ERROR: the campaign was cancelled, so there is no verdict."
    assert marker in stdout.splitlines()
    assert b"\n\n" + marker not in stdout
    assert (tmp_path / "run/verdict.txt").read_bytes() == stdout


def test_plan_change_closed_stdout_pipe_exits_three() -> None:
    args = ["--tasks", "6", "--baseline-rate", "1", "--candidate-rate", "1"]
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    with os.fdopen(write_fd, "wb") as writer:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "arci",
                "plan",
                "change",
                *args,
                "--margin",
                "1/2",
                "--max-rounds",
                "2",
            ],
            stdout=writer,
            stderr=subprocess.PIPE,
            check=False,
        )
    assert result.returncode == 3, result.stderr


def test_neutral_jsonl_infers_reader_from_result() -> None:
    fixtures = Path(__file__).resolve().parents[1] / "integrations/real"
    for reader, fixture, expected in (
        (promptfoo.read, "promptfoo/e2e-discovery.json", "promptfoo/1"),
        (claude_plugin_eval.read, "claude_plugin_eval/v1-r1.json", "claude-plugin-eval/1"),
    ):
        raw = (fixtures / fixture).read_bytes()
        rows = neutral_jsonl(reader(raw), hash_bytes(raw)).splitlines()
        assert {json.loads(row)["reader"] for row in rows} == {expected}
