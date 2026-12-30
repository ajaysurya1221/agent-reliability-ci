"""Name launches in which a version passed far fewer tasks than in its other rounds (0050).

If a service is down while a launch runs, most of its tasks fail at once. ARCI reads that as wrong
answers, and a verdict can depend on it. This module changes no outcome, verdict, record or exit
status. It names such launches of the version whose fails helped the verdict that was given: the
old version for PASS, the new one for BLOCK and both for INCONCLUSIVE. It cannot see the reason.

The random-order rule allows that one launch of a round is worse than the other one, so its warning
says something else (0052). It also counts the rounds in which one launch alone passed nothing.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from arci.change_random_order import RandomOrderRule
from arci.change_rule import ChangeDecision
from arci.crashes import CAVEAT, Decision, Results, Rule, results_of, used_inputs
from arci.history_rules import HistoryRule
from arci.importers import OutcomeValue
from arci.outcome_schema import OutcomeInput
from arci.outcomes import Arm
from arci.schema import Verdict

Launch = Sequence[int | None]

# A launch is low only if it is this many passes below the best round of its version ...
LEAST: Final = 5
# ... and this many standard deviations, squared, below the average of its other rounds.
NOISE: Final = 6**2
# The other launch of a round worked if it passed this many tasks, or half of them if that is less.
# A higher number would leave out suites that pass few tasks. With this one, chance alone rarely
# gives such a round if there are more than 20 tasks.
ENOUGH: Final = 10
_SHOWN: Final = 5
_GRADES: Final[dict[OutcomeValue | None, int]] = {"pass": 1, "fail": 0}
_ARMS: Final[tuple[Arm, Arm]] = ("baseline", "candidate")

LOOK: Final = "The numbers do not show why, so look at the logs and the results."
RIGHT: Final = (
    "If the agent itself failed, or many tasks depend on one thing that it got wrong, the results "
    "are right as they are. Each new comparison has its own chance of a wrong verdict, so do not "
    "start one because you dislike the result."
)
# These four are only for the rule with a random order, which does not need equal launches (0052).
COVERED: Final = (
    "These fails count against the candidate. If a bad moment can hit the baseline in the same "
    "way, the limit for a wrong BLOCK still holds, because a draw decides which version runs first."
)
ALLOWED: Final = (
    "The random-order rule allows that one launch of a round is worse than the other one, as long "
    "as the loss stays on the same side of the margin in good and in bad conditions."
)
# A draw between first and second does nothing against a cause that follows one version.
ALONE: Final = (
    "If bad moments can hit only one version, for example because it uses a service of its own, "
    "the draw does not help. Then a PASS can hide even a large loss, and a BLOCK can be wrong. So "
    "repair the cause and start one new comparison."
)
# If all tasks fail in one launch, whichever version it is, the two orders show the old pass rate
# as a loss and the new one as a gain. Their average is half of the real loss.
HALF: Final = (
    "If an outage made a whole launch fail and can hit either version, such a round shows only "
    "about half of a real loss, on average over both orders. If many rounds are like this, a PASS "
    "can hide a loss of up to twice the margin. Then repair the cause and start one new comparison."
)
UNCHECKED: Final = (
    "Warning: ARCI could not look for launches that passed far fewer tasks than usual. The "
    "verdict and the exit status are not affected."
)


@dataclass(frozen=True)
class Named:
    """The low launches of one version, as (round, passes, results)."""

    arm: Arm
    best: int
    launches: tuple[tuple[int, int, int], ...]

    def line(self) -> str:
        shown = ", ".join(f"round {r} ({k} of {n})" for r, k, n in self.launches[:_SHOWN])
        more = len(self.launches) - _SHOWN
        rest = f" and {more} more {'round' if more == 1 else 'rounds'}" if more > 0 else ""
        return f"{self.arm.capitalize()}: {shown}{rest}. Its best round had {self.best}."


@dataclass(frozen=True)
class LowWarning:
    """Low launches in the rounds of one verdict, or a baseline that never passed a task.

    With the random-order rule also rounds in which one launch alone passed nothing.
    """

    verdict: Verdict
    rounds: int
    tasks: int
    named: tuple[Named, ...]
    more: bool = False  # the campaign has rounds left
    drawn: bool = False  # the rule allows that one launch of a round has a bad moment
    both: int = 0  # with drawn, not for BLOCK: the named rounds that were bad for both versions
    halved: int = 0  # with drawn, not for BLOCK: the rounds in which one launch passed nothing

    def _count(self) -> int:
        return len({number for version in self.named for number, _, _ in version.launches})

    def _halved_rounds(self) -> str:
        used = "the round" if self.rounds == 1 else f"{self.halved} of the {self.rounds} rounds"
        return (
            f"in {used} used, no task passed in one of the two launches, but at least "
            f"{_enough(self.tasks)} of the {self.tasks} tasks passed in the other one."
        )

    def headline(self) -> str:
        if self.halved and not self.named:
            return self._halved_rounds()
        if not self.named:
            used = "the round" if self.rounds == 1 else f"any of the {self.rounds} rounds"
            return f"the baseline passed none of its {self.tasks} tasks in {used} used."
        who = " or the ".join(version.arm for version in self.named)
        # "At least", because other rounds may be as low. They could not help the verdict, or chance
        # can explain them.
        return (
            f"in at least {self._count()} of the {self.rounds} rounds used, the {who} passed at "
            "most half as many tasks as in its best round."
        )

    def advice(self) -> list[str]:
        effect = {
            Verdict.PASS: "A task that the baseline fails cannot count as a loss, so the PASS can "
            "be wrong.",
            Verdict.BLOCK: "These fails count against the candidate, so the BLOCK can be wrong.",
        }.get(self.verdict, "Such launches can hide a PASS or a BLOCK.")
        stop = " Do not continue this one." if self.more else ""
        join, end = ",", f", and start one new comparison.{stop}"
        lines = [effect]
        if self.drawn and (self.halved or self._count() > self.both):
            lines = [COVERED if self.verdict is Verdict.BLOCK else ALLOWED, ALONE]
            if self.both:
                lines.append(f"In {self.both} of these rounds, both launches were bad. {effect}")
            else:
                join, end = " and", "."
        if self.halved:
            halved = self._halved_rounds()
            lines.append(f"I{halved[1:]} {HALF}" if self.named else HALF)
        return [
            *lines,
            LOOK,
            f"If a judge, an API or the test setup was down, repair it{join} let such results "
            "count as errors and not as fails (in CSV and JSONL, write error; in pytest, skip the "
            f"test; with promptfoo, exit 1){end}",
            RIGHT,
        ]


def _nothing(launch: Launch) -> bool:
    """Whether no task passed, and enough of them failed. With a few tasks it can be chance."""
    return 1 not in launch and launch.count(0) >= LEAST


def _enough(tasks: int) -> int:
    """How many passes show that a launch with so many tasks worked."""
    return min(ENOUGH, (tasks + 1) // 2)


def low_rounds(launches: Sequence[Launch]) -> list[int]:
    """The positions of the low launches of one version.

    Each launch lists the tasks in the same order: 1 for a pass, 0 for a fail and None for no
    result. Three things have to hold. A missing result never helps to name a launch.

    1. The launch passed at most half as many tasks as the version's best round.
    2. It is at least LEAST passes below that round.
    3. Its passes are 6 standard deviations below what the tasks did in the other rounds. The
       variance is that of independent tasks, and half a pass and half a fail are added to each.
    """
    passed = [launch.count(1) for launch in launches]
    best = max(passed, default=0)
    tasks = list(zip(*launches, strict=True))
    passes = [task.count(1) for task in tasks]
    results = [len(task) - task.count(None) for task in tasks]
    low: list[int] = []
    for position, launch in enumerate(launches):
        most = passed[position] + launch.count(None)
        if 2 * most > best or best - most < LEAST:
            continue
        others = Counter(
            (passes[i] - grade, results[i] - 1)
            for i, grade in enumerate(launch)
            if grade is not None and results[i] > 1
        )
        got = sum(grade or 0 for i, grade in enumerate(launch) if results[i] > 1)
        missing = sum(n * Fraction(a, b) for (a, b), n in others.items()) - got
        variance = sum(
            n * Fraction((2 * a + 1) * (2 * (b - a) + 1), 4 * (b + 1) ** 2)
            for (a, b), n in others.items()
        )
        if missing > 0 and missing**2 >= NOISE * variance:
            low.append(position)
    return low


def low_warning(
    rule: Rule | HistoryRule,
    decision: Decision,
    load: Callable[[OutcomeInput], bytes],
    *,
    fmt: str = "auto",
) -> LowWarning | None:
    """The warning for a finished decision, or None. load gives the bytes it was made from."""
    last = decision.last_round_evaluated
    if not last or decision.verdict is Verdict.ERROR:
        return None

    def launches(rounds: Results) -> list[Launch]:
        return [
            [_GRADES.get(rounds[number].get(task)) for task in rule.tasks]
            for number in range(1, last + 1)
        ]

    old, new = map(launches, results_of(rule, used_inputs(decision), load, fmt))
    side = decision.history[-1].floor_block if isinstance(decision, ChangeDecision) else None
    floor = side is not None and side.crossed
    more = decision.verdict is Verdict.INCONCLUSIVE and last < rule.max_rounds
    drawn = isinstance(rule, RandomOrderRule)
    return warning_for(decision.verdict, old, new, floor=floor, more=more, drawn=drawn)


def warning_for(
    verdict: Verdict,
    old: Sequence[Launch],
    new: Sequence[Launch],
    *,
    floor: bool = False,
    more: bool = False,
    drawn: bool = False,
) -> LowWarning | None:
    """The warning for a verdict from these launches of both versions, in the order of the rounds.

    With floor, the BLOCK comes from the pass rate of the new version alone. With drawn, chance gave
    the order of each round, and the rule allows that one launch of a round is worse. Its limit for
    a wrong BLOCK also holds if both are bad: a round that hides a loss is not above the margin.
    """
    named: list[Named] = []
    for arm, own, other in zip(_ARMS, (old, new), (new, old), strict=True):
        if verdict is (Verdict.BLOCK if arm == "baseline" else Verdict.PASS):
            continue
        low = low_rounds(own)
        if verdict is Verdict.BLOCK and not floor:
            # A launch that failed for both versions is no loss, so no BLOCK comes from it.
            low = [i for i in low if other[i].count(1) - own[i].count(1) >= LEAST]
        if low:
            shown = tuple((i + 1, own[i].count(1), len(own[i]) - own[i].count(None)) for i in low)
            named.append(Named(arm, max(launch.count(1) for launch in own), shown))
    # Such a PASS says little. A new version that never passes is what a BLOCK is for.
    never = verdict is Verdict.PASS and all(map(_nothing, old))
    both = halved = 0
    if drawn and verdict is not Verdict.BLOCK and not never:
        sides = [(side, max(launch.count(1) for launch in side)) for side in (old, new)]
        rounds = {number - 1 for version in named for number, _, _ in version.launches}
        both = sum(all(2 * side[i].count(1) <= best for side, best in sides) for i in rounds)
        halved = sum(
            _nothing(one) and other.count(1) >= _enough(len(other))
            for pair in zip(old, new, strict=True)
            for one, other in (pair, pair[::-1])
        )
    if not named and not never and not halved:
        return None
    return LowWarning(verdict, len(old), len(old[0]), tuple(named), more, drawn, both, halved)


def warning_lines(warning: LowWarning) -> list[str]:
    """The warning for a terminal."""
    return [
        f"Warning: {warning.headline()}",
        *(f"  {version.line()}" for version in warning.named),
        *warning.advice(),
        CAVEAT,
    ]


def warning_markdown(warning: LowWarning) -> list[str]:
    """One Markdown paragraph. It holds round numbers and counts, and no name of a task."""
    headline = warning.headline()
    lines = (version.line() for version in warning.named)
    text = " ".join((headline[0].upper() + headline[1:], *lines, *warning.advice(), CAVEAT))
    return [f"**Warning.** {text}", ""]
