"""Locked, matched-budget comparison on archived low-disagreement tool rounds."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from math import log, sqrt
from pathlib import Path
from typing import Any

from arci.change_tuned import build_rule
from bench.bellman_compare import Batch, cost_summary, score_batch
from bench.sparse_arrays import CONDITIONS, DESIGNS, HORIZON, Design, reps, verify
from bench.tuned.archive import digest, read, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.worlds import Scenario

METHODS = ("sparse", "bellman", "agentstats")
TARGETS = {"unchanged": "PASS", "loss_2m": "BLOCK"}
LOCKS = {k: Path(__file__).with_name(f"{k}_lock.json") for k in METHODS[:2]}


def _score(
    item: tuple[Design, Path, str, dict[str, dict[str, str]]],
) -> dict[str, dict[str, Any]]:
    d, directory, stage, locks = item
    tasks = tuple(f"task-{i}" for i in range(d.tasks))
    manifest = read(directory / "manifest.json")["scenarios"]
    rows: dict[str, dict[str, Any]] = {}
    for method in METHODS[:2]:
        rule = build_rule(
            "history",
            tasks,
            HORIZON,
            margin=str(d.margin),
            sparse=method == "sparse",
            bellman=method == "bellman",
        )
        rule.check_plan()
        policy = locks[method][f"{d.tasks}:{d.points}"]
        for condition in CONDITIONS:
            name = f"{d.name}-{condition}"
            meta = manifest[name]
            loss = {
                "unchanged": Fraction(0),
                "boundary": d.margin,
                "loss_2m": 2 * d.margin,
                "incident": Fraction(str(meta["pass_rate"])) * Fraction(2, 25),
            }[condition]
            scenario = Scenario("primary", d.tasks, d.margin, loss)
            n = reps(stage, condition)
            batch = Batch(
                scenario,
                directory / f"{name}.npz",
                meta["file_sha256"],
                policy,
                n,
                0,
                n,
            )
            counts = score_batch(batch, rule)
            if counts.stops.total() != n:
                raise ValueError("incomplete ARCI evaluation")
            row = rows.setdefault(
                name,
                dict(
                    disagreement=meta["disagreement"],
                    expected_loss=float(loss),
                    condition=condition,
                ),
            )
            local = cost_summary(scenario, method, counts.local)
            local.update(
                raw_crossings=dict(counts.crossings),
                stop_reasons=dict(counts.stops),
                mean_limit_met=counts.local.total_cost <= 20 * n,
                above_20=sum(k for cost, k in counts.local.launches.items() if cost > 20) / n,
            )
            reference = cost_summary(scenario, "agentstats", counts.external)
            # Both local methods have paired counts against agentstats. Save the
            # comparator's paired counts against Sparse only.
            if method == "sparse":
                row["agentstats"] = reference
            elif reference["verdicts"] != row["agentstats"]["verdicts"]:
                raise ValueError("comparator labels changed")
            row[method] = local
    return rows


def summarize(rows: dict[str, dict[str, Any]], stage: str) -> dict[str, Any]:
    if set(rows) != {f"{d.name}-{c}" for d in DESIGNS for c in CONDITIONS}:
        raise ValueError("incomplete grid")
    primary: dict[str, Any] = {}
    met = True
    for condition, target in TARGETS.items():
        selected = [rows[f"{d.name}-{condition}"] for d in DESIGNS]
        n = reps(stage, condition)
        total = n * len(selected)
        for row in selected:
            if any(row[k]["n"] != n or sum(row[k]["verdicts"].values()) != n for k in METHODS):
                raise ValueError("wrong number of campaigns")
        power = {k: sum(row[k]["verdicts"][target] for row in selected) / total for k in METHODS}
        costs = {
            k: sum(row[k]["mean_launches"] for row in selected) / len(selected) for k in METHODS
        }
        wins = sum(row["sparse"]["paired_wins"] for row in selected)
        losses = sum(row["sparse"]["paired_losses"] for row in selected)
        deltas = [
            (row["sparse"]["verdicts"][target] - row["agentstats"]["verdicts"][target])
            for row in selected
        ]
        if sum(deltas) != wins - losses:
            raise ValueError("paired counts disagree with outcomes")
        gain = (wins - losses) / total
        lower = gain - sqrt(2 * log(40) / total)
        within = all(
            row["sparse"]["mean_limit_met"] and row["sparse"]["max_launches"] <= 41
            for row in selected
        )
        primary[target] = dict(
            power=power,
            mean_launches=costs,
            power_budget_met=within,
            gain=gain,
            lower95=lower,
            paired_wins=wins,
            paired_losses=losses,
            ahead=sum(x > 0 for x in deltas),
            tied=deltas.count(0),
            behind=sum(x < 0 for x in deltas),
            worst_gain=min(deltas) / n,
        )
        met &= within and lower > 0
    return dict(
        status=("met" if met else "missed") if stage == "confirm" else "development",
        endpoints=primary,
        max_mean_launches_all_conditions=max(
            row["sparse"]["mean_launches"] for row in rows.values()
        ),
        maximum_launches=max(row["sparse"]["max_launches"] for row in rows.values()),
    )


def compare(directory: Path, stage: str, jobs: int) -> dict[str, Any]:
    if jobs < 1:
        raise ValueError("jobs must be positive")
    manifest = directory / "manifest.json"
    before = digest(manifest)
    total = verify(directory, stage)
    locks = {name: read(path) for name, path in LOCKS.items()}
    for table in locks.values():
        if set(table) != {f"{d.tasks}:{d.points}" for d in DESIGNS}:
            raise ValueError("unexpected policy lock")
    items = [(d, directory, stage, locks) for d in DESIGNS]
    with ProcessPoolExecutor(max_workers=min(jobs, len(items))) as pool:
        rows = {name: r for part in pool.map(_score, items) for name, r in part.items()}
    if digest(manifest) != before:
        raise ValueError("manifest changed during scoring")
    return dict(
        stage=stage,
        comparator=COMPARATOR,
        paired_draws=total,
        manifest_sha256=before,
        policies=locks,
        primary=summarize(rows, stage),
        scenarios=rows,
        scope="Independent resampling streams per design conditional on 32 historical rounds. "
        "Historical within-round dependence may violate the independent-pair assumptions.",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--stage", choices=("dev", "confirm"), required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("--out must be new")
    try:
        result = compare(args.input, args.stage, args.jobs)
        write(args.out, result)
        print(result["paired_draws"], "paired draws", result["primary"])
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
