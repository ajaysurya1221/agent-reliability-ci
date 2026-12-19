"""Frozen second search objective for recovering intermittent power.

Only a complete, jointly scored development report may set the four
choices. The previously registered rule is always a candidate. No results
from the first or second post-selection streams are used here.
"""

from __future__ import annotations

import argparse
from math import sqrt
from pathlib import Path
from statistics import fmean
from typing import Any

from bench.night_eval import digest
from bench.night_oracle import DESIGNS
from bench.tuned.archive import write

Row = dict[str, Any]
VERSION = "stable-baseline-comparison/1"
WEIGHTS = {
    "primary": 30,
    "transfer": 15,
    "unchanged": 20,
    "intermittent": 15,
    "half": 15,
    "mixed": 5,
}
METHODS = ("night_best", "next_predict", "next_stop")


def grade(name: str, rows: list[Row]) -> Row:
    if any(r["metrics"][name]["maximum"] > 41 for r in rows):
        raise ValueError("launch cap exceeded")
    panel = [
        r
        for r in rows
        if r["study"] == "core" and r["stage"] in ("primary", "transfer", "challenge")
    ]

    def accuracy(r: Row, method: str) -> float:
        return r["metrics"][method]["accuracy"]

    def compare(group: list[Row]) -> Row:
        rate = fmean(accuracy(r, name) for r in group)
        return dict(rate=rate, gain=rate - fmean(accuracy(r, "K10") for r in group))

    groups = {k: compare([r for r in panel if r["stage"] == k]) for k in ("primary", "transfer")}
    groups["unchanged"] = compare(
        [r for r in panel if r["stage"] == "transfer" and r["shape"] == "identical"]
    )
    groups["intermittent"] = compare(
        [r for r in panel if r["stage"] == "challenge" and r["shape"].startswith("swap")]
    )
    groups["half"] = compare([r for r in panel if r["shape"] == "swap50"])
    groups["mixed"] = compare([r for r in panel if r["shape"] in ("mixed1", "mixed2")])
    weighted = sum(WEIGHTS[k] * item["gain"] for k, item in groups.items()) / 100
    rms = sqrt(fmean(min(0, accuracy(r, name) - accuracy(r, "K10")) ** 2 for r in panel))
    costs = [r["metrics"][name]["mean"] for r in rows]
    peak = max(costs)
    misses = sum(x > 20 for x in costs)
    utility = weighted - 0.25 * rms - 0.015 * max(0, peak - 19.65)
    return dict(
        name=name,
        groups=groups,
        weighted=weighted,
        downside=rms,
        peak=peak,
        over20=misses,
        utility=utility,
        rank=[misses > 0, max(0, peak - 20), -utility, peak, name],
    )


def select(doc: Row) -> Row:
    from bench.next_eval import verify_report

    verify_report(doc)
    p = doc["protocol"]
    if (
        p["mode"] != "development"
        or set(p["candidates"]) != set(METHODS)
        or len(doc["rows"]) != 1084
        or doc["eligible_for_ci"] is not False
    ):
        raise ValueError("full second development comparison required")
    designs: Row = {}
    for n, m in DESIGNS:
        results = [r for r in doc["rows"] if r["n"] == n and r["m"] == m]
        ranking = sorted([grade(method, results) for method in METHODS], key=lambda r: r["rank"])
        winner = ranking[0]
        designs[f"{n}:{m}"] = dict(
            pick=winner["name"], ranking=ranking, screen_affordable=winner["over20"] == 0
        )
    return dict(
        version=VERSION,
        weights=WEIGHTS,
        eligible_for_ci=False,
        registration=doc["registration"],
        seed=doc["seed"],
        report=doc["report_sha256"],
        policies=p["policies"],
        designs=designs,
    )


def main() -> None:
    from bench.tuned.archive import read

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    selection = select(read(args.report))
    write(args.out, selection)
    print({k: d["pick"] for k, d in selection["designs"].items()})
    print(digest(selection))


if __name__ == "__main__":
    main()
