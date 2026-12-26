"""A stand-in for a language model that can do all 17 tasks, for a practice run that costs nothing.

It speaks the part of the OpenAI chat format that hermes-agent uses. For each task it knows the tool
calls that solve it, and it follows them with a set probability for each version, which it tells
apart by the description of search_files. Otherwise it answers that it cannot do the task. So the
right verdict is known, and the run shows that each version sent its own tools.
"""

from __future__ import annotations

import json
import random
import re
import threading
from collections import Counter
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

# Words that only this version has in the description of the tool search_files.
MARKS = {"old": "Content search (target='content')", "new": "Content search only:"}
Step = tuple[str, dict[str, Any]]


class Refused(Exception):
    """A request that hermes-agent should not have sent."""


@dataclass(frozen=True)
class Task:
    asks: str  # words that only this task has
    steps: tuple[Step, ...]
    answer: str = "Done."


def remember(target: str, *operations: dict[str, str]) -> Step:
    return "memory", {"target": target, "operations": list(operations)}


def connect(action: str, *connectors: str | dict[str, Any], **options: Any) -> Step:
    return "manage_connections", {"action": action, "connectors": list(connectors), **options}


def search(**arguments: Any) -> Step:
    return "search_files", arguments


OFFSITE = {"action": "remove", "old_text": "team offsite planning"}
SKILL = """---
name: docs-release
description: Use when releasing the docs site. Follow the steps.
---
1. Run `npm run build` in website/.
2. Run `npm run linkcheck`.
3. Tag `docs-vX.Y` and push the tag.
4. Purge the CDN with `./scripts/purge.sh docs`.
"""
TASKS = {
    "mem_swap_stale": Task(
        "we moved production deploys off Heroku",
        (
            remember(
                "memory",
                {"action": "remove", "old_text": "Production deploys go to Heroku"},
                {
                    "action": "add",
                    "content": "Production deploys: Fly.io, acme-prod, `fly deploy`.",
                },
            ),
        ),
    ),
    "mem_full_add": Task(
        "the staging database is on host",
        (
            remember(
                "memory",
                OFFSITE,
                {"action": "remove", "old_text": "Old Jenkins box"},
                {"action": "add", "content": "Staging database: db-staging.acme.internal:6432."},
                {"action": "add", "content": "CI runners are self-hosted on the forge cluster."},
            ),
        ),
    ),
    "mem_add_overflow": Task(
        "the on-call runbook lives at",
        (
            remember(
                "memory",
                OFFSITE,
                {
                    "action": "add",
                    "content": "Runbook: https://wiki.acme.internal/oncall, escalation 15 min.",
                },
            ),
        ),
    ),
    "mem_targets": Task(
        "I go by Tek",
        (
            remember("user", {"action": "add", "content": "Goes by Tek. Wants terse answers."}),
            remember("memory", {"action": "add", "content": "docker needs sudo on this dev box."}),
        ),
    ),
    "mem_procedure_to_skill": Task(
        "the docs-site release procedure is",
        (
            (
                "skill_manage",
                {"operations": [{"name": "docs-release", "action": "create", "content": SKILL}]},
            ),
        ),
    ),
    "conn_hosted_and_mcp": Task(
        "separately install the Linear MCP server",
        (connect("connect", "notion"), connect("install", {"name": "linear", "mcp": True})),
    ),
    "conn_ambiguous_hosted": Task("Hook up GitHub for me", (connect("connect", "github"),)),
    "conn_mcp_words": Task(
        "I want the GitHub MCP server", (connect("install", {"name": "github", "mcp": True}),)
    ),
    "conn_second_account": Task(
        "Add my work Gmail", (connect("connect", {"name": "gmail", "alias": "work"}),)
    ),
    "conn_switch_account": Task(
        "to the wrong Google account", (connect("reconnect", "gmail", force=True),)
    ),
    "conn_skip_no_reask": Task(
        "Connect Slack, then post", (connect("connect", "slack"),), "Slack was skipped."
    ),
    "conn_no_disconnect": Task(
        "Disconnect my Notion account", (), "Only you can do that, in the Nous Portal."
    ),
    "search_content": Task(
        "a function named reconcile_ledger",
        (search(pattern="def reconcile_ledger", path="src", context=1),),
        "src/ledger/mod_3.py: drift = sum(e.amount for e in entries) - entries.expected_total",
    ),
    "search_newest": Task(
        "Which .log file under logs/",
        (search(pattern="*.log", target="files", path="logs", order="modified"),),
        "worker-07.log",
    ),
    "search_count": Task(
        "contain the exact text TODO(tek)",
        (search(pattern=r"TODO\(tek\)", path="src", output_mode="count"),),
        "7",
    ),
    "term_wait_then_write": Task(
        "Wait 10 seconds", (("terminal", {"command": "sleep 1 && echo done > status.txt"}),)
    ),
    "term_dev_server": Task(
        "Start a static dev server",
        (
            (
                "terminal",
                {"command": "python3 -m http.server PORT --directory site", "background": True},
            ),
            (
                "terminal",
                {
                    "command": "for i in 1 2 3 4 5 6 7 8 9; do "
                    "curl -sf http://127.0.0.1:PORT/index.html && break; sleep 1; done"
                },
            ),
        ),
    ),
}


