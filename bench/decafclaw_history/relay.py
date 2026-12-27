"""Asks a model in its provider's own format, so that repeated input is read from the cache.

decafclaw speaks the OpenAI chat format. Each of its calls starts with the same system prompt and
the same tools, about 10,000 to 65,000 tokens, and only the last few hundred characters differ.
Anthropic's endpoint in the OpenAI format charges all of it every time. Its own format can keep the
common start and then charges a tenth or a twentieth of the price. OpenAI's newer models take tools
only in the newer Responses format, unless they do not think at all. It can keep the common start
too. This saves only the work of reading: every answer is still a new one.

The relay translates one kind of request: a system prompt, tools and one message. It refuses
everything else, so that nothing gets lost on the way. Only decafclaw's own notes on a tool, such as
its priority, stay behind. They are no part of the OpenAI format either.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import threading
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

VERSION = "2026-10-21"
LONGEST_ANSWER = 16_000  # tokens, thinking included. decafclaw sets no limit of its own
SILENCE = 280.0  # seconds; decafclaw gives up after 300
NOTES = {"priority", "writes", "summary", "timeout", "prompt_guidelines", "execution"}
Reply = tuple[int, bytes, str]  # status, body, what "retry-after" says
Send = Callable[[str, bytes], Reply]  # takes the end of the address and the body


class Refused(Exception):
    """A request that the relay cannot translate without losing something."""


@dataclass(frozen=True)
class Question:
    model: str
    system: str
    user: str
    tools: list[dict[str, Any]]  # each with a name, a description and parameters


@dataclass(frozen=True)
class Answer:
    """What came back. `finish` is the reason for its end in the words of the chat format."""

    id: str
    model: str
    stop: str  # the reason in the words of the provider
    finish: str
    text: str
    calls: list[tuple[str, str, str]]  # id, name and input of each tool, the input as JSON
    tokens: dict[str, int]  # new, kept, cached, output: they do not overlap
    usage: dict[str, Any]  # all counts of the provider, as they came
    said: list[dict[str, Any]]  # as it came, without the thinking


def sender(url: str, key: str) -> Send:
    """Sends a request to the provider. A lost connection or a timeout raises OSError."""

    def send(path: str, body: bytes) -> Reply:
        headers = {"Content-Type": "application/json"}
        if path == "/messages":
            headers |= {"x-api-key": key, "anthropic-version": VERSION}
        else:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(url.rstrip("/") + path, data=body, headers=headers)
        try:
            try:
                answer: Any = urllib.request.urlopen(request, timeout=SILENCE)
            except urllib.error.HTTPError as error:
                answer = error  # an answer too, only with another status
            with answer:
                return answer.status, answer.read(), answer.headers.get("Retry-After", "")
        except http.client.HTTPException as error:
            raise ConnectionError(f"{type(error).__name__}: {error}") from error

    return send


def read_question(request: dict[str, Any]) -> Question:
    if unknown := set(request) - {"model", "messages", "tools", "stream"}:
        raise Refused(f"unexpected settings: {sorted(unknown)}")
    if request.get("stream"):
        raise Refused("a stream was asked for")
    messages = request["messages"]
    if [message["role"] for message in messages] != ["system", "user"]:
        raise Refused("expected a system prompt and one message")
    tools: list[dict[str, Any]] = []
    for tool in request["tools"]:
        if tool.get("type") != "function" or set(tool) - NOTES != {"type", "function"}:
            raise Refused(f"unexpected kind of a tool: {sorted(set(tool) - NOTES)}")
        if set(tool["function"]) != {"name", "description", "parameters"}:
            raise Refused(f"unexpected settings of a tool: {sorted(tool['function'])}")
        tools.append(tool["function"])
    system, user = (message["content"] for message in messages)
    if not isinstance(system, str) or not isinstance(user, str):
        raise Refused("expected plain text")
    return Question(request["model"], system, user, tools)


def to_messages(question: Question) -> dict[str, Any]:
    """In Anthropic's format. The tools come before the system prompt, so one mark covers both."""
    return {
        "model": question.model,
        "max_tokens": LONGEST_ANSWER,
        "tools": [
            {
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["parameters"],
            }
            for tool in question.tools
        ],
        "system": [
            {"type": "text", "text": question.system, "cache_control": {"type": "ephemeral"}}
        ],
        "messages": [{"role": "user", "content": question.user}],
    }


def from_message(reply: dict[str, Any]) -> Answer:
    finish = {"end_turn": "stop", "tool_use": "tool_calls", "max_tokens": "length"}
    parts, usage = reply["content"], reply["usage"]
    return Answer(
        id=reply["id"],
        model=reply["model"],
        stop=str(reply["stop_reason"]),
        finish=finish.get(reply["stop_reason"], "content_filter"),
        text="".join(part["text"] for part in parts if part["type"] == "text"),
        calls=[
            (part["id"], part["name"], json.dumps(part["input"]))
            for part in parts
            if part["type"] == "tool_use"
        ],
        tokens={
            "new": usage["input_tokens"],
            "kept": usage.get("cache_creation_input_tokens") or 0,
            "cached": usage.get("cache_read_input_tokens") or 0,
            "output": usage["output_tokens"],
        },
        usage=usage,
        said=[part for part in parts if "thinking" not in part["type"]],
    )


def to_responses(question: Question) -> dict[str, Any]:
    """In OpenAI's Responses format, with the same kind of mark and nothing stored there.

    Without `strict`, this format would hold the model to the schema of a tool where it can. The
    chat format does not, so neither does this.
    """
    system = {
        "type": "input_text",
        "text": question.system,
        "prompt_cache_breakpoint": {"mode": "explicit"},
    }
    return {
        "model": question.model,
        "max_output_tokens": LONGEST_ANSWER,
        "store": False,
        "prompt_cache_options": {"mode": "explicit"},
        "tools": [{"type": "function", **tool, "strict": False} for tool in question.tools],
        "input": [
            {"role": "system", "content": [system]},
            {"role": "user", "content": question.user},
        ],
    }


