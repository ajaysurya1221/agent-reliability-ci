"""What PLAN.md fixes before the first call: cases, conditions, readings, marks and what follows.

Nothing here depends on an answer of the live test. record.py makes the calls that this file asks
for, report.py judges them with the marks of this file, and forecast.py plays the same design on
launches that were recorded before. `fixed` is the part of plan.json that holds all of it.
"""

from __future__ import annotations

import ast
import csv
import json
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random
from typing import Any, NamedTuple

import arci
from bench.case_history.miro import record as miro

PASS, BLOCK, NONE = "PASS", "BLOCK", "INCONCLUSIVE"

HERE = Path(__file__).parent
RECORDED = HERE.parents[1] / "case_history" / "miro" / "launches.csv"
ROUNDS = 40
VERSION = "fc3baa8"  # its texts play the old and the new version of every track
CASES = 15  # real cases for each launch of a track
TRACKS = 10
ORDERS = 2000  # new orders for each track, drawn after the recording
AWAY = Fraction(1, 10)  # how far the margin is from the loss if one of the verdicts is right

# Every random number of the test that ARCI does not draw itself comes from one of these texts.
SEEDS = {
    "conditions": "random order, live test 1, {}",  # the name of the track or of the run
    "new orders": "random order, live test 1, new orders of {}",  # the name of the track
    "draws": "random order, live test 1, draw {}",  # a number, to check ARCI's draw
}


# ---- the calls ---------------------------------------------------------------------------------

ADDRESS = "https://api.anthropic.com"


def _request(choice: str) -> dict[str, Any]:
    return {
        "model": miro.MODEL,
        "max_tokens": miro.LONGEST,
        "system": [{"type": "text", "text": miro.SYSTEM}],
        "tool_choice": {"type": choice},
    }


# Everything in a call apart from the texts of the tools and the question. In an easy launch, every
# call says that the model must pick a tool, and then it does not think first. In a hard one, it may
# think, and it may answer without a tool, as it does with its default settings.
REQUESTS: dict[str, dict[str, Any]] = {"easy": _request("any"), "hard": _request("auto")}


# ---- the cases and the conditions --------------------------------------------------------------


def case_names() -> list[str]:
    """The 106 cases of the launches that were recorded before."""
    with RECORDED.open(encoding="utf-8", newline="") as lines:
        return [row["case"] for row in csv.DictReader(lines)]


def mixed(names: Iterable[str]) -> list[str]:
    """The order of the cases. It depends only on their names."""
    return sorted(names, key=lambda name: sha256(name.encode()).hexdigest())


def groups(names: Iterable[str], size: int) -> list[list[str]]:
    """Groups of this size, each sorted as in a rule file. The few cases left over are not used."""
    order = mixed(names)
    return [sorted(order[at : at + size]) for at in range(0, len(order) - size + 1, size)]


KINDS = {
    "same": "all launches are hard",
    "second": "the second launch of every round is the hard one",
    "turns": "as before, but from round 21 on the first launch is the hard one",
    "stretches": "each launch is like the one before it, with a chance of 9 in 10",
    "by chance": "a coin for each launch",
}


