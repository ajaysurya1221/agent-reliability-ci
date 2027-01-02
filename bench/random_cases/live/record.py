"""Makes the small record files in result/ from the raw folders of the live test.

    python -m bench.random_cases.live.record RAW [--half anthropic] [--out FOLDER]

RAW has one folder for each job and attempt, as the runner wrote it, and events.jsonl with every
start and end. The raw folders also hold the answers of the models. They are not in the repository.
What is kept: every pair of every campaign, the first run of each campaign, every full run, the rule
file of each campaign without the names of the tasks, what each job cost, and the log of the runner.
"""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ElementTree
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

import yaml

from bench.random_cases.live.design import HALVES, Job, added, jobs, part_1, repeats

HERE = Path(__file__).parent
BLOCKED = "Request blocked"
FIRST_RUN = (
    "full.xml",
    "full-log/first-run-incomplete.xml",
    "campaign/discovery/baseline.xml",
    "log/first-run-incomplete.xml",
)
LETTER = {"pass": "P", "fail": "F"}  # everything else is the reason why there is no result


def lines(path: Path) -> Iterator[dict[str, Any]]:
    for line in path.read_text(encoding="utf-8").splitlines():
        yield json.loads(line)


def log(path: Path) -> Iterator[dict[str, Any]]:
    """The log of the runner. A line that was cut when the machine stopped is left out."""
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            print(f"left out a line that is not whole: {line[:80]}")


def short(task: str, model: str) -> str:
    """The name of a task without the name of the model, which is a part of it in one project."""
    return task.replace(f"[openai:{model}", "[MODEL").replace(f"[{model}", "[MODEL")


def results(path: Path, model: str) -> dict[str, str]:
    """P, F or E for each task of a JUnit file."""
    found: dict[str, str] = {}
    for case in ElementTree.parse(path).iter("testcase"):
        name = short(f"{case.get('classname')}::{case.get('name')}", model)
        if name in found:
            raise ValueError(f"{path}: {name} is there twice")
        lost = case.find("error") is not None or case.find("skipped") is not None
        found[name] = "E" if lost else "F" if case.find("failure") is not None else "P"
    return found


def tally(job: Job, folder: Path, count: dict[str, list[int]]) -> None:
    """Adds every run of a task in this attempt to its version: all runs, the ones without a result,
    and why: the AI service had blocked a request, or the time was up."""

    def add(version: str, results: Iterable[tuple[bool, bool, bool]]) -> None:
        row = count.setdefault(f"{job.project} {job.model} {version}", [0, 0, 0, 0])
        for lost, blocked, late in results:
            for at, yes in enumerate((True, lost, lost and blocked, lost and late)):
                row[at] += yes

    def read(path: Path) -> Iterator[tuple[bool, bool, bool]]:
        try:
            found = ElementTree.parse(path)
        except ElementTree.ParseError:  # an attempt that was interrupted while it wrote this file
            print(f"left out a file that is not whole: {path}")
            return
        for case in found.iter("testcase"):
            lost = case.find("error") is not None or case.find("skipped") is not None
            yield lost, BLOCKED in ElementTree.tostring(case, encoding="unicode"), False

    # All tasks at once. A file of a run that was not complete has another name.
    for name in FIRST_RUN:
        if (folder / name).exists():
            add(job.old, read(folder / name))
            break
    pairs = folder / "campaign/pairs.jsonl"
    for row in log(pairs) if pairs.exists() else ():
        for side, version in (("baseline", job.old), ("candidate", job.new)):
            path = folder / f"campaign/pairs/{row['pair']:05}/{side}.xml"
            blocked = path.exists() and BLOCKED in path.read_text(encoding="utf-8")
            result = row[side]["result"]
            add(version, [(result not in LETTER, blocked, result == "time limit")])


def letter(side: dict[str, Any]) -> str:
    return LETTER.get(side["result"], "E")


def verdict(path: Path) -> str:
    """The word after "VERDICT: ", as ARCI printed it."""
    return path.read_text(encoding="utf-8").partition("VERDICT: ")[2].partition(" ")[0] or "none"


