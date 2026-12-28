"""How the rule of `arci check-change --rule case-history` does on recorded answers.

    python -m bench.case_history.replay [--runs 150] [--jobs 2]

It prints the tables of TABLES.md. The rule is played by the module that ARCI itself uses, on the
answers of the study of 21 changes (bench/decafclaw_history). Each campaign draws whole launches of
the old and of the new version at random, and the same launch can come again. So the true loss of a
row is known exactly. The draws depend only on the names of the rows, so the same command always
prints the same tables, with any number of jobs.
"""

from __future__ import annotations

import argparse
import math
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import partial
from random import Random
from statistics import fmean
from textwrap import fill
from zlib import crc32

from arci.change_case_history import CaseHistoryRule, CaseHistoryState, build_rule
from arci.schema import Verdict
from arci.suite_stats import SuiteRule, default_max_errored_pairs
from bench.decafclaw_history.report import (
    Run,
    decide,
    exact_loss,
    load,
    loss,
    providers,
    references,
    sides,
    standard_rule,
    verdicts,
)

SHORT, ROUNDS = 20, 40
DISTANCES = (2, 3, 4, 10)
POINT = Fraction(1, 100)
MARGIN = 5 * POINT
# Table 5: how the new version gets worse, and how much of a launch fails if it fails in part.
OUTAGE, LOST = Fraction(1, 10), Fraction(2, 5)
DRIFT = Fraction(1, 10)
PART = Fraction(1, 5)
NONE = Verdict.INCONCLUSIVE.value
# The results of one case as the rule takes them. No answer of the samples is missing.
PAIR = {("P", "P"): (1, 1), ("P", "f"): (1, 0), ("f", "P"): (0, 1), ("f", "f"): (0, 0)}

STANDARD_SHORT = "Standard, 20 rounds"
STANDARD = "Standard, 40 rounds"
HISTORY_SHORT = "Case history, 20 rounds"
HISTORY = "Case history, 40 rounds"
AT_ONCE = "Case history, 40 rounds, no waiting"
RULES = (STANDARD, HISTORY, AT_ONCE)
ALL_RULES = (STANDARD_SHORT, STANDARD, HISTORY_SHORT, HISTORY, AT_ONCE)

Rounds = list[tuple[str, str]]  # the old and the new launch, one letter for each case
End = tuple[str, int]  # the verdict and its round
Ends = dict[str, list[End]]  # the ends of all campaigns of a cell, by rule


@dataclass(frozen=True)
class Cell:
    """Campaigns that have the same truth and the same margin."""

    name: str
    cases: int
    margin: Fraction
    runs: int
    draw: Callable[[Random], Rounds]
    short: bool = False  # also with 20 rounds


Play = Callable[[Sequence[Cell]], list[Ends]]


# ---- the campaigns -----------------------------------------------------------------------------


def whole_launches(
    old: Sequence[str],
    new: Sequence[str],
    failed: str | None,
    chance: Random,
    part: Fraction | None = None,
) -> Rounds:
    """Recorded launches. If one version `failed`, one launch of it has only fails.

    With a `part`, only this part of its cases fails, picked at random.
    """
    rounds = [(chance.choice(old), chance.choice(new)) for _ in range(ROUNDS)]
    if failed:
        bad = chance.randrange(SHORT)
        before, after = rounds[bad]
        cases = range(len(before))
        hit = cases if part is None else chance.sample(cases, round(part * len(cases)))
        if failed == "old":
            before = with_fails(before, hit)
        else:
            after = with_fails(after, hit)
        rounds[bad] = before, after
    return rounds


def with_fails(launch: str, hit: Sequence[int]) -> str:
    return "".join("f" if case in hit else letter for case, letter in enumerate(launch))


def rare_outages(chance: Random) -> list[float]:
    """For each round, the chance that a right answer of the new version turns into a fail."""
    return [float(LOST) if chance.random() < OUTAGE else 0.0 for _ in range(ROUNDS)]


def slow_drift(_: Random) -> list[float]:
    """The same for a version that gets worse in even steps."""
    return [float(DRIFT * done / (ROUNDS - 1)) for done in range(ROUNDS)]


