"""Pack and audit the development and post-selection reports for human review."""

from __future__ import annotations

import argparse
import gzip
from pathlib import Path
from typing import Any

from bench.night_eval import digest
from bench.night_select import select, validate, verify_totals
from bench.tuned.archive import dump, read, write

Row = dict[str, Any]
CHOSEN = "night_best"
ENDPOINTS = ("identical", "swap_zero", "uniform_2m", "conc_det_2m")
TARGETS = tuple(
    f"{stage}/endpoint/{s}" for stage in ("primary", "transfer") for s in ENDPOINTS
) + tuple(f"challenge/endpoint/swap{p}" for p in (50, 75, 90, 95))


def cell(row: Row) -> str:
    return "/".join(str(row[k]) for k in ("stage", "source", "n", "m", "shape", "layout"))


def overview(doc: Row) -> Row:
    validate(doc)
    if doc["protocol"]["candidates"] != [CHOSEN]:
        raise ValueError("post-selection comparison required")
    rows: list[Row] = doc["rows"]
    metrics = [r["metrics"][CHOSEN] for r in rows]
    worst: Row = max(rows, key=lambda r: r["metrics"][CHOSEN]["upper"])
    worst_mean: Row = max(rows, key=lambda r: r["metrics"][CHOSEN]["mean"])
    independent = [r for r in rows if r["layout"] in ("independent", "taskwise")]

    def within(r: Row) -> bool:
        caps = (
            {"PASS": 1 / 72, "BLOCK": 1 / 50} if r["n"] == 200 else {"PASS": 0.025, "BLOCK": 0.025}
        )
        bounds = r["metrics"][CHOSEN]["wrong_upper"]
        required = {v for k, v in ((1, "PASS"), (-1, "BLOCK")) if k != r["target"]}
        if set(bounds) != required:
            raise ValueError("incomplete directional intervals")
        return all(v <= caps[k] for k, v in bounds.items())

    return dict(
        report=doc["report_sha256"],
        protocol=doc["registration"],
        cells=len(rows),
        draws=sum(r["reps"] for r in rows),
        max_launches=max(m["maximum"] for m in metrics),
        max_mean=worst_mean["metrics"][CHOSEN]["mean"],
        max_mean_cell=cell(worst_mean),
        max_upper=worst["metrics"][CHOSEN]["upper"],
        max_upper_cell=cell(worst),
        over_mean=sum(r["mean"] > 20 for r in metrics),
        over_upper=sum(not r["budget_clear"] for r in metrics),
        supported_overruns=sum(bool(r.get("supported_overrun")) for r in metrics),
        independent=len(independent),
        error_bound_misses=sum(not within(r) for r in independent),
        independent_boundary=sum(r["target"] is None for r in independent),
    )


def comparison(doc: Row, stress: Row, selection: Row) -> Row:
    from bench.night_best import LOCK
    from bench.night_oracle import DESIGNS

    if (
        stress["protocol"]["main"]["registration"] != doc["registration"]
        or stress["protocol"]["development"]
        or stress["protocol"]["mode"] != "post_lock"
        or stress["protocol"]["smoke"]
        or doc["protocol"]["smoke"]
        or doc["seed"] != stress["seed"]
        or doc["seed"] == selection["seed"]
        or len(doc["rows"]) != 508
        or len(stress["rows"]) != 576
    ):
        raise ValueError("expected one complete post-selection pair on a different stream")
    if (
        digest(selection) != LOCK
        or set(selection["designs"]) != {f"{n}:{m}" for n, m in DESIGNS}
        or selection["eligible_for_ci"] is not False
        or any(doc["protocol"]["sources"].get(k) != v for k, v in selection["sources"].items())
    ):
        raise ValueError("unexpected selection or changed scoring code")
    for key, entry in selection["designs"].items():
        if doc["protocol"]["policies"][CHOSEN][key] != selection["policies"][entry["pick"]][key]:
            raise ValueError("winner was changed after selection")
    verify_totals(doc)
    verify_totals(stress)
    a, b = overview(doc), overview(stress)
    summaries: Row = {}
    for label in ("primary", "transfer", "challenge", "synthetic", *TARGETS):
        g = doc["breakdown"][label]
        methods = {
            name: {
                k: v
                for k, v in r.items()
                if k in ("accuracy", "mean", "p95", "maximum", "cost_misses")
            }
            for name, r in g["metrics"].items()
        }
        paired = {
            name: {k: v for k, v in r.items() if k in ("delta", "lower", "superior")}
            for name, r in g["paired"][CHOSEN].items()
        }
        summaries[label] = dict(reps=g["reps"], methods=methods, paired=paired)

    def lead(stage: str, comparator: str) -> bool:
        return all(
            summaries[f"{stage}/endpoint/{s}"]["paired"][comparator]["superior"] for s in ENDPOINTS
        )

    ni = {
        name: sum(
            not r["paired"][CHOSEN][name]["noninferior"]
            for r in doc["rows"]
            if r["layout"] == "whole_round_bootstrap"
        )
        for name in ("v7", "v7_20", "K10")
    }
    if ni != doc["overview"][CHOSEN]["panel_noninferiority_misses"]:
        raise ValueError("noninferiority counts differ")
    labels = {s: lead(s, "K10") for s in ("primary", "transfer")}
    cost = all(x["over_upper"] == 0 and x["max_launches"] <= 41 for x in (a, b))
    empirical = all(x["error_bound_misses"] == 0 for x in (a, b))
    return dict(
        eligible_for_ci=False,
        scope="Spent panels, fresh draws. No external confirmation.",
        selection=digest(selection),
        seed=doc["seed"],
        main=a,
        stress=b,
        groups=summaries,
        calibration=doc["scalar_checks"],
        panel_noninferiority_misses=ni,
        supported_four_endpoint_lead_K10=labels,
        all_cost_bounds_clear=cost,
        all_independent_direction_checks_clear=empirical,
        supported_four_endpoint_lead_Tango={s: lead(s, "Tango") for s in labels},
        all_intermittent_lead_K10=all(
            summaries[k]["paired"]["K10"]["superior"] for k in TARGETS[-4:]
        ),
        within_cost_and_error_and_panel_targets=cost
        and empirical
        and not any(ni.values())
        and all(labels.values()),
    )


def pack(path: Path, doc: Row) -> None:
    raw = dump(doc)
    blob = gzip.compress(raw, compresslevel=9, mtime=0)
    if gzip.decompress(blob) != raw:
        raise ArithmeticError("failed to pack")
    with path.open("xb") as stream:
        stream.write(blob)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--main", required=True, type=Path)
    cli.add_argument("--stress", required=True, type=Path)
    cli.add_argument("--selection", required=True, type=Path)
    cli.add_argument("--development", action="store_true")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    doc, stress, selection = read(args.main), read(args.stress), read(args.selection)
    if args.development:
        if digest(select(doc, stress)) != digest(selection):
            raise ValueError("development selection differs")
        prefix = "night_dev"
    else:
        report = comparison(doc, stress, selection)
        write(args.out / "night_summary.json", report)
        prefix = "night_scored"
    pack(args.out / (prefix + ".json.gz"), doc)
    pack(args.out / (prefix + "_stress.json.gz"), stress)


if __name__ == "__main__":
    main()
