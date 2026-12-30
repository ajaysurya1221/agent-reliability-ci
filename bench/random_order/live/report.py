"""Answers the question of PLAN.md, from the files of `record.py write`.

    python -m bench.random_order.live.report [FOLDER] [--jobs 3]

The first line is the whole answer. As long as launches of the tracks are missing, the page only
says how many, so that nobody sees their verdicts before the end. Everything in the page comes from
the files and from fixed seeds, so the same files always give the same page. It takes some minutes,
because it plays three rules on 2,000 new orders of every track.
"""

from __future__ import annotations

import argparse
import csv
import json
import tempfile
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from random import Random
from statistics import fmean
from typing import Any

import yaml

from arci.change_random_order import RandomOrderRule, build_rule
from arci.random_order_bets import Play
from arci.random_order_offers import UNIT, Pair
from arci.random_order_replay import decide_random_order
from bench.case_history.miro.record import MODEL
from bench.random_order.live.design import (
    ADDRESS,
    BLOCK,
    COMMANDS,
    COUNTED,
    FOLLOWS,
    HERE,
    INVALID,
    MARKS,
    NO,
    NONE,
    ONLY_NAMED,
    ORDERS,
    PASS,
    ROUNDS,
    SEEDS,
    YES,
    Command,
    Count,
    Number,
    Reading,
    Track,
    case_names,
    command_cases,
    command_easy,
    fixed,
    found,
    planted_name,
    readings,
    tracks,
    whole,
)
from bench.random_order.live.forecast import (
    NEW,
    RULES,
    STANDARD,
    End,
    Halves,
    Rounds,
    add,
    balances,
    coins,
    in_order,
    kinds_table,
    random_order,
    replay,
)
from bench.random_order.live.record import write_csv

EXIT_CODES = {"0": PASS, "1": BLOCK, "2": NONE, "3": "ERROR"}  # any other end is a stop or a kill
TOGETHER = 250  # new orders that one process plays at a time
DRAWS = 1000  # seeds to check ARCI's draw


@dataclass(frozen=True)
class Launch:
    side: str
    easy: bool
    begun: float
    ended: float
    answers: str  # one letter for each case: P for a pass, f or n for a fail, - if none came


@dataclass(frozen=True)
class Result:
    launches: Mapping[str, Launch]
    rules: Mapping[str, RandomOrderRule]
    codes: Mapping[str, str]  # for each run of the command
    answers: Sequence[Mapping[str, Any]]  # one for each paid answer
    run: Mapping[str, Any]
    plan: bytes


