"""A stand-in for a language model, for a practice run that costs nothing.

It speaks the part of the OpenAI chat format that decafclaw uses. It knows the right tool for each
case and picks it with a set probability for each version, which it tells apart by the system
prompt. So the right verdict is known, and the run shows that each version sent its own prompt.
"""

from __future__ import annotations

import json
import random
import threading
from collections import Counter
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import yaml

NO_TOOL = "<no_tool>"
# A sentence that only this version has, in AGENT.md and in the description of checklist_create.
MARKS = {
    "old": ("**Track multi-step work with checklists.**", "When you start on a task with multiple"),
    "new": (
        "**Checklists are optional progress tracking.**",
        "Optional progress tracking: assembles",
    ),
}


class Refused(Exception):
    """A request that decafclaw should not have sent."""


@dataclass(frozen=True)
class Case:
    name: str
    expected: str
    wrong: str


def read_cases(folder: Path) -> dict[str, Case]:
    """Each case by the text that the user sends."""
    found: dict[str, Case] = {}
    for path in sorted(folder.glob("*.yaml")):
        for raw in yaml.safe_load(path.read_text(encoding="utf-8")):
            case = Case(raw["name"], raw["expected"], raw["near_miss"][0])
            if found.setdefault(raw["scenario"], case) != case:
                raise ValueError(f"two cases send the same text: {case.name}")
    return found


@dataclass
class FakeModel:
    cases: Mapping[str, Case]
    rates: Mapping[str, float]  # the chance of the right tool, for old and new
    silent: Mapping[str, float] = field(
        default_factory=dict[str, float]
    )  # the share of empty replies
    seed: int = 1
    limit: int | None = None  # the number of requests before the account is empty
    requests: Counter[str] = field(default_factory=Counter[str])
    characters: Counter[str] = field(default_factory=Counter[str])
    refused: list[str] = field(default_factory=list[str])
    _seen: int = 0
    _asked: Counter[tuple[str, str]] = field(default_factory=Counter[tuple[str, str]])
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def version(self, request: Mapping[str, Any]) -> str:
        prompt = request["messages"][0]["content"]
        described = {
            tool["function"]["name"]: tool["function"].get("description", "")
            for tool in request["tools"]
        }
        checklist = described.get("checklist_create", "")
        for version, (sentence, start) in MARKS.items():
            others = [mark for name, (mark, _) in MARKS.items() if name != version]
            if sentence in prompt and not any(mark in prompt for mark in others):
                if checklist.startswith(start):
                    return version
                raise Refused("the prompt and the tools are from different versions")
        raise Refused("the system prompt is from neither version")

    def pick(self, version: str, case: Case) -> str | None:
        """A tool, or None for an empty reply.

        One seed gives the same picks in every run, whatever the order of the requests.
        """
        with self._lock:
            self._asked[version, case.name] += 1
            count = self._asked[version, case.name]
        chance = random.Random(f"{self.seed}/{version}/{case.name}/{count}")
        tool = case.expected if chance.random() < self.rates[version] else case.wrong
        return None if chance.random() < self.silent.get(version, 0) else tool

    def answer(self, body: bytes) -> dict[str, Any]:
        request = json.loads(body)
        version = self.version(request)
        case = self.cases.get(request["messages"][-1]["content"])
        if case is None:
            raise Refused("no case sends this text")
        offered = {tool["function"]["name"] for tool in request["tools"]}
        if case.expected not in {*offered, NO_TOOL}:
            raise Refused(f"{case.expected} is not among the tools")
        tool = self.pick(version, case)
        with self._lock:
            self.requests[version] += 1
            self.characters[version] += len(body.decode())
        # Some providers send null here when the model picked no tool, and others leave it out.
        message: dict[str, Any] = {"role": "assistant", "content": None, "tool_calls": None}
        if tool == NO_TOOL:
            message["content"] = "Hello!"
        elif tool is not None:
            call = {"name": tool, "arguments": "{}"}
            message["tool_calls"] = [{"id": "call_1", "type": "function", "function": call}]
        reason = "tool_calls" if message["tool_calls"] else "stop"
        return {
            "id": "fake",
            "object": "chat.completion",
            "model": request["model"],
            "choices": [{"index": 0, "message": message, "finish_reason": reason}],
        }

    def reply(self, body: bytes) -> tuple[int, dict[str, Any]]:
        with self._lock:
            self._seen += 1
            empty = self.limit is not None and self._seen > self.limit
        if empty:
            return 402, {"error": {"message": "no credit left"}}
        try:
            return 200, self.answer(body)
        except (Refused, ValueError, KeyError, IndexError, TypeError) as error:
            with self._lock:
                self.refused.append(f"{type(error).__name__}: {error}")
            return 400, {"error": {"message": str(error)}}

    @contextmanager
    def serve(self) -> Generator[str, None, None]:
        """The address of this model on this machine, for as long as it is needed."""
        model = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                status, answer = model.reply(body)
                data = json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, format: str, *args: object) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}/v1"
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
