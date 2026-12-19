"""Exploratory within-task randomization tests on fixed observation slots."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations, product
from random import Random

from arci.audit.inputs import Trial

DRAWS = 9999
SEED = 20261219
FLAG = "flagged"
CLEAR = "no signal detected"
NA = "insufficient evidence"


@dataclass
class Test:
    name: str
    status: str = NA
    reason: str = ""
    statistic: float | None = None
    p: float | None = None
    adjusted_p: float | None = None
    method: str | None = None
    draws: int = 0


def _randomizations(
    bits: list[int], groups: list[list[int]], seed: int, exact: bool
) -> Iterator[list[int]]:
    work = bits.copy()
    if exact:
        counts = [sum(bits[i] for i in g) for g in groups]
        majorities = [int(2 * k > len(g)) for g, k in zip(groups, counts, strict=True)]
        options = [combinations(g, min(k, len(g) - k)) for g, k in zip(groups, counts, strict=True)]
        for active in product(*options):
            for group, majority, minority in zip(groups, majorities, active, strict=True):
                for index in group:
                    work[index] = majority
                for index in minority:
                    work[index] = 1 - majority
            yield work
    else:
        rng = Random(seed)
        # Every shuffle starts with the same number of each label in that task.
        blocks = [[bits[i] for i in g] for g in groups]
        for _ in range(DRAWS):
            for group, block in zip(groups, blocks, strict=True):
                rng.shuffle(block)
                for index, label in zip(group, block, strict=True):
                    work[index] = label
            yield work


def _test(trials: tuple[Trial, ...], name: str, seed: int) -> Test:
    lag = name.endswith("_lag")
    timeout = name == "timeout_lag"
    if timeout and any(t.timeout is None for t in trials):
        return Test(name, reason="Timeout metadata unavailable.")
    if name.startswith("graded"):
        trials = tuple(t for t in trials if t.outcome != "error")
    if len(trials) < 3 or len({t.round for t in trials}) < 2:
        return Test(name, reason="Need repeated observations across rounds.")
    if len(trials) > 5000:
        return Test(name, reason="Local permutation budget covers up to 5,000 slots per arm.")
    if lag:
        times = [t.started for t in trials]
        if None in times or len(set(times)) != len(times):
            return Test(name, reason="Need unique start times with UTC offsets.")
        trials = tuple(sorted(trials, key=lambda t: t.started or 0))
    labels = [
        int(
            t.timeout is True
            if timeout
            else t.outcome == ("error" if name == "error_round" else "pass")
        )
        for t in trials
    ]
    tasks: dict[str, list[int]] = defaultdict(list)
    by_round: dict[int, list[int]] = defaultdict(list)
    for i, t in enumerate(trials):
        tasks[t.task].append(i)
        by_round[t.round].append(i)
    centers = [0.0] * len(labels)
    varying: list[list[int]] = []
    space = 1
    for slots in tasks.values():
        ones = sum(labels[i] for i in slots)
        if space <= DRAWS + 1:
            space *= math.comb(len(slots), ones)
        for i in slots:
            centers[i] = ones / len(slots)
        if 0 < ones < len(slots):
            varying.append(slots)
    if not varying:
        return Test(name, reason="No repeated task varies on this measure.")

    def statistic(v: list[int]) -> float:
        if lag:
            # Use the absolute lag-one cross-product. The within-task means stay fixed.
            return abs(
                math.fsum(
                    (v[j] - centers[j]) * (v[j - 1] - centers[j - 1]) for j in range(1, len(v))
                )
            )
        rates = [sum(v[i] for i in indexes) / len(indexes) for indexes in by_round.values()]
        avg = math.fsum(rates) / len(rates)
        return math.fsum((r - avg) ** 2 for r in rates) / len(rates)

    observed = statistic(labels)
    exact = space <= DRAWS + 1
    greater = sum(
        statistic(values) >= observed - 1e-12
        for values in _randomizations(labels, varying, seed, exact)
    )
    p = greater / space if exact else (greater + 1) / (DRAWS + 1)
    return Test(
        name,
        statistic=observed,
        p=p,
        method="exact" if exact else "permutation",
        draws=space if exact else DRAWS,
    )


def diagnostics(trials: tuple[Trial, ...]) -> list[Test]:
    return [
        _test(trials, name, SEED + i)
        for i, name in enumerate(("graded_round", "error_round", "graded_lag", "timeout_lag"))
    ]


def adjust(tests: list[Test]) -> None:
    """Holm across all available tests in this invocation, including both arms."""
    ordered = sorted((t for t in tests if t.p is not None), key=lambda t: t.p or 0.0)
    prior = 0.0
    for index, t in enumerate(ordered):
        assert t.p is not None
        prior = max(prior, min(1.0, (len(ordered) - index) * t.p))
        t.adjusted_p = prior
        t.status = FLAG if prior <= 0.05 else CLEAR
        t.reason = (
            "Investigate collection order, job boundaries and the grader."
            if t.status == FLAG
            else "A non-flag cannot verify independence."
        )
