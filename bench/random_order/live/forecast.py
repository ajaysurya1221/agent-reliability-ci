"""What we expect of the live test, from launches that were recorded before it.

    python -m bench.random_order.live.forecast marks [--jobs 3]
    python -m bench.random_order.live.forecast designs
    python -m bench.random_order.live.forecast commands
    python -m bench.random_order.live.forecast changed

Each command writes its tables to a file next to PLAN.md, such as forecast-marks.md, and PLAN.md
shows the same tables. `marks` says what the design should give and how often a good rule and some
broken ones pass. `designs` compares numbers of tracks. `commands` is about the runs of the real
command and the cost. `changed` asks what happens if the model answers differently now.

The launches are those of bench/case_history/miro. In trials.csv, the model had to pick a tool in 10
launches, which are the easy ones here, and it had its default settings in 10 others, the hard ones.
No model is called. All draws depend only on names, so the same command always writes the same file.
"""

from __future__ import annotations

import argparse
import csv
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache, partial
from pathlib import Path
from random import Random
from statistics import fmean, variance

from arci.change_case_history import CaseHistoryRule, build_rule
from arci.random_order_bets import Play
from arci.random_order_offers import TARGET, Pair
from arci.suite_stats import SuiteRule
from bench.case_history.replay import longer_standard_rule, with_history
from bench.decafclaw_history.report import decide
from bench.random_order.live.design import (
    BLOCK,
    COMMANDS,
    COUNTED,
    HERE,
    KINDS,
    NO,
    NONE,
    OPEN,
    ORDERS,
    PASS,
    PRICES,
    RECORDED,
    ROUNDS,
    TOKENS,
    TRACKS,
    VERSION,
    YES,
    Command,
    Count,
    Found,
    Number,
    Reading,
    Tally,
    Track,
    call_cost,
    case_names,
    command_calls,
    command_cases,
    command_easy,
    commands_cost,
    found,
    readings,
    track_cost,
    tracks,
    whole,
)

End = tuple[str, int]  # the verdict and its round
Rounds = Sequence[Sequence[Pair]]  # for each round, the old and the new result of each case
Halves = Sequence[Sequence[Pair]]  # the same, but with the first launch and the second one
Rule = Callable[[Reading, Sequence[bool], Rounds], End]
Tallies = Mapping[str, Tally]  # by rule

RECORDINGS = 4  # made-up recordings of each track, each with as many new orders as the real one
CAMPAIGNS = 1000  # of each run of the command, and four times as many if only the new rule plays
EXPERIMENTS = 10_000  # made-up tests, each with one recording of every track


# ---- the rules ---------------------------------------------------------------------------------


@lru_cache(maxsize=8)  # so that the rules with another target need not play it again
def balances(
    play: type[Play],
    reading: Reading,
    old_first: tuple[bool, ...],
    rounds: tuple[tuple[Pair, ...], ...],
) -> list[tuple[int, int]]:
    """ARCI's own module: the balances for PASS and BLOCK after each round, up to a verdict."""
    planted: list[Pair] = [(1, 0)] * reading.planted
    found: list[tuple[int, int]] = []
    campaign = play(len(rounds[0]) + reading.planted, ROUNDS, reading.margin)
    for first, pairs in zip(old_first, rounds, strict=True):
        campaign.advance(first, [*pairs, *planted])
        found.append((campaign.wealth[0], campaign.wealth[1]))
        if max(campaign.wealth) >= TARGET:
            break
    return found


def random_order(
    reading: Reading,
    old_first: Sequence[bool],
    rounds: Rounds,
    play: type[Play] = Play,
    target: int = TARGET,
) -> End:
    """If both sides cross in one round, ARCI says BLOCK."""
    path = balances(play, reading, tuple(old_first), tuple(map(tuple, rounds)))
    for number, (to_pass, to_block) in enumerate(path, 1):
        if max(to_pass, to_block) >= target:
            return BLOCK if to_block >= target else PASS, number
    return NONE, len(rounds)


