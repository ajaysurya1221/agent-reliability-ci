"""Ask one version of decafclaw which tool it picks for each case, and write the grades for ARCI.

This file runs in decafclaw's own environment and imports nothing from ARCI. It calls decafclaw's
tool-choice evaluation as `python -m decafclaw.eval.tool_choice` does, but it keeps two things apart
that decafclaw counts alike. A provider that does not answer is asked again. A model that answers
with nothing usable has given a wrong answer, and is not asked again.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import itertools
import json
import os
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from importlib import import_module
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

PATIENCE = 600.0  # how many seconds to go on asking for one case while the provider does not answer
LONGEST_WAIT = 60.0
MOST_ERRORS = 5  # ARCI allows this many in all, 1% of the 6 x 72 planned pairs, rounded up
UNUSABLE = "<nothing usable>"
Call = Callable[..., Awaitable[dict[str, Any]]]


class NoAnswer(Exception):
    """The provider replied, but without anything from the model."""


class Stopped(Exception):
    """This launch can no longer give a result, so nothing more is sent."""


def tidy(body: Any) -> Any:
    """The body of a reply, as decafclaw can read it.

    Some providers write `"tool_calls": null` when the model picked no tool, and decafclaw fails on
    that.
    """
    choices = body.get("choices") if isinstance(body, dict) else None
    if not choices:
        raise NoAnswer(json.dumps(body)[:500])
    message = choices[0].get("message") or {}
    if message.get("tool_calls", ()) is None:
        del message["tool_calls"]
    return body


def _describe(error: Exception) -> str:
    said = getattr(getattr(error, "response", None), "text", "")
    return " ".join(f"{type(error).__name__}: {error} {said[:500]}".split())


def _wait(error: Exception, attempt: int) -> float:
    headers = getattr(getattr(error, "response", None), "headers", None) or {}
    try:
        asked = float(headers.get("retry-after", ""))
    except ValueError:
        asked = 2.0 ** min(attempt, 10)
    return min(max(asked, 0.0), LONGEST_WAIT)


class Model:
    """Stands in for decafclaw's call_llm, and notes what was sent and what came back."""

    def __init__(
        self,
        call: Call,
        lost: tuple[type[Exception], ...] = (),  # what a lost connection or a timeout raises
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.call = call
        self.lost = (*lost, NoAnswer, json.JSONDecodeError)
        self.sleep = sleep
        self.clock = clock
        self.sent: set[str] = set()  # digests of the system prompt with the tools
        self.calls = 0
        self.unusable = 0
        self.tokens: Counter[str] = Counter()
        self.failures: list[str] = []
        self.unanswered = 0
        self.stopped = ""

    def _passes(self, error: Exception) -> bool:
        """Whether the same call may work later. A refusal or a fault in the code stays."""
        status = getattr(getattr(error, "response", None), "status_code", None)
        if status is not None:
            return status in (408, 429) or status >= 500
        return isinstance(error, self.lost)

    async def __call__(self, config: object, messages: list[Any], **options: Any) -> dict[str, Any]:
        same = json.dumps([messages[0], options.get("tools")], sort_keys=True)
        self.sent.add(hashlib.sha256(same.encode()).hexdigest())
        started = self.clock()
        for attempt in itertools.count():
            if self.stopped:
                raise Stopped(self.stopped)
            self.calls += 1
            try:
                reply = await self.call(config, messages, **options)
                if reply.get("finish_reason") == "error":
                    raise NoAnswer("the provider broke off the answer")
                return self._read(reply)
            except Exception as error:
                self.failures.append(_describe(error))
                wait = _wait(error, attempt)
                if not self._passes(error):
                    self.stopped = self.stopped or self.failures[-1]
                    raise
                if self.clock() - started + wait > PATIENCE:
                    self.unanswered += 1
                    if self.unanswered > MOST_ERRORS:
                        self.stopped = f"{self.unanswered} cases got no answer: {self.failures[-1]}"
                    raise
                await self.sleep(wait)
        raise AssertionError("unreachable")

    def _read(self, reply: dict[str, Any]) -> dict[str, Any]:
        usage = reply.get("usage") or {}
        for name, field in (
            ("input", "prompt_tokens"),
            ("cached", "cached_tokens"),
            ("output", "completion_tokens"),
        ):
            self.tokens[name] += usage.get(field) or 0
        named = any(
            (tool.get("function") or {}).get("name") for tool in reply.get("tool_calls") or []
        )
        cut = reply.get("finish_reason") in ("length", "content_filter")
        if named or (str(reply.get("content") or "").strip() and not cut):
            return reply
        # decafclaw would read this as "the model chose no tool", which is right for one case.
        self.unusable += 1
        return {**reply, "tool_calls": [{"function": {"name": UNUSABLE}}]}


def picks(result: Any) -> list[str]:
    """decafclaw makes one call for each case here, and lists no pick if that call failed.

    Before 2026-08-08 it had no such list, and a failed call looked like "no tool". So `grade`
    stops if one of those versions gets no answer.
    """
    return result.rep_picks if hasattr(result, "rep_picks") else [result.picked]


def outcome(result: Any) -> str:
    if not picks(result):
        return "error"
    return "pass" if result.passed else "fail"


def grade(
    source: Path,
    cases: Path,
    out: Path | None,
    *,
    only: Sequence[str] = (),
    skip: Sequence[str] = (),
    at_least: int = 0,
    concurrency: int = 4,
) -> None:
    if out is not None and out.exists():
        raise SystemExit(f"{out} exists")
    sys.path.insert(0, str(source / "src"))
    package = Path(str(import_module("decafclaw").__file__)).resolve()
    if not package.is_relative_to(source):
        raise SystemExit(f"decafclaw came from {package} and not from {source}")
    runner = import_module("decafclaw.eval.tool_choice.runner")
    config = import_module("decafclaw.config").load_config()
    import_module("decafclaw.llm").init_providers(config)
    tools = import_module("decafclaw.eval.tool_choice.loadout").build_full_tool_loadout(config)
    loaded = import_module("decafclaw.eval.tool_choice.case").load_cases(cases)
    if unknown := set(skip) - {case.name for case in loaded}:
        raise SystemExit(f"no such cases: {sorted(unknown)}")
    loaded = [case for case in loaded if case.name not in skip]
    if not loaded or len({case.name for case in loaded}) != len(loaded):
        raise SystemExit(f"no cases, or two with one name, in {cases}")
    offered = {tool["function"]["name"] for tool in tools} | {runner.NO_TOOL}
    if missing := {case.expected for case in loaded} - offered:
        raise SystemExit(f"cases want tools that decafclaw did not load: {sorted(missing)}")
    if only:
        loaded = [case for case in loaded if case.name in only]

    httpx = import_module("httpx")
    answered_by: Counter[str] = Counter()
    read_json = httpx.Response.json

    def read(response: Any, **options: Any) -> Any:
        body = tidy(read_json(response, **options))
        answered_by[str(body.get("model"))] += 1
        return body

    httpx.Response.json = read
    model = Model(runner.call_llm, (httpx.TransportError,))
    vars(runner)["call_llm"] = model
    results = asyncio.run(
        runner.run_cases(
            loaded,
            model=config.default_model,
            config=config,
            tool_loadout=tools,
            concurrency=concurrency,
        )
    )
    address = urlsplit(os.environ.get("LLM_URL", ""))
    note = {
        "source": str(source),
        "model": os.environ.get("LLM_MODEL"),
        "address": f"{address.hostname}{address.path}",
        "answered_by": answered_by,
        "sent": sorted(model.sent),
        "tools": len(tools),
        "calls": model.calls,
        "failed_calls": len(model.failures),
        "unusable_replies": model.unusable,
        "tokens": model.tokens,
    }
    print(json.dumps(note))
    for result in results:
        row = {"task_id": result.case.name, "outcome": outcome(result)}
        print(json.dumps({**row, "expected": result.case.expected, "picked": picks(result)}))
    if model.stopped:
        raise SystemExit(f"Stopped after {model.calls} calls. {model.stopped}")
    if model.unanswered and not all(hasattr(result, "rep_picks") for result in results):
        raise SystemExit(f"{model.unanswered} cases got no answer: {model.failures[-1]}")
    right = sum(outcome(result) == "pass" for result in results)
    if right < at_least:
        raise SystemExit(
            f"Only {right} of {len(results)} picks are right, and {at_least} are needed. If both "
            "versions fail alike, a comparison would say PASS."
        )
    if out is None:
        return
    with out.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["task_id", "outcome"])
        writer.writerows([result.case.name, outcome(result)] for result in results)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="a checkout of decafclaw")
    parser.add_argument("--cases", type=Path, required=True, help="the cases for both versions")
    parser.add_argument("--out", type=Path, help="the file for the grades")
    parser.add_argument("--only", action="append", default=[], help="the name of a case")
    parser.add_argument("--at-least", type=int, default=0, help="fail with fewer right picks")
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args(argv)
    os.environ["DECACLAW_LOAD_DOTENV"] = "0"  # decafclaw spells it this way
    with tempfile.TemporaryDirectory() as home:  # no prompt, skill or setting of a real agent
        os.environ["DATA_HOME"] = home
        grade(
            args.source.resolve(),
            args.cases.resolve(),
            args.out,
            only=args.only,
            at_least=args.at_least,
            concurrency=args.concurrency,
        )


if __name__ == "__main__":
    main()
