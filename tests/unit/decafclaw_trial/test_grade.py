"""grade.py against a small stand-in for decafclaw's evaluation."""

from __future__ import annotations

import asyncio
import csv
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from arci.suite_stats import default_max_errored_pairs
from bench.decafclaw_trial import grade

HTTPX = """
class TransportError(Exception):
    pass
class Response:
    def __init__(self, body):
        self.body = body
    def json(self):
        return self.body
"""
PACKAGE = {
    "__init__.py": "",
    "config.py": """
        import os
        from types import SimpleNamespace
        assert os.environ["DECACLAW_LOAD_DOTENV"] == "0"
        assert not os.listdir(os.environ["DATA_HOME"])
        def load_config():
            return SimpleNamespace(default_model="default")
    """,
    "llm/__init__.py": """
        def init_providers(config):
            config.ready = True
    """,
    "eval/__init__.py": "",
    "eval/tool_choice/__init__.py": "",
    "eval/tool_choice/case.py": """
        import json
        from types import SimpleNamespace
        def load_cases(path):
            return [SimpleNamespace(**case) for case in json.loads(path.read_text())]
    """,
    "eval/tool_choice/loadout.py": """
        def build_full_tool_loadout(config):
            return [{"function": {"name": name}} for name in ("read", "write")]
    """,
    "eval/tool_choice/runner.py": """
        import httpx
        from types import SimpleNamespace
        NO_TOOL = "<no_tool>"
        async def call_llm(config, messages, tools=None, model_name=None):
            assert config.ready and model_name == "default"
            tool = messages[1]["content"]
            if tool == "broken":
                raise ValueError("a fault in the code")
            message = {"content": None, "tool_calls": [{"function": {"name": tool}}]}
            if tool in (NO_TOOL, "nothing"):
                message = {"content": "Hello!" if tool == NO_TOOL else "", "tool_calls": None}
            body = {"model": "one", "choices": [{"message": message, "finish_reason": "stop"}]}
            message = httpx.Response(body).json()["choices"][0]["message"]
            len(message.get("tool_calls", []))  # as decafclaw does, which fails on None
            usage = {"prompt_tokens": 100, "cached_tokens": 60, "completion_tokens": 5}
            return {**message, "finish_reason": "stop", "usage": usage}
        async def run_cases(cases, *, model, config, tool_loadout, concurrency):
            results = []
            for case in cases:
                messages = [{"role": "system"}, {"role": "user", "content": case.picks}]
                try:
                    reply = await call_llm(config, messages, tools=tool_loadout, model_name=model)
                except Exception:
                    results.append(SimpleNamespace(case=case, passed=False, rep_picks=[]))
                    continue
                calls = reply.get("tool_calls")
                pick = calls[0]["function"]["name"] if calls else NO_TOOL
                passed = pick == case.expected
                results.append(SimpleNamespace(case=case, passed=passed, rep_picks=[pick]))
            return results
    """,
}


@pytest.fixture
def source(tmp_path: Path) -> Path:
    for name, text in PACKAGE.items():
        path = tmp_path / "old" / "src" / "decafclaw" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(line[8:] for line in text.splitlines()) + "\n")
    (tmp_path / "old" / "src" / "httpx.py").write_text(HTTPX)
    return tmp_path / "old"


def run(
    source: Path, cases: list[tuple[str, str, str]], *options: str, **environment: str
) -> tuple[subprocess.CompletedProcess[str], Path]:
    listed = source.parent / "cases.json"
    listed.write_text(
        json.dumps([{"name": n, "expected": e, "picks": p, "scenario": p} for n, e, p in cases])
    )
    out = source.parent / "out.csv"
    done = subprocess.run(
        [
            sys.executable,
            grade.__file__,
            "--source",
            source,
            "--cases",
            listed,
            "--out",
            out,
            *options,
        ],
        env={"PATH": os.environ["PATH"], **environment},
        capture_output=True,
        text=True,
        check=False,
    )
    return done, out


