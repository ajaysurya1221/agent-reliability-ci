"""Stands between hermes-agent and the provider, so that a failed call is not read as a bad answer.

hermes-agent gives up on a provider after some attempts, and its evaluation then grades what is
there: a wrong answer. The relay asks again for as long as it makes sense, and notes for each task
whether the provider failed. It also counts the tokens. The agent is not given the key, but it could
look it up, because it runs as the same user.
"""

from __future__ import annotations

import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

PATIENCE = 600.0  # seconds to go on asking for one reply while the provider does not answer
SILENCE = 280.0  # seconds without a byte, so that a second attempt fits into the patience
LONGEST_ANSWER = 16_000  # tokens in one call, thinking included
LONGEST_WAIT = 60.0
# Some providers say with 400 or 429 that the money is used up. No later call can succeed then.
NO_MONEY = re.compile(r"usage limits|spend_limit|spending limit|credit balance|insufficient_quota")
Reply = tuple[int, str, bytes]  # status, content type, body
Send = Callable[[str, bytes | None], tuple[Reply, str]]  # also what "retry-after" says


def sender(url: str, key: str) -> Send:
    """Sends a request to the provider. A lost connection or a timeout raises OSError."""

    def send(path: str, body: bytes | None) -> tuple[Reply, str]:
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        request = urllib.request.Request(url.rstrip("/") + path, data=body, headers=headers)
        try:
            try:
                answer: Any = urllib.request.urlopen(request, timeout=SILENCE)
            except urllib.error.HTTPError as error:
                answer = error  # an answer too, only with another status
            with answer:
                kind = answer.headers.get("Content-Type", "")
                retry_after = answer.headers.get("Retry-After", "")
                return (answer.status, kind, _body(answer)), retry_after
        except http.client.HTTPException as error:
            raise ConnectionError(f"{type(error).__name__}: {error}") from error

    return send


def _body(reply: Any) -> bytes:
    """A provider can send signs of life for ever, so the whole reply has a time limit too."""
    deadline = time.monotonic() + PATIENCE
    pieces: list[bytes] = []
    while piece := reply.read1(65536):
        pieces.append(piece)
        if time.monotonic() > deadline:
            raise TimeoutError("the reply did not end")
    return b"".join(pieces)


def parts(body: bytes) -> Iterable[dict[str, Any]]:
    """The JSON objects of a reply: one, or one for each piece of a stream."""
    text = body.decode("utf-8", "replace")
    lines = [line[5:].strip() for line in text.split("\n") if line.startswith("data:")] or [text]
    for line in lines:
        try:
            part = json.loads(line)
        except ValueError:
            continue
        if isinstance(part, dict):
            yield part