def made_worse(
    launches: Sequence[str], harm: Callable[[Random], list[float]], chance: Random
) -> Rounds:
    """The same recorded launches play both versions, and then the new one loses right answers."""
    rounds = whole_launches(launches, launches, None, chance)
    return [
        (old, "".join("f" if x == "P" and chance.random() < lost else x for x in new))
        for (old, new), lost in zip(rounds, harm(chance), strict=True)
    ]


@dataclass(frozen=True)
class Panel:
    """Made-up cases. The open ones pass about half of the time, the others always."""

    open: int
    cases: int

    def chances(self) -> tuple[float, float]:
        """The pass chance of an open case, old and new, so that the mean loss is the margin."""
        half = float(MARGIN) * self.cases / self.open / 2
        return 0.5 + half, 0.5 - half


@dataclass(frozen=True)
class Moments:
    """In a good or a bad moment, all open cases of a launch pass more or less often together.

    The numbers are the correlation between two open cases of one launch, and how often the next
    launch of the same version has the same kind of moment. With 1/2 every launch has a fresh one.
    """

    old: float
    new: float
    stays: float = 0.5


def made_up(panel: Panel, moments: Moments, chance: Random) -> Rounds:
    def launches(passes: float, together: float) -> list[str]:
        shift = math.sqrt(together * passes * (1 - passes))
        sign = chance.choice((-1, 1))
        found: list[str] = []
        for _ in range(ROUNDS):
            now = passes + sign * shift
            letters = ("P" if chance.random() < now else "f" for _ in range(panel.open))
            found.append("".join(letters) + "P" * (panel.cases - panel.open))
            if chance.random() >= moments.stays:
                sign = -sign
        return found

    old, new = panel.chances()
    return list(zip(launches(old, moments.old), launches(new, moments.new), strict=True))


def longer_standard_rule(cases: int, margin: Fraction) -> SuiteRule:
    errored = default_max_errored_pairs(cases, ROUNDS)
    return replace(standard_rule(cases, margin), max_rounds=ROUNDS, max_errored_pairs=errored)


def with_history(rule: CaseHistoryRule, rounds: Rounds) -> tuple[End, End]:
    """The end of a campaign, and the end that it would have if no side ever waited."""
    state = CaseHistoryState(rule)
    first: End | None = None
    for old, new in rounds[: rule.max_rounds]:
        look = state.advance([PAIR[pair] for pair in zip(old, new, strict=True)])
        if first is None and (look.block_crossed or look.pass_crossed):
            first = ("BLOCK" if look.block_crossed else "PASS"), look.round
        if look.verdict is not Verdict.INCONCLUSIVE:
            end = look.verdict.value, look.round
            return end, first or end
    end = NONE, rule.max_rounds
    return end, first or end


def play(cell: Cell) -> Ends:
    """All rules see the same launches."""
    chance = Random(crc32(cell.name.encode()))
    tasks = [f"case-{number}" for number in range(cell.cases)]
    standard = longer_standard_rule(cell.cases, cell.margin)
    long, short = (
        build_rule("replay", tasks, rounds, margin=str(cell.margin)) for rounds in (ROUNDS, SHORT)
    )
    ends: defaultdict[str, list[End]] = defaultdict(list)
    for _ in range(cell.runs):
        rounds = cell.draw(chance)
        end = decide(standard, rounds)
        ends[STANDARD].append(end)
        waited, at_once = with_history(long, rounds)
        ends[HISTORY].append(waited)
        ends[AT_ONCE].append(at_once)
        if cell.short:
            # The standard rule does not look at the number of planned rounds.
            ends[STANDARD_SHORT].append(end if end[1] <= SHORT else (NONE, SHORT))
            ends[HISTORY_SHORT].append(with_history(short, rounds)[0])
    return dict(ends)


# ---- numbers from campaigns --------------------------------------------------------------------


def said(ends: Sequence[End], verdict: str) -> list[int]:
    return [end[0] == verdict for end in ends]


