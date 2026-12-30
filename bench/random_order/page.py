"""TABLES.md and the numbers in README.md, made from the counts in results/."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from statistics import fmean
from textwrap import fill

from bench.random_order.campaigns import (
    BLOCK,
    DOWN,
    FRESH,
    LASTING,
    MILD,
    MOVES,
    OUTAGES,
    PASS,
    STILL,
    STRONG,
    SUITES,
    Cell,
)
from bench.random_order.counts import RULES, Count, Counts

HERE = Path(__file__).parent
BEGIN, END = "<!-- numbers from results/ begin -->", "<!-- numbers from results/ end -->"
LIMIT = 0.025
WRONG = "wrong PASS / wrong BLOCK"
NONE = "none"

Cells = Mapping[str, Sequence[Cell]]  # the settings of each table
Results = Mapping[str, Mapping[str, Counts]]  # their counts
Row = tuple[Cell, Counts]
Number = Callable[[Cell, Count], tuple[float, float]]  # a mean over campaigns, and its variance


# ---- numbers from counts -----------------------------------------------------------------------


def share(count: Count, verdict: str) -> tuple[float, float]:
    """How often this verdict came, and the variance of this number."""
    said = {PASS: count.passes, BLOCK: count.blocks}
    said[NONE] = count.campaigns - count.passes - count.blocks
    found = said[verdict] / count.campaigns
    return found, found * (1 - found) / count.campaigns


def right(cell: Cell, count: Count) -> tuple[float, float]:
    return share(count, cell.right)


def other(cell: Cell, count: Count) -> tuple[float, float]:
    """The verdict that is wrong if the other one is right."""
    return share(count, BLOCK if cell.right == PASS else PASS)


def rounds(_: Cell, count: Count) -> tuple[float, float]:
    mean = count.rounds / count.campaigns
    return mean, (count.squares / count.campaigns - mean**2) / count.campaigns


def launches(cell: Cell, count: Count) -> tuple[float, float]:
    """One launch finds the cases, and each round has one of each version."""
    mean, variance = rounds(cell, count)
    return 1 + 2 * mean, 4 * variance


def saying(verdict: str) -> Number:
    return lambda _, count: share(count, verdict)


def average(rows: Sequence[Row], rule: int, number: Number) -> tuple[float, float]:
    """The mean over the settings of a group and then over the groups, with two standard errors.

    The settings are fixed, so the error comes only from the draws.
    """
    groups: dict[str, list[tuple[float, float]]] = {}
    for cell, counts in rows:
        groups.setdefault(cell.group, []).append(number(cell, counts[rule]))
    means = [fmean(value for value, _ in each) for each in groups.values()]
    errors = [sum(variance for _, variance in each) / len(each) ** 2 for each in groups.values()]
    return fmean(means), 2 * math.sqrt(sum(errors)) / len(groups)


class Noise:
    """The largest errors of the numbers on one page, for the line under the table."""

    def __init__(self) -> None:
        self.found: dict[str, float] = {}

    def of(self, what: str, number: tuple[float, float]) -> float:
        value, error = number
        self.found[what] = max(error, self.found.get(what, 0.0))
        return value

    def points(self, what: str) -> str:
        return f"{100 * self.found[what]:.2f}"


# ---- the tables --------------------------------------------------------------------------------


def head(*columns: str, words: int = 1) -> list[str]:
    ruler = "|".join("---" if at < words else "---:" for at in range(len(columns)))
    return [f"| {' | '.join(columns)} |", f"|{ruler}|"]


def line(*cells: object) -> str:
    return f"| {' | '.join(map(str, cells))} |"


def rows_of(cells: Cells, results: Results, table: str) -> list[Row]:
    return [(cell, results[table][cell.name]) for cell in cells[table]]


def runs_of(rows: Sequence[Row]) -> int:
    return rows[0][1][0].campaigns


def played(rows: Sequence[Row]) -> str:
    runs = runs_of(rows)
    return f"Each setting was played {runs:,} times, which makes {runs * len(rows):,} campaigns."


def right_and_cost(rows: Sequence[Row], noise: Noise) -> list[str]:
    return [
        f"{noise.of('right', average(rows, rule, right)):.1%} "
        f"({noise.of('cost', average(rows, rule, launches)):.1f})"
        for rule in range(len(RULES))
    ]


def recorded_right(rows: Sequence[Row], what: str) -> list[str]:
    noise, lines = Noise(), head("The margin is", what, *RULES)
    for distance in ("2", "3", "4", "10"):
        for words, verdicts in (
            (f"{distance} points away from the loss", (PASS, BLOCK)),
            (f"{distance} points above it, so PASS is right", (PASS,)),
            (f"{distance} points below it, so BLOCK is right", (BLOCK,)),
        ):
            found = [row for row in rows if row[0].line == distance and row[0].right in verdicts]
            if found:
                size = len({cell.group for cell, _ in found})
                lines.append(line(words, size, *right_and_cost(found, noise)))
    if same := [row for row in rows if row[0].line == "same"]:
        shown = right_and_cost(same, noise)
        lines.append(line("5 points, nothing changed, so PASS is right", len(same), *shown))
    return [
        *lines,
        "",
        "This is the share of the right verdict, and in brackets the launches on average. "
        f"{played(rows)} The noise (two standard errors) is at most "
        f"{noise.points('right')} points and {noise.found['cost']:.1f} launches.",
    ]


def recorded_wrong(rows: Sequence[Row], what: str) -> list[str]:
    noise = Noise()
    lines = head(
        *("Rule", what, "Wrong PASS", "Highest", f"{what} over 2.5%"),
        *("Wrong BLOCK", "Highest", f"{what} over 2.5%"),
    )
    for rule, name in enumerate(RULES):
        shown: list[str] = []
        for verdict in (PASS, BLOCK):
            each = [share(counts[rule], verdict)[0] for _, counts in rows]
            mean = noise.of("mean", average(rows, rule, saying(verdict)))
            shown += [f"{mean:.2%}", f"{max(each):.1%}", str(sum(x > LIMIT for x in each))]
        lines.append(line(name, len(rows), *shown))
    return [
        *lines,
        "",
        "Now the margin is exactly the loss, so both verdicts are wrong. The limit is 2.5% for "
        f"each. {played(rows)} The noise (two standard errors) is at most "
        f"{noise.points('mean')} points for a mean, and about {noise_near_the_limit(rows):.1f} "
        "points for a single setting near 2.5%. The highest one is picked because it is the "
        "highest, so it looks a little too high.",
    ]


def suites_table() -> list[str]:
    lines = head("Suite", "Cases", "Open cases", "Chance of an open case", "Margin", words=1)
    for name, suite in SUITES.items():
        low, high = min(suite.open), max(suite.open)
        between = f"{low:.2f}" if low == high else f"{low:.2f} to {high:.2f}"
        margin = f"{100 * float(suite.margin):.1f} points"
        lines.append(line(name, suite.cases, len(suite.open), between, margin))
    return lines


def right_and_wrong(rows: Sequence[Row], noise: Noise) -> list[str]:
    return [
        f"{noise.of('right', average(rows, rule, right)):.1%} / "
        f"{noise.of('wrong', average(rows, rule, other)):.1%} "
        f"({noise.of('cost', average(rows, rule, rounds)):.1f})"
        for rule in range(len(RULES))
    ]


def made_up_right(rows: Sequence[Row]) -> list[str]:
    noise, single = Noise(), Noise()
    lines = head("Good and bad moments", "Settings", *RULES)
    for ground in (STILL, *MOVES):
        found = [row for row in rows if row[0].line == ground]
        lines.append(line(ground, len(found), *right_and_wrong(found, noise)))
    full = head("Good and bad moments", "Suite", "Right verdict", *RULES, words=3)
    for cell, counts in rows:
        shown = right_and_wrong([(cell, counts)], single)
        full.append(line(cell.line, cell.group, cell.right, *shown))
    return [
        *lines,
        "",
        "This is the share of the right verdict / of the wrong one, and in brackets the rounds on "
        f"average. A campaign without a verdict counts 40. {played(rows)} The noise (two standard "
        f"errors) is at most {noise.points('right')} points for the right verdict, "
        f"{noise.points('wrong')} for the wrong one and {noise.found['cost']:.2f} rounds. A rule "
        "that gives verdicts too easily also has more right ones. So this table does not count "
        "without the next one.",
        "",
        "Each setting on its own:",
        "",
        *full,
        "",
        f"Here the noise is at most {single.points('right')} points for the right verdict, "
        f"{single.points('wrong')} for the wrong one and {single.found['cost']:.2f} rounds.",
    ]


def both_wrong(rows: Sequence[Row], noise: Noise) -> list[str]:
    shown: list[str] = []
    for rule, name in enumerate(RULES):
        two = (noise.of(name, average(rows, rule, saying(v))) for v in (PASS, BLOCK))
        shown.append(" / ".join(f"{number:.2%}" for number in two))
    return shown


def strength(cell: Cell) -> str:
    size = float(cell.name.split("; ")[-1])
    return {0.0: "", MILD: "mild", STRONG: "strong"}[size]


def noise_near_the_limit(rows: Sequence[Row]) -> float:
    return 200 * math.sqrt(LIMIT * (1 - LIMIT) / runs_of(rows))


def noise_of_each(noise: Noise) -> str:
    each = [
        f"{noise.points(rule)} points for the {rule.lower().replace(' ', '-')} rule"
        for rule in RULES
    ]
    return f"at most {each[0]}, {each[1]} and {each[2]}"


def made_up_wrong(rows: Sequence[Row]) -> list[str]:
    noise, single = Noise(), Noise()
    lines = head("Good and bad moments", "Strength", "Settings", *RULES, words=2)
    for size in ("", "mild", "strong"):
        for ground in (STILL, *MOVES):
            found = [row for row in rows if (row[0].line, strength(row[0])) == (ground, size)]
            if found:
                lines.append(line(ground, size, len(found), *both_wrong(found, noise)))
    full = head("Good and bad moments", "Strength", "Suite", *RULES, words=3)
    for cell, counts in rows:
        shown = both_wrong([(cell, counts)], single)
        full.append(line(cell.line, strength(cell), cell.group, *shown))
    highest: list[str] = []
    for rule, name in enumerate(RULES):
        each = [share(counts[rule], v)[0] for _, counts in rows for v in (PASS, BLOCK)]
        highest.append(line(name, f"{max(each):.2%}", sum(x > LIMIT for x in each), len(each)))
    return [
        *lines,
        "",
        "This is the share of wrong PASS / wrong BLOCK. The limit is 2.5% for each. "
        f"{played(rows)} The noise (two standard errors) is "
        f"{noise_of_each(noise)}.",
        "",
        "Each setting on its own:",
        "",
        *full,
        "",
        f"Here the noise is {noise_of_each(single)}. It is larger where a verdict comes more "
        f"often. Near 2.5% it is about {noise_near_the_limit(rows):.1f} points, so a setting can "
        "be a little over the limit by chance.",
        "",
        "The highest of these numbers, and how many are over 2.5%:",
        "",
        *head("Rule", "Highest", "Over 2.5%", "Of"),
        *highest,
    ]


def outages_table(rows: Sequence[Row]) -> list[str]:
    noise, lines = Noise(), head("What happens", "Verdict", *RULES, words=2)
    for what in OUTAGES:
        found = [row for row in rows if row[0].line == what]
        for verdict, words in ((PASS, "PASS, wrong"), (BLOCK, "BLOCK, right"), (NONE, "none")):
            shown = [
                f"{noise.of(verdict, average(found, rule, saying(verdict))):.1%}"
                for rule in range(len(RULES))
            ]
            lines.append(line(what, words, *shown))
    single = Noise()
    full = head("What happens", "Suite", *RULES, words=2)
    for cell, counts in rows:
        each = [
            f"{single.of('all', share_and_error(counts[rule], PASS)):.1%}"
            for rule in range(len(RULES))
        ]
        full.append(line(cell.line, cell.group, *each))
    most = max(noise.found.values())
    return [
        *lines,
        "",
        f"These are means over the {len(SUITES)} suites. {played(rows)} "
        f"The noise (two standard errors) is at most {100 * most:.2f} points.",
        "",
        "How often each suite got the wrong PASS:",
        "",
        *full,
        "",
        f"Here the noise is at most {single.points('all')} points.",
    ]


def outages_margin_table(rows: Sequence[Row]) -> list[str]:
    noise, lines = Noise(), head("Suite", *RULES)
    for cell, counts in rows:
        lines.append(line(cell.group, *both_wrong([(cell, counts)], noise)))
    mean = Noise()
    lines.append(line("mean", *both_wrong(rows, mean)))
    return [
        *lines,
        "",
        f"{played(rows)} The noise (two standard errors) is "
        f"{noise_of_each(noise)}, and for the means {noise_of_each(mean)}.",
    ]


def share_and_error(count: Count, verdict: str) -> tuple[float, float]:
    found, variance = share(count, verdict)
    return found, 2 * math.sqrt(variance)


# ---- the pages ---------------------------------------------------------------------------------

WORDS = """\
- **The rules:** the standard rule, the case-history rule and the random-order rule of
  `arci check-change`, each with at most 40 rounds. All three see the same launches. So a difference
  between two of them is less noisy than each number.
