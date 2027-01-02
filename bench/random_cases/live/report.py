"""The report of the live test: what each campaign said, how big each loss is, and the marks.

    python -m bench.random_cases.live.report [--half anthropic] [--folder FOLDER] [--out REPORT.md]

It needs only the record files in result/, and it makes no call. The marks and everything else that
decides here were fixed before the first campaign. PLAN.md says how that can be checked.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from math import nan, sqrt
from pathlib import Path
from random import Random
from typing import Any

from arci.change_random_cases import CaseCampaign, RandomCasesRule, build_rule
from arci.suite_stats import (
    SuiteRule,
    default_max_errored_pairs,
    default_max_rounds,
    never_differs_pass_round,
)
from bench.decafclaw_history.report import decide, standard_rule
from bench.random_cases.live.design import (
    EXTRA,
    HALVES,
    MARGIN,
    PROJECTS,
    REPEATS,
    Comparison,
    campaigns_of,
    comparisons,
    full_runs_of,
    part_1,
    repeats,
)

HERE = Path(__file__).parent
PASS, BLOCK, NONE, ERROR = "PASS", "BLOCK", "INCONCLUSIVE", "ERROR"
WRONG_AT_MOST = 1  # mark 1
RIGHT_AT_LEAST = 0.85  # mark 2
PROJECTS_AT_LEAST = 2  # mark 3
ERRORS = 2  # how many standard errors "clear" and mark 5 use
MOST_PAIRS = 1000  # the limit of the rule, and the default of the command
LONG = 40  # the older replays let the default rule run for at most so many rounds
PLAYS = {"default": 2000, "long": 500, "cases": 100}  # replays on the recorded full runs


@dataclass(frozen=True)
class Campaign:
    comparison: Comparison
    name: str
    verdict: str
    pairs: int
    lost: int
    tasks: int
    usd: float
    minutes: float
    agreed: bool  # `arci change-report` and the replay here say the same

    @property
    def runs(self) -> int:
        """Single runs of one task, with the first run of all tasks."""
        return self.tasks + 2 * self.pairs


@dataclass(frozen=True)
class Truth:
    """What the full runs say about one comparison."""

    old: float  # the share of passed tasks
    new: float
    error: float  # one standard error of the loss
    same: bool

    @property
    def loss(self) -> float:
        return 0.0 if self.same else self.old - self.new

    @property
    def right(self) -> str:
        """The right verdict, or nothing if the loss is too close to the margin."""
        apart = self.loss - float(MARGIN)
        if not self.same and abs(apart) <= ERRORS * self.error:
            return ""
        return PASS if apart < 0 else BLOCK


# ---- what the records say ----------------------------------------------------------------------


def split(pairs: str) -> list[tuple[int, bool, str, str]]:
    """Task, whether the old version ran first, old result and new result of each pair."""
    return [(int(one[:-3]), one[-3] == "o", one[-2], one[-1]) for one in pairs.split()]


def replay(entry: Mapping[str, Any], tasks: Sequence[str]) -> str:
    """The verdict of ARCI's own module on the recorded pairs. It makes each draw again."""
    rule = RandomCasesRule.from_mapping({**entry["rule"], "tasks": list(tasks)})
    state = CaseCampaign(rule, digest=entry["rule_sha256"])
    for task, old_first, old, new in split(entry["pairs"]):
        drawn = state.draw()
        if len(drawn) != 1 or (drawn[0].case, drawn[0].old_first) != (task, old_first):
            return "another draw"
        state.settle([None if "E" in old + new else (int(old == "P"), int(new == "P"))])
    return state.verdict.value


def clean(entry: Mapping[str, Any], tasks: Sequence[str]) -> bool:
    """Do `arci change-report` and a replay of the pairs give the same verdict as the campaign?

    ARCI can also end in ERROR without a decision, for a reason that is not in the pairs: a result
    file with other tasks, for example. Then the replay must make the same draws and decide nothing.
    """
    again = replay(entry, tasks)
    if entry["verdict"] == entry["report"] == ERROR and not entry["decided"]:
        return again == NONE
    return entry["verdict"] == entry["report"] == again


