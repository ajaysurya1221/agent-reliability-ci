"""Recheck both stable-baseline studies and report prespecified comparisons.

With no arguments, recompute statistics from the packed raw counts. With --replay,
also rescore the original random streams and compare every report field. Neither
mode turns historical panels into independent confirmation.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from typing import Any

from bench import next_best
from bench.next_choice import select
from bench.next_eval import evaluate, verify_report
from bench.next_eval_paths import BASE, FINAL
from bench.night_eval import digest
from bench.night_select import validate
from bench.night_summary import ENDPOINTS, TARGETS, cell, pack
from bench.tuned.archive import read, write

Row = dict[str, Any]
HERE = next_best.SELECTION.parent
GROUPS = (
    "primary",
    "transfer",
    "challenge",
    "synthetic",
    "primary/no_swap",
    "transfer/no_swap",
    "challenge/intermittent",
    "challenge/endpoint/mixed1",
    "challenge/endpoint/mixed2",
    *TARGETS,
)
GUARDS = ("K10", "v7", "v7_20")


def unpack(path: Path) -> Row:
    if path.suffix != ".gz":
        return read(path)
    return json.loads(gzip.decompress(path.read_bytes()))


def verify_inputs(dev: Row, scored: Row, selection: Row) -> None:
    """Check the link across registrations independently of derived statistics."""
    validate(dev)
    validate(scored)
    a, b = dev["protocol"], scored["protocol"]
    if (
        digest(selection) != next_best.LOCK
        or selection["registration"] != dev["registration"]
        or selection["report"] != dev["report_sha256"]
        or selection["seed"] != dev["seed"]
        or a["mode"] != "development"
        or b["mode"] != "post_lock"
        or b["candidates"] != [FINAL]
        or a["panels"] != b["panels"]
        or a["runtime"] != b["runtime"]
        or any(b["sources"].get(k) != v for k, v in a["sources"].items())
        or len(dev["rows"]) != 1084
        or len(scored["rows"]) != 1084
        or dev["seed"] == scored["seed"]
        or {r["draw_sha256"] for r in dev["rows"]} & {r["draw_sha256"] for r in scored["rows"]}
    ):
        raise ValueError("expected two distinct studies of the same registered methods")
    for key, chosen in selection["designs"].items():
        if a["policies"][chosen["pick"]][key] != b["policies"][FINAL][key]:
            raise ValueError("different policy after selection")


def power(group: Row) -> Row:
    return dict(
        draws=group["reps"],
        cells=group["cells"],
        methods={
            m: {k: x[k] for k in ("accuracy", "mean", "p95", "above20", "maximum", "cost_misses")}
            for m, x in group["metrics"].items()
        },
        paired={
            m: {k: x[k] for k in ("delta", "lower", "superior", "noninferior")}
            for m, x in group["paired"][FINAL].items()
        },
    )


def descriptive(rows: list[Row]) -> Row:
    """Post-hoc stress tabulation. No new inference on these pools."""
    if any(r["target"] is None for r in rows):
        raise ValueError("the exact boundary has no power target")
    draws = sum(r["reps"] for r in rows)
    return dict(
        cells=len(rows),
        draws=draws,
        accuracy={
            k: sum(r["metrics"][k]["correct"] for r in rows) / draws for k in rows[0]["methods"]
        },
        mean_launches=sum(r["metrics"][FINAL]["mean"] * r["reps"] for r in rows) / draws,
        negative_gaps=sum(r["paired"][FINAL]["K10"]["delta"] < 0 for r in rows),
    )


def summary(dev: Row, scored: Row, selection: Row) -> Row:
    verify_inputs(dev, scored, selection)
    groups = {k: power(scored["breakdown"][k]) for k in GROUPS}
    rows: list[Row] = scored["rows"]
    stress = [r for r in rows if r["study"] == "stress" and r["target"] is not None]
    if len(stress) != 432:
        raise ValueError("missing near-margin stress results")
    for stage in ("primary", "transfer"):
        for layout in ("taskwise", "whole_round", "mixture50"):
            key = f"stress/{stage}/{layout}"
            groups[key] = power(scored["breakdown"][key])
    independent = [r for r in rows if r["layout"] in ("independent", "taskwise")]
    panel = [r for r in rows if r["layout"] == "whole_round_bootstrap"]
    overview = scored["overview"][FINAL]
    misses = [cell(r) for r in independent if not r["metrics"][FINAL]["within_error_limits"]]
    if len(misses) != overview["wrong_upper_failures"]:
        raise ValueError("wrong-direction diagnostics differ")
    costs = {}
    for method in scored["protocol"]["methods"]:
        high: Row = max(rows, key=lambda r: r["metrics"][method]["upper"])
        peak: Row = max(rows, key=lambda r: r["metrics"][method]["mean"])
        c = [r["metrics"][method] for r in rows]
        costs[method] = dict(
            max_mean=peak["metrics"][method]["mean"],
            max_mean_cell=cell(peak),
            max_upper=high["metrics"][method]["upper"],
            max_upper_cell=cell(high),
            upper_misses=sum(not x["budget_clear"] for x in c),
            mean_misses=sum(x["mean"] > 20 for x in c),
            lower_misses=sum(x["lower"] > 20 for x in c),
            max_launches=max(x["maximum"] for x in c),
        )
    leads = {
        m: {
            stage: all(groups[f"{stage}/endpoint/{k}"]["paired"][m]["superior"] for k in ENDPOINTS)
            for stage in ("primary", "transfer")
        }
        for m in ("K10", "Tango", BASE)
    }
    guard = {}
    for other in GUARDS:
        entries = [(r["paired"][FINAL][other], r) for r in panel]
        gap, worst = min(entries, key=lambda pair: pair[0]["delta"])
        failed = [r for pair, r in entries if not pair["noninferior"]]
        adverse = sum(pair["delta"] < -0.01 for pair, _ in entries)
        if len(failed) != overview["panel_noninferiority_misses"][other]:
            raise ValueError("panel guard differs")
        guard[other] = dict(
            worst_delta=gap["delta"],
            worst_cell=cell(worst),
            worst_lower=gap["lower"],
            misses=len(failed),
            observed_deficits_over_one_point=adverse,
            by_stage=dict(Counter(r["stage"] for r in failed)),
            supported_leads=sum(pair["superior"] for pair, _ in entries),
            negative_gaps=sum(pair["delta"] < 0 for pair, _ in entries),
            failures=[
                dict(
                    cell=cell(r),
                    gap=r["paired"][FINAL][other]["delta"],
                    lower=r["paired"][FINAL][other]["lower"],
                )
                for r in failed
            ],
        )
    return dict(
        eligible_for_ci=False,
        scope="Historical panel sensitivity and Monte Carlo uncertainty only.",
        selection=digest(selection),
        development=dev["report_sha256"],
        report=scored["report_sha256"],
        registration=scored["registration"],
        seed=scored["seed"],
        cells=len(rows),
        draws=scored["draws"],
        groups=groups,
        scalar_checks=scored["scalar_checks"],
        costs=costs,
        descriptive_stress=dict(
            all=descriptive(stress),
            by_shape={
                shape: descriptive([r for r in stress if r["shape"] == shape])
                for shape in sorted({r["shape"] for r in stress})
            },
        ),
        support_for_four_endpoints=leads,
        panel_noninferiority=guard,
        independent_cells=len(independent),
        independent_error_misses=misses,
        all_intermittent_lead_K10=all(groups[k]["paired"]["K10"]["superior"] for k in TARGETS[-4:]),
        all_cost_bounds_clear=costs[FINAL]["upper_misses"] == 0
        and costs[FINAL]["max_launches"] <= 41,
    )


def replay(folder: Path, name: str, doc: Row, jobs: int) -> None:
    reg = {k: doc[k] for k in ("protocol", "registration")}
    result = evaluate(reg, doc["seed"], folder / name, jobs)
    if digest(result) != digest(doc):
        raise ValueError(f"{name} replay mismatch")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pack", type=Path, nargs=2, metavar=("DEVELOPMENT", "SCORED"))
    cli.add_argument("--replay", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    targets = (HERE / "next_development.json.gz", HERE / "next_scored.json.gz")
    card = HERE / "next_summary.json"
    dev, scored = (unpack(f) for f in (args.pack or targets))
    selection = select(dev)
    if digest(selection) != digest(read(next_best.SELECTION)):
        raise ValueError("could not reproduce selection")
    verify_report(scored)
    report = summary(dev, scored, selection)
    if args.replay is not None:
        args.replay.mkdir(parents=True, exist_ok=True)
        for name, doc in (("development", dev), ("scored", scored)):
            replay(args.replay, name, doc, args.jobs)
    if args.pack:
        if any(p.exists() for p in (*targets, card)):
            raise ValueError("refusing to replace existing results")
        for path, study in zip(targets, (dev, scored), strict=True):
            pack(path, study)
        write(card, report)
    if digest(report) != digest(read(card)):
        raise ValueError("summary differs")
    print("Verified selection and both reports", report["report"])


if __name__ == "__main__":
    main()
