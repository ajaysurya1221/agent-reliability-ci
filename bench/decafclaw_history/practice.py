"""Practise run 1, all of its comparisons, with a stand-in for the model, at no cost.

    python -m bench.decafclaw_history.practice --work WORK --out OUT [--loss 0.3] [COMMIT ...]

WORK comes from setup.sh. The stand-in speaks Anthropic's format. It knows the right tool for each
case, and picks it in 97% of the answers of the old version. This fails if a verdict is wrong, or if
the two versions of a change do not send what they should.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
import threading
from collections import Counter
from collections.abc import Generator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
NO_TOOL = "<no_tool>"
RATE = 0.97  # how often the stand-in picks the right tool for the old version
FEW = 30  # cases


def changes() -> list[dict[str, str]]:
    with (HERE / "changes.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def right_tools(folder: Path) -> dict[str, str]:
    """The right tool by the text that the user sends."""
    found: dict[str, str] = {}
    for path in sorted(folder.glob("*.yaml")):
        for case in yaml.safe_load(path.read_text(encoding="utf-8")):
            if found.setdefault(case["scenario"], case["expected"]) != case["expected"]:
                raise ValueError(f"two cases send the same text: {case['name']}")
    return found


@dataclass
class StandIn:
    """Answers like Anthropic's API. The version that asks first is the old one."""

    right: Mapping[str, str]
    old: float  # the chance of the right tool
    new: float
    seed: str = ""
    versions: list[str] = field(default_factory=list[str])  # digests of the common starts
    calls: Counter[int] = field(default_factory=Counter[int])
    refused: list[str] = field(default_factory=list[str])
    _asked: Counter[tuple[int, str]] = field(default_factory=Counter[tuple[int, str]])
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def answer(self, request: dict[str, Any]) -> dict[str, Any]:
        start = json.dumps([request["tools"], request["system"]])
        digest = hashlib.sha256(start.encode()).hexdigest()
        text = request["messages"][0]["content"]
        offered = [tool["name"] for tool in request["tools"]]
        if text not in self.right or self.right[text] not in {*offered, NO_TOOL}:
            raise ValueError(f"no such case, or not its tool: {text[:80]}")
        with self._lock:
            if digest not in self.versions:
                self.versions.append(digest)
            version = self.versions.index(digest)
            cached = self.calls[version] > 0
            self.calls[version] += 1
            self._asked[version, text] += 1
            count = self._asked[version, text]
        chance = random.Random(f"{self.seed}/{version}/{text}/{count}").random()
        right = chance < (self.new if version else self.old)
        tool = self.right[text] if right else next(t for t in offered if t != self.right[text])
        content: list[dict[str, Any]] = [{"type": "thinking", "thinking": "", "signature": "x"}]
        if tool == NO_TOOL:
            content.append({"type": "text", "text": "Hello!"})
        else:
            content.append({"type": "tool_use", "id": "toolu_1", "name": tool, "input": {}})
        kept = len(start) // 4
        return {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": request["model"],
            "content": content,
            "stop_reason": "end_turn" if tool == NO_TOOL else "tool_use",
            "usage": {
                "input_tokens": len(text) // 4,
                "cache_creation_input_tokens": 0 if cached else kept,
                "cache_read_input_tokens": kept if cached else 0,
                "output_tokens": 20,
            },
        }

    @contextmanager
    def serve(self) -> Generator[str]:
        model = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                try:
                    if self.path != "/v1/messages" or self.headers["x-api-key"] != "none":
                        raise ValueError(f"unexpected call of {self.path}")
                    status, reply = 200, model.answer(json.loads(body))
                except (KeyError, TypeError, ValueError) as error:
                    model.refused.append(f"{type(error).__name__}: {error}")
                    status, reply = 400, {"error": {"message": model.refused[-1]}}
                answer = json.dumps(reply).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, format: str, *args: object) -> None:
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_address[1]}/v1"
            finally:
                server.shutdown()
                thread.join()


def practise(change: Mapping[str, str], work: Path, out: Path, loss: float) -> tuple[str, bool]:
    commit = change["commit"][:8]
    right = right_tools(work / "changes" / commit / "evals" / "tool_choice")
    model = StandIn(right, RATE, RATE - loss, seed=commit)
    with model.serve() as url:
        done = subprocess.run(
            [HERE / "compare.sh", work, commit, out / commit],
            env={
                "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
                "LLM_URL": url,
                "LLM_MODEL": "stand-in",
                "LLM_API_KEY": "none",
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
    (out / f"{commit}.txt").write_text(done.stdout, encoding="utf-8")
    problems = model.refused[:2]
    launches = len(list((out / commit).glob("*/*.stdout")))
    # With so few cases, two equal versions often end in INCONCLUSIVE. That is the right answer.
    fine = {1} if loss else {0, 2} if int(change["cases"]) < FEW else {0}
    if done.returncode not in fine:
        problems.append(f"exit {done.returncode}")
    if len(model.versions) != 2:
        problems.append(f"{len(model.versions)} different prompts instead of 2")
    if sum(model.calls.values()) != launches * int(change["cases"]):
        problems.append(f"{sum(model.calls.values())} calls in {launches} launches")
    line = f"{commit} {change['cases']} cases, exit {done.returncode}, {launches} launches"
    return f"{line}: {'; '.join(problems) or 'as expected'}", not problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--loss", type=float, default=0.0)
    parser.add_argument("--at-once", type=int, default=os.cpu_count() or 1)
    parser.add_argument("commits", nargs="*")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True)
    chosen = [c for c in changes() if not args.commits or c["commit"][:8] in args.commits]
    work, out = args.work.resolve(), args.out.resolve()
    with ThreadPoolExecutor(args.at_once) as pool:
        waiting = [pool.submit(practise, change, work, out, args.loss) for change in chosen]
        results = [done.result() for done in waiting]
    for line, _ in results:
        print(line)
    return 0 if all(fine for _, fine in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
