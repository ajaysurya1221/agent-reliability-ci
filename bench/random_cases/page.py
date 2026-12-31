"""TABLES.md and the numbers in README.md, made from the counts in results/.

The counts of the older rules come from the folder results/ of bench/random_order.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from statistics import fmean
from textwrap import fill
from typing import NamedTuple

from bench.random_cases.counts import Count, Counts
from bench.random_cases.settings import OUTAGES, WITHIN, kind_cells, outage_cells
from bench.random_order import counts as older_counts
from bench.random_order import replay as older
from bench.random_order.campaigns import (
    BLOCK,
    LASTING,
    MILD,
    MOVES,
    PASS,
    STILL,
    STRONG,
    SUITES,
    Cell,
)
from bench.random_order.page import head, line, suites_table

HERE = Path(__file__).parent
BEGIN, END = "<!-- numbers from results/ begin -->", "<!-- numbers from results/ end -->"
LIMIT = 0.025
ERROR, NONE = "ERROR", "none"
WRONG = "wrong PASS / wrong BLOCK"
OLDER = older_counts.RULES
WAYS = ("Random cases", "with 10 old results", "8 pairs at a time")
RULES = (*OLDER, *WAYS)
NEW = WAYS[0]
# The campaigns of a full run, for each setting and way.
PLANNED = {
    "miro": 20,
    "miro-margin": 60,
    "decafclaw": 20,
    "decafclaw-margin": 60,
    "made-up": 100,
    "margin": 100,
    "kinds": 400,
    "outages": 100,
}
WHOLE_ROUNDS = 1000  # the same for the older rules in table 4

Results = Mapping[str, Mapping[str, Counts]]  # the counts of each table
Rounds = Mapping[str, older_counts.Counts]  # and those of the older rules in table 4


# ---- one shape for both kinds of counts --------------------------------------------------------


class Score(NamedTuple):
    """The campaigns of one setting with one rule. The cost is in runs of the whole list."""

    campaigns: int
    passes: int
    blocks: int
    errors: int
    cost: float
    variance: float  # of this mean cost


def spent(campaigns: int, total: int, squares: int, each: float) -> tuple[float, float]:
    """The mean cost and its variance, with one whole list first and then so much for each step."""
    mean = total / campaigns
    return 1 + each * mean, each**2 * (squares / campaigns - mean**2) / campaigns


def with_rounds(count: older_counts.Count) -> Score:
    """A round runs the whole list with both versions."""
    cost = spent(count.campaigns, count.rounds, count.squares, 2)
    return Score(count.campaigns, count.passes, count.blocks, 0, *cost)


def with_pairs(count: Count, cases: int) -> Score:
    """A pair runs one case with both versions."""
    cost = spent(count.campaigns, count.pairs, count.squares, 2 / cases)
    return Score(count.campaigns, count.passes, count.blocks, count.errors, *cost)


@dataclass(frozen=True)
class Row:
    """One setting and what each rule did there."""

    name: str
    cases: int
    line: str  # the line of the table that it counts for
    group: str  # the settings of a group are averaged first, and then the groups
    right: str  # the right verdict, or nothing if both are wrong
    scores: Mapping[str, Score]


@cache
def cells(table: str) -> tuple[Cell, ...]:
    return tuple(kind_cells() if table == "kinds" else older.TABLES[table].cells())


def rows_of(table: str, results: Results, rounds: Rounds) -> list[Row]:
    """The rows of a table that all rules have played."""
    if table != "kinds":
        rounds = older_counts.read(older.RESULTS / f"{table}.csv")
    found: list[Row] = []
    for cell in cells(table):
        ways = results[table][cell.name]
        scores = dict(zip(OLDER, map(with_rounds, rounds[cell.name]), strict=True))
        scores |= {way: with_pairs(ways[way], cell.cases) for way in WAYS}
        found.append(Row(cell.name, cell.cases, cell.line, cell.group, cell.right, scores))
    return found


def outage_rows(results: Results) -> list[Row]:
    found: list[Row] = []
    for cell in outage_cells():
        cases, ways = SUITES[cell.suite].cases, results["outages"][cell.name]
        scores = {way: with_pairs(ways[way], cases) for way in WAYS}
        found.append(Row(cell.name, cases, cell.line, cell.suite, cell.right, scores))
    return found


# ---- numbers from scores -----------------------------------------------------------------------

Number = Callable[[Row, Score], tuple[float, float]]  # a mean over campaigns, and its variance


def share(score: Score, verdict: str) -> tuple[float, float]:
    """How often this verdict came, and the variance of this number."""
    said = {PASS: score.passes, BLOCK: score.blocks, ERROR: score.errors}
    said[NONE] = score.campaigns - sum(said.values())
    found = said[verdict] / score.campaigns
    return found, found * (1 - found) / score.campaigns


def saying(verdict: str) -> Number:
    return lambda _, score: share(score, verdict)


def right(row: Row, score: Score) -> tuple[float, float]:
    return share(score, row.right)


def other(row: Row, score: Score) -> tuple[float, float]:
    """The verdict that is wrong if the other one is right."""
    return share(score, BLOCK if row.right == PASS else PASS)


def lists(_: Row, score: Score) -> tuple[float, float]:
    """The cost in runs of the whole list, which are the launches of the older pages."""
    return score.cost, score.variance


def case_runs(row: Row, score: Score) -> tuple[float, float]:
    return score.cost * row.cases, score.variance * row.cases**2


def average(rows: Sequence[Row], rule: str, number: Number) -> tuple[float, float]:
    """The mean over the settings of a group and then over the groups, with two standard errors.

    The settings are fixed, so the error comes only from the draws.
    """
    groups: dict[str, list[tuple[float, float]]] = {}
    for row in rows:
        groups.setdefault(row.group, []).append(number(row, row.scores[rule]))
    means = [fmean(value for value, _ in each) for each in groups.values()]
    errors = [sum(variance for _, variance in each) / len(each) ** 2 for each in groups.values()]
    return fmean(means), 2 * math.sqrt(sum(errors)) / len(groups)


class Noise:
    """The largest errors of the numbers in one table, for the line under it."""

    def __init__(self) -> None:
        self.found: dict[str, float] = {}

    def of(self, what: str, number: tuple[float, float]) -> float:
        value, error = number
        self.found[what] = max(error, self.found.get(what, 0.0))
        return value

    def points(self, what: str) -> str:
        return f"{100 * self.found[what]:.2f}"


def chance_over(true: float, campaigns: int) -> float:
    """How often a setting with this true share shows more than the limit, by the draws alone."""
    most = math.floor(LIMIT * campaigns + 1e-9)
    return 1 - sum(
        math.comb(campaigns, k) * true**k * (1 - true) ** (campaigns - k) for k in range(most + 1)
    )


def pooled(row: Row) -> Score:
    """The new rule in all its ways together. Only the verdicts count here."""
    ways = [row.scores[way] for way in WAYS]
    return Score(
        sum(way.campaigns for way in ways),
        sum(way.passes for way in ways),
        sum(way.blocks for way in ways),
        sum(way.errors for way in ways),
        0.0,
        0.0,
    )


# ---- pieces of the tables ----------------------------------------------------------------------


def campaigns_of(rows: Sequence[Row], rule: str) -> int:
    return rows[0].scores[rule].campaigns


def played(rows: Sequence[Row]) -> str:
    older_runs, runs = (campaigns_of(rows, rule) for rule in (OLDER[0], WAYS[0]))
    return (
        f"The older rules played each setting {older_runs:,} times, and the new rule {runs:,} "
        "times in each of its three ways."
    )


def of_line(rows: Sequence[Row], *lines: str, right: str = "") -> list[Row]:
    return [row for row in rows if row.line in lines and (not right or row.right == right)]


def highest_errors(rows: Sequence[Row]) -> str:
    """The new rule can see an outage where there is none. That must not go unseen."""
    counts = [row.scores[way] for row in rows for way in WAYS]
    errors = sum(count.errors for count in counts)
    campaigns = sum(count.campaigns for count in counts)
    most = max(counts, key=lambda count: count.errors / count.campaigns)
    if not errors:
        return (
            f"No service was down, and the new rule said ERROR in none of {campaigns:,} campaigns."
        )
    return (
        f"No service was down here, but the new rule said ERROR in {errors:,} of {campaigns:,} "
        f"campaigns ({errors / campaigns:.2%}), and in {most.errors} of {most.campaigns} in the "
        f"worst setting. Such a campaign has no right verdict.{long_bad_times(rows, errors)}"
    )


def long_bad_times(rows: Sequence[Row], errors: int) -> str:
    """Say it if most of these errors come from the stretches that last."""
    there = sum(row.scores[way].errors for row in rows if LASTING in row.name for way in WAYS)
    if 2 * there <= errors or errors < 100:
        return ""
    return (
        f" Of these, {there:,} came in the {LASTING}: a long and strong bad time looks like an "
        "outage to ARCI."
    )


def right_and_cost(rows: Sequence[Row], noise: Noise) -> list[str]:
    return [
        f"{noise.of(kind_of(rule), average(rows, rule, right)):.1%} "
        f"({noise.of(f'cost, {kind_of(rule)}', average(rows, rule, lists)):.1f})"
        for rule in RULES
    ]


def kind_of(rule: str) -> str:
    """The older rules have more campaigns than the new one, so they have less noise."""
    return "older" if rule in OLDER else "new"


def noise_of_right(noise: Noise) -> str:
    return (
        "The noise (two standard errors) is at most "
        f"{noise.points('older')} points and {noise.found['cost, older']:.1f} launches for the "
        f"older rules, and at most {noise.points('new')} points and "
        f"{noise.found['cost, new']:.1f} launches for the new one."
    )


def wrong_ones(rows: Sequence[Row]) -> str:
    """How often the verdict came that is wrong, in all settings together."""
    found: list[str] = []
    for words, rules in (("the older rules", OLDER), ("the new one", WAYS)):
        scores = [(row, row.scores[rule]) for row in rows for rule in rules]
        wrong = sum(s.blocks if row.right == PASS else s.passes for row, s in scores)
        found.append(f"{wrong:,} of {sum(s.campaigns for _, s in scores):,} campaigns of {words}")
    return f"The wrong verdict came in {found[0]}, and in {found[1]}."


def noise_of_shares(noise: Noise) -> str:
    return (
        f"The noise (two standard errors) is at most {noise.points('older')} points for the older "
        f"rules and {noise.points('new')} points for the new one."
    )


# ---- table 1: recorded launches ----------------------------------------------------------------

DISTANCES = ("2", "3", "4", "10")
SAME = "5 points, nothing changed, so PASS is right"


def recorded_right(rows: Sequence[Row], what: str) -> list[str]:
    noise, lines = Noise(), head("The margin is", what, *RULES)
    for distance in DISTANCES:
        for words, verdict in (
            (f"{distance} points away from the loss", ""),
            (f"{distance} points above it, so PASS is right", PASS),
            (f"{distance} points below it, so BLOCK is right", BLOCK),
        ):
            if found := of_line(rows, distance, right=verdict):
                size = len({row.group for row in found})
                lines.append(line(words, size, *right_and_cost(found, noise)))
    if same := of_line(rows, "same"):
        lines.append(line(SAME, len(same), *right_and_cost(same, noise)))
    return [
        *lines,
        "",
        "This is the share of the right verdict, and in brackets the launches on average. "
        f"{played(rows)} {noise_of_right(noise)} {highest_errors(rows)}",
    ]


def recorded_other(rows: Sequence[Row], what: str) -> list[str]:
    noise, lines = Noise(), head("The margin is", what, *RULES)
    names = {distance: f"{distance} points away from the loss" for distance in DISTANCES}
    for distance, words in (names | {"same": SAME}).items():
        if found := of_line(rows, distance):
            shown = [
                f"{noise.of(kind_of(rule), average(found, rule, other)):.2%}" for rule in RULES
            ]
            lines.append(line(words, len({row.group for row in found}), *shown))
    return [
        *lines,
        "",
        f"This is the share of the wrong verdict in the same campaigns. {noise_of_shares(noise)}",
    ]


# ---- table 2: the margin is the loss -----------------------------------------------------------

TOGETHER = "Random cases, all three ways together"


def recorded_wrong(rows: Sequence[Row], what: str) -> list[str]:
    noise = Noise()
    lines = head(
        *("Rule", "Campaigns for each setting", "Wrong PASS", "Highest", f"{what} over 2.5%"),
        *("Wrong BLOCK", "Highest", f"{what} over 2.5%"),
    )
    rows = [
        Row(r.name, r.cases, r.line, r.group, r.right, {**r.scores, TOGETHER: pooled(r)})
        for r in rows
    ]
    for rule in (*RULES, TOGETHER):
        shown: list[str] = []
        for verdict in (PASS, BLOCK):
            each = [share(row.scores[rule], verdict)[0] for row in rows]
            mean = noise.of(kind_of(rule), average(rows, rule, saying(verdict)))
            shown += [f"{mean:.2%}", f"{max(each):.1%}", str(sum(x > LIMIT for x in each))]
        lines.append(line(rule, campaigns_of(rows, rule), *shown))
    return [
        *lines,
        "",
        f"These are {len(rows)} {what.lower()}. The limit is 2.5% for each of the two verdicts. "
        f"{noise_of_shares(noise)} {few_campaigns(campaigns_of(rows, WAYS[0]))}",
    ]


def few_campaigns(runs: int) -> str:
    """What the number of settings over the limit can say, and what it cannot."""
    return (
        f"With only {runs} campaigns, a single setting says little: if its true share is exactly "
        f"2.5%, it shows more than that in {chance_over(LIMIT, runs):.0%} of all tries, and if its "
        f"true share is 1%, still in {chance_over(0.01, runs):.0%}. So look at the means. The "
        "highest number was picked because it is the highest, so it looks too high, and more so "
        "with fewer campaigns."
    )


def strength(row: Row) -> str:
    size = float(row.name.split("; ")[-1])
    return {0.0: "", MILD: "mild", STRONG: "strong"}[size]


def both_wrong(rows: Sequence[Row], noise: Noise) -> list[str]:
    shown: list[str] = []
    for rule in RULES:
        two = (noise.of(kind_of(rule), average(rows, rule, saying(v))) for v in (PASS, BLOCK))
        shown.append(" / ".join(f"{number:.2%}" for number in two))
    return shown


def made_up_wrong(rows: Sequence[Row]) -> list[str]:
    noise, single = Noise(), Noise()
    lines = head("Good and bad moments", "Strength", "Settings", *RULES, words=2)
    for size in ("", "mild", "strong"):
        for ground in (STILL, *MOVES):
            found = [row for row in of_line(rows, ground) if strength(row) == size]
            if found:
                lines.append(line(ground, size, len(found), *both_wrong(found, noise)))
    full = head("Good and bad moments", "Strength", "Suite", *RULES, words=3)
    for row in rows:
        full.append(line(row.line, strength(row), row.group, *both_wrong([row], single)))
    runs = campaigns_of(rows, WAYS[0])
    highest = head("Rule", "Campaigns for each setting", "Highest", "Over 2.5%", "Of")
    for rule in RULES:
        each = [share(row.scores[rule], v)[0] for row in rows for v in (PASS, BLOCK)]
        over = sum(x > LIMIT for x in each)
        highest.append(line(rule, campaigns_of(rows, rule), f"{max(each):.2%}", over, len(each)))
    return [
        *lines,
        "",
        "This is the share of wrong PASS / wrong BLOCK. The limit is 2.5% for each. "
        f"{played(rows)} {noise_of_shares(noise)} {highest_errors(rows)}",
        "",
        "The highest number of a single setting, and how many are over 2.5%:",
        "",
        *highest,
        "",
        few_campaigns(runs),
        "",
        "Each setting on its own:",
        "",
        *full,
        "",
        f"Here the noise is at most {single.points('older')} points for the older rules and "
        f"{single.points('new')} points for the new one.",
    ]


# ---- table 3: a known loss ---------------------------------------------------------------------


def right_and_wrong(rows: Sequence[Row], noise: Noise) -> list[str]:
    return [
        f"{noise.of(kind_of(rule), average(rows, rule, right)):.1%} / "
        f"{noise.of(f'wrong, {kind_of(rule)}', average(rows, rule, other)):.1%} "
        f"({noise.of(f'cost, {kind_of(rule)}', average(rows, rule, lists)):.1f})"
        for rule in RULES
    ]


def made_up_right(rows: Sequence[Row]) -> list[str]:
    noise, single = Noise(), Noise()
    lines = head("Good and bad moments", "Settings", *RULES)
    for ground in (STILL, *MOVES):
        found = of_line(rows, ground)
        lines.append(line(ground, len(found), *right_and_wrong(found, noise)))
    full = head("Good and bad moments", "Suite", "Right verdict", *RULES, words=3)
    for row in rows:
        full.append(line(row.line, row.group, row.right, *right_and_wrong([row], single)))
    return [
        *lines,
        "",
        "This is the share of the right verdict / of the wrong one, and in brackets the launches "
        f"on average. {played(rows)} {noise_of_right(noise)} For the wrong verdict it is at most "
        f"{noise.points('wrong, older')} and {noise.points('wrong, new')} points. "
        f"{highest_errors(rows)}",
        "",
        "Each setting on its own:",
        "",
        *full,
        "",
        noise_of_right(single).replace("The noise (two standard errors)", "Here the noise"),
    ]


# ---- table 4: where the new rule saves runs ----------------------------------------------------


def cheapest(row: Row) -> float:
    """The case runs of the older rule that needs the fewest."""
    return min(case_runs(row, row.scores[rule])[0] for rule in OLDER)


def saving(row: Row, way: str = WAYS[0]) -> float:
    """The case runs of the new rule for each one of the cheapest older rule."""
    return case_runs(row, row.scores[way])[0] / cheapest(row)


def runs_table(rows: Sequence[Row], names: Sequence[str], *columns: str) -> list[str]:
    noise = {"older": 0.0, "new": 0.0}
    lines = head(*columns, *RULES, "Random cases / cheapest older rule", words=len(columns))
    for row, name in zip(rows, names, strict=True):
        shown: list[str] = []
        for rule in RULES:
            mean, error = average([row], rule, case_runs)
            noise[kind_of(rule)] = max(noise[kind_of(rule)], error / mean)
            shown.append(f"{mean:,.0f} ({share(row.scores[rule], row.right)[0]:.0%})")
        lines.append(line(name, *shown, f"{saving(row):.2f}"))
    return [
        *lines,
        "",
        "These are the case runs on average, and in brackets the share of the right verdict. The "
        "last column divides the runs of the new rule by those of the older rule that needs the "
        f"fewest. Below 1, the new rule needs fewer. {played(rows)} The noise (two standard "
        f"errors) is at most {noise['older']:.1%} of a number of runs for the older rules and "
        f"{noise['new']:.1%} for the new one. {fewer_runs(rows)} {wrong_ones(rows)} "
        f"{highest_errors(rows)}",
    ]


def fewer_runs(rows: Sequence[Row]) -> str:
    """In how many lines the new rule is cheaper, with one old result and one pair at a time."""

    def lines(rules: Sequence[str]) -> int:
        new = [case_runs(row, row.scores[WAYS[0]])[0] for row in rows]
        old = [min(case_runs(row, row.scores[rule])[0] for rule in rules) for row in rows]
        return sum(a < b for a, b in zip(new, old, strict=True))

    each = [f"than the {rule.lower().replace(' ', '-')} rule in {lines([rule])}" for rule in OLDER]
    best = lines(OLDER)
    end = (
        "in each of them"
        if best == len(rows)
        else f"in {best}, and in the other {len(rows) - best} it is not"
    )
    return (
        f"Of the {len(rows)} lines, the new rule needs fewer runs {each[0]}, {each[1]} and "
        f"{each[2]}. It is the cheapest of all {end}."
    )


LOSES = {PASS: "0 points", BLOCK: "20 points"}


def kinds_table(rows: Sequence[Row]) -> list[str]:
    names = [f"{row.group} | {LOSES[row.right]}" for row in rows]
    return runs_table(rows, names, "Suite with 50 cases", "Loss")


def suites_by_size(rows: Sequence[Row]) -> list[str]:
    still = sorted(of_line(rows, STILL), key=lambda row: (row.cases, row.group))
    names = [
        f"{row.group} | {row.cases} | {100 * float(SUITES[row.group].margin):.1f} points "
        f"| {row.right}"
        for row in still
    ]
    return runs_table(still, names, "Suite", "Cases", "Margin", "Right verdict")


# ---- table 5: outages --------------------------------------------------------------------------

ENDS = (ERROR, PASS, BLOCK, NONE)
CHANGE = {PASS: "nothing changed", BLOCK: "loses twice the margin"}


def outages_table(rows: Sequence[Row], way: str) -> list[str]:
    noise, lines = Noise(), head("What happens", "The new version", *ENDS, "Pairs", words=2)
    for what in OUTAGES:
        for verdict, change in CHANGE.items():
            found = of_line(rows, what, right=verdict)
            shown = [f"{noise.of('all', average(found, way, saying(end))):.1%}" for end in ENDS]
            pairs = fmean((row.scores[way].cost - 1) * row.cases / 2 for row in found)
            lines.append(line(what, change, *shown, f"{pairs:.0f}"))
    return [
        *lines,
        "",
        f"The noise (two standard errors) is at most {noise.points('all')} points.",
    ]


def outages_by_suite(rows: Sequence[Row], verdict: str) -> list[str]:
    noise, lines = Noise(), head("What happens", *SUITES)
    for what in OUTAGES:
        found = {row.group: row for row in of_line(rows, what, right=verdict)}
        shown = [
            f"{noise.of('all', average([found[name]], WAYS[0], saying(PASS))):.0%}"
            for name in SUITES
        ]
        lines.append(line(what, *shown))
    return [*lines, "", f"Here the noise is at most {noise.points('all')} points."]


# ---- the pages ---------------------------------------------------------------------------------

WORDS = """\
- **Standard, Case history, Random order:** the older rules of `arci check-change`. They run the
  whole list in every round. Their numbers are those of [the older page](../random_order/TABLES.md),
  and only those in the first part of table 4 are new.
