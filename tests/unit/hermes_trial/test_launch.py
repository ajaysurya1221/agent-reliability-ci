"""launch.py against a small stand-in for hermes-agent's worker."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from arci.suite_stats import default_max_errored_pairs
from bench.hermes_trial.fake_model import MARKS, TASKS, FakeModel
from bench.hermes_trial.launch import ARMS, LOST_SECONDS, MOST_ERRORS, run_task
from bench.hermes_trial.relay import Relay, Reply

ROOT = Path(__file__).resolve().parents[3]
WORKER = """
import json, os, sys, urllib.error, urllib.request
arm, model, task, rep, out = sys.argv[1:]
assert os.environ["SDD_INFERENCE_KEY"] != "secret" and "LLM_API_KEY" not in os.environ
assert "OTHER_SECRET" not in os.environ
assert os.path.isdir(os.environ[f"SDD_{arm.upper()}_TREE"])
score, error = {"right": 1.0, "half": 0.5}.get(task, 0.0), None
if task in ("asks", "no-use"):
    names = {"search_files": "MARK", "memory": ""}
    tools = [{"function": {"name": name, "description": names[name]}} for name in names]
    asked = {"model": model, "tools": tools, "messages": [{"role": "user", "content": "ASKED"}]}
    body = b"{}" if task == "asks" else json.dumps(asked).encode()
    request = urllib.request.Request(os.environ["SDD_INFERENCE_URL"] + "/chat/completions", body)
    try:
        urllib.request.urlopen(request)
    except urllib.error.HTTPError:
        pass
if task in ("no-use", "no-start"):
    print("ABORT: no model turn", file=sys.stderr)
    sys.exit(3)
if task == "crashes":
    sys.exit("something else")
json.dump({"score": score, "tool_calls": [arm], "error": error}, open(out, "w"))
"""


def work(folder: Path, *tasks: str) -> Path:
    for version in ("old", "new"):
        (folder / version / "evals" / "schema_dedupe").mkdir(parents=True)
    harness = folder / "new" / "evals" / "schema_dedupe"
    (harness / "run.py").write_text(f"TASKS = {list(tasks)!r}\n")
    worker = WORKER.replace('"MARK"', repr(MARKS["new"]))
    worker = worker.replace('"ASKED"', repr(TASKS["mem_targets"].asks))
    (harness / "worker.py").write_text(worker)
    return folder


def launch(
    folder: Path, *options: str, limit: int | None = None
) -> tuple[subprocess.CompletedProcess[str], Path]:
    out = folder / "out.csv"
    with FakeModel({"old": 1.0, "new": 1.0}, limit=limit).serve() as url:
        done = subprocess.run(
            [
                *(sys.executable, "-m", "bench.hermes_trial.launch"),
                *("--work", folder, "--version", "new", "--out", out, *options),
            ],
            env={
                "PATH": os.environ["PATH"],
                "NO_PROXY": "127.0.0.1",
                "LLM_URL": url,
                "LLM_MODEL": "wanted",
                "LLM_API_KEY": "secret",
                "OTHER_SECRET": "x",
            },
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    return done, out


def test_the_grades_and_what_the_launch_notes(tmp_path: Path) -> None:
    done, out = launch(work(tmp_path, "right", "half", "none"))
    assert done.returncode == 0, done.stderr
    with out.open(newline="") as stream:
        rows = {row["task_id"]: row["outcome"] for row in csv.DictReader(stream)}
    assert rows == {"right": "pass", "half": "fail", "none": "fail"}
    note, *records = map(json.loads, done.stdout.splitlines())
    assert (note["version"], note["model"], note["address"]) == ("new", "wanted", "127.0.0.1/v1")
    assert records[0]["tool_calls"] == [ARMS["new"]]
    assert "secret" not in done.stdout + done.stderr


def test_a_task_that_the_provider_failed_is_an_error(tmp_path: Path) -> None:
    # The fake model refuses this request with 400, so the agent never got an answer.
    done, out = launch(work(tmp_path, "asks", "right"))
    assert done.returncode == 0, done.stderr
    assert out.read_text().splitlines()[1:] == ["asks,error", "right,pass"]


def test_an_account_without_credit_ends_the_launch(tmp_path: Path) -> None:
    done, out = launch(work(tmp_path, "asks", "right"), limit=0)
    assert done.returncode != 0
    assert "no credit left" in done.stderr
    assert not out.exists()


def test_a_worker_without_a_grade_is_an_error_only_if_the_model_did_not_answer(
    tmp_path: Path,
) -> None:
    done, out = launch(work(tmp_path, "no-use", "no-start", "crashes"))
    assert out.read_text().splitlines()[1:] == ["no-use,fail", "no-start,error", "crashes,error"]
    assert done.stdout.count("no model turn") == 2


@pytest.mark.parametrize(("lost", "outcome"), [(1.0, "fail"), (LOST_SECONDS + 1.0, "error")])
def test_a_task_out_of_time_is_an_error_if_the_provider_took_the_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lost: float, outcome: str
) -> None:
    def too_slow(*_args: object, **_more: object) -> None:
        raise subprocess.TimeoutExpired("worker.py", 1)

    def no_send(_path: str, _body: bytes | None) -> tuple[Reply, str]:
        raise AssertionError

    relay = Relay(no_send)
    monkeypatch.setattr(relay, "lost", {"a": lost}.__getitem__)
    monkeypatch.setattr(subprocess, "run", too_slow)
    monkeypatch.setenv("LLM_MODEL", "wanted")
    record = run_task(work(tmp_path, "a"), "new", "a", "http://unused", relay)
    assert (record["outcome"], record["why"]) == (outcome, "timeout")
    assert relay.without_grade == (["a"] if outcome == "error" else [])


def test_a_refusal_that_is_about_to_be_corrected_stops_no_other_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_send(_path: str, _body: bytes | None) -> tuple[Reply, str]:
        raise AssertionError

    relay = Relay(no_send)
    monkeypatch.setenv("LLM_MODEL", "wanted")
    relay.failed = {str(number): "unknown setting" for number in range(MOST_ERRORS + 1)}
    folder = work(tmp_path, "right")
    assert run_task(folder, "new", "right", "http://unused", relay)["outcome"] == "pass"
    relay.without_grade = list(relay.failed)
    assert run_task(folder, "new", "right", "http://unused", relay)["why"] == "not started"


def test_a_version_that_gets_too_little_right_gives_no_result(tmp_path: Path) -> None:
    done, out = launch(work(tmp_path, "right", "none"), "--at-least", "2")
    assert "Only 1 of 2 tasks" in done.stderr
    assert not out.exists()


@pytest.mark.parametrize("existing", [True, False])
def test_only_one_task_and_no_old_file(tmp_path: Path, existing: bool) -> None:
    folder = work(tmp_path, "right", "none")
    if existing:
        (tmp_path / "out.csv").write_text("kept")
    done, out = launch(folder, "--only", "right")
    assert out.read_text() == ("kept" if existing else "task_id,outcome\nright,pass\n")
    assert ("exists" in done.stderr) is existing


def test_a_launch_stops_at_the_number_of_errors_that_arci_does_not_allow() -> None:
    assert default_max_errored_pairs(17, 20) == MOST_ERRORS
