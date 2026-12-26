"""The fake model must tell the versions and the tasks apart, and refuse anything else."""

from __future__ import annotations

import json
from typing import Any

import pytest

from bench.hermes_trial.fake_model import MARKS, TASKS, FakeModel

NAMES = sorted({name for task in TASKS.values() for name, _ in task.steps})


def request(version: str, task: str, done: int = 0, **more: Any) -> bytes:
    about = {name: MARKS[version] if name == "search_files" else "" for name in NAMES}
    asked = f"Task: {TASKS[task].asks} on port 8123"
    answers = [{"role": "assistant"}, {"role": "tool"}] * done
    tools = [
        {"type": "function", "function": {"name": n, "description": d}} for n, d in about.items()
    ]
    messages = [{"role": "system", "content": ""}, {"role": "user", "content": asked}, *answers]
    return json.dumps({"model": "fake", "tools": tools, "messages": messages, **more}).encode()


def message(reply: tuple[int, str, bytes]) -> dict[str, Any]:
    assert reply[0] == 200, reply
    return json.loads(reply[2])["choices"][0]["message"]


@pytest.mark.parametrize("task", TASKS)
def test_it_makes_the_steps_of_a_task_in_turn_and_then_answers(task: str) -> None:
    fake = FakeModel({"old": 1.0, "new": 1.0})
    for number, (name, _) in enumerate(TASKS[task].steps):
        call = message(fake.reply(request("new", task, number)))["tool_calls"][0]["function"]
        assert call["name"] == name
        assert "PORT" not in call["arguments"]
        json.loads(call["arguments"])
    assert message(fake.reply(request("new", task, len(TASKS[task].steps))))["content"]
    assert fake.runs == {("new", task): 1}


def test_each_version_gets_its_own_rate() -> None:
    fake = FakeModel({"old": 1.0, "new": 0.0})
    assert "tool_calls" in message(fake.reply(request("old", "search_count")))
    assert "tool_calls" not in message(fake.reply(request("new", "search_count")))


def test_a_stream_ends_as_a_provider_ends_it() -> None:
    fake = FakeModel({"old": 1.0, "new": 1.0})
    status, kind, body = fake.reply(request("old", "search_count", stream=True))
    assert (status, kind) == (200, "text/event-stream")
    lines = [line.removeprefix("data: ") for line in body.decode().split("\n\n") if line]
    assert lines[-1] == "[DONE]"
    assert json.loads(lines[1])["choices"][0]["finish_reason"] == "tool_calls"


@pytest.mark.parametrize(
    "body",
    [
        request("old", "search_count").replace(MARKS["old"].encode(), b"another"),
        request("old", "search_count").replace(b"TODO(tek)", b"another"),
        request("old", "search_count").replace(b"search_files", b"another"),
        b"no json",
    ],
    ids=["no version", "no task", "no tool", "no json"],
)
def test_an_unexpected_request_is_refused_and_noted(body: bytes) -> None:
    fake = FakeModel({"old": 1.0, "new": 1.0})
    assert fake.reply(body)[0] == 400
    assert len(fake.refused) == 1


def test_the_account_runs_out_in_the_middle_of_a_task_and_stays_empty() -> None:
    fake = FakeModel({"old": 1.0, "new": 1.0}, limit=1)
    first, second = (request("old", "search_count", done) for done in (0, 1))
    assert [fake.reply(body)[0] for body in (first, first, second)] == [200, 200, 402]
    assert [fake.reply(body)[0] for body in (first, second)] == [402, 402]


def test_the_account_is_not_empty_before_the_limit() -> None:
    fake = FakeModel({"old": 1.0, "new": 1.0}, limit=2)
    second = request("old", "search_count", 1)
    assert [fake.reply(second)[0] for _ in range(3)] == [200, 200, 402]
