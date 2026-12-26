"""The relay must tell a provider that fails from a model that answers badly."""

from __future__ import annotations

import contextlib
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import Any

import pytest

from bench.hermes_trial import relay
from bench.hermes_trial.relay import (
    LONGEST_ANSWER,
    PATIENCE,
    SILENCE,
    Relay,
    Reply,
    sender,
    with_limit,
)

USAGE = {
    "prompt_tokens": 100,
    "completion_tokens": 5,
    "prompt_tokens_details": {"cached_tokens": 60},
}


def whole(**more: Any) -> bytes:
    choice = {"message": {"content": "Hello"}, "finish_reason": "stop"}
    return json.dumps({"model": "one", "choices": [choice], "usage": USAGE, **more}).encode()


def stream(*pieces: dict[str, Any]) -> bytes:
    return "".join(f"data: {json.dumps(piece)}\n\n" for piece in pieces).encode()


PIECES: tuple[dict[str, Any], ...] = (
    {"model": "one", "choices": [{"delta": {"content": "Hello"}, "finish_reason": None}]},
    {"model": "one", "choices": [{"delta": {}, "finish_reason": "stop"}]},
    {"model": "one", "choices": [], "usage": USAGE},
)
GOOD: Reply = (200, "application/json", whole())


def bad(status: int, text: str = "no") -> Reply:
    return status, "application/json", json.dumps({"error": {"message": text}}).encode()


class Provider:
    """Gives these replies in turn, and the last one for ever. Time passes only in its waits."""

    def __init__(self, *replies: Reply | OSError, retry_after: str = "", takes: float = 0) -> None:
        self.replies: list[Reply | OSError] = list(replies)
        self.retry_after = retry_after
        self.takes = takes
        self.now = 0.0
        self.waits: list[float] = []
        self.asked = 0
        self.relay = Relay(self.send, self.sleep, lambda: self.now)

    def send(self, path: str, body: bytes | None) -> tuple[Reply, str]:
        assert (path, body) == ("/chat/completions", b"{}")
        self.asked += 1
        self.now += self.takes
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, OSError):
            raise reply
        return reply, self.retry_after if reply[0] == 429 else ""

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds

    def chat(self, task: str = "a") -> Reply:
        return self.relay.chat(task, "/chat/completions", b"{}")


@pytest.mark.parametrize("body", [whole(), stream(*PIECES) + b"data: [DONE]\n\n"])
def test_a_good_reply_is_passed_on_and_counted(body: bytes) -> None:
    provider = Provider((200, "kind", body))
    assert provider.chat() == (200, "kind", body)
    assert provider.relay.tokens == {"input": 100, "cached": 60, "output": 5}
    assert provider.relay.answered_by == {"one": 1}
    assert not provider.relay.failed


@pytest.mark.parametrize(
    "trouble",
    [
        bad(408),
        bad(429),
        bad(503),
        ConnectionResetError("lost"),
        TimeoutError("late"),
        (200, "", stream(*PIECES[:1])),
        (200, "", stream(PIECES[0], {"error": {"message": "overloaded"}})),
        (200, "", stream({"choices": [{"delta": {}, "finish_reason": "error"}]})),
        (200, "", whole(choices=[{"error": {"code": 502}, "finish_reason": "stop"}])),
        (200, "", b"<html>a page</html>"),
        (200, "", b'{"error": {"message": "quota"}}'),
    ],
)
def test_a_provider_that_does_not_answer_is_asked_again(trouble: Reply | OSError) -> None:
    provider = Provider(trouble, trouble, GOOD)
    assert provider.chat() == GOOD
    assert provider.waits == [1.0, 2.0]
    assert (provider.relay.calls, len(provider.relay.failures)) == (3, 2)
    assert provider.relay.answered_by == {"one": 1}
    assert not provider.relay.failed


def test_an_empty_answer_is_an_answer() -> None:
    empty = whole(choices=[{"message": {"content": ""}, "finish_reason": "stop"}])
    provider = Provider((200, "", empty))
    assert provider.chat() == (200, "", empty)
    assert provider.asked == 1


@pytest.mark.parametrize(
    ("says", "waits"), [("7", 7.0), ("900", 60.0), ("tomorrow", 1.0), ("0", 1.0)]
)
def test_it_waits_as_long_as_the_provider_asks_but_not_for_ever(says: str, waits: float) -> None:
    provider = Provider(bad(429), GOOD, retry_after=says)
    provider.chat()
    assert provider.waits == [waits]


def test_it_gives_up_after_ten_minutes_and_notes_the_task() -> None:
    provider = Provider(bad(503, "overloaded"))
    assert provider.chat("a")[0] == 402
    assert 300 < provider.now <= PATIENCE
    assert "overloaded" in provider.relay.failed["a"]
    assert not provider.relay.stopped
    provider.replies = [GOOD]
    assert provider.chat("b") == GOOD
    assert list(provider.relay.failed) == ["a"]


def test_it_knows_how_long_a_task_waited_for_nothing() -> None:
    provider = Provider(bad(503), bad(503), GOOD, takes=10)
    provider.chat("a")
    assert provider.relay.lost("a") == 10 + 1 + 10 + 2  # without the time of the answer
    assert provider.relay.answered["a"] == 1
    seen: list[float] = []

    def look(path: str, body: bytes | None) -> tuple[Reply, str]:
        provider.now += 100
        seen.append(provider.relay.lost("a"))
        return GOOD, ""

    provider.relay.send = look
    provider.chat("a")
    assert (seen, provider.relay.lost("a")) == ([23 + 100], 23)


