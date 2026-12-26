"""The registered test of ``arci compare``. See REGISTRATION.md for what it must show.

Usage: run.py all --out results.json [--comparisons 1000] [--workers N]
       run.py judge results.json
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import gzip
import io
import json
import os
import random
import shutil
import sys
import tempfile
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from fractions import Fraction
from functools import cache
from itertools import combinations
from math import comb
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from arci.cli import main as arci_main  # noqa: E402
from arci.compare import cli as command  # noqa: E402
from arci.compare.grades import Table  # noqa: E402
from arci.importers.promptfoo import task_id as promptfoo_name  # noqa: E402
from tests.unit.compare import formats  # noqa: E402

# Other seeds are for trying the script out. The registered run uses the default.
VERSION = os.environ.get("COMPARE_CHECK_SEEDS", "compare-check/1")
SIZES = (60, 300)
CHANGES = ("better", "worse", "none", "mixed")
ZERO = ("none", "mixed")
ALL = (
    "jsonl",
    "csv",
    "skill-creator",
    "claude-plugin-eval",
    "swebench",
    "promptfoo",
    "inspect",
    "harbor",
)
NO_RUNS = "failures rerun, no --runs"
# skill-creator leaves a run without a grade out of its file, so it cannot say why it is missing.
# SWE-bench and Inspect files carry no mark of what graded one test.
FORMATS: dict[str, tuple[str, ...]] = {
    "complete": ALL,
    "crash": tuple(name for name in ALL if name != "skill-creator"),
    "gone from NEW": ALL,
    "judge down": tuple(name for name in ALL if name != "skill-creator"),
    "gone from both": ALL,
    "never graded twice": tuple(name for name in ALL if name != "skill-creator"),
    "check changed": ("jsonl", "csv", "skill-creator", "claude-plugin-eval", "promptfoo"),
    "failures rerun": ("jsonl", "csv", "skill-creator", "claude-plugin-eval", "harbor"),
    "three tests": ALL,
    NO_RUNS: ("jsonl", "csv", "skill-creator", "claude-plugin-eval", "harbor"),
    "judge down, saved as zero": ALL,
    "check changed, no mark": ALL,
    "gone from both, no list": ALL,
    "failures rerun, last one kept": ALL,
}
VISIBLE = tuple(FORMATS)[:9]
COUNTED = ("main", "second", "plain", "strict", "reading")


# --- making up results


@dataclass
class Made:
    """Two sets of results as marks, what a reader must find in them, and the options to give."""

    old: dict[str, str]
    new: dict[str, str]
    changed: set[str] = field(default_factory=set[str])
    plan: list[str] | None = None
    options: list[str] = field(default_factory=list[str])
    missing: Counter[tuple[str, str, str]] = field(default_factory=Counter[tuple[str, str, str]])
    extra: int = 0


def make(situation: str, size: int, change: str, chance: random.Random) -> Made:
    count = 3 if situation == "three tests" else size
    names = [f"case-{index:03d}" for index in range(count)]
    old_rates = [chance.uniform(0.3, 0.7) for _ in names]
    steps = {
        "better": [0.2] * count,
        "worse": [-0.2] * count,
        "none": [0.0] * count,
        "mixed": [(0.3, -0.3)[index % 2] for index in range(count)],
    }[change]
    if count % 2 and change == "mixed":
        steps[-1] = 0.0
    new_rates = [rate + step for rate, step in zip(old_rates, steps, strict=True)]
    old = {name: "PF"[chance.random() >= rate] for name, rate in zip(names, old_rates, strict=True)}
    new = {name: "PF"[chance.random() >= rate] for name, rate in zip(names, new_rates, strict=True)}
    made = Made(old, new)
    if situation == "crash":
        for name in names:
            if new[name] == "F" and chance.random() < 0.5:
                new[name] = "E"
                made.missing[name, "new", "crashed"] = 1
    elif situation == "gone from NEW":
        for name in names:
            if new[name] == "F" and chance.random() < 0.7:
                new[name] = "."
                made.missing[name, "new", "absent"] = 1
    elif situation.startswith("judge down"):
        for name in names:
            if chance.random() < 0.25:
                if situation == "judge down":
                    new[name] = "N"
                    made.missing[name, "new", "no grade"] = 1
                else:
                    new[name] = "F"
    elif situation.startswith("gone from both"):
        lost = [name for name in names if new[name] == "F" and chance.random() < 0.7]
        for name in lost:
            del old[name], new[name]
        if situation == "gone from both":
            made.plan = names
            for name in lost:
                made.missing[name, "old", "absent"] = made.missing[name, "new", "absent"] = 1
    elif situation == "never graded twice":
        for index, name in enumerate(names):
            side = ("new", "old")[index % 2]
            getattr(made, side)[name] = "N"
            made.missing[name, side, "no grade"] = 1
    elif situation.startswith("check changed"):
        for name in names:
            if chance.random() < 0.3:
                if new[name] == "P" and chance.random() < 0.5:
                    new[name] = "F"
                if situation == "check changed":
                    made.changed.add(name)
                    for side in ("old", "new"):
                        made.missing[name, side, "different check"] = 1
    elif situation.startswith("failures rerun"):
        for name, rate in zip(names, new_rates, strict=True):
            while len(new[name]) < 3 and new[name][-1] == "F":
                new[name] += "PF"[chance.random() >= rate]
            if situation == "failures rerun, last one kept":
                new[name] = new[name][-1]
            else:
                made.extra += len(new[name]) - 1
        if situation == "failures rerun":
            made.options = ["--runs", "1"]
    return made


# --- writing the files


def _rows(tests: Mapping[str, str], changed: set[str]) -> list[dict[str, object]]:
    outcomes = {"P": "pass", "F": "fail", "E": "error", "N": None}
    several = any(len(marks) > 1 for marks in tests.values())
    return [
        {
            "task_id": name,
            "outcome": outcomes[mark],
            "task_checksum": "strict" if name in changed else "usual",
            **({"round": number} if several else {}),
        }
        for name, marks in tests.items()
        for number, mark in enumerate(marks, 1)
        if mark != "."
    ]


def write(folder: Path, kind: str, made: Made) -> list[str]:
    """Write both sides in one format and return the arguments of the command."""
    sides = {"old": (made.old, set[str]()), "new": (made.new, made.changed)}
    present = {
        side: {name: marks for name, marks in tests.items() if marks != "."}
        for side, (tests, _) in sides.items()
    }
    arguments: list[str] = []
    for side, (tests, changed) in sides.items():
        frozen = frozenset(changed)
        path = folder / f"{side}.json"
        if kind in ("jsonl", "csv"):
            rows = _rows(tests, changed)
            path = folder / f"{side}.{kind}"
            if kind == "jsonl":
                path.write_text("".join(json.dumps(row) + "\n" for row in rows), "utf-8")
            else:
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
        elif kind == "skill-creator":
            texts = {f"{side}/{name}": ["1", "2", "3", "strict"] for name in changed}
            formats.dump(path, formats.skill_creator({side: tests}, texts))
        elif kind == "claude-plugin-eval":
            formats.dump(path, formats.plugin_eval({"with": present[side]}, changed=frozen))
        elif kind == "swebench":
            formats.dump(path, formats.swebench(tests))
        elif kind == "promptfoo":
            formats.dump(path, formats.promptfoo({(0, "p"): present[side]}, changed=frozen))
        elif kind == "inspect":
            formats.dump(path, formats.inspect_log(tests))
        else:
            path = formats.harbor_job(folder / side, present[side])
        arguments.append(str(path))
    if made.plan is not None:
        names = made.plan
        if kind == "promptfoo":
            names = [promptfoo_name({"description": name, "vars": {}}) for name in names]
        plan = folder / "plan.txt"
        plan.write_text("\n".join(names), "utf-8")
        arguments += ["--plan", str(plan)]
    return [*arguments, *made.options]


def ask(arguments: Sequence[str]) -> dict[str, Any] | None:
    """Run the real command and return its answer, or None when it refuses.

    ``tests`` is added to the answer: the grades that counted, test by test, as the command itself
    aligned them.
    """
    seen: list[Table] = []
    align = command.align

    def listen(*sides: Any, **options: Any) -> Table:
        seen.append(align(*sides, **options))
        return seen[-1]

    command.align = listen
    shown = io.StringIO()
    try:
        with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(io.StringIO()):
            code = arci_main(["compare", *arguments, "--json", "-"])
    finally:
        command.align = align
    if code != 0:
        return None
    tests = {
        pair.name: [
            "".join("P" if grade == 1 else "F" if grade == 0 else "?" for grade in cell.grades)
            for cell in (pair.old, pair.new)
        ]
        for pair in seen[-1].tests
    }
    return {**json.loads(shown.getvalue()), "tests": tests}


def misread(situation: str, kind: str, made: Made, data: dict[str, Any]) -> bool:
    """Whether the answer rests on other tests, runs or grades than the ones made up."""

    def shown(name: str) -> str:
        """The name in the answer. ARCI makes a longer one for promptfoo, which has none."""
        return promptfoo_name({"description": name, "vars": {}}) if kind == "promptfoo" else name

    found: Counter[tuple[str, str, str]] = Counter()
    for entry in data["missing"]:
        found[entry["test"], entry["side"], entry["why"]] += entry["runs"]
    names = made.plan if made.plan is not None else list(made.old.keys() | made.new.keys())
    wanted = {(shown(name), side, why): runs for (name, side, why), runs in made.missing.items()}
    if found != wanted or data["plan"]["tests"] != len(names):
        return True

    def counted(side: Mapping[str, str], name: str) -> str:
        """The grades that must count: the planned runs, unless the check changed."""
        runs = side.get(name, "")[: None if situation == NO_RUNS else 1]
        return "" if name in made.changed else "".join(mark for mark in runs if mark in "PF")

    if data["tests"] != {
        shown(name): [counted(made.old, name), counted(made.new, name)] for name in names
    }:
        return True
    planned: tuple[object, object] = ([1, 1], [0, made.extra])
    if situation == NO_RUNS:
        planned = (None, [0, 0])
    if (data["plan"]["runs"], data["plan"]["extra_runs"]) != planned:
        return True
    for side, marks in (("old", made.old), ("new", made.new)):
        grades = [mark for text in marks.values() for mark in text if mark in "PF"]
        rate = 100 * grades.count("P") / len(grades)
        if data[side]["graded"] != len(grades) or abs(data["lines"][0][side] - rate) > 1e-9:
            return True
    return False


# --- the two scripts


@cache
def _sign_test(up: int, down: int) -> str:
    moved, most = up + down, max(up, down)
    if not moved:
        return "cannot tell"
    tail = sum(comb(moved, count) for count in range(most, moved + 1))
    if 2 * tail * 20 > 2**moved:
        return "cannot tell"
    return "better" if up > down else "worse"


def plain(made: Made) -> str:
    up = down = 0
    for name, marks in made.old.items():
        first = [mark for mark in marks if mark in "PF"]
        second = [mark for mark in made.new.get(name, "") if mark in "PF"]
        if first and second:
            change = second.count("P") * len(first) - first.count("P") * len(second)
            up += change > 0
            down += change < 0
    return _sign_test(up, down)


def strict(made: Made) -> str:
    names = made.plan if made.plan is not None else made.old.keys() | made.new.keys()
    whole = all(
        made.old.get(name, "") in ("P", "F") and made.new.get(name, "") in ("P", "F")
        for name in names
    )
    return plain(made) if whole and not made.changed else "refused"


# --- cells


def compare_once(situation: str, size: int, change: str, number: int, folder: Path) -> list[str]:
    """One comparison: the answers of all methods, and whether the files were read as made."""
    chance = random.Random(f"{VERSION}/{situation}/{size}/{change}/{number}")
    made = make(situation, size, change, chance)
    kinds = [kind for kind in FORMATS[situation] if kind != "harbor"]
    kind = kinds[number % len(kinds)]
    if number < 5 and size <= 60 and "harbor" in FORMATS[situation]:
        kind = "harbor"
    place = folder / str(number)
    place.mkdir()
    try:
        data = ask(write(place, kind, made))
    finally:
        shutil.rmtree(place)
    if data is None:
        return ["refused", "refused", plain(made), strict(made), "misread"]
    second = data["undelivered_as_fail"]
    checked = situation in (*VISIBLE, NO_RUNS)
    return [
        data["main"]["answer"],
        data["main"]["answer"] if second is None else second["answer"],
        plain(made),
        strict(made),
        "misread" if checked and misread(situation, kind, made, data) else "read",
    ]


Task = tuple[str, int, str, int, int]


def work(task: Task) -> tuple[Task, dict[str, dict[str, int]]]:
    situation, size, change, first, last = task
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    with tempfile.TemporaryDirectory() as folder:
        for number in range(first, last):
            found = compare_once(situation, size, change, number, Path(folder))
            for name, value in zip(COUNTED, found, strict=True):
                counts[name][value] += 1
    return task, {name: dict(count) for name, count in counts.items()}


def cells() -> list[tuple[str, int, str]]:
    return [
        (situation, size, change)
        for situation in FORMATS
        for size in ((3,) if situation == "three tests" else SIZES)
        for change in CHANGES
    ]


def simulate(comparisons: int, workers: int) -> list[dict[str, Any]]:
    step = max(1, min(50, comparisons))
    tasks: list[Task] = [
        (*cell, first, min(first + step, comparisons))
        for cell in cells()
        for first in range(0, comparisons, step)
    ]
    totals: dict[tuple[str, int, str], dict[str, Counter[str]]] = defaultdict(
        lambda: defaultdict(Counter)
    )
    started = time.time()
    with ProcessPoolExecutor(workers) as pool:
        for done, (task, counts) in enumerate(pool.map(work, tasks), 1):
            for name, count in counts.items():
                totals[task[:3]][name].update(count)
            if done % 200 == 0:
                print(f"{done}/{len(tasks)} parts, {time.time() - started:.0f} s", flush=True)
    return [
        {
            "situation": situation,
            "tests": size,
            "change": change,
            "comparisons": comparisons,
            **{name: dict(sorted(count.items())) for name, count in totals[key].items()},
        }
        for key in cells()
        for situation, size, change in (key,)
    ]


# --- public files


def public() -> list[dict[str, Any]]:
    """What the command says about each public file, next to the numbers counted by hand."""
    found: list[dict[str, Any]] = []
    for case in json.loads((HERE / "public" / "expected.json").read_text("utf-8")):
        arguments = [
            str((HERE / "public" / part).resolve()) if (HERE / "public" / part).exists() else part
            for part in case["arguments"]
        ]
        data = ask(arguments)
        got: dict[str, Any] = {"refused": True}
        if data is not None:
            causes = Counter[str]()
            for entry in data["missing"]:
                causes[f"{entry['side']}: {entry['why']}"] += entry["runs"]
            alone = [data["lines"][0][side] for side in ("old", "new")]
            got = {
                "tests": data["plan"]["tests"],
                "runs": data["plan"]["runs"],
                "graded": [data["old"]["graded"], data["new"]["graded"]],
                "alone": [None if rate is None else round(rate, 2) for rate in alone],
                "missing": dict(sorted(causes.items())),
                "answer": data["main"]["answer"],
                "reason": data["main"]["reason"],
            }
        found.append({"name": case["name"], "expected": case["expected"], "found": got})
    return found


# --- hidden grades


def mark(row: Mapping[str, str]) -> str:
    """P passed, F failed, E has no grade."""
    return {"pass": "P", "fail": "F"}.get(row["outcome"], "E")


def terminal_bench(rule: Callable[[Mapping[str, str]], str] = mark) -> dict[str, dict[str, str]]:
    """Every submission whose tests carry the most common checks, as five marks per test."""
    source = ROOT / "research/independent-review-2026-12/data/tb2_trials.csv.gz"
    trials: dict[str, dict[str, list[tuple[datetime, str, str, str]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    with gzip.open(source, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            started = datetime.fromisoformat(row["started_at"])
            started = started if started.tzinfo else started.replace(tzinfo=UTC)
            test = row["task"].removeprefix("terminal-bench/")
            test = "install-windows-3.11" if test == "install-windows-3-11" else test
            trials[row["submission"]][test].append(
                (started, row["trial"], row["task_checksum"], rule(row))
            )
    names = sorted({test for tests in trials.values() for test in tests})
    kept: dict[str, dict[str, str]] = {}
    checks: dict[str, tuple[str, ...]] = {}
    for submission, tests in sorted(trials.items()):
        if any(len(tests[name]) < 5 for name in names):
            continue
        first = {name: sorted(tests[name])[:5] for name in names}
        checks[submission] = tuple(first[name][0][2] for name in names)
        kept[submission] = {
            name: "".join(run[3] for run in runs) for name, runs in first.items()
        }
    usual = Counter(checks.values()).most_common(1)[0][0]
    return {name: marks for name, marks in kept.items() if checks[name] == usual}


def hidden() -> dict[str, int]:
    """Hide grades of complete real pairs. The range must grow and never move away."""
    submissions = terminal_bench()
    whole = {
        name: marks for name, marks in submissions.items() if "E" not in "".join(marks.values())
    }
    counts = Counter[str]()
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        plan = folder / "plan.txt"
        for old, new in combinations(sorted(whole), 2):
            counts["pairs"] += 1
            plan.write_text("\n".join(whole[old]), "utf-8")
            given = ["--plan", str(plan), "--runs", "5"]

            def ends(
                marks: dict[str, str], old: str = old, given: list[str] = given
            ) -> list[float]:
                files: list[str] = []
                for side, tests in (("old", whole[old]), ("new", marks)):
                    path = folder / f"{side}.jsonl"
                    rows = _rows({name: text for name, text in tests.items() if text}, set())
                    path.write_text("".join(json.dumps(row) + "\n" for row in rows), "utf-8")
                    files.append(str(path))
                data = ask([*files, *given])
                if data is None:
                    raise RuntimeError("the command refused a complete pair")
                return data["main"]["range"]

            full = ends(whole[new])
            for way in ("any run", "failed runs", "whole tests"):
                for draw in range(2):
                    chance = random.Random(f"{VERSION}/hidden/{old}/{new}/{way}/{draw}")
                    cut = {
                        name: ""
                        if way == "whole tests" and chance.random() < 0.2
                        else "".join(
                            "E"
                            if (way == "any run" and chance.random() < 0.1)
                            or (way == "failed runs" and mark == "F" and chance.random() < 0.5)
                            else mark
                            for mark in text
                        )
                        for name, text in whole[new].items()
                    }
                    low, high = ends(cut)
                    counts["cut files"] += 1
                    counts["contained"] += low <= full[0] + 1e-9 and high >= full[1] - 1e-9
    return dict(counts)


# --- limits


def _share(cell: Mapping[str, Any], method: str, words: Sequence[str]) -> Fraction:
    """How often a method said one of the words, in percent. Exact, so a limit cannot be missed
    by rounding."""
    return Fraction(100 * sum(cell[method].get(word, 0) for word in words), cell["comparisons"])


def _right(cell: Mapping[str, Any], method: str) -> Fraction:
    return _share(cell, method, [word for word in ("better", "worse") if word == cell["change"]])


def _false(cell: Mapping[str, Any], method: str) -> Fraction:
    return _share(cell, method, [word for word in ("better", "worse") if word != cell["change"]])


def _ratio(first: Fraction, second: Fraction) -> str:
    return f"{float(100 * first / second):.0f}%" if second else "none on either side"


def judge(results: Mapping[str, Any]) -> list[tuple[str, str, bool]]:
    """Every registered limit: its name, what was found, and whether it was met."""
    table = {(cell["situation"], cell["tests"], cell["change"]): cell for cell in results["cells"]}
    shown = [cell for cell in results["cells"] if cell["situation"] in VISIBLE]
    twice = [name for name in VISIBLE if name not in ("complete", "three tests")]
    verdicts: list[tuple[str, str, bool]] = []

    read = [cell for cell in results["cells"] if cell["situation"] in (*VISIBLE, NO_RUNS)]
    wrong = sum(cell["reading"].get("misread", 0) for cell in read)
    total = sum(cell["comparisons"] for cell in read)
    verdicts.append(("Reading", f"{total - wrong:,} of {total:,} read as made", wrong == 0))

    worst = max(shown, key=lambda cell: _false(cell, "main"))
    verdicts.append(
        (
            "False winners in the main answer",
            f"at most {float(_false(worst, 'main')):.1f}% "
            f"({worst['situation']}, {worst['tests']} tests)",
            _false(worst, "main") <= 5,
        )
    )

    named = sum(
        cell["main"].get(word, 0)
        for cell in results["cells"]
        if cell["situation"] == NO_RUNS
        for word in ("better", "worse")
    )
    verdicts.append(("Reruns without --runs", f"{named} winners named", named == 0))

    fewer = {
        name: min(
            _false(table[name, size, change], "plain") - _false(table[name, size, change], "main")
            for size in SIZES
            for change in ZERO
        )
        for name in twice
    }
    enough = [name for name, points in fewer.items() if points >= 10]
    verdicts.append(
        (
            "Against the plain script",
            f"{len(enough)} situations with at least 10 points fewer false winners: "
            + ", ".join(f"{name} ({float(fewer[name]):.1f})" for name in enough),
            len(enough) >= 3,
        )
    )

    more = {
        name: min(
            _right(table[name, size, "better"], "main")
            - _right(table[name, size, "better"], "strict")
            for size in SIZES
        )
        for name in twice
    }
    enough = [name for name, points in more.items() if points >= 10]
    verdicts.append(
        (
            "Against the strict script",
            f"{len(enough)} situations with at least 10 points more right answers: "
            + ", ".join(f"{name} ({float(more[name]):.1f})" for name in enough),
            len(enough) >= 2,
        )
    )

    # Limits compare the shares themselves. The printed ratios are for reading.
    pairs = {
        (size, change): (
            _right(table["complete", size, change], "main"),
            _right(table["complete", size, change], "plain"),
            Fraction(1, 2) if size == 60 else Fraction(19, 20),
        )
        for size in SIZES
        for change in ("better", "worse")
    }
    verdicts.append(
        (
            "Complete files",
            "right answers, next to the plain script: "
            + ", ".join(
                f"{_ratio(first, second)} as many ({size} tests, {change})"
                for (size, change), (first, second, _) in pairs.items()
            ),
            all(first >= share * second for first, second, share in pairs.values()),
        )
    )

    lost = ("crash", "gone from NEW")
    shares = {
        (name, size): (
            _right(table[name, size, "worse"], "second"),
            _right(table["complete", size, "worse"], "main"),
        )
        for name in lost
        for size in SIZES
    }
    verdicts.append(
        (
            "The second answer, a true loss",
            "right answers, next to complete files: "
            + ", ".join(
                f"{_ratio(first, second)} as many ({name}, {size} tests)"
                for (name, size), (first, second) in shares.items()
            ),
            all(first >= Fraction(9, 10) * second for first, second in shares.values()),
        )
    )
    high = max(
        _false(table[name, size, change], "second")
        for name in lost
        for size in SIZES
        for change in ZERO
    )
    verdicts.append(
        ("The second answer, no change", f"at most {float(high):.1f}% false winners", high <= 5)
    )

    differs = [case["name"] for case in results["public"] if case["expected"] != case["found"]]
    verdicts.append(
        (
            "Public files",
            f"{len(results['public']) - len(differs)} of {len(results['public'])} as counted"
            + (f"; not: {', '.join(differs)}" if differs else ""),
            not differs,
        )
    )
    cut = results["hidden"]
    verdicts.append(
        (
            "Hidden grades",
            f"{cut['contained']} of {cut['cut files']} ranges contain the full one, "
            f"{cut['pairs']} pairs",
            cut["contained"] == cut["cut files"] and cut["pairs"] == 55,
        )
    )
    return verdicts


def unregistered(results: Mapping[str, Any]) -> list[str]:
    """Why these results are not the whole registered run. Only that run can say GO."""
    reasons: list[str] = []
    if results["version"] != "compare-check/1":
        reasons.append("other seeds")
    done = sorted((cell["situation"], cell["tests"], cell["change"]) for cell in results["cells"])
    if done != sorted(cells()):
        reasons.append("other cells than registered")
    if any(
        {1000} != {cell["comparisons"], *(sum(cell[name].values()) for name in COUNTED)}
        for cell in results["cells"]
    ):
        reasons.append("a cell without 1,000 comparisons")
    cases = json.loads((HERE / "public" / "expected.json").read_text("utf-8"))
    if [case["expected"] for case in cases] != [case["expected"] for case in results["public"]]:
        reasons.append("other public files")
    if results["hidden"]["cut files"] != 330:
        reasons.append("other hidden grades")
    return reasons


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("all", "judge"))
    parser.add_argument("results", nargs="?")
    parser.add_argument("--out")
    parser.add_argument("--comparisons", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    options = parser.parse_args(argv)
    if options.action == "all":
        results = {
            "version": VERSION,
            "comparisons": options.comparisons,
            "public": public(),
            "hidden": hidden(),
            "cells": simulate(options.comparisons, options.workers),
        }
        Path(options.out).write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    else:
        results = json.loads(Path(options.results).read_text("utf-8"))
    verdicts = judge(results)
    for name, found, met in verdicts:
        print(f"{'met   ' if met else 'MISSED'} {name}: {found}")
    trial = unregistered(results)
    go = all(met for *_, met in verdicts)
    print(
        "A trial, not the registered run: " + ", ".join(trial) if trial else "GO" if go else "NO-GO"
    )
    return 0 if go and not trial else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
