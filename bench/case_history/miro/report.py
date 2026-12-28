"""Counts what PLAN.md says, from the launches that record.py recorded.

    python -m bench.case_history.miro.report [--jobs 2]

It prints TABLES.md. The rules are played by the modules that ARCI itself uses. The draws depend
only on the names of the versions, so the same command always prints the same page, with any number
of jobs.
"""

from __future__ import annotations

import argparse
import csv
import math
from collections.abc import Callable, Collection, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from itertools import combinations, pairwise
from pathlib import Path
from random import Random
from statistics import fmean, pvariance, stdev
from textwrap import fill

from arci.change_case_history import build_rule
from bench.case_history.replay import (
    DISTANCES,
    HISTORY,
    NONE,
    POINT,
    ROUNDS,
    RULES,
    SHORT,
    STANDARD,
    Cell,
    End,
    Ends,
    Rounds,
    allowed,
    launches,
    longer_standard_rule,
    noise,
    play,
    said,
    whole_launches,
    with_history,
)
from bench.decafclaw_history.report import Loss, Run, decide, exact_loss, percent, spread

HERE = Path(__file__).parent
CHANGES = {
    "A": ("3d33e09", "d806f12"),
    "B": ("731acbb", "9cabead"),
    "C": ("7f5dc25", "1aa8b05"),
    "D": ("813af75", "7fccc56"),
}
RUNS, HARD_RUNS = 100, 400  # campaigns for each setting of table 1 and for each row of table 2
SHUFFLES = 10_000
# Added after the result, because the planned number was too close to the limit of a test.
MORE_SHUFFLES = 1_000_000
BLOCK = 5  # rounds in a row
LIMIT = Fraction(1, 40)
ENOUGH = 10  # pairs in table 2
WAYS = ("rounds", "apart", "blocks")

Grades = dict[str, str]
Data = dict[str, Grades]  # for each version, oldest first: one letter for each round, by case
Pair = tuple[str, str]  # an older and a newer version
PlayAll = Callable[[Sequence[Cell]], list[Ends]]
Missing = dict[str, tuple[int, int]]  # answers of each version that never came, or had no tool


def read(path: Path) -> Data:
    with path.open(encoding="utf-8", newline="") as lines:
        rows = list(csv.DictReader(lines))
    return {name: {row["case"]: row[name] for row in rows} for name in rows[0] if name != "case"}


def read_missing(path: Path) -> Missing:
    found: Missing = {}
    with path.open(encoding="utf-8", newline="") as lines:
        for row in csv.DictReader(lines):
            never, none = found.get(row["version"], (0, 0))
            found[row["version"]] = never + int(row["never came"]), none + int(row["no tool"])
    return found


def per_launch(grades: Grades) -> list[int]:
    """The passes of each launch."""
    return [launch.count("P") for launch in zip(*grades.values(), strict=True)]


# ---- the campaigns -----------------------------------------------------------------------------


def same_rounds(old: Sequence[str], new: Sequence[str], chance: Random) -> Rounds:
    """Both launches of a round come from the same recorded round."""
    return [(old[at], new[at]) for at in chance.choices(range(len(old)), k=ROUNDS)]


