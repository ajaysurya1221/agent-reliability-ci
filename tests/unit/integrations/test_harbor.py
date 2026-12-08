"""arci convert --from harbor: a harbor job folder to neutral JSONL rows."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from arci.cli import main
from arci.hashing import canonical_json
from arci.importers import harbor

REAL = Path(__file__).with_name("real") / "harbor"
REAL_JOB = REAL / "2026-03-11__06-58-11"
REAL_TRIAL = REAL / "bn-fit-modify__h2LCexG"
SENTENCE = (
    "These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; "
    "the error bound needs fresh runs (arci check-change)."
)
VERSION_NOTICE = (
    "Notice: harbor/1 reads trial result.json files of schema_version 1 (a file without "
    "schema_version is version 1, as harbor reads it) and was checked against harbor up to "
    "commit a05affba."
)
_UNSET: Any = object()


def trial(
    task: str,
    name: str,
    *,
    reward: Any = _UNSET,
    exception: str | None = None,
    started: str | None = "2026-03-01T10:00:00Z",
    job_id: str | None = "job-1",
    **extra: Any,
) -> dict[str, Any]:
    """A trial result.json with the fields harbor writes, trimmed to what the reader uses."""
    rewards = {"reward": 1.0} if reward is _UNSET else reward
    doc: dict[str, Any] = {
        "id": f"id-{name}",
        "task_name": task,
        "trial_name": name,
        "trial_uri": f"file:///jobs/job/{name}",
        "task_id": {"path": task.rsplit("/", 1)[-1]},
        "source": "terminal-bench",
        "task_checksum": "0" * 64,
        "config": {"trial_name": name, "job_id": job_id},
        "agent_info": {"name": "agent", "version": "1", "model_info": None},
        "agent_result": None,
        "verifier_result": None if rewards is None else {"rewards": rewards},
        "exception_info": None
        if exception is None
        else {
            "exception_type": exception,
            "exception_message": "message",
            "exception_traceback": "traceback",
            "occurred_at": "2026-03-01T10:05:00",
        },
        "started_at": started,
        "finished_at": None,
    }
    doc.update(extra)
    return doc


def write_job(root: Path, trials: list[dict[str, Any]], *, raw: dict[str, bytes] | None = None):
    root.mkdir(parents=True, exist_ok=True)
    for doc in trials:
        folder = root / doc["trial_name"]
        folder.mkdir()
        (folder / "result.json").write_text(json.dumps(doc, indent=4))
    for name, data in (raw or {}).items():
        folder = root / name
        folder.mkdir()
        (folder / "result.json").write_bytes(data)
    return root


def convert(source: Path, out: Path, *extra: str) -> int:
    return main(["convert", "--from", "harbor", str(source), "--out", str(out), *extra])


def rows(out: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in out.read_bytes().splitlines()]


def outcomes(out: Path) -> list[tuple[str, int | None, str]]:
    return [(r["task_id"], r.get("round"), r["outcome"]) for r in rows(out)]


def manifest_digest(job: Path) -> str:
    entries = sorted(
        [f"{p.parent.name}/result.json", hashlib.sha256(p.read_bytes()).hexdigest()]
        for p in job.glob("*/result.json")
    )
    return hashlib.sha256(canonical_json(entries)).hexdigest()


def test_outcomes_follow_harbor_and_rounds_follow_started_at(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = write_job(
        tmp_path / "job",
        [
            # Names sort opposite to start times: rounds must follow started_at.
            trial("t/alpha", "alpha__a", reward={"reward": 0.0}, started="2026-03-01T10:00:03Z"),
            trial("t/alpha", "alpha__b", reward={"reward": 1}, started="2026-03-01T10:00:02Z"),
            trial(
                "t/alpha",
                "alpha__c",
                reward={"reward": 1.0},
                exception="AgentTimeoutError",
                started="2026-03-01T10:00:01Z",
            ),
            trial("t/beta", "beta__a", reward=None, exception="RuntimeError"),
            trial("t/beta", "beta__b", reward={}, exception="VerifierTimeoutError"),
            trial(
                "t/beta",
                "beta__c",
                reward={"reward": 0.0},
                exception="AgentTimeoutError",
                started="2026-03-01T11:00:00Z",
            ),
        ],
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert outcomes(out) == [
        ("alpha", 1, "pass"),
        ("alpha", 2, "pass"),
        ("alpha", 3, "fail"),
        ("beta", 1, "error"),
        ("beta", 2, "error"),
        ("beta", 3, "fail"),
    ]
    digest = manifest_digest(job)
    assert {r["source_sha256"] for r in rows(out)} == {digest}
    assert {r["reader"] for r in rows(out)} == {"harbor/1"}
    report = capsys.readouterr()
    assert report.err == ""
    assert report.out.splitlines() == [
        "reader: harbor/1",
        "tool version: unknown",
        f"source_sha256: {digest}",
        "selected job: job, trials: 6, tasks: 2, agent: agent, model: unknown",
        "rows: 6, rounds: 3",
        "pass: 2, fail: 2, error: 2",
        VERSION_NOTICE,
        "Notice: graded despite an exception that harbor counts as leaving a valid reward, so "
        "counted by reward: 2 trials (AgentTimeoutError 2).",
        "Notice: no valid reward, so counted as error: 2 trials "
        "(exceptions: RuntimeError 1, VerifierTimeoutError 1).",
        SENTENCE,
    ]


def test_partial_reward_is_fail_with_notice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = write_job(tmp_path / "job", [trial("x", "x__a", reward={"reward": 0.5})])
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert outcomes(out) == [("x", None, "fail")]
    assert (
        "Notice: reward between 0 and 1, so counted as fail because harbor counts only reward 1 "
        "as solved: 1 trial." in capsys.readouterr().out
    )


def test_reward_valid_overrides_a_recorded_reward(tmp_path: Path) -> None:
    job = write_job(
        tmp_path / "job",
        [
            trial("x", "x__a", reward={"reward": 1.0}, reward_valid=False, exception="ApiError"),
            trial("x", "x__b", reward={"reward": 1.0}, reward_valid=True),
            trial("x", "x__c", reward=None, reward_valid=False),
        ],
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert outcomes(out) == [("x", 1, "error"), ("x", 2, "pass"), ("x", 3, "error")]


def test_one_trial_per_task_omits_round(tmp_path: Path) -> None:
    job = write_job(
        tmp_path / "job",
        [trial("org/a", "a__1"), trial("org/b", "b__1", reward={"reward": 0})],
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert outcomes(out) == [("a", None, "pass"), ("b", None, "fail")]


def test_unequal_trial_counts_are_emitted_with_a_notice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = write_job(
        tmp_path / "job",
        [trial("a", "a__1"), trial("a", "a__2"), trial("b", "b__1")],
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert outcomes(out) == [("a", 1, "pass"), ("a", 2, "pass"), ("b", 1, "pass")]
    assert (
        "Notice: tasks have from 1 to 2 trials (1 of 2 have fewer than 2). arci verdict scores "
        "each missing task and round as an errored pair." in capsys.readouterr().out
    )


def test_ties_and_missing_or_naive_start_times_order_deterministically(tmp_path: Path) -> None:
    job = write_job(
        tmp_path / "job",
        [
            trial("a", "a__z", reward={"reward": 0}, started=None),
            trial("a", "a__y", reward={"reward": 0.0}, started="2026-03-01T10:00:00"),
            trial("a", "a__b", started="2026-03-01T09:00:00.5+00:00"),
            trial("a", "a__a", reward=None, started="2026-03-01T09:00:00.500Z"),
        ],
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    # Equal instants fall back to trial_name; a naive time reads as UTC; no time sorts last.
    assert outcomes(out) == [
        ("a", 1, "error"),
        ("a", 2, "pass"),
        ("a", 3, "fail"),
        ("a", 4, "fail"),
    ]


def test_task_id_is_always_the_last_part_and_clashes_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The id never depends on the other tasks in the file, so both arms name a task alike.
    alone = write_job(tmp_path / "alone", [trial("terminal-bench/x", "x__1")])
    assert convert(alone, tmp_path / "alone.jsonl") == 0
    assert outcomes(tmp_path / "alone.jsonl") == [("x", None, "pass")]
    job = write_job(
        tmp_path / "job",
        [trial("terminal-bench/x", "x__1"), trial("other/x", "x__2"), trial("one/y", "y__1")],
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 3
    assert not out.exists()
    assert (
        'convert: different tasks would get the same task id "x": "other/x" (source '
        '"terminal-bench"), "terminal-bench/x" (source "terminal-bench")' in capsys.readouterr().err
    )


def test_mixed_agents_are_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    other = trial("a", "a__2", agent_info={"name": "other", "model_info": {"name": "m"}})
    job = write_job(tmp_path / "job", [trial("a", "a__1"), other])
    assert convert(job, tmp_path / "out.jsonl") == 0
    lines = capsys.readouterr().out.splitlines()
    assert "selected job: job, trials: 2, tasks: 1" in lines
    assert "Notice: the trials name more than one agent: agent, other." in lines
    assert "Notice: the trials name more than one model: m, unknown." in lines


def test_job_summary_and_other_files_are_ignored(tmp_path: Path) -> None:
    job = write_job(tmp_path / "job", [trial("a", "a__1"), trial("a", "a__2")])
    out = tmp_path / "first.jsonl"
    assert convert(job, out) == 0
    (job / "result.json").write_text('{"id": "j", "n_total_trials": 2, "stats": {}}')
    (job / "config.json").write_text("{}")
    (job / "job.log").write_text("log")
    (job / "lock.json").write_text("not json")
    again = tmp_path / "second.jsonl"
    assert convert(job, again) == 0
    assert again.read_bytes() == out.read_bytes()
    # A job summary harbor no longer writes in a readable form does not block the trials.
    (job / "result.json").write_text("{not json")
    third = tmp_path / "third.jsonl"
    assert convert(job, third) == 0
    assert third.read_bytes() == out.read_bytes()


def test_output_is_byte_identical_and_digest_tracks_trial_bytes(tmp_path: Path) -> None:
    job = write_job(tmp_path / "job", [trial("a", "a__1"), trial("b", "b__1")])
    first, second = tmp_path / "1.jsonl", tmp_path / "2.jsonl"
    assert convert(job, first) == 0
    assert convert(job, second) == 0
    assert first.read_bytes() == second.read_bytes()
    path = job / "b__1" / "result.json"
    path.write_bytes(path.read_bytes() + b"\n")
    third = tmp_path / "3.jsonl"
    assert convert(job, third) == 0
    assert rows(third)[0]["source_sha256"] == manifest_digest(job)
    assert rows(third)[0]["source_sha256"] != rows(first)[0]["source_sha256"]


def test_single_trial_folder_and_file(tmp_path: Path) -> None:
    folder = write_job(tmp_path / "job", [trial("org/a", "a__1")]) / "a__1"
    out = tmp_path / "folder.jsonl"
    assert convert(folder, out) == 0
    raw = (folder / "result.json").read_bytes()
    manifest = canonical_json([["result.json", hashlib.sha256(raw).hexdigest()]])
    assert rows(out) == [
        {
            "task_id": "a",
            "outcome": "pass",
            "reader": "harbor/1",
            "source_sha256": hashlib.sha256(manifest).hexdigest(),
        }
    ]
    single = tmp_path / "file.jsonl"
    assert convert(folder / "result.json", single) == 0
    assert rows(single)[0]["source_sha256"] == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (
            b'{"id":"x","id":"y","task_name":"t","trial_name":"a"}',
            "mytrial.json: duplicate JSON key",
        ),
        (
            json.dumps(trial("a", "a__1", reward={"reward": 5})).encode(),
            "mytrial.json: reward 5 is outside 0 to 1",
        ),
    ],
    ids=["duplicate key", "reward out of range"],
)
def test_a_single_file_source_is_named_as_given(
    content: bytes, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "mytrial.json"
    source.write_bytes(content)
    assert convert(source, tmp_path / "out.jsonl") == 3
    err = capsys.readouterr().err
    assert err.startswith(f"convert: {reason}"), err
    assert "result.json" not in err


def _job_with(tmp_path: Path, **raw: bytes) -> Path:
    return write_job(tmp_path / "job", [trial("a", "a__1")], raw=raw)


REFUSALS: list[tuple[str, Any, str]] = [
    (
        "multi-key rewards",
        {"bad": trial("a", "bad", reward={"reward": 1.0, "extra": 0.0})},
        'verifier_result.rewards must hold the single key reward; it holds "extra", "reward"',
    ),
    (
        "other key",
        {"bad": trial("a", "bad", reward={"accuracy": 1.0})},
        'it holds "accuracy"',
    ),
    (
        "string reward",
        {"bad": trial("a", "bad", reward={"reward": "1"})},
        "verifier_result.rewards.reward must be a number",
    ),
    (
        "boolean reward",
        {"bad": trial("a", "bad", reward={"reward": True})},
        "verifier_result.rewards.reward must be a number",
    ),
    ("reward above 1", {"bad": trial("a", "bad", reward={"reward": 2})}, "outside 0 to 1"),
    ("negative reward", {"bad": trial("a", "bad", reward={"reward": -0.5})}, "outside 0 to 1"),
    (
        "valid without reward",
        {"bad": trial("a", "bad", reward=None, reward_valid=True)},
        "reward_valid is true but there is no reward",
    ),
    ("bad reward_valid", {"bad": trial("a", "bad", reward_valid=1)}, "reward_valid must be"),
    ("bad start", {"bad": trial("a", "bad", started="yesterday")}, "started_at must be"),
    ("no id", {"bad": trial("a", "bad", id=None)}, "bad/result.json: id must be"),
    (
        "duplicate trial",
        {"copy": trial("a", "a__1")},
        "the same trial appears twice: id id-a__1 in a__1/result.json and copy/result.json",
    ),
    (
        "mixed jobs",
        {"other": trial("a", "other", job_id="job-2")},
        'the folder mixes trials from 2 harbor jobs (config.job_id "job-1", "job-2")',
    ),
    (
        "job id missing on one trial",
        {"other": trial("a", "other", job_id=None)},
        "the folder mixes trials from 2 harbor jobs",
    ),
    (
        "unknown schema_version",
        {"bad": trial("a", "bad", schema_version=2)},
        "bad/result.json: harbor result schema_version 2 is not supported",
    ),
    (
        "string schema_version",
        {"bad": trial("a", "bad", schema_version="1")},
        'bad/result.json: harbor result schema_version "1" is not supported',
    ),
    (
        "float schema_version in a list",
        {"bad": trial("a", "bad", schema_version=[1.5])},
        "bad/result.json: harbor result schema_version [1.5] is not supported",
    ),
    (
        "float schema_version in an object",
        {"bad": trial("a", "bad", schema_version={"v": 0.5})},
        'bad/result.json: harbor result schema_version {"v": 0.5} is not supported',
    ),
    (
        "task_name ends in a slash",
        {"bad": trial("terminal-bench/", "bad")},
        'bad/result.json: task_name "terminal-bench/" ends in /, so it gives no task id',
    ),
    (
        "task_name is a slash",
        {"bad": trial("/", "bad")},
        'bad/result.json: task_name "/" ends in /, so it gives no task id',
    ),
    ("empty task_name", {"bad": trial("", "bad")}, "bad/result.json: task_name must be"),
    (
        "step_results not a list",
        {"bad": trial("a", "bad", step_results={})},
        "bad/result.json: step_results must be a list or null",
    ),
    (
        "step exception without type",
        {"bad": trial("a", "bad", step_results=[{"exception_info": {}}])},
        "bad/result.json: step_results[0].exception_info: exception_type must be",
    ),
    (
        "bad policy override",
        {
            "bad": trial(
                "a",
                "bad",
                exception_info={"exception_type": "X", "policy_override": {"has_valid_reward": 1}},
            )
        },
        "bad/result.json: exception_info: policy_override.has_valid_reward must be a boolean",
    ),
    (
        "source not a string",
        {"bad": trial("a", "bad", source=3)},
        "bad/result.json: source must be a string or null",
    ),
    # Every JSON-level refusal names the trial file it is about.
    ("NaN", b'{"reward": NaN}', "convert: bad/result.json: non-finite JSON number NaN"),
    ("Infinity", b'{"reward": -Infinity}', "bad/result.json: non-finite JSON number -Infinity"),
    ("overflow", b'{"reward": 1e999}', "convert: bad/result.json: JSON number out of range"),
    ("duplicate key", b'{"a": 1, "a": 2}', "convert: bad/result.json: duplicate JSON key"),
    ("not UTF-8", b"\xff{}", "convert: bad/result.json: input is not valid UTF-8 JSON"),
    (
        "lone surrogate",
        b'{"a": "\\ud800"}',
        "convert: bad/result.json: lone surrogate in JSON string",
    ),
    ("deep", b"[" * 65 + b"]" * 65, "convert: bad/result.json: JSON nesting is too deep"),
    (
        "very deep",
        b"[" * 30000 + b"]" * 30000,
        "convert: bad/result.json: JSON nesting is too deep",
    ),
    ("empty", b"", "bad/result.json is empty"),
    ("not a trial", b'{"n_total_trials": 1}', "bad/result.json is not a harbor trial result"),
    ("not an object", b"[]", "bad/result.json is not a harbor trial result"),
]


@pytest.mark.parametrize(("name", "content", "reason"), REFUSALS, ids=[r[0] for r in REFUSALS])
def test_refusals_write_nothing(
    name: str, content: Any, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    del name
    if isinstance(content, bytes):
        job = _job_with(tmp_path, bad=content)
    else:
        job = write_job(tmp_path / "job", [trial("a", "a__1")])
        for folder, doc in content.items():
            (job / folder).mkdir()
            (job / folder / "result.json").write_text(json.dumps(doc))
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    assert convert(job, out_dir / "out.jsonl") == 3
    assert list(out_dir.iterdir()) == []
    err = capsys.readouterr().err
    assert err.startswith("convert: ")
    assert reason in err, err


@pytest.mark.parametrize(
    "case",
    ["folder of jobs", "unfinished trial", "no trials", "symlinked trial", "output inside", "arm"],
)
def test_layout_refusals(case: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "source"
    out = tmp_path / "out.jsonl"
    extra: list[str] = []
    if case == "folder of jobs":
        write_job(source / "job-a", [trial("a", "a__1")])
        write_job(source / "job-b", [trial("a", "a__2", job_id="job-2")])
        (source / "job-a" / "result.json").write_text('{"n_total_trials": 1, "stats": {}}')
        reason = (
            'the folder holds 2 harbor job folders ("job-a", "job-b"); convert each job folder '
            "on its own and pass the outputs to arci verdict"
        )
    elif case == "unfinished trial":
        write_job(source, [trial("a", "a__1")])
        (source / "a__2" / "agent").mkdir(parents=True)
        reason = (
            '1 trial folders have no result.json ("a__2"): the job is unfinished or was '
            "interrupted. Rerun the job, or remove those trial folders"
        )
    elif case == "no trials":
        source.mkdir()
        (source / "job.log").write_text("")
        reason = "no trial result.json found in the folder"
    elif case == "symlinked trial":
        write_job(tmp_path / "elsewhere", [trial("a", "a__2")])
        write_job(source, [trial("a", "a__1")])
        os.symlink(tmp_path / "elsewhere" / "a__2", source / "a__2")
        reason = "a__2 is a symbolic link to a folder"
    elif case == "output inside":
        write_job(source, [trial("a", "a__1")])
        out = source / "out.jsonl"
        reason = "output must not be inside the source folder"
    else:
        write_job(source, [trial("a", "a__1")])
        extra = ["--arm", "with"]
        reason = "--arm, --prompt and --provider do not apply to harbor"
    before = sorted(tmp_path.rglob("*"))
    assert convert(source, out, *extra) == 3
    assert sorted(tmp_path.rglob("*")) == before
    assert reason in capsys.readouterr().err


def test_nesting_up_to_the_bound_is_read(tmp_path: Path) -> None:
    doc = trial("a", "a__1")
    value: Any = 0
    for _ in range(harbor.MAX_DEPTH - 2):
        value = [value]
    doc["agent_result"] = {"metadata": value}
    job = write_job(tmp_path / "job", [doc])
    assert [row.outcome for row in harbor.read(job).rows] == ["pass"]
    doc["agent_result"] = {"metadata": [value]}
    (job / "a__1" / "result.json").write_text(json.dumps(doc))
    with pytest.raises(harbor.HarborError, match="JSON nesting is too deep"):
        harbor.read(job)


def test_linked_source_file_is_followed(tmp_path: Path) -> None:
    folder = write_job(tmp_path / "job", [trial("a", "a__1")]) / "a__1"
    link = tmp_path / "link.json"
    link.symlink_to(folder / "result.json")
    assert [row.task_id for row in harbor.read(link).rows] == ["a"]


def test_large_file_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(harbor, "MAX_FILE_BYTES", 100)
    job = write_job(tmp_path / "job", [trial("a", "a__1")])
    with pytest.raises(harbor.HarborError, match="larger than 100 bytes"):
        harbor.read(job)


def test_real_job(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "out.jsonl"
    assert convert(REAL_JOB, out) == 0
    digest = manifest_digest(REAL_JOB)
    assert digest == "1e1984038aad680c1f0309e0e2693b6d743da7739bcb85071544156d3813f136"
    expected = [
        # dna-insert__PYtJW2V started 10:17 and passed; dna-insert__5DdXcSQ started 19:54.
        ("dna-insert", 1, "pass"),
        ("dna-insert", 2, "fail"),
        # query-optimize__WEZ3vk3 timed out at 15:56 and was graded 1.0; __ABRPnNd at 22:03.
        ("query-optimize", 1, "pass"),
        ("query-optimize", 2, "fail"),
    ]
    assert out.read_bytes() == b"".join(
        canonical_json(
            {
                "task_id": task,
                "round": n,
                "outcome": outcome,
                "reader": "harbor/1",
                "source_sha256": digest,
            }
        )
        + b"\n"
        for task, n, outcome in expected
    )
    lines = capsys.readouterr().out.splitlines()
    assert (
        lines[3]
        == "selected job: 2026-03-11__06-58-11, trials: 4, tasks: 2, agent: forge, model: unknown"
    )


def test_real_package_trial_without_reward(tmp_path: Path) -> None:
    out = tmp_path / "out.jsonl"
    assert convert(REAL_TRIAL, out) == 0
    # task_name "terminal-bench/bn-fit-modify": the registry org is dropped; Docker failed.
    assert outcomes(out) == [("bn-fit-modify", None, "error")]


def test_verdict_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    candidate = tmp_path / "candidate-job"
    shutil.copytree(REAL_JOB, candidate)
    # The candidate loses its first dna-insert pass and wins its second query-optimize trial.
    for name, reward in (("dna-insert__PYtJW2V", 0.0), ("query-optimize__ABRPnNd", 1.0)):
        path = candidate / name / "result.json"
        doc = json.loads(path.read_bytes())
        doc["verifier_result"]["rewards"]["reward"] = reward
        path.write_text(json.dumps(doc))
    base, cand = tmp_path / "old.jsonl", tmp_path / "new.jsonl"
    assert convert(REAL_JOB, base) == 0
    assert convert(candidate, cand) == 0
    rule = tmp_path / "rule.yaml"
    assert main(["verdict-rule", "--tasks", str(base), str(cand), "--out", str(rule)]) == 0
    capsys.readouterr()
    decision = tmp_path / "decision.json"
    code = main(
        [
            "verdict",
            str(rule),
            "--baseline",
            str(base),
            "--candidate",
            str(cand),
            "--json",
            str(decision),
        ]
    )
    assert code == 2
    history = json.loads(decision.read_bytes())["history"]
    assert [look["round"] for look in history] == [1, 2]
    assert history[0]["counts"] == {"minus": 1, "zero": 1, "plus": 0, "errored": 0}
    assert history[1]["counts"] == {"minus": 1, "zero": 2, "plus": 1, "errored": 0}


def test_promptfoo_still_refuses_a_folder(tmp_path: Path) -> None:
    out = tmp_path / "out.jsonl"
    code = main(["convert", "--from", "promptfoo", str(REAL_JOB), "--out", str(out)])
    assert code == 3
    assert not out.exists()


# Regression tests built from the real job: copy it, then change what a harbor run can leave.


def real_copy(tmp_path: Path, name: str = "job") -> Path:
    job = tmp_path / name
    shutil.copytree(REAL_JOB, job)
    return job


def edit(path: Path, change: Callable[[dict[str, Any]], object]) -> None:
    doc = json.loads(path.read_bytes())
    change(doc)
    path.write_text(json.dumps(doc, indent=4))


def test_harbor_upload_and_other_non_trial_folders_are_skipped(tmp_path: Path) -> None:
    expected = tmp_path / "expected.jsonl"
    assert convert(REAL_JOB, expected) == 0
    job = real_copy(tmp_path)
    # harbor upload leaves JOB/.harbor-upload/ (job.tar.gz, job-archive-revision).
    (job / ".harbor-upload").mkdir()
    (job / ".harbor-upload" / "job-archive-revision").write_text("x")
    (job / ".sources" / "task").mkdir(parents=True)
    # A folder with no result.json and nothing a trial holds is not a trial either.
    (job / "notes").mkdir()
    (job / "notes" / "readme.txt").write_text("x")
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert out.read_bytes() == expected.read_bytes()


@pytest.mark.parametrize("marker", ["config.json", "trial.log", "agent", "verifier"])
def test_a_trial_folder_without_result_is_unfinished(
    marker: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)
    folder = job / "dna-insert__NEW1234"
    folder.mkdir()
    if marker in ("agent", "verifier"):
        (folder / marker).mkdir()
    else:
        (folder / marker).write_text("{}")
    assert convert(job, tmp_path / "out.jsonl") == 3
    err = capsys.readouterr().err
    assert (
        'convert: 1 trial folders have no result.json ("dna-insert__NEW1234"): the job is '
        "unfinished or was interrupted. Rerun the job, or remove those trial folders" in err
    )
    # harbor's resume deletes such folders and reruns them: the advice must not suggest it.
    assert "resume" not in err.lower()


@pytest.mark.parametrize("own", ["missing", "not a trial"])
def test_an_agent_result_json_does_not_make_a_trial_a_job(
    own: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # harbor's LangGraph agent writes /logs/agent/result.json, which is <trial>/agent/result.json.
    job = real_copy(tmp_path)
    folder = job / "dna-insert__5DdXcSQ"
    (folder / "trial.log").write_text("")
    (folder / "agent").mkdir()
    (folder / "agent" / "result.json").write_text('{"messages": []}')
    if own == "missing":
        (folder / "result.json").unlink()
        reason = (
            'convert: 1 trial folders have no result.json ("dna-insert__5DdXcSQ"): the job is '
            "unfinished or was interrupted. Rerun the job, or remove those trial folders"
        )
    else:
        (folder / "result.json").write_text('{"n_total_trials": 1}')
        reason = (
            "convert: dna-insert__5DdXcSQ/result.json is not a harbor trial result (no "
            "task_name or trial_name)"
        )
    assert convert(job, tmp_path / "out.jsonl") == 3
    err = capsys.readouterr().err
    assert reason in err, err
    assert "job folders" not in err


@pytest.mark.parametrize(
    "exception",
    ["ApiRateLimitError", "VerifierTimeoutError", "RewardFileNotFoundError", "BadRequestError"],
)
def test_without_reward_valid_an_invalid_reward_exception_is_error(
    exception: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)

    def api_failure(doc: dict[str, Any]) -> None:
        assert "reward_valid" not in doc
        doc["exception_info"] = {
            "exception_type": exception,
            "exception_message": "message",
            "exception_traceback": "traceback",
            "occurred_at": "2026-03-11T10:00:00",
        }
        doc["verifier_result"]["rewards"] = {"reward": 0.0}

    edit(job / "dna-insert__5DdXcSQ" / "result.json", api_failure)
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    assert outcomes(out) == [
        ("dna-insert", 1, "pass"),
        ("dna-insert", 2, "error"),
        ("query-optimize", 1, "pass"),
        ("query-optimize", 2, "fail"),
    ]
    lines = capsys.readouterr().out.splitlines()
    assert "pass: 2, fail: 1, error: 1" in lines
    assert (
        f"Notice: no valid reward, so counted as error: 1 trial (exceptions: {exception} 1)."
        in (lines)
    )
    # Only the AgentTimeoutError that harbor counts as a valid reward is counted by reward.
    assert (
        "Notice: graded despite an exception that harbor counts as leaving a valid reward, so "
        "counted by reward: 1 trial (AgentTimeoutError 1)." in lines
    )


def test_step_exceptions_and_policy_overrides_decide_as_in_harbor(tmp_path: Path) -> None:
    job = real_copy(tmp_path)

    def step_failure(doc: dict[str, Any]) -> None:
        doc["step_results"] = [
            {"step_name": "one", "exception_info": None},
            {"step_name": "two", "exception_info": {"exception_type": "ApiError"}},
        ]

    def overridden(doc: dict[str, Any]) -> None:
        doc["exception_info"] = {
            "exception_type": "ApiError",
            "policy_override": {"has_valid_reward": True},
        }

    def stored(doc: dict[str, Any]) -> None:
        # A stored reward_valid decides, as harbor wrote it.
        doc["exception_info"] = {"exception_type": "ApiError"}
        doc["reward_valid"] = True

    def unknown(doc: dict[str, Any]) -> None:
        # A type not in harbor's table keeps a valid reward, as in harbor.
        doc["exception_info"] = {"exception_type": "SomethingNewError"}

    edit(job / "dna-insert__PYtJW2V" / "result.json", step_failure)
    edit(job / "dna-insert__5DdXcSQ" / "result.json", overridden)
    edit(job / "query-optimize__ABRPnNd" / "result.json", unknown)
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 0
    # dna-insert__PYtJW2V (round 1, reward 1) failed in a step; __5DdXcSQ (reward 0) is kept.
    assert outcomes(out) == [
        ("dna-insert", 1, "error"),
        ("dna-insert", 2, "fail"),
        ("query-optimize", 1, "pass"),
        ("query-optimize", 2, "fail"),
    ]
    edit(job / "dna-insert__PYtJW2V" / "result.json", stored)
    again = tmp_path / "again.jsonl"
    assert convert(job, again) == 0
    assert outcomes(again)[0] == ("dna-insert", 1, "pass")


def test_same_task_name_from_another_source_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)

    def other_dataset(doc: dict[str, Any]) -> None:
        doc["task_name"] = "dna-insert"
        doc["source"] = "other-dataset"
        doc["config"]["task"]["source"] = "other-dataset"

    for name in ("query-optimize__ABRPnNd", "query-optimize__WEZ3vk3"):
        edit(job / name / "result.json", other_dataset)
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 3
    assert not out.exists()
    assert (
        'convert: different tasks would get the same task id "dna-insert": "dna-insert" (source '
        '"other-dataset"), "dna-insert" (source "terminal-bench")' in capsys.readouterr().err
    )


def test_source_falls_back_to_the_task_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)

    def config_only(doc: dict[str, Any]) -> None:
        doc["task_name"] = "dna-insert"
        doc["source"] = None
        doc["config"]["task"]["source"] = "other-dataset"

    for name in ("query-optimize__ABRPnNd", "query-optimize__WEZ3vk3"):
        edit(job / name / "result.json", config_only)
    assert convert(job, tmp_path / "out.jsonl") == 3
    assert '"dna-insert" (source "other-dataset")' in capsys.readouterr().err


def test_model_falls_back_to_the_agent_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)
    # Like Crux__Claude-Opus-4.6/submission-run: model_info null, models only in the config.
    for name, model in (
        ("dna-insert__5DdXcSQ", "anthropic/claude-opus-4-6"),
        ("dna-insert__PYtJW2V", "anthropic/claude-opus-4-6"),
        ("query-optimize__ABRPnNd", "anthropic/claude-sonnet-4-20250514"),
        ("query-optimize__WEZ3vk3", "openai/gpt-5.1"),
    ):

        def set_model(doc: dict[str, Any], model: str = model) -> None:
            assert doc["agent_info"]["model_info"] is None
            doc["config"]["agent"]["model_name"] = model

        edit(job / name / "result.json", set_model)
    assert convert(job, tmp_path / "out.jsonl") == 0
    lines = capsys.readouterr().out.splitlines()
    assert "selected job: job, trials: 4, tasks: 2, agent: forge" in lines
    assert (
        "Notice: the trials name more than one model: anthropic/claude-opus-4-6, "
        "anthropic/claude-sonnet-4-20250514, openai/gpt-5.1." in lines
    )
    one = real_copy(tmp_path, "one")
    for path in one.glob("*/result.json"):
        edit(path, lambda doc: doc["config"]["agent"].update(model_name="openai/gpt-5.4"))
    assert convert(one, tmp_path / "one.jsonl") == 0
    assert (
        "selected job: one, trials: 4, tasks: 2, agent: forge, model: openai/gpt-5.4"
        in capsys.readouterr().out.splitlines()
    )


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("truncated", "convert: dna-insert__5DdXcSQ/result.json: input is not valid UTF-8 JSON"),
        ("duplicate key", "convert: dna-insert__5DdXcSQ/result.json: duplicate JSON key"),
        ("huge number", "convert: dna-insert__5DdXcSQ/result.json: JSON number out of range"),
    ],
)
def test_json_refusals_in_a_real_job_name_the_trial(
    case: str, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)
    path = job / "dna-insert__5DdXcSQ" / "result.json"
    raw = path.read_bytes()
    if case == "truncated":
        # harbor writes result.json in place, so a killed run can leave the first bytes only.
        path.write_bytes(raw[:300])
    elif case == "duplicate key":
        path.write_bytes(raw.replace(b"{", b'{"id": "x", ', 1))
    else:
        path.write_bytes(raw.replace(b'"reward": 0.0', b'"reward": 1e999', 1))
    assert convert(job, tmp_path / "out.jsonl") == 3
    assert reason in capsys.readouterr().err


@pytest.mark.parametrize("case", ["truncated", "symlink", "missing", "large", "not a trial"])
def test_a_trial_folder_source_reports_its_own_result(
    case: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "dna-insert__5DdXcSQ"
    shutil.copytree(REAL_JOB / folder.name, folder)
    # A real harbor trial folder also holds agent/, verifier/ and artifacts/.
    for sub in ("agent", "verifier", "artifacts"):
        (folder / sub).mkdir()
    result = folder / "result.json"
    if case == "truncated":
        result.write_bytes(b'{"id":"i","task_name":"t","trial_na')
        reason = "convert: result.json: input is not valid UTF-8 JSON"
    elif case == "symlink":
        target = tmp_path / "elsewhere.json"
        result.rename(target)
        result.symlink_to(target)
        reason = "convert: result.json is a symbolic link"
    elif case == "missing":
        result.unlink()
        reason = (
            'convert: the folder is a harbor trial folder ("agent", "verifier") with no '
            "result.json: the trial is unfinished or was interrupted"
        )
    elif case == "large":
        monkeypatch.setattr(harbor, "MAX_FILE_BYTES", 100)
        reason = "convert: result.json is larger than 100 bytes"
    else:
        result.write_text('{"n_total_trials": 1}')
        reason = "convert: result.json is not a harbor trial result"
    assert convert(folder, tmp_path / "out.jsonl") == 3
    err = capsys.readouterr().err
    assert reason in err, err
    assert "trial folders have no result.json" not in err


def test_schema_version_and_lock_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)
    for path in job.glob("*/result.json"):
        edit(path, lambda doc: doc.update(schema_version=1))
    (job / "lock.json").write_text(
        json.dumps({"schema_version": 3, "harbor": {"version": "0.9.1", "git_commit_hash": None}})
    )
    assert convert(job, tmp_path / "out.jsonl") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "tool version: 0.9.1"
    assert VERSION_NOTICE in lines
    assert not any("writes no version" in line for line in lines)
    # A lock.json without a harbor version leaves the version unknown.
    (job / "lock.json").write_text(json.dumps({"harbor": {"version": None}}))
    assert convert(job, tmp_path / "again.jsonl") == 0
    assert capsys.readouterr().out.splitlines()[1] == "tool version: unknown"
    for path in job.glob("*/result.json"):
        edit(path, lambda doc: doc.update(schema_version=2))
    assert convert(job, tmp_path / "v2.jsonl") == 3
    assert (
        "/result.json: harbor result schema_version 2 is not supported; harbor/1 reads "
        "schema_version 1" in capsys.readouterr().err
    )


def test_task_name_ending_in_a_slash_in_a_real_job(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = real_copy(tmp_path)
    edit(
        job / "query-optimize__WEZ3vk3" / "result.json",
        lambda doc: doc.update(task_name="terminal-bench/"),
    )
    out = tmp_path / "out.jsonl"
    assert convert(job, out) == 3
    assert not out.exists()
    assert (
        'convert: query-optimize__WEZ3vk3/result.json: task_name "terminal-bench/" ends in /, '
        "so it gives no task id" in capsys.readouterr().err
    )
