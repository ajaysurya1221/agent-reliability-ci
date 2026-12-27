"""The later ways to judge: both orders count, and no grade lands at the wrong side."""

from __future__ import annotations

import csv
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from bench.decafclaw_history import judge_more, report
from bench.decafclaw_history.judge import NO_TOOL, UNUSABLE
from bench.decafclaw_history.judge_more import Work, better, make_long_key, pairs

TOOLS = {"look": "Looks.\nIn detail.", "send": "Sends."}


class Judge:
    """Likes `send` best. With `first`, it always prefers the one that it reads first."""

    def __init__(self, first: bool = False) -> None:
        self.first = first
        self.seen: list[tuple[Mapping[str, Any], Mapping[str, Any]]] = []

    def __call__(self, state: Mapping[str, Any], questions: Mapping[str, Any]) -> dict[str, Any]:
        self.seen.append((state, questions))
        return {name: self.answer(question) for name, question in questions.items()}

    def answer(self, question: Mapping[str, Any]) -> dict[str, Any]:
        said = question["instructions"]
        if question["type"] == "noul":
            return {"noul": 0.9 if "`send`" in said else 0.1}
        if "Agent One" not in said:
            return {"choice": "send"}
        one, two = said.split("Agent One")[1].split("Agent Two")
        chances = {"one": 0.1, "two": 0.1, "equal": 0.1}
        if "`send`" in one + two:
            chances["one" if self.first or "`send`" in one else "two"] = 0.8
        else:
            chances["equal"] = 0.8
        return {"probabilities": chances}


def test_the_better_one_in_both_orders() -> None:
    old = {"a": "send", "b": "look", "c": "look", "d": UNUSABLE, "e": "look", "f": UNUSABLE}
    new = {"a": "look", "b": "send", "c": "look", "d": "look", "e": NO_TOOL, "f": UNUSABLE}
    messages = {case: f"Message {case}" for case in old}
    asked = Judge()
    before, after = pairs(asked, old, new, messages, TOOLS)
    assert [case for case, right in before.items() if not right] == ["b", "d"]
    assert [case for case, right in after.items() if not right] == ["a"]
    ((state, questions),) = asked.seen
    assert (state, len(questions)) == ({"tools": TOOLS}, 6)  # a, b and e, in both orders
    there, back = (questions[q]["instructions"] for q in ("q0", "q0-back"))
    assert "Agent One called the tool `send` first. Agent Two called the tool `look`" in there
    assert "Agent One called the tool `look` first. Agent Two called the tool `send`" in back
    assert "Agent Two answered in words and called no tool" in questions["q4"]["instructions"]


def test_the_order_alone_decides_nothing() -> None:
    old, new = {"a": "send"}, {"a": "look"}
    there, back = {"one": 0.8, "two": 0.1, "equal": 0.1}, {"one": 0.1, "two": 0.6, "equal": 0.3}
    assert better(there, back) == "old"
    # It prefers the first one both times, and only a little more often the new one.
    there, back = {"one": 0.6, "two": 0.3, "equal": 0.1}, {"one": 0.7, "two": 0.2, "equal": 0.1}
    assert better(there, back) == "new"
    assert pairs(Judge(first=True), old, new, {"a": "Hi"}, TOOLS)[0] == {"a": True}


def test_nothing_to_ask() -> None:
    asked = Judge()
    assert pairs(asked, {"a": "look"}, {"a": "look"}, {"a": "Hi"}, TOOLS) == (
        {"a": True},
        {"a": True},
    )
    assert asked.seen == []


def test_the_long_key_has_the_full_descriptions() -> None:
    asked = Judge()
    messages = {f"case-{n:02}": f"Message {n}" for n in range(30)}
    assert make_long_key(asked, messages, TOOLS) == dict.fromkeys(messages, "send")
    assert [(state, len(questions)) for state, questions in asked.seen] == [
        ({"tools": TOOLS}, 24),
        ({"tools": TOOLS}, 6),
    ]
    criteria = asked.seen[0][1]["q0"]["criteria"]
    assert criteria == {"look": None, "send": None, "no_tool": None}


@pytest.fixture
def samples(tmp_path: Path) -> Path:
    """The old version picks the right `send`. The new one and the larger model pick `look`."""
    folder = tmp_path / "samples"
    names = ("999a09cd", "999a09cd-sonnet")
    for name in names:
        cases = folder / name / "new-source" / "evals" / "tool_choice"
        cases.mkdir(parents=True)
        cases.joinpath("a.yaml").write_text(
            "".join(f"- {{name: c{n:02}, scenario: Hello}}\n" for n in range(12))
        )
        (folder / name / "new-tools.json").write_text(json.dumps(TOOLS))
        for number in range(1, 11):
            for version in ("old", "new") if name == "999a09cd" else ("new",):
                pick = "send" if version == "old" else "look"
                launch = folder / name / f"{number:03}-{version}"
                rows = [{"task_id": f"c{n:02}", "picked": [pick]} for n in range(12)]
                launch.with_suffix(".stdout").write_text("\n".join(map(json.dumps, rows)))
                outcome = "pass" if version == "old" else "fail"
                lines = [f"c{n:02},{outcome}" for n in range(12)]
                launch.with_suffix(".csv").write_text("\n".join(["task_id,outcome", *lines]))
    return folder


def test_all_ways_from_the_answers_to_the_table(
    samples: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "more"
    out.mkdir()
    newer, older = Judge(), Judge()
    # 30 launches with the older opinion, 10 pairs of the change and 10 of the switch.
    assert judge_more.run(Work(newer, older, samples, out), 2) == 50
    assert (len(newer.seen), len(older.seen)) == (1 + 10, 2 + 30)  # equal picks need no question
    with (out / "999a09cd" / "001-new.pair.csv").open(newline="") as stream:
        assert [row["outcome"] for row in csv.DictReader(stream)] == ["fail"] * 12
    assert not list(out.rglob("*.part"))
    assert judge_more.run(Work(newer, older, samples, out), 2) == 0
    (out / "999a09cd" / "003-new.older-opinion.csv").unlink()
    assert judge_more.run(Work(newer, older, samples, out), 2) == 1

    monkeypatch.setattr(report, "RESULTS", tmp_path / "results")
    (tmp_path / "runs").mkdir()
    report.main(["collect", str(tmp_path / "runs"), str(samples), str(out)])
    rows = {line.split("`")[1]: line for line in report.ways_table()[2:]}
    assert list(rows) == list(judge_more.WAYS) == list(report.MORE)
    # The switch has no loss, the change has 100 points, and every way sees both.
    assert rows["pair"] == "| `pair` | 2 |  |  | 0.0 | 2 | 0 | 0 |"
    for way in ("long-key", "older-opinion", "older-key"):
        assert rows[way] == f"| `{way}` | 2 | 100.0% | 100.0% | 0.0 | 2 | 0 | 0 |"


def test_a_sample_without_all_grades_is_left_out(
    samples: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "more"
    out.mkdir()
    judge_more.run(Work(Judge(), Judge(), samples, out), 2)
    for version in ("old", "new"):
        (out / "999a09cd" / f"004-{version}.pair.csv").unlink()
    monkeypatch.setattr(report, "RESULTS", tmp_path / "results")
    (tmp_path / "runs").mkdir()
    report.main(["collect", str(tmp_path / "runs"), str(samples), str(out)])
    counts = {line.split("`")[1]: line.split("|")[2].strip() for line in report.ways_table()[2:]}
    assert counts == {"pair": "1", "long-key": "2", "older-opinion": "2", "older-key": "2"}


def test_the_table_needs_the_later_grades(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    assert report.ways_table() == []
