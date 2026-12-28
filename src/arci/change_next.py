"""What to do after a check-change verdict (design record 0046).

These lines are printed, never sealed: no reason, record, digest or JSON field holds them, and
they change no verdict. The transcript and the Markdown report build them from the same facts.
"""

from __future__ import annotations

import os
import shlex
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from math import ceil
from typing import Literal

from arci.per_task import TaskCounts, warning
from arci.schema import Verdict
from arci.suite_schema import SUITE_MAX_PAIRS

SHOWN = 3
OVER = (
    "This campaign is over. Continuing the earlier directory again would replace rounds that "
    "already ran. Start a new comparison instead."
)
UNTOUCHED = (
    "No command of this part was started, so nothing is lost. Continue the earlier directory again."
)
NO_ROUND = (
    "No round was evaluated, so there is nothing to continue. Start a new comparison with a "
    "larger budget."
)
_RESUME = "arci check-change --resume"
_GO_ON = "To go on with the same comparison:"


@dataclass(frozen=True)
class Pause:
    """A campaign that stopped on its budget and can be continued.

    place holds the start directory and the campaign directory. The report leaves it out,
    because it never prints a path (record 0026).
    """

    caps: Mapping[str, str]
    continued: bool = False
    largest: Fraction | None = None  # the most expensive launch so far, in USD
    place: tuple[str, str] | None = None


@dataclass(frozen=True)
class Standing:
    """The facts that the lines depend on. Task names are as the caller wants them shown."""

    verdict: Verdict
    rounds: int
    cap: int
    counts: Sequence[TaskCounts]
    critical: Sequence[str] = ()  # critical tasks over their own limit
    floor: bool = False  # the pass-rate floor was crossed
    interval: bool = False
    first: int = 1  # the first round that can give PASS or BLOCK
    most: int | None = None  # the most rounds that the rule allows
    uneven: bool = False  # a side waits because whole launches differ too much
    pause: Pause | None = None
    over: str = ""  # the line for a continued campaign that ended in ERROR
    ci: bool = False  # it cannot be paused: it ran in GitHub Actions, or with --against
    against: bool = False  # the copies of both versions are gone


Line = tuple[Literal["text", "item", "command"], str]


def usd(value: Fraction) -> str:
    """A short amount that is never below the value, so that as a cost cap it admits a round."""
    places = 4
    while value and value * 10**places < 100:
        places += 1
    whole, rest = divmod(ceil(value * 10**places), 10**places)
    return f"{whole}.{rest:0{places}d}".rstrip("0").rstrip(".")


def _same(value: Fraction) -> str:
    """The same number as a decimal, if it has one. 1/3 stays a fraction."""
    number = Decimal(value.numerator) / Decimal(value.denominator)
    return f"{number.normalize():f}" if Fraction(number) == value else str(value)


def counted(losses: int, gains: int) -> str:
    """The words of the warning list. Registered studies pin per_task.py, so it stays as it is."""
    lost = "1 loss" if losses == 1 else f"{losses} losses"
    won = "1 win" if gains == 1 else f"{gains} wins"
    return f"{lost}, {won}"


@dataclass
class _Lines:
    label: Callable[[str], str]
    lines: list[Line] = field(default_factory=list[Line])

    def text(self, value: str) -> None:
        self.lines.append(("text", value))

    def tasks(self, entries: Sequence[TaskCounts], critical: Sequence[str] = ()) -> None:
        for task, losses, gains in entries[:SHOWN]:
            note = ", critical task over its limit" if task in critical else ""
            self.lines.append(("item", f"{self.label(task)}: {counted(losses, gains)}{note}"))
        if (more := len(entries) - SHOWN) > 0:
            self.lines.append(("item", f"and {more} more"))


def _block(s: Standing, out: _Lines) -> None:
    by_name = {entry[0]: entry for entry in s.counts}
    first = [by_name[task] for task in s.critical if task in by_name]
    # Losses alone would list a task that also won as often.
    others = sorted(
        (e for e in s.counts if e[1] >= 2 and e[1] > e[2] and e[0] not in s.critical),
        key=lambda e: (e[2] - e[1], e[0]),
    )
    shown = first + others[: max(0, SHOWN - len(first))]
    if s.floor:
        out.text(
            "The new version's pass rate is below your floor. Tasks that both versions fail "
            "count against it too"
            + (". The candidate results of each round show them." if shown else ".")
        )
    if not shown:
        out.text(
            "No task lost at least two rounds and more rounds than it won. The candidate results "
            "of each round show what failed."
        )
        return
    # Below the floor, a task that both versions fail can matter as much as any of these.
    out.text(
        "These tasks lost against the old version:" if s.floor else "Look at these tasks first:"
    )
    out.tasks(shown, s.critical)
    if len(first) < len(shown) and len(s.counts) > 1:
        rest = "The other tasks count too. " if len(shown) < len(s.counts) else ""
        out.text(f"{rest}A task in this list did not necessarily get worse.")


def _stopped(s: Standing, how: str) -> str:
    early = (
        f" This rule gives no PASS or BLOCK before round {s.first}." if s.rounds < s.first else ""
    )
    return f"{how} after {s.rounds} of {s.cap} registered rounds.{early}"