def in_blocks(old: Sequence[str], new: Sequence[str], chance: Random) -> Rounds:
    """The same, for some rounds in a row. After the last round comes the first one again."""
    drawn: Rounds = []
    for _ in range(ROUNDS // BLOCK):
        first = chance.randrange(len(old))
        rows = [(first + step) % len(old) for step in range(BLOCK)]
        drawn += [(old[at], new[at]) for at in rows]
    return drawn


def cell(name: str, run: Run, way: str, margin: Fraction, runs: int) -> Cell:
    old, new = run.rounds(run.old), run.rounds(run.new)
    draw: Callable[[Random], Rounds] = {
        "rounds": partial(same_rounds, old, new),
        "apart": partial(whole_launches, old, new, None),
        "blocks": partial(in_blocks, old, new),
    }[way]
    return Cell(f"{name}, {way}, margin {margin}", len(run.cases), margin, runs, draw)


@dataclass(frozen=True)
class Setting:
    pair: Pair
    way: str
    distance: int
    right: str  # the right verdict. At a distance of 0 there is none.


Played = list[tuple[Setting, Ends]]


def campaigns(data: Data, play_all: PlayAll) -> Played:
    settings: list[Setting] = []
    cells: list[Cell] = []
    for pair in combinations(data, 2):
        run = Run(data[pair[0]], data[pair[1]])
        for name, row in ((" ".join(pair), run), (f"{' '.join(pair)} swapped", run.undone)):
            loss = exact_loss(row)
            for distance in DISTANCES:
                for right, sign in (("PASS", 1), ("BLOCK", -1)):
                    margin = loss + sign * distance * POINT
                    if allowed(margin):
                        for way in ("rounds", "apart"):
                            settings.append(Setting(pair, way, distance, right))
                            cells.append(cell(name, row, way, margin, RUNS))
            if allowed(loss):
                for way in WAYS:
                    settings.append(Setting(pair, way, 0, ""))
                    cells.append(cell(name, row, way, loss, HARD_RUNS))
    return list(zip(settings, play_all(cells), strict=True))


def average(values: Collection[int | Fraction]) -> Fraction:
    """Exact, because a mean of exactly 2.5% is still allowed."""
    return Fraction(sum(values), len(values)) if values else Fraction(0)


def by_pair(played: Played, number: Callable[[Setting, Ends], Fraction]) -> dict[Pair, Fraction]:
    """The mean over the settings of each pair."""
    found: dict[Pair, list[Fraction]] = {}
    for setting, ends in played:
        found.setdefault(setting.pair, []).append(number(setting, ends))
    return {pair: average(values) for pair, values in found.items()}


def at(played: Played, way: str, distance: int, right: Sequence[str] = ("PASS", "BLOCK")) -> Played:
    return [
        (s, ends)
        for s, ends in played
        if (s.way, s.distance) == (way, distance) and (not distance or s.right in right)
    ]


def right_share(rule: str, played: Played) -> dict[Pair, Fraction]:
    return by_pair(played, lambda s, ends: average(said(ends[rule], s.right)))


def wrong_share(rule: str, verdict: str, played: Played) -> dict[Pair, Fraction]:
    return by_pair(played, lambda _, ends: average(said(ends[rule], verdict)))


def two_errors(played: Played, each: Callable[[Setting, Ends], Sequence[int]]) -> float:
    """Two standard errors of the mean over the settings of a pair and then over the pairs."""
    found: dict[Pair, list[Sequence[int]]] = {}
    for setting, ends in played:
        found.setdefault(setting.pair, []).append(each(setting, ends))
    return math.hypot(*map(noise, found.values())) / len(found)


# ---- the tables --------------------------------------------------------------------------------


def right_table(played: Played) -> list[str]:
    lines = [
        f"| Drawn | The margin is | Pairs | {' | '.join(RULES)} |",
        "|---|---|---:|---:|---:|---:|",
    ]
    errors: list[tuple[float, float]] = [(0, 0)]
    for way in ("rounds", "apart"):
        for distance in DISTANCES:
            for what, right in (
                (f"{distance} points from the loss", ("PASS", "BLOCK")),
                (f"{distance} points above it, so PASS is right", ("PASS",)),
                (f"{distance} points below it, so BLOCK is right", ("BLOCK",)),
            ):
                found = at(played, way, distance, right)
                if not found:
                    continue
                shown: list[str] = []
                for rule in RULES:
                    share = right_share(rule, found).values()
                    cost = by_pair(found, lambda _, e, r=rule: average(launches(e[r]))).values()
                    shown.append(f"{float(average(share)):.1%} ({float(average(cost)):.1f})")
                    errors.append(
                        (
                            two_errors(found, lambda s, e, r=rule: said(e[r], s.right)),
                            two_errors(found, lambda _, e, r=rule: launches(e[r])),
                        )
                    )
                pairs = len({s.pair for s, _ in found})
                lines.append(f"| {way} | {what} | {pairs} | {' | '.join(shown)} |")
    shares, costs = zip(*errors, strict=True)
    return [
        *lines,
        "",
        f"The launches on average are in brackets. Each setting was played {RUNS} times. The noise "
        f"(two standard errors) is at most {100 * max(shares):.1f} points and {max(costs):.1f} "
        "launches.",
    ]


def wrong_table(played: Played) -> list[str]:
    lines = [
        "| Drawn | Rule | Pairs | Wrong PASS | Highest | Wrong BLOCK | Highest |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    errors: list[float] = [0]
    for way in WAYS:
        found = at(played, way, 0)
        for rule in RULES:
            shown: list[str] = []
            for verdict in ("PASS", "BLOCK"):
                each = wrong_share(rule, verdict, found)
                if each:
                    share, pair = max((share, pair) for pair, share in each.items())
                    shown += [
                        f"{float(average(each.values())):.2%}",
                        f"{float(share):.1%}" + (f" ({' and '.join(pair)})" if share else ""),
                    ]
                    errors.append(two_errors(found, lambda _, e, r=rule, v=verdict: said(e[r], v)))
            if shown:
                pairs = len({s.pair for s, _ in found})
                lines.append(f"| {way} | {rule} | {pairs} | {' | '.join(shown)} |")
    one = 2 * math.sqrt(LIMIT * (1 - LIMIT) / HARD_RUNS)
    return [
        *lines,
        "",
        f"Each row was played {HARD_RUNS} times. The noise (two standard errors) of a mean is at "
        f"most {100 * max(errors):.2f} points. A single row at the limit of 2.5% has about "
        f"{100 * one:.1f} points, so with other draws another pair can be the highest one.",
    ]


def interval(run: Run) -> Loss:
    """As in the study of 21 changes: two separate samples with one number for each launch."""
    z, free = 1.959964, len(run.rounds(run.old)) - 1
    # Close to the exact value of Student's t. For 40 launches it is 2.0227.
    t = z + (z**3 + z) / (4 * free) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * free**2)
    old, new = ([percent(launch) for launch in run.rounds(side)] for side in (run.old, run.new))
    mean = fmean(old) - fmean(new)
    half = t * math.sqrt(stdev(old) ** 2 / len(old) + stdev(new) ** 2 / len(new))
    return Loss(mean, mean - half, mean + half)


def changes_table(data: Data) -> list[str]:
    lines = [
        "| Change | Old | New | Right with the old one | With the new one | Loss | 95% interval |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for name, (old, new) in CHANGES.items():
        if old in data and new in data:
            run = Run(data[old], data[new])
            before, after = (
                fmean(percent(launch) for launch in run.rounds(side)) for side in (run.old, run.new)
            )
            loss = interval(run)
            lines.append(
                f"| {name} | `{old}` | `{new}` | {before:.1f}% | {after:.1f}% | "
                f"{loss.mean:z.1f} points | {loss.low:z.1f} to {loss.high:z.1f} |"
            )
    return lines


def ends(run: Run, margin: Fraction, rounds: Rounds) -> dict[str, End]:
    """Both rules on these rounds, in their order. They plan with as many rounds as there are."""
    rule = build_rule("replay", run.cases, len(rounds), margin=str(margin))
    return {
        STANDARD: decide(longer_standard_rule(len(run.cases), margin), rounds),
        HISTORY: with_history(rule, rounds)[0],
    }


def in_order(run: Run) -> Rounds:
    return list(zip(run.rounds(run.old), run.rounds(run.new), strict=True))


def rows(data: Data) -> list[Run]:
    pairs = [Run(data[old], data[new]) for old, new in combinations(data, 2)]
    return [row for run in pairs for row in (run, run.undone)]


def part(run: Run, wanted: slice) -> Run:
    old, new = ({c: letters[wanted] for c, letters in side.items()} for side in (run.old, run.new))
    return Run(old, new)


def short_name(rule: str, rounds: int) -> str:
    return f"{rule.split(',')[0]}, {rounds} rounds"


def order_table(data: Data) -> list[str]:
    rounds = len(per_launch(next(iter(data.values()))))
    lines = [
        "| Margin | Rule | Rows | PASS | BLOCK | No verdict | Launches on average |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for points in (5, 10):
        found = [ends(run, points * POINT, in_order(run)) for run in rows(data)]
        for rule in (STANDARD, HISTORY):
            each = [one[rule] for one in found]
            counts = [sum(said(each, verdict)) for verdict in ("PASS", "BLOCK", NONE)]
            lines.append(
                f"| {points} points | {short_name(rule, rounds)} | {len(each)} | "
                f"{' | '.join(map(str, counts))} | {fmean(launches(each)):.1f} |"
            )
    return lines


def halves_table(data: Data) -> list[str]:
    """The verdicts of one half of the rounds against the loss in the other half."""
    if len(per_launch(next(iter(data.values())))) < ROUNDS:
        return ["The look at the two halves needs all 40 rounds, so it is missing here."]
    lines = [
        "| Margin | Rule | Campaigns | The other half agrees | It does not | No verdict |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for points in (5, 10):
        margin = points * POINT
        counts = {rule: [0, 0, 0] for rule in (STANDARD, HISTORY)}
        for run in rows(data):
            first, second = part(run, slice(None, SHORT)), part(run, slice(SHORT, None))
            for here, there in ((first, second), (second, first)):
                loss = exact_loss(there)
                # If the loss is exactly the margin, both verdicts are wrong.
                truth = "PASS" if loss < margin else "BLOCK" if loss > margin else ""
                for rule, (verdict, _) in ends(here, margin, in_order(here)).items():
                    counts[rule][2 if verdict == NONE else verdict != truth] += 1
        for rule, each in counts.items():
            lines.append(
                f"| {points} points | {short_name(rule, SHORT)} | {sum(each)} | "
                f"{' | '.join(map(str, each))} |"
            )
    return lines


# ---- do launches go up and down as a whole? ----------------------------------------------------


def share_above(real: int, shuffled: Sequence[int]) -> float:
    return (1 + sum(value >= real for value in shuffled)) / (1 + len(shuffled))


def whole_test(data: Data) -> float:
    """Shuffles the answers of each case over the launches of a version.

    The sum of the squares stands for the variance, because the mean stays the same.
    """
    chance = Random(1)
    real = sum(passes**2 for grades in data.values() for passes in per_launch(grades))
    shuffled = [0] * SHUFFLES
    for grades in data.values():
        size = len(next(iter(grades.values())))
        everyone = range(size)
        always = sum(letters.count("P") > size / 2 for letters in grades.values())
        # Of each case, the rarer letter is dealt out: a pass more, or a pass less than always.
        rare = [
            (-1, letters.count("f")) if letters.count("P") > size / 2 else (1, letters.count("P"))
            for letters in grades.values()
        ]
        rare = [(sign, count) for sign, count in rare if count]
        for number in range(SHUFFLES):
            passes = [always] * size
            for sign, count in rare:
                for launch in chance.sample(everyone, count):
                    passes[launch] += sign
            shuffled[number] += sum(one**2 for one in passes)
    return share_above(real, shuffled)


def shared_test(data: Data, shuffles: int = 0) -> float:
    """Shuffles the launches of each version, and looks at the passes of all versions in a round."""
    chance = Random(2)
    each = [per_launch(grades) for grades in data.values()]

    def squares() -> int:
        return sum(sum(passes) ** 2 for passes in zip(*each, strict=True))

    real, shuffled = squares(), list[int]()
    for _ in range(shuffles or SHUFFLES):
        for passes in each:
            chance.shuffle(passes)
        shuffled.append(squares())
    return share_above(real, shuffled)


def lasting_test(data: Data) -> float:
    """Shuffles the rounds, and looks at how alike neighbouring launches of a version are."""
    chance = Random(3)
    each = [per_launch(grades) for grades in data.values()]
    size = len(each[0])
    off = [[size * one - sum(passes) for one in passes] for passes in each]
    products = [[sum(v[a] * v[b] for v in off) for b in range(size)] for a in range(size)]
    order = list(range(size))

    def alike() -> int:
        return sum(products[a][b] for a, b in pairwise(order))

    real, shuffled = alike(), list[int]()
    for _ in range(SHUFFLES):
        chance.shuffle(order)
        shuffled.append(alike())
    return share_above(real, shuffled)


def more_shared_test(data: Data) -> float:
    return shared_test(data, MORE_SHUFFLES)


TESTS = {
    "as a whole": whole_test,
    "shared": shared_test,
    "lasting": lasting_test,
    "shared, with more shuffles": more_shared_test,
}


def launches_table(data: Data, missing: Missing | None = None) -> list[str]:
    more = " Never came | Without a tool |" if missing else ""
    lines = [
        "| Version | Right on average | Lowest launch | Highest | Always right | Never | Changing "
        f"| Spread |{more}",
        f"|---|---:|---:|---:|---:|---:|---:|---:|{'---:|---:|' if missing else ''}",
    ]
    for name, grades in data.items():
        run = Run(grades, grades)
        each = [percent(launch) for launch in run.rounds(grades)]
        always, never = (sum(set(x) == {letter} for x in grades.values()) for letter in "Pf")
        lines.append(
            f"| `{name}` | {fmean(each):.1f}% | {min(each):.1f}% | {max(each):.1f}% | {always} | "
            f"{never} | {len(grades) - always - never} | {spread(run, grades):.2f} |"
            + (f" {missing[name][0]} | {missing[name][1]} |" if missing else "")
        )
    return [
        *lines,
        "",
        *(
            [
                "Always right, never right and changing are numbers of cases. The last two columns "
                "are numbers of answers, and both count as fails."
            ]
            if missing
            else []
        ),
        "A spread of 1 is what cases on their own would give. A higher number means that cases of "
        "a launch go right or wrong together.",
    ]


# ---- how we read it ----------------------------------------------------------------------------


def tied(data: Data, pairs: Collection[Pair]) -> float:
    """How much 5 rounds in a row vary, as a share of 5 single rounds. 1 is no difference."""
    shares: list[float] = []
    for old, new in pairs:
        both = zip(per_launch(data[old]), per_launch(data[new]), strict=True)
        lost = [before - after for before, after in both]
        single = pvariance(lost)
        if single:
            rounds = range(len(lost))
            sums = [sum(lost[(at + n) % len(lost)] for n in range(BLOCK)) for at in rounds]
            shares.append(pvariance(sums) / (BLOCK * single))
    return fmean(shares) if shares else 1


def without_a_tool(data: Data, missing: Missing, trials: Data) -> str:
    """What right and wrong mostly mean here."""
    answers = "".join(letters for grades in data.values() for letters in grades.values())
    none = sum(number for _, number in missing.values())
    used = answers.count("P") / (len(answers) - none)
    forced = "".join(next(iter(trials.values())).values())
    return (
        f"In {none / len(answers):.0%} of the answers the model used no tool, and these are "
        f"{none / answers.count('f'):.0%} of all fails. When it used one, it was the right one in "
        f"{used:.0%}. The caller that we copied forces the model to pick a tool, and we did not. "
        f"In the first trial run it had to, and {forced.count('P') / len(forced):.0%} of its "
        "answers were right. So the losses here mostly show how often it used a tool at all. They "
        "are not a grade for the project: the model gets the tools without their parameters, and "
        "only its first answer counts. We did not keep the texts of the answers, so we do not "
        "know why it used no tool."
    )


def readings(data: Data, played: Played, tests: Mapping[str, float]) -> list[str]:
    """The three points of PLAN.md, in its words."""
    wrong = {
        (rule, way, verdict): average(wrong_share(rule, verdict, at(played, way, 0)).values())
        for rule in (STANDARD, HISTORY)
        for way in WAYS
        for verdict in ("PASS", "BLOCK")
    }
    hard = {s.pair for s, _ in at(played, "rounds", 0)}
    pairs = len(hard)
    normal = max(wrong[HISTORY, way, v] for way in ("rounds", "apart") for v in ("PASS", "BLOCK"))
    blocks = max(wrong[HISTORY, "blocks", v] for v in ("PASS", "BLOCK"))
    if pairs < ENOUGH:
        safe = f"open, because table 2 has only {pairs} pairs"
    else:
        safe = "yes" if normal <= LIMIT else "no"
    whole, shared, lasting = (
        tests[name] <= 0.05 for name in ("as a whole", "shared, with more shuffles", "lasting")
    )
    if safe == "yes" and not (whole or shared or lasting):
        safe += ", for launches like these, which hardly went up or down as a whole"
    less = 1 - tied(data, hard)
    over_there = ", so there it is over the limit" if blocks > LIMIT else ""
    first = " ".join(
        [
            f"1. **Is it safe?** {safe.capitalize()}. The highest mean of a wrong verdict of the "
            f"case-history rule is {float(normal):.2%}, drawn as rounds and drawn apart.",
            f"In blocks it is {float(blocks):.2%}{over_there}.",
            "Good and bad times lasted here, and the rule makes no promise for such times."
            if lasting
            else "We could not see good and bad times that last.",
            f"In these launches, 5 rounds in a row vary {abs(less):.0%} "
            f"{'less' if less >= 0 else 'more'} than 5 single ones. So a low number in blocks does "
            "not show that the rule is safe if such times last.",
        ]
    )

    near = at(played, "rounds", DISTANCES[0])

    def lead(found: Played) -> Fraction:
        history, standard = (average(right_share(r, found).values()) for r in (HISTORY, STANDARD))
        return history - standard

    left_out = {
        version: lead([(s, e) for s, e in near if version not in s.pair]) for version in data
    }
    least = min(left_out, key=lambda version: left_out[version])
    both = [average(right_share(rule, near).values()) for rule in (STANDARD, HISTORY)]
    names = {STANDARD: "standard rule", HISTORY: "case-history rule"}
    most = {rule: max(wrong[rule, "rounds", v] for v in ("PASS", "BLOCK")) for rule in names}
    over = [names[rule] for rule, share in most.items() if share > LIMIT]
    if over:
        helps = (
            f"not decided, because the {' and the '.join(over)} gave too many wrong verdicts here"
        )
    elif min(both) >= Fraction(99, 100):
        helps = "a tie, both rules have at least 99%"
    else:
        helps = "yes" if min(lead(near), *left_out.values()) > 0 else "no"
    old, new, least_lead = (float(x) for x in (*both, 100 * left_out[least]))
    second = (
        f"2. **Does it help?** {helps.capitalize()}. 2 points away from the loss, drawn as rounds, "
        f"the right verdict came in {new:.1%} of the campaigns, and with the standard rule in "
        f"{old:.1%}. The lead is smallest without `{least}`, with {least_lead:.1f} points. The "
        f"highest mean of a wrong verdict is {float(most[HISTORY]):.2%}, and "
        f"{float(most[STANDARD]):.2%} with the standard rule."
    )
    real = {pair: name for name, pair in CHANGES.items() if pair in {s.pair for s, _ in near}}
    if real:
        close, wider = (
            100 * float(lead([(s, e) for s, e in at(played, "rounds", far) if s.pair in real]))
            for far in DISTANCES[:2]
        )
        second += (
            f" For the real changes that can be played here ({', '.join(sorted(real.values()))}), "
            f"the lead is {close:.1f} points, and {wider:.1f} points if the margin is "
            f"{DISTANCES[1]} points away."
        )
    if far := at(played, "rounds", DISTANCES[-1]):
        cost = [
            float(average(by_pair(far, lambda _, e, r=rule: average(launches(e[r]))).values()))
            for rule in (HISTORY, STANDARD)
        ]
        if lead(near) > 0 >= lead(far):
            second += " The lead is there only if the loss is close to the margin."
        second += (
            f" {DISTANCES[-1]} points away, the case-history rule needed {cost[0]:.1f} launches on "
            f"average and the standard rule {cost[1]:.1f}."
        )

    if whole:
        spreads = [spread(Run(grades, grades), grades) for grades in data.values()]
        tested = (
            f"Yes. Launches went up and down as a whole, with a spread of {min(spreads):.2f} to "
            f"{max(spreads):.2f}. 1 is what cases on their own would give. What the rule does with "
            "stronger ups and downs is still open."
        )
    elif shared or lasting:
        seen = [
            "All versions had good and bad times in the same rounds." * shared,
            "Launches of a version in neighbouring rounds were alike." * lasting,
        ]
        tested = (
            f"Only in part. {' '.join(filter(None, seen))} But this was too weak to show in the "
            "spread of single launches. So it is still open what the rule does with strong ups and "
            "downs."
        )
    else:
        tested = (
            "No. We could not see that launches go up and down as a whole here. So it is still "
            "open what the rule does if they do."
        )
    third = (
        f"3. **Did we test what we wanted?** {tested} The shares of the shuffles that are at least "
        "as extreme as the real launches: "
        + ", ".join(f"{share:.4f} ({name})" for name, share in tests.items())
        + "."
    )
    if shared != (tests["shared"] <= 0.05):
        third += (
            f" With the planned {SHUFFLES:,} shuffles, the shared test is on the other side of its "
            f"limit of 5%. {MORE_SHUFFLES:,} shuffles are more exact, so they count. We added them "
            "after we had seen the first number."
        )
    return [first, second, third]


def page(
    data: Data, trials: Data, missing: Missing, play_all: PlayAll, tests: Mapping[str, float]
) -> str:
    played = campaigns(data, play_all)
    size, count = len(next(iter(data.values()))), len(per_launch(next(iter(data.values()))))
    parts: list[tuple[str, list[str]]] = [
        ("How we read it", readings(data, played, tests)),
        ("1. Right verdicts", right_table(played)),
        ("2. Wrong verdicts, with the margin at the recorded loss", wrong_table(played)),
        ("3. The real changes", changes_table(data)),
        ("4. In their real order", [*order_table(data), "", *halves_table(data)]),
        ("5. Do launches go up and down as a whole?", launches_table(data, missing)),
        (
            "The two trial runs",
            [
                *launches_table(trials),
                "",
                "In the first trial run the model had to pick a tool, and its answers hardly ever "
                "changed. In the second one and in the main run it could also answer without one. "
                "Most of the noise here comes from that.",
            ],
        ),
    ]
    text = [
        "# Whole launches of another project",
        "`python -m bench.case_history.miro.report` prints this page.",
        fill(
            f"{len(data)} versions of miro-mcp-server with {size} cases and {count} rounds. "
            "[The plan](PLAN.md) says what was run, what is counted and how we read it.",
            100,
            break_long_words=False,
            break_on_hyphens=False,
        ),
        fill(
            without_a_tool(data, missing, trials),
            100,
            break_long_words=False,
            break_on_hyphens=False,
        ),
    ]
    for title, lines in parts:
        wrapped = (
            line
            if line.startswith("|")
            else fill(line, 100, break_long_words=False, break_on_hyphens=False)
            for line in lines
        )
        text += [f"## {title}", "\n".join(wrapped)]
    return "\n\n".join(text)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.case_history.miro.report")
    parser.add_argument("--jobs", type=int, default=2, help="processes")
    parser.add_argument("--folder", type=Path, default=HERE, help="with the three .csv files")
    options = parser.parse_args(argv)
    data, trials = (read(options.folder / name) for name in ("launches.csv", "trials.csv"))
    missing = read_missing(options.folder / "times.csv")
    with ProcessPoolExecutor(options.jobs) as pool:
        waiting = {name: pool.submit(test, data) for name, test in TESTS.items()}

        def play_all(cells: Sequence[Cell]) -> list[Ends]:
            return list(pool.map(play, cells, chunksize=4))

        tests = {name: test.result() for name, test in waiting.items()}
        print(page(data, trials, missing, play_all, tests))


if __name__ == "__main__":
    main()
