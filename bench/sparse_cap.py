"""Exploratory budget check after the disjoint replay. Fixed before drawing.

Keep Sparse's 20-round registration and score an additional external
31-launch limit on exactly 100 tasks at 2 points. Truncate at 15 complete
rounds. Each design pairs unchanged and planted loss on 5,000 new draws
of the original 32 historical rounds. No retuning, cap search or pooling
with any earlier results. Task ranks 401 through 500 are new to this series.
"""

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
from bench.sparse_arrays import HORIZON, Design, labels
from bench.sparse_disjoint import CODES, TARGETS
from bench.sparse_guard import BENCH, registered, replay
from bench.tuned.archive import read, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.fast_validator import evaluate
from bench.tuned.worlds import Round, Scenario
from bench.tuned_history import COMMIT, DIGEST, History, history, load

VERSION = "arci-sparse-cap-1"
FIRST = (1, 201, 401)
REPS = 5000
MAX_LAUNCHES = 31
LIMIT = (MAX_LAUNCHES - 1) // 2
METHODS = ("sparse", "sparse_cap31")


def score(item: tuple[Design, History, int, str]) -> dict[str, Any]:
    d, source, first, expected = item
    window = slice(first - 1, first - 1 + d.tasks)
    panel = History(source.tasks[window], [Round(a[window], b[window]) for a, b in source.rounds])
    rule = registered(panel.tasks, d.points, expected)
    seed = sha256(f"{VERSION}|{d.name}|{first}".encode("ascii")).hexdigest()
    np = import_module("numpy")
    bits = "".join(a + b for a, b in panel.rounds).encode("ascii")
    table = np.frombuffer(bits, dtype=np.uint8).reshape(-1, d.tasks) == 49
    rng = np.random.Generator(np.random.PCG64(int(seed, 16)))
    uniforms = rng.random((REPS, HORIZON, d.tasks + 3))
    rows: dict[str, Any] = {}
    for condition, target in TARGETS.items():
        old, new = labels(table, uniforms, float(2 * d.margin / panel.pass_rate), condition)
        codes = evaluate(old[:, :10], new[:, :10], d.margin)
        scenario = Scenario(
            "primary", d.tasks, d.margin, Fraction(0) if condition == "unchanged" else 2 * d.margin
        )
        full, limited = Counts(), Counts()
        for loss, gain, base, code in zip(
            (old & ~new).sum(axis=2).tolist(),
            (~old & new).sum(axis=2).tolist(),
            old.sum(axis=2).tolist(),
            codes.tolist(),
            strict=True,
        ):
            state = replay(rule, zip(loss, gain, base, strict=True))
            full.add(scenario, state.verdict, state.round, "terminal", CODES[code])
            # All earlier verdicts must have been unresolved. No new stake choice.
            truncated = state.round > LIMIT
            limited.add(
                scenario,
                Verdict.INCONCLUSIVE if truncated else state.verdict,
                min(state.round, LIMIT),
                "budget" if truncated else "terminal",
                CODES[code],
            )
        row: dict[str, Any] = dict(
            task_ranks=[first, first + d.tasks - 1],
            target=target,
            policy=rule.stake,
            seed_sha256=seed,
            tasks_sha256=sha256("".join(f"{x}\n" for x in panel.tasks).encode()).hexdigest(),
            draw_sha256=sha256(old | (new.astype(np.uint8) << 1)).hexdigest(),
            disagreement=float(panel.differ),
            expected_loss=float(scenario.loss),
            truncated=limited.stops["budget"],
            agentstats=cost_summary(scenario, "agentstats", full.external),
        )
        # The comparator's own win/loss counts depend on which Sparse run is paired.
        for field in ("paired_wins", "paired_losses"):
            del row["agentstats"][field]
        for method, counts in zip(METHODS, (full, limited), strict=True):
            local = counts.local
            summary = cost_summary(scenario, method, local)
            delta = local.wins - local.losses
            if local.outcomes.total() != REPS or (
                delta != local.outcomes[target] - full.external.outcomes[target]
            ):
                raise ValueError("incomplete or inconsistent paired replay")
            summary.update(
                gain=delta / REPS,
                paired_ties=REPS - local.wins - local.losses,
                mean_limit_met=local.total_cost <= 20 * REPS,
            )
            row[method] = summary
        rows[f"{d.name}-rank{first}-{condition}"] = row
    return rows


def summarize(rows: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for target in TARGETS.values():
        selected = [r for r in rows.values() if r["target"] == target]
        if len(selected) != 6:
            raise ValueError("missing design")
        result[target] = dict(
            power={
                k: sum(r[k]["verdicts"][target] for r in selected) / (6 * REPS)
                for k in (*METHODS, "agentstats")
            },
            mean_launches={k: mean(r[k]["mean_launches"] for r in selected) for k in METHODS},
            comparisons={
                k: dict(
                    gain=mean(r[k]["gain"] for r in selected),
                    ahead=sum(r[k]["gain"] > 0 for r in selected),
                    tied=sum(r[k]["gain"] == 0 for r in selected),
                    behind=sum(r[k]["gain"] < 0 for r in selected),
                    mean_limit_misses=sum(not r[k]["mean_limit_met"] for r in selected),
                )
                for k in METHODS
            },
        )
    return result


def run(jobs: int) -> dict[str, Any]:
    if not 1 <= jobs <= 3:
        raise ValueError("choose 1 to 3 workers")
    blobs = load()
    expected = read(BENCH / "sparse_lock.json")["100:2"]
    sources = {c: history(blobs, c) for c in ("oa-tool", "an-tool")}
    items = [(Design(c, 100, 2), s, first, expected) for c, s in sources.items() for first in FIRST]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        rows = {k: r for part in pool.map(score, items) for k, r in part.items()}
    return dict(
        version=VERSION,
        comparator=COMPARATOR,
        historical_commit=COMMIT,
        input_inventory_sha256=DIGEST,
        registered_rounds=HORIZON,
        external_launch_limit=MAX_LAUNCHES,
        rng="PCG64 float64 seeded by SHA-256 big-endian per design and first rank",
        numpy=import_module("numpy").__version__,
        scope=__doc__,
        paired_draws=len(rows) * REPS,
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
    print(result["paired_draws"], "budget sensitivity draws", result["endpoints"])


if __name__ == "__main__":
    main()
