"""Run hermes-agent's own evaluation of the change once for one version, and write the grades.

Each of the 17 tasks runs in a process of its own through their evals/schema_dedupe/worker.py, taken
from the new version for both sides. It runs a real agent with real tools in a temporary folder, and
grades what the agent did. This file starts them, puts the relay in between and writes the results.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from bench.hermes_trial.relay import Relay, sender

ARMS = {"old": "base", "new": "pr"}  # the names in worker.py
TASK_SECONDS = 1800
LOST_SECONDS = 300  # a task that runs out of time after losing this much to the provider: no grade
NO_GRADE = 3  # worker.py ends with this if the agent never got to work or its record is no use
MOST_ERRORS = 4  # ARCI allows this many in all, 1% of the 20 x 17 planned pairs, rounded up


def tasks(work: Path) -> list[str]:
    path = work / "new" / "evals" / "schema_dedupe" / "run.py"
    spec = spec_from_file_location("schema_dedupe_run", path)
    assert spec and spec.loader
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.TASKS)


def run_task(work: Path, version: str, task: str, url: str, relay: Relay) -> dict[str, Any]:
    """The record that worker.py writes, with an outcome for ARCI."""
    if relay.stopped or len(relay.without_grade) > MOST_ERRORS:
        return {"task": task, "outcome": "error", "why": "not started"}
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "cell.json"
        kept = ("PATH", "TMPDIR", "SSL_CERT_FILE")
        worker = work / "new" / "evals" / "schema_dedupe" / "worker.py"
        model = os.environ["LLM_MODEL"]
        why, code = "", 0
        try:
            done = subprocess.run(
                [sys.executable, worker, ARMS[version], model, task, "1", out],
                env={
                    **{name: os.environ[name] for name in kept if name in os.environ},
                    "HOME": folder,
                    "SDD_BASE_TREE": str(work / "old"),
                    "SDD_PR_TREE": str(work / "new"),
                    "SDD_INFERENCE_URL": f"{url}/{task}/v1",
                    "SDD_INFERENCE_KEY": "the-relay-has-it",
                },
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=TASK_SECONDS,
                check=False,
            )
            if code := done.returncode:
                why = f"exit {code}: {done.stderr[-500:]}"
            late = False
        except subprocess.TimeoutExpired:
            why, late = "timeout", True
        record: dict[str, Any] = json.loads(out.read_text()) if out.exists() else {}
    if task in relay.failed:
        outcome, why = "error", relay.failed[task]
    elif late:
        outcome = "error" if relay.lost(task) > LOST_SECONDS else "fail"
    elif code == NO_GRADE and relay.answered[task]:
        outcome = "fail"  # the model did answer, with something that hermes-agent cannot use
    elif code:
        outcome = "error"
    else:
        outcome = "pass" if record.get("score") == 1.0 else "fail"
    if outcome == "error":
        relay.without_grade.append(task)
    shown = {name: record.get(name) for name in ("score", "notes", "tool_calls", "final", "error")}
    return {"task": task, "outcome": outcome, "why": why, **shown}


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--work", type=Path, required=True, help="the folder that setup.sh made")
    parser.add_argument("--version", choices=ARMS, required=True)
    parser.add_argument("--out", type=Path, help="the file for the grades")
    parser.add_argument("--only", action="append", default=[], help="the name of a task")
    parser.add_argument("--at-least", type=int, default=0, help="fail with fewer tasks done right")
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args(argv)
    work = args.work.resolve()
    if args.out is not None and args.out.exists():
        raise SystemExit(f"{args.out} exists")
    wanted = [task for task in tasks(work) if not args.only or task in args.only]
    relay = Relay(sender(os.environ["LLM_URL"], os.environ["LLM_API_KEY"]))
    with relay.serve() as url, ThreadPoolExecutor(args.concurrency) as pool:
        running = [pool.submit(run_task, work, args.version, t, url, relay) for t in wanted]
        records = [each.result() for each in running]
    address = urlsplit(os.environ["LLM_URL"])
    note = {
        "version": args.version,
        "model": os.environ["LLM_MODEL"],
        "address": f"{address.hostname}{address.path}",
        "answered_by": relay.answered_by,
        "calls": relay.calls,
        "failed_calls": len(relay.failures),
        "tokens": relay.tokens,
    }
    print(json.dumps(note))
    for record in records:
        print(json.dumps(record))
    errors = [record for record in records if record["outcome"] == "error"]
    if relay.stopped or len(errors) > MOST_ERRORS:
        why = relay.stopped or errors[0]["why"]
        raise SystemExit(f"{len(errors)} of {len(records)} tasks got no grade. {why}")
    right = sum(record["outcome"] == "pass" for record in records)
    if right < args.at_least:
        raise SystemExit(
            f"Only {right} of {len(records)} tasks are done right, and {args.at_least} are needed. "
            "If both versions fail alike, a comparison would say PASS."
        )
    if args.out is not None:
        with args.out.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["task_id", "outcome"])
            writer.writerows([record["task"], record["outcome"]] for record in records)


if __name__ == "__main__":
    main()