def launches(ends: Sequence[End]) -> list[int]:
    """One launch finds the cases, and each round has one of each version."""
    return [1 + 2 * rounds for _, rounds in ends]


def noise(cells: Sequence[Sequence[int]]) -> float:
    """Two standard errors of the mean over the cells. The cells are fixed, the draws are not."""
    parts = [(fmean(x * x for x in cell) - fmean(cell) ** 2) / len(cell) for cell in cells]
    return 2 * math.sqrt(sum(parts)) / len(cells)


def mean(cells: Sequence[Sequence[int]]) -> float:
    return fmean(map(fmean, cells))


def points(share: float) -> str:
    return f"{100 * share:.1f} points"


# ---- the tables --------------------------------------------------------------------------------


def comparisons() -> dict[str, Run]:
    """The 51 comparisons, each also with the two versions swapped."""
    found: dict[str, Run] = {}
    for name, run in (references() | providers()).items():
        found |= {name: run, f"{name} undone": run.undone}
    return found


def unseen() -> dict[str, Run]:
    """The answers of ARCI's own runs in the study, also with the two versions swapped.

    They are not the samples, and the rule was chosen without them. All launches of one version
    with one model are put together. A row takes the first ones of both sides, as many as both
    have, and it needs at least 10.
    """
    runs = load("runs")
    pools: defaultdict[tuple[str, str], defaultdict[str, str]] = defaultdict(
        lambda: defaultdict(str)
    )
    for name, run in runs.items():
        for side, grades in zip(sides(name.split(".")[0]), (run.old, run.new), strict=True):
            for case, letters in grades.items():
                pools[side][case] += letters
    found: dict[str, Run] = {}
    for name in dict.fromkeys(name.split(".")[0] for name in runs):
        old, new = (pools[side] for side in sides(name))
        size = min(len(letters) for pool in (old, new) for letters in pool.values())
        if size >= 10:
            old, new = ({c: letters[:size] for c, letters in x.items()} for x in (old, new))
            run = Run(old, new)
            found |= {name: run, f"{name} undone": run.undone}
    return found


def recorded(
    name: str,
    run: Run,
    margin: Fraction,
    runs: int,
    *,
    failed: str | None = None,
    part: Fraction | None = None,
    short: bool = False,
) -> Cell:
    old, new = run.rounds(run.old), run.rounds(run.new)
    draw = partial(whole_launches, old, new, failed, part=part)
    return Cell(name, len(run.cases), margin, runs, draw, short)


def allowed(margin: Fraction) -> bool:
    return POINT <= margin <= 30 * POINT


def at_the_margin(rows: Mapping[str, Run]) -> dict[str, tuple[Run, Fraction]]:
    """The rows whose own loss can be the margin. Then PASS and BLOCK are both wrong."""
    return {name: (run, exact_loss(run)) for name, run in rows.items() if allowed(exact_loss(run))}


