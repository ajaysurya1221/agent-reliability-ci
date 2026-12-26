"""The practice must notice a run that did not do what it should."""

from __future__ import annotations

from pathlib import Path

import pytest

from bench.hermes_trial import practice
from bench.hermes_trial.fake_model import TASKS, FakeModel
from bench.hermes_trial.practice import PRACTICES, Outcome, check, report


def outcome(name: str = "no-loss", verdict: str = "PASS", exit_code: int = 0) -> Outcome:
    planned = next(planned for planned in PRACTICES if planned.name == name)
    model = FakeModel({"old": planned.old, "new": planned.new})
    for task in TASKS:
        model.runs["old", task], model.runs["new", task] = 2, 1
        model.solved["old", task], model.solved["new", task] = 2, 1
    records = [{"task": task, "outcome": "pass"} for task in TASKS]
    runs = [
        {"arm": arm, "version": version, "records": [dict(record) for record in records]}
        for arm, version in (("baseline", "old"), ("baseline", "old"), ("candidate", "new"))
    ]
    text = f"text\nVERDICT: {verdict} (exit {exit_code})\n"
    return Outcome(planned, exit_code, text, runs, model)


def test_a_run_as_planned_has_no_problem() -> None:
    good = outcome()
    assert check(good) == []
    assert "| 99%, 34 of 34 | 99%, 17 of 17 | PASS | PASS | 3 | yes |" in report([good])


def test_the_wrong_verdict_is_a_problem() -> None:
    assert "PASS, exit 0, and not BLOCK, exit 1" in check(outcome("loss"))[0]
    assert check(outcome("loss", "BLOCK", 1)) == []


def test_a_wrong_version_a_lost_task_and_a_refusal_are_problems() -> None:
    bad = outcome()
    bad.launches[2]["version"] = "old"
    bad.model.runs["new", "search_count"] -= 1
    bad.model.refused.append("Refused: no task asks this")
    bad.problems = check(bad)
    assert "a launch ran the wrong version" in bad.problems
    assert "new: not every task ran 1 times: ['search_count']" in report([bad])
    assert "something unexpected: Refused: no task asks this" in report([bad])
    assert "| no |" in report([bad])


def test_a_solved_task_that_is_graded_as_wrong_is_a_problem() -> None:
    bad = outcome()
    bad.launches[0]["records"][0]["outcome"] = "fail"
    assert check(bad) == [f"old: solved, but graded as wrong: {[next(iter(TASKS))]}"]


def test_an_empty_account_must_be_noticed_in_the_middle_of_a_task() -> None:
    empty = outcome("no-credit", "ERROR", 3)
    assert len(check(empty)) == 2
    empty.last_words = "5 of 17 tasks got no grade. status 402: no credit left"
    record = empty.launches[-1]["records"][0]
    record["outcome"] = "error"
    assert "no task was refused in the middle" in check(empty)[0]
    record["tool_calls"] = ["terminal"]
    assert check(empty) == []


def test_the_practice_fails_if_a_run_ends_in_another_way(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    compare = tmp_path / "compare.sh"
    compare.write_text('#!/bin/sh\necho "VERDICT: PASS (exit 0)"\n')
    compare.chmod(0o755)
    monkeypatch.setattr(practice, "HERE", tmp_path)
    monkeypatch.setattr(practice, "PRACTICES", PRACTICES[:2])
    out = tmp_path / "out"
    assert practice.main(["--work", str(tmp_path), "--out", str(out)]) == 1
    text = (out / "report.md").read_text()
    assert "loss: PASS, exit 0, and not BLOCK, exit 1" in text
    assert "not every task ran 0 times" in text
