"""The practice must notice a run that did not do what it should."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bench.decafclaw_trial.fake_model import FakeModel
from bench.decafclaw_trial.practice import CASES, PRACTICES, Outcome, check, launches, report

WORK = Path("/work")


def outcome(name: str = "no-loss", verdict: str = "PASS", exit_code: int = 0) -> Outcome:
    practice = next(practice for practice in PRACTICES if practice.name == name)
    model = FakeModel({}, {"old": practice.old, "new": practice.new})
    model.requests.update(old=2 * CASES, new=CASES)
    model.characters.update(old=2 * CASES * 1000, new=CASES * 900)
    runs = [
        {"arm": "baseline", "round": "discovery", "source": "/work/old", "sent": ["a"]},
        {"arm": "baseline", "round": "round-001", "source": "/work/old", "sent": ["a"]},
        {"arm": "candidate", "round": "round-001", "source": "/work/new", "sent": ["b"]},
    ]
    return Outcome(
        practice, exit_code, f"text\nVERDICT: {verdict} (exit {exit_code})\n", runs, model
    )


def test_a_run_as_planned_has_no_problem() -> None:
    good = outcome()
    assert check(good, WORK) == []
    text = report([good])
    assert "| 90% | 90% | PASS | PASS | 3 | yes |" in text
    assert "| old | 1,000 |" in text


def test_the_wrong_verdict_is_a_problem() -> None:
    assert "PASS, exit 0, and not BLOCK, exit 1" in check(outcome("loss"), WORK)[0]
    assert check(outcome("loss", "BLOCK", 1), WORK) == []


@pytest.mark.parametrize("sent", [["a"], ["b", "c"], []])
def test_the_same_or_a_changing_prompt_is_a_problem(sent: list[str]) -> None:
    bad = outcome()
    bad.launches[-1]["sent"] = sent
    assert "its own prompt and tools" in check(bad, WORK)[0]


def test_the_wrong_source_a_lost_call_and_a_refusal_are_problems() -> None:
    bad = outcome()
    bad.launches[1]["source"] = "/work/new"
    bad.model.requests["new"] -= 1
    bad.model.refused.append("Refused: no case sends this text")
    bad.problems = check(bad, WORK)
    assert len(bad.problems) == 3
    assert "| no |" in report([bad])
    assert "no case sends this text" in report([bad])


def test_the_launches_are_read_from_the_campaign(tmp_path: Path) -> None:
    for place in ("discovery/baseline", "round-001/baseline", "round-001/candidate"):
        log = tmp_path / f"{place}.stdout"
        log.parent.mkdir(exist_ok=True)
        log.write_text(json.dumps({"sent": [place]}) + "\n" + json.dumps({"task_id": "a"}) + "\n")
    (tmp_path / "round-001" / "baseline.stdout").write_text("")
    assert [(run["round"], run["arm"]) for run in launches(tmp_path)] == [
        ("discovery", "baseline"),
        ("round-001", "candidate"),
    ]
