"""Post-score audit of every primary window and exploratory timing of lost decisions.

Run from the repo root with the scored shards in runs/ledger. The registered
projector uses transition tables. This checker applies the constraint directly
in chronological order and uses an independent prefix scan over actual charges.
It never creates a shard and never chooses a policy or changes a study gate.
"""

from __future__ import annotations

import json
import sys
from hashlib import sha256
from importlib import import_module
from itertools import groupby
from typing import Any

from bench import ledger_study as study
from bench.ledger_bounds import SEED, STREAMS, Row, match, require, roster


def windows(cost: Any) -> int:
    """Maximum excess over 20 times length, including a zero-length reference."""
    np = import_module("numpy")
    require(cost.ndim == 2 and cost.dtype.kind in "iu" and bool(cost.size), "cost matrix")
    require(bool(((cost >= 3) & (cost <= 41) & (cost % 2 == 1)).all()), "charge")
    prefix = np.cumsum(cost.astype(np.int64) - 20, axis=1)
    require(bool((prefix <= 0).all()), "empty-start overspend")
    excess = int((prefix - np.minimum.accumulate(prefix, axis=1)).max())
    require(excess <= 60, "window overspend")
    return excess


def chronology(tape: Any, order: Any) -> tuple[Any, Any]:
    """Return charges and observed decisions in time order, not in roster order."""
    np = import_module("numpy")
    n, width = order.shape
    require(tape.shape == (n, width, 5), "shape")
    require(bool((np.sort(order, axis=1) == np.arange(width)).all()), "order")
    rows = np.arange(n)
    cash = np.zeros(n, dtype=np.int64)
    costs = np.empty_like(order)
    codes = np.empty_like(order)
    for pos in range(width):
        demand = tape[rows, order[:, pos], 0]
        code = tape[rows, order[:, pos], 1]
        require(bool(((demand >= 3) & (demand <= 41) & (demand % 2 == 1)).all()), "demand")
        require(bool((code <= 3).all()), "verdict")
        # Largest affordable odd charge, including discovery. Demand is already <= 41.
        paid = np.minimum(demand, 20 + cash - (cash % 2 == 0))
        seen = np.where(paid == demand, code, 1)
        cash = np.minimum(cash + 20 - paid, np.where(seen == 3, cash, 60))
        require(bool((cash >= 0).all()), "negative credit")
        costs[:, pos] = paid
        codes[:, pos] = seen
    return costs, codes


def audit() -> Row:
    np = import_module("numpy")
    doc, seed = study.identity(False)
    require(seed == SEED, "seed")
    root = study.ROOT / "runs" / "ledger" / "scored" / seed
    report = study.read(root / "results.json")
    require(report["registration"] == doc["registration"] and report["seed"] == seed, "identity")
    grid = roster()
    result: Row = {}
    h = sha256()
    for name, jobs in groupby(study.jobs(doc, seed, root), key=lambda x: x.section):
        width, n = len(grid[name]), STREAMS[name]
        summary = report["results"][name]
        tape = np.zeros((n, width, 5), dtype=np.uint8)
        for job in jobs:
            body = study.unpack(job)
            h.update(bytes.fromhex(job.seed))
            h.update(body)
            tape[job.offset : job.offset + job.count, job.index] = np.frombuffer(
                body, dtype=np.uint8
            ).reshape(job.count, 5)
        targets = np.array([r["target"] + 1 if r["target"] else -1 for r in grid[name]])
        key = int(study.digest(["order", seed, name]), 16)
        rng = np.random.Generator(np.random.PCG64(key))
        hist = np.zeros((width, 42), dtype=np.int64)
        counts = np.zeros((width, 4), dtype=np.int64)
        lost = np.zeros(width, dtype=np.int64)
        cuts = lost.copy()
        wins = lost.copy()
        losses = lost.copy()
        worst = peak = 0
        for start in range(0, n, 2000):
            block = tape[start : start + 2000]
            perm = rng.permuted(np.tile(np.arange(width), (len(block), 1)), axis=1)
            cost, seen = chronology(block, perm)
            worst = max(worst, windows(cost))
            peak = max(peak, int(cost.max()))
            original = block[np.arange(len(block))[:, None], perm]
            cut = original[:, :, 0] > cost
            cuts += cut.sum(0)
            lost += (cut & (original[:, :, 1] == targets[perm])).sum(0)
            mapped = np.empty_like(seen)
            mapped[np.arange(len(block))[:, None], perm] = seen
            correct = mapped == targets
            other = block[:, :, 4] == targets
            wins += (correct & ~other).sum(0)
            losses += (other & ~correct).sum(0)
            for values, totals in ((cost, hist), (seen, counts)):
                bins = totals.shape[1]
                totals += np.bincount(
                    (perm * bins + values).ravel(), minlength=width * bins
                ).reshape(width, bins)
        for i, cell in enumerate(summary["cells"]):
            match(cell["hist"], hist[i].tolist(), "charges")
            match(cell["counts"], counts[i].tolist(), "verdicts")
            if name == "historical":
                match(cell["guard"]["wins"], int(wins[i]), "paired wins")
                match(cell["guard"]["losses"], int(losses[i]), "paired losses")
        if "all" in summary["groups"]:
            group = summary["groups"]["all"]
            match(group["apex"]["correct"] - group["ledger"]["correct"], int(lost.sum()), "lost")
        result[name] = dict(
            campaigns=n * width,
            windows=n * width * (width + 1) // 2,
            worst_excess=worst,
            max_charge=peak,
            cut=int(cuts.sum()),
            lost_correct=int(lost.sum()),
            lost_correct_by_position={str(k): int(lost[:k].sum()) for k in (1, 5, 20, 100)},
        )
    match(h.hexdigest(), report["tapes"], "tape hash")
    require(result.keys() == grid.keys(), "incomplete cohorts")
    return dict(registration=doc["registration"], tapes=h.hexdigest(), primary=result)


if __name__ == "__main__":
    try:
        print(json.dumps(audit(), sort_keys=True))
    except (ValueError, KeyError, OSError, TypeError, ArithmeticError, ImportError) as exc:
        print("Window audit failed.", exc, file=sys.stderr)
        raise SystemExit(3) from exc
