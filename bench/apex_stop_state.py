"""Integer policies and the exact scalar state of the Apex finalists. Research only.

Every finalist keeps the previous policy's stakes, forecaster, shifts, capitals and
threshold. A finalist differs only in when a campaign is retired as inconclusive, and a
retirement freezes both wealths, so the directional bounds of the previous policy carry
over unchanged.

slack_stop     The previous policy itself.
shift(e,l)     The previous policy with every finite cut raised by e at looks 2, 3, 4, 5
               and by l at looks 7, 9, 12, 16. A cut of -1 or 320 marks a group that the
               previous policy always or never retires and is left alone. A raised cut is
               kept inside -1..320. Raising a cut retires less.
plus(e,l)      The archived slack_plus prototype with the same two shifts applied to its
               cuts: integer corrections to 11 of the 39 effect blocks and ten futility
               looks. A futility look after t completed rounds retires the campaign when
               the smaller of the two distances exceeds F[t][class], with class equal to
               2 * [mode > 0] + [BLOCK distance < PASS distance]. The value 321 disables
               an entry. No fitted integer is changed here.

The state decides everything for round t + 1 inside advance, which runs after round t is
complete and reads completed rounds only.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from arci import bellman, sparse
from arci.hashing import hash_record
from bench.edge_stop_features import PARAMETERS
from bench.night_stop_model import tuple_distance
from bench.slack_stop_model import HORIZON, LOOKS, WIDTH
from bench.slack_stop_state import Policy as Slack
from bench.slack_stop_state import State as SlackState
from bench.slack_stop_state import build as slack_build

VERSION = "apex-stop/1"
PREVIOUS = "slack_stop"
KINDS = ("shift", "plus")
EARLY = (2, 3, 4, 5)
LATE = (7, 9, 12, 16)
LOWEST, HIGHEST = -12, 16
FUTILITY = (6, 8, 10, 11, 13, 14, 15, 17, 18, 19)
CLASSES = 4
OFF = WIDTH
# The effect blocks the prototype corrected, in its own order.
FIELDS = (2, 5, 6, 13, 22, 16, 21, 14, 25, 10, 4)
BLOCK = 100
UNIT = 16
LIMIT = 600
BOUND = 14
_NAME = re.compile(r"(shift|plus)\((-?[0-9]{1,2}),(-?[0-9]{1,2})\)")

Table = tuple[tuple[int, ...], ...]


class Tables(NamedTuple):
    """The prototype's fitted integers for one design."""

    delta: Table
    futility: Table


class Policy(NamedTuple):
    tasks: int
    points: int
    name: str
    kind: str
    early: int
    late: int
    base: Slack
    futility: Table
    digest: str


def label(kind: str, early: int, late: int) -> str:
    if kind == PREVIOUS:
        if (early, late) != (0, 0):
            raise ValueError("the previous policy takes no shift")
        return PREVIOUS
    name = f"{kind}({early},{late})"
    if parse(name) != (kind, early, late):
        raise ValueError("invalid candidate")
    return name


def parse(name: str) -> tuple[str, int, int]:
    """Kind and the two shifts of a canonical candidate name."""
    if name == PREVIOUS:
        return PREVIOUS, 0, 0
    found = _NAME.fullmatch(name) if type(name) is str else None
    if found is None:
        raise ValueError("unknown candidate name")
    kind, early, late = found[1], int(found[2]), int(found[3])
    if (
        not LOWEST <= early <= HIGHEST
        or not LOWEST <= late <= HIGHEST
        or name != f"{kind}({early},{late})"
        or (kind == "shift" and early == late == 0)
    ):
        raise ValueError("unknown candidate name")
    return kind, early, late


def raised(cuts: Table, early: int, late: int) -> Table:
    """Raise every finite cut by one integer per group of looks."""
    if (*EARLY, *LATE) != LOOKS or len(cuts) != len(LOOKS):
        raise ValueError("unexpected looks")
    rows: list[tuple[int, ...]] = []
    for t, row in zip(LOOKS, cuts, strict=True):
        step = early if t in EARLY else late
        rows.append(
            tuple(c if c in (-1, WIDTH - 1) else min(WIDTH - 1, max(-1, c + step)) for c in row)
        )
    return tuple(rows)


def corrected(effects: tuple[int, ...], delta: Table) -> tuple[int, ...]:
    """Add the prototype's corrections, in distance units, to its 11 effect blocks."""
    if len(effects) != PARAMETERS or len(delta) != len(FIELDS):
        raise ValueError("invalid correction")
    out = list(effects)
    for k, row in zip(FIELDS, delta, strict=True):
        if len(row) != BLOCK or any(type(z) is not int or abs(z) > BOUND for z in row):
            raise ValueError("invalid correction")
        for j, z in enumerate(row):
            out[BLOCK * k + j] = min(LIMIT, max(-LIMIT, out[BLOCK * k + j] + UNIT * z))
    return tuple(out)


def build(previous: Slack, name: str, tables: Tables | None = None) -> Policy:
    """One candidate from the previous policy and, for plus, the prototype's integers."""
    kind, early, late = parse(name)
    n, m = previous.tasks, previous.points
    futility: Table = ()
    delta: Table = ()
    if kind == PREVIOUS:
        base = previous
    else:
        effects = previous.effects
        if kind == "plus":
            if tables is None:
                raise ValueError("plus requires the prototype's integers")
            delta, futility = tables
            if len(futility) != len(FUTILITY) or any(
                len(row) != CLASSES or any(type(z) is not int or not 0 <= z <= OFF for z in row)
                for row in futility
            ):
                raise ValueError("invalid futility thresholds")
            effects = corrected(effects, delta)
        base = slack_build(n, m, previous.config, raised(previous.cuts, early, late), effects)
    digest = hash_record(
        dict(
            version=VERSION,
            name=name,
            design=(n, m),
            kind=kind,
            shifts=(early, late),
            shifted_looks=(EARLY, LATE),
            previous=previous.digest,
            base=base.digest,
            initial=sparse.INITIAL[n],
            threshold=bellman.TARGET,
            cut=base.cuts,
            effects=base.effects,
            fields=FIELDS if kind == "plus" else (),
            delta=delta,
            futility_looks=FUTILITY if kind == "plus" else (),
            futility=futility,
            off=OFF,
        )
    )
    return Policy(n, m, name, kind, early, late, base, futility, digest)


def futility_class(mode: int, passing: int, blocking: int) -> int:
    return 2 * int(mode > 0) + int(blocking < passing)


class State(SlackState):
    """The previous exact campaign with shifted cuts, corrections and futility looks.

    unit_capital starts both wealths at one. It is the labelled sensitivity and is
    meaningful only at 200 tasks. At 100 tasks the capitals already equal one.
    """

    def __init__(self, p: Policy, *, unit_capital: bool = False) -> None:
        self.candidate = p
        self.unit_capital = unit_capital
        self.reason = ""
        super().__init__(p.base)
        self.policy = self.policy._replace(digest=p.digest)

    def advance(self) -> None:
        if self.unit_capital and self.round == 0:
            self._capital = [(1, 1), (1, 1)]
        super().advance()
        t = self.round
        if self.held:
            self.reason = "horizon" if t >= HORIZON else "look"
            return
        table = self.candidate.futility
        if not table or t not in FUTILITY:
            return
        passing, blocking = tuple_distance(self.wealth_ratios())
        row = table[FUTILITY.index(t)]
        if min(passing, blocking) > row[futility_class(self.observation.mode, passing, blocking)]:
            self.held = True
            self.actions = (0, 0)
            self.reason = "futility"
