"""python -m arci.inspect_launch: one inspect eval command per check-change launch."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from arci import inspect_launch
from arci.cli import main as arci
from arci.outcome_schema import OutcomeDecision

# A stand-in for the inspect program. Like `inspect eval --log-format json --log-dir DIR`, it
# writes one JSON log named <time>_<task>_<id>.json into DIR. `-T name=value` picks the arm
# (`arm=new`, or a `prompt=` path with "new" in it) and a failure mode; the task file argument
# is never opened.
FAKE_INSPECT = r"""
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
here = Path(__file__).parent
with (here / "calls.jsonl").open("a", encoding="utf-8") as calls:
    print(json.dumps({"args": args, "token": os.environ.get("FAKE_PROVIDER_TOKEN")}), file=calls)
options = dict(a.split("=", 1) for a, flag in zip(args[1:], args) if flag == "-T")
arm = "new" if options.get("arm") == "new" or "new" in options.get("prompt", "") else "old"
mode = options.get("mode", "ok")
if args[0] != "eval" or args[args.index("--log-format") + 1] != "json":
    sys.exit("fake inspect: expected eval --log-format json")
folder = Path(args[args.index("--log-dir") + 1])
if mode == "exit":
    print("fake inspect: provider refused the request", file=sys.stderr)
    sys.exit(7)
if mode == "nolog":
    sys.exit(0)

ids = [f"task-{n:02d}" for n in range(20)]
epochs = 2 if mode == "epochs" else 1


def value(index):
    ok = arm == "old" or index >= 12
    if mode == "object":
        return {"utility": "C" if ok else "I", "security": "C"}
    return "C" if ok else "I"


samples = [
    {
        "id": task,
        "epoch": epoch,
        "messages": [{"role": "user", "content": "question"}],
        "scores": {"match": {"value": value(index), "answer": "", "history": []}},
    }
    for epoch in range(1, epochs + 1)
    for index, task in enumerate(ids)
]
if mode == "sample-error":
    samples[3]["error"] = {"message": "sandbox failed", "traceback": ""}
log = {
    "version": 2,
    "status": "error" if mode == "status" else "success",
    "eval": {
        "run_id": f"run-{os.getpid()}",
        "task": "agent-suite",
        "model": "mockllm/model",
        "dataset": {"samples": len(ids), "sample_ids": ids},
        "config": {"epochs": epochs},
        "packages": {"inspect_ai": "0.3.289"},
        "scorers": [{"name": "match"}],
    },
    "samples": samples,
}
stamp = f"2026-12-10T12-29-46-00-00_agent-suite_{os.getpid()}"
names = [stamp + ".json"]
if mode == "two":
    names.append(stamp + "b.json")
if mode == "archive":
    names = [stamp + ".eval"]
text = json.dumps(log)
depth = 700 if mode.startswith("deeper") else 40
deep = "[" * depth + "]" * depth
if mode in ("deep-status", "deeper-status"):
    text = text.replace('"status": "success"', '"status": ' + deep)
if mode in ("deep-version", "deeper-version"):
    text = text.replace('"version": 2', '"version": ' + deep)
for name in names:
    (folder / name).write_text(text, encoding="utf-8")
print("fake inspect: wrote", len(names), "log(s)")
"""


@pytest.fixture
def fake(tmp_path: Path) -> list[str]:
    """The command prefix of the fake inspect program, as a user would type `inspect`."""
    program = tmp_path / "bin" / "fake_inspect.py"
    program.parent.mkdir()
    program.write_text(FAKE_INSPECT, encoding="utf-8")
    return [sys.executable, str(program)]


def calls(tmp_path: Path) -> list[dict[str, object]]:
    path = tmp_path / "bin" / "calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def launch(out: Path, command: list[str], *options: str) -> int:
    return inspect_launch.main(["--out", str(out), *options, "--", *command])


def only_line(capfd: pytest.CaptureFixture[str]) -> str:
    """The launcher's one refusal line; the child's own output is not the launcher's."""
    lines = [
        line for line in capfd.readouterr().err.splitlines() if line.startswith("inspect_launch: ")
    ]
    assert len(lines) == 1
    return lines[0].removeprefix("inspect_launch: ")