def test_every_case_is_graded_and_the_launch_says_what_it_did(source: Path) -> None:
    done, out = run(
        source,
        [
            ("right", "read", "read"),
            ("wrong", "read", "write"),
            ("words", "<no_tool>", "<no_tool>"),
            ("words instead", "read", "<no_tool>"),
            ("nothing", "<no_tool>", "nothing"),
        ],
        DATA_HOME="/a/real/agent",
        DECACLAW_LOAD_DOTENV="1",
        LLM_URL="https://user:secret@example.com:8000/v1",
        LLM_MODEL="wanted",
    )
    assert done.returncode == 0, done.stderr
    with out.open(newline="") as stream:
        rows = {row["task_id"]: row["outcome"] for row in csv.DictReader(stream)}
    assert rows == {
        "right": "pass",
        "wrong": "fail",
        "words": "pass",
        "words instead": "fail",
        "nothing": "fail",
    }
    note = json.loads(done.stdout.partition("\n")[0])
    assert len(note.pop("sent")) == 1
    assert note == {
        "source": str(source),
        "model": "wanted",
        "address": "example.com/v1",
        "answered_by": {"one": 5},
        "tools": 2,
        "calls": 5,
        "failed_calls": 0,
        "unusable_replies": 1,
        "tokens": {"input": 500, "cached": 300, "output": 25},
    }
    assert "secret" not in done.stdout + done.stderr


def test_an_error_is_not_a_wrong_answer() -> None:
    lost = SimpleNamespace(rep_picks=[], passed=False)
    assert grade.outcome(lost) == "error"


def test_the_first_look_makes_only_the_calls_that_it_is_asked_for(source: Path) -> None:
    cases = [("a", "read", "read"), ("b", "read", "read"), ("c", "read", "write")]
    done, _ = run(source, cases, "--only", "a", "--only", "c")
    assert [json.loads(line).get("task_id") for line in done.stdout.splitlines()] == [
        None,
        "a",
        "c",
    ]


def test_a_version_that_gets_too_little_right_gives_no_result(source: Path) -> None:
    cases = [("a", "read", "read"), ("b", "read", "write"), ("c", "read", "nothing")]
    done, out = run(source, cases, "--at-least", "2")
    assert "Only 1 of 3 picks are right" in done.stderr
    assert not out.exists()
    done, out = run(source, cases, "--at-least", "1")
    assert out.exists()


def test_an_old_result_is_noticed_before_the_first_call(source: Path) -> None:
    (source.parent / "out.csv").write_text("kept")
    done, out = run(source, [("a", "read", "read")])
    assert (done.stdout, out.read_text()) == ("", "kept")
    assert "exists" in done.stderr


@pytest.mark.parametrize(
    ("cases", "message"),
    [
        ([("a", "read", "read"), ("b", "read", "broken")], "ValueError: a fault in the code"),
        ([("a", "fly", "read")], r"did not load: ['fly']"),
        ([("a", "read", "read"), ("a", "write", "write")], "two with one name"),
        ([], "no cases"),
    ],
)
def test_a_run_that_cannot_be_graded_writes_no_result(
    source: Path, cases: list[tuple[str, str, str]], message: str
) -> None:
    done, out = run(source, cases)
    assert done.returncode != 0
    assert message in done.stderr
    assert not out.exists()


def test_another_decafclaw_is_refused(source: Path, tmp_path: Path) -> None:
    (source / "src" / "decafclaw").rename(tmp_path / "decafclaw")
    done, out = run(source, [("a", "read", "read")], PYTHONPATH=str(tmp_path))
    assert "and not from" in done.stderr
    assert not out.exists()


class Failure(Exception):
    def __init__(self, status: int, text: str = "", **headers: str) -> None:
        super().__init__(f"status {status}")
        self.response = SimpleNamespace(status_code=status, headers=headers, text=text)


GOOD = {"tool_calls": [{"function": {"name": "read"}}], "content": None}


class Clock:
    """Time that passes only when the model sleeps, or when a call takes long."""

    def __init__(self) -> None:
        self.now = 0.0
        self.waits: list[float] = []

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


def model_of(*replies: Any, each_takes: float = 0) -> tuple[grade.Model, Clock]:
    """A model that gives these replies in turn, and the last one for ever."""
    clock = Clock()
    left = list(replies)

    async def reply(*_: object, **__: object) -> dict[str, Any]:
        clock.now += each_takes
        answer = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return grade.Model(reply, (ConnectionError,), clock.sleep, lambda: clock.now), clock


def ask(model: grade.Model) -> dict[str, Any] | Exception:
    try:
        return asyncio.run(model(None, [{"content": "prompt"}], tools=[]))
    except Exception as error:
        return error