@lru_cache(maxsize=64)
def older_rules(cases: int, margin: Fraction) -> tuple[CaseHistoryRule, SuiteRule]:
    names = [f"case-{number:03}" for number in range(cases)]
    return build_rule("replay", names, ROUNDS, margin=str(margin)), longer_standard_rule(
        cases, margin
    )


def letters(reading: Reading, rounds: Rounds) -> list[tuple[str, str]]:
    """The rounds as the older two rules read them here, with a lost pair as two fails."""
    found: list[tuple[str, str]] = []
    for pairs in rounds:
        old, new = zip(*(pair or (0, 0) for pair in pairs), strict=True)
        sides = "".join("fP"[x] for x in old), "".join("fP"[x] for x in new)
        found.append((sides[0] + "P" * reading.planted, sides[1] + "f" * reading.planted))
    return found


def case_history(reading: Reading, _: Sequence[bool], rounds: Rounds) -> End:
    rule = older_rules(len(rounds[0]) + reading.planted, reading.margin)[0]
    return with_history(rule, letters(reading, rounds))[0]


def standard(reading: Reading, _: Sequence[bool], rounds: Rounds) -> End:
    rule = older_rules(len(rounds[0]) + reading.planted, reading.margin)[1]
    return decide(rule, letters(reading, rounds))


class WinsTwice(Play):
    """Broken on purpose: a bet that wins pays twice the win that the proof allows."""

    def advance(self, old_first: bool, pairs: Sequence[Pair]) -> None:
        before = self.wealth
        super().advance(old_first, pairs)
        self.wealth = [
            now + max(0, now - was) for now, was in zip(self.wealth, before, strict=True)
        ]


def wins_twice(reading: Reading, old_first: Sequence[bool], rounds: Rounds) -> End:
    return random_order(reading, old_first, rounds, WinsTwice)


def order_ignored(reading: Reading, old_first: Sequence[bool], rounds: Rounds) -> End:
    """Broken on purpose: it is always told that the old version ran first."""
    return random_order(reading, [True] * len(old_first), rounds)


def order_of_next_round(reading: Reading, old_first: Sequence[bool], rounds: Rounds) -> End:
    """Broken on purpose: the launches did not run in the order that the rule is told."""
    return random_order(reading, [*old_first[1:], old_first[0]], rounds)