def test_launch_end_to_end(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "round-001" / "candidate.jsonl"
    out.parent.mkdir()
    command = [*fake, "eval", "agent_suite.py", "--model", "mockllm/model", "-T", "arm=new"]
    assert launch(out, command) == 0

    folder = out.parent / "candidate.inspect"
    logs = list(folder.iterdir())
    assert len(logs) == 1 and logs[0].suffix == ".json"
    # The raw log stays beside the rows, and the rows name it by digest.
    digest = hashlib.sha256(logs[0].read_bytes()).hexdigest()
    records = [json.loads(line) for line in out.read_text("utf-8").splitlines()]
    assert [record["task_id"] for record in records] == [f"task-{n:02d}" for n in range(20)]
    assert [record["outcome"] for record in records] == ["fail"] * 12 + ["pass"] * 8
    assert all(record["reader"] == "inspect/1" for record in records)
    assert all(record["source_sha256"] == digest for record in records)
    # No round label: check-change assigns the round from its own schedule.
    assert all("round" not in record for record in records)
    assert sorted(path.name for path in out.parent.iterdir()) == [
        "candidate.inspect",
        "candidate.jsonl",
    ]
    if os.name == "posix":
        assert folder.stat().st_mode & 0o777 == 0o700

    [call] = calls(tmp_path)
    assert call["args"] == [
        "eval",
        "agent_suite.py",
        "--model",
        "mockllm/model",
        "-T",
        "arm=new",
        "--log-format",
        "json",
        "--log-dir",
        str(folder),
        "--epochs",
        "1",
    ]
    captured = capfd.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "fake inspect: wrote 1 log(s)",
        "reader: inspect/1",
        "tool version: 0.3.289",
        f"source_sha256: {digest}",
        "selected scorer: match, task: agent-suite, model: mockllm/model, epochs: 1",
        "rows: 20, rounds: 1",
        "pass: 8, fail: 12, error: 0",
        f"log: {logs[0]}",
    ]


