"""Independent, unpacked timing recount. No ARCI imports or stored draw inputs."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
from collections import defaultdict
from datetime import UTC, datetime
from itertools import combinations, pairwise, permutations
from math import prod
from pathlib import Path
from random import Random
from typing import Any, NamedTuple

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / "independent-review-2026-12/data/tb2_trials.csv.gz"
ARCHIVE_SHA = "f4740bb8b48ad7b2388379b536c3fc25527b3717a912153f93ccc8e41ee7430c"
DRAWS_SHA = "df61b9b78e6ed1a720e2bf4bee31961373a8913ae3e83527debb768728115ba1"
SEED = "tb2-slot-audit-v1"
DRAWS = 9999
TESTS = ("round", "graded", "lag", "timeout")
ORDERS = tuple(permutations(range(5)))


class Slot(NamedTuple):
    start: datetime
    trial: str
    job: str
    reward: int  # -1 when missing
    timeout: bool


Panel = list[list[Slot]]
Counts = dict[str, int | None]


def panels(raw: bytes) -> dict[str, Panel]:
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Unexpected trial archive")
    groups: dict[str, dict[str, list[Slot]]] = defaultdict(lambda: defaultdict(list))
    tasks: set[str] = set()
    for row in csv.DictReader(io.StringIO(gzip.decompress(raw).decode())):
        task = row["task"].split("/")[-1].replace("install-windows-3-11", "install-windows-3.11")
        tasks.add(task)
        dt = datetime.fromisoformat(row["started_at"])
        when = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        reward = {"": -1, "0.0": 0, "1.0": 1}[row["reward"]]
        groups[row["submission"]][task].append(
            Slot(when, row["trial"], row["job"], reward, row["exception"] == "AgentTimeoutError")
        )
    assert len(tasks) == 89 and len(groups) == 75
    return {
        name: [sorted(rows[task])[:5] for task in sorted(tasks)]
        for name, rows in sorted(groups.items())
        if set(rows) == tasks and min(map(len, rows.values())) >= 5
    }


def variability(values: list[int]) -> int:
    """Sum of squared pairwise differences, proportional to variance."""
    return sum((a - b) ** 2 for a, b in combinations(values, 2))


def adjacent(residuals: list[int]) -> int:
    # Residual vector has mean zero and invariant norm across permutations.
    return sum(x * y for x, y in pairwise(residuals))


class Task(NamedTuple):
    positions: list[int]
    graded: list[int]
    rewards: list[int]
    flags: list[bool]
    passes: int
    timeouts: int


def tails(name: str, rows: Panel, draws: int = DRAWS) -> Counts:
    """Permute records directly, keeping five rank slots and all start times fixed."""
    timeline = sorted(t for row in rows for t in row)
    index = {t: i for i, t in enumerate(timeline)}
    assert len(index) == len(timeline)
    sizes = [sum(slot.reward >= 0 for slot in col) for col in zip(*rows, strict=True)]
    # Scale all five observed-grade rates to integers with a common denominator.
    weights = [prod(sizes) // size for size in sizes]
    varying: list[Task] = []
    certain = 0
    for row in rows:
        wins = sum(t.reward == 1 for t in row)
        timeouts = sum(t.timeout for t in row)
        if wins in (0, 5) and timeouts in (0, 5):
            # A constant pass/timeout vector never consumes an RNG draw.
            certain += int(wins == 5)
            continue
        varying.append(
            Task(
                [index[t] for t in row],
                [i for i, t in enumerate(row) if t.reward >= 0],
                [t.reward for t in row],
                [t.timeout for t in row],
                wins,
                timeouts,
            )
        )
    rng = Random(SEED + ":" + name)

    def statistics(shuffle: bool) -> tuple[int, int, int, int]:
        raw = [certain] * 5
        measured = [certain] * 5
        success_lag = [0] * len(timeline)
        timeout_lag = [0] * len(timeline)
        for task in varying:
            order = ORDERS[rng.randrange(120)] if shuffle else ORDERS[0]
            graded_slot = iter(task.graded)
            for rank, i in enumerate(order):
                reward = task.rewards[i]
                hit = int(reward == 1)
                raw[rank] += hit
                if reward >= 0:
                    measured[next(graded_slot)] += hit
                # Four times the leave-one-out residual, assigned to the destination slot.
                position = task.positions[rank]
                success_lag[position] = 5 * hit - task.passes
                timeout_lag[position] = 5 * task.flags[i] - task.timeouts
        scaled = [n * w for n, w in zip(measured, weights, strict=True)]
        return (variability(raw), variability(scaled), adjacent(success_lag), adjacent(timeout_lag))

    observed = statistics(False)
    hits = [0] * 4
    for _ in range(draws):
        sample = statistics(True)
        for i, value in enumerate(observed):
            hits[i] += sample[i] >= value
    return {
        "round": hits[0],
        "graded": hits[1],
        "lag": hits[2] if any(0 < t.passes < 5 for t in varying) else None,
        "timeout": hits[3] if any(0 < t.timeouts < 5 for t in varying) else None,
    }


def holm(numerators: list[int], size: int) -> dict[int, int]:
    """Holm adjusted p(u) is max over v <= u of v times the number >= v."""
    distinct = sorted(set(numerators))
    scaled = {v: v * sum(p >= v for p in numerators) for v in distinct}
    return {u: min(size, max(scaled[v] for v in distinct if v <= u)) for u in distinct}


def check_tests(results: dict[str, Any], counts: dict[str, Counts]) -> int:
    family = {
        name: [hits + 1 for r in counts.values() if (hits := r[name]) is not None] for name in TESTS
    }
    pooled = [n for values in family.values() for n in values]
    size = DRAWS + 1
    all_tests = holm(pooled, size)
    for name, values in family.items():
        adjusted = holm(values, size)
        assert results["tests"][name] == {
            "n": len(values),
            "nominal": sum(20 * p < size for p in values),
            "holm": sum(20 * adjusted[p] <= size for p in values),
            "global_holm": sum(20 * all_tests[p] <= size for p in values),
        }
        for row in results["submissions"]:
            actual = row["tests"][name]
            hits = counts[row["id"]][name]
            if hits is None:
                assert actual is None
            else:
                n = hits + 1
                assert actual == {
                    "exceedances": hits,
                    "p": n / size,
                    "holm": adjusted[n] / size,
                    "global_holm": all_tests[n] / size,
                }, (row["id"], name)
    return len(pooled)


def main() -> None:
    if not __debug__:
        raise RuntimeError("Run without -O to preserve independent checks")
    cohort = panels(SOURCE.read_bytes())
    assert len(cohort) == 72
    observed = {f"s{i:02d}": tails(name, rows) for i, (name, rows) in enumerate(cohort.items(), 1)}
    # The reference results play no role in reconstruction or permutation.
    results = json.loads((BASE / "results.json").read_bytes())
    assert results["seed"] == SEED and results["permutations"] == DRAWS
    assert [s["name"] for s in results["submissions"]] == list(cohort)
    assert [s["id"] for s in results["submissions"]] == list(observed)
    stored = (BASE / "draws.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(stored).hexdigest() == DRAWS_SHA == results["sha256"]["draws.json"]
    assert observed == json.loads(stored)
    tests = check_tests(results, observed)
    assert tests == 282
    print(f"Verified {DRAWS:,} permutations per submission across {len(cohort)} submissions.")
    print(f"Matched {tests} tests, all undefined lags and family and global Holm adjustments.")


if __name__ == "__main__":
    main()
