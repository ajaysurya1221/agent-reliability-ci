"""The judge must see the same for both versions, and its grades must land at the right case."""

from __future__ import annotations

import csv
import http.client
import io
import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from bench.decafclaw_history import judge
from bench.decafclaw_history.judge import NO_TOOL, UNUSABLE

TOOLS = {"look": "Looks.\nIn detail.", "send": "Sends."}
MESSAGES = {f"case-{n:02}": f"Message {n}" for n in range(10)}


class Asked:
    def __init__(self) -> None:
        self.seen: list[tuple[Mapping[str, Any], Mapping[str, Any]]] = []

    def __call__(self, state: Mapping[str, Any], questions: Mapping[str, Any]) -> dict[str, Any]:
        self.seen.append((state, questions))
        return {name: self.answer(question) for name, question in questions.items()}

    def answer(self, question: Mapping[str, Any]) -> dict[str, Any]:
        said = question["instructions"]
        if question["type"] == "choice":
            return {"choice": "no_tool" if "Message 3\n" in said else "look"}
        return {"noul": 0.5 if "`look`" in said else 0.49}


def test_the_key_sees_no_answer() -> None:
    asked = Asked()
    key = judge.make_key(asked, MESSAGES, TOOLS)
    assert key == {case: NO_TOOL if case == "case-03" else "look" for case in MESSAGES}
    assert [len(questions) for _, questions in asked.seen] == [8, 2]
    criteria = asked.seen[0][1]["q0"]["criteria"]
    assert criteria == {
        "look": "Looks.",
        "send": "Sends.",
        "no_tool": "Answer in words without a tool.",
    }


def test_the_opinion_on_each_answer() -> None:
    asked = Asked()
    picked = {"case-01": "look", "case-02": "send", "case-03": NO_TOOL, "case-04": UNUSABLE}
    said = judge.opinions(asked, picked, MESSAGES, TOOLS)
    assert said == {"case-01": 0.5, "case-02": 0.49, "case-03": 0.49, "case-04": 0.0}
    ((state, questions),) = asked.seen
    assert (state, len(questions)) == ({"tools": TOOLS}, 3)  # nothing usable is wrong anyway
    assert "Message 2\n" in questions["q1"]["instructions"]
    assert "called the tool `send` first" in questions["q1"]["instructions"]
    assert "answered in words and called no tool" in questions["q2"]["instructions"]
    assert judge.opinions(asked, {"case-04": UNUSABLE}, MESSAGES, TOOLS) == {"case-04": 0.0}


def test_the_grades_of_a_launch(tmp_path: Path) -> None:
    sample = tmp_path / "cb0e7dce-luna"
    sample.mkdir()
    launch = sample / "001-old.stdout"
    rows = [
        {"task_id": "case-01", "outcome": "fail", "expected": "send", "picked": ["look"]},
        {"task_id": "case-03", "outcome": "pass", "expected": "send", "picked": ["send", "look"]},
    ]
    launch.write_text("\n".join(['{"source": "x"}', *map(json.dumps, rows), '{"answer": {}}']))
    judge.key_file(sample).write_text(json.dumps({"case-01": "look", "case-03": NO_TOOL}))
    judge.judge(Asked(), launch, MESSAGES, TOOLS)
    with (sample / "001-old.judged.csv").open(newline="") as stream:
        assert list(csv.reader(stream)) == [
            ["task_id", "opinion", "key", "probability"],
            ["case-01", "pass", "pass", "0.5"],
            ["case-03", "fail", "fail", "0.49"],
        ]
    assert not list(sample.glob("*.part"))


class Sample:
    """The folder of a sample with some launches, ready for the judge."""

    def __init__(self, samples: Path, launches: int) -> None:
        self.folder = samples / "cb0e7dce-luna"
        cases = self.folder / "new-source" / "evals" / "tool_choice"
        cases.mkdir(parents=True)
        cases.joinpath("a.yaml").write_text("- {name: case-01, scenario: Hello}\n")
        self.folder.joinpath("new-tools.json").write_text(json.dumps(TOOLS))
        for number in range(1, launches + 1):
            for version in ("old", "new"):
                name = f"{number:03}-{version}"
                self.folder.joinpath(f"{name}.csv").write_text("task_id,outcome\ncase-01,pass\n")
                row = {"task_id": "case-01", "picked": ["look"]}
                self.folder.joinpath(f"{name}.stdout").write_text(json.dumps(row))

    @property
    def judged(self) -> int:
        return len(list(self.folder.glob("*.judged.csv")))


