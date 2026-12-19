"""Choose a fixed task-count and margin map on the complete development stream."""

from __future__ import annotations

from itertools import product
from statistics import fmean

from bench.next_eval import DESIGN_KEYS
from bench.night_eval_stats import Row

REQUIRED = (
    *(
        f"{stage}/endpoint/{shape}"
        for stage in ("primary", "transfer")
        for shape in ("identical", "swap_zero", "uniform_2m", "conc_det_2m")
    ),
    *(f"challenge/endpoint/swap{rate}" for rate in (50, 75, 90, 95)),
)


def evaluate(rows: list[Row], selected: dict[str, str]) -> Row:
    """Weight each alternative once. Boundary rows contribute to the peak only."""
    stress: list[float] = []
    historical: list[float] = []
    endpoints: dict[str, list[float]] = {k: [] for k in REQUIRED}
    peak = 0.0
    for r in rows:
        method = selected[f"{r['n']}:{r['m']}"]
        metrics = r["metrics"][method]
        peak = max(peak, metrics["mean"])
        if r["target"] is None:
            continue
        gap = metrics["accuracy"] - r["metrics"]["K10"]["accuracy"]
        if r["study"] == "stress":
            stress.append(gap)
        elif r["layout"] == "whole_round_bootstrap":
            historical.append(gap)
            name = r["stage"] + "/endpoint/" + r["shape"]
            if name in endpoints:
                endpoints[name].append(gap)
    if len(stress) != 432 or len(historical) != 144 or not all(endpoints.values()):
        raise ValueError("incomplete selection grid")
    near = fmean(stress)
    ordinary = fmean(historical)
    worst = min(historical)
    weakest = min(map(fmean, endpoints.values()))
    # Costs and gaps are development point estimates. Reserve room for
    # simultaneous uncertainty in the scored phase and weight the worst tails.
    deficit = sum(max(0.0, -0.006 - x) for x in historical)
    utility = near + 0.30 * ordinary - 0.30 * deficit - max(0.0, -0.006 - worst)
    return dict(
        selected=selected,
        peak=peak,
        stress=near,
        historical=ordinary,
        weakest_endpoint=weakest,
        worst_cell=worst,
        guard_deficit=deficit,
        utility=utility,
    )


def priority(record: Row) -> tuple[float, ...]:
    """Larger is better. A tie uses the first map in lexicographic order."""
    return (
        min(0.0, 19.75 - record["peak"]),
        min(0.0, record["stress"] - 0.006),
        min(0.0, record["weakest_endpoint"] - 0.0015),
        record["utility"],
    )


def select(dev: Row) -> Row:
    p = dev["protocol"]
    if p["mode"] != "development" or len(dev["rows"]) != 1084:
        raise ValueError("complete development report required")
    names = sorted(p["candidates"])
    options = [
        evaluate(dev["rows"], dict(zip(DESIGN_KEYS, values, strict=True)))
        for values in product(names, repeat=len(DESIGN_KEYS))
    ]
    best = max(options, key=priority)
    return dict(
        **best,
        maps=len(options),
        seed=dev["seed"],
        registration=dev["registration"],
        report=dev["report_sha256"],
        eligible_for_ci=False,
    )