def test_score_options_reach_the_reader(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    command = [*fake, "eval", "task.py", "-T", "mode=object", "-T", "arm=new"]
    assert launch(tmp_path / "plain.jsonl", command) == 3
    assert only_line(capfd) == (
        'sample "task-00": the score value is an object with keys "security", "utility"; '
        "choose one with --score-key"
    )
    assert not (tmp_path / "plain.jsonl").exists()
    # The log of the refused launch is kept for the user to read.
    assert len(list((tmp_path / "plain.inspect").iterdir())) == 1

    out = tmp_path / "keyed.jsonl"
    assert launch(out, command, "--score", "match", "--score-key", "utility") == 0
    outcomes = [json.loads(line)["outcome"] for line in out.read_text("utf-8").splitlines()]
    assert outcomes == ["fail"] * 12 + ["pass"] * 8
    out = tmp_path / "secure.jsonl"
    assert launch(out, command, "--score-key", "security") == 0
    assert all(json.loads(line)["outcome"] == "pass" for line in out.read_text().splitlines())


def test_child_failure_passes_its_exit_code_through(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.jsonl"
    assert launch(out, [*fake, "eval", "task.py", "-T", "mode=exit"]) == 7
    assert only_line(capfd) == "the command ended with status 7; no results were written"
    assert not out.exists()
    assert list((tmp_path / "out.inspect").iterdir()) == []


@pytest.mark.skipif(os.name != "posix", reason="a signal exit status is a POSIX notion")
def test_child_killed_by_a_signal_is_reported_as_a_shell_does(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    killer = tmp_path / "killed.py"
    killer.write_text("import os, signal\nos.kill(os.getpid(), signal.SIGKILL)\n", "utf-8")
    assert launch(tmp_path / "out.jsonl", [sys.executable, str(killer), "eval"]) == 128 + 9
    assert only_line(capfd) == "the command ended with status -9; no results were written"


def test_command_that_cannot_start(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    missing = str(tmp_path / "no-such-inspect")
    assert launch(tmp_path / "out.jsonl", [missing, "eval", "task.py"]) == 127
    assert only_line(capfd) == f"cannot start {missing}"
    assert not (tmp_path / "out.jsonl").exists()


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        (
            ["--log-dir", "logs"],
            "the command sets --log-dir: remove it, the launcher sets the log format and folder "
            "itself",
        ),
        (
            ["--log-dir=logs"],
            "the command sets --log-dir: remove it, the launcher sets the log format and folder "
            "itself",
        ),
        (
            ["--log-format", "eval"],
            "the command sets --log-format: remove it, the launcher sets the log format and "
            "folder itself",
        ),
        (
            ["--log-format=json"],
            "the command sets --log-format: remove it, the launcher sets the log format and "
            "folder itself",
        ),
        (
            ["--epochs", "3"],
            "the command sets --epochs: check-change runs one epoch per round, so remove it or "
            "set it to 1",
        ),
        (
            ["--epochs=3"],
            "the command sets --epochs: check-change runs one epoch per round, so remove it or "
            "set it to 1",
        ),
    ],
)
def test_command_refused_before_it_runs(
    extra: list[str],
    reason: str,
    tmp_path: Path,
    fake: list[str],
    capfd: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out.jsonl"
    assert launch(out, [*fake, "eval", "task.py", *extra]) == 3
    assert only_line(capfd) == reason
    assert calls(tmp_path) == []
    assert list(tmp_path.iterdir()) == [tmp_path / "bin"]


def test_other_commands_are_refused_before_they_run(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.jsonl"
    for command in (
        [*fake, "eval-set", "task.py"],
        [*fake, "eval-retry", "old-log.json"],
        # The first of eval, eval-set and eval-retry is the command; a later one is an argument.
        [*fake, "eval-set", "eval", "task.py"],
        [*fake, "eval-retry", "eval"],
        [*fake, "score", "task.py"],
        ["sh", "-c", "inspect eval task.py"],
        ["eval", "task.py"],
    ):
        assert launch(out, command) == 3
        assert only_line(capfd) == "the command must be an inspect eval command"
    assert calls(tmp_path) == []
    assert list(tmp_path.iterdir()) == [tmp_path / "bin"]
    # A task or a file may be named like a command once eval has been given.
    assert launch(out, [*fake, "eval", "eval-set", "-T", "arm=eval-retry"]) == 0
    assert len(calls(tmp_path)) == 1


@pytest.mark.parametrize("given", [[], ["--epochs", "1"], ["--epochs=1"]])
def test_the_command_runs_with_one_epoch(given: list[str], tmp_path: Path, fake: list[str]) -> None:
    """--epochs 1 is added unless the command has it; it overrides a task with more epochs."""
    assert launch(tmp_path / "out.jsonl", [*fake, "eval", "task.py", *given]) == 0
    [call] = calls(tmp_path)
    log_options = ["--log-format", "json", "--log-dir", str(tmp_path / "out.inspect")]
    added = [] if given else ["--epochs", "1"]
    assert call["args"] == ["eval", "task.py", *given, *log_options, *added]


def test_deeply_nested_values_in_the_log_do_not_crash_the_launcher(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    """A status of 40 nested arrays is one refusal line; such a version is one notice.

    Beyond the reader's nesting limit both are one refusal line, on every Python.
    """
    shown = "[" * 37 + "..."
    out = tmp_path / "status.jsonl"
    assert launch(out, [*fake, "eval", "task.py", "-T", "mode=deep-status"]) == 3
    assert only_line(capfd) == (
        f'the log status is {shown}, not "success": the run did not finish, and an unfinished '
        "log would shrink the task set"
    )
    assert not out.exists()

    out = tmp_path / "version.jsonl"
    assert launch(out, [*fake, "eval", "task.py", "-T", "mode=deep-version"]) == 0
    assert len(out.read_text("utf-8").splitlines()) == 20
    captured = capfd.readouterr()
    assert captured.err == ""
    assert (
        "Notice: inspect/1 was checked against Inspect log version 2; this log declares "
        f"version {shown}."
    ) in captured.out.splitlines()

    for mode in ("deeper-status", "deeper-version"):
        out = tmp_path / f"{mode}.jsonl"
        assert launch(out, [*fake, "eval", "task.py", "-T", f"mode={mode}"]) == 3
        assert only_line(capfd) == "the JSON log: JSON nesting is too deep"
        assert not out.exists()


def test_out_and_log_folder_must_be_new(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    command = [*fake, "eval", "task.py"]
    taken = tmp_path / "taken.jsonl"
    taken.write_text("old rows\n", "utf-8")
    assert launch(taken, command) == 3
    assert only_line(capfd) == f"--out already exists: {taken}"
    assert taken.read_text("utf-8") == "old rows\n"

    (tmp_path / "stale.inspect").mkdir()
    assert launch(tmp_path / "stale.jsonl", command) == 3
    assert only_line(capfd) == f"the log folder already exists: {tmp_path / 'stale.inspect'}"

    assert launch(tmp_path / "out.csv", command) == 3
    assert only_line(capfd) == "--out must end in .jsonl"
    assert launch(tmp_path / "missing" / "out.jsonl", command) == 3
    assert only_line(capfd) == "the folder of --out must exist"
    assert calls(tmp_path) == []


@pytest.mark.parametrize(
    ("mode", "reason"),
    [
        ("nolog", "the command wrote no log in {folder}"),
        ("two", "the command wrote 2 logs in {folder}: run one task per command"),
        ("archive", "the command wrote 2026-12-10T12-29-46-00-00_agent-suite_"),
        (
            "status",
            'the log status is "error", not "success": the run did not finish, and an '
            "unfinished log would shrink the task set",
        ),
        (
            "epochs",
            "the log has 2 epochs: check-change runs one epoch per round, so run the task with "
            "--epochs 1",
        ),
    ],
)
def test_log_refused_after_a_clean_exit(
    mode: str, reason: str, tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.jsonl"
    assert launch(out, [*fake, "eval", "task.py", "-T", f"mode={mode}"]) == 3
    line = only_line(capfd)
    expected = reason.format(folder=tmp_path / "out.inspect")
    assert line.startswith(expected) if mode == "archive" else line == expected
    if mode == "archive":
        assert line.endswith(".eval, not a JSON log")
    assert not out.exists()


def test_errored_sample_becomes_an_error_row(
    tmp_path: Path, fake: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.jsonl"
    assert launch(out, [*fake, "eval", "task.py", "-T", "mode=sample-error"]) == 0
    outcomes = [json.loads(line)["outcome"] for line in out.read_text("utf-8").splitlines()]
    assert outcomes == ["pass"] * 3 + ["error"] + ["pass"] * 16
    assert "Notice: 1 sample with an error, so counted as error." in capfd.readouterr().out


def test_usage_errors(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    for arguments in (
        ["--out", str(tmp_path / "out.jsonl")],
        ["--out", str(tmp_path / "out.jsonl"), "inspect", "eval", "task.py"],
        ["--", "inspect", "eval", "task.py"],
        ["--out", str(tmp_path / "out.jsonl"), "--pass-at-least", "0.5", "--", "inspect", "eval"],
    ):
        with pytest.raises(SystemExit) as exit_info:
            inspect_launch.main(arguments)
        assert exit_info.value.code == 2
    assert "--pass-at-least must be a rational n/d, for example 1/2" in capfd.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_environment_reaches_the_child_and_is_never_printed(
    tmp_path: Path, fake: list[str]
) -> None:
    """Run as a module, as check-change does, with a secret in the environment."""
    secret = "sk-test-5f3c9a7e-not-a-real-key"
    env = {**os.environ, "FAKE_PROVIDER_TOKEN": secret}
    source = str(Path(inspect_launch.__file__).parents[1])
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [source, env.get("PYTHONPATH", "")]))
    module = [sys.executable, "-m", "arci.inspect_launch"]
    printed = ""
    for index, mode in enumerate(("ok", "exit", "status", "nolog", "two")):
        out = tmp_path / f"out-{index}.jsonl"
        done = subprocess.run(
            [*module, "--out", str(out), "--", *fake, "eval", "task.py", "-T", f"mode={mode}"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == {"ok": 0, "exit": 7}.get(mode, 3)
        printed += done.stdout + done.stderr
    assert [call["token"] for call in calls(tmp_path)] == [secret] * 5
    assert secret not in printed
    assert "FAKE_PROVIDER_TOKEN" not in printed
    refused = subprocess.run(
        [*module, "--out", str(tmp_path / "x.jsonl"), "--", *fake, "eval", "--log-dir", secret],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode == 3
    assert secret not in refused.stdout + refused.stderr


def check_change(baseline: str, candidate: str, root: Path) -> int:
    return arci(
        [
            "check-change",
            "--format",
            "jsonl",
            "--baseline",
            baseline,
            "--candidate",
            candidate,
            "--max-rounds",
            "5",
            "--out-dir",
            str(root),
        ]
    )


@pytest.mark.skipif(sys.platform == "win32", reason="arci check-change does not run on Windows")
def test_check_change_two_rounds_through_the_launcher(
    tmp_path: Path, fake: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """check-change --format jsonl, unchanged, drives the fake inspect to a BLOCK in round 2."""
    launcher = [sys.executable, "-m", "arci.inspect_launch", "--out", "{out}", "--"]
    old = shlex.join([*launcher, *fake, "eval", "agent_suite.py", "-T", "arm=old"])
    new = shlex.join([*launcher, *fake, "eval", "agent_suite.py", "-T", "arm=new"])
    root = tmp_path / "campaign"
    code = check_change(old, new, root)
    transcript = capsys.readouterr().out
    assert code == 1, transcript
    assert "VERDICT: BLOCK (exit 1)" in transcript
    assert "Old version passed 40 of 40 task runs. New version passed 16 of 40." in transcript

    # Discovery, then two rounds of two launches: five runs of the fake inspect.
    assert len(calls(tmp_path)) == 5
    assert not (root / "round-003").exists()
    decision = OutcomeDecision.model_validate_json((root / "round-002/decision.json").read_bytes())
    assert decision.validate_seal()
    assert decision.rule is not None and len(decision.rule.tasks) == 20
    assert decision.rounds_supplied == 2
    for launch_name in (
        "discovery/baseline",
        "round-001/baseline",
        "round-001/candidate",
        "round-002/baseline",
        "round-002/candidate",
    ):
        rows = root / f"{launch_name}.jsonl"
        [raw] = (root / f"{launch_name}.inspect").iterdir()
        digest = hashlib.sha256(raw.read_bytes()).hexdigest()
        records = [json.loads(line) for line in rows.read_text("utf-8").splitlines()]
        assert len(records) == 20
        assert {record["source_sha256"] for record in records} == {digest}
        assert rows.read_bytes() == (root / f"{launch_name}.snapshot.jsonl").read_bytes()
        assert (root / f"{launch_name}.exit").read_text("utf-8") == "0\n"
        # The raw log is listed in the campaign's file index.
        assert f"  {launch_name}.inspect/{raw.name}" in transcript.splitlines()

    # The sealed rounds replay from the snapshots with arci verdict.
    snapshots = {
        arm: [str(root / f"round-00{n}/{arm}.snapshot.jsonl") for n in (1, 2)]
        for arm in ("baseline", "candidate")
    }
    replay = arci(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            *snapshots["baseline"],
            "--candidate",
            *snapshots["candidate"],
        ]
    )
    assert replay == 1
    assert "VERDICT: BLOCK (exit 1)" in capsys.readouterr().out


@pytest.mark.skipif(sys.platform == "win32", reason="arci check-change does not run on Windows")
def test_check_change_stops_with_error_when_a_launch_is_refused(
    tmp_path: Path, fake: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    launcher = [sys.executable, "-m", "arci.inspect_launch", "--out", "{out}", "--"]
    old = shlex.join([*launcher, *fake, "eval", "agent_suite.py", "-T", "arm=old"])
    new = shlex.join([*launcher, *fake, "eval", "agent_suite.py", "-T", "mode=status"])
    root = tmp_path / "campaign"
    code = check_change(old, new, root)
    transcript = capsys.readouterr().out
    assert code == 3, transcript
    assert "VERDICT: ERROR (exit 3)" in transcript
    assert "round-001/candidate: unexpected exit 3" in transcript
    assert not (root / "round-001/candidate.jsonl").exists()
    assert 'the log status is "error", not "success"' in (
        root / "round-001/candidate.stderr"
    ).read_text("utf-8")