def spread(values: Sequence[float]) -> float:
    """The variance of one value, without bias."""
    mean = sum(values) / len(values)
    return sum((value - mean) ** 2 for value in values) / (len(values) - 1)


def share(run: str) -> float:
    return run.count("P") / len(run)


def two_ways(runs: Sequence[str]) -> tuple[float, float]:
    """How much the share of passed tasks varies from one full run to the next, as a variance.

    One way looks at how much whole runs differ, the other at how much each task differs.
    """
    whole = spread([share(run) for run in runs])
    each = [spread([float(result == "P") for result in task]) for task in zip(*runs, strict=True)]
    return whole, sum(each) / len(each) ** 2


def side_error(runs: Sequence[str]) -> float:
    """The squared error of the mean share of some full runs: the larger of the two ways."""
    return max(two_ways(runs)) / len(runs)


class Half:
    """The record of one half of the test: part 1, which gives the answer, or both parts."""

    def __init__(self, data: Mapping[str, Any], both: bool = False) -> None:
        self.data, self.both = data, both
        self.comparisons = comparisons(data["half"])
        self.left_out: list[Comparison] = []  # the money ended before these could be measured
        for c in EXTRA[data["half"]] if both else ():
            runs = (self.full(c.project, c.model, version) for version in (c.old, c.new))
            measured = self.entries(c) and min(map(len, runs)) > 1
            (self.comparisons if measured else self.left_out).append(c)

    def full(self, project: str, model: str, version: str) -> list[str]:
        names = [f"full-{project}-{model}-{version}-{n + 1}" for n in range(full_runs_of(model))]
        return [self.data["full"][name]["results"] for name in names if name in self.data["full"]]

    def entries(self, c: Comparison) -> list[tuple[str, dict[str, Any]]]:
        """The campaigns of one comparison. Part 1 has a fixed number of them, and all are there."""
        most = campaigns_of(c.model) + (REPEATS if self.both else 0)
        names = (f"campaign-{c.project}-{c.model}-{c.kind}-{n + 1}" for n in range(most))
        return [(x, self.data["campaigns"][x]) for x in names if x in self.data["campaigns"]]

    def campaigns(self, c: Comparison) -> list[Campaign]:
        found: list[Campaign] = []
        for name, entry in self.entries(c):
            pairs, tasks = split(entry["pairs"]), self.data["tasks"][entry["suite"]]
            lost = sum("E" in old + new for _, _, old, new in pairs)
            about = entry["usd"], entry["minutes"], clean(entry, tasks)
            found.append(Campaign(c, name, entry["verdict"], len(pairs), lost, len(tasks), *about))
        return found

    def truth(self, c: Comparison) -> Truth:
        old, new = (self.full(c.project, c.model, version) for version in (c.old, c.new))
        shares = [sum(map(share, runs)) / len(runs) for runs in (old, new)]
        error = sqrt(side_error(old) + side_error(new))
        return Truth(shares[0], shares[1], error, c.old == c.new)


# ---- mark 5: one task alone --------------------------------------------------------------------

Cells = dict[tuple[str, str, int], list[int]]  # model, version, task: passes and runs


def count(cells: Cells, key: tuple[str, str, int], result: str) -> None:
    passed = cells.setdefault(key, [0, 0])
    passed[0] += result == "P"
    passed[1] += 1


def single_runs(half: Half, project: str, every: bool = False) -> Cells:
    """Single runs of the campaigns: for each task the first pair of each campaign, or every pair.

    Which task comes next depends on the results so far. But whether a task is drawn for the first
    time does not depend on its own results. So the first pairs give a fair share, and all pairs may
    not.
    """
    cells: Cells = {}
    for c in half.comparisons:
        if c.project == project:
            for _, entry in half.entries(c):
                seen: set[int] = set()
                for task, _, old, new in split(entry["pairs"]):
                    if "E" not in old + new and (every or task not in seen):
                        seen.add(task)
                        count(cells, (c.model, c.old, task), old)
                        count(cells, (c.model, c.new, task), new)
    return cells