def right_table(rows: Mapping[str, Run], runs: int, play_all: Play) -> list[str]:
    keys: list[tuple[int, str]] = []
    cells: list[Cell] = []
    for name, run in rows.items():
        for distance in DISTANCES:
            for verdict, sign in (("PASS", 1), ("BLOCK", -1)):
                margin = exact_loss(run) + sign * distance * POINT
                if allowed(margin):
                    keys.append((distance, verdict))
                    cell = f"{name}, {distance} points, {verdict}"
                    cells.append(recorded(cell, run, margin, runs, short=True))
        keys.append((0, "PASS"))
        same = Run(run.old, run.old)
        cells.append(recorded(f"{name}, nothing changed", same, MARGIN, runs, short=True))
    played = list(zip(keys, play_all(cells), strict=True))

    lines = [
        f"| The margin is | Settings | {' | '.join(ALL_RULES)} |",
        f"|---|---:|{'---:|' * len(ALL_RULES)}",
    ]
    # The noise of the lines with one right verdict, and of those with both.
    errors: dict[int, list[tuple[float, float]]] = {1: [], 2: []}
    wrong: list[float] = []

    def add(what: str, distance: int, verdicts: Sequence[str]) -> None:
        found = [
            (right, ends) for (d, right), ends in played if d == distance and right in verdicts
        ]
        if not found:
            return
        shown: list[str] = []
        for rule in ALL_RULES:
            right = [said(ends[rule], verdict) for verdict, ends in found]
            other = [said(ends[rule], "BLOCK" if v == "PASS" else "PASS") for v, ends in found]
            costs = [launches(ends[rule]) for _, ends in found]
            errors[len(verdicts)].append((noise(right), noise(costs)))
            wrong.append(mean(other))
            shown.append(f"{mean(right):.1%} ({mean(costs):.1f})")
        lines.append(f"| {what} | {len(found)} | {' | '.join(shown)} |")

    for distance in DISTANCES:
        add(f"{distance} points away from the loss", distance, ("PASS", "BLOCK"))
        add(f"{distance} points above it, so PASS is right", distance, ("PASS",))
        add(f"{distance} points below it, so BLOCK is right", distance, ("BLOCK",))
    add("5 points, nothing changed, so PASS is right", 0, ("PASS",))
    both, single = (
        " and ".join((points(max(shares)), f"{max(costs):.1f} launches"))
        for shares, costs in (zip(*errors[size], strict=True) for size in (2, 1))
    )
    return [
        *lines,
        "",
        f"Each setting was played {runs} times. The noise (two standard errors) is at most {both} "
        f"in the lines with all settings of a distance, and at most {single} in the others. The "
        f"wrong verdict came in at most {max(wrong):.2%} of the campaigns of a line.",
    ]


