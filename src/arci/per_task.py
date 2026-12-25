"""A warning list of the tasks that got worse on their own, across all tasks (record 0038).

For one task, L counts the evaluated rounds where the old version passed and the new one
failed, and W the rounds where the old version failed and the new one passed. Rounds where
both sides agree, and errored pairs, are left out. For every stake b in [0, 1] the product
over rounds of 1 + b (L_r - W_r) is a nonnegative supermartingale under the null "in every
round, given the past, a loss is at most as likely as a win". The e-value of the task is the
uniform mixture over b of that product, which depends on L and W alone:

    e(L, W) = integral from 1/2 to 1 of 2 (2 theta)^L (2 (1 - theta))^W d theta
            = integral from 0 to 1 of (1 + b)^L (1 - b)^W d b.

The tasks are combined once, at the round where the campaign stopped, with the
e-Benjamini-Hochberg procedure (Wang and Ramdas, 2022) over all registered tasks. Every
number that decides is an exact fraction. The lines are printed, never sealed: no reason,
record, digest, manifest, plan or JSON field holds them, and they change no verdict.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, comb
from typing import Final, TypeVar

Q: Final = Fraction(1, 40)
TaskCounts = tuple[str, int, int]
Key = TypeVar("Key", bound=Hashable)

CAVEAT: Final = (
    "This is a warning and does not change the verdict. "
    "An empty list is not evidence that no task got worse."
)


def task_evalue(losses: int, gains: int) -> Fraction:
    """The exact e-value of one task with these losses and gains (ties and errors excluded).

    For whole numbers, integral from x to 1 of t^L (1 - t)^W dt is the beta function
    B(L + 1, W + 1) times P(Binomial(n, x) <= L), with n = L + W + 1. At x = 1/2 the factor
    2^n of the integrand cancels, so

        e(L, W) = (sum over j <= L of C(n, j)) / (n C(n - 1, L)),

    the same value as the polynomial expanded and integrated term by term, with every step
    in whole numbers until the one final fraction. With W = 0 the sum is 2^n - 1 and
    e = (2^(L + 1) - 1) / (L + 1).
    """
    if losses < 0 or gains < 0:
        raise ValueError("losses and gains must be nonnegative")
    n = losses + gains + 1
    # The sum over j > L has W + 1 terms, by C(n, j) = C(n, n - j): use the shorter one.
    head = _binomial_head(n, losses) if losses <= gains else 2**n - _binomial_head(n, gains)
    return Fraction(head, n * comb(n - 1, losses))


def _binomial_head(n: int, k: int) -> int:
    """The sum of C(n, j) for j from 0 to k."""
    term = total = 1
    for j in range(1, k + 1):
        term = term * (n - j + 1) // j
        total += term
    return total


def _level(q: Fraction) -> Fraction:
    if not 0 < q <= 1:
        raise ValueError("the false discovery rate must be in (0, 1]")
    return q


def flagged(evalues: Mapping[Key, Fraction], q: Fraction = Q) -> frozenset[Key]:
    """The e-Benjamini-Hochberg set at level q over every task in evalues.

    With K tasks, sort the e-values in decreasing order and flag the k* largest, where k*
    is the largest k with e_(k) >= K / (q k). evalues must hold every registered task,
    including those with no discordant round (e-value 1).
    """
    q = _level(q)
    tasks = len(evalues)
    ranked = sorted(evalues.values(), reverse=True)
    cut = max((k for k in range(1, tasks + 1) if ranked[k - 1] * q * k >= tasks), default=0)
    if not cut:
        return frozenset()
    # Exactly the cut largest reach K / (q cut): another one would make cut + 1 qualify.
    threshold = Fraction(tasks) / (q * cut)
    return frozenset(task for task, e in evalues.items() if e >= threshold)


def losses_to_flag(tasks: int, q: Fraction = Q) -> int:
    """The fewest losses with no win that flag one task alone among this many tasks."""
    q = _level(q)
    if tasks < 1:
        raise ValueError("at least one task is needed")
    n = 0
    while task_evalue(n, 0) * q < tasks:
        n += 1
    return n


@dataclass(frozen=True)
class TaskWarning:
    """What the warning says: the flagged tasks and what the run could have flagged."""

    tasks: int
    rounds: int
    needed: int
    flagged: tuple[TaskCounts, ...]
    q: Fraction = Q
    # The most losses any task could have had. A task has one pair per round, so this is the
    # rounds; warning() takes the larger if a count ever exceeds them, so the power line
    # never says less could be flagged than the list shows.
    reach: int | None = None

    def scope(self) -> str:
        where = "the 1 task" if self.tasks == 1 else f"all {self.tasks} tasks"
        rate = f"{self.q.numerator} in {self.q.denominator}"
        return f"checked across {where}, false discovery rate at most {rate}"

    def smallest_group(self) -> int | None:
        """The fewest tasks this run could flag together, or None if it could flag none.

        No task's e-value exceeds e(reach, 0), and e-BH flags k tasks only if the k-th
        largest e-value reaches K / (q k). So k flagged tasks need e(reach, 0) q k >= K: no
        k <= K qualifies when e(reach, 0) q < 1, and the smallest is the ceiling of
        K / (e(reach, 0) q) otherwise. It is 1 exactly when reach >= needed.
        """
        top = task_evalue(self.rounds if self.reach is None else self.reach, 0) * self.q
        return None if top < 1 else ceil(self.tasks / top)

    def power(self) -> str:
        noun = "task" if self.tasks == 1 else "tasks"
        evaluated = "1 round was" if self.rounds == 1 else f"{self.rounds} rounds were"
        line = (
            f"One task alone needs at least {self.needed} losses and no win to be flagged "
            f"among {self.tasks} {noun}; {evaluated} evaluated"
        )
        group = self.smallest_group()
        if group is None:
            return line + ", so no task could have been flagged in this run."
        if group > 1:
            return line + (
                f", so in this run a task could be flagged only as one of at least {group} "
                "flagged tasks."
            )
        return line + "."


def warning(counts: Sequence[TaskCounts], rounds: int, q: Fraction = Q) -> TaskWarning:
    """Run e-BH once over every registered task, from (task_id, losses, gains) per task."""
    if len({task for task, _, _ in counts}) != len(counts):
        raise ValueError("task IDs must be unique")
    chosen = flagged({task: task_evalue(losses, gains) for task, losses, gains in counts}, q)
    return TaskWarning(
        tasks=len(counts),
        rounds=rounds,
        needed=losses_to_flag(len(counts), q),
        flagged=tuple(entry for entry in counts if entry[0] in chosen),
        q=q,
        reach=max([rounds, *(losses for _, losses, _ in counts)]),
    )


def _counted(losses: int, gains: int) -> str:
    lost = "1 loss" if losses == 1 else f"{losses} losses"
    won = "1 win" if gains == 1 else f"{gains} wins"
    return f"{lost}, {won}"


def _same(value: str) -> str:
    return value


def warning_lines(
    counts: Sequence[TaskCounts], rounds: int, *, label: Callable[[str], str] = _same
) -> list[str]:
    """The printed lines, from (task_id, losses, gains) per registered task and the rounds.

    label makes a task ID safe for where it is printed; the caller passes escape_terminal
    for a terminal and markdown_label for Markdown.
    """
    w = warning(counts, rounds)
    items = [f"  {label(task)}: {_counted(losses, gains)}" for task, losses, gains in w.flagged]
    return [
        f"Tasks that got worse on their own ({w.scope()}):",
        *(items or ["  None flagged."]),
        w.power(),
        CAVEAT,
    ]


def warning_markdown(
    counts: Sequence[TaskCounts], rounds: int, *, label: Callable[[str], str]
) -> list[str]:
    """The same warning as a Markdown section for the change report."""
    w = warning(counts, rounds)
    scope = w.scope()
    items = [f"- {label(task)} ({_counted(losses, gains)})" for task, losses, gains in w.flagged]
    return [
        "### Tasks that got worse on their own",
        "",
        scope[0].upper() + scope[1:] + ".",
        "",
        *(items or ["None flagged."]),
        "",
        w.power(),
        CAVEAT,
    ]
