"""The answers that another project published, for table 7 of the replays.

home-assistant-datasets asks many models to control a made-up home, and grades each answer with
code. Its author is Allen Porter, and its licence is Apache-2.0. The reports are at

    https://github.com/allenporter/home-assistant-datasets/tree/b7bf53d94bc0427a64ebca7a37676f32ced37840/reports

other_project.csv has the names of the cases and the grades: P for "Good", f for all else, one
letter for each time the case was asked, in the order of the trial numbers. It is made with

    python -m bench.case_history.other_project <the reports folder of that project>
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from functools import cache
from itertools import combinations, groupby, pairwise, product
from operator import mul
from pathlib import Path
from random import Random
from zlib import crc32

from bench.decafclaw_history.report import Run

DATA = Path(__file__).with_name("other_project.csv")
# The fourth set has only 4 cases. The older reports in the archive have no trial numbers.
SETS = ("assist", "assist-mini", "questions")
CASES = 30  # a side and a pair need at least as many
LAUNCHES = 100  # made up for each side of a pair
DRAWS = 5  # of the pass rates, for the few pairs with two versions
LOW = (0.0, 0.01, 0.02, 0.035, 0.05, 0.08, 0.12, 0.18, 0.25, 0.35, 0.45)
RATES = (*LOW, *(1 - rate for rate in reversed(LOW)))
BOTH = list(product(RATES, RATES))  # a pass rate for the old side and one for the new side
STEPS = 150  # of the estimate

Side = tuple[str, str, str]  # the set of cases, the version of the software and the model
Sides = dict[Side, dict[str, str]]


def published(reports: Path) -> Sides:
    """The grades of the reports, as that project wrote them."""
    found: defaultdict[Side, defaultdict[str, dict[int, str]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    for path in sorted(path for name in SETS for path in reports.glob(f"{name}/*/report.csv")):
        with path.open(encoding="utf-8", newline="") as lines:
            for row in csv.DictReader(lines):
                case, _, trial = row["task_id"].rpartition("-")
                trials = found[path.parts[-3], path.parts[-2], row["model_id"]][case]
                if int(trial) in trials:
                    raise ValueError(f"{path}: {row['task_id']} is there twice")
                trials[int(trial)] = "P" if row["label"] == "Good" else "f"
    return {
        side: {
            case: "".join(got for _, got in sorted(trials.items())) for case, trials in x.items()
        }
        for side, x in sorted(found.items())
        if len(x) >= CASES
    }


def write(sides: Sides, path: Path) -> None:
    """One line for each case, with a column for each version and model."""
    columns = sorted({side[1:] for side in sides})
    with path.open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out, lineterminator="\n")
        table.writerow(["cases", "case", *map(" ".join, columns)])
        for name in sorted({side[0] for side in sides}):
            for case in sorted({c for side, x in sides.items() if side[0] == name for c in x}):
                row = (sides.get((name, *column), {}).get(case, "") for column in columns)
                table.writerow([name, case, *row])


@cache
def sides() -> Sides:
    found: defaultdict[Side, dict[str, str]] = defaultdict(dict)
    with DATA.open(encoding="utf-8", newline="") as lines:
        for row in csv.DictReader(lines):
            name, case = row.pop("cases"), row.pop("case")
            for column, letters in row.items():
                if letters:
                    version, _, model = column.partition(" ")
                    found[name, version, model][case] = letters
    return dict(sorted(found.items()))


def by_age(version: str) -> tuple[int, ...]:
    """2026.2.0b1 is older than 2026.2.0."""
    numbers = tuple(map(int, re.findall(r"\d+", version)))
    final = re.fullmatch(r"[\d.]+", version) is not None
    return (*numbers[:3], int(final), *numbers[3:])


Pair = tuple[str, dict[str, str], dict[str, str]]


def pairs() -> tuple[list[Pair], list[Pair]]:
    """All pairs of an old and a new side, with the cases that both have.

    The first ones have the same model and two versions of the software, one after the other. The
    others have two models and the same version.
    """
    known = sides()

    def pair(old: Side, new: Side) -> Iterable[Pair]:
        a, b = known[old], known[new]
        both = sorted(a.keys() & b.keys())
        if len(both) >= CASES:
            parts = (x if x == y else f"{x} to {y}" for x, y in zip(old, new, strict=True))
            yield " ".join(parts), {c: a[c] for c in both}, {c: b[c] for c in both}

    def by_model(side: Side) -> tuple[str, str]:
        return side[0], side[2]

    def by_version(side: Side) -> tuple[str, str]:
        return side[0], side[1]

    versions = [
        one
        for _, group in groupby(sorted(known, key=lambda s: (by_model(s), by_age(s[1]))), by_model)
        for old, new in pairwise(group)
        for one in pair(old, new)
    ]
    models = [
        one
        for _, group in groupby(sorted(known), by_version)
        for old, new in combinations(group, 2)
        for one in pair(old, new)
    ]
    return versions, models


Seen = tuple[int, int, int, int]  # passes and fails of the old side, then of the new side


def estimate(cases: Counter[Seen]) -> dict[Seen, list[float]]:
    """How much each pair of pass rates in BOTH counts for a case with these answers.

    Both sides are estimated together. If we did it for each side on its own, a case that is easy
    for both would get two rates that differ by chance. The standard rule takes such a fixed
    difference for noise, so that would be unfair to it.

    First all pairs of rates count the same. Then each step looks how well they fit the answers of
    all cases, and changes the weights accordingly (the EM algorithm).
    """
    fits = {
        (a, b, c, d): [p**a * (1 - p) ** b * q**c * (1 - q) ** d for p, q in BOTH]
        for a, b, c, d in cases
    }
    weights = [1 / len(BOTH)] * len(BOTH)
    for _ in range(STEPS):
        more = [0.0] * len(BOTH)
        for seen, fit in fits.items():
            part = cases[seen] / cases.total() / sum(map(mul, fit, weights))
            more = [old + part * new for old, new in zip(more, fit, strict=True)]
        weights = list(map(mul, weights, more))
    return {seen: list(map(mul, fit, weights)) for seen, fit in fits.items()}


def with_rates(rates: Iterable[tuple[str, tuple[float, float]]], chance: Random) -> Run:
    """Launches in which each case passes with its two rates, on its own."""
    launches: tuple[dict[str, str], dict[str, str]] = {}, {}
    for case, both in rates:
        for side, rate in zip(launches, both, strict=True):
            side[case] = "".join("P" if chance.random() < rate else "f" for _ in range(LAUNCHES))
    return Run(*launches)


def made_up(old: Mapping[str, str], new: Mapping[str, str], chance: Random) -> Run:
    """Launches with pass rates that the few answers of each case allow.

    A case that fails 1 time in 20 mostly looks perfect in 5 answers. If we drew the 5 answers
    again and again, cases would look steadier than they are, and that would flatter a rule that
    compares each case with its own past.
    """
    seen = {
        case: (a.count("P"), a.count("f"), new[case].count("P"), new[case].count("f"))
        for case, a in old.items()
    }
    weights = estimate(Counter(seen.values()))
    drawn = ((case, chance.choices(BOTH, weights[answers])[0]) for case, answers in seen.items())
    return with_rates(drawn, chance)


def played(found: Iterable[Pair], draws: int = 1) -> dict[str, Run]:
    """The pairs with made-up launches, also with the two sides swapped."""
    rows: dict[str, Run] = {}
    for name, old, new in found:
        for draw in range(draws):
            row = f"{name}, draw {draw + 1}"
            run = made_up(old, new, Random(crc32(row.encode())))
            rows |= {row: run, f"{row} undone": run.undone}
    return rows


def other_project() -> tuple[dict[str, Run], dict[str, Run]]:
    versions, models = pairs()
    return played(versions, DRAWS), played(models)


def main(argv: Sequence[str]) -> None:
    write(published(Path(argv[0])), DATA)


if __name__ == "__main__":
    main(sys.argv[1:])
