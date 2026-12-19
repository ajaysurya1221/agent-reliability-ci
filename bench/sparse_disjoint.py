"""Disjoint task IDs from the same recorded tool rounds, fixed Sparse policy only."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from statistics import mean
from typing import Any

from arci.schema import Verdict
from bench.bellman_compare import Counts, cost_summary
from bench.sparse_arrays import DESIGNS, HORIZON, Design, labels
from bench.sparse_guard import BENCH, registered, replay
from bench.tuned.archive import read, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.fast_validator import evaluate
from bench.tuned.worlds import Round, Scenario
from bench.tuned_history import COMMIT, DIGEST, History, history, load

VERSION = "arci-sparse-disjoint-1"
REPS = 2000
TARGETS = {"unchanged": "PASS", "loss_2m": "BLOCK"}
CODES = {1: Verdict.PASS, -1: Verdict.BLOCK, 0: Verdict.INCONCLUSIVE}


def subset(panel: History, n: int) -> History:
    """Ranks are one-based and include both endpoints of the interval."""
    if n not in (100, 200) or len(panel.tasks) < 200 + n:
        raise ValueError("need 100 or 200 tasks after skipping the first 200")
    window = slice(200, 200 + n)
    return History(panel.tasks[window], [Round(a[window], b[window]) for a, b in panel.rounds])


def seed(d: Design) -> str:
    return sha256(f"{VERSION}|{d.name}".encode("ascii")).hexdigest()


def score(item: tuple[Design, History, str]) -> dict[str, Any]:
    d, panel, expected = item
    rule = registered(panel.tasks, d.points, expected)
    np = import_module("numpy")
    bits = "".join(a + b for a, b in panel.rounds).encode("ascii")
    table = np.frombuffer(bits, dtype=np.uint8).reshape(-1, d.tasks) == 49
    rng = np.random.Generator(np.random.PCG64(int(seed(d), 16)))
    uniforms = rng.random((REPS, HORIZON, d.tasks + 3))
    flip = float(2 * d.margin / panel.pass_rate)
    rows: dict[str, Any] = {}
    for condition, target in TARGETS.items():
        old, new = labels(table, uniforms, flip, condition)
        codes = evaluate(old[:, :10], new[:, :10], d.margin)
        s = Scenario(
            "primary", d.tasks, d.margin, Fraction(0) if condition == "unchanged" else 2 * d.margin
        )
        counts = Counts()
        for loss, gain, base, code in zip(
            (old & ~new).sum(axis=2).tolist(),
            (~old & new).sum(axis=2).tolist(),
            old.sum(axis=2).tolist(),
            codes.tolist(),
            strict=True,
        ):
            state = replay(rule, zip(loss, gain, base, strict=True))
            counts.add(s, state.verdict, state.round, "terminal", CODES[code])
        local, reference = counts.local, counts.external
        if local.outcomes.total() != REPS or reference.outcomes.total() != REPS:
            raise ValueError("incomplete paired replay")
        gain_count = local.wins - local.losses
        if gain_count != local.outcomes[target] - reference.outcomes[target]:
            raise ValueError("paired counts inconsistent")
        rows[f"{d.name}-{condition}"] = dict(
            policy=rule.stake,
            seed_sha256=seed(d),
            task_ranks=[201, 200 + d.tasks],
            tasks_sha256=sha256("".join(f"{x}\n" for x in panel.tasks).encode()).hexdigest(),
            draw_sha256=sha256(old | (new.astype(np.uint8) << 1)).hexdigest(),
            disagreement=float(panel.differ),
            expected_loss=float(s.loss),
            target=target,
            gain=gain_count / REPS,
            paired_ties=REPS - local.wins - local.losses,
            mean_limit_met=local.total_cost <= 20 * REPS,
            sparse=cost_summary(s, "sparse", local),
            agentstats=cost_summary(s, "agentstats", reference),
        )
    return rows


def summarize(rows: dict[str, Any]) -> dict[str, Any]:
    if set(rows) != {f"{d.name}-{c}" for d in DESIGNS for c in TARGETS}:
        raise ValueError("incomplete disjoint grid")
    results: dict[str, Any] = {}
    for c, target in TARGETS.items():
        selected = [rows[f"{d.name}-{c}"] for d in DESIGNS]
        results[target] = dict(
            power={
                k: sum(r[k]["verdicts"][target] for r in selected) / (len(selected) * REPS)
                for k in ("sparse", "agentstats")
            },
            gain=mean(r["gain"] for r in selected),
            ahead=sum(r["gain"] > 0 for r in selected),
            tied=sum(r["gain"] == 0 for r in selected),
            behind=sum(r["gain"] < 0 for r in selected),
            sparse_mean_launches=mean(r["sparse"]["mean_launches"] for r in selected),
            mean_limit_misses=sum(not r["mean_limit_met"] for r in selected),
        )
    return results


def run(jobs: int) -> dict[str, Any]:
    if not 1 <= jobs <= 3:
        raise ValueError("choose 1 to 3 workers")
    blobs = load()
    panels = {cell: history(blobs, cell) for cell in ("oa-tool", "an-tool")}
    locks = read(BENCH / "sparse_lock.json")
    items = [(d, subset(panels[d.cell], d.tasks), locks[f"{d.tasks}:{d.points}"]) for d in DESIGNS]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        rows = {k: r for part in pool.map(score, items) for k, r in part.items()}
    return dict(
        version=VERSION,
        comparator=COMPARATOR,
        historical_commit=COMMIT,
        input_inventory_sha256=DIGEST,
        policy_tables=locks,
        rng="PCG64 float64 seeded per design by SHA-256 big-endian integer",
        numpy=import_module("numpy").__version__,
        scope="Disjoint task ranks, same historical rounds. Descriptive only. "
        "Independent of the primary resampling streams. No pooling or policy selection.",
        paired_draws=REPS * len(rows),
        endpoints=summarize(rows),
        scenarios=rows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("--out must be new")
    result = run(args.jobs)
    write(args.out, result)
    print(result["paired_draws"], "disjoint task replays", result["endpoints"])


if __name__ == "__main__":
    main()