def read(folder: Path) -> Result:
    with (folder / "launches.csv").open(encoding="utf-8", newline="") as lines:
        launches = {
            row["launch"]: Launch(
                row["side"],
                row["kind"] == "easy",
                float(row["begun"]),
                float(row["ended"]),
                row["answers"],
            )
            for row in csv.DictReader(lines)
        }
    with (folder / "commands.csv").open(encoding="utf-8", newline="") as lines:
        codes = {row["run"]: row["exit code"] for row in csv.DictReader(lines)}
    rules = {
        path.stem: RandomOrderRule.from_mapping(yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in (folder / "rules").glob("*.yaml")
    }
    with (folder / "answers.jsonl").open(encoding="utf-8") as lines:
        answers = [json.loads(line) for line in lines]
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    return Result(launches, rules, codes, answers, run, (folder / "plan.json").read_bytes())


# ---- one campaign ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Campaign:
    launches: Sequence[Launch]  # two for each round, as they ran

    def old_first(self) -> list[bool]:
        return [launch.side == "old" for launch in self.launches[::2]]

    def halves(self) -> list[list[Pair]]:
        """The results of the first and of the second launch of each round."""
        return [
            [
                None if "-" in (a, b) else (int(a == "P"), int(b == "P"))
                for a, b in zip(one.answers, two.answers, strict=True)
            ]
            for one, two in zip(self.launches[::2], self.launches[1::2], strict=True)
        ]

    def as_drawn(self, rule: RandomOrderRule) -> bool:
        """Did the launches run one after the other, and in each round as the rule file says?"""
        sides: list[str] = []
        for number in range(1, len(self.launches) // 2 + 1):
            sides += ("old", "new") if rule.old_first(number) else ("new", "old")
        return (
            [launch.side for launch in self.launches] == sides
            and all(launch.begun <= launch.ended for launch in self.launches)
            and all(one.ended <= two.begun for one, two in pairwise(self.launches))
        )

    def verdicts(self, rule: RandomOrderRule, reading: Reading) -> tuple[End, End]:
        """What the module and ARCI's own replay say about the launches as they ran."""
        rounds = in_order(self.halves(), self.old_first())
        with_planted = [[*pairs, *[(1, 0)] * reading.planted] for pairs in rounds]
        return random_order(reading, self.old_first(), rounds), arci_says(rule, with_planted)


def arci_says(rule: RandomOrderRule, rounds: Rounds) -> End:
    """The verdict of ARCI's own replay (`arci verdict`), from a rule file and result files."""
    with tempfile.TemporaryDirectory() as made:
        files: tuple[list[Path], list[Path]] = ([], [])
        for number, pairs in enumerate(rounds, 1):
            for side in (0, 1):
                path = Path(made, f"{side}-{number}.csv")
                words = (
                    "error" if pair is None else ("fail", "pass")[pair[side]] for pair in pairs
                )
                write_csv(path, ("task_id", "outcome"), zip(rule.tasks, words, strict=True))
                files[side].append(path)
        decision = decide_random_order(rule, *files, fmt="csv")
    return decision.verdict.value, decision.stopped_at_round


def fits(rule: RandomOrderRule, cases: Sequence[str], planted: int, margin: Fraction) -> bool:
    names = [*cases, *(planted_name(k + 1) for k in range(planted))]
    return names == list(rule.tasks) and Fraction(rule.margin) == margin


# ---- the runs of the command and the tracks ----------------------------------------------------


@dataclass(frozen=True)
class Ran:
    """A run of the command."""

    name: str
    command: Command
    found: str  # the verdict, or why there is none
    rounds: int  # whole ones
    counts: bool  # it came to its end, or its rounds have a verdict
    ordered: bool
    same: bool  # do the module and ARCI's replay say the same about the recorded answers?
    balances: tuple[float, float]  # for PASS and BLOCK, after the last whole round


def ran(result: Result, run: str, command: Command) -> Ran:
    code = result.codes[run]
    count = sum(name.startswith(f"{run}/") for name in result.launches)
    launches = [result.launches[f"{run}/{number}"] for number in range(count)]
    rounds = max(0, count - 1) // 2
    campaign = Campaign(launches[1 : 2 * rounds + 1])  # the launch before them finds the cases
    reading = Reading(command.name, command.planted, command.margin, command.right)
    module, last = (NONE, 0), (UNIT, UNIT)
    if rounds:
        old_first = campaign.old_first()
        played = in_order(campaign.halves(), old_first)
        module = random_order(reading, old_first, played)
        last = balances(Play, reading, tuple(old_first), tuple(map(tuple, played)))[-1]
    # A stop can break a run right after its last round. Its verdict stands all the same. If not,
    # somebody could look at the balances and stop a run that goes wrong.
    found = EXIT_CODES.get(code, module[0] if module[0] != NONE else code)
    counts, rule = found != code, result.rules.get(run)
    ordered = same = False
    if counts and rule and rounds and (code not in EXIT_CODES or count % 2):
        ordered = launches[0].side == "old" and campaign.as_drawn(rule)
        end = found, rounds
        same = fits(rule, command_cases(command), command.planted, command.margin) and (
            campaign.verdicts(rule, reading) == (end, end)
        )
    shown = last[0] / UNIT, last[1] / UNIT
    return Ran(run, command, found, rounds, counts, ordered, same, shown)


def runs_of(result: Result) -> list[Ran]:
    """All runs of the command, in the order in which they began."""
    return [
        ran(result, run, command)
        for command in COMMANDS
        for run in sorted(
            (run for run in result.codes if run.split(".")[0] == command.name),
            key=lambda name: int(name.split(".")[1]),
        )
    ]


def that_count(runs: Sequence[Ran]) -> list[Ran | None]:
    """For each command, the first run that counts."""
    return [next((x for x in runs if x.command == c and x.counts), None) for c in COMMANDS]


def launch_names(track: Track) -> list[str]:
    return [f"{track.name}/{n}/{half}" for n in range(1, ROUNDS + 1) for half in (1, 2)]


def campaign_of(result: Result, track: Track) -> Campaign:
    return Campaign([result.launches[name] for name in launch_names(track)])


def rule_of(result: Result, track: Track) -> RandomOrderRule | None:
    """The rule file of a track, if it has the cases and the margin of the plan."""
    rule, null = result.rules.get(track.name), readings()[0]
    return rule if rule and fits(rule, track.cases, null.planted, null.margin) else None


Job = tuple[str, Halves, int, int]  # a track, its launches, and from where to where of its orders


def play_orders(job: Job) -> dict[str, dict[str, Count]]:
    name, halves, start, stop = job
    orders = coins(Random(SEEDS["new orders"].format(name)), stop)
    return replay(halves, orders[start:], RULES)


def new_orders(result: Result, jobs: int) -> dict[Track, dict[str, dict[str, Count]]]:
    """What the three rules say about each track if the order is drawn again and again."""
    planned = tracks(case_names())
    waiting: list[Job] = [
        (track.name, campaign_of(result, track).halves(), start, min(start + TOGETHER, ORDERS))
        for track in planned
        for start in range(0, ORDERS, TOGETHER)
    ]
    if jobs == 1:
        done = list(map(play_orders, waiting))
    else:
        with ProcessPoolExecutor(jobs) as pool:
            done = list(pool.map(play_orders, waiting))
    return {
        track: {
            rule: {
                reading.name: add(
                    part[rule][reading.name]
                    for (name, *_), part in zip(waiting, done, strict=True)
                    if name == track.name
                )
                for reading in readings()
            }
            for rule in RULES
        }
        for track in planned
    }


# ---- is the run valid, and is it the one of the plan? ------------------------------------------


def differing(then: object, now: object, path: str = "") -> Iterator[str]:
    """The names of all values that are not the same."""
    if isinstance(then, dict) and isinstance(now, dict):
        for key in sorted({*then, *now}):
            yield from differing(then.get(key), now.get(key), f"{path}, {key}" if path else key)
    elif isinstance(then, list) and isinstance(now, list) and len(then) == len(now):
        for number, (one, two) in enumerate(zip(then, now, strict=True), 1):
            yield from differing(one, two, f"{path} {number}")
    elif then != now:
        yield path


def since_the_plan(result: Result) -> tuple[list[str], list[str]]:
    """What changed since plan.json was written: what makes the run not valid, and the rest."""
    plan, now = json.loads(result.plan), fixed()
    then: dict[str, Any] = plan.get("fixed", {})
    files = [
        name.removeprefix("files, ") for name in differing(then.get("files", {}), now["files"])
    ]
    broken = list(differing({**then, "files": 0}, {**now, "files": 0}))
    broken += [name for name in files if name not in ONLY_NAMED]
    digests = {track["name"]: track["rule_sha256"] for track in plan.get("tracks", ())}
    for track in tracks(case_names()):
        rule = rule_of(result, track)
        if rule is None or rule.digest() != digests.get(track.name):
            broken.append(f"the rule file of {track.name}")
    return broken, [name for name in files if name in ONLY_NAMED]


def passed(launches: Sequence[Launch]) -> float:
    return fmean(letter == "P" for launch in launches for letter in launch.answers)


def by_kind(result: Result) -> tuple[float, float]:
    """The share of cases that passed in the easy and in the hard launches of the tracks."""
    some = [result.launches[name] for t in tracks(case_names()) for name in launch_names(t)]
    return passed([x for x in some if x.easy]), passed([x for x in some if not x.easy])


def planned_launches(result: Result) -> Mapping[str, tuple[bool, Sequence[str]]]:
    """For each launch that could be there: is it an easy one, and what are its cases?"""
    planned: dict[str, tuple[bool, Sequence[str]]] = {
        name: (easy, track.cases)
        for track in tracks(case_names())
        for name, easy in zip(launch_names(track), track.easy, strict=True)
    }
    for command in COMMANDS:
        for run in result.codes:
            if run.split(".")[0] == command.name:
                for number, easy in enumerate(command_easy(command)):
                    planned[f"{run}/{number}"] = easy, command_cases(command)
    return planned


def faults(result: Result, runs: Sequence[Ran | None]) -> list[str]:
    """Why the run is not valid. Neither the rule nor ARCI can cause one of these."""
    found = [f"{name} is not as in the plan" for name in since_the_plan(result)[0]]
    found += [
        f"the run {command.name} of the command is missing"
        for one, command in zip(runs, COMMANDS, strict=True)
        if one is None
    ]
    planned = planned_launches(result)
    said: defaultdict[str, dict[str, bool]] = defaultdict(dict)
    for answer in result.answers:
        said[answer["launch"]][answer["case"]] = answer["passed"]
    for name, launch in result.launches.items():
        easy, cases = planned[name]
        letters = dict(zip(cases, launch.answers, strict=True))
        if launch.easy != easy:
            found.append(f"the launch {name} did not have the conditions of the plan")
        if said[name] != {case: x == "P" for case, x in letters.items() if x != "-"}:
            found.append(f"the launch {name} has other answers in answers.jsonl")
        if "-" in launch.answers and name.count("/") == 2:
            found.append(f"the launch {name} of a track has an answer that never came")
    good, bad = by_kind(result)
    if good - bad < MARKS.apart:
        found.append(
            f"easy launches passed only {100 * (good - bad):.1f} points more than hard ones"
        )
    if result.run["address"] != ADDRESS or result.run["practice"]:
        found.append(f"the answers came from {result.run['address']}")
    others = {str(answer["model"]) for answer in result.answers} - {MODEL}
    if others:
        found.append(f"other models answered: {', '.join(sorted(others))}")
    ids = [answer["id"] for answer in result.answers]
    if not all(ids) or len(set(ids)) < len(ids):
        found.append("not every answer has an id of its own")
    return found


# ---- the page ----------------------------------------------------------------------------------


def shown(number: Number) -> str:
    if number.value > 1:
        return f"{float(number.value):.1f}"
    return f"{float(number.value):.2%} ({100 * number.error:.2f})"


Row = tuple[str, str, str, str, str]  # the mark, what is counted, the limit, the number, the answer


def marks(
    result: Result,
    played: Mapping[Track, Mapping[str, Mapping[str, Count]]],
    runs: Sequence[Ran | None],
) -> list[Row]:
    numbers = found(
        [one[NEW] for one in played.values()], [one[STANDARD] for one in played.values()]
    )
    rows = [
        (*row, shown(number), answer)
        for row, number, answer in zip(COUNTED, numbers, numbers.answers(), strict=True)
    ]
    null = readings()[0]
    late = [one.name for one in runs if one and not one.ordered]
    other = [one.name for one in runs if one and not one.same]
    for track in played:
        campaign, rule = campaign_of(result, track), rule_of(result, track)
        if rule is None:
            continue  # then the run is not valid
        if not campaign.as_drawn(rule):
            late.append(track.name)
        module, replayed = campaign.verdicts(rule, null)
        if module != replayed:
            other.append(track.name)
    right = sum(one is not None and one.found == one.command.right for one in runs)

    def none(mark: str, counted: str, names: Sequence[str]) -> Row:
        return mark, counted, "none", ", ".join(names) or "none", NO if names else YES

    return [
        *rows,
        none("Order", "not in the drawn order, or two launches at once", late),
        (
            "Command",
            "runs with the right verdict",
            f"all {len(COMMANDS)}",
            str(right),
            YES if right == len(COMMANDS) else NO,
        ),
        none("Command", "ARCI's replay and the module do not agree", other),
    ]


def rules_table(played: Mapping[Track, Mapping[str, Mapping[str, Count]]]) -> list[str]:
    lines = [f"| Rule | {' | '.join(what for _, what, _ in COUNTED if 'control' not in what)} |"]
    lines.append("|---|" + "---:|" * (len(COUNTED) - 1))
    for rule in RULES:
        tallies = [one[rule] for one in played.values()]
        numbers = found(tallies, tallies)
        cells = [shown(x) for x in numbers if x is not numbers.control]
        lines.append(f"| {rule} | {' | '.join(cells)} |")
    return lines


def drawn_table(result: Result) -> list[str]:
    """The verdicts in the order in which the launches really ran."""
    lines = [
        f"| Track | Conditions | {' | '.join(x.name for x in readings())} |",
        "|---|---|" + "---|" * len(readings()),
    ]
    for track in tracks(case_names()):
        campaign = campaign_of(result, track)
        rounds = in_order(campaign.halves(), campaign.old_first())
        ends = [random_order(x, campaign.old_first(), rounds) for x in readings()]
        cells = " | ".join("none" if end[0] == NONE else f"{end[0]}, {end[1]}" for end in ends)
        lines.append(f"| {track.name} | {track.kind} | {cells} |")
    return lines


def draw_line() -> str:
    """ARCI's draw, with seeds that are always the same. This needs no call."""
    orders: list[list[bool]] = []
    for number in range(DRAWS):
        seed = sha256(SEEDS["draws"].format(number).encode()).hexdigest()
        rule = build_rule("draw", ["a case"], ROUNDS, margin="1/4", order_seed=seed)
        orders.append([rule.old_first(number) for number in range(1, ROUNDS + 1)])
    rounds = [fmean(column) for column in zip(*orders, strict=True)]
    again = fmean(one == two for order in orders for one, two in pairwise(order))
    furthest = max(rounds, key=lambda share: abs(share - 0.5))
    return (
        f"ARCI's draw, checked without a call: with {DRAWS:,} fixed seeds, the old version ran "
        f"first in {fmean(rounds):.1%} of the rounds, and in {furthest:.1%} for the round that is "
        f"furthest from one half. A round had the same order as the one before in {again:.1%}. "
        "Fair coins give 50% for each of these, give or take a few points for the single round."
    )


def calls_lines(result: Result) -> list[str]:
    run = result.run
    kinds: Mapping[str, Mapping[str, int]] = run["tokens"]
    took = max(launch.ended for launch in result.launches.values()) / 60
    lines = [
        "| Calls | Answers | New input | Kept for later calls | Kept input | Output |",
        "|---|" + "---:|" * 5,
    ]
    for kind, sums in kinds.items():
        cells = (f"{sums[name]:,}" for name in ("calls", "new", "kept", "read", "output"))
        lines.append(f"| {kind} | {' | '.join(cells)} |")
    lines += [
        "",
        f"The answers came from {run['address']}, and the first call was at {run['first call']}. "
        f"All calls together cost at most ${run['dollars']:.2f}. With all pauses, they took "
        f"{took:.0f} minutes. Answers that never came: {run['lost'] or 'none'}.",
    ]
    if run["stopped"]:
        lines.append(f"The recorder stopped at the end: {run['stopped']}.")
    return lines


def not_counted(runs: Sequence[Ran]) -> list[str]:
    counted = that_count(runs)
    others = [
        f"{one.name} ({one.found} after {one.rounds} rounds, with a balance of "
        f"{one.balances[0]:.1f} for PASS and {one.balances[1]:.1f} for BLOCK)"
        for one in runs
        if one not in counted
    ]
    return [f"Runs of the command that do not count: {', '.join(others)}."] if others else []


HOW_TO_READ = """\
This is the live test of ARCI's random-order rule. PLAN.md says what the marks and the conditions
mean. We know the loss of every track exactly. With the margin at the loss, every verdict is wrong.
In the other two readings, the margin is 10 points away from it, and one verdict is right. In
brackets is one standard error in points. It is only that of the new orders. Other launches would
give other numbers."""

WHAT_IT_SHOWS = """\
These numbers show how the random-order rule did on fresh answers of one model, while we switched
the conditions with one API setting. Both versions made the same calls. So a wrong share above the
limit would mean a fault in the program or in the proof. The numbers do not show what happens if
tasks influence each other while two different versions run, if the loss changes from round to
round, or if answers get lost."""

RULES_TOGETHER = """\
Each rule promises at most 2.5% for each of the two wrong verdicts, but only the one with the random
order promises it also if the conditions change. If a rule is wrong more often than it promises,
its right verdicts are no merit, however many and early they are."""

SINGLE = """\
The verdict of the random-order rule and its round, for each track. These are single campaigns, and
no mark uses their verdicts. With the margin at the loss, every verdict is wrong, and the proof
allows each of the two in 2.5% of all campaigns."""

PRACTICE = f"This was only practice and gives no answer, because the calls did not go to {ADDRESS}."


def wrong_ends(runs: Sequence[Ran]) -> str:
    """What part 1 said stays known, whatever happens to the tracks after it."""
    return " ".join(
        f"{one.name} ended with {one.found}, and {one.command.right} is right."
        for one in that_count(runs)
        if one and one.found != one.command.right
    )


def not_finished(result: Result, left: int, runs: Sequence[Ran]) -> list[str]:
    lines = [f"**Not finished:** missing launches of the tracks: {left}. No verdicts of them yet."]
    if result.run["practice"]:
        lines.append(PRACTICE)
    if result.run["stopped"]:
        lines.append(f"The recorder stopped: {result.run['stopped']}.")
    if wrong := wrong_ends(runs):
        lines.append(f"{wrong} That is a no, also if the rest never runs.")
    else:
        lines.append("If the rest never runs, the answer is not valid.")
    return lines + not_counted(runs)


def page(result: Result, jobs: int = 1) -> list[str]:
    wanted = [name for track in tracks(case_names()) for name in launch_names(track)]
    left = sum(name not in result.launches for name in wanted)
    runs = runs_of(result)
    if left:
        return not_finished(result, left, runs)
    played = new_orders(result, jobs)
    not_valid = faults(result, that_count(runs))
    rows = marks(result, played, that_count(runs))
    answer = INVALID if not_valid else whole(row[-1] for row in rows)
    follows = PRACTICE if result.run["practice"] else FOLLOWS[answer]
    lines = [f"**The answer: {answer}.** {follows}", ""]
    changed = since_the_plan(result)
    if changed[1]:
        lines += [f"**Changed since the plan:** {', '.join(changed[1])}.", ""]
    if not_valid:
        if (wrong := wrong_ends(runs)) and not result.run["practice"]:
            lines += [f"**{wrong}** So what follows is the same as after a no.", ""]
        lines += [f"- Not valid: {fault}." for fault in not_valid]
        lines += ["", "The marks below are only shown. They are no answer.", ""]
    lines += ["| Mark | What is counted | Limit | Found | Answer |", "|---|---|---|---:|---|"]
    lines += [f"| {' | '.join(row)} |" for row in rows]
    lines += ["", HOW_TO_READ, "", WHAT_IT_SHOWS]
    lines += ["", "## All three rules on the same new orders", "", RULES_TOGETHER, ""]
    lines += [
        *rules_table(played),
        "",
        *kinds_table({track: [one] for track, one in played.items()}),
    ]
    lines += ["", "## The order in which the launches ran", "", SINGLE, "", *drawn_table(result)]
    lines += ["", "| Run of the command | Right verdict | Verdict | Rounds |", "|---|---|---|---:|"]
    lines += [
        f"| {x.name} | {x.command.right} | {x.found} | {x.rounds} |" for x in that_count(runs) if x
    ]
    for line in not_counted(runs):
        lines += ["", line]
    first = sum(result.launches[name].side == "old" for name in wanted[::2])
    easy, hard = by_kind(result)
    lines += [
        "",
        f"In the tracks, {easy:.1%} of the cases passed in easy launches and {hard:.1%} in hard",
        f"ones. The old version ran first in {first} of {len(wanted) // 2} rounds.",
        draw_line(),
        "",
        "## The calls",
        "",
        *calls_lines(result),
        "",
        f"The sha256 of plan.json is `{sha256(result.plan).hexdigest()}`.",
    ]
    if not any(changed):
        lines.append("Nothing changed since the plan.")
    return lines


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.random_order.live.report")
    parser.add_argument("folder", type=Path, nargs="?", default=HERE / "result")
    parser.add_argument("--jobs", type=int, default=3)
    options = parser.parse_args(argv)
    print("\n".join(page(read(options.folder), options.jobs)))


if __name__ == "__main__":
    main()
