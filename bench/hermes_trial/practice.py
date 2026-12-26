"""Practise the comparison with a fake model: three runs with a known right answer, at no cost.

    python -m bench.hermes_trial.practice --work WORK --out OUT

WORK comes from setup.sh. This fails if a run ends in another way than it should, or if hermes-agent
sent something else than expected.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bench.hermes_trial.fake_model import TASKS, FakeModel

HERE = Path(__file__).resolve().parent
ARMS = {"baseline": "old", "candidate": "new"}


@dataclass(frozen=True)
class Practice:
    name: str
    about: str
    old: float  # the chance that the fake model does a task right
    new: float
    verdict: str
    exit_code: int
    answers: int | None = None  # after this many, the credit runs out in the next started task


PRACTICES = (
    Practice("no-loss", "The new version is as good as the old one", 0.99, 0.99, "PASS", 0),
    Practice("loss", "The new version does fewer tasks right", 0.99, 0.6, "BLOCK", 1),
    Practice("no-credit", "The account runs out in round 1", 0.99, 0.99, "ERROR", 3, answers=50),
)


@dataclass
class Outcome:
    practice: Practice
    exit_code: int
    text: str
    launches: list[dict[str, Any]]  # in order, each with the records of its tasks
    model: FakeModel
    last_words: str = ""  # what the last launch wrote to stderr
    problems: list[str] = field(default_factory=list[str])

    @property
    def verdict(self) -> str:
        found = [line for line in self.text.splitlines() if line.startswith("VERDICT: ")]
        return found[-1].removeprefix("VERDICT: ").split()[0] if found else "none"

    def graded_right(self, version: str, task: str | None = None) -> tuple[int, int]:
        """How many runs got the grade "pass", and of how many."""
        records = [
            record["outcome"]
            for launch in self.launches
            if launch["version"] == version
            for record in launch["records"]
            if task in (None, record["task"])
        ]
        return records.count("pass"), len(records)


def launches(campaign: Path) -> list[dict[str, Any]]:
    """What launch.py noted about each launch, in order."""
    found: list[dict[str, Any]] = []
    for log in sorted(campaign.glob("*/*.stdout"), key=lambda log: log.stat().st_mtime_ns):
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        if lines:
            found.append({"arm": log.stem, **lines[0], "records": lines[1:]})
    return found


def last_words(campaign: Path) -> str:
    logs = sorted(campaign.glob("*/*.stderr"), key=lambda log: log.stat().st_mtime_ns)
    return "".join(log.read_text(encoding="utf-8") for log in logs[-1:])


def check(outcome: Outcome) -> list[str]:
    """Everything that is not as it should be."""
    practice, model = outcome.practice, outcome.model
    found = [f"hermes-agent sent something unexpected: {text}" for text in model.refused[:3]]
    if (outcome.verdict, outcome.exit_code) != (practice.verdict, practice.exit_code):
        found.append(
            f"{outcome.verdict}, exit {outcome.exit_code}, "
            f"and not {practice.verdict}, exit {practice.exit_code}"
        )
    if any(launch["version"] != ARMS[launch["arm"]] for launch in outcome.launches):
        found.append("a launch ran the wrong version")
    if practice.answers is None:
        for arm, version in ARMS.items():
            expected = sum(launch["arm"] == arm for launch in outcome.launches)
            wrong = [task for task in TASKS if model.runs[version, task] != expected]
            if wrong or not expected:
                found.append(f"{version}: not every task ran {expected} times: {wrong}")
            harsh = [
                task
                for task in TASKS
                if outcome.graded_right(version, task)[0] < model.solved[version, task]
            ]
            if harsh:
                found.append(f"{version}: solved, but graded as wrong: {harsh}")
    else:
        if "no credit left" not in outcome.last_words:
            found.append("the last launch does not say that the credit ran out")
        records = [record for launch in outcome.launches for record in launch["records"]]
        if not any(record["outcome"] == "error" and record.get("tool_calls") for record in records):
            found.append("no task was refused in the middle of its work, so this shows too little")
    return found


def run(practice: Practice, work: Path, out: Path) -> Outcome:
    model = FakeModel({"old": practice.old, "new": practice.new}, limit=practice.answers)
    campaign = out / practice.name
    with model.serve() as url:
        done = subprocess.run(
            [HERE / "compare.sh", work, campaign],
            env={
                "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
                "LLM_URL": url,
                "LLM_MODEL": "fake",
                "LLM_API_KEY": "none",
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
    (out / f"{practice.name}.txt").write_text(done.stdout, encoding="utf-8")
    outcome = Outcome(
        practice, done.returncode, done.stdout, launches(campaign), model, last_words(campaign)
    )
    outcome.problems = check(outcome)
    return outcome


def report(outcomes: Sequence[Outcome]) -> str:
    lines = [
        "# Practice run with a fake model",
        "",
        "No real model was called, so this says nothing about hermes-agent.",
        "",
        "| Practice | Old: chance, grades | New: chance, grades | Expected | Got | Launches | OK |",
        "|---|---:|---:|---|---|---:|---|",
    ]
    for outcome in outcomes:
        practice = outcome.practice
        ok = "no" if outcome.problems else "yes"
        old, new = ("{} of {}".format(*outcome.graded_right(version)) for version in ("old", "new"))
        lines.append(
            f"| {practice.about} | {practice.old:.0%}, {old} | {practice.new:.0%}, {new} "
            f"| {practice.verdict} | {outcome.verdict} | {len(outcome.launches)} | {ok} |"
        )
    for outcome in outcomes:
        name = outcome.practice.name
        lines += ["", *(f"- {name}: {problem}" for problem in outcome.problems)]
        if outcome.problems:
            lines.append(f"- {name}: see {name}.txt and the .stderr files in {name}/")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--work", type=Path, required=True, help="the folder that setup.sh made")
    parser.add_argument("--out", type=Path, required=True, help="a new folder for the records")
    args = parser.parse_args(argv)
    work, out = args.work.resolve(), args.out.resolve()
    out.mkdir()
    with ThreadPoolExecutor() as pool:
        running = [pool.submit(run, practice, work, out) for practice in PRACTICES]
        outcomes = [each.result() for each in running]
    text = report(outcomes)
    (out / "report.md").write_text(text, encoding="utf-8")
    print(text, end="")
    return int(any(outcome.problems for outcome in outcomes))


if __name__ == "__main__":
    raise SystemExit(main())