class Relay:
    def __init__(
        self,
        send: Send,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.send = send
        self.sleep = sleep
        self.clock = clock
        self.calls = 0
        self.failures: list[str] = []
        self.tokens: Counter[str] = Counter()
        self.answered_by: Counter[str] = Counter()
        self.failed: dict[str, str] = {}  # tasks whose last call got no answer, and why
        self.without_grade: list[str] = []  # tasks that are over and got no grade
        self.stopped = ""
        self.answered: Counter[str] = Counter()  # the calls of each task that got an answer
        self._lost: dict[str, float] = {}  # the seconds that failed attempts took from each task
        self._open: dict[object, tuple[str, float]] = {}  # calls without an answer so far
        self._begun: Counter[str] = Counter()  # the calls of each task
        self._newest: dict[str, int] = {}  # the number of its newest call that got an answer
        self._lock = threading.Lock()

    def _read(self, body: bytes) -> str:
        """Counts a complete reply. Returns what is wrong with it, or nothing."""
        usage: dict[str, Any] = {}
        model, finished = "", False
        for part in parts(body):
            if part.get("error"):
                return json.dumps(part["error"])[:500]
            model = part.get("model") or model
            usage = part.get("usage") or usage
            for choice in part.get("choices") or []:
                if choice.get("error") or choice.get("finish_reason") == "error":
                    return json.dumps(choice)[:500]
                finished |= bool(choice.get("finish_reason"))
        if not finished:
            return "the reply broke off"
        with self._lock:
            self.answered_by[model] += 1
            self.tokens["input"] += usage.get("prompt_tokens") or 0
            details = usage.get("prompt_tokens_details") or {}
            self.tokens["cached"] += details.get("cached_tokens") or 0
            self.tokens["output"] += usage.get("completion_tokens") or 0
        return ""

    def lost(self, task: str) -> float:
        """The seconds of this task that went into waiting for a provider that did not answer."""
        with self._lock:
            waiting = [start for name, start in self._open.values() if name == task]
            return self._lost.get(task, 0.0) + sum(self.clock() - start for start in waiting)

    def chat(self, task: str, path: str, body: bytes) -> Reply:
        """One call of the agent, asked as often as needed."""
        call = object()
        with self._lock:
            self._open[call] = (task, self.clock())
            self._begun[task] += 1
            number = self._begun[task]
        try:
            return self._chat(task, number, path, body)
        finally:
            with self._lock:
                del self._open[call]

    def _chat(self, task: str, number: int, path: str, body: bytes) -> Reply:
        started, attempt = self.clock(), 0
        while True:
            asked = self.clock()
            if self.stopped:
                return self._give_up(task, number, self.stopped, 402)
            with self._lock:
                self.calls += 1
            retry_after, status = "", 503
            try:
                reply, retry_after = self.send(path, body)
                status = reply[0]
                trouble = self._read(reply[2]) if status == 200 else _text(reply)
            except OSError as error:
                reply, trouble = None, f"{type(error).__name__}: {error}"
            if not trouble and reply:
                with self._lock:
                    self.failed.pop(task, None)
                    self._newest[task] = max(number, self._newest.get(task, 0))
                    self.answered[task] += 1
                    self._lost[task] = self._lost.get(task, 0.0) + asked - started
                return reply
            with self._lock:
                self.failures.append(trouble)
            if status in (401, 402, 403) or (status < 500 and NO_MONEY.search(trouble)):
                self.stopped = self.stopped or trouble
                return self._give_up(task, number, trouble, status)
            if reply and status != 200 and status not in (408, 429) and status < 500:
                # hermes-agent may adapt its request, for example when a setting is not supported.
                self._fail(task, number, trouble)
                return reply
            wait = _wait(retry_after, attempt)
            if self.clock() - started + wait > PATIENCE:
                return self._give_up(task, number, trouble, 402)
            self.sleep(wait)
            attempt += 1

    def _fail(self, task: str, number: int, why: str) -> None:
        """Unless the agent has gone on without this call and a later one got an answer."""
        with self._lock:
            if number > self._newest.get(task, 0):
                self.failed[task] = why

    def _give_up(self, task: str, number: int, why: str, status: int) -> Reply:
        """hermes-agent does not ask again after 402."""
        self._fail(task, number, why)
        return (
            status,
            "application/json",
            json.dumps({"error": {"message": why}}).encode(),
        )

    @contextmanager
    def serve(self) -> Generator[str, None, None]:
        relay = self

        class Handler(BaseHTTPRequestHandler):
            def answer(self, reply: Reply) -> None:
                status, kind, body = reply
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                _, _, path = self.path[1:].partition("/")
                nothing = (404, "application/json", b"{}")
                if not path.startswith("v1/models"):  # it looks for local servers of other kinds
                    return self.answer(nothing)
                try:
                    self.answer(relay.send("/" + path.removeprefix("v1/"), None)[0])
                except OSError:
                    self.answer(nothing)

            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                task, _, path = self.path[1:].partition("/")
                if path != "v1/chat/completions":
                    return self.answer((404, "application/json", b"{}"))
                self.answer(relay.chat(task, "/chat/completions", with_limit(body)))

            def log_message(self, format: str, *args: object) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}"
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


def with_limit(body: bytes) -> bytes:
    """No call may ask for a longer answer, so endless text costs little and ends in time.

    hermes-agent sets no limit at first. After an answer that was cut off it asks for more and more.
    """
    try:
        request = json.loads(body)
    except ValueError:
        return body
    if not isinstance(request, dict):
        return body
    own = [request.pop(name, None) for name in ("max_tokens", "max_completion_tokens")]
    most = min([LONGEST_ANSWER, *(limit for limit in own if isinstance(limit, int))])
    return json.dumps({**request, "max_completion_tokens": most}).encode()


def _text(reply: Reply) -> str:
    return " ".join(f"status {reply[0]}: {reply[2][:500].decode('utf-8', 'replace')}".split())


def _wait(retry_after: str, attempt: int) -> float:
    """At least 1, 2, 4... seconds, even if the provider says 0."""
    try:
        wanted = float(retry_after)
    except ValueError:
        wanted = 0.0
    return min(max(wanted, 2.0 ** min(attempt, 10)), LONGEST_WAIT)
