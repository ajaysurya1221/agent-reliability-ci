"""Practise the comparison with a fake model: four runs with a known right answer, at no cost.

    python -m bench.decafclaw_trial.practice --work WORK --out OUT

WORK comes from setup.sh. This fails if a run ends in another way than it should, or if decafclaw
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

from bench.decafclaw_trial.fake_model import FakeModel, read_cases

HERE = Path(__file__).resolve().parent
CASES = 72


@dataclass(frozen=True)
class Practice:
    name: str
    about: str
    old: float  # the chance that the fake model picks the right tool
    new: float
    verdict: str
    exit_code: int
    silent: float = 0  # the share of empty replies to the new version
    answers: int | None = None  # it refuses every request after this many


PRACTICES = (
    Practice("no-loss", "The new version is as good as the old one", 0.9, 0.9, "PASS", 0),
    Practice("loss", "The new version picks the right tool less often", 0.9, 0.6, "BLOCK", 1),
    Practice("silence", "The new version often answers with nothing", 0.9, 0.9, "BLOCK", 1, 0.4),
    Practice("no-credit", "The account runs out in round 1", 0.9, 0.9, "ERROR", 3, answers=100),
)


@dataclass
class Outcome:
    practice: Practice
    exit_code: int
    text: str
    launches: list[dict[str, Any]]
    model: FakeModel
    problems: list[str] = field(default_factory=list[str])

    @property
    def verdict(self) -> str:
        found = [line for line in self.text.splitlines() if line.startswith("VERDICT: ")]
        return found[-1].removeprefix("VERDICT: ").split()[0] if found else "none"


def launches(campaign: Path) -> list[dict[str, Any]]:
    """What grade.py noted about each launch, in order."""
    found: list[dict[str, Any]] = []
    for log in sorted(campaign.glob("*/*.stdout")):
        first = log.read_text(encoding="utf-8").partition("\n")[0]
        if first.startswith("{"):
            found.append({"arm": log.stem, "round": log.parent.name, **json.loads(first)})
    return found


def check(outcome: Outcome, work: Path) -> list[str]:
    """Everything that is not as it should be."""
    practice, model = outcome.practice, outcome.model
    found = [f"decafclaw sent something unexpected: {text}" for text in model.refused[:3]]
    if (outcome.verdict, outcome.exit_code) != (practice.verdict, practice.exit_code):
        found.append(
            f"{outcome.verdict}, exit {outcome.exit_code}, "
            f"and not {practice.verdict}, exit {practice.exit_code}"
        )
    source = {"baseline": str(work / "old"), "candidate": str(work / "new")}
    sent = {
        arm: {
            digest
            for launch in outcome.launches
            if launch["arm"] == arm
            for digest in launch["sent"]
        }
        for arm in source
    }
    if any(len(digests) != 1 for digests in sent.values()) or sent["baseline"] == sent["candidate"]:
        found.append(
            f"each version should send its own prompt and tools, the same every time: {sent}"
        )
    if any(launch["source"] != source[launch["arm"]] for launch in outcome.launches):
        found.append("a launch ran the wrong version")
    if practice.answers is None:
        for version, arm in (("old", "baseline"), ("new", "candidate")):
            expected = CASES * sum(launch["arm"] == arm for launch in outcome.launches)
            if model.requests[version] != expected:
                found.append(f"{model.requests[version]} calls for {version} and not {expected}")
    return found


def run(practice: Practice, work: Path, out: Path) -> Outcome:
    cases = read_cases(work / "new" / "evals" / "tool_choice")
    if len(cases) != CASES or cases != read_cases(work / "old" / "evals" / "tool_choice"):
        raise SystemExit(f"expected the same {CASES} cases in both versions")
    model = FakeModel(
        cases,
        {"old": practice.old, "new": practice.new},
        silent={"new": practice.silent},
        limit=practice.answers,
    )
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
    outcome = Outcome(practice, done.returncode, done.stdout, launches(campaign), model)
    outcome.problems = check(outcome, work)
    return outcome


def report(outcomes: Sequence[Outcome]) -> str:
    lines = [
        "# Practice run with a fake model",
        "",
        "No real model was called, so this says nothing about decafclaw.",
        "",
        "| Practice | Right tool, old | Right tool, new | Expected | Got | Launches | OK |",
        "|---|---:|---:|---|---|---:|---|",
    ]
    for outcome in outcomes:
        practice = outcome.practice
        ok = "no" if outcome.problems else "yes"
        lines.append(
            f"| {practice.about} | {practice.old:.0%} | {practice.new:.0%} | {practice.verdict} "
            f"| {outcome.verdict} | {len(outcome.launches)} | {ok} |"
        )
    model = outcomes[0].model
    lines += ["", "| Version | Characters in one call |", "|---|---:|"]
    for version in ("old", "new"):
        count = model.requests[version]
        lines.append(f"| {version} | {model.characters[version] // count if count else 0:,} |")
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