def margin_table(rows: Mapping[str, Run], runs: int, play_all: Play) -> list[str]:
    hard = at_the_margin(rows)
    played = play_all(
        [recorded(f"{n}, own loss", run, loss, runs) for n, (run, loss) in hard.items()]
    )
    lines = [
        "| Rule | Wrong PASS | Highest | Rows over 2.5% | Wrong BLOCK | Highest | Rows over 2.5% |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    errors: list[float] = []
    for rule in RULES:
        shown: list[str] = []
        for verdict in ("PASS", "BLOCK"):
            each = [said(ends[rule], verdict) for ends in played]
            highest, name = max(zip(map(fmean, each), hard, strict=True))
            over = sum(fmean(one) > 0.025 for one in each)
            errors.append(noise(each))
            shown += [
                f"{mean(each):.2%}",
                f"{highest:.1%} ({len(hard[name][0].cases)} cases)",
                str(over),
            ]
        lines.append(f"| {rule} | {' | '.join(shown)} |")
    one = 2 * math.sqrt(0.025 * 0.975 / runs)
    return [
        *lines,
        "",
        f"These are {len(hard)} rows with {runs} campaigns each. The noise (two standard errors) "
        f"is at most {100 * max(errors):.2f} points for a mean, and about {points(one)} for a "
        "single row near 2.5%. The highest row is picked because it is the highest, so it looks a "
        "little too high.",
    ]


PANELS = {
    "40 cases, all open": Panel(40, 40),
    "40 cases, 14 open": Panel(14, 40),
    "80 cases, all open": Panel(80, 80),
}
MOMENTS = {
    "both versions, 0.03": Moments(0.03, 0.03),
    "both versions, 0.1": Moments(0.1, 0.1),
    "only the new version, 0.1": Moments(0, 0.1),
    "only the new version, 0.2": Moments(0, 0.2),
    "both versions, 0.03, lasting": Moments(0.03, 0.03, stays=0.9),
}


def moments_table(
    panels: Mapping[str, Panel], moments: Mapping[str, Moments], runs: int, play_all: Play
) -> list[str]:
    pairs = [(panel, moment) for panel in panels for moment in moments]
    cells = [
        Cell(f"{p}; {m}", panels[p].cases, MARGIN, runs, partial(made_up, panels[p], moments[m]))
        for p, m in pairs
    ]
    lines = [
        f"| Cases | Shared moments, correlation | {' | '.join(RULES)} |",
        f"|---|---|{'---:|' * len(RULES)}",
    ]
    for (panel, moment), ends in zip(pairs, play_all(cells), strict=True):
        shown = [
            " / ".join(f"{fmean(said(ends[rule], v)):.1%}" for v in ("PASS", "BLOCK"))
            for rule in RULES
        ]
        lines.append(f"| {panel} | {moment} | {' | '.join(shown)} |")
    few, many = (2 * math.sqrt(p * (1 - p) / runs) for p in (0.025, 0.5))
    return [
        *lines,
        "",
        f"Each line has {runs} campaigns. The noise (two standard errors) is about {points(few)} "
        f"near 2.5% and up to {points(many)} near 50%.",
    ]


def failed_tables(rows: Mapping[str, Run], runs: int, play_all: Play) -> list[str]:
    hard = at_the_margin(rows)
    helped = {"old": "PASS", "new": "BLOCK"}
    own = [(failed, name) for failed in helped for name in hard]
    same = [(failed, name) for failed in helped for name in rows]
    played = play_all(
        [
            *(
                recorded(f"{name}, own loss, {failed} failed", *hard[name], runs, failed=failed)
                for failed, name in own
            ),
            *(
                recorded(
                    f"{name}, nothing changed, {failed} failed",
                    Run(rows[name].old, rows[name].old),
                    MARGIN,
                    runs,
                    failed=failed,
                )
                for failed, name in same
            ),
        ]
    )
    at_own = list(zip(own, played[: len(own)], strict=True))
    at_same = list(zip(same, played[len(own) :], strict=True))
    errors: list[float] = []

    def shares(found: Sequence[Ends], verdict: str) -> str:
        shown: list[str] = []
        for rule in RULES:
            each = [said(ends[rule], verdict) for ends in found]
            errors.append(noise(each))
            shown.append(f"{mean(each):.2%}")
        return " | ".join(shown)

    dashes = "---:|" * len(RULES)
    lines = [
        "The margin is the real loss, so both verdicts are wrong:",
        "",
        f"| One launch failed | This helps | {' | '.join(RULES)} |",
        f"|---|---|{dashes}",
    ]
    for failed, verdict in helped.items():
        found = [ends for (version, _), ends in at_own if version == failed]
        lines.append(f"| of the {failed} version | {verdict} | {shares(found, verdict)} |")
    lines += [
        "",
        "Nothing changed and the margin is 5 points, so PASS is right:",
        "",
        f"| One launch failed | Verdict | {' | '.join(RULES)} |",
        f"|---|---|{dashes}",
    ]
    for failed in helped:
        found = [ends for (version, _), ends in at_same if version == failed]
        for verdict, name in (("PASS", "PASS"), ("BLOCK", "BLOCK"), (NONE, "none")):
            lines.append(f"| of the {failed} version | {name} | {shares(found, verdict)} |")
    return [
        *lines,
        "",
        f"The first table comes from {len(hard)} rows and the second one from {len(rows)}, with "
        f"{runs} campaigns for each row and each version that can fail. The noise (two standard "
        f"errors) is at most {points(max(errors))}.",
    ]


# How the new version gets worse, and which part of its right answers it loses on average.
WORSE = {"rare outages": (rare_outages, OUTAGE * LOST), "slow drift": (slow_drift, DRIFT / 2)}


def worse_cells(rows: Mapping[str, Run], what: str, runs: int) -> list[Cell]:
    harm, lost = WORSE[what]
    cells: list[Cell] = []
    for name, run in rows.items():
        old = run.rounds(run.old)
        right = Fraction(sum(launch.count("P") for launch in old), len(old) * len(run.cases))
        if allowed(lost * right):
            draw = partial(made_worse, old, harm)
            cells.append(Cell(f"{name}, {what}", len(run.cases), lost * right, runs, draw))
    return cells


def worse_table(rows: Mapping[str, Run], runs: int, play_all: Play) -> list[str]:
    groups = {what: worse_cells(rows, what, runs) for what in WORSE}
    for failed in ("old", "new"):
        groups[f"a fifth of one launch failed, {failed} version"] = [
            recorded(
                f"{name}, own loss, {failed} failed in part", *row, runs, failed=failed, part=PART
            )
            for name, row in at_the_margin(rows).items()
        ]
    played = iter(play_all([cell for cells in groups.values() for cell in cells]))
    lines = [
        "| What happens | Rows | Rule | Wrong PASS | Highest | Wrong BLOCK | Highest |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    errors: list[float] = []
    for what, cells in groups.items():
        found = [next(played) for _ in cells]
        for rule in RULES:
            shown: list[str] = []
            for verdict in ("PASS", "BLOCK"):
                each = [said(ends[rule], verdict) for ends in found]
                errors.append(noise(each))
                shown += [f"{mean(each):.2%}", f"{max(map(fmean, each)):.1%}"]
            lines.append(f"| {what} | {len(cells)} | {rule} | {' | '.join(shown)} |")
    few, many = (2 * math.sqrt(p * (1 - p) / runs) for p in (0.025, 0.5))
    return [
        *lines,
        "",
        f"Each row was played {runs} times. The noise (two standard errors) is at most "
        f"{100 * max(errors):.2f} points for a mean. For a single row it is about {points(few)} "
        f"near 2.5% and up to {points(many)} near 50%. The highest row is picked because it is the "
        "highest, so it looks a little too high.",
    ]


def once_table() -> list[str]:
    """Every run of ARCI in the study that ended with a verdict, played once in its real order."""
    ends, truth = verdicts(), references() | providers()
    late: list[tuple[Fraction, str]] = []
    early: list[tuple[bool, bool | None]] = []  # is the verdict right? None if there is none
    for name, run in load("runs").items():
        sample = truth.get(name.split(".")[0])
        said_then = ends[name]["verdict"] if name in ends else ""
        if sample is None or said_then not in ("PASS", "BLOCK", NONE):
            continue
        rule = build_rule("replay", run.cases, SHORT, margin=str(MARGIN))
        rounds = list(zip(run.rounds(run.old), run.rounds(run.new), strict=True))
        (now, last), _ = with_history(rule, rounds)
        real = exact_loss(sample)
        right = "PASS" if real < MARGIN else "BLOCK"
        if len(rounds) < SHORT:
            early.append((said_then == right, None if now == NONE else now == right))
            continue
        (before, _), (after, _) = sides(name.split(".")[0])
        what = "the prompt" if before == after else "the model"
        now = now if now == NONE else f"{now} after round {last}"
        seen = loss(sample)
        there = f"{seen.mean:.1f} ({seen.low:.1f} to {seen.high:.1f})"
        cells = after[:8], what, len(run.cases), there, said_then, now
        late.append((real, f"| {' | '.join(map(str, cells))} |"))
    found = [new for _, new in early if new is not None]
    return [
        "| Version | What changed | Cases | Loss in the samples, points | Standard "
        "| Case history |",
        "|---|---|---:|---:|---|---|",
        *(line for _, line in sorted(late, reverse=True)),
        "",
        f"In {len(early)} other runs, the standard rule had its verdict earlier and the run ended "
        f"there. {sum(old for old, _ in early)} of these verdicts were right. The case-history "
        f"rule had {len(found)} verdicts up to the same round, and {sum(found)} of them were "
        "right.",
    ]


WORDS = """\
- **No waiting:** what the rule would say if a side got its verdict as soon as its wealth reaches
  40. It is read from the same campaigns. It is not an option of ARCI.
- **Row:** one of the 51 comparisons, as it was or with the two versions swapped. A **setting** is
  a row with one margin.
- **Launches:** one to find the cases, and two for each round.
- All rules see the same launches, so a difference between two of them is less noisy than each
  number."""


def tables(
    rows: Mapping[str, Run], fresh: Mapping[str, Run], runs: int, play_all: Play
) -> list[tuple[str, list[str]]]:
    return [
        (
            "Table 1: how often the right verdict comes",
            [
                "The share of the right verdict, and in brackets the launches on average. The "
                "margin lies above or below the real loss, and only margins from 1 to 30 points "
                "count.",
                "",
                *right_table(rows, runs, play_all),
            ],
        ),
        (
            "Table 2: the margin is the real loss",
            [
                "Here both verdicts are wrong. The limit is 2.5% for each.",
                "",
                *margin_table(rows, 5 * runs, play_all),
            ],
        ),
        (
            "Table 3: made-up answers with good and bad moments",
            [
                "The loss is 5 points and so is the margin, so both verdicts are wrong: wrong PASS "
                "/ wrong BLOCK. An open case passes about half of the time, the others always. In "
                "each launch, the pass chances of all open cases are higher together or lower "
                "together. The number is the correlation between two of them that this gives. Each "
                "version has its own moments. They are fresh for every launch, but a lasting one "
                "stays for the next launch of that version with a chance of 90%. The promise of "
                "the rule does not cover any of this.",
                "",
                *moments_table(PANELS, MOMENTS, 10 * runs, play_all),
            ],
        ),
        (
            "Table 4: one launch failed completely",
            [
                "The answers are the recorded ones, but in one of the rounds 1 to 20, all cases "
                "of one version were graded as fails.",
                "",
                *failed_tables(rows, max(1, runs // 2), play_all),
            ],
        ),
        (
            "Table 5: rare outages, a slow drift and a launch that failed in part",
            [
                "The recorded launches of the old version play both versions, so nothing has "
                "changed. Then the new version is made worse:",
                "",
                "**Rare outages.** Each launch of the new version has a chance of 1 in 10 to be a "
                "bad one. In a bad launch, each right answer turns into a fail with a chance of "
                "40%.",
                "",
                "**Slow drift.** Each right answer of the new version turns into a fail with a "
                "chance that rises evenly, from 0 in round 1 to 10% in round 40.",
                "",
                "The margin is the exact mean loss over all 40 rounds, so both verdicts are wrong.",
                "",
                "The last lines are like the first part of table 4, and the margin is the real "
                "loss without the bad launch. But in the bad launch, only about a fifth of the "
                "cases, picked at random, were graded as fails. The others kept their results. The "
                "promise of the rule does not cover any of this.",
                "",
                *worse_table(rows, 2 * runs, play_all),
            ],
        ),
        (
            "Table 6: answers that were not used to choose the rule",
            [
                "The study has two sets of answers. The rule was found and tuned with the samples, "
                "and tables 1, 2, 4 and 5 use them too. The runs of ARCI in the study had other "
                "answers, to the same cases and about the same changes. They were not used for the "
                "rule.",
                "",
                "First, each run is played once, in its real order, with the margin and the rounds "
                "that it had: 5 points and at most 20 rounds. These runs used all of them, so they "
                "show what the case-history rule would have said there. The real loss comes from "
                "the samples, with its 95% interval in brackets:",
                "",
                *once_table(),
                "",
                "Next, table 1 again. All launches of one version with one model are put together, "
                f"and a comparison needs at least 10 of both. There are {len(fresh) // 2}, each in "
                "both directions:",
                "",
                *right_table(fresh, runs, play_all),
                "",
                "And table 2 again, with the margin at the real loss:",
                "",
                *margin_table(fresh, 5 * runs, play_all),
            ],
        ),
    ]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.case_history.replay")
    parser.add_argument("--runs", type=int, default=150, help="campaigns for each setting")
    parser.add_argument("--jobs", type=int, default=2, help="processes")
    options = parser.parse_args(argv)
    print("# The case-history rule on recorded answers\n")
    print(f"`python -m bench.case_history.replay --runs {options.runs}` prints this page.\n")
    print(WORDS)
    with ProcessPoolExecutor(options.jobs) as pool:
        rows, fresh = comparisons(), unseen()
        found = tables(rows, fresh, options.runs, lambda cells: list(pool.map(play, cells)))
    for title, lines in found:
        wrapped = (line if line.startswith("|") else fill(line, 100) for line in lines)
        print(f"\n## {title}\n", *wrapped, sep="\n")


if __name__ == "__main__":
    main()
