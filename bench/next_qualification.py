"""Independent confirmation for the locked follow-up. Never starts live collection.

The external custodian must verify prior-use inventories, actual signatures,
publication order, grade provenance and identity aliases. Local pins cannot
authenticate those facts. Exit 2 is a statistical hold, 3 is invalid evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
from itertools import product
from math import log, sqrt
from pathlib import Path
from typing import Any

from pydantic import Field

from bench import centered_confirmation as design
from bench import next_eval, night_eval_stats, paired_pilot, tuned_history, v21_worlds
from bench.centered_compare import transfer
from bench.centered_confirmation import Anchor, Hash, Study
from bench.centered_round import Strict
from bench.centered_worlds import POWER
from bench.next_eval_paths import FINAL, campaigns
from bench.night_eval import digest, runtime
from bench.night_eval_stats import Row
from bench.tuned.archive import write

VERSION = "stable-baseline-confirmation/1"
METHODS = (FINAL, *design.METHODS)


class Inventory(Strict):
    reviewer: Hash
    exclusions: tuple[Hash, ...] = Field(min_length=1)


def local_exclusions() -> set[str]:
    """Cover known task names, historical config IDs, models and rounds."""
    blobs = tuned_history.load()
    ids = {*tuned_history.CELLS, *tuned_history.LABELS, "clinc"}
    for config in json.loads(blobs["configs.json"])["configs"]:
        ids.update((config["id"], config["model"], config["model"].split("/", 1)[-1]))
    for suite in ("agent", "tool"):
        ids.update(blobs[f"{suite}_suite_ids.txt"].decode().splitlines())
    ids.update(transfer()["clinc"].tasks)
    for balanced, controls in ((False, False), (True, False), (True, True)):
        for i in range(paired_pilot.CONNECT + paired_pilot.TASKS):
            ids.add(paired_pilot.public_item(i, balanced=balanced, controls=controls)[0])
    return {sha256(key.encode()).hexdigest() for key in ids}


def review(study: Study, raw: bytes, expected: str, known: set[str]) -> None:
    if sha256(raw).hexdigest() != expected:
        raise ValueError("prior-use inventory differs from external digest")
    inv = Inventory.read_json(raw)
    previous = set(inv.exclusions)
    if (
        inv.reviewer == study.custodian
        or len(previous) != len(inv.exclusions)
        or inv.exclusions != study.exclusions
        or not known.issubset(previous)
    ):
        raise ValueError("incomplete or inconsistent prior-use inventory")
    for panel in study.panels:
        if {study.custodian, inv.reviewer}.intersection(
            {panel.agent, panel.labels, *panel.tasks, *panel.rounds}
        ):
            raise ValueError("reviewer or custodian reused as panel data")


def check_time(anchor: Anchor, registration: str, now: datetime) -> None:
    if (
        anchor.registration != registration
        or anchor.seed_published > now
        or len({registration, anchor.seed, anchor.timestamp_receipt}) != 3
    ):
        raise ValueError("invalid pin, seed or publication date")


def specs() -> list[Row]:
    plan = []
    for n, m in design.DESIGNS:
        for idx in range(design.PANEL_COUNT):
            for shape, target in v21_worlds.SHAPES.items():
                plan.append(
                    dict(source=f"external{idx}", index=idx, n=n, m=m, shape=shape, target=target)
                )
        for d, shape, target in v21_worlds.grid(n, m):
            plan.append(dict(source=d.cell, index=None, n=n, m=m, shape=shape, target=target))
        plan.append(
            dict(source="persistent", index=None, n=n, m=m, shape="heterogeneous", target=None)
        )
    for item in plan:
        independent = item["index"] is None
        item.update(
            study="confirmation",
            stage="independent" if independent else "panel",
            layout="independent" if independent else "whole_round_bootstrap",
            reps=design.REPS,
            full_agentstats=True,
        )
    if (
        len(plan) != design.COST_CELLS
        or len({digest(item) for item in plan}) != len(plan)
        or sum(x["index"] is not None for x in plan) != design.POWER_CELLS
        or 2 * sum(x["target"] is None for x in plan) != design.TAILS
    ):
        raise ValueError("unexpected confirmation grid")
    return plan


def registration(study: Study, raw: bytes, expected: str) -> Row:
    review(study, raw, expected, local_exclusions())
    pins = next_eval.fingerprints(METHODS)
    for path in (Path(__file__), Path(paired_pilot.__file__)):
        pins["bench/" + path.name] = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    protocol = dict(
        version=VERSION,
        inventory=expected,
        study=study.model_dump(),
        runtime=runtime(),
        sources=pins,
        policies=next_eval.policies(METHODS),
        batch=next_eval.BATCH,
        methods=list(METHODS),
        candidates=[FINAL],
        cells=specs(),
        alpha=[design.POWER_ALPHA, design.COST_ALPHA, design.ERROR_ALPHA],
        families=[design.CONTRASTS, design.COST_CELLS, design.TAILS],
        mean_limit=20,
        maximum=41,
        noninferiority=0.01,
        endpoints=list(POWER),
        seed="independent public seed after registration, using next_eval_paths.stream",
        eligible_for_ci=False,
    )
    return dict(protocol=protocol, registration=digest(protocol))


def assess(row: Row, protocol: Row) -> Row:
    """Check matched counts and infer the bounds from the raw tables only."""
    next_eval.validate(row, protocol)
    n = row["reps"]
    target = row["target"]
    costs = {
        k: night_eval_stats.costs(x["launch_hist"], k, None) for k, x in row["methods"].items()
    }
    chosen = row["methods"][FINAL]
    upper = costs[FINAL]["mean"] + 38 * sqrt(log(design.COST_CELLS / design.COST_ALPHA) / (2 * n))
    failed = ["cost"] if upper > 20 else []
    errors: Row = {}
    lower: Row = {}
    correct: Row = {}
    if target is None:
        for k, den in zip(
            ("PASS", "BLOCK"), (40, 40) if row["n"] == 100 else (72, 50), strict=True
        ):
            errors[k] = chosen[k] / n + sqrt(log(design.TAILS / design.ERROR_ALPHA) / (2 * n))
            if errors[k] > 1 / den:
                failed.append(k)
    else:
        correct = {m: night_eval_stats.counts(row, m)[target + 1] for m in METHODS}
        if row["index"] is not None:
            for name in design.METHODS:
                lower[name] = design.lower((correct[FINAL] - correct[name]) / n, n)
                if name in ("K10", "v7", "v7_20") and lower[name] <= -0.01:
                    failed.append(name)
    return dict(
        costs=costs,
        cost_upper=upper,
        lower=lower,
        correct=correct,
        error_upper=errors,
        failed=failed,
    )


def summarize(rows: list[Row], protocol: Row) -> Row:
    if (
        len(rows) != design.COST_CELLS
        or protocol["cells"] != specs()
        or len({r["draw_sha256"] for r in rows}) != len(rows)
    ):
        raise ValueError("missing or repeated confirmation cells")
    table = []
    for spec, raw in zip(protocol["cells"], rows, strict=True):
        if set(raw) != {*spec, "methods", "joint", "draw_sha256", "scalar_checks"} or digest(
            {k: raw[k] for k in spec}
        ) != digest(spec):
            raise ValueError("unexpected workload or order")
        table.append(raw | assess(raw, protocol))
    failed = [i for i, r in enumerate(table) if r["failed"]]
    gains: Row = {}
    for shape, method in product(POWER, ("K10", "Tango")):
        subset = [r["correct"] for r in table if r["index"] is not None and r["shape"] == shape]
        n = len(subset) * design.REPS
        delta = sum(x[FINAL] - x[method] for x in subset)
        gains.setdefault(method, {})[shape] = design.lower(delta / n, n)
    return dict(
        rows=table,
        failed_cells=failed,
        statistics_clear=not failed,
        endpoint_lower=gains,
        pooled_endpoint_lead={k: not failed and min(v.values()) > 0 for k, v in gains.items()},
        every_primary_cell_lead={
            k: not failed
            and all(
                r["lower"][k] > 0 for r in table if r["index"] is not None and r["shape"] in POWER
            )
            for k in gains
        },
        eligible_for_ci=False,
        live_authorized=False,
        external_review_required=True,
    )


def work(spec: Row, *, data: list[Any], seed: str) -> Row:
    array = None if spec["index"] is None else data[spec["index"]][:, :, : spec["n"]]
    return campaigns(spec, array, mode=VERSION, seed=seed, methods=METHODS, candidates=(FINAL,))


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=Path)
    cli.add_argument("--inventory", type=Path, required=True)
    cli.add_argument("--inventory-sha256", required=True)
    cli.add_argument("--anchor", type=Path)
    cli.add_argument("--labels", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.exists() or args.out.is_symlink() or bool(args.anchor) != bool(args.labels):
        cli.error("use fresh output and supply either both anchor and labels or neither")
    try:

        def read_pin() -> tuple[Study, Row]:
            study = Study.read_json(args.study.read_bytes())
            return study, registration(study, args.inventory.read_bytes(), args.inventory_sha256)

        study, pin = read_pin()
        if not args.anchor:
            write(args.out, pin)
            return 0
        anchor = Anchor.read_json(args.anchor.read_bytes())
        check_time(anchor, pin["registration"], datetime.now(UTC))
        data = design.load_labels(study, args.labels)
        score = partial(work, data=data, seed=anchor.seed)
        cells = pin["protocol"]["cells"]
        if args.jobs == 1:
            rows = list(map(score, cells))
        else:
            with ProcessPoolExecutor(max_workers=args.jobs) as pool:
                rows = list(pool.map(score, cells))
        if read_pin()[1] != pin or Anchor.read_json(args.anchor.read_bytes()) != anchor:
            raise ValueError("registration or anchor changed")
        report = summarize(rows, pin["protocol"])
        write(args.out, dict(**pin, anchor=anchor.model_dump(mode="json"), **report))
        return 0 if report["statistics_clear"] and report["pooled_endpoint_lead"]["K10"] else 2
    except (ArithmeticError, OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(f"Invalid confirmation evidence ({type(exc).__name__}). Hold.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