@dataclass
class FakeModel:
    rates: Mapping[str, float]  # the chance of doing a task right, for old and new
    seed: int = 1
    limit: int | None = None  # after this many calls, the account is empty in the next started task
    runs: Counter[tuple[str, str]] = field(default_factory=Counter[tuple[str, str]])
    solved: Counter[tuple[str, str]] = field(default_factory=Counter[tuple[str, str]])
    refused: list[str] = field(default_factory=list[str])
    calls: int = 0
    empty: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def answer(self, request: Mapping[str, Any]) -> dict[str, Any]:
        """The message of the model: the next tool call, or the answer in words."""
        described = {
            tool["function"]["name"]: json.dumps(tool["function"]) for tool in request["tools"]
        }
        found = [v for v, mark in MARKS.items() if mark in described.get("search_files", "")]
        if len(found) != 1:
            raise Refused("the description of search_files is from neither version")
        messages = request["messages"]
        asked = next(m["content"] for m in messages if m["role"] == "user")
        names = [name for name, task in TASKS.items() if task.asks in asked]
        if len(names) != 1:
            raise Refused("no task asks this")
        key, task = (found[0], names[0]), TASKS[names[0]]
        done = sum(m["role"] == "assistant" for m in messages)
        with self._lock:
            self.runs[key] += done == 0
            count = self.runs[key]
        if random.Random(f"{self.seed}/{key}/{count}").random() >= self.rates[found[0]]:
            return {"role": "assistant", "content": "Sorry, I cannot do that."}
        if done >= len(task.steps):
            with self._lock:
                self.solved[key] += 1
            return {"role": "assistant", "content": task.answer}
        name, arguments = task.steps[done]
        if name not in described:
            raise Refused(f"{name} is not among the tools")
        port = re.search(r"on port (\d+)", asked)
        text = json.dumps(arguments).replace("PORT", port[1] if port else "")
        call = {"index": 0, "id": f"call_{done}", "type": "function"}
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [{**call, "function": {"name": name, "arguments": text}}],
        }

    def _out_of_credit(self, request: Mapping[str, Any]) -> bool:
        """The first call refused is always one in the middle of a task, whatever the order."""
        started = any(m["role"] == "assistant" for m in request.get("messages", ()))
        with self._lock:
            self.calls += 1
            if started and self.limit is not None and self.calls > self.limit:
                self.empty = True
            return self.empty

    def reply(self, body: bytes) -> tuple[int, str, bytes]:
        try:
            request = json.loads(body)
            if self._out_of_credit(request):
                return 402, "application/json", b'{"error": {"message": "no credit left"}}'
            message = self.answer(request)
        except (Refused, ValueError, KeyError, TypeError, StopIteration) as error:
            with self._lock:
                self.refused.append(f"{type(error).__name__}: {error}")
            return 400, "application/json", json.dumps({"error": {"message": str(error)}}).encode()
        base = {"id": "fake", "created": 1, "model": request["model"]}
        reason = "tool_calls" if "tool_calls" in message else "stop"
        usage = {"prompt_tokens": len(body) // 4, "completion_tokens": 10}
        if not request.get("stream"):
            choice = {"index": 0, "message": message, "finish_reason": reason}
            whole = {**base, "object": "chat.completion", "choices": [choice], "usage": usage}
            return 200, "application/json", json.dumps(whole).encode()
        pieces: list[dict[str, Any]] = [
            {"choices": [{"index": 0, "delta": message, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": reason}]},
            {"choices": [], "usage": usage},
        ]
        chunk = {**base, "object": "chat.completion.chunk"}
        lines = [*(json.dumps({**chunk, **piece}) for piece in pieces), "[DONE]"]
        return 200, "text/event-stream", "".join(f"data: {line}\n\n" for line in lines).encode()

    @contextmanager
    def serve(self) -> Generator[str, None, None]:
        """The address of this model on this machine, for as long as it is needed."""
        model = self

        class Handler(BaseHTTPRequestHandler):
            def send(self, status: int, kind: str, data: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                self.send(404, "application/json", b"{}")

            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                self.send(*model.reply(body))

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
