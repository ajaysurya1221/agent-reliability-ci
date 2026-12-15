"""Choose one research family per design on the disclosed development streams.

This is a selection step, never a confirmation or a production policy.
All cutoffs and tie breaks apply to the same familiar panels and to every
candidate. The scored comparison requires a fresh registration and seed.
"""

from __future__ import annotations

import argparse
from math import sqrt
from pathlib import Path
from statistics import fmean
from typing import Any

from bench.night_eval import digest
from bench.night_oracle import DESIGNS
from bench.tuned.archive import read, write

Row = dict[str, Any]
VERSION = "night-selection/1"


def validate(doc: Row) -> None:
    if doc.get("eligible_for_ci") is not False or doc["report_sha256"] != digest(
        {k: v for k, v in doc.items() if k != "report_sha256"}
    ):
        raise ValueError("expected unmodified development data")
    p = doc["protocol"]
    if doc["registration"] != digest(p) or len(doc["rows"]) != len(p["cells"]):
        raise ValueError("invalid development protocol")
    for row, spec in zip(doc["rows"], p["cells"], strict=True):
        if any(row[k] != v for k, v in spec.items()):
            raise ValueError("unexpected row")


def verify_totals(doc: Row) -> None:
    """Recompute aggregates and intervals from all underlying paired counts."""
    from bench import night_eval_stats, night_stress

    validate(doc)
    p = doc["protocol"]
    raw = [{k: v for k, v in r.items() if k not in ("metrics", "paired")} for r in doc["rows"]]
    analyze = night_stress.analyze if "main" in p else night_eval_stats.analyze
    rebuilt = analyze(raw, p)
    if any(digest(v) != digest(doc[k]) for k, v in rebuilt.items()):
        raise ValueError("aggregate inconsistent with decision counts")


def grade(name: str, rows: list[Row], extra: list[Row]) -> Row:
    historical = [r for r in rows if r["layout"] == "whole_round_bootstrap"]

    def gap(r: Row) -> float:
        return r["metrics"][name]["accuracy"] - r["metrics"]["K10"]["accuracy"]

    def metric(group: list[Row]) -> Row:
        return dict(
            accuracy=fmean(r["metrics"][name]["accuracy"] for r in group),
            gain=fmean(gap(r) for r in group),
            cost=fmean(r["metrics"][name]["mean"] for r in group),
        )

    groups = {
        stage: metric([r for r in historical if r["stage"] == stage])
        for stage in ("primary", "transfer", "challenge")
    }
    groups["unchanged"] = metric(
        [r for r in historical if r["stage"] == "transfer" and r["shape"] == "identical"]
    )
    groups["intermittent"] = metric(
        [r for r in historical if r["stage"] == "challenge" and r["shape"].startswith("swap")]
    )
    groups["independent"] = metric(
        [r for r in rows if r["stage"] == "synthetic" and r["shape"] in ("loss0", "loss8")]
    )
    weights = dict(primary=3, transfer=2, challenge=1, unchanged=2, intermittent=1, independent=1)
    average = sum(weights[k] * g["gain"] for k, g in groups.items()) / sum(weights.values())
    downside = sqrt(fmean(min(0.0, gap(r)) ** 2 for r in historical))
    if any(r["metrics"][name]["maximum"] > 41 for r in rows + extra):
        raise ValueError("maximum launches exceeded")
    primary = max(r["metrics"][name]["mean"] for r in rows)
    stress = max(r["metrics"][name]["mean"] for r in extra)
    # Development means have more Monte Carlo noise than the final run.
    # Only formal simultaneous bounds in that run decide the cost claim.
    over = sum(r["metrics"][name]["mean"] > 20 for r in rows)
    supported = sum(r["metrics"][name]["supported_overrun"] for r in extra)
    exposure = fmean(max(0, r["metrics"][name]["mean"] - 20) ** 2 for r in extra)
    utility = average - 0.35 * downside - 0.01 * sqrt(exposure)
    rank = (
        over > 0 or supported > 0,
        max(0, primary - 20, stress - 20.35),
        -utility,
        primary,
        name,
    )
    return dict(
        name=name,
        groups=groups,
        weighted_gain=average,
        downside=downside,
        worst_mean=primary,
        stress_peak=stress,
        overruns=over,
        stress_supported=supported,
        utility=utility,
        rank=rank,
    )


def select(doc: Row, extra: Row) -> Row:
    from bench.night_best import FAMILIES

    verify_totals(doc)
    verify_totals(extra)
    candidates = doc["protocol"]["candidates"]
    if (
        len(candidates) < 2
        or len(set(candidates)) != len(candidates)
        or not set(candidates) <= set(FAMILIES)
        or doc["protocol"]["smoke"]
        or candidates != extra["protocol"]["candidates"]
        or extra["protocol"]["main"]["registration"] != doc["registration"]
        or not extra["protocol"]["development"]
        or doc["seed"] != extra["seed"]
        or len(doc["rows"]) != 508
        or len(extra["rows"]) != 576
    ):
        raise ValueError("different development studies")
    designs: Row = {}
    for n, m in DESIGNS:
        main = [r for r in doc["rows"] if (r["n"], r["m"]) == (n, m)]
        stress = [r for r in extra["rows"] if (r["n"], r["m"]) == (n, m)]
        ranking = sorted([grade(c, main, stress) for c in candidates], key=lambda q: q["rank"])
        designs[f"{n}:{m}"] = dict(
            pick=ranking[0]["name"],
            ranking=ranking,
            screening_cost_clear=not ranking[0]["rank"][0] and ranking[0]["rank"][1] == 0,
        )
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        designs=designs,
        main_report=doc["report_sha256"],
        stress_report=extra["report_sha256"],
        sources=doc["protocol"]["sources"],
        policies=doc["protocol"]["policies"],
        main_registration=doc["registration"],
        stress_registration=extra["registration"],
        seed=doc["seed"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main", type=Path)
    parser.add_argument("stress", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("use a new selection file")
    result = select(read(args.main), read(args.stress))
    write(args.out, result)
    for design, entry in result["designs"].items():
        print(design, entry["pick"])


if __name__ == "__main__":
    main()