@pytest.mark.parametrize(
    "passing",
    [
        Failure(408),
        Failure(429),
        Failure(503),
        ConnectionError("lost"),
        grade.NoAnswer("no choices"),
        json.JSONDecodeError("a page and no answer", "", 0),
        {"tool_calls": None, "content": "half an ans", "finish_reason": "error"},
    ],
)
def test_a_provider_that_does_not_answer_is_asked_again(passing: Any) -> None:
    model, clock = model_of(passing, passing, GOOD)
    assert ask(model) == GOOD
    assert (model.calls, clock.waits, len(model.failures)) == (3, [1.0, 2.0], 2)


@pytest.mark.parametrize(
    "reply",
    [
        {"tool_calls": None, "content": None, "finish_reason": "stop"},
        {"tool_calls": [], "content": " \n", "finish_reason": "stop"},
        {"tool_calls": None, "content": "Let me think about", "finish_reason": "length"},
        {"tool_calls": None, "content": "I", "finish_reason": "content_filter"},
        {"tool_calls": [{"function": {"name": ""}}, {}], "content": "", "finish_reason": "stop"},
    ],
)
def test_nothing_usable_is_a_wrong_answer_and_is_not_asked_again(reply: dict[str, Any]) -> None:
    model, _ = model_of(reply, GOOD)
    answer = ask(model)
    assert isinstance(answer, dict)
    assert answer["tool_calls"] == [{"function": {"name": grade.UNUSABLE}}]
    assert (model.calls, model.unusable, model.failures) == (1, 1, [])


@pytest.mark.parametrize(
    "reply",
    [
        {"tool_calls": None, "content": "Hello!", "finish_reason": "stop"},
        {**GOOD, "finish_reason": "length"},
    ],
)
def test_words_and_a_named_tool_are_left_as_they_are(reply: dict[str, Any]) -> None:
    model, _ = model_of(reply)
    assert ask(model) == reply
    assert model.unusable == 0


def test_a_reply_that_decafclaw_cannot_read_is_tidied() -> None:
    words = {"content": "Hello!", "tool_calls": None}
    assert grade.tidy({"choices": [{"message": words}]}) == {
        "choices": [{"message": {"content": "Hello!"}}]
    }
    for body in ({"error": {"message": "over the limit"}}, {"choices": []}, ["over the limit"]):
        with pytest.raises(grade.NoAnswer):
            grade.tidy(body)


def test_it_waits_as_long_as_the_provider_asks_but_not_for_ever() -> None:
    asked = [{"retry-after": "7"}, {"retry-after": "900"}, {"retry-after": "tomorrow"}]
    model, clock = model_of(*(Failure(429, **headers) for headers in asked), GOOD)
    assert ask(model) == GOOD
    assert clock.waits == [7.0, 60.0, 4.0]


def test_an_outage_of_some_minutes_costs_nothing() -> None:
    model, clock = model_of(*[Failure(503)] * 12, GOOD)
    assert ask(model) == GOOD
    assert 300 < clock.now < grade.PATIENCE


def test_a_case_is_given_up_after_ten_minutes_and_the_launch_after_six_such_cases() -> None:
    model, clock = model_of(Failure(503, "overloaded"))
    for _ in range(grade.MOST_ERRORS):
        clock.now = 0
        assert isinstance(ask(model), Failure)
        assert clock.now <= grade.PATIENCE
        assert not model.stopped
    clock.now = 0
    assert isinstance(ask(model), Failure)
    assert f"{grade.MOST_ERRORS + 1} cases got no answer" in model.stopped
    assert "overloaded" in model.stopped
    calls = model.calls
    assert isinstance(ask(model), grade.Stopped)
    assert model.calls == calls


def test_a_call_that_always_times_out_is_not_repeated_often() -> None:
    model, _ = model_of(ConnectionError("no answer in time"), each_takes=300)
    assert isinstance(ask(model), ConnectionError)
    assert model.calls == 2


@pytest.mark.parametrize("error", [*map(Failure, (301, 400, 401, 402, 404)), TypeError("a fault")])
def test_a_refusal_or_a_fault_stops_the_launch(error: Exception) -> None:
    model, clock = model_of(error, GOOD)
    assert ask(model) is error
    assert isinstance(ask(model), grade.Stopped)
    assert (model.calls, clock.waits) == (1, [])


def test_the_reason_of_the_provider_is_kept() -> None:
    model, _ = model_of(Failure(400, "at most 128 tools"))
    ask(model)
    assert "at most 128 tools" in model.stopped


def test_a_launch_stops_at_the_number_of_errors_that_arci_does_not_allow() -> None:
    assert default_max_errored_pairs(72, 6) == grade.MOST_ERRORS