def full_runs(half: Half, project: str) -> Cells:
    cells: Cells = {}
    for c in half.comparisons:
        if c.project == project:
            for version in {c.old, c.new}:
                if (c.model, version, 0) not in cells:
                    for run in half.full(project, c.model, version):
                        for task, result in enumerate(run):
                            count(cells, (c.model, version, task), result)
    return cells


def alone(halves: Sequence[Half], project: str, every: bool = False) -> tuple[float, float, float]:
    """The mean share of single runs, of full runs, and one standard error of the difference.

    Each task of each version counts the same, if it was drawn at all. The error takes for granted
    that both ways have the same chances, which is what the mark asks.
    """
    shares: list[tuple[float, float]] = []
    error = 0.0
    for half in halves:
        full = full_runs(half, project)
        for key, (passed, runs) in single_runs(half, project, every).items():
            other, others = full[key]
            shares.append((passed / runs, other / others))
            mean, n = (passed + other) / (runs + others), runs + others
            error += mean * (1 - mean) * n / (n - 1) * (1 / runs + 1 / others)
    single, whole = (sum(side) / len(shares) for side in zip(*shares, strict=True))
    return single, whole, sqrt(error) / len(shares)


# ---- mark 3: the default rule on the recorded full runs ----------------------------------------


@dataclass(frozen=True)
class Play:
    """Many campaigns of one rule on the recorded full runs."""

    runs: float  # single runs on average, with the first run of all tasks
    passed: float  # the share of PASS
    blocked: float

    def right(self, verdict: str) -> float:
        return {PASS: self.passed, BLOCK: self.blocked}[verdict]