NEW, HISTORY, STANDARD = "Random order", "Case history", "Standard"
RULES: dict[str, Rule] = {NEW: random_order, HISTORY: case_history, STANDARD: standard}
BROKEN: dict[str, Rule] = {
    "every win counts twice": wins_twice,
    "always told that the old version ran first": order_ignored,
    "told the order of the next round": order_of_next_round,
    "verdict at a balance of 10, not 40": partial(random_order, target=TARGET // 4),
    "verdict at a balance of 20, not 40": partial(random_order, target=TARGET // 2),
}


# ---- one recording and its new orders ----------------------------------------------------------


def in_order(halves: Halves, old_first: Sequence[bool]) -> Rounds:
    """Both launches of a round made the same calls, so each may be the old or the new one."""
    return [
        pairs if first else [pair and (pair[1], pair[0]) for pair in pairs]
        for first, pairs in zip(old_first, halves, strict=True)
    ]


def coins(chance: Random, count: int) -> list[list[bool]]:
    return [[chance.random() < 0.5 for _ in range(ROUNDS)] for _ in range(count)]


def count(ends: Sequence[End], right: str) -> Count:
    said = Counter(verdict for verdict, _ in ends)
    took = sum(at if verdict == right else ROUNDS for verdict, at in ends)
    return Count(len(ends), said[PASS], said[BLOCK], took)


def add(counts: Iterable[Count]) -> Count:
    return Count(*map(sum, zip(*counts, strict=True)))


def replay(
    halves: Halves, orders: Sequence[Sequence[bool]], rules: Mapping[str, Rule]
) -> dict[str, dict[str, Count]]:
    """What the rules say about the same launches in many orders."""
    ends: defaultdict[tuple[str, Reading], list[End]] = defaultdict(list)
    for old_first in orders:
        rounds = in_order(halves, old_first)
        for reading in readings(len(rounds[0])):
            for name, rule in rules.items():
                ends[name, reading].append(rule(reading, old_first, rounds))
    found: dict[str, dict[str, Count]] = {name: {} for name in rules}
    for (name, reading), some in ends.items():
        found[name][reading.name] = count(some, reading.right)
    return found


# ---- made-up recordings ------------------------------------------------------------------------

Launches = Mapping[tuple[str, bool], Sequence[Mapping[str, int]]]  # by version, and easy or hard


@lru_cache(maxsize=1)
def recorded() -> Launches:
    """Whole launches, each with 1 for a pass and 0 for a fail of each case."""
    found: dict[tuple[str, bool], list[dict[str, int]]] = {}

    def take(version: str, easy: bool, rows: Mapping[str, str]) -> None:
        size = len(next(iter(rows.values())))
        found[version, easy] = [
            {case: int(grades[at] == "P") for case, grades in rows.items()} for at in range(size)
        ]

    with RECORDED.open(encoding="utf-8", newline="") as lines:
        main = {row["case"]: row for row in csv.DictReader(lines)}
    with RECORDED.with_name("trials.csv").open(encoding="utf-8", newline="") as lines:
        # The main run left one case out, because it has no right tool in some versions.
        trials = {row["case"]: row for row in csv.DictReader(lines) if row["case"] in main}
    for version in {one for c in COMMANDS for one in (c.old, c.new)} - {VERSION}:
        take(version, False, {case: row[version] for case, row in main.items()})
    take(VERSION, True, {case: row["first trial run"] for case, row in trials.items()})
    take(VERSION, False, {case: row["second trial run"] for case, row in trials.items()})
    return found


@dataclass(frozen=True)
class Change:
    """How the answers in hard launches differ from the recorded ones."""

    name: str
    lost: float = 0.0  # the chance that a pass becomes a fail
    won: float = 0.0  # the chance that a fail becomes a pass


AS_RECORDED = Change("as recorded")
CHANGES = (
    Change("10 points fewer", lost=1 / 6),
    Change("10 points more", won=1 / 4),
    Change("16 points more, so that the run is just valid", won=2 / 5),
)


def made_up(track: Track, chance: Random, change: Change = AS_RECORDED) -> Halves:
    """Whole recorded launches of the right kind, in the place of the first and the second one."""
    launches: list[list[int]] = []
    for easy in track.easy:
        launch = chance.choice(recorded()[VERSION, easy])
        row = [launch[case] for case in track.cases]
        if not easy and change != AS_RECORDED:
            row = [
                x - (chance.random() < change.lost) if x else int(chance.random() < change.won)
                for x in row
            ]
        launches.append(row)
    return [
        list(zip(one, two, strict=True))
        for one, two in zip(launches[::2], launches[1::2], strict=True)
    ]


Job = tuple[Track, int, Mapping[str, Rule], Change]  # the number is that of the recording


def play_recording(job: Job) -> dict[str, dict[str, Count]]:
    track, number, rules, change = job
    halves = made_up(track, Random(f"forecast, {track.name}, {number}"), change)
    orders = coins(Random(f"forecast, orders of {track.name}, {number}"), ORDERS)
    return replay(halves, orders, rules)


def play_tracks(
    planned: Sequence[Track], rules: Mapping[str, Rule], jobs: int, change: Change = AS_RECORDED
) -> dict[Track, list[dict[str, dict[str, Count]]]]:
    """What the rules say about each made-up recording of each track."""
    waiting: list[Job] = [
        (track, number, rules, change) for track in planned for number in range(RECORDINGS)
    ]
    if jobs == 1:
        done = list(map(play_recording, waiting))
    else:
        with ProcessPoolExecutor(jobs) as pool:
            done = list(pool.map(play_recording, waiting))
    return {
        track: done[at * RECORDINGS : (at + 1) * RECORDINGS] for at, track in enumerate(planned)
    }


def play_command(
    command: Command, rules: Mapping[str, Rule], campaigns: int
) -> dict[str, list[End]]:
    """Campaigns of whole recorded launches, each with an order of its own."""
    chance = Random(f"forecast, {command.name}")
    reading = Reading(command.name, command.planted, command.margin, command.right)
    cases, easy = command_cases(command), command_easy(command)[1:]
    ends: dict[str, list[End]] = {name: [] for name in rules}
    for old_first in coins(chance, campaigns):
        rounds: list[list[Pair]] = []
        for number, first in enumerate(old_first):
            old_easy, new_easy = easy[2 * number : 2 * number + 2][:: 1 if first else -1]
            old = chance.choice(recorded()[command.old, old_easy])
            new = chance.choice(recorded()[command.new, new_easy])
            rounds.append([(old[case], new[case]) for case in cases])
        for name, rule in rules.items():
            ends[name].append(rule(reading, old_first, rounds))
    return ends


# ---- made-up tests -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Tests:
    """Many whole tests of one rule."""

    found: Sequence[Found]
    safe: Counter[str]
    all: Counter[str]  # the answer of the whole test


def tests(
    rule: Sequence[Sequence[Tally]],
    control: Sequence[Sequence[Tally]],
    commands: Mapping[str, Sequence[End]],
) -> Tests:
    """Each test takes one recording of every track and one campaign of each run in `commands`. The
    order and the agreement with ARCI's replay test the programs, so they count as a yes here."""
    chance = Random("forecast of the marks")
    every: list[Found] = []
    safe: Counter[str] = Counter()
    answer: Counter[str] = Counter()
    for _ in range(EXPERIMENTS):
        picked = [chance.randrange(RECORDINGS) for _ in rule]
        one = found(
            [some[at] for some, at in zip(rule, picked, strict=True)],
            [some[at] for some, at in zip(control, picked, strict=True)],
        )
        fine = all(chance.choice(commands[c.name])[0] == c.right for c in COMMANDS if commands)
        answers = one.answers()
        every.append(one)
        safe[whole(answers[:4])] += 1
        answer[whole([*answers, YES if fine else NO])] += 1
    return Tests(every, safe, answer)


def three(counted: Counter[str]) -> str:
    return " / ".join(f"{100 * counted[x] / counted.total():.1f}" for x in (YES, OPEN, NO))


def between(numbers: Sequence[Number]) -> str:
    """The mean and the range that holds 99 of 100 tests."""
    some, cut = sorted(float(one.value) for one in numbers), len(numbers) // 200
    digits = ".1f" if some[-1] > 1 else ".2%"
    return f"{fmean(some):{digits}} ({some[cut]:{digits}} to {some[-cut - 1]:{digits}})"


def kinds_table(played: Mapping[Track, Sequence[Tallies]]) -> list[str]:
    """For each kind of conditions: wrong verdicts at the loss, and right ones 10 points away."""
    null, *away = readings()
    names = list(RULES)
    lines = [
        f"| Conditions | {' | '.join(f'{rule}, wrong' for rule in names)} | "
        f"{' | '.join(f'{rule}, right' for rule in names)} |",
        "|---|" + "---:|" * 2 * len(names),
    ]
    for kind in (*KINDS, "all"):
        some = [
            x for track, all_of in played.items() if kind in (track.kind, "all") for x in all_of
        ]
        shown: list[str] = []
        for rule in names:
            c = add(tallies[rule][null.name] for tallies in some)
            shown.append(f"{c.passed / c.orders:.1%} / {c.blocked / c.orders:.1%}")
        for rule in names:
            each = [(one.right, tallies[rule][one.name]) for tallies in some for one in away]
            c = add(c for _, c in each)
            right = sum(c.passed if verdict == PASS else c.blocked for verdict, c in each)
            shown.append(f"{right / c.orders:.1%} ({c.rounds / c.orders:.1f})")
        lines.append(f"| {kind} | {' | '.join(shown)} |")
    return lines


# ---- the four files ----------------------------------------------------------------------------


def of_rule(played: Mapping[Track, Sequence[Tallies]], rule: str) -> list[list[Tally]]:
    return [[tallies[rule] for tallies in some] for some in played.values()]


def with_commands(rules: Mapping[str, Rule]) -> dict[str, dict[str, list[End]]]:
    """By rule, and then by run."""
    played = {c.name: play_command(c, rules, CAMPAIGNS) for c in COMMANDS}
    return {rule: {name: ends[rule] for name, ends in played.items()} for rule in rules}


def means(some: Sequence[Found]) -> str:
    """Wrong PASS and wrong BLOCK, right verdicts and rounds, as three cells of a table."""
    passed, blocked, _, _, right, rounds = (
        fmean(float(one.value) for one in values) for values in zip(*some, strict=True)
    )
    return f"{passed:.1%} / {blocked:.1%} | {right:.0%} | {rounds:.1f}"


def marks(jobs: int) -> list[str]:
    """What the planned tracks should give, and how often this and other rules pass."""
    rules = RULES | BROKEN
    played = play_tracks(tracks(case_names()), rules, jobs)
    commands = with_commands(rules)
    made = {
        name: tests(of_rule(played, name), of_rule(played, STANDARD), commands[name])
        for name in rules
    }
    lines = kinds_table(played)
    lines += ["", "| Mark | What is counted | Limit | Forecast |", "|---|---|---|---:|"]
    lines += [
        f"| {' | '.join(row)} | {between(numbers)} |"
        for row, numbers in zip(COUNTED, zip(*made[NEW].found, strict=True), strict=True)
    ]
    lines += [
        "",
        "| Rule | Wrong PASS / BLOCK | Right verdicts | Rounds | Mark 1: yes / open / no | "
        "Whole test: yes / open / no |",
        "|---|" + "---:|" * 5,
    ]
    for name, one in made.items():
        lines.append(f"| {name} | {means(one.found)} | {three(one.safe)} | {three(one.all)} |")
    return lines


def spread(some: Sequence[Sequence[Number]]) -> float:
    """One standard deviation of a share from test to test. `some` has the share of each recording
    of each track."""
    each = [variance([float(one.value) for one in track]) for track in some]
    return math.sqrt(sum(each)) / len(some)


def designs(jobs: int) -> list[str]:
    """How sure the shares are with 10, 15 and 20 tracks."""
    late = {name: rule for name, rule in BROKEN.items() if name.startswith("verdict")}
    judged = [NEW, *late]  # the other broken rules never pass, already with 10 tracks
    rules = {NEW: random_order, STANDARD: standard, **late}
    commands = with_commands(rules)
    played = play_tracks(tracks(case_names(), 20), rules, jobs)
    lines = [
        "| Tracks | Expected cost | Wrong PASS | Wrong BLOCK | Right verdicts | "
        + " | ".join(f"Yes: {name.lower()}" for name in judged)
        + " |",
        "|---:|" + "---:|" * (4 + len(judged)),
    ]
    for size in (TRACKS, 15, 20):
        some = dict(list(played.items())[:size])
        control = of_rule(some, STANDARD)
        alone = [[found([one], [one]) for one in track] for track in of_rule(some, NEW)]
        errors = (
            spread([[one.wrong_pass for one in track] for track in alone]),
            spread([[one.wrong_block for one in track] for track in alone]),
            spread([[one.right for one in track] for track in alone]),
        )
        yes = [tests(of_rule(some, name), control, commands[name]).all[YES] for name in judged]
        cost = sum(map(track_cost, some)) + commands_cost()[0]
        lines.append(
            f"| {size} | ${cost:.2f} | {' | '.join(f'± {100 * x:.2f} points' for x in errors)} | "
            f"{' | '.join(f'{100 * x / EXPERIMENTS:.1f}%' for x in yes)} |"
        )
    return lines


def recorded_change(command: Command) -> float:
    """How many points more the new version passed in the recorded launches."""
    kinds = {*command_easy(command)[1:]}
    old, new = (
        fmean(
            launch[case]
            for easy in kinds
            for launch in recorded()[version, easy]
            for case in command_cases(command)
        )
        for version in (command.old, command.new)
    )
    return 100 * (command.cases * (new - old) - command.planted) / (command.cases + command.planted)


def commands(_: int) -> list[str]:
    """The runs of the real command, and what everything costs."""
    lines = [
        "| Run | Recorded difference | Right verdict | Wrong verdict | Rounds |",
        "|---|---:|---:|---:|---:|",
    ]
    for command in COMMANDS:
        ends = play_command(command, {NEW: random_order}, 4 * CAMPAIGNS)[NEW]
        right = fmean(verdict == command.right for verdict, _ in ends)
        wrong = fmean(verdict not in (command.right, NONE) for verdict, _ in ends)
        rounds = fmean(at for _, at in ends)
        lines.append(
            f"| {command.name} | {recorded_change(command):+.1f} points | {right:.2%} | "
            f"{wrong:.2%} | {rounds:.1f} |"
        )
    lines += [
        "",
        "| Texts of the tools | Launch | New input | Kept input | Output | 1,000 calls | "
        "If the service does not keep the texts |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for (version, kind), (new, kept, output) in TOKENS.items():
        cost = call_cost(version, kind)
        dear = cost + kept * (PRICES[1] - PRICES[2])
        lines.append(
            f"| `{version}` | {kind} | {new} | {kept:,} | {output} | ${1000 * cost:.2f} | "
            f"${1000 * dear:.2f}, {dear / cost:.1f} times as much |"
        )
    planned = tracks(case_names())
    calls = [sum(command_calls(c, x) for c in COMMANDS) for x in (0, ROUNDS)]
    calls[0] = sum(command_calls(c, c.rounds) for c in COMMANDS)
    of_tracks = sum(len(track.cases) * len(track.easy) for track in planned)
    spent, (expected, longest) = sum(map(track_cost, planned)), commands_cost()
    lines += [
        "",
        "| | Calls | Expected cost | If every run takes all 40 rounds |",
        "|---|---:|---:|---:|",
        f"| Part 1, four runs of the command | {calls[0]:,.0f}, at most {calls[1]:,.0f} | "
        f"${expected:.2f} | ${longest:.2f} |",
        f"| Part 2, {TRACKS} tracks | {of_tracks:,} | ${spent:.2f} | ${spent:.2f} |",
        f"| Both | {calls[0] + of_tracks:,.0f}, at most {calls[1] + of_tracks:,.0f} | "
        f"${spent + expected:.2f} | ${spent + longest:.2f} |",
    ]
    return lines


def changed(jobs: int) -> list[str]:
    """What happens if the model answers differently now. Marks 1 to 3 only."""
    planned = tracks(case_names())
    lines = [
        "| Hard launches pass | Easy ones pass | Wrong PASS / BLOCK | Right verdicts | Rounds | "
        "Standard rule wrong | Marks 1 to 3: yes / open / no |",
        "|---|" + "---:|" * 6,
    ]
    for change in CHANGES:
        played = play_tracks(planned, {NEW: random_order, STANDARD: standard}, jobs, change)
        made = tests(of_rule(played, NEW), of_rule(played, STANDARD), {})
        hard, easy = (
            fmean(
                launch[c] for t in planned for launch in recorded()[VERSION, kind] for c in t.cases
            )
            for kind in (False, True)
        )
        hard += (1 - hard) * change.won - hard * change.lost
        control = fmean(float(x.control.value) for x in made.found)
        lines.append(
            f"| {change.name} ({hard:.0%}) | {easy:.0%} | {means(made.found)} | {control:.0%} | "
            f"{three(made.all)} |"
        )
    return lines


FILES: dict[str, Callable[[int], list[str]]] = {
    "marks": marks,
    "designs": designs,
    "commands": commands,
    "changed": changed,
}


def written(name: str) -> Path:
    return HERE / f"forecast-{name}.md"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.random_order.live.forecast")
    parser.add_argument("command", choices=list(FILES))
    parser.add_argument("--jobs", type=int, default=3)
    options = parser.parse_args(argv)
    name = options.command
    head = f"<!-- Made by `python -m bench.random_order.live.forecast {name}`. -->"
    text = "\n".join([head, "", *FILES[name](options.jobs), ""])
    written(name).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