- **Launches:** one to find the cases, and two for each round.
- **The order:** in each round a fair coin decides which version runs first. Only the random-order
  rule looks at it."""


def notice(results: Results, planned: Mapping[str, int]) -> list[str]:
    """What stands on both pages as long as the big runs are missing."""
    if all(
        next(iter(results[name].values()))[0].campaigns >= runs for name, runs in planned.items()
    ):
        return []
    return [
        "**These numbers come from a small run.** They only show what the page looks like. The "
        "full run is still missing."
    ]


def tables(cells: Cells, results: Results, planned: Mapping[str, int]) -> str:
    def rows(table: str) -> list[Row]:
        return rows_of(cells, results, table)

    parts: list[tuple[str, list[str]]] = [
        (
            "Table 1: recorded launches of miro-mcp-server",
            [
                "Eight versions with 106 cases, and 40 recorded rounds. [Their "
                "plan](../case_history/miro/PLAN.md) says how they were recorded. A campaign draws "
                "40 of these rounds, and the same round can come again. Both launches of a round "
                "stay together, and so does the order in which they really ran. The campaigns are "
                "those of [the older page](../case_history/miro/TABLES.md), drawn as rounds. The "
                "numbers are averaged over the settings of a pair of versions and then over the "
                "pairs.",
                "",
                *recorded_right(rows("miro"), "Pairs"),
                "",
                *recorded_wrong(rows("miro-margin"), "Pairs"),
            ],
        ),
        (
            "Table 2: recorded launches of the study of decafclaw",
            [
                "The samples of [the study of 21 changes](../decafclaw_history/README.md): 51 "
                "comparisons in both directions, with 30 launches of each version. Each launch is "
                "drawn on its own, and a coin gives the order. The campaigns are those of tables 1 "
                "and 2 of [the older page](../case_history/TABLES.md). The case-history rule was "
                "tuned with these answers, so its numbers may look too good here.",
                "",
                *recorded_right(rows("decafclaw"), "Settings"),
                "",
                *recorded_wrong(rows("decafclaw-margin"), "Settings"),
            ],
        ),
        (
            "Table 3: made-up campaigns with a known loss",
            [
                "An open case can go either way. All others always give the same result:",
                "",
                *suites_table(),
                "",
                "For each suite, PASS is right if nothing changed. BLOCK is right if the new "
                "version loses twice the margin. Good and bad moments make the open cases of a "
                f"launch easier or harder together, by {MILD} in log odds. For a case with a "
                "chance of 70%, that is 56% or 81%. Such a moment does not depend on the version. "
                f"With `{STILL}`, there are none. With `{LASTING}`, the next launch has the "
                f"same kind of moment with a chance of 90%. With `{FRESH}`, a coin decides.",
                "",
                *made_up_right(rows("made-up")),
            ],
        ),
        (
            "Table 4: made-up campaigns with the margin exactly at the loss",
            [
                "The same suites, but now both verdicts are wrong. A few cases have the whole "
                "loss, and no moment moves them. The open cases are equal with both versions. So "
                f"the loss is the margin in every round. A mild moment is again {MILD} in log "
                f"odds. A strong one is {STRONG}, and then a case with a chance of 70% has 24% or "
                "95%.",
                "",
                *made_up_wrong(rows("margin")),
            ],
        ),
        (
            "Table 5: an outage hides a real loss",
            [
                "The new version loses twice the margin, so BLOCK is right. But for some rounds in "
                "a row, right answers turn into fails. The outage begins in a random round. If "
                "both launches of a round fail completely, this round shows no loss at all. So the "
                "limit of 2.5% does not cover this, whichever of the three rules is used. If only "
                "one launch fails completely, the round shows half of the loss, on average over "
                "both orders. Here this half is exactly the margin, so the random-order rule keeps "
                "its limit with such an outage too. With a loss between one and two margins it "
                "does not.",
                "",
                *outages_table(rows("outages")),
                "",
                f"Next, each round has a chance of {float(DOWN):.0%} that both launches fail "
                "completely. The new version loses more than the margin in all other rounds. With "
                "the outages counted in, the mean loss is exactly the margin. So PASS is wrong "
                "here, and so is BLOCK. This is wrong PASS / wrong BLOCK:",
                "",
                *outages_margin_table(rows("outages-margin")),
            ],
        ),
    ]
    text = [
        "# The random-order rule next to the other two",
        "`python -m bench.random_order.replay show` prints this page from the counts in "
        "[results](results).",
        *map(wrapped, notice(results, planned)),
        WORDS,
    ]
    for title, lines in parts:
        text += [f"## {title}", "\n".join(map(wrapped, lines))]
    return "\n\n".join(text) + "\n"


def wrapped(text: str) -> str:
    if text.startswith("|"):
        return text
    return fill(text, 100, break_long_words=False, break_on_hyphens=False)


def numbers(cells: Cells, results: Results) -> list[str]:
    """The most important numbers of the tables, for README.md."""

    def rows(table: str, line: str = "", size: str = "") -> list[Row]:
        return [
            row
            for row in rows_of(cells, results, table)
            if (not line or row[0].line == line) and (not size or strength(row[0]) == size)
        ]

    def rights(found: Sequence[Row]) -> list[str]:
        return [f"{average(found, rule, right)[0]:.1%}" for rule in range(len(RULES))]

    def passes(found: Sequence[Row]) -> list[str]:
        return [f"{average(found, rule, saying(PASS))[0]:.1%}" for rule in range(len(RULES))]

    def costs(found: Sequence[Row], number: Number) -> list[str]:
        return [f"{average(found, rule, number)[0]:.1f}" for rule in range(len(RULES))]

    def wrongs(found: Sequence[Row]) -> list[str]:
        return both_wrong(found, Noise())

    lines = head("Campaigns", "What is counted", *RULES, words=2)
    for table, project in (("miro", "miro-mcp-server"), ("decafclaw", "decafclaw")):
        for distance in ("2", "3"):
            what = f"{project}, margin {distance} points away"
            lines.append(line(what, "right verdict", *rights(rows(table, distance))))
        far = costs(rows(table, "10"), launches)
        lines.append(line(f"{project}, margin 10 points away", "launches on average", *far))
        at_the_loss = wrongs(rows(f"{table}-margin"))
        lines.append(line(f"{project}, margin at the loss", WRONG, *at_the_loss))
    for ground in (STILL, *MOVES):
        found = rows("made-up", ground)
        lines.append(line(f"made-up, {ground}", "right verdict", *rights(found)))
    for ground in (STILL, *MOVES):
        size = "" if ground == STILL else "strong"
        what = f"made-up, margin at the loss, {ground}" + (f" ({size})" if size else "")
        lines.append(line(what, WRONG, *wrongs(rows("margin", ground, size))))
    for outage in OUTAGES:
        if outage.endswith("both launches fail"):
            words = f"made-up, a real loss, {outage}"
            lines.append(line(words, "wrong PASS", *passes(rows("outages", outage))))
    now_and_then = wrongs(rows("outages-margin"))
    lines.append(
        line("made-up, margin at the mean loss, outages now and then", WRONG, *now_and_then)
    )
    return lines


def with_numbers(readme: str, cells: Cells, results: Results, planned: Mapping[str, int]) -> str:
    before, rest = readme.split(BEGIN)
    text = "\n\n".join(
        [*map(wrapped, notice(results, planned)), "\n".join(numbers(cells, results))]
    )
    return f"{before}{BEGIN}\n\n{text}\n\n{END}{rest.split(END)[1]}"


def write_pages(cells: Cells, results: Results, planned: Mapping[str, int]) -> None:
    (HERE / "TABLES.md").write_text(tables(cells, results, planned), encoding="utf-8")
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    text = with_numbers(readme, cells, results, planned)
    (HERE / "README.md").write_text(text, encoding="utf-8")