def campaign(job: Job, folder: Path, names: dict[str, list[str]]) -> dict[str, Any]:
    """One campaign: the rule, and for each pair its task, its order and both results."""
    raw = folder / "campaign"
    rule = yaml.safe_load((raw / "rule.yaml").read_text(encoding="utf-8"))
    tasks = [short(task, job.model) for task in rule["tasks"]]
    suite = f"{job.project} {len(tasks)}"
    if names.setdefault(suite, tasks) != tasks:
        raise ValueError(f"{folder}: another list of tasks than in the other campaigns")
    number = {task: at for at, task in enumerate(rule["tasks"])}
    pairs = [
        f"{number[row['task']]}{'o' if row['first'] == 'baseline' else 'n'}"
        f"{letter(row['baseline'])}{letter(row['candidate'])}"
        for row in lines(raw / "pairs.jsonl")
    ]
    first = results(raw / "discovery/baseline.xml", job.model)
    return {
        "suite": suite,
        "rule": {key: value for key, value in rule.items() if key != "tasks"},
        "rule_sha256": (raw / "rule.sha256").read_text(encoding="utf-8").strip(),
        "first_run": "".join(first[task] for task in tasks),
        "pairs": " ".join(pairs),
        "verdict": verdict(raw / "verdict.txt"),
        "decided": (raw / "decision.json").exists(),
        "report": verdict(folder / "report.md"),
        "report_exit": int((folder / "report.exit").read_text(encoding="utf-8")),
    }


def pairs_of(folder: Path) -> int:
    """How many pairs a campaign had when it stopped. A full run has none."""
    path = folder / "campaign/pairs.jsonl"
    return path.read_bytes().count(b"\n") if path.exists() else 0


def record(raw: Path, half: str) -> dict[str, Any]:
    events = list(log(raw / "events.jsonl"))
    names: dict[str, list[str]] = {}
    campaigns: dict[str, Any] = {}
    full: dict[str, Any] = {}
    started = {(e["job"], e["try"]): e["at"] for e in events if e["what"] == "start"}
    ended = {(e["job"], e["try"]): e for e in events if e["what"] == "end"}
    planned = {job.name: job for job in jobs(half)}
    counted: dict[str, list[int]] = {}
    for name, number in started:
        tally(planned[name], raw / name / f"a{number}", counted)
    again = [
        {
            "job": name,
            "try": number,
            "why": ended[name, number]["result"] if (name, number) in ended else "interrupted",
            "pairs": pairs_of(raw / name / f"a{number}"),
            "usd": ended[name, number]["usd"] if (name, number) in ended else 0.0,
        }
        for name, number in started
        if (name, number) not in ended or ended[name, number]["result"] != "ok"
    ]
    for (name, number), end in ended.items():
        if end["result"] != "ok":
            continue
        job, folder = planned[name], raw / name / f"a{number}"
        about = {
            "began": started[name, number],
            "minutes": round((end["at"] - started[name, number]) / 60, 1),
            "usd": end["usd"],
        }
        if job.what == "campaign":
            campaigns[name] = {**campaign(job, folder, names), **about}
        else:
            found = results(folder / "full.xml", job.model)
            full[name] = {"suite": f"{job.project} {len(found)}", "results": found, **about}
    for run in full.values():  # the same order of the tasks as in the campaigns
        found, suite = run["results"], run["suite"]
        if set(names.setdefault(suite, sorted(found))) != set(found):
            raise ValueError(f"{suite}: a full run has other tasks than the campaigns")
        run["results"] = "".join(found[task] for task in names[suite])
    done, begun = set(campaigns) | set(full), {name for name, _ in started}
    return {
        "half": half,
        "running": events[-1]["what"] != "all done"
        and events[-1].get("why") not in ("money", "STOP file"),
        "models": list(HALVES[half]),
        "missing": sorted(({job.name for job in part_1(half)} | begun) - done),
        "not_started": sorted({job.name for job in [*added(half), *repeats(half)]} - begun),
        "again": again,
        "lost_tasks": dict(sorted(counted.items())),  # version: runs, lost, blocked, late
        "stops": [e["why"] for e in events if e["what"] == "stopped" and e["why"] != "money"],
        "tasks": names,
        "campaigns": dict(sorted(campaigns.items())),
        "full": dict(sorted(full.items())),
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("--half", choices=sorted(HALVES), default="anthropic")
    parser.add_argument("--out", type=Path, default=HERE / "result")
    args = parser.parse_args(argv)
    found = record(args.raw, args.half)
    args.out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(found, indent=1, ensure_ascii=False) + "\n"
    (args.out / f"{args.half}.json").write_text(text, encoding="utf-8")
    (args.out / f"{args.half}-log.jsonl").write_bytes((args.raw / "events.jsonl").read_bytes())
    for what in ("campaigns", "full", "missing", "not_started", "again"):
        print(f"{what}: {len(found[what])}")


if __name__ == "__main__":
    main()
