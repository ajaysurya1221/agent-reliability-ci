"""Isolated agentstats 0.14.0 bridge. Never imported by the product."""

from __future__ import annotations

import re
from functools import cache, lru_cache, partial
from importlib import import_module
from pathlib import Path
from typing import Any
from unittest.mock import patch

from bench.tuned.archive import Job, digest, dump, load_jobs, output, records, run_jobs, write
from bench.tuned.worlds import Sample, Scenario

COMPARATOR = "agentstats/0.14.0 curated no_regression"


def _no_table(*_: object) -> dict[str, object]:
    return {}


class Gate:
    """Call the real curated no_regression code, including shock and rare-data fallbacks."""

    def __init__(self) -> None:
        if import_module("agentstats").__version__ != "0.14.0":
            raise ValueError("validator requires agentstats 0.14.0")
        self.gate = import_module("agentstats.gate")
        self.policy = import_module("agentstats.policy")
        self.attempt = import_module("agentstats.records").Attempt
        self.reliability = import_module("agentstats.reliability")
        self.row = lru_cache(maxsize=32768)(self._row)

    def _row(self, arm: str, i: int, r: int, outcome: str) -> Any:
        return self.attempt(
            case=str(i),
            run=r,
            arm=arm,
            passed=None if outcome == "?" else outcome == "1",
            infra_error="infra" if outcome == "?" else None,
        )

    def evaluate(
        self, s: Scenario, sample: Sample, *, full: bool = False, followups: bool = False
    ) -> dict[str, tuple[str, int]]:
        n = s.tasks

        def attempts(arm: str, rows: tuple[str, ...]) -> list[Any]:
            return [
                self.row(arm, i, r, value)
                for r, row in enumerate(rows, 1)
                for i, value in enumerate(row)
            ]

        old = attempts("baseline", tuple(r.old for r in sample.rounds[: s.cap]))
        new = attempts("candidate", tuple(r.new for r in sample.rounds[: s.cap]))
        stored = attempts("baseline", sample.committed)
        require = {"no_regression": float(s.margin)}
        if s.errors:
            require["max_infra"] = 0.05

        @cache
        def once(k: int, committed: bool = False) -> tuple[str, int]:
            # For committed comparisons enforce the template's minimum. All primary
            # looks are fixed at 10. Plus-one starts at 2, other reruns at 3.
            minimum = (5 if s.family == "drift" or s.margin * 100 == 2 else 3) if committed else 1
            tier = self.policy.Tier("benchmark", runs=minimum, require=require)
            policy = self.policy.Policy("curated", None, {"benchmark": tier})
            args = (tier, policy, new[: k * n], stored if committed else old[: k * n])
            # No pass@k/pass^k endpoint in this policy. Skip only the unused
            # 4000-resample reliability table, never analysis.compare or the gate.
            with patch.object(self.reliability, "summarize", _no_table):
                result = self.gate.evaluate(*args)
            if full:
                check = self.gate.evaluate(*args)
                if result["overall"] != check["overall"] or result["rows"] != check["rows"]:
                    raise RuntimeError("agentstats full gate disagrees with accelerated call")
            verdict = {
                "PASS": "PASS",
                "INCONCLUSIVE": "INCONCLUSIVE",
                "FAIL": "BLOCK",
                "UNHEALTHY": "ERROR",
            }[result["overall"]]
            detail = next(
                (row["detail"] for row in result["rows"] if row["requirement"] == "no_regression"),
                "",
            )
            match = re.match(r"about (\d+) runs per arm", detail)
            return verdict, int(match[1]) if match else 0

        answers = {"fresh": (once(s.cap)[0], s.cap)}
        if stored:
            minimum = 5 if s.family == "drift" or s.margin * 100 == 2 else 3
            answers["committed"] = (once(minimum, True)[0], minimum)
        if followups:
            for label in ("rerun-once", "plus-one", "follow-advice"):
                k = 2 if label == "plus-one" else 3
                while True:
                    verdict, advice = once(k)
                    if verdict != "INCONCLUSIVE" or k >= s.cap:
                        break
                    if label == "rerun-once":
                        if k != 3:
                            break
                        k = min(6, s.cap)
                    elif label == "plus-one":
                        k += 1
                    elif advice > k:
                        k = min(advice, s.cap)
                    else:
                        break
                answers[label] = (verdict, k)
        return answers


def _worker(item: tuple[Job, Path], *, source: Path, verify_full: int, followups: bool) -> None:
    job, out = item
    gate = Gate()
    scenario = job.scenario
    with output(out / (job.name + ".jsonl.gz")) as rows:
        for i, key, sample, _ in records(source, job):
            result = gate.evaluate(scenario, sample, full=i < verify_full, followups=followups)
            rows.write(dump([i, key, result]) + b"\n")


def external(source: Path, out: Path, workers: int, verify_full: int, followups: bool) -> None:
    jobs = load_jobs(source)
    worker = partial(_worker, source=source, verify_full=verify_full, followups=followups)
    run_jobs(worker, jobs, out, workers)
    write(
        out / "manifest.json",
        dict(
            comparator=COMPARATOR,
            source_sha256=digest(source / "manifest.json"),
            verify_full=verify_full,
            followups=followups,
            checksums={j.name: digest(out / (j.name + ".jsonl.gz")) for j in jobs},
        ),
    )