- **Random cases:** the rule `random-cases`, also called Random Case Draw. It draws single cases. A
  **pair** is one case, run once with each version. The rule has one old result for each case, from
  the first launch.
- **with 10 old results:** the same rule, but the user already had 9 results for each case from
  before, and the first launch adds one. The runs behind these 9 results are not counted here.
- **8 pairs at a time:** the same rule with one old result. It looks at its balances only after each
  group of 8 pairs.
- **Launches:** the cost, counted in runs of the whole list. An older rule needs one launch to find
  the cases and two for each round. The new rule needs the same first launch, and then two single
  runs for each pair. With `N` cases, `N` single runs count as one launch.
- **The same cap for all rules:** at most 40 runs of each case with each version, on average. That
  is 40 rounds, or `40 N` pairs. A campaign without a verdict costs all of them, which is 81
  launches.
- **Not the same draws:** the older rules all saw the same launches. The new rule has draws of its
  own. So a difference between an older rule and the new one has more noise than each number."""

SAME_MOMENT = (
    "**A moment is not the same thing for all rules here.** For the older rules, a moment moves "
    "all cases of a whole launch. For the new rule, it moves a single run, or the runs that "
    "start at the same time. A stretch that lasts is about ten launches long for the older "
    "rules, and for the new one it lasts for as many case runs. But with a new moment for each "
    "launch, the new rule gets a new moment for each single run, and so the moments even out "
    "much faster. This line is easier for the new rule than for the others."
)


def notice(results: Results, rounds: Rounds) -> list[str]:
    """What stands on both pages as long as the big runs are missing."""
    whole = all(
        count.campaigns >= runs
        for name, runs in PLANNED.items()
        for ways in results[name].values()
        for count in ways.values()
    )
    if whole and all(counts[0].campaigns >= WHOLE_ROUNDS for counts in rounds.values()):
        return []
    return [
        "**These numbers come from a small run.** They only show what the page looks like. The "
        "full run is still missing."
    ]


def tables(results: Results, rounds: Rounds) -> str:
    rows = {table: rows_of(table, results, rounds) for table in PLANNED if table != "outages"}
    outages = outage_rows(results)
    parts: list[tuple[str, list[str]]] = [
        (
            "Table 1: recorded launches, and one verdict is right",
            [
                "The launches were recorded in two real projects. We know the real loss of each "
                "setting exactly. The settings are those of tables 1 and 2 of [the older "
                "page](../random_order/TABLES.md). For the new rule, each pair takes the results "
                "that its case had in a recorded launch, drawn anew for each pair.",
                "",
                "### miro-mcp-server",
                "",
                "Eight versions with 106 cases, and 40 recorded rounds. Both results of a pair "
                "come from the same recorded round. The numbers are averaged over the settings "
                "of a pair of versions and then over these pairs of versions.",
                "",
                *recorded_right(rows["miro"], "Pairs of versions"),
                "",
                *recorded_other(rows["miro"], "Pairs of versions"),
                "",
                "### decafclaw",
                "",
                "The samples of [the study of 21 changes](../decafclaw_history/README.md): 51 "
                "comparisons in both directions, with 30 launches of each version. The two results "
                "of a pair are drawn on their own. The case-history rule was tuned with these "
                "answers, so its numbers may look too good here.",
                "",
                *recorded_right(rows["decafclaw"], "Settings"),
                "",
                *recorded_other(rows["decafclaw"], "Settings"),
            ],
        ),
        (
            "Table 2: the margin exactly at the loss, and both verdicts are wrong",
            [
                "This is the hardest place for the limit. A PASS and a BLOCK are both wrong "
                "here, and each of them may come in at most 2.5% of the campaigns.",
                "",
                "### Recorded launches of miro-mcp-server",
                "",
                *recorded_wrong(rows["miro-margin"], "Pairs of versions"),
                "",
                "### Recorded launches of decafclaw",
                "",
                *recorded_wrong(rows["decafclaw-margin"], "Settings"),
                "",
                "### Made-up suites",
                "",
                "The six suites of table 3. A few cases have the whole loss, and no moment moves "
                "them. The open cases are equal with both versions. So the loss is the margin in "
                f"every moment, over both orders. A mild moment is {MILD} in log odds, and a "
                f"strong one is {STRONG}: then a case with a chance of 70% has 24% or 95%.",
                "",
                SAME_MOMENT,
                "",
                *made_up_wrong(rows["margin"]),
            ],
        ),
        (
            "Table 3: made-up suites with a known loss",
            [
                "An open case can go either way. All others always give the same result:",
                "",
                *suites_table(),
                "",
                "PASS is right if nothing changed. BLOCK is right if the new version loses twice "
                "the margin. The moments are the mild ones of table 2, and what stands there "
                "about them counts here too.",
                "",
                *made_up_right(rows["made-up"]),
            ],
        ),
        (
            "Table 4: where the new rule saves runs, and where it does not",
            [
                "**Case runs** are single runs of one case. An older rule needs `N (1 + 2 "
                "rounds)` of them, and the new rule `N + 2 pairs`. Nothing moves in these "
                "campaigns.",
                "",
                "### Six kinds of suites with 50 cases and a margin of 10 points",
                "",
                "If the new version loses 20 points, 10 cases that always passed always fail "
                "now. In the last three kinds, no case always passes, and each case loses 20 "
                "points.",
                "",
                *kinds_table(rows["kinds"]),
                "",
                "### The suites of table 3, by their number of cases",
                "",
                "The older rules run all cases in every round, so their cost grows with the "
                "list. The cost of the new rule depends mostly on the margin and on how many "
                "cases can go either way. Look at both numbers of a rule: a campaign without a "
                "verdict has spent its runs for nothing.",
                "",
                *suites_by_size(rows["made-up"]),
            ],
        ),
        (
            "Table 5: a service goes down and stays down",
            [
                "Now a service that both versions use goes down. This happens before one of the "
                f"first {WITHIN} pairs, each with the same chance, and it lasts until the end. "
                "From then on, only a part of the right answers still comes, with both versions. "
                "If the campaign is over before that, it does not see the outage. ERROR is the "
                "answer that we want here. It says that something else is wrong.",
                "",
                "In the last kind of outage, only one run of each pair fails, and a coin decides "
                "which one. The rule does not look for that. Such pairs show half of a real loss. "
                "Here this half is exactly the margin, so the limit still holds for a PASS. With a "
                "loss between one and two margins it would not.",
                "",
                "A PASS with `loses twice the margin` is what an outage can do to you: a real "
                "loss gets a PASS. If both versions are hit, the limit of 2.5% does not cover "
                "this, because the loss during the outage is really smaller, or zero.",
                "",
                "These are means over the six suites of table 3. In all of them, most cases "
                "always pass. That makes an outage easy to see. If most of your cases fail "
                "anyway, the rule needs longer to see it. The older rules are not in this table: "
                "they do not look for outages at all, and [table 5 of the older "
                "page](../random_order/TABLES.md) has outages of another kind, which end after "
                "some rounds.",
                *(
                    text
                    for way in WAYS
                    for text in (
                        "",
                        f"### {way[0].upper()}{way[1:]}",
                        "",
                        *outages_table(outages, way),
                    )
                ),
                "",
                "### Each suite on its own",
                "",
                "How often a real loss got a PASS, with one pair at a time and one old result:",
                "",
                *outages_by_suite(outages, BLOCK),
            ],
        ),
    ]
    text = [
        "# The rule that draws single cases, next to the older rules",
        "`python -m bench.random_cases.replay show` prints this page from the counts in\n"
        "[results](results) and in [the folder of the older page](../random_order/results).",
        *map(wrapped, notice(results, rounds)),
        WORDS,
    ]
    for title, lines in parts:
        text += [f"## {title}", "\n".join(map(wrapped, lines))]
    return "\n\n".join(text) + "\n"


def wrapped(text: str) -> str:
    if text.startswith(("|", "#")):
        return text
    return fill(text, 100, break_long_words=False, break_on_hyphens=False)


# ---- what the numbers say, for README.md --------------------------------------------------------


def compared(mine: float, others: Mapping[str, float], more: str, less: str) -> str:
    """For example: more often than the standard rule (80.0%), and less often than ..."""
    parts: list[str] = []
    for words, chosen in (
        (more, [rule for rule, value in others.items() if value < mine]),
        (less, [rule for rule, value in others.items() if value >= mine]),
    ):
        if chosen:
            named = [f"the {plain(rule)} rule ({others[rule]:.1%})" for rule in chosen]
            parts.append(f"{words} than {listed(named)}")
    return ", but ".join(parts)


def plain(rule: str) -> str:
    return rule.lower().replace(" ", "-")


def listed(parts: Sequence[str]) -> str:
    return " and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)


def recorded_findings(results: Results, rounds: Rounds) -> list[str]:
    found: list[str] = []
    for table, project in (("miro", "miro-mcp-server"), ("decafclaw", "decafclaw")):
        rows = rows_of(table, results, rounds)
        for distance in ("2", "3"):
            near = of_line(rows, distance)
            shares = {rule: average(near, rule, right)[0] for rule in RULES}
            against = compared(
                shares[NEW], {rule: shares[rule] for rule in OLDER}, "more often", "less often"
            )
            found.append(
                f"- **Recorded launches of {project}, margin {distance} points away from the "
                f"loss:** the new rule gives the right verdict in {shares[NEW]:.1%} of the "
                f"campaigns. That is {against}. With 10 old results it is {shares[WAYS[1]]:.1%}."
            )
        costs = {rule: average(of_line(rows, "10"), rule, lists)[0] for rule in RULES}
        found.append(
            f"- **Recorded launches of {project}, margin 10 points away:** the new rule needs "
            f"{costs[NEW]:.1f} launches on average. The older rules need {costs[OLDER[0]]:.1f} "
            f"(standard), {costs[OLDER[1]]:.1f} (case-history) and {costs[OLDER[2]]:.1f} "
            "(random-order)."
        )
    return found


def limit_finding(results: Results, rounds: Rounds) -> str:
    """The highest mean of a line, because a mean over all lines could hide it."""
    lines = [rows_of(table, results, rounds) for table in ("miro-margin", "decafclaw-margin")]
    made_up = rows_of("margin", results, rounds)
    lines += [
        found
        for size in ("", "mild", "strong")
        for ground in (STILL, *MOVES)
        if (found := [row for row in of_line(made_up, ground) if strength(row) == size])
    ]
    means = [
        average(rows, way, saying(verdict))
        for rows in lines
        for way in WAYS
        for verdict in (PASS, BLOCK)
    ]
    most, error = max(means)
    if most <= LIMIT:
        words = "So it stays below the limit in all of them."
    elif most - error <= LIMIT:
        words = "That is above the limit, but not by more than the noise."
    else:
        words = "**That is above the limit, by more than the noise.**"
    return (
        "- **With the margin exactly at the loss, both verdicts are wrong.** The limit is 2.5% for "
        f"each of them. In the {len(means)} means of table 2 for the new rule, the highest one is "
        f"{most:.2%}. {words} The standard rule goes far over it if moments are strong."
    )


def kinds_findings(results: Results, rounds: Rounds) -> list[str]:
    rows = rows_of("kinds", results, rounds)
    not_so = [
        f"`{row.group}` with a loss of {LOSES[row.right]}" for row in rows if saving(row) >= 1
    ]
    where = f" It does not in these: {listed(not_so)}." if not_so else ""

    def between(ratios: Sequence[float]) -> str:
        return f"between {min(ratios):.2f} and {max(ratios):.2f} times the runs"

    def against(rule: str) -> list[float]:
        return [
            case_runs(row, row.scores[rule])[0] / case_runs(row, row.scores[NEW])[0] for row in rows
        ]

    return [
        "- **What it saves depends on the cases.** In the lines with 50 cases, the new rule "
        f"needs {between([saving(row) for row in rows])} of the cheapest older rule. It needs "
        f"fewer in {len(rows) - len(not_so)} of the {len(rows)} lines.{where} It saves most where "
        "most cases always give the same result.",
        f"- **Next to the other two rules:** in these lines, the case-history rule needs "
        f"{between(against(OLDER[1]))} of the new rule, and the random-order rule needs "
        f"{between(against(OLDER[2]))}.",
        "- **Old results help if many cases can go either way.** With 10 of them, the new rule "
        f"needs {between([saving(row, WAYS[1]) / saving(row) for row in rows])} that it needs "
        "with one.",
    ]


def outage_findings(results: Results) -> list[str]:
    rows = outage_rows(results)

    def shares(what: str, end: str) -> str:
        return f"{average(of_line(rows, what, right=BLOCK), NEW, saying(end))[0]:.1%}"

    dead, half, most = (
        "nothing works any more",
        "40% of the right answers still come",
        "80% of the right answers still come",
    )
    calm = [
        ways[way]
        for table in PLANNED
        if table != "outages"
        for ways in results[table].values()
        for way in WAYS
    ]
    errors, campaigns = (sum(c.errors for c in calm), sum(c.campaigns for c in calm))
    return [
        "- **How well it sees an outage depends on what still works.** If the new version is "
        f"really worse and nothing works any more, {shares(dead, ERROR)} of the campaigns end in "
        f"ERROR, and {shares(dead, PASS)} in a PASS. If 40% of the right answers still come, it "
        f"is {shares(half, ERROR)} and {shares(half, PASS)}, and with 80% it is "
        f"{shares(most, ERROR)} and {shares(most, PASS)}.",
        f"- **A false alarm is possible.** In all tables without an outage, {errors:,} of "
        f"{campaigns:,} campaigns ended in ERROR.",
    ]


def findings(results: Results, rounds: Rounds) -> str:
    """Whole sentences that follow from the counts, so that they cannot get old."""
    return "\n".join(
        wrapped_item(text)
        for text in (
            *kinds_findings(results, rounds),
            *recorded_findings(results, rounds),
            limit_finding(results, rounds),
            *outage_findings(results),
        )
    )


def wrapped_item(text: str) -> str:
    return fill(text, 100, subsequent_indent="  ", break_long_words=False, break_on_hyphens=False)


# ---- the numbers in README.md --------------------------------------------------------------------


def main_numbers(results: Results, rounds: Rounds) -> list[str]:
    lines = head("Campaigns", "What is counted", *RULES, words=2)

    def shares(found: Sequence[Row], number: Number) -> list[str]:
        return [f"{average(found, rule, number)[0]:.1%}" for rule in RULES]

    def costs(found: Sequence[Row]) -> list[str]:
        return [f"{average(found, rule, lists)[0]:.1f}" for rule in RULES]

    for table, project in (("miro", "miro-mcp-server"), ("decafclaw", "decafclaw")):
        rows = rows_of(table, results, rounds)
        for distance in ("2", "3", "10"):
            found, what = of_line(rows, distance), f"{project}, margin {distance} points away"
            lines.append(line(what, "right verdict", *shares(found, right)))
            lines.append(line(what, "launches on average", *costs(found)))
        at_the_loss = rows_of(f"{table}-margin", results, rounds)
        shown = both_wrong(at_the_loss, Noise())
        lines.append(line(f"{project}, margin at the loss", WRONG, *shown))
    rows = rows_of("made-up", results, rounds)
    for ground in (STILL, *MOVES):
        found = of_line(rows, ground)
        lines.append(line(f"made-up, {ground}", "right verdict", *shares(found, right)))
        lines.append(line(f"made-up, {ground}", "launches on average", *costs(found)))
    rows = rows_of("margin", results, rounds)
    for ground in (STILL, *MOVES):
        size = "" if ground == STILL else "strong"
        found = [row for row in of_line(rows, ground) if strength(row) == size]
        what = f"made-up, margin at the loss, {ground}" + (f" ({size})" if size else "")
        lines.append(line(what, WRONG, *both_wrong(found, Noise())))
    return lines


def kinds_numbers(results: Results, rounds: Rounds) -> list[str]:
    lines = head("50 cases, margin of 10 points", "Loss", *RULES, words=2)
    for row in rows_of("kinds", results, rounds):
        shown = [f"{case_runs(row, row.scores[rule])[0]:,.0f}" for rule in RULES]
        lines.append(line(row.group, LOSES[row.right], *shown))
    return lines


def outages_numbers(results: Results) -> list[str]:
    lines = head("What happens", "The new version", *ENDS, words=2)
    rows = outage_rows(results)
    for what in OUTAGES:
        for verdict, change in CHANGE.items():
            found = of_line(rows, what, right=verdict)
            shown = [f"{average(found, WAYS[0], saying(end))[0]:.1%}" for end in ENDS]
            lines.append(line(what, change, *shown))
    return lines


def numbers(results: Results, rounds: Rounds) -> str:
    """The most important numbers of the tables, for README.md, and what they say."""
    return "\n\n".join(
        [
            findings(results, rounds),
            "The share of right and of wrong verdicts, and the cost in runs of the whole list:",
            "\n".join(main_numbers(results, rounds)),
            "Single runs of a case until the verdict, on average:",
            "\n".join(kinds_numbers(results, rounds)),
            "How campaigns of the new rule end if a service goes down for good, with one pair at a "
            "time:",
            "\n".join(outages_numbers(results)),
        ]
    )


def with_numbers(readme: str, results: Results, rounds: Rounds) -> str:
    before, rest = readme.split(BEGIN)
    text = "\n\n".join([*map(wrapped, notice(results, rounds)), numbers(results, rounds)])
    return f"{before}{BEGIN}\n\n{text}\n\n{END}{rest.split(END)[1]}"


def write_pages(results: Results, rounds: Rounds) -> None:
    (HERE / "TABLES.md").write_text(tables(results, rounds), encoding="utf-8")
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    (HERE / "README.md").write_text(with_numbers(readme, results, rounds), encoding="utf-8")
