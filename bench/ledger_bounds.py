"""Read-only numerical audit of launch-ledger/1. Run python -m bench.ledger_bounds FILE.

Accept plain or gzip JSON. Exit 0 for consistent evidence, including a statistical
miss, 3 for invalid evidence. Rebuild the decision bounds and check the reported
marginal counts, conditional on the supplied sufficient statistics. Stream order,
individual pairings, window compliance, tape authenticity and beacon provenance
need separate verification. Descriptive low vs K10 is outside the 159 power tests.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import zlib
from collections.abc import Sequence
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from math import expm1, fsum, isfinite, log, sqrt
from pathlib import Path
from typing import Any

Row = dict[str, Any]
HERE = Path(__file__).resolve().parent
REGISTRATION = "8a66d10afd6ace28b2d56267d747e6c37c3d488362889278f99aa88ff1fcbcab"
SEED = "27b24016ce892bcc3c91d62e81158d85ec4cda5375732c929dcfc0bfdb07eb94"
STREAMS = dict(stress=60_000, historical=300_000, other=60_000, outside=20_000, low=20_000)
POWER = 0.015 / 159
ENDPOINTS = (
    *(
        f"{s}/endpoint/{k}"
        for s in ("primary", "transfer")
        for k in ("identical", "swap_zero", "uniform_2m", "conc_det_2m")
    ),
    *(f"challenge/endpoint/swap{k}" for k in (50, 75, 90, 95)),
)


def require(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def match(actual: Any, expected: Any, label: str) -> None:
    require(type(actual) is type(expected), label)
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), label)
        for key, value in expected.items():
            match(actual[key], value, f"{label}/{key}")
    elif isinstance(expected, list):
        require(len(actual) == len(expected), label)
        for a, b in zip(actual, expected, strict=True):
            match(a, b, label)
    elif isinstance(expected, float):
        require(isfinite(actual) and abs(actual - expected) <= 1e-12, label)
    else:
        require(actual == expected, label)


def _unique(items: list[tuple[str, Any]]) -> Row:
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def _read(path: Path) -> Row:
    raw = path.read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    return json.loads(raw, object_pairs_hook=_unique)


def _hash(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("ascii")).hexdigest()


def roster() -> dict[str, list[Row]]:
    doc = _read(HERE / "ledger_registration.json")
    p = doc["protocol"]
    beacon = _read(HERE / "ledger_beacon.json")
    require(
        doc["registration"] == _hash(p) == beacon["registration"] == REGISTRATION,
        "registration mismatch",
    )
    require(
        beacon["round"] == p["round"]
        and re.fullmatch("[0-9a-f]{192}", beacon["signature"]) is not None,
        "beacon",
    )
    entropy = sha256(bytes.fromhex(beacon["signature"])).hexdigest()
    require(
        entropy == beacon["randomness"]
        and sha256((REGISTRATION + entropy).encode("ascii")).hexdigest() == SEED,
        "beacon seed",
    )
    grid: dict[str, list[Row]] = {k: [] for k in STREAMS}
    for cell in _read(HERE / "apex_scored_registration.json")["protocol"]["cells"]:
        if cell["layout"] == "whole_round_bootstrap":
            grid["historical"].append(cell)
        elif cell["study"] == "stress" and cell["target"] is not None:
            grid["stress"].append(cell)
        else:
            grid["other"].append(cell)
    grid["outside"] = _read(HERE / "apex_oof_registration.json")["protocol"]["cells"]
    grid["low"] = [
        r
        for r in grid["outside"]
        if r["family"] == "loss_curve"
        and r["population"] in ("D", "B")
        and r["quarters"] in (2, 3, 5)
    ] * 18
    require(p["counts"] == STREAMS and _hash(grid) == p["roster"], "roster")
    return grid


@lru_cache(maxsize=24_000)
def binomial(k: int, n: int, alpha: float) -> float:
    """Invert the lower tail for failures, then complement to get the upper limit."""
    if k == n:
        return 1.0
    if k == 0:
        return -expm1(log(alpha) / n)
    return 1 - float(import_module("scipy.special").betaincinv(n - k, k + 1, alpha))


def penalty(total: int, squares: int, n: int, span: int, alpha: float) -> float:
    t = log(2 / alpha)
    variance_of_mean = (n * squares - total**2) / (n**2 * (n - 1))
    return sqrt(2 * t * variance_of_mean) + (7 / 3) * span * t / (n - 1)


def cost_upper(hist: list[int], n: int) -> float:
    a = 0.015 / (1084 * 3)
    total = sum(k * m for k, m in enumerate(hist))
    squares = sum(k * k * m for k, m in enumerate(hist))
    width = 41 - 3
    hoeffding = width * sqrt(-log(a) / (2 * n))
    empirical = penalty(total, squares, n, width, a)
    tails = (binomial(n - sum(hist[:k]), n, a / 19) for k in range(5, 42, 2))
    return min(41, total / n + min(hoeffding, empirical), 3 + 2 * fsum(tails))


def _mass(values: list[int], n: int, size: int, label: str) -> None:
    require(
        type(values) is list
        and len(values) == size
        and all(type(x) is int and x >= 0 for x in values)
        and sum(values) == n,
        label,
    )


def _guard(row: Row, correct: int, n: int, label: str) -> float:
    w, lost = row["wins"], row["losses"]
    _mass([w, lost, row["ties"]], n, 3, label)
    require(w <= correct and lost <= n - correct, label)
    gap = (w - lost) / n
    radii = {
        "hoeffding": sqrt(-2 * log(POWER / 2) / n),
        "empirical_bernstein": penalty(w - lost, w + lost, n, 2, POWER / 2),
    }
    parts = {k: max(-1.0, gap - r) for k, r in radii.items()}
    lower = max(parts.values())
    match(
        row,
        dict(
            wins=w,
            losses=lost,
            ties=n - w - lost,
            delta=gap,
            lower=lower,
            lower_components=parts,
            noninferior=lower > -0.01,
            superior=lower > 0,
        ),
        label,
    )
    return lower


def _contrast(row: Row, n: int, width: int, diff: int, label: str) -> float:
    s = row["squares"]
    require(type(s) is int and abs(diff) <= s <= n * width**2 and (s - diff) % 2 == 0, label)
    retention = label == "retention"
    if retention:
        require(s <= -width * diff, label)
    radius = penalty(diff, s, n, width if retention else 2 * width, POWER)
    lower = (diff / n - radius) / width
    match(
        row,
        dict(sum=diff, squares=s, streams=n, per_stream=width, lower=lower, gap=diff / (n * width)),
        label,
    )
    return lower


def _members(name: str, cells: list[Row]) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for i, c in enumerate(cells):
        if c["target"] is None:
            continue
        labels = {"all", f"{c['n']}:{c['m']}"}
        if name == "historical":
            labels.add(f"{c['stage']}/endpoint/{c['shape']}")
        if name == "stress":
            kind = "swap" if c["shape"].startswith("swap") else "no-swap"
            labels.update((kind, c["shape"], c["layout"], kind + "/" + c["layout"]))
        if "family" in c:
            labels.add(c["family"])
            if c["family"] == "loss_curve" and c["quarters"] in (2, 3, 5):
                for pop in ("DB", "AB"):
                    if c["population"] in pop:
                        labels.update((pop, pop + "/" + str(c["quarters"])))
        for label in labels:
            groups.setdefault(label, []).append(i)
    return groups


def _groups(name: str, cells: list[Row], summary: Row, n: int) -> dict[str, list[int]]:
    groups = _members(name, cells)
    require(summary["groups"].keys() == groups.keys(), name + " groups")
    for label, idx in groups.items():
        key = name + "/" + label
        arms = summary["groups"][label]
        draws = n * len(idx)
        expected = {"ledger", "K10", "apex", "slack_stop"}
        if label == "all":
            expected.update(("hard19", "original", "C22", "C200", "clustered", "reverse"))
        require(arms.keys() == expected, key)
        for arm, r in arms.items():
            c, w, e, d, x = (r[k] for k in ("correct", "wrong", "errors", "launches", "cut"))
            require(
                all(type(j) is int and j >= 0 for j in (c, w, e, d, x)) and c + w + e + x <= draws,
                key,
            )
            if arm == "K10":
                require(d == 20 * draws, key)
            else:
                require(3 * draws <= d <= 41 * draws and (d - draws) % 2 == 0, key)
            if arm in ("apex", "slack_stop", "K10"):
                require(x == 0, key)
            else:
                natural = arms["apex"]
                lost = [natural[k] - r[k] for k in ("correct", "wrong", "errors")]
                require(
                    min(lost) >= 0
                    and sum(lost) <= x
                    and 2 * x <= natural["launches"] - d <= 22 * x,
                    key,
                )
            match(
                r,
                dict(
                    correct=c,
                    wrong=w,
                    errors=e,
                    launches=d,
                    cut=x,
                    draws=draws,
                    mean=d / draws,
                    rate=c / draws,
                ),
                key + "/" + arm,
            )
        totals = dict(correct=0, wrong=0, errors=0, launches=0)
        paired = 0
        for i in idx:
            row = summary["cells"][i]
            target = cells[i]["target"]
            totals["correct"] += row["counts"][1 + target]
            totals["wrong"] += row["counts"][1 - target]
            totals["errors"] += row["counts"][3]
            totals["launches"] += sum(j * v for j, v in enumerate(row["hist"]))
            if name == "historical":
                paired += row["guard"]["wins"] - row["guard"]["losses"]
        require(all(arms["ledger"][k] == v for k, v in totals.items()), key + " ledger mass")
        if name == "historical":
            require(arms["K10"]["correct"] == totals["correct"] - paired, key + " paired mass")
    return groups


def _limits(name: str, cells: list[Row], summary: Row, n: int) -> dict[str, float]:
    groups = _groups(name, cells, summary, n)
    raw = summary["limits"]
    limits: dict[str, float] = {}
    if name in ("stress", "historical", "low"):
        labels = ENDPOINTS if name == "historical" else ("vs_K10", "retention")
        require(set(raw) == {*labels, "cold_correct", "cold_cut"}, name + " limits")
        first = 0
        for key in ("cold_correct", "cold_cut"):
            count = raw[key]["count"]
            require(type(count) is int and count >= 0, key)
            first += count
            match(raw[key], dict(count=count, streams=n), key)
        require(first <= n, "inconsistent cold starts")
        for key in labels:
            label = key if name == "historical" else "all"
            scores = summary["groups"][label]
            other = "apex" if key == "retention" else "K10"
            diff = scores["ledger"]["correct"] - scores[other]["correct"]
            limits[key] = _contrast(raw[key], n, len(groups[label]), diff, key)
    else:
        require(raw == {}, name + " unexpected limits")
    return limits


def audit(report: Row) -> dict[str, bool]:
    grid = roster()
    require(report["registration"] == REGISTRATION and report["seed"] == SEED, "study identity")
    require(re.fullmatch("[0-9a-f]{64}", report["tapes"]) is not None, "tape digest")
    for flag in ("trial", "live_authorized", "eligible_for_ci"):
        match(report[flag], False, flag)
    require(report["results"].keys() == grid.keys(), "incorrect cohorts")
    costs: list[float] = []
    directions: list[bool] = []
    guards: list[float] = []
    bounds: dict[str, dict[str, float]] = {}
    for name, cells in grid.items():
        section = report["results"][name]
        n = STREAMS[name]
        match(section["streams"], n, name)
        spent = 0
        for i, (law, row) in enumerate(zip(cells, section["cells"], strict=True)):
            label = f"{name}/{i}"
            match(row["index"], i, label)
            h, counts = row["hist"], row["counts"]
            _mass(h, n, 42, label)
            _mass(counts, n, 4, label)
            require(not h[1] and not any(h[::2]), label + " stop support")
            launches = sum(j * v for j, v in enumerate(h))
            spent += launches
            match(row["mean"], launches / n, label + " mean")
            if name in ("outside", "low"):
                continue
            costs.append(cost_upper(h, n))
            match(row["upper"], costs[-1], label + " cost")
            if law["layout"] in ("independent", "taskwise"):
                errors: list[Row] = []
                for code, denominator in ((2, 72), (0, 50)):
                    if code - 1 != law["target"]:
                        limit = 1 / (40 if law["n"] == 100 else denominator)
                        upper = binomial(counts[code], n, 0.02 / 648)
                        errors.append(dict(code=code, allowed=limit, upper=upper))
                        directions.append(upper <= limit)
                match(row["error"], errors, label + " directions")
            if name == "historical":
                guards.append(_guard(row["guard"], counts[1 + law["target"]], n, label + " guard"))
        require(spent <= 20 * n * len(cells), name + " aggregate budget")
        bounds[name] = _limits(name, cells, section, n)
        if name == "outside":
            persistent = section["persistent"]
            require(set(persistent) == {r["key"] for r in cells}, "persistent roster")
            for law in cells:
                item = persistent[law["key"]]
                cut, correct = item["cuts"], item["correct"]
                total = round(item["mean"] * n)
                require(
                    type(cut) is int
                    and 0 <= cut <= n
                    and 3 * n <= total <= 20 * n
                    and (total - n) % 2 == 0,
                    "persistent costs",
                )
                match(item["mean"], total / n, "persistent mean")
                if law["target"] is None:
                    require(correct is None, "boundary correctness")
                else:
                    require(
                        type(correct) is int and 0 <= correct <= n - cut, "persistent correctness"
                    )
    require((len(costs), len(directions), len(guards)) == (1084, 648, 144), "family sizes")
    # Successful projection is an upstream prerequisite. Only the aggregate
    # budget and histogram support can be checked without the chronological tapes.
    flags = dict(
        window=True,
        cap=True,
        peak=max(costs) <= 20,
        directions=all(directions),
        guards=min(guards) > -0.01,
        endpoints=min(bounds["historical"].values()) > 0,
        lead=bounds["stress"]["vs_K10"] > 0,
        retention=bounds["stress"]["retention"] > -0.01,
        low_retention=bounds["low"]["retention"] > -0.01,
    )
    match(report["checks"], flags, "checks")
    match(report["simulation_pass"], all(flags.values()), "simulation_pass")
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
    print("Numerical audit passed. Window compliance requires tape verification.")
    print("Recorded gate failures", [k for k, v in flags.items() if not v])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
