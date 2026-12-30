"""A stand-in for the model, to practise the whole live test without a call that costs money.

    python -m bench.random_order.live.stand_in FOLDER PORT [--trouble] [--wait]

It listens on 127.0.0.1 and answers like the service. Each case gets the right tool as often as in
the recorded launches, and a call has as many tokens as there on average. It keeps the texts of the
tools for five minutes, and a call that brings them back is dearer. FOLDER is the one of `record.py
draw`. With --trouble, some calls are refused, cut off or answered with nonsense. With --wait, an
answer takes as long as a real one. With --apart, the texts are kept once for easy calls and once
for hard ones, because nobody knows yet if the real service does that.
"""

from __future__ import annotations

import argparse
import csv
import json
import threading
import time
from collections import Counter
from collections.abc import Callable, Sequence
from contextlib import suppress
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from random import Random
from typing import Any

from bench.random_order.live.design import RECORDED, TOKENS, VERSION

Rates = dict[tuple[str, bool, str], float]  # version, easy, case: how often the tool is right
TROUBLE = ("busy", "down", "cut off", "nonsense", "failed")


def rates() -> Rates:
    found: Rates = {}
    with RECORDED.open(encoding="utf-8", newline="") as lines:
        for row in csv.DictReader(lines):
            for version in row.keys() - {"case"}:
                found[version, False, row["case"]] = row[version].count("P") / len(row[version])
    with RECORDED.with_name("trials.csv").open(encoding="utf-8", newline="") as lines:
        for row in csv.DictReader(lines):
            for easy, name in ((True, "first trial run"), (False, "second trial run")):
                found[VERSION, easy, row["case"]] = row[name].count("P") / len(row[name])
    return found


class StandIn(ThreadingHTTPServer):
    """Counts what it was asked and what the real service would want to be paid for."""

    daemon_threads = True
    request_queue_size = 256

    def __init__(
        self,
        folder: Path,
        port: int = 0,
        trouble: Callable[[int], str | None] | None = None,
        wait: float = 0.0,
    ) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        asked = json.loads((folder / "cases.json").read_text(encoding="utf-8"))
        self.cases = {prompt: (case, right) for case, (prompt, right) in asked.items()}
        self.versions = {
            self.name_of(json.loads(path.read_text(encoding="utf-8"))): path.stem
            for path in (folder / "texts").glob("*.json")
        }
        self.rates, self.trouble, self.wait = rates(), trouble or no_trouble, wait
        self.lock, self.chance = threading.Lock(), Random("stand-in")
        self.calls = 0
        self.keys: set[str] = set()
        self.keeps, self.apart = 300.0, False
        self.used: dict[tuple[str, bool], float] = {}  # when an answer last used the texts
        self.paid: Counter[tuple[str, bool, str]] = Counter()
        self.tokens: Counter[str] = Counter()  # of all answers, also of those that got lost

    @staticmethod
    def name_of(tools: Sequence[dict[str, Any]]) -> str:
        return sha256(
            json.dumps([[t["name"], t["description"]] for t in tools]).encode()
        ).hexdigest()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    server: StandIn  # pyright: ignore[reportIncompatibleVariableOverride]  # as the server sets it

    def give(self, status: int, data: bytes, **headers: str) -> None:
        with suppress(ConnectionError):  # the program that asked was killed
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            for name, value in headers.items():
                self.send_header(name.replace("_", "-"), value)
            self.end_headers()
            self.wfile.write(data)

    def do_POST(self) -> None:
        server = self.server
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = self.headers.get("x-api-key", "")
        with server.lock:
            server.calls += 1
            number = server.calls
            server.keys.add(key)
        trouble = server.trouble(number)
        if trouble == "busy":
            return self.give(429, b"too many calls", retry_after="0")
        if trouble == "down":
            # The key sits where record.py cuts long texts.
            return self.give(529, f"{'overloaded, your key was ':.<290}{key}".encode())
        if trouble == "no money":
            return self.give(402, b"the limit of the account is reached")
        if trouble == "moved":
            return self.give(302, b"", location=f"http://localhost:{server.server_port}/elsewhere")
        easy = asked["tool_choice"]["type"] == "any"
        case, right = server.cases[asked["messages"][0]["content"]]
        version = server.versions[server.name_of(asked["tools"])]
        new, kept, output = TOKENS[version, "easy" if easy else "hard"]
        usage = {
            "input_tokens": new,
            "cache_read_input_tokens": kept,
            "cache_creation_input_tokens": 0,
            "output_tokens": output,
        }
        texts = version, easy and server.apart
        with server.lock:
            if time.time() >= server.used.get(texts, 0.0) + server.keeps:
                usage |= {"cache_read_input_tokens": 0, "cache_creation_input_tokens": kept}
            server.paid[version, easy, case] += 1
            server.tokens.update(usage)
            good = server.chance.random() < server.rates.get((version, easy, case), 0.6)
            pause = min(4.3, server.chance.gammavariate(4, 0.11 if easy else 0.39))
        time.sleep(pause * server.wait)
        with server.lock:
            server.used[texts] = time.time()
        if trouble == "cut off":
            self.close_connection = True
            return None
        if trouble == "nonsense":
            return self.give(200, b'{"content": [')
        if trouble == "failed":
            return self.give(500, b"it broke after the work was done")
        other = next(tool["name"] for tool in asked["tools"] if tool["name"] != right)
        tool = right if good else other if easy else ""
        content = [{"type": "tool_use", "name": tool}] if tool else [{"type": "text", "text": "?"}]
        answer = {
            "id": "" if trouble == "no id" else f"msg_stand_in_{number}",
            "content": content if easy else [{"type": "thinking", "thinking": ""}, *content],
            "stop_reason": "tool_use" if tool else "end_turn",
            "model": "another-model" if trouble == "another model" else asked["model"],
            "usage": usage,
        }
        return self.give(200, json.dumps(answer).encode(), request_id=f"req_stand_in_{number}")

    def log_message(self, format: str, *args: object) -> None:
        pass


def no_trouble(_: int) -> str | None:
    return None


def some_trouble(number: int) -> str | None:
    """Each kind once in 250 calls."""
    return TROUBLE[number // 50 % 5] if number % 50 == 7 else None


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.random_order.live.stand_in")
    parser.add_argument("folder", type=Path)
    parser.add_argument("port", type=int)
    parser.add_argument("--trouble", action="store_true")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--apart", action="store_true")
    options = parser.parse_args(argv)
    trouble = some_trouble if options.trouble else no_trouble
    with StandIn(options.folder, options.port, trouble, float(options.wait)) as server:
        server.apart = options.apart
        print(f"the stand-in listens on {server.url}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