def test_it_goes_on_where_it_stopped(tmp_path: Path) -> None:
    sample, asked = Sample(tmp_path, 3), Asked()
    assert (judge.judge_all(asked, tmp_path, 2), sample.judged) == (6, 6)
    assert len(asked.seen) == 7  # the key once, then every launch
    (sample.folder / "002-old.judged.csv").unlink()
    assert (judge.judge_all(asked, tmp_path, 2), sample.judged, len(asked.seen)) == (1, 6, 8)


def test_the_first_failure_ends_it(tmp_path: Path) -> None:
    sample, asked = Sample(tmp_path, 50), Asked()

    def ask(state: Mapping[str, Any], questions: Mapping[str, Any]) -> dict[str, Any]:
        if len(asked.seen) > 2:
            raise SystemExit("the judge refused")
        return asked(state, questions)

    with pytest.raises(SystemExit, match="refused"):
        judge.judge_all(ask, tmp_path, 1)
    assert sample.judged == 2


class Service:
    """Answers one after the other: a status to fail with, an error, or the answer itself."""

    def __init__(self, *replies: int | Exception | None) -> None:
        self.replies = list(replies)

    def __call__(self, request: urllib.request.Request, timeout: float) -> io.BytesIO:
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if reply:
            raise urllib.error.HTTPError("", reply, "", Message(), io.BytesIO(b"why"))
        said = {"model": judge.MODEL, "answers": {"q0": 1}, "usage": {"input_tokens": 1_000_000}}
        return io.BytesIO(json.dumps(said).encode())


@pytest.fixture
def jev(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> judge.Jev:
    def sleep(_: float) -> None:
        pass

    monkeypatch.setattr(judge.time, "sleep", sleep)
    return judge.Jev("secret", 0.05, tmp_path / "judge-tokens.txt")


def test_passing_trouble_is_tried_again(monkeypatch: pytest.MonkeyPatch, jev: judge.Jev) -> None:
    trouble = Service(429, 504, http.client.IncompleteRead(b""), ConnectionResetError(), None)
    monkeypatch.setattr(judge.urllib.request, "urlopen", trouble)
    assert jev.ask({}, {"q0": {}}) == {"q0": 1}
    assert (jev.tokens, trouble.replies) == (1_000_000, [])


def test_a_refusal_is_not(monkeypatch: pytest.MonkeyPatch, jev: judge.Jev) -> None:
    monkeypatch.setattr(judge.urllib.request, "urlopen", Service(400, None))
    with pytest.raises(SystemExit, match="refused: 400 why"):
        jev.ask({}, {"q0": {}})


def test_the_limit_counts_all_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, jev: judge.Jev
) -> None:
    monkeypatch.setattr(judge.urllib.request, "urlopen", Service(None, None))
    for tokens in (1_000_000, 2_000_000):  # 0.042 dollars each
        jev.ask({}, {"q0": {}})
        # At once, because a process that is killed cannot do it at its end.
        assert (tmp_path / "judge-tokens.txt").read_text() == f"{tokens}\n"
    with pytest.raises(SystemExit, match=r"stopped at 0\.08 dollars"):
        jev.ask({}, {"q0": {}})
    Sample(tmp_path, 1)
    monkeypatch.setenv("TYPESAFE_API_KEY", "secret")
    with pytest.raises(SystemExit, match=r"stopped at 0\.08 dollars"):
        judge.main([str(tmp_path), "--at-most", "0.05"])
    assert (tmp_path / "judge-tokens.txt").read_text() == "2000000\n"


def test_one_key_for_all_samples_of_a_change(tmp_path: Path) -> None:
    names = ("cb0e7dce", "cb0e7dce-luna", "cb0e7dce-terra")
    assert {judge.key_file(tmp_path / name) for name in names} == {tmp_path / "cb0e7dce.key.json"}