def default_rule(tasks: int, rounds: int | None = None) -> SuiteRule:
    """The rule of `arci check-change` without --rule, with its own limit if none is given."""
    rule = standard_rule(tasks, MARGIN)
    if rounds is None:
        ties = never_differs_pass_round(SuiteRule(rule.alpha, MARGIN, rule.stakes, 1, 100_000, 0))
        assert ties is not None
        rounds = max(default_max_rounds(tasks), -(-ties // tasks))
    lost = default_max_errored_pairs(tasks, rounds)
    return SuiteRule(rule.alpha, MARGIN, rule.stakes, tasks, rounds, lost)


def play_default(
    old: Sequence[str], new: Sequence[str], seed: str, plays: int, most: int | None
) -> Play:
    """Each round has one recorded full run of each version, drawn at random with replacement."""
    chance, tasks = Random(seed), len(old[0])
    rule = default_rule(tasks, most)
    ends = [
        decide(rule, [(chance.choice(old), chance.choice(new)) for _ in range(rule.max_rounds)])
        for _ in range(plays)
    ]
    said = [verdict for verdict, _ in ends]
    runs = sum(tasks * (1 + 2 * rounds) for _, rounds in ends) / plays
    return Play(runs, said.count(PASS) / plays, said.count(BLOCK) / plays)


def play_cases(old: Sequence[str], new: Sequence[str], seed: str, plays: int) -> Play:
    """Random Case Draw itself on the same recorded runs, for comparison. No mark uses it.

    The command refuses to start if the old version passes no task at all.
    """
    if not "".join(old).count("P"):
        return Play(nan, nan, nan)
    chance, tasks = Random(seed), len(old[0])
    said: list[str] = []
    runs = 0
    for _ in range(plays):
        first = chance.choice([run for run in old if "P" in run])
        results = {f"t{i:04}": (int(result == "P"), 1) for i, result in enumerate(first)}
        rule = build_rule(
            "replay", results, margin="1/10", draw_seed=f"{chance.getrandbits(256):064x}"
        )
        state = CaseCampaign(rule)
        while drawn := state.draw():
            sides = [(chance.choice(old)[one.case], chance.choice(new)[one.case]) for one in drawn]
            state.settle([(int(a == "P"), int(b == "P")) for a, b in sides])
        said.append(state.verdict.value)
        runs += tasks + 2 * state.pairs
    return Play(runs / plays, said.count(PASS) / plays, said.count(BLOCK) / plays)


def played(way: str, sides: tuple[str, list[str], list[str]]) -> Play:
    name, old, new = sides
    seed = f"live test of Random Case Draw; {name}; {way}"
    if way == "cases":
        return play_cases(old, new, seed, PLAYS[way])
    return play_default(old, new, seed, PLAYS[way], LONG if way == "long" else None)


# ---- the marks ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Row:
    """Everything about one comparison."""

    comparison: Comparison
    truth: Truth
    campaigns: list[Campaign]
    plays: dict[str, Play]

    @property
    def runs(self) -> float:
        """Single runs on average. An ERROR counts with 1,000 pairs: to stop early is no saving."""
        most = (
            one.tasks + 2 * MOST_PAIRS if one.verdict == ERROR else one.runs
            for one in self.campaigns
        )
        return sum(most) / len(self.campaigns)


@dataclass(frozen=True)
class Mark:
    name: str
    found: str
    yes: bool


Plays = dict[str, dict[str, Play]]  # for each comparison and each way to play


def all_plays(half: Half, jobs: int = 4, ways: Sequence[str] = ("default",)) -> Plays:
    """Each comparison on its recorded full runs. The plays depend on nothing else."""
    sides = [
        (c.name, half.full(c.project, c.model, c.old), half.full(c.project, c.model, c.new))
        for c in half.comparisons
    ]
    with ProcessPoolExecutor(jobs) as pool:
        found = {way: list(pool.map(partial(played, way), sides)) for way in ways}
    return {name: {way: found[way][at] for way in ways} for at, (name, _, _) in enumerate(sides)}


def rows(half: Half, plays: Plays) -> list[Row]:
    return [Row(c, half.truth(c), half.campaigns(c), plays[c.name]) for c in half.comparisons]


def marks(found: Sequence[Row], single: Mapping[str, tuple[float, float, float]]) -> list[Mark]:
    clear = [
        (one.verdict, row.truth.right) for row in found if row.truth.right for one in row.campaigns
    ]
    wrong = sum(said in (PASS, BLOCK) and said != right for said, right in clear)
    right = sum(said == wanted for said, wanted in clear)
    fewer: list[str] = []
    for project in PROJECTS:
        own = [row for row in found if row.comparison.project == project]
        if own and sum(row.runs for row in own) < sum(row.plays["default"].runs for row in own):
            fewer.append(project)
    agreed = [one.agreed for row in found for one in row.campaigns]
    apart = [
        name for name, (one, all_, error) in single.items() if abs(one - all_) > ERRORS * error
    ]
    return [
        Mark("Wrong verdicts", f"{wrong} of {len(clear)} clear campaigns", wrong <= WRONG_AT_MOST),
        Mark(
            "Right verdicts",
            f"{right} of {len(clear)} clear campaigns",
            bool(clear) and right / len(clear) >= RIGHT_AT_LEAST,
        ),
        Mark(
            "Fewer runs",
            "in " + (", ".join(fewer) or "no project"),
            len(fewer) >= PROJECTS_AT_LEAST,
        ),
        Mark("Clean records", f"{sum(agreed)} of {len(agreed)} campaigns", all(agreed)),
        Mark("One task alone", "apart in " + (", ".join(apart) or "no project"), not apart),
    ]


# ---- the page ----------------------------------------------------------------------------------


def points(value: float) -> str:
    return f"{100 * value:+.1f}".replace("+0.0", "0.0").replace("-0.0", "0.0")


def table(head: Sequence[str], body: Iterable[Sequence[str]], left: int) -> list[str]:
    line = "|".join("---" if i < left else "---:" for i in range(len(head)))
    return [f"| {' | '.join(head)} |", f"|{line}|", *(f"| {' | '.join(row)} |" for row in body), ""]


def start(c: Comparison, extra: bool) -> list[str]:
    return [c.project, c.model, c.kind + (" (part 2)" if extra else "")]


NAMES = ["Project", "Model", "Comparison"]


def losses(found: Sequence[Row], extra: set[Comparison]) -> list[str]:
    lines = [
        [
            *start(row.comparison, row.comparison in extra),
            f"{100 * row.truth.old:.1f}%",
            f"{100 * row.truth.new:.1f}%",
            points(row.truth.loss),
            "exact" if row.truth.same else f"{100 * row.truth.error:.1f}",
            row.truth.right or "not clear",
            *(str(sum(one.verdict == said for one in row.campaigns)) for said in (PASS, BLOCK)),
            str(sum(one.verdict not in (PASS, BLOCK) for one in row.campaigns)),
        ]
        for row in found
    ]
    head = [*NAMES, "Old passed", "New passed", "Loss", "Error", "Right verdict"]
    return table([*head, "PASS", "BLOCK", "No verdict"], lines, 3)


def wrong_ones(found: Sequence[Row]) -> list[str]:
    """Every wrong verdict of both parts, by its name."""
    lines = [
        [one.name, one.verdict, row.truth.right, points(row.truth.loss)]
        for row in found
        for one in row.campaigns
        if {one.verdict, row.truth.right} == {PASS, BLOCK}
    ]
    if not lines:
        return ["None in all clear campaigns of both parts.", ""]
    return table(["Campaign", "Verdict", "Right verdict", "Measured loss"], lines, 3)


def every_campaign(found: Sequence[Row], extra: set[Comparison]) -> list[str]:
    lines: list[list[str]] = []
    for row in found:
        for one in row.campaigns:
            number = int(one.name.rsplit("-", 1)[1])
            second = row.comparison in extra or number > campaigns_of(row.comparison.model)
            lines.append(
                [
                    "2" if second else "1",
                    *start(one.comparison, False),
                    str(number),
                    one.verdict,
                    str(one.pairs),
                    str(one.lost),
                    f"{one.runs:,}",
                    f"${one.usd:.2f}",
                    f"{one.minutes:.0f}",
                    "yes" if one.agreed else "**no**",
                ]
            )
    head = ["Part", *NAMES, "No.", "Verdict", "Pairs", "Lost", "Runs", "Cost", "Minutes", "Checked"]
    return table(head, lines, 6)


def not_measured(halves: Sequence[Half]) -> list[str]:
    """Campaigns of part 2 without enough full runs to say what is right. They count nowhere."""
    return table(
        ["Campaign", "Verdict", "Pairs", "Checked"],
        [
            [one.name, one.verdict, str(one.pairs), "yes" if one.agreed else "**no**"]
            for half in halves
            for c in half.left_out
            for one in half.campaigns(c)
        ],
        2,
    )


def varied(halves: Sequence[Half]) -> list[str]:
    """Do all tasks of one run get better or worse together? Then the two ways are far apart."""
    lines: list[list[str]] = []
    for half in halves:
        versions = {(c.project, c.model, v): 0 for c in half.comparisons for v in (c.old, c.new)}
        for project, model, version in versions:
            runs = half.full(project, model, version)
            whole, each = (100 * sqrt(way) for way in two_ways(runs))
            lines.append([project, model, version, str(len(runs)), f"{whole:.1f}", f"{each:.1f}"])
    head = ["Project", "Model", "Version", "Full runs", "Whole runs", "From single tasks"]
    return table(head, lines, 3)


def run_counts(
    deciding: Sequence[Row], found: Sequence[Row], extra: set[Comparison], projects: Sequence[str]
) -> list[str]:
    lines: list[list[str]] = []
    for row in found:
        wanted = row.truth.right
        line = [*start(row.comparison, row.comparison in extra), f"{row.runs:,.0f}"]
        for play in row.plays.values():
            right = f" ({100 * play.right(wanted):.0f}%)" if wanted else ""
            line.append(f"{play.runs:,.0f}{right}")
        lines.append(line)
    ways = list(found[0].plays)
    for project in projects:
        for name, counted in (("part 1", deciding), ("both parts", found)):
            own = [row for row in counted if row.comparison.project == project]
            total = [sum(row.runs for row in own) / len(own)]
            total += [sum(row.plays[way].runs for row in own) / len(own) for way in ways]
            values = (f"**{value:,.0f}**" for value in total)
            lines.append([f"**{project}**", "", f"mean, {name}", *values])
    names = {
        "default": "Default rule",
        "long": f"Default rule, {LONG} rounds",
        "cases": "Random Case Draw, replayed",
    }
    return table([*NAMES, "Live", *(names[way] for way in ways)], lines, 3)


def lost_tasks(data: Sequence[Mapping[str, Any]]) -> list[str]:
    """How often each version lost a task, with the attempts that started again."""
    counted = {name: row for half in data for name, row in half["lost_tasks"].items()}
    lost = {name: row for name, row in counted.items() if row[1]}
    runs = sum(row[0] for name, row in counted.items() if name not in lost)
    text = [
        "One run of one task with one version counts as one, also if its job started again later.",
        "",
    ]
    if lost:
        lines = [
            [*name.split(" "), *(f"{number:,}" for number in row)] for name, row in lost.items()
        ]
        head = ["Project", "Model", "Version", "Runs", "Without a result", "Blocked", "Time limit"]
        text += [*table(head, lines, 3), ""]
        text += ['Blocked means that the AI service answered a request with "Request blocked".']
        text += ["Time limit means that ARCI stopped the run, because its time was up.", ""]
    others = "The other" if lost else "All"
    text += [f"{others} versions had {runs:,} runs, and none without a result."]
    return text


def repeated(data: Sequence[Mapping[str, Any]]) -> list[str]:
    """How many of the repeats have a result, and which half still ran when its record was made."""
    planned = {one["half"]: [job.name for job in repeats(one["half"])] for one in data}
    counts = (
        f"{sum(name in one['campaigns'] for name in names)} of {len(names)} ({one['half']})"
        for one in data
        for names in [planned[one["half"]]]
    )
    lines = [f"Repeats of part 2 with a result: {', '.join(counts)}."]
    if halves := [str(one["half"]) for one in data if one.get("running")]:
        lines += [f"Still running when this page was made: {', '.join(halves)}."]
    return lines


def page(data: Sequence[Mapping[str, Any]]) -> str:
    """Part 1 decides. The tables have both parts."""
    both = [Half(one, both=True) for one in data]
    plays: Plays = {}
    for half in both:
        plays |= all_plays(half, ways=tuple(PLAYS))
    first = [Half(one) for one in data]
    deciding = [row for half in first for row in rows(half, plays)]
    found = [row for half in both for row in rows(half, plays)]
    extra = {c for one in data for c in EXTRA[one["half"]]}
    projects = [p for p in PROJECTS if any(row.comparison.project == p for row in found)]
    single = {project: alone(first, project) for project in projects}
    single_both = {project: alone(both, project) for project in projects}
    every = {project: alone(both, project, every=True) for project in projects}
    text = ["# The live test of Random Case Draw: every number", ""]
    text += [
        "`python -m bench.random_cases.live.report` writes this page. See [the plan](../PLAN.md).",
        "",
        f"Halves in this report: {' and '.join(str(one['half']) for one in data)}.",
        "",
        "## The marks",
        "",
        "Part 1 decides. The last two columns count both parts together.",
        "",
    ]
    if len(data) < len(HALVES):
        text += ["**This is one half of the test.** The answer of the test needs both halves.", ""]
    text += [*repeated(data), ""]
    if cut := [name for one in data if not one.get("running") for name in one["missing"]]:
        text += [f"These jobs of part 2 began and never got a result: {', '.join(cut)}.", ""]
    lines = [
        [one.name, one.found, yes(one), two.found, yes(two)]
        for one, two in zip(marks(deciding, single), marks(found, single_both), strict=True)
    ]
    text += table(["Mark", "Part 1", "Reached", "Both parts", "Reached"], lines, 5)
    text += ["## Wrong verdicts", "", *wrong_ones(found)]
    text += ["## The losses, from the full runs, and the verdicts", ""]
    text += ["The verdicts of both parts, with the repeats.", "", *losses(found, extra)]
    if names := [c.name for half in both for c in half.left_out]:
        text += [f"These have too few runs to be measured: {', '.join(names)}.", ""]
        text += not_measured(both)
    text += ["## Every campaign", "", *every_campaign(found, extra)]
    text += ["## Single runs, against the other rules on the recorded full runs", ""]
    text += ["In brackets: how often the rule gives the right verdict, if that is clear.", ""]
    text += [
        "The Live column has the repeats of part 2, and the means say what they count. A campaign",
        "with ERROR counts with 1,000 pairs, because to stop early is no saving. Mark 3 compares",
        "the means of Live and of the default rule.",
        "",
    ]
    text += run_counts(deciding, found, extra, projects)
    text += ["## One task alone, or all tasks in one run", ""]
    lines = []
    for project in projects:
        one, whole, error = single[project]
        two, all_, other = single_both[project]
        more, full, _ = every[project]
        line = [project, f"{100 * one:.1f}%", f"{100 * whole:.1f}%", points(one - whole)]
        line += [f"{100 * error:.1f}", points(two - all_), f"{100 * other:.1f}"]
        lines.append([*line, points(more - full)])
    head = ["Project", "Alone", "In a full run", "Difference", "Error", "Both parts", "Error"]
    text += table([*head, "Both parts, every pair"], lines, 1)
    text += ["## How much full runs of one version differ", ""]
    text += [
        "One standard deviation of the share of passed tasks, in points. The error of mark 5 takes",
        "the tasks as independent. That fits if both columns are about the same.",
        "",
        *varied(both),
    ]
    done = [one for half in data for kind in ("campaigns", "full") for one in half[kind].values()]
    text += [f"The {len(done)} jobs in this report cost ${sum(one['usd'] for one in done):.2f}."]
    if again := [one for half in data for one in half["again"]]:
        text[-1] += (
            f" Attempts that started again cost ${sum(one['usd'] for one in again):.2f} more."
        )
        text += ["", "## Jobs that started again", ""]
        lines = [[one["job"], str(one["try"]), one["why"], str(one["pairs"])] for one in again]
        text += table(["Job", "Try", "Why", "Pairs so far"], lines, 3)
    text += ["", "## Tasks without a result", "", *lost_tasks(data)]
    if stops := [why for half in data for why in half["stops"]]:
        text += ["", "## When the runner stopped", "", *(f"- {why}" for why in stops)]
    return "\n".join(text).rstrip() + "\n"


def yes(mark: Mark) -> str:
    return "yes" if mark.yes else "**no**"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--half", choices=sorted(HALVES), help="only this half")
    parser.add_argument("--folder", type=Path, default=HERE / "result")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    wanted = (
        [args.half] if args.half else [h for h in HALVES if (args.folder / f"{h}.json").exists()]
    )
    data = [json.loads((args.folder / f"{h}.json").read_text(encoding="utf-8")) for h in wanted]
    needed = {job.name for one in data for job in part_1(one["half"])}
    if missing := needed & {name for one in data for name in one["missing"]}:
        raise SystemExit(f"{len(missing)} jobs of part 1 are missing, so there is no report yet")
    text = page(data)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
