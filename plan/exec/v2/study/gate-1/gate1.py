"""Gate-1: the two-margin rule with stakes scaled to suite size, counted on real reruns.

Part K replays gate-0's same-agent and planted-loss comparisons (the same splits and
the same flips) with more stake sets. Part T does the same on the tau-bench reruns.

    python gate1.py KTH_DATA TAU_DATA OUT [--workers N]

It writes OUT/counts.jsonl and OUT/runs.jsonl and prints their SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import core
import gate0

SEED = "gate-1"
HERE = Path(__file__).resolve().parent
KTH_MANIFEST = HERE.parent / "gate-0" / "MANIFEST.sha256"
TAU_MANIFEST = HERE / "MANIFEST.sha256"
LOSSES = (2, 5, 10)
SPLITS = 200
FILES = ("counts.jsonl", "runs.jsonl")
TAU_SHAPE = {  # setup: (tasks, trials), as registered
    "gpt-4o-airline": (50, 4),
    "gpt-4o-retail": (115, 4),
    "sonnet-35-new-airline": (50, 8),
    "sonnet-35-new-retail": (115, 8),
}


def stake_sets(n: int, planned: int) -> dict[str, tuple[int, ...]]:
    """Every stake set that is counted, for n tasks and a planned number of rounds."""
    found = {"shipped": core.SHIPPED, "wide": core.WIDE}
    for rule in core.CANDIDATES:
        found[rule] = core.stake_set(rule, n, planned)
    return found


def row(tally: core.Tally, n: int, k: int, **key: Any) -> dict[str, Any]:
    stakes = {name: list(stakes) for name, stakes in stake_sets(n, k).items()}
    return tally.row(**key, n=n, k=k, stakes=stakes)


# --- part K: the gate-0 records ---------------------------------------------------------


def rows_kth(job: tuple[gate0.Data, str]) -> list[dict[str, Any]]:
    """Classes A (real) and B for one setup, on gate-0's splits, task sets and flips."""
    data, setup = job
    params = gate0.Params()
    runs = data.runs[setup]
    sets = gate0.task_sets(data, params)
    limits = {
        (name, points): gate0.flip_limit(points, len(members), gate0.passes(runs, mask))
        for name, mask, members in sets
        for points in LOSSES
    }
    rows: list[dict[str, Any]] = []
    for k in params.budgets:
        same = {name: core.Tally() for name, _, _ in sets}
        planted = {key: core.Tally() for key, limit in limits.items() if limit is not None}
        for i, (old, new) in enumerate(gate0.splits_same(setup, k, params)):
            base = [runs[r] for r in old]
            draws = [gate0.flip_draws(data, setup, k, i, run) for run in new]
            for name, mask, members in sets:
                n = len(members)
                stakes = stake_sets(n, k)
                same[name].add(*core.evaluate(base, [runs[r] for r in new], mask, n, stakes), 0)
                for points in LOSSES:
                    limit = limits[(name, points)]
                    if limit is None:
                        continue
                    flipped = [
                        runs[run] & ~sum(1 << t for t in members if draw[t] <= limit)
                        for run, draw in zip(new, draws, strict=True)
                    ]
                    planted[(name, points)].add(
                        *core.evaluate(base, flipped, mask, n, stakes), 2 * points
                    )
        sizes = {name: len(members) for name, _, members in sets}
        for name, tally in same.items():
            rows.append(row(tally, sizes[name], k, part="K", setup=setup, loss=0, set=name))
        for (name, points), tally in planted.items():
            rows.append(row(tally, sizes[name], k, part="K", setup=setup, loss=points, set=name))
    return rows


# --- part T: the tau-bench reruns -------------------------------------------------------


@dataclass(frozen=True)
class Suite:
    setup: str
    tasks: tuple[int, ...]  # sorted task ids; bit i of a run is task i
    runs: tuple[int, ...]  # one pass bitmask per trial, trials ascending


def is_pass(reward: object) -> bool:
    """A task run passes when its reward is the number 1, exactly as written in the file."""
    return (
        isinstance(reward, int | float | Decimal) and not isinstance(reward, bool) and reward == 1
    )


def whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def load_tau(directory: Path, manifest: Path) -> list[Suite]:
    """The four registered setups; stops unless every structural rule of the text holds."""
    suites: list[Suite] = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        sha, name, _size, _source = line.split("  ", 3)
        body = (directory / name).read_bytes()
        if hashlib.sha256(body).hexdigest() != sha:
            raise SystemExit(f"hash mismatch: {name}")
        records = json.loads(body, parse_float=Decimal)
        if not (isinstance(records, list) and all(isinstance(r, dict) for r in records)):
            raise SystemExit(f"{name}: not a list of objects")
        if not all(whole(r.get("task_id")) and whole(r.get("trial")) for r in records):
            raise SystemExit(f"{name}: a task_id or trial is not an integer")
        tasks = tuple(sorted({record["task_id"] for record in records}))
        trials = sorted({record["trial"] for record in records})
        setup = name.removesuffix(".json")
        if TAU_SHAPE.get(setup) != (len(tasks), len(trials)):
            raise SystemExit(f"{name}: not the registered numbers of tasks and trials")
        index = {task: i for i, task in enumerate(tasks)}
        seen: set[tuple[int, int]] = set()
        runs = dict.fromkeys(trials, 0)
        for record in records:
            key = (record["task_id"], record["trial"])
            if key in seen:
                raise SystemExit(f"{name}: task and trial listed twice: {key}")
            seen.add(key)
            if is_pass(record.get("reward")):
                runs[record["trial"]] |= 1 << index[record["task_id"]]
        if len(seen) != len(tasks) * len(trials):
            raise SystemExit(f"{name}: not every task has every trial")
        suites.append(Suite(setup, tasks, tuple(runs[t] for t in trials)))
    if sorted(suite.setup for suite in suites) != sorted(TAU_SHAPE):
        raise SystemExit("the manifest does not name exactly the four registered files")
    return sorted(suites, key=lambda suite: suite.setup)


def splits_tau(setup: str, k: int, count: int) -> list[tuple[tuple[int, ...], ...]]:
    """(old runs, new runs) from one setup's `count` runs, as class A in gate-0."""
    if k == 1:
        return [((b,), (c,)) for b in range(count) for c in range(count) if b != c]
    found: list[tuple[tuple[int, ...], ...]] = []
    for i in range(SPLITS):
        order = gate0.by_hash(range(count), f"{SEED}|T|A|{setup}|k={k}|i={i}|run=")
        found.append((tuple(order[:k]), tuple(order[k : 2 * k])))
    return found


def rows_tau(suite: Suite) -> list[dict[str, Any]]:
    """Classes A and B for one tau-bench setup, on its whole task list."""
    n, count = len(suite.tasks), len(suite.runs)
    mask = (1 << n) - 1
    total = sum(run.bit_count() for run in suite.runs)
    limits: dict[int, int | None] = {}
    for points in LOSSES:
        skipped = total * 100 < 2 * points * count * n
        limits[points] = None if skipped else (points * count * n * (1 << 64) - 1) // (100 * total)
    rows: list[dict[str, Any]] = []
    for k in range(1, count // 2 + 1):
        stakes = stake_sets(n, k)
        same = core.Tally()
        planted = {points: core.Tally() for points, limit in limits.items() if limit is not None}
        for i, (old, new) in enumerate(splits_tau(suite.setup, k, count)):
            base = [suite.runs[r] for r in old]
            same.add(*core.evaluate(base, [suite.runs[r] for r in new], mask, n, stakes, False), 0)
            label = f"{SEED}|T|flip|{suite.setup}|k={k}|i={i}|"
            draws = [
                [int(gate0.digest(f"{label}{task}|run={run}")[:16], 16) for task in suite.tasks]
                for run in new
            ]
            for points, tally in planted.items():
                limit = limits[points]
                flipped = [
                    suite.runs[run] & ~sum(1 << t for t in range(n) if draw[t] <= limit)
                    for run, draw in zip(new, draws, strict=True)
                ]
                tally.add(*core.evaluate(base, flipped, mask, n, stakes, False), 2 * points)
        rows.append(row(same, n, k, part="T", setup=suite.setup, loss=0, set="all"))
        for points, tally in planted.items():
            rows.append(row(tally, n, k, part="T", setup=suite.setup, loss=points, set="all"))
    return rows


# --- output -----------------------------------------------------------------------------


def count(kth: gate0.Data, tau: list[Suite], workers: int) -> tuple[str, str]:
    jobs = [(kth, setup) for setup in gate0.SETUPS]
    if workers > 1:
        with Pool(workers) as pool:
            parts = pool.map(rows_kth, jobs, chunksize=1) + pool.map(rows_tau, tau, chunksize=1)
    else:
        parts = [rows_kth(job) for job in jobs] + [rows_tau(suite) for suite in tau]
    runs = [
        {
            "setup": suite.setup,
            "n": len(suite.tasks),
            "run_totals": [run.bit_count() for run in suite.runs],
        }
        for suite in tau
    ]
    return gate0.lines(r for part in parts for r in part), gate0.lines(runs)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kth", type=Path)
    parser.add_argument("tau", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--kth-manifest", type=Path, default=KTH_MANIFEST)
    parser.add_argument("--tau-manifest", type=Path, default=TAU_MANIFEST)
    args = parser.parse_args(argv)
    kth = gate0.load(args.kth, args.kth_manifest)
    tau = load_tau(args.tau, args.tau_manifest)
    texts = count(kth, tau, args.workers)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in zip(FILES, texts, strict=True):
        (args.out / name).write_text(text, encoding="utf-8")
        print(f"{hashlib.sha256(text.encode('utf-8')).hexdigest()}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