def _paused(s: Standing, pause: Pause, out: _Lines) -> None:
    left = s.cap - s.rounds
    where = _stopped(s, "Paused")
    if s.ci:
        out.text(
            f"{where} The GitHub Action cannot continue a campaign. If you keep the whole "
            f"directory, `{_RESUME} DIR` can. A new job is a new comparison with its own chance "
            "of a wrong verdict."
        )
        return
    rounds = left
    options: list[str] = []
    if "max_launches" in pause.caps:
        rounds = min(left, (int(pause.caps["max_launches"]) - (not pause.continued)) // 2)
        options += ["--pause-after", str(rounds)]
    if "max_minutes" in pause.caps:
        options += ["--max-minutes", _same(Fraction(pause.caps["max_minutes"]))]
    price = ""
    if "max_cost_usd" in pause.caps:
        # --resume refuses a cost cap that admits no round.
        cap, need = Fraction(pause.caps["max_cost_usd"]), 2 * (pause.largest or Fraction(0))
        options += ["--max-cost-usd", usd(need) if need > cap else _same(cap)]
        if need > cap:
            price = (
                f" One more round may cost {usd(need)} USD, twice the most expensive launch so "
                "far, so the cost cap in this command is larger than before."
            )
    if pause.place:
        start, campaign = pause.place
        command = f"cd {shlex.quote(start)} && {_RESUME} {shlex.quote(campaign)}"
        if os.path.exists(os.path.join(start, "arci-changes", "verdict.txt")):
            # The default folder is itself a campaign, and a new directory there breaks its seal.
            options += ["--out-dir", shlex.quote(f"{campaign}-next")]
    else:
        command = f"{_RESUME} DIR"
    out.text(f"{where} {_GO_ON}")
    out.lines.append(("command", " ".join([command, *options])))
    out.text(
        f"This adds at most {2 * rounds} launches. Continue a directory only once. If the next "
        f"part pauses too, continue the new directory.{price}"
    )


def _cap(s: Standing, out: _Lines) -> None:
    out.text(
        f"All {s.cap} registered rounds are used, so this is the answer of this comparison."
        if s.cap > 1
        else "The one registered round is used, so this is the answer of this comparison."
    )
    larger = 3 * s.cap if s.most is None else min(3 * s.cap, s.most)
    if larger > s.cap and larger * max(1, len(s.counts)) <= SUITE_MAX_PAIRS:
        price = (
            " With the interval rule the same rounds then decide less, so a verdict can need many "
            "more of them."
            if s.interval
            else ""
        )
        # The Action has no input that pauses.
        way = (
            f"can register more rounds, for example with --max-rounds {larger}."
            if s.ci
            else "can register more rounds and pause on the way, for example with "
            f"--max-rounds {larger} --pause-after {s.cap}."
        )
        out.text(f"A new comparison {way}{price}")
    out.text(
        "Each new comparison has its own chance of a wrong verdict, and these add up. Do not "
        "repeat it until it passes."
    )


def next_steps(s: Standing, label: Callable[[str], str]) -> list[Line]:
    """The lines for one verdict. label makes a task name safe for where it is printed."""
    out = _Lines(label)
    if s.verdict is Verdict.ERROR:
        if s.over:
            out.text(s.over)
        return out.lines
    if not s.rounds:
        out.text(NO_ROUND)
        return out.lines
    if s.verdict is Verdict.BLOCK:
        if s.counts:
            _block(s, out)
        return out.lines
    if s.uneven and s.verdict is Verdict.INCONCLUSIVE:
        out.text(
            "Look for a launch where many tasks failed, passed or had an error at once. The report "
            "(`arci change-report DIR`) shows how many tasks each version passed in each round, "
            'under "Evidence by round". If no launch stands out, it can be chance, or many '
            "launches were each a little better or worse than the others."
        )
    if s.counts and (flagged := warning(s.counts, s.rounds).flagged):
        out.text(
            "These tasks got worse when each is checked by itself. That check does not change the "
            "verdict:"
        )
        out.tasks(flagged)
    if s.pause:
        _paused(s, s.pause, out)
    elif s.against and s.verdict is Verdict.INCONCLUSIVE and s.rounds < s.cap:
        budget = (
            f"budget for at least {1 + 2 * s.first} launches"
            if s.rounds < s.first
            else "larger budget"
        )
        out.text(
            f"{_stopped(s, 'Stopped')} A comparison with --against cannot be continued. Start a "
            f"new one with a {budget}. It has its own chance of a wrong verdict."
        )
    elif s.verdict is Verdict.INCONCLUSIVE and s.rounds == s.cap:
        _cap(s, out)
    return out.lines


def terminal(lines: Iterable[Line]) -> list[str]:
    # Task names are escaped by the label function, and a command holds no path that needs it.
    return [value if kind == "text" else f"  {value}" for kind, value in lines]


def markdown(lines: Iterable[Line]) -> list[str]:
    """Paragraphs, a list and a code block, each followed by an empty line."""
    result: list[str] = []
    previous = ""
    for kind, value in lines:
        if previous == "item" and kind != "item":
            result.append("")
        if kind == "item":
            result.append(f"- {value}")
        elif kind == "command":
            result += ["```sh", value, "```", ""]
        else:
            result += [value, ""]
        previous = kind
    return [*result, ""] if previous == "item" else result


def started_in(transcript: Sequence[str]) -> str | None:
    """The start directory in the continue command of a transcript, if it has that line."""
    # Only in its own place: a task name above it may look the same.
    for text, line in pairwise(transcript):
        if text.endswith(_GO_ON) and line.startswith("  cd ") and f" && {_RESUME} " in line:
            try:
                return shlex.split(line)[1]
            except ValueError:
                return None
    return None