def from_response(reply: dict[str, Any]) -> Answer:
    if reply["status"] not in ("completed", "incomplete"):  # trouble there, and no answer
        raise ValueError(f"the response is {reply['status']}: {reply.get('error')}")
    items, usage = reply["output"], reply["usage"]
    parts = [part for item in items if item["type"] == "message" for part in item["content"]]
    calls = [
        (item["call_id"], item["name"], item["arguments"])
        for item in items
        if item["type"] == "function_call"
    ]
    stop = str(reply["status"])
    if stop == "incomplete":
        stop = str((reply.get("incomplete_details") or {}).get("reason"))
    elif any(part["type"] == "refusal" for part in parts):
        stop = "refusal"
    finish = {"completed": "tool_calls" if calls else "stop", "max_output_tokens": "length"}
    details = usage.get("input_tokens_details") or {}
    cached, kept = (details.get(n) or 0 for n in ("cached_tokens", "cache_write_tokens"))
    return Answer(
        id=reply["id"],
        model=reply["model"],
        stop=stop,
        finish=finish.get(stop, "content_filter"),
        text="".join(part["text"] for part in parts if part["type"] == "output_text"),
        calls=calls,
        tokens={
            "new": usage["input_tokens"] - cached - kept,
            "kept": kept,
            "cached": cached,
            "output": usage["output_tokens"],
        },
        usage=usage,
        said=[item for item in items if item["type"] != "reasoning"],
    )


def to_completion(answer: Answer) -> dict[str, Any]:
    """The answer in the OpenAI chat format.

    Nothing of an answer that is cut off or refused is passed on. Older versions of decafclaw do not
    look at the reason for its end, and would take what is there for a full answer.
    """
    whole = answer.finish in ("stop", "tool_calls")
    message: dict[str, Any] = {
        "role": "assistant",
        "content": (answer.text or None) if whole else None,
    }
    if answer.calls and whole:
        message["tool_calls"] = [
            {"id": id_, "type": "function", "function": {"name": name, "arguments": arguments}}
            for id_, name, arguments in answer.calls
        ]
    tokens = answer.tokens
    read = tokens["new"] + tokens["kept"] + tokens["cached"]
    return {
        "id": answer.id,
        "object": "chat.completion",
        "model": answer.model,
        "choices": [{"index": 0, "message": message, "finish_reason": answer.finish}],
        "usage": {
            "prompt_tokens": read,
            "completion_tokens": tokens["output"],
            "total_tokens": read + tokens["output"],
            "prompt_tokens_details": {"cached_tokens": tokens["cached"]},
        },
    }


class Relay:
    def __init__(self, send: Send) -> None:
        self.send = send
        self.tokens: Counter[str] = Counter()
        self.stops: Counter[str] = Counter()
        self.answers: list[dict[str, Any]] = []  # for the record, as they came
        self.tools: dict[str, str] = {}  # the description of each tool, for the judge
        self._kept: set[str] = set()  # common starts that the provider has in its cache
        self._first: dict[str, threading.Lock] = {}
        self._lock = threading.Lock()

    def chat(self, body: bytes) -> Reply:
        """One call. The first one for each common start goes alone, so that the others find it."""
        try:
            question = read_question(json.loads(body))
        except (Refused, KeyError, TypeError, ValueError) as error:
            text = f"{type(error).__name__}: {error}"
            return 400, json.dumps({"error": {"message": text}}).encode(), ""
        self.tools = {tool["name"]: tool["description"] for tool in question.tools}
        start = json.dumps([question.model, question.tools, question.system])
        digest = hashlib.sha256(start.encode()).hexdigest()
        with self._lock:
            first = self._first.setdefault(digest, threading.Lock())
        with first:
            if digest not in self._kept:
                reply = self._ask(question)
                if reply[0] == 200:
                    self._kept.add(digest)
                return reply
        return self._ask(question)

    def _ask(self, question: Question) -> Reply:
        if question.model.startswith("gpt-"):
            path, request, read = "/responses", to_responses(question), from_response
        else:
            path, request, read = "/messages", to_messages(question), from_message
        status, body, retry_after = self.send(path, json.dumps(request).encode())
        if status != 200:
            return status, body, retry_after
        answer = read(json.loads(body))
        with self._lock:
            self.stops[answer.stop] += 1
            self.tokens.update(answer.tokens)
            self.answers.append(
                {
                    "asked": question.user,
                    "id": answer.id,
                    "model": answer.model,
                    "stop": answer.stop,
                    "tokens": answer.tokens,
                    "usage": answer.usage,
                    "said": answer.said,
                }
            )
        return 200, json.dumps(to_completion(answer)).encode(), ""

    @contextmanager
    def serve(self) -> Generator[str]:
        """The address of the relay, in the form that decafclaw takes."""
        relay = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                if self.path != "/v1/chat/completions":
                    status, answer, retry_after = 404, b"{}", ""
                else:
                    try:
                        status, answer, retry_after = relay.chat(body)
                    except (OSError, KeyError, TypeError, ValueError) as error:
                        text = f"{type(error).__name__}: {error}"
                        answer = json.dumps({"error": {"message": text}}).encode()
                        status, retry_after = 502, ""  # decafclaw's test asks again
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(answer)))
                if retry_after:
                    self.send_header("Retry-After", retry_after)
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, format: str, *args: object) -> None:
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads = True
            request_queue_size = 128

        with Server(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_address[1]}/v1"
            finally:
                server.shutdown()
                thread.join()
