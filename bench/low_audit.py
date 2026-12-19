"""Read-only numerical audit. Run python -m bench.low_audit SUMMARY[.gz].

Rebuild the gates from the submitted counts and paired stream moments using
the independent ledger audit formulas. Checks registration and seed binding,
not the beacon signature's authenticity, tape provenance or the order of
charges. Verifying paths and reproducing the moments requires tape replay.
Exit 0 for consistent summaries (including misses), 3 for invalid evidence.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import zlib
from collections.abc import Sequence
from hashlib import sha256
from importlib import import_module
from math import log, sqrt
from pathlib import Path
from typing import Any

from bench.ledger_bounds import ENDPOINTS, Row, binomial, cost_upper, match, penalty, require

HERE = Path(__file__).resolve().parent
COUNTS = dict(
    stress=60_000, historical=300_000, other=60_000, outside=20_000, low=60_000, boundary=200_000
)
WIDTHS = dict(stress=432, historical=144, other=508, outside=236, low=432, boundary=16)
POWER = 0.015 / (144 + 12 + 1 + 2 + 1 + 2)
DIAG = 0.005 / (4 * (16 + 6 * 8) + 2)
DIAGNOSTICS = {
    f"{arm}_{scope}" for arm in ("uniform", "contract", "both") for scope in ("law", "shared")
}
BASE = {"K10", "candidate", "prior", "apex"}


def _unique(items: list[tuple[str, Any]]) -> Row:
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def _read(path: Path) -> Row:
    raw = path.read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    return json.loads(raw, object_pairs_hook=_unique)


def _digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("ascii")).hexdigest()


def registered(report: Row) -> dict[str, list[Row]]:
    grid: dict[str, list[Row]] = import_module("bench.low_study").roster()
    doc = _read(HERE / "low_registration.json")
    p = doc["protocol"]
    b = _read(HERE / "low_beacon.json")
    h = _digest(p)
    require(doc["registration"] == h == b["registration"] == report["registration"], "registration")
    require(type(p["round"]) is int and p["round"] > 0, "round")
    match(p["stage"], "confirmation", "wrong stage")
    for key in ("trial", "live_authorized", "eligible_for_ci"):
        match(p[key], False, key)
    match(p["capacity"], 60, "capacity")
    match(p["opening"], 0, "opening")
    match(p["draws"], 133_440_000, "draws")
    require(type(p["finalists"]) is list and len(p["finalists"]) == 1, "finalist count")
    require(re.fullmatch("[0-9a-f]{64}", p["selection"]) is not None, "selection digest")
    match(b["round"], p["round"], "beacon round")
    match(p["counts"], COUNTS, "registered counts")
    match(p["roster"], _digest(grid), "registered roster")
    require(re.fullmatch("[0-9a-f]{192}", b["signature"]) is not None, "signature")
    entropy = sha256(bytes.fromhex(b["signature"])).hexdigest()
    match(entropy, b["randomness"], "beacon randomness")
    match(report["seed"], sha256((h + entropy).encode("ascii")).hexdigest(), "seed")
    match(report["policy"], p["policy"], "selected policy")
    return grid


def _mass(v: list[int], n: int, width: int, label: str) -> None:
    require(
        type(v) is list
        and len(v) == width
        and all(type(i) is int and i >= 0 for i in v)
        and sum(v) == n,
        label,
    )


def _guard(pair: Row, n: int) -> Row:
    w, lost = pair["wins"], pair["losses"]
    gap = (w - lost) / n
    parts = dict(
        hoeffding=max(-1.0, gap - sqrt(-2 * log(POWER / 2) / n)),
        empirical_bernstein=max(-1.0, gap - penalty(w - lost, w + lost, n, 2, POWER / 2)),
    )
    lower = max(parts.values())
    return dict(
        **pair,
        delta=gap,
        lower=lower,
        lower_components=parts,
        noninferior=lower > -0.01,
        superior=lower > 0,
    )


def _cell(name: str, i: int, c: Row, r: Row, n: int) -> Row:
    label = f"{name}/{i}"
    h, counts, charges, cuts, pairs = (
        r[k] for k in ("hist", "counts", "launches", "cut", "paired")
    )
    diag = name == "low" or (name == "boundary" and i < 8)
    arms = BASE | DIAGNOSTICS if diag else BASE
    require(
        counts.keys() == arms
        and charges.keys() == BASE - {"K10"}
        and cuts.keys() == {"candidate", "prior"},
        label + " arms",
    )
    for v in counts.values():
        _mass(v, n, 4, label + " verdicts")
    _mass(h, n, 42, label + " histogram")
    require(not h[1] and not any(h[::2]), label + " support")
    total = sum(j * k for j, k in enumerate(h))
    match(charges["candidate"], total, label + " total")
    for x in charges.values():
        require(type(x) is int and 3 * n <= x <= 41 * n and (x - n) % 2 == 0, label + " launches")
    for arm, k in cuts.items():
        require(type(k) is int and 0 <= k <= counts[arm][1], label + " cuts")
    require(cuts["candidate"] <= sum(h[19:41]), label + " cut support")
    saved = charges["apex"] - charges["prior"]
    require(
        2 * cuts["prior"] <= saved <= 22 * cuts["prior"]
        and all(counts["prior"][k] <= counts["apex"][k] for k in (0, 2, 3))
        and 0 <= counts["prior"][1] - counts["apex"][1] <= cuts["prior"],
        label + " prior",
    )

    require(
        pairs.keys() == (arms - {"candidate"} if c["target"] is not None else set()),
        label + " pairs",
    )
    for a, pair in pairs.items():
        if c["target"] is None:
            raise ValueError(label + " unexpected boundary pair")
        code = 1 + c["target"]
        ours = counts["candidate"][code]
        require(pair.keys() == {"wins", "losses", "ties"}, label + " pair fields")
        w, lost = pair["wins"], pair["losses"]
        _mass([w, lost, pair["ties"]], n, 3, label + " pair")
        require(
            w <= ours and lost <= n - ours and w - lost == ours - counts[a][code],
            label + " alignment",
        )
    expected: Row = dict(
        index=i, counts=counts, launches=charges, cut=cuts, paired=pairs, hist=h, mean=total / n
    )
    if name in ("stress", "historical", "other"):
        expected["upper"] = cost_upper(h, n)
    if name == "historical":
        expected["guard"] = _guard(pairs["K10"], n)
    if name == "boundary" or (
        name in ("stress", "historical", "other") and c["layout"] in ("taskwise", "independent")
    ):
        allowed = {2: 1 / 72, 0: 1 / 50} if c["n"] == 200 else {2: 1 / 40, 0: 1 / 40}
        expected["error"] = [
            dict(
                code=k,
                allowed=v,
                upper=binomial(counts["candidate"][k], n, 0.015 / (648 + 32 + 32)),
            )
            for k, v in allowed.items()
            if k - 1 != c["target"]
        ]
        if name == "boundary":
            expected["intervals"] = {
                a: [
                    dict(
                        code=k,
                        allowed=v,
                        rate=counts[a][k] / n,
                        lower=1 - binomial(n - counts[a][k], n, DIAG),
                        upper=binomial(counts[a][k], n, DIAG),
                    )
                    for k, v in allowed.items()
                ]
                for a in arms - {"candidate", "prior", "apex"}
            }
    match(r, expected, label)
    return expected


def _groups(name: str, laws: list[Row], rows: list[Row], n: int) -> Row:
    groups: Row = {}
    for c, r in zip(laws, rows, strict=True):
        t = c["target"]
        if t is None:
            continue
        labels = {"all", f"{c['n']}:{c['m']}"}
        if name == "historical":
            labels.add(f"{c['stage']}/endpoint/{c['shape']}")
        if name == "stress":
            s = "swap" if c["shape"].startswith("swap") else "no-swap"
            labels.update((s, c["shape"], c["layout"], s + "/" + c["layout"]))
        if name in ("low", "outside"):
            pop = c["population"]
            labels.update((c["family"], pop))
            if c["family"] == "loss_curve" and c["quarters"] in (2, 3, 5):
                for key in (pop, "DB", "AB"):
                    if pop in key and not (name == "low" and key == "AB"):
                        labels.update((key, f"{key}/{c['quarters']}"))
        for label in labels:
            g = groups.setdefault(label, {})
            for a, v in r["counts"].items():
                z = g.setdefault(a, dict(draws=0, correct=0, wrong=0, errors=0, launches=0, cut=0))
                z["draws"] += n
                z["correct"] += v[t + 1]
                z["wrong"] += v[1 - t]
                z["errors"] += v[3]
                z["launches"] += r["launches"].get(a, 20 * n)
                z["cut"] += r["cut"].get(a, 0)
    for g in groups.values():
        for z in g.values():
            z.update(rate=z["correct"] / z["draws"], mean=z["launches"] / z["draws"])
    return groups


def _limits(name: str, groups: Row, reported: Row, n: int) -> Row:
    contrasts = {}
    if name == "historical":
        for key in ENDPOINTS:
            contrasts[key] = (key, {"candidate": 1, "K10": -1})
    if name in ("stress", "low"):
        contrasts.update(
            vs_K10=("all", {"candidate": 1, "K10": -1}),
            retention=("all", {"candidate": 1, "apex": -1}),
        )
    if name == "low":
        contrasts.update(
            vs_prior=("all", {"candidate": 1, "prior": -1}),
            prior_deficit=("all", {"K10": 1, "prior": -1}),
            attribution=("all", {"K10": 1, "prior": 1, "contract_law": -2}),
        )
    out: Row = {}
    for key, (label, weights) in contrasts.items():
        group = groups[label]
        scale = sum(i for i in weights.values() if i > 0)
        width = group["candidate"]["draws"] // n
        units = width * scale
        diff = sum(group[k]["correct"] * w for k, w in weights.items())
        s = reported[key]["squares"]
        require(
            type(s) is int
            and abs(diff) <= s <= n * units**2
            and (s - diff) % 2 == 0
            and s * n >= diff**2,
            key + " second moment",
        )
        alpha = DIAG if key in ("prior_deficit", "attribution") else POWER
        radius = penalty(diff, s, n, 2 * units, alpha)
        out[key] = dict(
            sum=diff,
            squares=s,
            streams=n,
            per_stream=width,
            scale=scale,
            gap=diff / (n * units),
            lower=(diff / n - radius) / units,
        )
        if name == "low" and key == "vs_K10":
            out[key]["upper"] = (diff / n + radius) / units
    match(reported, out, name + " contrasts")
    return out


def audit(report: Row) -> dict[str, bool]:
    for key in ("trial", "eligible_for_ci", "live_authorized"):
        match(report[key], False, key)
    for key in ("policy", "tapes"):
        require(re.fullmatch("[0-9a-f]{64}", report[key]) is not None, key)
    flags = validate_results(report["results"], registered(report), COUNTS)
    match(report["checks"], flags, "checks")
    match(report["simulation_pass"], all(flags.values()), "simulation_pass")
    return flags


def _unconditional(item: Row, n: int, laws: list[Row]) -> None:
    """These descriptive totals are never included in the gate families."""
    campaigns = n * len(laws)
    draws = n * sum(c["target"] is not None for c in laws)
    c, w, e, d = (item[k] for k in ("correct", "wrong", "errors", "launches"))
    require(
        all(type(k) is int and k >= 0 for k in (c, w, e, d))
        and c + w <= draws
        and c + w + e <= campaigns
        and 3 * campaigns <= d <= 20 * campaigns
        and (d - campaigns) % 2 == 0,
        "unconditional totals",
    )
    peak = round(item["peak"] * n)
    require(d <= peak * len(laws) and peak <= 41 * n and (peak - n) % 2 == 0, "unconditional peak")
    match(
        item,
        dict(
            correct=c,
            wrong=w,
            errors=e,
            draws=draws,
            rate=c / draws,
            campaigns=campaigns,
            launches=d,
            mean=d / campaigns,
            peak=peak / n,
        ),
        "unconditional",
    )


def validate_results(
    results: Row, grid: dict[str, list[Row]], counts: dict[str, int]
) -> dict[str, bool]:
    """Check one complete roster. The caller supplies the stage-specific sizes."""
    match({k: len(v) for k, v in grid.items()}, WIDTHS, "roster widths")
    require(results.keys() == grid.keys(), "cohorts")
    limits: Row = {}
    costs: list[float] = []
    guards: list[float] = []
    errors: list[bool] = []
    history = results["boundary"]["active"] == 0
    for name, cells in grid.items():
        section = results[name]
        n = counts[name]
        match(section["streams"], n, name + " streams")
        if name in ("stress", "historical", "other", "low"):
            _unconditional(section["unconditional"], n, cells)
        rows = [
            _cell(name, i, c, r, n)
            for i, (c, r) in enumerate(zip(cells, section["cells"], strict=True))
        ]
        costs.extend(r["upper"] for r in rows if "upper" in r)
        guards.extend(r["guard"]["lower"] for r in rows if "guard" in r)
        errors.extend(e["upper"] <= e["allowed"] for r in rows for e in r.get("error", []))
        active = section["active"]
        if history:
            require(type(active) is int and 0 <= active <= n * (len(cells) - 16), name + " history")
        else:
            match(active, n * len(cells), name + " active")
        if not active:
            for r in rows:
                for field in ("counts", "launches", "cut"):
                    match(r[field]["candidate"], r[field]["prior"], name + " fallback " + field)
        if name == "boundary":
            enabled = [
                _cell(name, i, c, r, n)
                for i, (c, r) in enumerate(zip(cells, section["enabled"], strict=True))
            ]
            errors.extend(e["upper"] <= e["allowed"] for r in enabled for e in r["error"])
            require(
                sum(r["launches"]["candidate"] for r in enabled) <= 20 * n * len(cells),
                "enabled budget",
            )
            for actual, forced in zip(rows, enabled, strict=True):
                for field in ("counts", "launches", "cut"):
                    for arm in actual[field].keys() - {"candidate"}:
                        match(forced[field][arm], actual[field][arm], "enabled reference")
            if not history:
                match(enabled, rows, "nonrouted boundary")
        for arm in ("candidate", "prior"):
            require(sum(r["launches"][arm] for r in rows) <= 20 * n * len(rows), name + " budget")
        excess = section["max_excess"]
        require(type(excess) is int and 0 <= excess <= 60, name + " window")
        cold = section["cold"]
        c, x, d = cold["correct"], cold["cut"], cold["launches"]
        require(
            all(type(j) is int and j >= 0 for j in (c, x, d))
            and c + x <= n
            and (name != "boundary" or c == 0)
            and x <= sum(r["cut"]["candidate"] for r in rows)
            and 3 * n + 16 * x <= d <= 19 * n
            and (d - n) % 2 == 0,
            name + " cold",
        )
        groups = _groups(name, cells, rows, n)
        match(section["groups"], groups, name + " groups")
        limits[name] = _limits(name, groups, section["limits"], n)
    require((len(costs), len(guards), len(errors)) == (1084, 144, 712), "family sizes")
    low = limits["low"]
    gap = low["vs_K10"]
    level = "unresolved"
    if gap["lower"] > -0.01 and gap["upper"] < 0.01:
        level = "parity"
    if gap["lower"] > 0:
        level = "superiority"
    match(results["low"]["classification"], level, "classification")
    match(
        results["low"]["attribution"],
        min(low[k]["lower"] for k in ("prior_deficit", "attribution")) > 0,
        "attribution",
    )
    flags = dict(
        window=True,
        cap=True,
        peak=max(costs) <= 20,
        directions=all(errors),
        guards=min(guards) > -0.01,
        endpoints=all(x["lower"] > 0 for x in limits["historical"].values()),
        lead=limits["stress"]["vs_K10"]["lower"] > 0,
        retention=limits["stress"]["retention"]["lower"] > -0.01,
        low_retention=low["retention"]["lower"] > -0.01,
        low_improvement=low["vs_prior"]["lower"] > 0,
        low_parity_or_lead=level != "unresolved",
    )
    return flags


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        flags = audit(_read(args.path))
    except (
        OSError,
        ImportError,
        ArithmeticError,
        ValueError,
        TypeError,
        LookupError,
        AttributeError,
        EOFError,
        zlib.error,
    ) as exc:
        print("Invalid summary.", exc, file=sys.stderr)
        return 3
    print("Numerical audit passed. Window compliance requires tape replay.")
    print("Recorded gate failures", [k for k, v in flags.items() if not v])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
