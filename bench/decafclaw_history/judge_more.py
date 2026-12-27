"""Four more ways to judge the same answers. They came later than the plan, but before any grading.

    python -m bench.decafclaw_history.judge_more SAMPLES OUT [--at-most DOLLARS]

SAMPLES has the folders that sample.sh wrote. The judge is Jev again, and TYPESAFE_API_KEY has the
key for it.

- `pair` sees what the old and the new version did first with the same message, and says which one
  is better, or that they are equal. It gets each question twice, with the two in both orders. If
  both did the same, or if one answer had nothing usable in it, there is no question to ask.
- `long-key` is the `key` of judge.py, but with the full description of every tool.
- `older-opinion` and `older-key` are the two ways of judge.py with an older version of Jev.

The grades go to OUT, one file for each launch and way. If this breaks off, start it again.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from bench.decafclaw_history.judge import (
    MESSAGE,
    NO_TOOL,
    NONE,
    UNUSABLE,
    Ask,
    Jev,
    did,
    make_key,
    opinions,
    picks,
    scenarios,
)
from bench.decafclaw_history.report import SWITCHES

OLDER = "jev-1.14.0"
WAYS = ("pair", "long-key", "older-opinion", "older-key")
TOGETHER = 24  # questions about cases in one request
Grades = dict[str, bool]  # by case


def pair_question(message: str, one: str, two: str) -> dict[str, Any]:
    return {
        "type": "choice",
        "instructions": f"{MESSAGE} that has the tools in the state:\n\n<message>\n{message}\n"
        f"</message>\n\nAgent One {did(one)}. Agent Two {did(two)}. Which first step is better?",
        "criteria": {
            "one": "The first step of Agent One is better.",
            "two": "The first step of Agent Two is better.",
            "equal": "Both first steps are equally good, or equally bad.",
        },
    }


def better(there: Mapping[str, float], back: Mapping[str, float]) -> str:
    """The most probable answer over both orders. `back` has the two agents the other way round."""
    chances = {
        "old": there["one"] + back["two"],
        "new": there["two"] + back["one"],
        "equal": there["equal"] + back["equal"],
    }
    return max(chances, key=lambda name: chances[name])


def pairs(
    ask: Ask,
    old: Mapping[str, str],
    new: Mapping[str, str],
    messages: Mapping[str, str],
    tools: Mapping[str, str],
) -> tuple[Grades, Grades]:
    """The better one is right and the other one wrong. Two equal ones are both right."""
    found = dict.fromkeys(old, "equal")
    asked: dict[str, str] = {}
    questions: dict[str, Any] = {}
    for n, case in enumerate(old):
        if old[case] == new[case]:
            continue
        if UNUSABLE in (old[case], new[case]):
            found[case] = "new" if old[case] == UNUSABLE else "old"
            continue
        asked[f"q{n}"] = case
        questions[f"q{n}"] = pair_question(messages[case], old[case], new[case])
        questions[f"q{n}-back"] = pair_question(messages[case], new[case], old[case])
    answers = ask({"tools": tools}, questions) if questions else {}
    for q, case in asked.items():
        found[case] = better(answers[q]["probabilities"], answers[f"{q}-back"]["probabilities"])
    return (
        {case: said != "new" for case, said in found.items()},
        {case: said != "old" for case, said in found.items()},
    )


def make_long_key(
    ask: Ask, messages: Mapping[str, str], tools: Mapping[str, str]
) -> dict[str, str]:
    """The tool that the judge itself would call first, by the full descriptions."""
    found: dict[str, str] = {}
    cases = sorted(messages)
    for start in range(0, len(cases), TOGETHER):
        part = {f"q{n}": case for n, case in enumerate(cases[start : start + TOGETHER])}
        questions = {
            q: {
                "type": "choice",
                "instructions": f"{MESSAGE} that has the tools in the state:\n\n<message>\n"
                f"{messages[case]}\n</message>\n\nWhich tool should the agent call first? Choose "
                f"{NONE} if it should answer in words without a tool.",
                "criteria": dict.fromkeys([*tools, NONE]),
            }
            for q, case in part.items()
        }
        answers = ask({"tools": tools}, questions)
        for q, case in part.items():
            choice = answers[q]["choice"]
            found[case] = NO_TOOL if choice == NONE else choice
    return found


def sides(sample: str) -> tuple[tuple[str, str], tuple[str, str]]:
    """The folder and the version of the two sides of a comparison."""
    if sample in SWITCHES:
        before, after = SWITCHES[sample]
        return (before, "new"), (after, "new")
    return (sample, "old"), (sample, "new")


def write(path: Path, grades: Grades) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    with part.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("task_id", "outcome"))
        writer.writerows((case, "pass" if right else "fail") for case, right in grades.items())
    part.rename(path)


class Work:
    """All that is still to do, one job for each launch and way."""

    def __init__(self, newer: Ask, older: Ask, samples: Path, out: Path) -> None:
        self.newer, self.older, self.samples, self.out = newer, older, samples, out
        self.known: dict[str, tuple[dict[str, str], dict[str, str]]] = {}

    def change(self, sample: str) -> tuple[dict[str, str], dict[str, str]]:
        """What the user says in each case, and the tools of the new version."""
        if sample not in self.known:
            folder = self.samples / sample
            tools = json.loads((folder / "new-tools.json").read_text(encoding="utf-8"))
            cases = scenarios(folder / "new-source" / "evals" / "tool_choice")
            self.known[sample] = cases, tools
        return self.known[sample]

    def key(self, sample: str, way: str) -> dict[str, str]:
        """One key for all samples of a change, whichever model answered."""
        file = self.out / f"{sample.split('-')[0]}.{way}.json"
        if not file.exists():
            change = self.change(sample)
            newer = way == "long-key"
            key = make_long_key(self.newer, *change) if newer else make_key(self.older, *change)
            file.write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
        return json.loads(file.read_text(encoding="utf-8"))

    def launches(self, sample: str, version: str) -> dict[str, Path]:
        """The launches with a grade for every case, by the number of their round."""
        return {
            path.name[:3]: path.with_suffix(".stdout")
            for path in sorted((self.samples / sample).glob(f"*-{version}.csv"))
            if re.fullmatch(r"\d{3}-(old|new)\.csv", path.name)
        }

    def by_key(self, launch: Path, way: str, key: Mapping[str, str]) -> None:
        grades = {case: key[case] == tool for case, tool in picks(launch).items()}
        write(self.out / launch.parent.name / f"{launch.stem}.{way}.csv", grades)

    def by_opinion(self, launch: Path) -> None:
        said = opinions(self.older, picks(launch), *self.change(launch.parent.name))
        grades = {case: chance >= 0.5 for case, chance in said.items()}
        write(self.out / launch.parent.name / f"{launch.stem}.older-opinion.csv", grades)

    def by_pair(self, sample: str, before: Path, after: Path) -> None:
        change = self.change(after.parent.name)
        old, new = pairs(self.newer, picks(before), picks(after), *change)
        number = before.name[:3]
        write(self.out / sample / f"{number}-old.pair.csv", old)
        write(self.out / sample / f"{number}-new.pair.csv", new)

    def jobs(self) -> Iterable[Callable[[], None]]:
        names = sorted(path.name for path in self.samples.iterdir() if path.is_dir())
        for name in names:
            self.change(name)
            keys = {way: self.key(name, way) for way in ("long-key", "older-key")}
            for version in ("old", "new"):
                for launch in self.launches(name, version).values():
                    for way, key in keys.items():
                        if not (self.out / name / f"{launch.stem}.{way}.csv").exists():
                            self.by_key(launch, way, key)  # no question, so it is done at once
                    if not (self.out / name / f"{launch.stem}.older-opinion.csv").exists():
                        yield lambda launch=launch: self.by_opinion(launch)
        for sample in [*names, *SWITCHES]:
            (one, old), (two, new) = sides(sample)
            before, after = self.launches(one, old), self.launches(two, new)
            for number in sorted(before.keys() & after.keys()):
                if not (self.out / sample / f"{number}-new.pair.csv").exists():
                    yield lambda s=sample, b=before[number], a=after[number]: self.by_pair(s, b, a)


def run(work: Work, at_once: int) -> int:
    """The first failure ends it, and the rest waits for another start."""
    jobs = list(work.jobs())
    with ThreadPoolExecutor(at_once) as pool:
        try:
            for done in as_completed([pool.submit(job) for job in jobs]):
                done.result()
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise
    return len(jobs)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--at-most", type=float, default=40.0, help="dollars")
    parser.add_argument("--at-once", type=int, default=6)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    spent = args.out / "judge-tokens.txt"
    before = int(spent.read_text(encoding="utf-8")) if spent.exists() else 0
    jev = Jev(os.environ["TYPESAFE_API_KEY"], args.at_most, before)
    try:
        done = run(Work(jev.ask, jev.older(OLDER), args.samples, args.out), args.at_once)
    finally:
        spent.write_text(f"{jev.tokens}\n", encoding="utf-8")
    print(f"{done} jobs done, {jev.tokens} tokens in all, at most {jev.dollars:.2f} dollars")


if __name__ == "__main__":
    main()
