"""The relay must send the same words, mark the common start, and lose nothing on the way."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from bench.decafclaw_history.relay import (
    LONGEST_ANSWER,
    VERSION,
    Answer,
    Refused,
    Relay,
    Reply,
    from_message,
    from_response,
    read_question,
    sender,
    to_completion,
    to_messages,
    to_responses,
)


def request(text: str = "Hello", **more: Any) -> dict[str, Any]:
    function = {"name": "look", "description": "Looks.", "parameters": {"type": "object"}}
    return {
        "model": "small",
        "messages": [{"role": "system", "content": "Be kind."}, {"role": "user", "content": text}],
        "tools": [{"type": "function", "function": function}],
        **more,
    }


def reply(*content: dict[str, Any], stop: str = "end_turn") -> dict[str, Any]:
    return {
        "id": "msg_1",
        "model": "small-1",
        "content": list(content),
        "stop_reason": stop,
        "usage": {
            "input_tokens": 3,
            "cache_creation_input_tokens": 20,
            "cache_read_input_tokens": 100,
            "output_tokens": 7,
        },
    }


def response(*output: dict[str, Any], **more: Any) -> dict[str, Any]:
    details = {"cached_tokens": 100, "cache_write_tokens": 20}
    usage = {"input_tokens": 123, "input_tokens_details": details, "output_tokens": 7}
    told = {"id": "resp_1", "model": "gpt-1", "status": "completed", "output": list(output)}
    return {**told, "usage": usage, **more}


CALL = {"type": "tool_use", "id": "toolu_1", "name": "look", "input": {"at": "ü"}}
THOUGHT = {"type": "thinking", "thinking": "", "signature": "x"}


def text(said: str) -> dict[str, Any]:
    return {"type": "text", "text": said}


def test_the_same_words_with_the_common_start_marked() -> None:
    assert to_messages(read_question(request("Hi"))) == {
        "model": "small",
        "max_tokens": LONGEST_ANSWER,
        "tools": [{"name": "look", "description": "Looks.", "input_schema": {"type": "object"}}],
        "system": [{"type": "text", "text": "Be kind.", "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": "Hi"}],
    }


def test_the_same_words_for_the_other_provider() -> None:
    marked = {"prompt_cache_breakpoint": {"mode": "explicit"}}
    system = [{"type": "input_text", "text": "Be kind.", **marked}]
    function = {"name": "look", "description": "Looks.", "parameters": {"type": "object"}}
    assert to_responses(read_question(request("Hi"))) == {
        "model": "small",
        "max_output_tokens": LONGEST_ANSWER,
        "store": False,
        "prompt_cache_options": {"mode": "explicit"},
        "tools": [{"type": "function", **function, "strict": False}],
        "input": [{"role": "system", "content": system}, {"role": "user", "content": "Hi"}],
    }


@pytest.mark.parametrize(
    "asked",
    [
        request(temperature=0),
        request(stream=True),
        request(messages=[{"role": "user", "content": "Hello"}]),
        request(messages=[*request()["messages"], {"role": "assistant", "content": "Hi"}]),
        request(tools=[{"function": {**request()["tools"][0]["function"], "strict": True}}]),
        request(tools=[{**request()["tools"][0], "strict": True}]),
        request(tools=[{**request()["tools"][0], "type": "custom"}]),
        request([{"type": "text", "text": "Hello"}]),  # pyright: ignore[reportArgumentType] - a list on purpose
    ],
)
def test_what_it_cannot_translate_is_refused(asked: dict[str, Any]) -> None:
    with pytest.raises(Refused):
        read_question(asked)
    status, body, _ = Relay(lambda _path, _body: pytest.fail("sent")).chat(
        json.dumps(asked).encode()
    )
    assert (status, b"Refused" in body) == (400, True)


def test_the_notes_of_decafclaw_stay_behind() -> None:
    tool = {**request()["tools"][0], "priority": "low", "prompt_guidelines": ["x"]}
    assert read_question(request(tools=[tool])) == read_question(request())


CALL_THERE = {"type": "function_call", "call_id": "c1", "name": "look", "arguments": '{"at": "ü"}'}
THOUGHT_THERE = {"type": "reasoning", "summary": []}


def words(said: str, kind: str = "output_text", name: str = "text") -> dict[str, Any]:
    return {"type": "message", "content": [{"type": kind, name: said}]}


@pytest.mark.parametrize(
    "came",
    [
        from_message({**reply(THOUGHT, text("I look."), CALL, stop="tool_use"), "model": "gpt-1"}),
        from_response(response(THOUGHT_THERE, words("I look."), CALL_THERE)),
    ],
)
def test_a_call_of_a_tool(came: Answer) -> None:
    assert len(came.said) == 2  # without the thinking
    answer = to_completion(came)
    choice = answer["choices"][0]
    assert choice["finish_reason"] == "tool_calls"
    assert choice["message"]["content"] == "I look."
    function = choice["message"]["tool_calls"][0]["function"]
    assert (function["name"], json.loads(function["arguments"])) == ("look", {"at": "ü"})
    assert answer["model"] == "gpt-1"
    assert answer["usage"]["prompt_tokens"] == 123
    assert answer["usage"]["prompt_tokens_details"] == {"cached_tokens": 100}
    assert answer["usage"]["completion_tokens"] == 7


@pytest.mark.parametrize(
    ("stop", "finish"),
    [("max_tokens", "length"), ("refusal", "content_filter"), ("new", "content_filter")],
)
def test_nothing_of_a_broken_answer_is_passed_on(stop: str, finish: str) -> None:
    answer = from_message(reply(THOUGHT, text("I will"), CALL, stop=stop))
    choice = to_completion(answer)["choices"][0]
    assert choice["finish_reason"] == finish
    assert choice["message"] == {"role": "assistant", "content": None}


def cut(reason: str) -> dict[str, Any]:
    more = {"status": "incomplete", "incomplete_details": {"reason": reason}}
    return response(words("I will"), CALL_THERE, **more)


@pytest.mark.parametrize(
    ("came", "stop", "finish"),
    [
        (cut("max_output_tokens"), "max_output_tokens", "length"),
        (cut("content_filter"), "content_filter", "content_filter"),
        (response(words("I won't", "refusal", "refusal")), "refusal", "content_filter"),
        (response(CALL_THERE, words("No.", "refusal", "refusal")), "refusal", "content_filter"),
        (response(status="incomplete", incomplete_details=None), "None", "content_filter"),
    ],
)
def test_nothing_of_a_broken_answer_there_either(
    came: dict[str, Any], stop: str, finish: str
) -> None:
    answer = from_response(came)
    choice = to_completion(answer)["choices"][0]
    assert (answer.stop, choice["finish_reason"]) == (stop, finish)
    assert choice["message"] == {"role": "assistant", "content": None}


@pytest.mark.parametrize("more", [{"status": "failed", "error": "x"}, {"status": "cancelled"}])
def test_trouble_at_the_provider_is_no_answer(more: dict[str, Any]) -> None:
    came = json.dumps(response(CALL_THERE, usage=None, **more)).encode()
    relay = Relay(lambda _path, _body: (200, came, ""))
    with relay.serve() as url:
        asked = json.dumps({**request(), "model": "gpt-1"}).encode()
        status, body, _ = post(url + "/chat/completions", asked)
    assert (status, more["status"].encode() in body) == (502, True)  # so decafclaw asks again
    assert (relay.answers, relay.stops) == ([], {})


def test_the_order_of_tools_and_calls_stays() -> None:
    function = {"name": "send", "description": "Sends.", "parameters": {"type": "object"}}
    two = request(tools=[*request()["tools"], {"type": "function", "function": function}])
    question = read_question(two)
    for body in (to_messages(question), to_responses(question)):
        assert [tool["name"] for tool in body["tools"]] == ["look", "send"]
    second = {**CALL, "id": "toolu_2", "name": "send"}
    second_there = {**CALL_THERE, "call_id": "c2", "name": "send"}
    for came in (
        from_message(reply(CALL, second, stop="tool_use")),
        from_response(response(CALL_THERE, second_there)),
    ):
        calls = to_completion(came)["choices"][0]["message"]["tool_calls"]
        assert [call["function"]["name"] for call in calls] == ["look", "send"]


def test_the_record_of_a_call_to_the_other_provider() -> None:
    came = response(THOUGHT_THERE, CALL_THERE)
    relay = Relay(lambda _path, _body: (200, json.dumps(came).encode(), ""))
    assert relay.chat(json.dumps({**request(), "model": "gpt-1"}).encode())[0] == 200
    assert relay.tokens == {"new": 3, "kept": 20, "cached": 100, "output": 7}
    assert relay.tools == {"look": "Looks."}
    assert (relay.answers[0]["usage"], relay.answers[0]["said"]) == (came["usage"], [CALL_THERE])
    plain = from_response(response(usage={"input_tokens": 5, "output_tokens": 1}))
    assert plain.tokens == {"new": 5, "kept": 0, "cached": 0, "output": 1}


@pytest.mark.parametrize(
    "came", [from_message(reply(THOUGHT, text("Hello!"))), from_response(response(words("Hello!")))]
)
def test_an_answer_in_words(came: Answer) -> None:
    choice = to_completion(came)["choices"][0]
    assert choice["finish_reason"] == "stop"
    assert choice["message"] == {"role": "assistant", "content": "Hello!"}


def test_the_first_call_goes_alone() -> None:
    running: list[str] = []
    seen: list[tuple[str, int]] = []
    lock = threading.Lock()

    def send(path: str, body: bytes) -> Reply:
        assert path == "/messages"
        said = json.loads(body)["messages"][0]["content"]
        with lock:
            running.append(said)
            seen.append((said, len(running)))
        time.sleep(0.05)
        with lock:
            running.remove(said)
        return 200, json.dumps(reply(text("Hi"))).encode(), ""

    relay = Relay(send)
    calls = [
        threading.Thread(target=relay.chat, args=(json.dumps(request(str(n))).encode(),))
        for n in range(6)
    ]
    for call in calls:
        call.start()
    for call in calls:
        call.join()
    assert (len(seen), seen[0][1], seen[1][1]) == (6, 1, 1)
    assert max(together for _, together in seen) > 1
    assert (relay.tokens["cached"], relay.stops) == (600, {"end_turn": 6})
    assert sorted(answer["asked"] for answer in relay.answers) == ["0", "1", "2", "3", "4", "5"]
    assert relay.answers[0]["said"] == [text("Hi")]


def test_after_a_failed_first_call_the_next_one_goes_alone_too() -> None:
    replies = [(529, b"{}", "3"), (200, json.dumps(reply(text("Hi"))).encode(), "")]
    relay = Relay(lambda _path, _body: replies.pop(0))
    body = json.dumps(request()).encode()
    assert relay.chat(body) == (529, b"{}", "3")
    assert relay.chat(body)[0] == 200


class Provider(BaseHTTPRequestHandler):
    seen: dict[str, str | None]

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        names = ("x-api-key", "anthropic-version", "Authorization")
        type(self).seen = {"path": self.path, **{name: self.headers[name] for name in names}}
        self.send_response(429)
        self.send_header("Retry-After", "7")
        self.end_headers()
        self.wfile.write(b'{"error": "slow down"}')

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def provider() -> Generator[str]:
    with HTTPServer(("127.0.0.1", 0), Provider) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
        server.shutdown()
        thread.join()


def post(url: str, body: bytes) -> tuple[int, bytes, str | None]:
    asked = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(asked, timeout=10) as answer:
            return answer.status, answer.read(), None
    except urllib.error.HTTPError as error:
        with error:
            return error.code, error.read(), error.headers["Retry-After"]


@pytest.mark.parametrize(
    ("model", "path", "key", "version", "bearer"),
    [
        ("claude-1", "/v1/messages", "secret", VERSION, None),
        ("gpt-1", "/v1/responses", None, None, "Bearer secret"),
    ],
)
def test_a_refusal_of_the_provider_comes_through(
    model: str, path: str, key: str | None, version: str | None, bearer: str | None
) -> None:
    body = json.dumps({**request(), "model": model}).encode()
    with provider() as upstream, Relay(sender(upstream, "secret")).serve() as url:
        answer = post(url + "/chat/completions", body)
    assert answer == (429, b'{"error": "slow down"}', "7")
    assert Provider.seen == {
        "path": path,
        "x-api-key": key,
        "anthropic-version": version,
        "Authorization": bearer,
    }


def test_a_lost_connection_can_be_tried_again() -> None:
    def send(_: str, __: bytes) -> Reply:
        raise ConnectionResetError("gone")

    with Relay(send).serve() as url:
        status, body, _ = post(url + "/chat/completions", json.dumps(request()).encode())
    assert (status, b"gone" in body) == (502, True)