def test_a_silent_connection_is_tried_again_but_not_often() -> None:
    provider = Provider(TimeoutError("late"), GOOD, takes=SILENCE)
    assert provider.chat() == GOOD
    provider = Provider(TimeoutError("late"), takes=SILENCE)
    provider.chat()
    assert provider.asked == 3
    assert provider.now < 900  # after this time hermes-agent stops waiting for the relay


@pytest.mark.parametrize("status", [401, 402, 403])
def test_a_refusal_of_the_account_stops_everything(status: int) -> None:
    provider = Provider(bad(status, "no credit left"), GOOD)
    assert provider.chat("a")[0] == status
    assert provider.chat("b")[0] == 402
    assert provider.asked == 1
    assert "no credit left" in provider.relay.stopped
    assert set(provider.relay.failed) == {"a", "b"}


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (400, "You have reached your specified workspace API usage limits."),
        (400, "Your credit balance is too low"),
        (429, "enforced_spend_limit_reached"),
        (429, "insufficient_quota"),
    ],
)
def test_money_that_is_used_up_stops_everything_whatever_the_status(status: int, text: str) -> None:
    provider = Provider(bad(status, text), GOOD)
    assert provider.chat("a")[0] == status
    assert provider.chat("b")[0] == 402
    assert (provider.asked, provider.waits) == (1, [])
    assert text in provider.relay.stopped


def test_a_request_that_the_agent_can_correct_goes_back_to_it() -> None:
    provider = Provider(bad(400, "unknown setting"), GOOD)
    assert provider.chat() == bad(400, "unknown setting")
    assert "unknown setting" in provider.relay.failed["a"]
    assert provider.chat() == GOOD
    assert not provider.relay.failed


@contextmanager
def raw_server(answer: Callable[[socket.socket], None]) -> Generator[str, None, None]:
    """A provider that writes what it likes to one connection."""

    def serve() -> None:
        connection, _ = listener.accept()
        with connection, contextlib.suppress(OSError):
            asked = b""
            while not asked.endswith(b"{}"):  # with unread data, closing would reset the connection
                asked += connection.recv(65536)
            answer(connection)

    with socket.create_server(("127.0.0.1", 0)) as listener:
        thread = threading.Thread(target=serve)
        thread.start()
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        thread.join()


@pytest.mark.parametrize(
    ("own", "sent"),
    [
        ({}, LONGEST_ANSWER),
        ({"max_tokens": 65536}, LONGEST_ANSWER),
        ({"max_completion_tokens": 131072, "max_tokens": None}, LONGEST_ANSWER),
        ({"max_tokens": 5}, 5),
    ],
)
def test_no_call_asks_for_a_longer_answer(own: dict[str, Any], sent: int) -> None:
    body = with_limit(json.dumps({"model": "one", **own}).encode())
    assert json.loads(body) == {"model": "one", "max_completion_tokens": sent}


def test_a_request_that_is_no_object_is_left_alone() -> None:
    assert (with_limit(b"[1]"), with_limit(b"not json")) == (b"[1]", b"not json")


def test_an_old_call_does_not_mark_a_task_that_went_on() -> None:
    provider = Provider(bad(400, "too late"))

    def slow(path: str, body: bytes | None) -> tuple[Reply, str]:
        provider.relay.send = provider.send
        provider.replies = [GOOD, bad(400, "too late")]
        assert provider.chat("a") == GOOD  # the agent asked again while this one was open
        return provider.send(path, body)

    provider.relay.send = slow
    assert provider.chat("a") == bad(400, "too late")
    assert not provider.relay.failed
    assert provider.chat("a") == bad(400, "too late")
    assert list(provider.relay.failed) == ["a"]


def test_a_refusal_that_breaks_off_is_still_a_refusal() -> None:
    def answer(connection: socket.socket) -> None:
        connection.sendall(b"HTTP/1.1 503 No\r\nContent-Length: 500\r\n\r\nshort")

    with raw_server(answer) as url:
        (status, _, body), _ = sender(url, "key")("/chat/completions", b"{}")
    assert (status, body) == (503, b"short")


def test_signs_of_life_do_not_replace_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(relay, "PATIENCE", 0.3)

    def answer(connection: socket.socket) -> None:
        connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n")
        for _ in range(100):
            connection.sendall(b": still working\n\n")
            time.sleep(0.05)

    with raw_server(answer) as url, pytest.raises(TimeoutError, match="did not end"):
        sender(url, "key")("/chat/completions", b"{}")


def test_it_passes_requests_on_over_http_and_keeps_the_key() -> None:
    seen: list[tuple[str, str | None]] = []

    def send(path: str, body: bytes | None) -> tuple[Reply, str]:
        seen.append((path, None if body is None else body.decode()))
        return GOOD, ""

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with Relay(send).serve() as url:
        for path, data in (("v1/chat/completions", b"{}"), ("v1/models", None)):
            with opener.open(f"{url}/task/{path}", data=data, timeout=10) as reply:
                assert reply.read() == GOOD[2]
        for path, data in (("api/show", b"{}"), ("api/tags", None)):
            with pytest.raises(urllib.error.HTTPError, match="404"):
                opener.open(f"{url}/task/{path}", data=data, timeout=10)
        real = sender(f"{url}/task/v1", "key")
        assert real("/chat/completions", b"{}") == (GOOD, "")
        assert real("/unknown", b"{}")[0][0] == 404
    limited = json.dumps({"max_completion_tokens": LONGEST_ANSWER})
    assert seen == [
        ("/chat/completions", limited),
        ("/models", None),
        ("/chat/completions", limited),
    ]
    with pytest.raises(OSError):
        real("/chat/completions", b"{}")