def easy_launches(kind: str, chance: Random) -> list[bool]:
    """For each launch of a track, in the order in which they run: is it an easy one?"""
    if kind == "same":
        return [False] * (2 * ROUNDS)
    if kind == "second":
        return [True, False] * ROUNDS
    if kind == "turns":
        return [True, False] * (ROUNDS // 2) + [False, True] * (ROUNDS // 2)
    stays = {"stretches": 0.9, "by chance": 0.5}[kind]
    now, drawn = chance.random() < 0.5, list[bool]()
    for _ in range(2 * ROUNDS):
        drawn.append(now)
        now = now if chance.random() < stays else not now
    return drawn


@dataclass(frozen=True)
class Track:
    """A campaign of 40 rounds in which both versions have the same texts and the same calls."""

    name: str
    kind: str
    cases: tuple[str, ...]
    easy: tuple[bool, ...]  # drawn from the name alone, before the order of the versions


def tracks(names: Iterable[str], count: int = TRACKS, size: int = CASES) -> list[Track]:
    """The kinds and the groups each go round. With 7 groups and 5 kinds, no pair comes twice in 35
    tracks."""
    pools, kinds = groups(names, size), list(KINDS)
    made: list[Track] = []
    for number in range(count):
        name, kind = f"T{number + 1:02}", kinds[number % len(kinds)]
        easy = easy_launches(kind, Random(SEEDS["conditions"].format(name)))
        made.append(Track(name, kind, tuple(pools[number % len(pools)]), tuple(easy)))
    return made


# ---- the readings ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Reading:
    """One way to read the launches of a track. A planted case passes with the old version and fails
    with the new one, always and without a call. So the loss is known exactly."""

    name: str
    planted: int
    margin: Fraction
    right: str  # the right verdict, or nothing if both are wrong


def readings(size: int = CASES) -> tuple[Reading, Reading, Reading]:
    """Both versions make the same calls, so the loss of the real cases is exactly 0 on average over
    both orders, whatever the conditions do. The loss of all cases is that of the planted ones."""
    few = max(1, size // 20)
    loss = Fraction(few, size + few)
    many = next(k for k in range(1, size) if Fraction(k, size + k) - AWAY >= Fraction(1, 20))
    return (
        Reading("margin at the loss", few, loss, ""),
        Reading("PASS is right", few, loss + AWAY, PASS),
        Reading("BLOCK is right", many, Fraction(many, size + many) - AWAY, BLOCK),
    )


def planted_name(number: int) -> str:
    return f"zz planted {number}"  # after all real cases, as rules sort their tasks


# ---- the marks ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Marks:
    """The limits of PLAN.md, for shares over all new orders of all tracks."""

    # With the margin at the loss: wrong PASS and wrong BLOCK, each. Then the wrong verdicts in the
    # other two readings. This many standard errors above one of these limits, the answer is a no.
    wrong: Fraction = Fraction(1, 40)
    wrong_away: Fraction = Fraction(1, 200)
    errors: int = 3
    # The standard rule has to be wrong at least this often, or the conditions were too mild.
    control: Fraction = Fraction(1, 10)
    # In the other two readings: the right verdicts at least, and the rounds on average at most.
    right: Fraction = Fraction(7, 10)
    rounds: int = 28
    # An easy launch passes this many more cases than a hard one, or the run is not valid.
    apart: Fraction = Fraction(15, 100)


MARKS = Marks()
YES, OPEN, NO, INVALID = "yes", "open", "no", "not valid"
FOLLOWS = {
    YES: 'The rule may lose the word "experimental". It stays an option that somebody has to '
    "choose, and the default does not change.",
    NO: "The rule is not released, or if it is released already, it is marked as not to be used, "
    "until the cause is found.",
    OPEN: "The rule is released as experimental, with a sentence that says what stayed open.",
    INVALID: "There is no answer. We publish the run and say why it is not valid.",
}


# For each number that decides one of the first three marks: the mark, what is counted, the limit.
COUNTED = (
    ("Safe", "wrong PASS, margin at the loss", f"at most {float(MARKS.wrong):.1%}"),
    ("Safe", "wrong BLOCK, margin at the loss", f"at most {float(MARKS.wrong):.1%}"),
    ("Safe", "wrong verdicts, other two readings", f"at most {float(MARKS.wrong_away):.1%}"),
    ("Safe", "control: the standard rule is wrong", f"at least {float(MARKS.control):.0%}"),
    ("Helpful", "right verdicts, other two readings", f"at least {float(MARKS.right):.0%}"),
    ("Launches", "rounds on average, other two readings", f"at most {MARKS.rounds}"),
)


class Count(NamedTuple):
    """What a rule said about the new orders of one track, in one reading."""

    orders: int
    passed: int
    blocked: int
    rounds: int  # of all campaigns together. One without the right verdict counts as 40 rounds.


Tally = Mapping[str, Count]  # by reading


class Number(NamedTuple):
    value: Fraction
    error: float = 0.0  # one standard error, from the draw of the new orders alone


def share(counts: Sequence[tuple[int, int]]) -> Number:
    """From how many and of how many, for each track."""
    every = sum(n for _, n in counts)
    return Number(
        Fraction(sum(k for k, _ in counts), every),
        math.sqrt(sum(k * (n - k) / n for k, n in counts)) / every,
    )


class Found(NamedTuple):
    """The numbers in the order of COUNTED."""

    wrong_pass: Number
    wrong_block: Number
    wrong_away: Number
    control: Number
    right: Number
    rounds: Number

    def answers(self) -> tuple[str, ...]:
        return (
            _below(self.wrong_pass, MARKS.wrong),
            _below(self.wrong_block, MARKS.wrong),
            _below(self.wrong_away, MARKS.wrong_away),
            YES if self.control.value >= MARKS.control else OPEN,
            YES if self.right.value >= MARKS.right else NO,
            YES if self.rounds.value <= MARKS.rounds else NO,
        )


def _below(found: Number, limit: Fraction) -> str:
    if found.value <= limit:
        return YES
    return NO if found.value > limit + MARKS.errors * found.error else OPEN


def found(rule: Sequence[Tally], standard: Sequence[Tally]) -> Found:
    """`rule` and `standard` have one entry for each track."""
    null, *away = readings()
    here = [tally[null.name] for tally in rule]
    control = [tally[null.name] for tally in standard]
    others = [(one.right, tally[one.name]) for tally in rule for one in away]
    return Found(
        share([(c.passed, c.orders) for c in here]),
        share([(c.blocked, c.orders) for c in here]),
        share([(c.blocked if right == PASS else c.passed, c.orders) for right, c in others]),
        share([(c.passed + c.blocked, c.orders) for c in control]),
        share([(c.passed if right == PASS else c.blocked, c.orders) for right, c in others]),
        Number(Fraction(sum(c.rounds for _, c in others), sum(c.orders for _, c in others))),
    )


def whole(answers: Iterable[str]) -> str:
    """One answer for several: one no is a no, and only yes everywhere is a yes."""
    said = set(answers)
    return NO if NO in said else YES if said == {YES} else OPEN


# ---- the real command --------------------------------------------------------------------------

# Dollars for a token: new input, input that is kept for later calls, kept input, output.
PRICES = (0.10e-6, 0.125e-6, 0.01e-6, 0.50e-6)
# New input, kept input and output of a call, on average over the 106 cases of the older launches.
TOKENS = {
    (VERSION, "easy"): (302, 20_090, 30),
    (VERSION, "hard"): (182, 20_090, 265),
    ("7f5dc25", "hard"): (182, 16_633, 255),
    ("1aa8b05", "hard"): (182, 17_772, 242),
    ("d806f12", "hard"): (182, 8_716, 197),
    ("3d33e09", "hard"): (182, 17_757, 267),
}


def call_cost(version: str, kind: str) -> float:
    new, kept, output = TOKENS[version, kind]
    return new * PRICES[0] + kept * PRICES[2] + output * PRICES[3]


@dataclass(frozen=True)
class Command:
    """One run of `arci check-change --rule random-order`, from start to end."""

    name: str
    old: str
    new: str
    cases: int  # the first ones in the order of `mixed`
    planted: int
    kind: str
    margin: Fraction
    right: str
    rounds: float  # the forecast, only for the cost

    @property
    def calls(self) -> float:
        """Dollars for one call, on average. Either all launches are hard, or one half of them."""
        kinds = ("hard", "hard") if self.kind == "same" else ("easy", "hard")
        return sum(map(call_cost, (self.old, self.new), kinds)) / 2


# The first change is a real gain, and the second one undoes the change that is called A in
# bench/case_history/miro. `forecast commands` says how much each differs in those launches.
COMMANDS = (
    Command("better", "7f5dc25", "1aa8b05", 40, 0, "same", Fraction(1, 20), PASS, 7.6),
    Command("worse", "d806f12", "3d33e09", 40, 0, "same", Fraction(1, 20), BLOCK, 7.0),
    Command("no-change", VERSION, VERSION, 20, 0, "second", Fraction(1, 10), PASS, 20.2),
    Command("with-fails", VERSION, VERSION, 20, 5, "second", Fraction(1, 10), BLOCK, 16.5),
)


def command_cases(command: Command) -> list[str]:
    return sorted(mixed(case_names())[: command.cases])


def command_easy(command: Command) -> list[bool]:
    """The first launch only finds the cases, and it is a hard one."""
    drawn = easy_launches(command.kind, Random(SEEDS["conditions"].format(command.name)))
    return [False, *drawn]


# ---- money -------------------------------------------------------------------------------------


def track_cost(track: Track) -> float:
    return len(track.cases) * sum(call_cost(VERSION, ("hard", "easy")[x]) for x in track.easy)


def command_calls(command: Command, rounds: float) -> float:
    """ARCI makes one launch before the first round, to find the cases."""
    return command.cases * (1 + 2 * rounds)


def commands_cost() -> tuple[float, float]:
    """What the runs of the real command cost as forecast, and with all 40 rounds."""
    return (
        sum(c.calls * command_calls(c, c.rounds) for c in COMMANDS),
        sum(c.calls * command_calls(c, ROUNDS) for c in COMMANDS),
    )


# ---- what plan.json keeps of this --------------------------------------------------------------


# These two only make the calls and explain the test. Every other file of `used_files` has a say in
# the answer, so the run is not valid if one of them changed after the plan.
ONLY_NAMED = {"bench/random_order/live/PLAN.md", "bench/random_order/live/record.py"}


def used_files() -> dict[str, Path]:
    """PLAN.md and every module of the repository that report.py or `arci check-change` uses,
    directly or through others. So the real command, the older rules and forecast.py are in it."""
    homes = {"arci": Path(arci.__file__).parent, "bench": HERE.parents[1]}
    waiting, seen = ["bench.random_order.live.report", "arci.__main__"], set[str]()
    found = {"bench/random_order/live/PLAN.md": HERE / "PLAN.md"}
    while waiting:
        name = waiting.pop()
        package, *inside = name.split(".")
        if package not in homes or name in seen:
            continue
        seen.add(name)
        path = homes[package].joinpath(*inside)
        path = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
        # `from arci.schema import Verdict` also asks for arci.schema.Verdict, which is no file.
        if not path.exists():
            continue
        place = path.relative_to(homes[package].parent).as_posix()
        found[f"src/{place}" if package == "arci" else place] = path
        waiting.append(name.rpartition(".")[0])
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.Import):
                waiting += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                waiting += [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
    return found


def fixed() -> dict[str, object]:
    """Everything that decides, as plain JSON, and the sha256 of the plan and of all programs."""
    files = used_files()
    found = {
        "address": ADDRESS,
        "requests": REQUESTS,
        "seeds": SEEDS,
        "rounds": ROUNDS,
        "new orders": ORDERS,
        "kinds": KINDS,
        "tracks": [
            asdict(track) | {"easy": "".join("he"[easy] for easy in track.easy)}
            for track in tracks(case_names())
        ],
        "readings": [asdict(reading) for reading in readings()],
        "marks": asdict(MARKS),
        "follows": FOLLOWS,
        "commands": [
            asdict(c)
            | {"cases": command_cases(c), "easy": "".join("he"[x] for x in command_easy(c))}
            for c in COMMANDS
        ],
        "files": {name: sha256(files[name].read_bytes()).hexdigest() for name in sorted(files)},
    }
    return json.loads(json.dumps(found, default=str))
