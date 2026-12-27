"""One launch: ask the decafclaw in this folder which tool it picks for each of its own cases.

This runs in decafclaw's environment, in a folder with one version of it. LLM_URL is the address of
Anthropic's or OpenAI's API up to /v1. The grading is the same as in the first trial, and the relay
stands in between, so that repeated input costs little.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from importlib import import_module
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[2]))

from bench.decafclaw_history.relay import Relay, sender
from bench.decafclaw_trial.grade import grade


def build_prompt_once(source: Path) -> None:
    """decafclaw searches all of its skills again for every case, and finds the same ones."""
    sys.path.insert(0, str(source / "src"))
    runner = import_module("decafclaw.eval.tool_choice.runner")
    build, built = runner.load_system_prompt, list[Any]()

    def once(config: object) -> Any:
        if not built:
            built.append(build(config))
        return built[0]

    vars(runner)["load_system_prompt"] = once


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(), help="a copy of decafclaw")
    parser.add_argument("--cases", type=Path, help="other cases than the ones in this copy")
    parser.add_argument("--out", type=Path, required=True, help="the file for the grades")
    parser.add_argument("--skip", action="append", default=[], help="the name of a case")
    parser.add_argument("--model", help="another model than LLM_MODEL")
    parser.add_argument(
        "--other", action="store_true", help="ask at OTHER_LLM_URL, with OTHER_LLM_API_KEY"
    )
    parser.add_argument("--tools", type=Path, help="write the descriptions of the tools here")
    parser.add_argument("--calls-at-once", type=int, default=8)
    parser.add_argument("--complete", action="store_true", help="fail if a call got no answer")
    args = parser.parse_args(argv)
    source = args.source.resolve()
    if args.model:
        os.environ["LLM_MODEL"] = args.model
    provider = "OTHER_LLM" if args.other else "LLM"
    address = os.environ[f"{provider}_URL"]
    relay = Relay(sender(address, os.environ[f"{provider}_API_KEY"]))
    os.environ["DECACLAW_LOAD_DOTENV"] = "0"  # decafclaw spells it this way
    os.environ["TABSTACK_API_KEY"] = "unused"  # it loads these tools only with a key
    with tempfile.TemporaryDirectory() as home, relay.serve() as url:
        os.environ["DATA_HOME"] = home  # no prompt, skill or setting of a real agent
        os.environ["LLM_URL"] = url
        build_prompt_once(source)
        try:
            grade(
                source,
                (args.cases or source / "evals" / "tool_choice").resolve(),
                args.out.resolve(),
                skip=args.skip,
                concurrency=args.calls_at_once,
            )
        finally:
            for answer in relay.answers:
                print(json.dumps({"answer": answer}))
            print(json.dumps({"relay": relay.tokens, "stops": relay.stops, "address": address}))
    if args.tools:
        args.tools.write_text(json.dumps(relay.tools, indent=1) + "\n", encoding="utf-8")
    if args.complete:
        with args.out.open(encoding="utf-8", newline="") as stream:
            missing = [
                row["task_id"] for row in csv.DictReader(stream) if row["outcome"] == "error"
            ]
        if missing:
            raise SystemExit(f"no answer for {', '.join(missing)}")


if __name__ == "__main__":
    main()
