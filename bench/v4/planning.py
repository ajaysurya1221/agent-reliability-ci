"""Pre-selection operating characteristics. No scoring, registration or authorization."""

from __future__ import annotations

import argparse
from math import sqrt
from pathlib import Path
from statistics import NormalDist

from bench import ledger_study
from bench.frontier import report, selection
from bench.night_eval_stats import Row
from bench.v4 import assurance, diagnostics, rehearsal

HERE = Path(__file__).parent
DEV = HERE / "dev"
RECEIPT = "17a27710cc54ae3d8cb1ea60b85224cc0a74acfbd55398c2ee068325053e109a"
DIAGNOSTICS = "963c3b328eacc66328643edd11d721ba72d5cebe0cb084fd4035a5cf3b7a14d9"
CHECKS = (
    *((s, "all", m, 0) for s in assurance.PRIMARY for m in ("pr95", "released")),
    *(("mixed", g, m, floor) for g, m, floor in assurance.GROUPS),
    *(
        (s, "all", "pr95", -1)
        for s in ("homogeneous", "stress", "historical", "transfer", "transition")
    ),
)


def forecast(doc: Row) -> Row:
    if ledger_study.digest(doc) != RECEIPT or doc != rehearsal.assess(doc["studies"]):
        raise ValueError("changed development replicate")
    sections = {k: report.audit_section(k, {0: x}) for k, x in doc["studies"].items()}
    checks: Row = {}
    for section, group, arm, floor in CHECKS:
        target = selection.SIZES[section]
        values = sections[section]
        streams = values["streams"]
        r = values["scores"][group]["methods"][arm]
        se = r["paired_se_pp"]
        gap = 100 * r["paired_sum"] / r["count"]
        # The point check is assessed on NEW independent streams. Include
        # uncertainty in the estimated development effect as well as future noise.
        scale = se * sqrt(1 + streams / target)
        chance = NormalDist().cdf((gap - floor) / scale) if scale else 0.0
        checks[f"{section}/{group}/{arm}"] = dict(
            paired_sum=r["paired_sum"],
            n=r["count"],
            difference_pp=round(gap, 6),
            minimum_pp=floor,
            strict=floor == 0,
            development_streams_per_bank=streams,
            target_streams_per_bank=target,
            development_se_pp=se,
            predictive_se_pp=round(scale, 6),
            approximate_pass=round(chance, 6),
        )
    worst = min(x["approximate_pass"] for x in checks.values())
    guard = checks["mixed/B200m2q5/apex"]["approximate_pass"]
    return dict(
        checks=checks,
        lowest=worst,
        guard=guard,
        union_estimate=round(
            max(0, 1 - sum(1 - r["approximate_pass"] for r in checks.values())), 6
        ),
        point_failures=doc["failures"],
        projected_screen_subset=not doc["failures"] and worst >= 0.90 and guard >= 0.95,
        transport="unmeasured generator holdout",
    )


def record() -> Row:
    receipts: Row = {}
    for file in sorted([*DEV.glob("*.json"), *HERE.glob("*.json")]):
        if file.name == "planning.json":
            continue
        d = selection.read(file)
        if d.get("qualified", False) is not False or d.get("live_authorized", False) is not False:
            raise ValueError("development cannot confer qualification")
        meta = d.get("plan", d)
        receipts[file.relative_to(HERE).as_posix()] = dict(
            domain=meta.get("domain"), index=meta.get("index"), sha256=rehearsal.hash_input(file)
        )
    if receipts["diagnostics-dev.json"]["sha256"] != DIAGNOSTICS:
        raise ValueError("wrong diagnostic receipt")
    if (
        receipts["historical-dev.json"]["sha256"]
        != "1a9e871906f89b0498dc2ca4f0eb027c00a9243ca50902595db3896f4251e3c5"
        or receipts["direction-forecast.json"]["sha256"]
        != "98078474525e982b8653b1170501d6b9d68f54fd54c7ba0a272d78e6daf8c301"
    ):
        raise ValueError("changed follow-up receipt")
    if (
        receipts["retention-dev.json"]["sha256"]
        != "6c58833bbc3796d047c185b3456ced8a468dc786e7355b4272220d0770b1d988"
    ):
        raise ValueError("changed paired retention evidence")
    retention = selection.read(HERE / "retention-dev.json")
    historical = selection.read(HERE / "historical-dev.json")
    projected = historical["projection"]
    forecasted = selection.read(HERE / "direction-forecast.json")["summary"]
    results = selection.read(HERE / "diagnostics-dev.json")
    summary = diagnostics.overview(results["sections"])
    if summary != results["summary"]:
        raise ValueError("inconsistent diagnostics")
    counts = summary["directions"].values()
    misses = sum(v["n"] - v["within"] for v in counts)
    guards = summary["guards"]
    return dict(
        stage="development",
        scope="planning only",
        domain="arci-v4-planning/1",
        qualified=False,
        live_authorized=False,
        selected=None,
        candidate="bellman-5",
        consumed=receipts,
        excluded_development_indices=[78001, 78002, 78003, 78004],
        excluded_legacy_ranges=[[1, 3], [1001, 1203], [2001, 2205], [40961, 40976]],
        excluded_timing_seeds=[1234512, 123451214],
        excluded_prior_rounds=[6735523, 6735536, 6736682],
        never_reuse="all previous domains, diagnostics, trials, development and recorded seeds",
        rehearsal=forecast(selection.read(DEV / "rehearsal-result.json")),
        diagnostic_summary=summary,
        historical_precision=dict(
            guard_misses=historical["guard_misses"],
            endpoint_misses=historical["endpoint_misses"],
            cost_misses=historical["cost_misses"],
            projection=projected,
        ),
        pooled_retention=dict(
            observed={s: v["checks"] for s, v in retention["sections"].items()},
            projection=retention["joint_pooled_forecast"],
        ),
        direction_forecast=forecasted,
        unresolved_error_bounds=misses,
        unresolved_historical_guards=guards["n"] - guards["noninferior"],
        inherited_confirmation_counts=dict(
            stress=60000, historical=300000, other=60000, outside=20000, low=60000, boundary=200000
        ),
        remaining=[
            "independent review",
            "fresh prospective selection including transport",
            "separate preregistered powered confirmation",
            "independent operational evidence",
            "owner authorization",
        ],
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", type=Path)
    args = p.parse_args()
    item = record()
    if args.out:
        rehearsal.save(args.out, item)
    elif ledger_study.encode(selection.read(args.check)) != ledger_study.encode(item):
        raise ValueError("changed planning record")
    print(ledger_study.digest(item), item["rehearsal"]["lowest"], item["rehearsal"]["guard"])


if __name__ == "__main__":
    main()
