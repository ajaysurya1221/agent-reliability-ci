"""Derive the registered checks and descriptive stress diagnostics from the replication."""

from __future__ import annotations

import argparse
from pathlib import Path

from bench import combined_eval as study
from bench.next_summary import unpack
from bench.night_eval import digest
from bench.night_eval_stats import Row
from bench.night_select import validate
from bench.tuned.archive import read, write

HERE = Path(__file__).parent
INPUT = HERE / "combined_scored.json.gz"
OUTPUT = HERE / "combined_results.json"
REGISTRATION = "294dd1db12f624643b74e52e9cd4094a37633fefd89814b16d9f887645877a3b"
C = study.NAME
REQUIRED = (
    *(
        f"{stage}/endpoint/{shape}"
        for stage in ("primary", "transfer")
        for shape in ("identical", "swap_zero", "uniform_2m", "conc_det_2m")
    ),
    *(f"challenge/endpoint/swap{rate}" for rate in (50, 75, 90, 95)),
)


def label(row: Row) -> str:
    return "/".join(str(row[k]) for k in ("stage", "source", "n", "m", "shape", "layout"))


def contrast(row: Row) -> Row:
    pair = row["paired"][C]["K10"]
    arci = row["metrics"][C]
    return dict(
        arci=arci["accuracy"],
        k10=row["metrics"]["K10"]["accuracy"],
        delta=pair["delta"],
        lower=pair["lower"],
        mean=arci["mean"],
        p95=arci["p95"],
        above20=arci["above20"] / row["reps"],
    )


def stress(rows: list[Row]) -> Row:
    """Descriptive only. The registered simultaneous analysis is in breakdown."""

    def describe(group: list[Row]) -> Row:
        n = sum(r["reps"] for r in group)
        return dict(
            cells=len(group),
            **{k: sum(r["metrics"][k]["correct"] for r in group) / n for k in (C, "K10")},
            mean=sum(r["metrics"][C]["mean"] * r["reps"] for r in group) / n,
            behind=sum(r["paired"][C]["K10"]["delta"] < 0 for r in group),
        )

    usable = [r for r in rows if r["study"] == "stress" and r["target"] is not None]
    if len(usable) != 432:
        raise ValueError("incomplete stress analysis")
    return dict(
        overall=describe(usable),
        by_swap={
            key: describe([r for r in usable if r["shape"].startswith("swap_") == flag])
            for key, flag in (("without", False), ("with", True))
        },
        by_shape={
            k: describe([r for r in usable if r["shape"] == k])
            for k in sorted({r["shape"] for r in usable})
        },
    )


def checks(rows: list[Row], groups: Row) -> Row:
    panels = [r for r in rows if r["layout"] == "whole_round_bootstrap"]
    independent = [r for r in rows if r["layout"] in ("independent", "taskwise")]
    if len(panels) != 144 or len(independent) != 556 or len(rows) != 1084:
        raise ValueError("incomplete replication")
    losers = [label(r) for r in panels if r["paired"][C]["K10"]["lower"] <= -0.01]
    directional = []
    for r in independent:
        bounds = r["metrics"][C]["wrong_upper"]
        expected = {k for k, side in (("PASS", 1), ("BLOCK", -1)) if r["target"] != side}
        if set(bounds) != expected:
            raise ValueError("missing directional check")
        for key, bound in bounds.items():
            cap = 0.025 if r["n"] == 100 else 1 / 72 if key == "PASS" else 1 / 50
            directional.append((label(r), key, bound, cap))
    return dict(
        missed_endpoints=[k for k in REQUIRED if groups[k]["lower"] <= 0],
        guard_misses=losers,
        cost_misses=[label(r) for r in rows if r["metrics"][C]["upper"] > 20],
        cap_misses=[label(r) for r in rows if r["metrics"][C]["maximum"] > 41],
        directional_misses=[(name, k) for name, k, x, cap in directional if x > cap],
        directional_checks=len(directional),
        worst_error_ratio=max(x / cap for _, _, x, cap in directional),
    )


def summary(report: Row) -> Row:
    validate(report)
    if report["registration"] != REGISTRATION or report["draws"] != 35_792_000:
        raise ValueError("unrecognized four-design study")
    rows = report["rows"]
    panels = {label(r): contrast(r) for r in rows if r["layout"] == "whole_round_bootstrap"}
    if len(panels) != 144:
        raise ValueError("duplicate panel setting")
    groups = {
        k: contrast(r)
        for k, r in report["breakdown"].items()
        if k.count("/") <= 2 and "boundary" not in k and "/panel/" not in k
    }
    conditions = checks(rows, groups)
    passed = not any(
        v for k, v in conditions.items() if k.endswith("_misses") or k == "missed_endpoints"
    )
    return dict(
        scope=report["scope"],
        eligible_for_ci=False,
        live_authorized=False,
        registration=report["registration"],
        report=report["report_sha256"],
        draws=report["draws"],
        historical_criteria_met=passed,
        checks=conditions,
        overview=report["overview"][C],
        peak_cost_cell=label(max(rows, key=lambda r: r["metrics"][C]["upper"])),
        supported_leads=sum(r["lower"] > 0 for r in panels.values()),
        observed_losses={k: r for k, r in panels.items() if r["delta"] < 0},
        observed_ties=sum(r["delta"] == 0 for r in panels.values()),
        groups=groups,
        descriptive_stress=stress(rows),
    )


def sample_indices(rows: list[Row]) -> list[int]:
    """Retest the least favorable historical bound and highest cost in each other layout."""
    indices = []
    for n, m in study.next_eval.DESIGNS:
        for layout in (
            "whole_round_bootstrap",
            "independent",
            "taskwise",
            "whole_round",
            "mixture50",
        ):
            matches = [
                i for i, r in enumerate(rows) if (r["n"], r["m"], r["layout"]) == (n, m, layout)
            ]
            if layout == "whole_round_bootstrap":
                i = min(matches, key=lambda j: rows[j]["paired"][C]["K10"]["lower"])
            else:
                i = max(matches, key=lambda j: rows[j]["metrics"][C]["upper"])
            indices.append(i)
    return sorted(indices)


def spot_check(report: Row) -> None:
    """Reproduce selected raw cells from the original seed in one process."""
    p = report["protocol"]
    study.guard(p)
    indices = sample_indices(report["rows"])
    draws = 0
    for i in indices:
        raw = study.evaluate(p["cells"][i], seed=report["seed"])
        if digest(raw) != digest({k: report["rows"][i][k] for k in raw}):
            raise ValueError(f"serial replay differs in cell {i}")
        draws += raw["reps"]
    print("Reproduced", len(indices), "settings and", draws, "draws")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--spot-check", action="store_true", help="repeat 20 settings serially")
    args = cli.parse_args()
    doc = unpack(INPUT)
    study.check(doc)
    card = summary(doc)
    if args.write:
        if OUTPUT.exists() or OUTPUT.is_symlink():
            raise ValueError("refusing to replace evidence")
        write(OUTPUT, card)
    if digest(card) != digest(read(OUTPUT)):
        raise ValueError("scorecard mismatch")
    if args.spot_check:
        spot_check(doc)
    print("Verified", card["report"])
    print("Historical criteria met", card["historical_criteria_met"], "Research only")


if __name__ == "__main__":
    main()
