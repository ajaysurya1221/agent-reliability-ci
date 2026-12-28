"""How often ARCI's warning about low launches (record 0050) comes, and when it does not.

    python -m bench.low_launches.replay [--runs 50] [--jobs 2]

It prints the tables of TABLES.md, with the module that ARCI itself uses. The draws depend only on
the names of the rows, so the same command always prints the same tables.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from pathlib import Path
from random import Random
from zlib import crc32

from arci.change_case_history import build_rule
from arci.low_launches import Launch, low_rounds, warning_for
from arci.schema import Verdict
from bench.case_history.replay import (
    MARGIN,
    ROUNDS,
    SHORT,
    Rounds,
    at_the_margin,
    comparisons,
    longer_standard_rule,
    with_fails,
    with_history,
)
from bench.decafclaw_history.report import decide

BENCH = Path(__file__).resolve().parents[1]
GRADES = {"P": 1, "f": 0}
CUTS = (2, 3, 4, 6, 10, 20)
RULES = ("Standard", "Case history")
VERDICTS = ("PASS", "BLOCK", "INCONCLUSIVE")
CASES = 100

Table = dict[str, list[Launch]]  # the launches of each version
Down = Callable[[Random], tuple[bool, bool]]  # in one round, for the old and the new version


def table(rows: Sequence[str], head: Sequence[str]) -> list[str]:
    return ["", f"| {' | '.join(head)} |", f"|{'---|' * len(head)}", *rows]


def row(*cells: object) -> str:
    return f"| {' | '.join(map(str, cells))} |"


# ---- 1: every launch in this repository --------------------------------------------------------


def turned(letters: Iterable[str]) -> list[Launch]:
    """From one row of letters for each case to one row of grades for each launch."""
    rows = list(letters)
    longest = max(map(len, rows))
    return [[GRADES.get(x[at : at + 1]) for x in rows] for at in range(longest)]


def saved() -> dict[str, Table]:
    """The launches of our studies and trials. Launches that are made up are left out."""
    found: dict[str, Table] = {}
    for name in ("samples", "judged", "judged-more", "runs"):
        cases: defaultdict[str, list[str]] = defaultdict(list)
        with (BENCH / f"decafclaw_history/results/{name}.csv").open() as file:
            for line in csv.DictReader(file):
                cases[f"{line.get('sample') or line['run']} {line['version']}"].append(
                    line["rounds"]
                )
        found[f"decafclaw_history, {name}"] = {k: turned(v) for k, v in cases.items()}
    with (BENCH / "case_history/miro/launches.csv").open() as file:
        lines = list(csv.DictReader(file))
    found["case_history/miro"] = {
        name: turned(line[name] for line in lines) for name in lines[0] if name != "case"
    }
    for trial in ("decafclaw_trial", "hermes_trial"):
        paths = sorted((BENCH / trial / "results").rglob("*.csv"))
        found[trial] = {str(path): by_round(path) for path in paths}
    return found


def by_round(path: Path) -> list[Launch]:
    rounds: defaultdict[int, dict[str, int]] = defaultdict(dict)
    with path.open() as file:
        for line in csv.DictReader(file):
            if line["outcome"] in ("pass", "fail"):
                rounds[int(line["round"])][line["task_id"]] = int(line["outcome"] == "pass")
    tasks = sorted({task for grades in rounds.values() for task in grades})
    return [[rounds[number].get(task) for task in tasks] for number in sorted(rounds)]


def saved_rows() -> list[str]:
    rows: list[str] = []
    for source, versions in saved().items():
        launches = sum(map(len, versions.values()))
        whole = sum(len(low_rounds(x)) for x in versions.values())
        parts = [
            x[at : at + size]
            for x in versions.values()
            for size in CUTS
            for at in range(0, len(x) - size + 1, size)
        ]
        never = sum(launch.count(1) == 0 for x in versions.values() for launch in x)
        named = sum(len(low_rounds(part)) for part in parts)
        rows.append(row(source, len(versions), launches, never, whole, len(parts), named))
    return rows


# ---- 2: made-up launches in which nothing was down ---------------------------------------------


@dataclass(frozen=True)
class Healthy:
    """Tasks in groups. All tasks of a group pass or fail together."""

    tasks: int
    groups: int
    passes: float

    def launch(self, chance: Random) -> Launch:
        good = [int(chance.random() < self.passes) for _ in range(self.groups)]
        return [good[task % self.groups] for task in range(self.tasks)]

    def text(self) -> str:
        alone = self.groups == self.tasks
        return f"{self.tasks} tasks, {'each on its own' if alone else f'{self.groups} groups'}"


def false_alarms(world: Healthy, runs: int) -> str:
    """How many campaigns with a healthy version have a low launch."""
    cells: list[str] = []
    for rounds in (2, 6, 20, 40):
        chance = Random(crc32(f"{world}, {rounds}".encode()))
        hits = sum(
            bool(low_rounds([world.launch(chance) for _ in range(rounds)])) for _ in range(runs)
        )
        cells.append(f"{hits} of {runs}")
    return row(world.text(), f"{world.passes:.0%}", *cells)


HEALTHY = [
    *(Healthy(tasks, tasks, p) for tasks in (10, 20, 50, 100) for p in (0.3, 0.7, 0.95)),
    *(Healthy(100, groups, 0.7) for groups in (50, 20, 10, 5)),
]


# ---- 3: how many dead launches can be named ------------------------------------------------------


def dead_named(tasks: int, rounds: int) -> str:
    """The most launches without a pass that are all named, if every other launch passes all."""
    good, dead = [1] * tasks, [0] * tasks
    named = [
        down
        for down in range(1, rounds)
        if len(low_rounds([dead] * down + [good] * (rounds - down))) == down
    ]
    return f"{max(named, default=0)} of {rounds}"


SIZES = (5, 10, 20, 50, 100)
LENGTHS = (2, 4, 6, 10, 20, 40)


# ---- 4 to 6: verdicts of both rules, and the warning ---------------------------------------------


@dataclass(frozen=True)
class Cell:
    """Campaigns with the same truth."""

    name: str
    cases: int
    margin: Fraction
    runs: int
    draw: Callable[[Random], Rounds]


Count = dict[tuple[str, str], tuple[int, int]]  # by rule and verdict: two numbers of campaigns


def judges(cell: Cell) -> dict[str, Callable[[Rounds], tuple[str, bool]]]:
    """For each rule: from the rounds of a campaign to its verdict, and whether a warning comes."""
    standard = longer_standard_rule(cell.cases, cell.margin)
    names = [f"case-{number}" for number in range(cell.cases)]
    history = build_rule("replay", names, ROUNDS, margin=str(cell.margin))

    def judged(verdict_of: Callable[[Rounds], tuple[str, int]], rounds: Rounds) -> tuple[str, bool]:
        verdict, last = verdict_of(rounds)
        old, new = ([[GRADES[x] for x in pair[side]] for pair in rounds[:last]] for side in (0, 1))
        return verdict, warning_for(Verdict(verdict), old, new) is not None

    def by_history(rounds: Rounds) -> tuple[str, int]:
        return with_history(history, rounds)[0]

    by_rule = (partial(decide, standard), by_history)
    return {rule: partial(judged, by) for rule, by in zip(RULES, by_rule, strict=True)}


def play(cell: Cell) -> Count:
    """How often each verdict comes, and how often with the warning."""
    chance = Random(crc32(cell.name.encode()))
    seen, warned = Counter[tuple[str, str]](), Counter[tuple[str, str]]()
    judge = judges(cell)
    for _ in range(cell.runs):
        rounds = cell.draw(chance)
        for rule in RULES:
            verdict, warning = judge[rule](rounds)
            seen[rule, verdict] += 1
            warned[rule, verdict] += warning
    return {key: (seen[key], warned[key]) for key in seen}


def repeat(cell: Cell) -> Count:
    """How often each verdict comes first, and how often last if every warning is a new start."""
    first, final = Counter[tuple[str, str]](), Counter[tuple[str, str]]()
    for rule, judge in judges(cell).items():
        chance = Random(crc32(f"{cell.name}, {rule}".encode()))
        for _ in range(cell.runs):
            verdict, warning = judge(cell.draw(chance))
            first[rule, verdict] += 1
            while warning:
                verdict, warning = judge(cell.draw(chance))
            final[rule, verdict] += 1
    return {key: (first[key], final[key]) for key in first | final}


def with_outages(lost: int, down: Down, chance: Random) -> Rounds:
    """The new version always fails its first `lost` cases, and nothing else is random."""
    good, worse, none = "P" * CASES, "f" * lost + "P" * (CASES - lost), "f" * CASES
    rounds: Rounds = []
    for _ in range(ROUNDS):
        old, new = down(chance)
        rounds.append((none if old else good, none if new else worse))
    return rounds


def never(_: Random) -> tuple[bool, bool]:
    return False, False


def both(chance: Random) -> tuple[bool, bool]:
    gone = chance.random() < 0.15
    return gone, gone


def only_old(chance: Random) -> tuple[bool, bool]:
    return chance.random() < 0.05, False


def only_new(chance: Random) -> tuple[bool, bool]:
    return False, chance.random() < 0.05


def breaks(chance: Random) -> tuple[bool, bool]:
    return False, chance.random() < 0.08


OUTAGES: dict[str, tuple[int, Down]] = {
    "6 tasks lost, never down": (6, never),
    "6 tasks lost, down for both in 15% of the rounds": (6, both),
    "6 tasks lost, down for the old version in 5% of the rounds": (6, only_old),
    "4 tasks lost, down for the new version in 5% of the rounds": (4, only_new),
}


def outage_cells(runs: int) -> list[Cell]:
    return [
        Cell(name, CASES, MARGIN, runs, partial(with_outages, lost, down))
        for name, (lost, down) in OUTAGES.items()
    ]


def one_bad_launch(
    old: Sequence[str], new: Sequence[str], lost: Fraction, chance: Random
) -> Rounds:
    """Recorded launches. One old launch in the first rounds loses a part of its right answers."""
    rounds = [(chance.choice(old), chance.choice(new)) for _ in range(ROUNDS)]
    bad = chance.randrange(SHORT)
    before, after = rounds[bad]
    right = [case for case, letter in enumerate(before) if letter == "P"]
    rounds[bad] = with_fails(before, chance.sample(right, round(lost * len(right)))), after
    return rounds


PARTS = (Fraction(0), Fraction(1, 5), Fraction(2, 5), Fraction(3, 5), Fraction(1))


def bad_launch_cells(runs: int) -> list[tuple[Fraction, Cell]]:
    """The margin is the real loss without the bad launch, so a PASS is wrong."""
    return [
        (
            lost,
            Cell(
                f"{name}, {lost} lost",
                len(run.cases),
                margin,
                runs,
                partial(one_bad_launch, run.rounds(run.old), run.rounds(run.new), lost),
            ),
        )
        for lost in PARTS
        for name, (run, margin) in at_the_margin(comparisons()).items()
    ]


def breaking_cell(runs: int) -> Cell:
    """The new version is worse only because it breaks completely in 8% of its launches."""
    return Cell("breaks", CASES, MARGIN, runs, partial(with_outages, 0, breaks))


def tally(counts: Iterable[Count], rule: str, verdict: str) -> tuple[int, int]:
    pairs = [count.get((rule, verdict), (0, 0)) for count in counts]
    return sum(x for x, _ in pairs), sum(y for _, y in pairs)


# ---- the page ----------------------------------------------------------------------------------


def page(
    runs: int, spread: Callable[[Callable[[Cell], Count], Sequence[Cell]], list[Count]]
) -> str:
    outages = outage_cells(80 * runs)
    bad = bad_launch_cells(runs)
    again = spread(repeat, [breaking_cell(10 * runs)])
    played = spread(play, [*outages, *(cell for _, cell in bad)])
    shown: Mapping[str, Count] = dict(
        zip((cell.name for cell in outages), played[: len(outages)], strict=True)
    )
    by_part: defaultdict[Fraction, list[Count]] = defaultdict(list)
    for (lost, _), count in zip(bad, played[len(outages) :], strict=True):
        by_part[lost].append(count)
    lines = [
        "# When the warning about low launches comes",
        "",
        f"Made by `python -m bench.low_launches.replay --runs {runs}`. See [record",
        "0050](../../docs/design/0050-low-launches.md).",
        "",
        "## Table 1: the launches in this repository",
        "",
        "Each version alone, over all its rounds and cut into campaigns of 2, 3, 4, 6, 10 and 20",
        "rounds. `judged` and `judged-more` are other grades of the same answers as `samples`.",
        *table(
            saved_rows(),
            (
                *("Launches of", "Versions", "Launches", "Without any pass", "Named"),
                *("Shorter campaigns", "Named there"),
            ),
        ),
        "",
        "## Table 2: nothing was down",
        "",
        "Made-up launches of one version, and in how many campaigns one would be named. All tasks",
        "of a group pass or fail together, for example because they need the same thing.",
        *table(
            [false_alarms(world, 20 * runs) for world in HEALTHY],
            ("Tasks", "Passes", "2 rounds", "6 rounds", "20 rounds", "40 rounds"),
        ),
        "",
        "## Table 3: dead launches in one campaign",
        "",
        "How many launches without a single pass ARCI can name in one version, if all its other",
        "launches pass every task. With one more, it names none of them.",
        *table(
            [row(tasks, *(dead_named(tasks, rounds) for rounds in LENGTHS)) for tasks in SIZES],
            ("Tasks", *(f"{rounds} rounds" for rounds in LENGTHS)),
        ),
        "",
        "## Table 4: a service that is down",
        "",
        "Made-up campaigns with 100 tasks, a margin of 5 points and up to 40 rounds. The new",
        "version always loses the same tasks. If the service is down, the whole launch fails.",
        *table(
            [
                row(name, rule, verdict, *tally([shown[name]], rule, verdict))
                for name in shown
                for rule in RULES
                for verdict in VERDICTS
                if (rule, verdict) in shown[name]
            ],
            ("Campaigns", "Rule", "Verdict", "How often", "With the warning"),
        ),
        "",
        "## Table 5: one bad launch of the old version",
        "",
        "Recorded launches of the study, up to 40 rounds, with the margin at the real loss. So",
        "PASS is wrong. In one of the first 20 rounds, the old launch loses a part of its right",
        "answers.",
        *table(
            [
                row(
                    f"{float(lost):.0%}",
                    rule,
                    sum(n for count in counts for (r, _), (n, _) in count.items() if r == rule),
                    *tally(counts, rule, "PASS"),
                )
                for lost, counts in by_part.items()
                for rule in RULES
            ],
            ("Right answers lost", "Rule", "Campaigns", "PASS", "With the warning"),
        ),
        "",
        "## Table 6: why a warning is no reason to repeat",
        "",
        "A made-up new version that is as good as the old one, but breaks completely in 8% of its",
        "launches. With 100 tasks and a margin of 5 points, PASS is wrong. The last column is for",
        "somebody who starts again after every warning, until there is none.",
        *table(
            [
                row(rule, verdict, *tally(again, rule, verdict))
                for rule in RULES
                for verdict in VERDICTS
            ],
            ("Rule", "Verdict", "First comparison", "In the end"),
        ),
        "",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.low_launches.replay")
    parser.add_argument("--runs", type=int, default=50, help="campaigns for each setting")
    parser.add_argument("--jobs", type=int, default=2, help="processes")
    options = parser.parse_args(argv)
    with ProcessPoolExecutor(options.jobs) as pool:
        print(page(options.runs, lambda work, cells: list(pool.map(work, cells))), end="")


if __name__ == "__main__":
    main()
