"""Planning diagnostics from independent-stream paired totals. Never a qualifying test.

The previous screen used point gates. Forecast their margins at that size,
including estimation error in the current development estimate. Predicted power
is a normal approximation. A new untouched rehearsal, the complete gate set
and independent preregistration are still required for selection.
"""

from __future__ import annotations

import argparse
import json
from math import sqrt
from pathlib import Path
from statistics import NormalDist

from bench.frontier import study as frontier
from bench.frontier.selection import SIZES, read
from bench.night_eval_stats import Row
from bench.v4.control import OPTIONS
from bench.v4.study import DOMAIN, GATES

PRIMARY = ("mixed", "single", "outside")
GROUPS = (
    ("q3", "pr95", 1),
    ("D200m2q3", "pr95", 0),
    ("B200m2q3", "pr95", 0),
    ("q2", "pr95", -1),
    ("q5", "pr95", -1),
    ("B200m2q5", "apex", -1),
)


def contrast(doc: Row, name: str, group: str, baseline: str, floor: int, projected: int) -> Row:
    """Preserve each independent bank as a stratum. No campaign-level IID assumption."""
    reps = doc["streams"]
    if type(reps) is not int or reps < 2 or type(projected) is not int or projected < 2:
        raise ValueError("need at least two independent streams")
    n = total = hits = launches = 0
    variance = 0.0
    for panel in doc["panels"]:
        arm = panel[name]
        item = arm["groups"][group]
        effect, squares = item["paired"][baseline]
        raw = panel["baselines"][baseline]["groups"][group][0]
        size = item["n"]
        if (
            type(size) is not int
            or size <= 0
            or size % reps
            or any(
                type(v) is not int
                for v in (effect, squares, raw, item["correct"], item["launches"])
            )
            or not 0 <= item["correct"] <= size
            or not 0 <= raw <= size
            or not 3 * size <= item["launches"] <= 41 * size
            or item["correct"] - raw != effect
            or squares * reps < effect**2
            or squares > reps * (size // reps) ** 2
            or squares < abs(effect)
            or (squares - effect) % 2
            or arm["window"] > 60
            or arm["prefix"] > 0
            or arm["maximum"] > 41
            or arm["launches"] > 20 * arm["n"]
        ):
            raise ValueError("invalid paired data or launch audit")
        n += size
        total += effect
        hits += item["correct"]
        launches += item["launches"]
        variance += (squares - effect**2 / reps) / (reps - 1)
    scale = 100 * reps / n
    effect_pp = 100 * total / n
    slack = effect_pp - floor
    se = scale * sqrt(variance / reps)
    predictive = scale * sqrt(variance * (1 / reps + 1 / projected))
    # Zero empirical variance supplies no precision certificate.
    p = NormalDist().cdf(slack / predictive) if predictive else 0.0
    return dict(
        n=n,
        correct=hits,
        launches=launches,
        difference_pp=effect_pp,
        minimum_pp=floor,
        slack_pp=slack,
        development_se=se,
        projected_streams=projected,
        predictive_se=predictive,
        approximate_pass=p,
    )


def assess(docs: list[Row]) -> Row:
    sections = {d["section"]: d for d in docs}
    if (
        len(sections) != len(docs)
        or set(sections) != set(PRIMARY)
        or len({d["index"] for d in docs}) != 1
    ):
        raise ValueError("one complete primary development replicate required")
    for k, d in sections.items():
        if (
            d["stage"] != "development"
            or d["domain"] != DOMAIN
            or d["qualified"] is not False
            or d["live_authorized"] is not False
            or type(d["index"]) is not int
            or d["index"] < 1
            or type(d["banks"]) is not int
            or len(d["panels"]) != d["banks"]
            or len({json.dumps(bank, sort_keys=True) for bank in d["panels"]}) != d["banks"]
            or d["banks"] != (8 if k == "single" else 1)
            or d["controls"] != {n: v._asdict() for n, v in OPTIONS.items()}
        ):
            raise ValueError("changed controls or scope")
        cells, reps, banks = frontier.roster(k)
        exposures = len(cells) * reps * d["streams"] // banks
        for panel in d["panels"]:
            for name, arm in panel.items():
                if name == "baselines":
                    continue
                if (
                    arm["n"] != exposures
                    or arm["groups"]["all"]["n"]
                    != (24 * d["streams"] if k == "outside" else exposures)
                    or not 3 <= arm["maximum"] <= 41
                    or arm["maximum"] % 2 != 1
                    or not -17 <= arm["prefix"] <= 0
                    or not 0 <= arm["window"] <= 60
                ):
                    raise ValueError("unexpected bank counts")
    result: Row = {}
    for v in OPTIONS:
        for gate in GATES:
            name = f"{v}-{gate}"
            rows: Row = {}
            score = 0.0
            for key in PRIMARY:
                d = sections[key]
                for other in ("pr95", "released"):
                    rows[f"{key}/all/{other}"] = contrast(d, name, "all", other, 0, SIZES[key])
                cell = rows[f"{key}/all/pr95"]
                score += 100 * cell["correct"] / cell["n"] / len(PRIMARY)
            for group, base, floor in GROUPS:
                rows[f"mixed/{group}/{base}"] = contrast(
                    sections["mixed"], name, group, base, floor, SIZES["mixed"]
                )
            worst = min(r["approximate_pass"] for r in rows.values())
            joint = max(0.0, 1 - sum(1 - r["approximate_pass"] for r in rows.values()))
            result[name] = dict(
                mean_primary_percent=score,
                checks=rows,
                lowest_forecast=worst,
                approximate_union_floor=joint,
                partial_screen_only=joint >= 0.9
                and rows["mixed/B200m2q5/apex"]["approximate_pass"] >= 0.95,
            )
    return dict(
        index=docs[0]["index"],
        domain=DOMAIN,
        qualified=False,
        live_authorized=False,
        selected=None,
        status="development projection only, no holdout or confirmation",
        forecasts=result,
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", type=Path, nargs=3)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    report = assess([read(x) for x in args.files])
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        print(
            json.dumps(report, separators=(",", ":"), sort_keys=True, allow_nan=False), file=stream
        )
    for k, v in report["forecasts"].items():
        print(
            k,
            round(v["mean_primary_percent"], 3),
            round(v["lowest_forecast"], 4),
            round(v["approximate_union_floor"], 4),
            min(v["checks"], key=lambda x: v["checks"][x]["approximate_pass"]),
        )


if __name__ == "__main__":
    main()
