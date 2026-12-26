"""Ask one version of decafclaw which tool it picks for each case, and write the grades for ARCI.

This file runs in decafclaw's own environment and imports nothing from ARCI. It calls decafclaw's
tool-choice evaluation as `python -m decafclaw.eval.tool_choice` does, with two differences:
a call that fails for a passing reason is made again, and a case without an answer is an error and
not a wrong answer.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Awaitable, Callable, Sequence
from importlib import import_module
from pathlib import Path
from typing import Any

ATTEMPTS = 5
LONGEST_WAIT = 30.0
Call = Callable[..., Awaitable[dict[str, Any]]]


class NoAnswer(Exception):
    """The provider replied, but without anything from the model."""


def _status(error: Exception) -> int | None:
    """The HTTP status behind an error, or None for a lost connection or a timeout."""
    return getattr(getattr(error, "response", None), "status_code", None)


def _wait(error: Exception, attempt: int) -> float:
    headers = getattr(getattr(error, "response", None), "headers", None) or {}
    try:
        asked = float(headers.get("retry-after", ""))
    except ValueError:
        asked = 2.0**attempt
    return min(max(asked, 0.0), LONGEST_WAIT)


class Model:
    """Stands in for decafclaw's call_llm, and notes what was sent and what went wrong."""

    def __init__(
        self, call: Call, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    ) -> None:
        self.call = call
        self.sleep = sleep
        self.sent: set[str] = set()  # digests of the system prompt with the tools
        self.calls = 0
        self.errors: list[str] = []

    async def __call__(self, config: object, messages: list[Any], **options: Any) -> dict[str, Any]:
        same = json.dumps([messages[0], options.get("tools")], sort_keys=True)
        self.sent.add(hashlib.sha256(same.encode()).hexdigest())
        for attempt in range(ATTEMPTS):
            self.calls += 1
            try:
                reply = await self.call(config, messages, **options)
                # decafclaw reads an empty reply as "the model chose no tool", and one case wants
                # exactly that.
                if reply.get("finish_reason") == "error" or not (
                    reply.get("tool_calls") or reply.get("content")
                ):
                    raise NoAnswer(f"finish_reason {reply.get('finish_reason')!r}")
                return reply
            except Exception as error:
                self.errors.append(f"{type(error).__name__}: {error}"[:300])
                status = _status(error)
                final = status is not None and status != 429 and status < 500
                if final or attempt == ATTEMPTS - 1:
                    raise
                await self.sleep(_wait(error, attempt))
        raise AssertionError("unreachable")


def outcome(result: Any) -> str:
    """decafclaw makes one call for each case here, and lists no pick if that call failed."""
    if not result.rep_picks:
        return "error"
    return "pass" if result.passed else "fail"


def grade(source: Path, cases: Path, out: Path, concurrency: int) -> None:
    sys.path.insert(0, str(source / "src"))
    package = Path(str(import_module("decafclaw").__file__)).resolve()
    if not package.is_relative_to(source):
        raise SystemExit(f"decafclaw came from {package} and not from {source}")
    runner = import_module("decafclaw.eval.tool_choice.runner")
    config = import_module("decafclaw.config").load_config()
    import_module("decafclaw.llm").init_providers(config)
    tools = import_module("decafclaw.eval.tool_choice.loadout").build_full_tool_loadout(config)
    loaded = import_module("decafclaw.eval.tool_choice.case").load_cases(cases)
    if not loaded or len({case.name for case in loaded}) != len(loaded):
        raise SystemExit(f"no cases, or two with one name, in {cases}")
    offered = {tool["function"]["name"] for tool in tools} | {runner.NO_TOOL}
    if missing := {case.expected for case in loaded} - offered:
        raise SystemExit(f"cases want tools that decafclaw did not load: {sorted(missing)}")

    model = Model(runner.call_llm)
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
    print(
        json.dumps(
            {
                "source": str(source),
                "sent": sorted(model.sent),
                "tools": len(tools),
                "calls": model.calls,
                "errors": len(model.errors),
            }
        )
    )
    for result in results:
        row = {"task_id": result.case.name, "outcome": outcome(result)}
        print(json.dumps({**row, "expected": result.case.expected, "picked": result.rep_picks}))
    if all(outcome(result) == "error" for result in results):
        raise SystemExit(f"The model answered none of the {len(results)} cases. {model.errors[0]}")
    with out.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["task_id", "outcome"])
        writer.writerows([result.case.name, outcome(result)] for result in results)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="a checkout of decafclaw")
    parser.add_argument("--cases", type=Path, required=True, help="the cases for both versions")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args(argv)
    os.environ["DECACLAW_LOAD_DOTENV"] = "0"  # decafclaw spells it this way
    with tempfile.TemporaryDirectory() as home:  # no prompt, skill or setting of a real agent
        os.environ["DATA_HOME"] = home
        grade(args.source.resolve(), args.cases.resolve(), args.out, args.concurrency)


if __name__ == "__main__":
    main()
