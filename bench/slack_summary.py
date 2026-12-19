"""Rebuild the near-margin report from paired counts and the registered selection."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from bench import slack_eval as ev
from bench.night_eval_stats import Row
from bench.slack_eval_paths import FINAL, NEW, cell
from bench.slack_select import REQUIRED
from bench.tuned.archive import read, write

HERE = Path(__file__).parent
DEV = HERE / "slack_development.json.gz"
SCORED = HERE / "slack_scored.json.gz"
OUTPUT = HERE / "slack_results.json"

# Bind this particular study, including its seeds and the complete observations digest.
EXPECTED = (
    "d2d5503e77417778c3dad02502b0f9e681afbc93c72c6cad1527493e576dd740",
    "2382faa0ad85ffada6759718167ebeb4847bf49ca31bda45e718cca976769aca",
)


def label(r: Row) -> str:
    return "/".join(str(r[k]) for k in ("stage", "source", "n", "m", "shape", "layout"))


def contrast(r: Row) -> Row:
    metrics = r["metrics"]
    a, b = metrics[FINAL], metrics["K10"]
    gap = r["paired"][FINAL]["K10"]
    return dict(
        cells=r.get("cells", 1),
        draws=r["reps"],
        arci=a["accuracy"],
        k10=b["accuracy"],
        delta=gap["delta"],
        lower=gap["lower"],
        wins=gap["wins"],
        losses=gap["losses"],
        mean=a["mean"],
        p95=a["p95"],
        above20=a["above20"] / r["reps"],
        arci_wrong=a["wrong"] / r["reps"],
        k10_wrong=b["wrong"] / r["reps"],
    )


def checks(rows: list[Row], groups: Row) -> Row:
    historical = [r for r in rows if r["layout"] == "whole_round_bootstrap"]
    independent = [r for r in rows if r["layout"] in ("independent", "taskwise")]
    if len(rows) != 1084 or len(independent) != 556 or len(historical) != 144:
        raise ValueError("incomplete evaluation")
    directions: list[Row] = []
    for r in independent:
        bounds = r["metrics"][FINAL]["wrong_upper"]
        if set(bounds) != {k for k, s in (("PASS", 1), ("BLOCK", -1)) if r["target"] != s}:
            raise ValueError("missing directional bound")
        for name, x in bounds.items():
            limit = 1 / 40 if r["n"] == 100 else 1 / 72 if name == "PASS" else 1 / 50
            directions.append(
                dict(setting=label(r), direction=name, upper=x, limit=limit, ratio=x / limit)
            )
    if len(directions) != 648:
        raise ValueError("incomplete directional checks")
    return dict(
        near_margin_lead=groups["stress/all"]["lower"] > 0,
        missed_endpoints=[k for k in REQUIRED if groups[k]["lower"] <= 0],
        historical_misses=[
            label(r) for r in historical if r["paired"][FINAL]["K10"]["lower"] <= -0.01
        ],
        cost_misses=[label(r) for r in rows if r["metrics"][FINAL]["upper"] > 20],
        cap_misses=[label(r) for r in rows if r["metrics"][FINAL]["maximum"] > 41],
        directional_misses=[v for v in directions if v["ratio"] > 1],
        directional_checks=len(directions),
        worst_directional=max(directions, key=lambda v: v["ratio"]),
    )


def describe(rows: list[Row]) -> Row:
    active = [r for r in rows if r["target"] is not None]
    paired = [r["paired"][FINAL]["K10"] for r in active]
    return dict(
        cells=len(active),
        observed_leads=sum(v["delta"] > 0 for v in paired),
        observed_ties=sum(v["delta"] == 0 for v in paired),
        observed_losses=sum(v["delta"] < 0 for v in paired),
        supported_leads=sum(v["lower"] > 0 for v in paired),
        worst_gap=min(contrast(r)["delta"] for r in active),
        worst_lower=min(contrast(r)["lower"] for r in active),
        worst_setting=label(min(active, key=lambda r: r["paired"][FINAL]["K10"]["lower"])),
    )


def boundaries(rows: list[Row]) -> Row:
    out = {}
    for layout in ("independent", "taskwise", "mixture50", "whole_round"):
        cells = [r for r in rows if r["layout"] == layout and r["target"] is None]
        out[layout] = dict(
            cells=len(cells),
            methods={
                name: {
                    direction: max(r["metrics"][name][direction] / r["reps"] for r in cells)
                    for direction in ("PASS", "BLOCK")
                }
                for name in (FINAL, "K10")
            },
        )
    return out


def population(report: Row) -> None:
    p = report["protocol"]
    if (
        p["mode"] != "scored"
        or p["counts"] != [300000, 60000, 60000]
        or p["choice"]["maps"] != 256
        or tuple(p["screened"]) != NEW
        or report["draws"] != 99_600_000
        or p["allocation"]["family_sizes"] != {"power": 1186, "cost": 4336, "error": 2544}
        or p["methods"] != ["K10", FINAL]
        or len(p["extra_groups"]) != 35
    ):
        raise ValueError("wrong study")
    rows = report["rows"]
    stress = [r for r in rows if r["study"] == "stress"]
    counts = Counter(r["target"] is None for r in stress)
    if (
        counts != {False: 432, True: 144}
        or len(set(map(label, rows))) != 1084
        or len(set(r["draw_sha256"] for r in rows)) != 1084
    ):
        raise ValueError("missing or duplicate settings or streams")


def summary(dev: Row, report: Row) -> Row:
    if (
        (dev["report_sha256"], report["report_sha256"]) != EXPECTED
        or dev["protocol"]["counts"] != [20000, 8000, 8000]
        or dev["draws"] != 10_400_000
        or dev["seed"] == report["seed"]
    ):
        raise ValueError("unrecognized study packs")
    ev.check(report, dev)
    population(report)
    p = report["protocol"]
    rows = report["rows"]
    historical = [r for r in rows if r["layout"] == "whole_round_bootstrap"]
    groups = {
        k: contrast(r)
        for k, r in report["breakdown"].items()
        if (k.count("/") <= 2 and "boundary" not in k and "/panel/" not in k)
        or k in p["extra_groups"]
    }
    evidence = checks(rows, groups)
    safe = not any(evidence[k + "_misses"] for k in ("cost", "cap", "directional"))
    worst = max(rows, key=lambda r: r["metrics"][FINAL]["upper"])
    return dict(
        eligible_for_ci=False,
        live_authorized=False,
        scope=p["scope"],
        development=dev["report_sha256"],
        scored=report["report_sha256"],
        choice=p["choice"],
        registration=report["registration"],
        draws=report["draws"],
        checks=evidence,
        groups=groups,
        primary_simulation_pass=safe and evidence["near_margin_lead"],
        historical_simulation_pass=safe
        and not evidence["missed_endpoints"]
        and not evidence["historical_misses"],
        historical=describe(historical),
        historical_losses={
            label(r): contrast(r) for r in historical if r["paired"][FINAL]["K10"]["delta"] < 0
        },
        stress=describe([r for r in rows if r["study"] == "stress"]),
        independent=describe([r for r in rows if r["layout"] == "independent"]),
        boundary_maximum_observed_rates=boundaries(rows),
        peak_cost=dict(
            setting=label(worst),
            mean=worst["metrics"][FINAL]["mean"],
            upper=worst["metrics"][FINAL]["upper"],
        ),
        overview=report["overview"][FINAL],
        scalar_checks=report["scalar_checks"],
    )


def spot_checks(report: Row) -> int:
    """Replay each layout's peak upper cost and the weakest historical guard once."""
    rows = report["rows"]
    plan = report["protocol"]
    chosen = {
        max(
            (i for i, r in enumerate(rows) if r["layout"] == layout),
            key=lambda i: rows[i]["metrics"][FINAL]["upper"],
        )
        for layout in {r["layout"] for r in rows}
    }
    chosen.add(
        min(
            (i for i, r in enumerate(rows) if r["layout"] == "whole_round_bootstrap"),
            key=lambda i: rows[i]["paired"][FINAL]["K10"]["lower"],
        )
    )
    draws = 0
    for i in sorted(chosen):
        again = cell(
            plan["cells"][i],
            mode="scored",
            seed=report["seed"],
            candidates=(FINAL,),
            selected=plan["choice"]["selected"],
        )
        if ev.digest(again) != ev.digest({k: rows[i][k] for k in again}):
            raise ArithmeticError("replication failed")
        draws += again["reps"]
        print("Matched", label(again), flush=True)
    return draws


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", type=Path)
    cli.add_argument("--spot-check", action="store_true")
    args = cli.parse_args()
    report = ev.unpack(SCORED)
    result = summary(ev.unpack(DEV), report)
    if args.write:
        write(args.write, result)
    elif ev.digest(result) != ev.digest(read(OUTPUT)):
        raise ValueError("stored summary differs")
    print("Verified", result["scored"])
    if args.spot_check:
        print(spot_checks(report), "replications matched")


if __name__ == "__main__":
    main()
