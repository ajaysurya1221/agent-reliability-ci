"""The campaigns of this study: recorded launches, made-up cases, and outages.

A campaign has 40 rounds. Each round has one launch of the old and one of the new version, and we
know which of them ran first. This file only draws. `replay.py` plays the rules on what it draws.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache, partial
from random import Random
from typing import Literal

from bench.case_history import replay as older
from bench.case_history.miro import report as miro
from bench.decafclaw_history.report import Run, exact_loss

ROUNDS = older.ROUNDS
POINT = older.POINT
PASS, BLOCK = "PASS", "BLOCK"

Rounds = list[tuple[str, str]]  # the old and the new launch, one letter for each case
Campaign = tuple[Rounds, list[bool]]  # and for each round, whether the old version ran first
Draw = Callable[[Random, Random], Campaign]  # the first one draws the launches, the other the order


@dataclass(frozen=True)
class Cell:
    """Campaigns that have the same truth and the same margin."""

    name: str
    cases: int
    margin: Fraction
    draw: Draw
    line: str  # the line of the table that it counts for
    group: str  # the cells of a group are averaged first, and then the groups
    right: str = ""  # the right verdict, or nothing if both are wrong
    older: bool = False  # the same launches as in bench/case_history


def coins(order: Random) -> list[bool]:
    """A fair coin for each round, as in ARCI."""
    return [order.random() < 0.5 for _ in range(ROUNDS)]


# ---- recorded launches -------------------------------------------------------------------------


def with_coins(launches: Callable[[Random], Rounds], chance: Random, order: Random) -> Campaign:
    return launches(chance), coins(order)


def real_rounds(
    old: Sequence[str], new: Sequence[str], first: Sequence[bool], chance: Random, _: Random
) -> Campaign:
    """Recorded rounds, drawn as `same_rounds` of the older report does. Each keeps its order."""
    drawn = chance.choices(range(len(old)), k=ROUNDS)
    return [(old[at], new[at]) for at in drawn], [first[at] for at in drawn]


def begun() -> dict[str, list[float]]:
    """When each launch of the main run of miro-mcp-server began, by version and round."""
    with (miro.HERE / "times.csv").open(encoding="utf-8", newline="") as lines:
        rows = sorted(csv.DictReader(lines), key=lambda row: int(row["round"]))
    found: dict[str, list[float]] = {}
    for row in rows:
        found.setdefault(row["version"], []).append(float(row["begun"]))
    return found


def miro_cells() -> list[Cell]:
    """The settings of bench/case_history/miro/report.py that draw whole rounds."""
    data, times = miro.read(miro.HERE / "launches.csv"), begun()
    planned: list[older.Cell] = []

    def keep(cells: Sequence[older.Cell]) -> list[older.Ends]:
        planned.extend(cells)
        return [{} for _ in cells]

    settings = [setting for setting, _ in miro.campaigns(data, keep)]
    found: list[Cell] = []
    for setting, cell in zip(settings, planned, strict=True):
        if setting.way == "rounds":
            old, new = setting.pair[::-1] if " swapped," in cell.name else setting.pair
            run = Run(data[old], data[new])
            first = [a < b for a, b in zip(times[old], times[new], strict=True)]
            draw = partial(real_rounds, run.rounds(run.old), run.rounds(run.new), first)
            line, pair = str(setting.distance), " and ".join(setting.pair)
            found.append(
                Cell(cell.name, cell.cases, cell.margin, draw, line, pair, setting.right, True)
            )
    return found


def decafclaw_cells() -> list[Cell]:
    """The rows of tables 1 and 2 of bench/case_history/replay.py, with the same launches."""
    found: list[Cell] = []
    for name, run in older.comparisons().items():
        loss = exact_loss(run)
        wanted = [
            (f"{name}, {distance} points, {right}", run, loss + sign * distance * POINT, right)
            for distance in older.DISTANCES
            for right, sign in ((PASS, 1), (BLOCK, -1))
        ]
        wanted += [
            (f"{name}, nothing changed", Run(run.old, run.old), older.MARGIN, PASS),
            (f"{name}, own loss", run, loss, ""),
        ]
        for cell, sides, margin, right in wanted:
            if older.allowed(margin):
                old, new = sides.rounds(sides.old), sides.rounds(sides.new)
                draw = partial(with_coins, partial(older.whole_launches, old, new, None))
                what = cell.removeprefix(f"{name}, ")
                line = {"nothing changed": "same", "own loss": "0"}.get(what, what.split()[0])
                found.append(Cell(cell, len(run.cases), margin, draw, line, cell, right, True))
    return found


# ---- made-up cases -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Suite:
    """Open cases can go either way, and `open` has their chances. The others never change."""

    cases: int
    margin: Fraction
    open: tuple[float, ...]
    always_wrong: int = 0


SUITES = {
    "A": Suite(48, Fraction(1, 20), (0.7,) * 20),
    "B": Suite(106, Fraction(3, 100), tuple(j / 37 for j in range(1, 37)), always_wrong=8),
    "C": Suite(100, Fraction(3, 100), (0.8,) * 14),
    "D": Suite(106, Fraction(1, 50), (0.5,) * 30),
    "E": Suite(12, Fraction(1, 20), (0.5,) * 4),
    "F": Suite(48, Fraction(1, 24), (0.7,) * 20),
}


@dataclass(frozen=True)
class Truth:
    """What the cases of a suite do. Each pair has the old version first."""

    suite: Suite
    open: tuple[tuple[float, float], ...]  # in log odds, and good and bad moments move them
    fixed: tuple[tuple[float, float], ...] = ()  # chances that no moment moves

    def loss(self, moment: float = 0.0) -> float:
        """The mean loss over both orders, if both launches have this moment."""
        moved = sum(chance(old + moment) - chance(new + moment) for old, new in self.open)
        return (moved + sum(old - new for old, new in self.fixed)) / self.suite.cases


def chance(log_odds: float) -> float:
    return 1 / (1 + math.exp(-log_odds))


def log_odds(p: float) -> float:
    return math.log(p / (1 - p))


def nothing_changed(name: str) -> Truth:
    """PASS is right."""
    return Truth(SUITES[name], tuple((log_odds(p), log_odds(p)) for p in SUITES[name].open))


def real_loss(name: str) -> Truth:
    """The new version loses twice the margin, so BLOCK is right."""
    suite, same = SUITES[name], nothing_changed(name)
    if name == "C":  # six cases that always passed are always lost now
        return Truth(suite, same.open, ((1.0, 0.0),) * 6)
    if name == "F":
        return Truth(suite, ((log_odds(0.8), log_odds(0.6)),) * len(suite.open))

    def apart(by: float) -> Truth:
        return Truth(suite, tuple((old + by, new - by) for old, new in same.open))

    low, high = 0.0, 5.0
    for _ in range(60):
        by = (low + high) / 2
        low, high = (by, high) if apart(by).loss() < 2 * float(suite.margin) else (low, by)
    return apart(low)


def at_the_margin(name: str, part: Fraction = Fraction(1)) -> Truth:
    """The loss is the margin in every round, whatever the moments are. Both verdicts are wrong.

    The open cases are the same with both versions. A few other cases have the whole loss, each of
    them at most one half, and no moment moves them. If only a part of the rounds counts, the loss
    is larger, so that its mean over all rounds is the margin.
    """
    suite = SUITES[name]
    lost = suite.margin * suite.cases / part
    some = math.ceil(2 * lost)
    half = float(lost / some / 2)
    return Truth(suite, nothing_changed(name).open, ((0.5 + half, 0.5 - half),) * some)


Kind = Literal["still", "second", "lasting", "fresh"]


@dataclass(frozen=True)
class Ground:
    """How launches get better or worse as a whole, by `size` in log odds."""

    kind: Kind
    size: float = 0.0


STILL = "nothing moves"
SECOND = "the second launch of each round is harder"
LASTING = "good and bad stretches that last"
FRESH = "a new moment for each launch"
MOVES: dict[str, Kind] = {SECOND: "second", LASTING: "lasting", FRESH: "fresh"}
MILD, STRONG = 0.6, 2.0
TURNS = 0.1  # how often a stretch ends after a launch


def moments(ground: Ground, chance: Random) -> list[tuple[float, float]]:
    """The moment of the first and of the second launch of each round."""
    size = ground.size
    if ground.kind == "still":
        return [(0.0, 0.0)] * ROUNDS
    if ground.kind == "second":
        return [(0.0, -size)] * ROUNDS
    now, each = chance.choice((-size, size)), list[float]()
    for _ in range(2 * ROUNDS):
        each.append(now)
        if ground.kind == "fresh":
            now = chance.choice((-size, size))
        elif chance.random() < TURNS:
            now = -now
    return list(zip(each[::2], each[1::2], strict=True))


@lru_cache(maxsize=1024)
def chances(truth: Truth, side: int, moment: float) -> tuple[float, ...]:
    moved = tuple(chance(pair[side] + moment) for pair in truth.open)
    return moved + tuple(pair[side] for pair in truth.fixed)


def made_up(truth: Truth, ground: Ground, chance: Random, order: Random) -> Campaign:
    suite = truth.suite
    rest = "f" * suite.always_wrong
    rest = rest.rjust(suite.cases - len(truth.open) - len(truth.fixed), "P")

    def launch(side: int, moment: float) -> str:
        draws = ("P" if chance.random() < p else "f" for p in chances(truth, side, moment))
        return "".join(draws) + rest

    first = coins(order)
    rounds: Rounds = []
    for old_first, (one, two) in zip(first, moments(ground, chance), strict=True):
        before, after = (one, two) if old_first else (two, one)
        rounds.append((launch(0, before), launch(1, after)))
    return rounds, first


def made_up_cell(
    what: str, name: str, truth: Truth, ground: str, moved: Ground, right: str
) -> Cell:
    suite = SUITES[name]
    cell = f"{what}; {name}; {ground}; {moved.size}"
    return Cell(
        cell, suite.cases, suite.margin, partial(made_up, truth, moved), ground, name, right
    )


def grounds(size: float) -> dict[str, Ground]:
    return {STILL: Ground("still")} | {name: Ground(kind, size) for name, kind in MOVES.items()}


def made_up_cells() -> list[Cell]:
    """Losses of zero and of twice the margin."""
    return [
        made_up_cell(right, name, truth(name), ground, moved, right)
        for ground, moved in grounds(MILD).items()
        for name in SUITES
        for truth, right in ((nothing_changed, PASS), (real_loss, BLOCK))
    ]


def margin_cells() -> list[Cell]:
    return [
        made_up_cell("margin", name, at_the_margin(name), ground, moved, "")
        for size in (MILD, STRONG)
        for ground, moved in grounds(size).items()
        for name in SUITES
        if size == MILD or ground != STILL
    ]


# ---- outages -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Outage:
    """Some rounds in a row, in which right answers turn into fails."""

    rounds: int
    lost: float = 1.0  # the chance of a right answer to turn into a fail
    both: bool = True  # both launches of a round, or one of them


OUTAGES = {
    "no outage": Outage(0),
    "5 rounds in a row, both launches fail": Outage(5),
    "10 rounds in a row, both launches fail": Outage(10),
    "20 rounds in a row, both launches fail": Outage(20),
    "10 rounds in a row, both launches lose three quarters of their right answers": Outage(
        10, lost=0.75
    ),
    "10 rounds in a row, only one launch of each round fails": Outage(10, both=False),
}

DOWN = Fraction(15, 100)  # how often a round has an outage, if they come now and then


def with_outage(draw: Draw, outage: Outage, chance: Random, order: Random) -> Campaign:
    """The outage begins in a random round, and it is over before the campaign ends."""
    rounds, first = draw(chance, order)

    def hit(launch: str) -> str:
        return "".join("f" if x == "P" and chance.random() < outage.lost else x for x in launch)

    begins = chance.randrange(ROUNDS - outage.rounds + 1)
    for at in range(begins, begins + outage.rounds):
        old, new = rounds[at]
        only = None if outage.both else chance.randrange(2)
        rounds[at] = old if only == 1 else hit(old), new if only == 0 else hit(new)
    return rounds, first


def now_and_then(draw: Draw, often: float, chance: Random, order: Random) -> Campaign:
    """Each round has the same chance that all cases fail with both versions."""
    rounds, first = draw(chance, order)
    down = "f" * len(rounds[0][0])
    return [(down, down) if chance.random() < often else pair for pair in rounds], first


def outage_cells() -> list[Cell]:
    """The new version loses twice the margin, and nothing moves."""
    found: list[Cell] = []
    for what, outage in OUTAGES.items():
        for name, suite in SUITES.items():
            draw = partial(with_outage, partial(made_up, real_loss(name), Ground("still")), outage)
            cell = f"outage; {name}; {what}"
            found.append(Cell(cell, suite.cases, suite.margin, draw, what, name, BLOCK))
    return found


def outage_margin_cells() -> list[Cell]:
    """The mean loss is the margin, with the outages counted in."""
    found: list[Cell] = []
    for name, suite in SUITES.items():
        truth = at_the_margin(name, 1 - DOWN)
        draw = partial(now_and_then, partial(made_up, truth, Ground("still")), float(DOWN))
        cell = f"outage now and then; {name}; {float(DOWN)}"
        found.append(Cell(cell, suite.cases, suite.margin, draw, "", name))
    return found
