"""Independently recount Bench-1's campaign records and verify both released tables and figure."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from functools import cache
from pathlib import Path
from statistics import NormalDist, fmean, variance
from typing import Any, TypedDict


class DecisionRecord(TypedDict):
    verdict: str
    stop_round: int
    launches: int


class Campaign(TypedDict):
    cell: str
    index: int
    theta: float
    redraws: int
    methods: dict[str, DecisionRecord]


class Cell(TypedDict):
    name: str
    seed: str
    regime: str
    target: float
    records: list[Campaign]
    redraws: int
    seconds: float
    exact_seconds: float
    exact_campaigns: int


class Rate(TypedDict):
    count: int
    rate: float
    low: float
    high: float
    reading: str


class Metric(TypedDict):
    n: int
    rates: dict[str, float]
    wrong: dict[str, Rate]
    mean_launches: float
    p90_launches: int
    mean_decision_round: float | None


class HolmRow(TypedDict):
    p_block: float
    p_pass: float
    p_regime: float
    p_holm: float
    violated: bool


class Expectations(TypedDict):
    E1: bool
    E2_round: bool
    E2_default: bool
    holm: dict[str, HolmRow]
    E4: list[float]


class Tables(TypedDict):
    cells: dict[str, dict[str, Metric]]
    expectations: Expectations


NAMES = {
    "arci_default": "ARCI default",
    "arci_round": "ARCI round",
    "tango": "Tango",
    "bootstrap": "Paired round bootstrap",
    "bayesian": "Bayesian sequential (working model)",
    "obf": "O'Brien-Fleming",
    "mcnemar": "Exact McNemar",
}


def render(tables: Tables, cells: list[Cell], quick: bool) -> str:
    lines = [
        "# Bench-1 comparison",
        "",
        "Quick validation run (1/100 campaign counts)." if quick else "Registered run.",
        "",
        "Rates are proportions. Brackets give one-sided 97.5% Clopper-Pearson "
        "limits. Outside its directional null the wrong-verdict rate is zero by definition. "
        "A dash marks an empty decision set. "
        "P90 uses nearest rank. Decision rounds average decisive campaigns only.",
        "",
        "The Bayesian working model pools tasks and ignores pairing and heterogeneity. "
        "In validity cells all methods share the first fifth of the campaigns and both "
        "ARCI methods continue on the remaining campaigns.",
        "",
        "R4 truth averages the finite 100-round incident law from an inactive start. "
        "When both reading criteria hold, controlled takes precedence in registration order. "
        "The paired bootstrap uses linearly interpolated percentiles (type 7).",
        "",
        "![Wrong-verdict rates by regime](wrong-verdicts.svg)",
    ]
    for cell in cells:
        name = cell["name"]
        lines += [
            "",
            f"## {name}",
            "",
            f"Seed `{cell['seed']}` · redraws {cell['redraws']}",
            "",
            "| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | "
            "Mean launches | P90 launches | Mean decision round |",
            "|---|---:|---|---|---:|---:|---:|---:|---:|",
        ]
        rows = tables["cells"][name]
        for method, label in NAMES.items():
            if method == "mcnemar":
                continue
            m = rows[method]
            errors = []
            for v in ("PASS", "BLOCK"):
                w = m["wrong"][v]
                if w["reading"] == "outside null":
                    errors.append(f"{w['rate']:.5f} (outside null)")
                else:
                    errors.append(
                        f"{w['rate']:.5f} [{w['low']:.5f}, {w['high']:.5f}] {w['reading']}"
                    )
            rnd = m["mean_decision_round"]
            last = "—" if rnd is None else f"{rnd:.3f}"
            lines.append(
                f"| {label} | {m['n']} | {' | '.join(errors)} | "
                f"{m['rates']['INCONCLUSIVE']:.5f} | {m['rates']['decisive']:.5f} | "
                f"{m['mean_launches']:.3f} | {m['p90_launches']} | {last} |"
            )
        m = rows["mcnemar"]
        mround = m["mean_decision_round"]
        last = "—" if mround is None else f"{mround:.3f}"
        lines += [
            "",
            "**McNemar, no-difference null**",
            "",
            "| n | Better | Worse | No difference shown | Decisive | Mean launches | "
            "P90 launches | Mean decision round |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|",
            f"| {m['n']} | {m['rates']['better']:.5f} | {m['rates']['worse']:.5f} | "
            f"{m['rates']['no difference shown']:.5f} | {m['rates']['decisive']:.5f} | "
            f"{m['mean_launches']:.3f} | {m['p90_launches']} | {last} |",
        ]
    e = tables["expectations"]
    diff, lo, hi = e["E4"]
    lines += [
        "",
        "## Registered expectations",
        "",
        f"- E1, both R1 readings controlled for each ARCI method: {e['E1']}.",
        f"- E2, all eight round readings controlled: {e['E2_round']}. "
        f"Default violated in at least one shock regime after Holm: {e['E2_default']}.",
        "- E3, R4 is descriptive only.",
        f"- E4, R1 at zero, paired mean launches (round minus default): {diff:.3f} "
        f"(paired normal 95% interval [{lo:.3f}, {hi:.3f}]).",
        "",
        "Holm at 0.05 over the two shock regimes. Within each regime the smaller "
        "one-sided exact binomial p-value is Bonferroni-adjusted for the two directions. "
        "A violation also requires the corresponding registered reading.",
        "",
        "| Regime | Wrong BLOCK at zero p | Wrong PASS at margin p | Regime p | Holm p | "
        "Violated |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for regime, h in e["holm"].items():
        lines.append(
            f"| {regime} | {h['p_block']:.6g} | {h['p_pass']:.6g} | "
            f"{h['p_regime']:.6g} | {h['p_holm']:.6g} | {h['violated']} |"
        )
    return "\n".join(lines) + "\n"


def figure(tables: Tables, cells: list[Cell]) -> str:
    """Six panels, shared axes, one series per margin method (McNemar has another null)."""
    chunks = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 550">',
        "<title>Wrong-verdict rates by regime and target difference</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="12" fill="#172333">',
        '<text x="20" y="24" font-size="18">Wrong PASS or wrong BLOCK, by regime</text>',
        '<text x="20" y="47">Horizontal axis: target θ (percentage points). '
        "At the margin both verdicts count. R4 is descriptive.</text>",
    ]
    methods = [m for m in NAMES if m != "mcnemar"]
    colors = ("#004488", "#dd8800", "#228833", "#bb3366", "#663399", "#555555")
    for j, method in enumerate(methods):
        x, y = 20 + (j % 3) * 335, 71 + 18 * (j // 3)
        chunks.append(
            f'<path d="M{x} {y}h20" stroke="{colors[j]}" stroke-width="3"/>'
            f'<text x="{x + 25}" y="{y + 4}">{NAMES[method]}</text>'
        )
    for i, regime in enumerate(dict.fromkeys(c["regime"] for c in cells)):
        group = [c for c in cells if c["regime"] == regime]
        x, y = 44 + 335 * (i % 3), 140 + 210 * (i // 3)
        chunks.append(f'<text x="{x}" y="{y - 12}" font-weight="bold">{regime}</text>')
        for pct in (0, 50, 100):
            h = y + 145 * (1 - pct / 100)
            chunks.append(
                f'<path d="M{x} {h}h270" stroke="#ccc"/>'
                f'<text x="{x - 5}" y="{h + 4}" text-anchor="end">{pct}%</text>'
            )
        for c in group:
            xpos = x - c["target"] * 1350
            chunks.append(
                f'<text x="{xpos}" y="{y + 162}" text-anchor="middle">{c["target"] * 100:g}</text>'
            )
        for j, method in enumerate(methods):
            points = []
            for c in group:
                wrong = tables["cells"][c["name"]][method]["wrong"]
                rate = sum(v["rate"] for v in wrong.values())
                points.append(f"{x - c['target'] * 1350:.2f},{y + 145 * (1 - rate):.2f}")
            chunks.append(
                f'<polyline fill="none" stroke="{colors[j]}" stroke-width="1.8" '
                f'points="{" ".join(points)}"><title>{NAMES[method]}</title></polyline>'
            )
    return "\n".join([*chunks, "</g></svg>", ""])


def beta_cdf(a: int, b: int, x: float) -> float:
    """Regularized incomplete beta, via a continued fraction on the shorter tail."""
    if x == 0 or x == 1:
        return x
    if x > (a + 1) / (a + b + 2):
        return 1 - beta_lower(b, a, 1 - x)
    return beta_lower(a, b, x)


def beta_lower(a: int, b: int, x: float) -> float:
    front = (
        math.exp(
            math.lgamma(a + b)
            - math.lgamma(a)
            - math.lgamma(b)
            + a * math.log(x)
            + b * math.log1p(-x)
        )
        / a
    )
    c = 1.0
    d = 1 / (1 - (a + b) * x / (a + 1))
    value = d
    for k in range(1, 1000):
        for coef in (
            k * (b - k) * x / ((a + 2 * k - 1) * (a + 2 * k)),
            -(a + k) * (a + b + k) * x / ((a + 2 * k) * (a + 2 * k + 1)),
        ):
            d = 1 / (1 + coef * d)
            c = 1 + coef / c
            ratio = c * d
            value *= ratio
        if abs(ratio - 1) < 2e-15:
            return front * value
    raise ArithmeticError("incomplete beta did not converge")


@cache
def cp(k: int, n: int) -> tuple[float, float]:
    def quantile(a: int, b: int, p: float) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(55):
            mid = (hi + lo) / 2
            if beta_cdf(a, b, mid) < p:
                lo = mid
            else:
                hi = mid
        return (hi + lo) / 2

    return (
        quantile(k, n - k + 1, 0.025) if k else 0.0,
        quantile(k + 1, n - k, 0.975) if k < n else 1.0,
    )


def recount(cells: list[Cell], quick: bool) -> Tables:
    standard = 20 if quick else 2000
    groups: dict[str, dict[str, Metric]] = {}
    paired: list[int] = []
    regimes = ("R1", "R2a", "R2b", "R3-0.25", "R3-0.6", "R4")
    expected = {f"{r}/theta={t:.2f}" for r in regimes for t in (0, -0.03, -0.05, -0.1, -0.2)}
    for cell in cells:
        name, target, regime = cell["name"], cell["target"], cell["regime"]
        records = cell["records"]
        more = regime != "R4" and target in (0, -0.1)
        if (
            name not in expected
            or name in groups
            or name != f"{regime}/theta={target:.2f}"
            or len(records) != standard * (5 if more else 1)
        ):
            raise ValueError(f"unexpected or incomplete cell {name}")
        seed_bytes = hashlib.sha256(f"20261130|{name}".encode("ascii")).digest()
        if str(int.from_bytes(seed_bytes, "big")) != cell["seed"]:
            raise ValueError(f"incorrect cell seed for {name}")
        if sum(row["redraws"] for row in records) != cell["redraws"]:
            raise ValueError("redraw count mismatch")
        for i, row in enumerate(records):
            roster = set(NAMES) if i < standard else {"arci_default", "arci_round"}
            if (
                row["index"] != i
                or row["cell"] != name
                or row["theta"] != target
                or row["methods"].keys() != roster
                or row["redraws"] < 0
            ):
                raise ValueError(f"invalid campaign {name}/{i}")
        groups[name] = {}
        for method in NAMES:
            ds = [r["methods"][method] for r in records if method in r["methods"]]
            null = "no difference shown" if method == "mcnemar" else "INCONCLUSIVE"
            labels = ("better", "worse", null) if method == "mcnemar" else ("PASS", "BLOCK", null)
            for d in ds:
                stop = d["stop_round"]
                if (
                    stop not in range(1, 101)
                    or d["launches"] != 1 + 2 * stop
                    or d["verdict"] not in labels
                    or (
                        (d["verdict"] == null or method in ("bootstrap", "mcnemar", "tango"))
                        and stop != 100
                    )
                    or (method == "obf" and stop % 20)
                ):
                    raise ValueError(f"invalid decision in {name}/{method}")
            hist = Counter(d["verdict"] for d in ds)
            decided = [d["stop_round"] for d in ds if d["verdict"] != null]
            costs = sorted(d["launches"] for d in ds)
            n = len(ds)
            rates = {label: hist[label] / n for label in labels}
            rates["decisive"] = len(decided) / n
            wrong: dict[str, Rate] = {}
            if method != "mcnemar":
                for label, applies in (("PASS", target <= -0.1), ("BLOCK", target >= -0.1)):
                    events = hist[label] if applies else 0
                    lo, hi = cp(events, n)
                    reading = "indeterminate"
                    if hi <= 0.035:
                        reading = "controlled"
                    elif lo > 0.025:
                        reading = "violated"
                    wrong[label] = {
                        "count": events,
                        "rate": events / n,
                        "low": lo,
                        "high": hi,
                        "reading": "descriptive" if regime == "R4" else reading,
                    }
                    if not applies:
                        wrong[label]["reading"] = "outside null"
            groups[name][method] = {
                "n": n,
                "rates": rates,
                "wrong": wrong,
                "mean_launches": fmean(costs),
                "p90_launches": costs[(9 * n - 1) // 10],
                "mean_decision_round": fmean(decided) if decided else None,
            }
        if target == 0 and regime == "R1":
            paired = [
                r["methods"]["arci_round"]["launches"] - r["methods"]["arci_default"]["launches"]
                for r in records
            ]
    if groups.keys() != expected:
        raise ValueError("missing cells")

    def readings(regime: str, method: str) -> list[Rate]:
        return [
            groups[f"{regime}/theta={t:.2f}"][method]["wrong"][v]
            for t, v in ((0, "BLOCK"), (-0.1, "PASS"))
        ]

    holm: dict[str, HolmRow] = {}
    for r in ("R2a", "R2b"):
        rows = readings(r, "arci_default")
        n = groups[f"{r}/theta=0.00"]["arci_default"]["n"]
        ps = [beta_cdf(s["count"], n - s["count"] + 1, 0.025) if s["count"] else 1.0 for s in rows]
        holm[r] = {
            "p_block": ps[0],
            "p_pass": ps[1],
            "p_regime": min(1.0, 2 * min(ps)),
            "p_holm": 1.0,
            "violated": False,
        }
    prev = 0.0
    for i, r in enumerate(sorted(holm, key=lambda r: holm[r]["p_regime"])):
        h = holm[r]
        prev = max(prev, min(1.0, (2 - i) * h["p_regime"]))
        h["p_holm"] = prev
        h["violated"] = prev <= 0.05 and any(
            s["reading"] == "violated" for s in readings(r, "arci_default")
        )
    avg = fmean(paired)
    width = NormalDist().inv_cdf(0.975) * math.sqrt(variance(paired) / len(paired))
    return {
        "cells": groups,
        "expectations": {
            "E1": all(
                x["reading"] == "controlled"
                for m in ("arci_default", "arci_round")
                for x in readings("R1", m)
            ),
            "E2_round": all(
                x["reading"] == "controlled"
                for r in regimes[1:-1]
                for x in readings(r, "arci_round")
            ),
            "E2_default": any(h["violated"] for h in holm.values()),
            "holm": holm,
            "E4": [avg, avg - width, avg + width],
        },
    }


def close(left: Any, right: Any) -> bool:
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(close(v, right[k]) for k, v in left.items())
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            close(a, b) for a, b in zip(left, right, strict=True)
        )
    if isinstance(left, float) and isinstance(right, (float, int)):
        return math.isclose(left, right, abs_tol=2e-12, rel_tol=1e-10)
    return left == right


def verify(path: Path) -> None:
    data = json.loads(path.read_bytes())
    if data["base_seed"] != 20261130:
        raise ValueError("unregistered base seed")
    cells: list[Cell] = data["cells"]
    quick: bool = data["quick"]
    result = recount(cells, quick)
    if not close(result, data["tables"]):
        raise ValueError("recount disagrees with results.json tables")
    if render(result, cells, quick) != path.with_name("RESULT-tables.md").read_text(
        encoding="utf-8"
    ):
        raise ValueError("recount disagrees with Markdown")
    if figure(result, cells) != path.with_name("wrong-verdicts.svg").read_text(encoding="utf-8"):
        raise ValueError("recount disagrees with figure")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    verify(parser.parse_args().results)
    print("Independent recount matches JSON, Markdown and figure.")
