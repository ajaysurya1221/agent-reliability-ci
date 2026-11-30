"""Registered Bench-1 simulator. All simulation and reporting use the standard library."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import time
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from functools import cache
from itertools import product, repeat
from pathlib import Path
from random import Random
from statistics import NormalDist, mean, stdev
from typing import NamedTuple

from bench.count_bench import (
    Campaign,
    Cell,
    DecisionRecord,
    Expectations,
    HolmRow,
    Metric,
    Rate,
    Tables,
    figure,
    render,
)

TASKS = 20
ROUNDS = 100
BASE_SEED = 20261130
REGIMES = ("R1", "R2a", "R2b", "R3-0.25", "R3-0.6", "R4")
TARGETS = (0, -3, -5, -10, -20)  # percentage points
STAKES = (Fraction(1, 4), Fraction(1, 2))
MARGIN = Fraction(1, 10)
SHOCK = Fraction(1, 20)
Z = NormalDist().inv_cdf(0.975)
ARCI = ("arci_default", "arci_round")
INC = "INCONCLUSIVE"


def digest_seed(label: str) -> int:
    return int.from_bytes(hashlib.sha256(label.encode("ascii")).digest(), "big")


@cache
def retention(regime: str) -> Fraction:
    """Multiplier of the unshocked difference in the finite campaign expectation."""
    if regime == "R2a":
        return 1 - SHOCK
    if regime == "R2b":
        return 1 - SHOCK / 2
    if regime == "R4":
        previous = two_back = total_active = Fraction()
        for _ in range(ROUNDS):
            start = SHOCK * (1 - previous - two_back)
            total_active += start + previous + two_back
            two_back, previous = previous, start
        return 1 - total_active / (2 * ROUNDS)
    if regime not in REGIMES:
        raise ValueError(regime)
    return Fraction(1)


class Setting(NamedTuple):
    old: list[float]
    new: list[float]
    delta0: Fraction
    theta: Fraction
    redraws: int


def setting(rng: Random, regime: str, target: Fraction) -> Setting:
    weight = retention(regime)
    shift = target / weight
    redraws = 0
    while True:
        old = [Fraction(rng.betavariate(9, 1)) for _ in range(TASKS)]
        if min(old) + shift >= 0:
            break
        redraws += 1
    new = [min(Fraction(1), p + shift) for p in old]
    theta = weight * sum((b - a for a, b in zip(old, new, strict=True)), Fraction()) / TASKS
    if theta != target:
        raise ArithmeticError("post-shock suite difference missed its target")
    return Setting(list(map(float, old)), list(map(float, new)), shift, theta, redraws)


class Round(NamedTuple):
    plus: int  # only the new arm passed
    minus: int  # only the old arm passed
    both: int

    @property
    def difference(self) -> int:
        return self.plus - self.minus


def cutoff(p: float) -> float:
    if p in (0, 1):
        return -math.inf if p == 0 else math.inf
    return NormalDist().inv_cdf(p)


def draw_rounds(rng: Random, design: Setting, regime: str) -> list[Round]:
    old, new = design.old, design.new
    correlated = regime.startswith("R3-")
    shared = residual = 0.0
    if correlated:
        rho = float(regime.split("-")[1])
        shared, residual = math.sqrt(rho), math.sqrt(1 - rho)
        old, new = list(map(cutoff, old)), list(map(cutoff, new))
    margins = list(zip(old, new, strict=True))
    rounds: list[Round] = []
    remaining = 0
    arm = ""
    for _ in range(ROUNDS):
        if regime in ("R2a", "R2b", "R4") and not remaining and rng.random() < float(SHOCK):
            arm = "both" if regime == "R2a" else rng.choice(("old", "new"))
            remaining = 3 if regime == "R4" else 1
        if remaining:
            remaining -= 1
            if arm == "both":
                rounds.append(Round(0, 0, 0))
            elif arm == "old":
                rounds.append(Round(sum(rng.random() < p for p in new), 0, 0))
            else:
                rounds.append(Round(0, sum(rng.random() < p for p in old), 0))
            continue
        counts = [0, 0, 0, 0]
        if correlated:
            common = shared * rng.gauss(0, 1)
            for a, b in margins:
                x = common + residual * rng.gauss(0, 1) < a
                y = common + residual * rng.gauss(0, 1) < b
                counts[2 * x + y] += 1
        else:
            for a, b in margins:
                counts[2 * (rng.random() < a) + (rng.random() < b)] += 1
        rounds.append(Round(counts[1], counts[2], counts[3]))
    return rounds


def decision(verdict: str, stop: int) -> DecisionRecord:
    return {"verdict": verdict, "stop_round": stop, "launches": 1 + 2 * stop}


def factor(d: Fraction, sign: int, q: Fraction) -> Fraction:
    return 1 + sign * q * (d + MARGIN) / (1 - sign * MARGIN)


@cache
def multipliers(plus: int, minus: int, cluster: bool) -> tuple[float, ...]:
    if cluster:
        d = Fraction(plus - minus, TASKS)
        return tuple(float(factor(d, s, q)) for s in (1, -1) for q in STAKES)
    ties = TASKS - minus - plus
    return tuple(
        float(
            factor(Fraction(-1), s, q) ** minus
            * factor(Fraction(0), s, q) ** ties
            * factor(Fraction(1), s, q) ** plus
        )
        for s in (1, -1)
        for q in STAKES
    )


def exact_arci(
    rounds: Sequence[Round], cluster: bool, threshold: Fraction = Fraction(40)
) -> DecisionRecord:
    if not cluster:
        from arci.suite_gate import RoundIncrement, walk_rounds
        from arci.suite_stats import SuiteRule

        rule = SuiteRule(2 / threshold, MARGIN, STAKES, TASKS, len(rounds))
        looks = walk_rounds(
            rule, (RoundIncrement(r.minus, TASKS - r.plus - r.minus, r.plus, 0, 0) for r in rounds)
        )
        return decision(looks[-1].verdict.value, looks[-1].round)
    passed = [Fraction(1) for _ in STAKES]
    blocked = passed.copy()
    for i, r in enumerate(rounds, 1):
        centered = Fraction(r.plus - r.minus, TASKS) + MARGIN
        for j, q in enumerate(STAKES):
            passed[j] *= 1 + q * centered / (1 - MARGIN)
            blocked[j] *= 1 - q * centered / (1 + MARGIN)
        if sum(blocked) >= 2 * threshold:
            return decision("BLOCK", i)
        if sum(passed) >= 2 * threshold:
            return decision("PASS", i)
    return decision(INC, len(rounds))


def mixture_crosses(total: float | Fraction, threshold: float | Fraction) -> bool:
    """The two equally weighted wealth components cross at equality."""
    return total >= 2 * threshold


def arci(
    rounds: Sequence[Round], cluster: bool, threshold: Fraction = Fraction(40)
) -> DecisionRecord:
    float_threshold = float(threshold)
    target = 2 * float_threshold
    a = b = c = d = 1.0
    for i, r in enumerate(rounds, 1):
        w, x, y, z = multipliers(r.plus, r.minus, cluster)
        a, b, c, d = a * w, b * x, c * y, d * z
        # Exact fallback within a conservative binary64 product-error envelope.
        if min(abs(a + b - target), abs(c + d - target)) < 1e-12 * target:
            if cluster:
                check = exact_arci(rounds[:i], True, threshold)
                if check["verdict"] != INC:
                    return check
            else:
                # Keep the simulator stdlib-only. walk_rounds is the separate check oracle.
                plus = sum(row.plus for row in rounds[:i])
                minus = sum(row.minus for row in rounds[:i])
                ties = i * TASKS - plus - minus
                for sign, verdict in ((-1, "BLOCK"), (1, "PASS")):
                    products = (
                        factor(Fraction(-1), sign, q) ** minus
                        * factor(Fraction(0), sign, q) ** ties
                        * factor(Fraction(1), sign, q) ** plus
                        for q in STAKES
                    )
                    if mixture_crosses(sum(products, Fraction()), threshold):
                        return decision(verdict, i)
        elif mixture_crosses(c + d, float_threshold):
            return decision("BLOCK", i)
        elif mixture_crosses(a + b, float_threshold):
            return decision("PASS", i)
    return decision(INC, len(rounds))


def check_equality() -> None:
    from arci.suite_stats import SuiteRule, crossed

    registered = SuiteRule(Fraction(1, 20), MARGIN, STAKES, TASKS, ROUNDS)
    for wealth in (math.nextafter(40.0, 0.0), 40.0, math.nextafter(40.0, math.inf)):
        if mixture_crosses(2 * wealth, 40.0) != crossed(Fraction(wealth), registered):
            raise ArithmeticError("registered threshold comparison failed")
    # Use attainable rational wealths as thresholds, exercising the same comparator
    # as the registered threshold of 40. Check either direction and a near miss.
    for cluster, units, looks in ((False, TASKS, 1), (True, 8, 8)):
        for sign, verdict in ((1, "PASS"), (-1, "BLOCK")):
            row = Round(TASKS, 0, 0) if sign == 1 else Round(0, TASKS, 0)
            stream = [row] * looks
            boundary = (
                sum((factor(Fraction(sign), sign, q) ** units for q in STAKES), Fraction()) / 2
            )
            for offset, label in ((Fraction(), verdict), (Fraction(1, 10**15), INC)):
                threshold = boundary + offset
                expected = decision(label, looks)
                if (
                    arci(stream, cluster, threshold) != expected
                    or exact_arci(stream, cluster, threshold) != expected
                ):
                    raise ArithmeticError("ARCI equality check failed")


def classify(lo: Fraction, hi: Fraction) -> str:
    if lo > -MARGIN:
        return "PASS"
    if hi < -MARGIN:
        return "BLOCK"
    return INC


@cache
def tango_interval(plus: int, minus: int, n: int) -> tuple[float, float] | None:
    """B1 inversion of Tango's paired score test, including boundary nuisance MLEs."""
    if n <= 0 or min(plus, minus) < 0 or plus + minus > n:
        return None
    obs, discordance = (plus - minus) / n, (plus + minus) / n

    def endpoint(outside: float) -> float:
        inside = obs
        for _ in range(54):
            d = (outside + inside) / 2
            b = discordance + obs * d
            c = obs * d - (1 - discordance) * d * d
            nuisance = min(1.0, max(abs(d), (b + math.sqrt(max(0.0, b * b - 4 * c))) / 2))
            if n * (obs - d) ** 2 <= Z * Z * (nuisance - d * d):
                inside = d
            else:
                outside = d
        return (inside + outside) / 2

    return endpoint(-1.0), endpoint(1.0)


def tango(plus: int, minus: int, n: int) -> str:
    interval = tango_interval(plus, minus, n)
    if interval is None:
        return INC
    lo, hi = interval
    if lo > -0.1:
        return "PASS"
    if hi < -0.1:
        return "BLOCK"
    return INC


@cache
def mcnemar(plus: int, minus: int) -> str:
    n = plus + minus
    # Exact tail by recurrence; symmetry lets us stop once the test cannot reject.
    mass = total = 1
    denominator = 1 << n
    for i in range(1, min(plus, minus) + 1):
        mass = mass * (n - i + 1) // i
        total += mass
        if 40 * total > denominator:
            break
    if 40 * total <= denominator:
        return "better" if plus > minus else "worse"
    return "no difference shown"


def bootstrap_interval(rounds: Sequence[Round], rng: Random) -> tuple[Fraction, Fraction]:
    """2,000 IID cluster resamples. Translate uniform random bytes to round totals."""
    n = len(rounds)
    if not 1 <= n <= 256:
        raise ValueError("expected 1 to 256 rounds")
    limit = 256 - 256 % n
    # Reject bytes outside the largest equally sized set of buckets.
    table = bytes(TASKS + rounds[j % n].difference for j in range(256))
    reject = bytes(range(limit, 256))
    size = 2000 * n
    draws = bytearray()
    while len(draws) < size:
        needed = size - len(draws)
        draws.extend(rng.randbytes(math.ceil(needed * 256 / limit)).translate(table, reject))
    sums = sorted(sum(draws[i : i + n]) - n * TASKS for i in range(0, size, n))

    def quantile(k: int) -> Fraction:
        i, rem = divmod(1999 * k, 40)
        return Fraction((40 - rem) * sums[i] + rem * sums[i + 1], 40 * n * TASKS)

    return quantile(1), quantile(39)


def obf_boundary(r: int) -> float:
    return 2.040 / math.sqrt(r / ROUNDS)


def obf(rounds: Sequence[Round]) -> DecisionRecord:
    total = squares = 0
    for r, counts in enumerate(rounds, 1):
        x = counts.difference
        total += x
        squares += x * x
        if r % 20:
            continue
        variance = (r * squares - total**2) / (r * (r - 1) * TASKS**2)
        if variance == 0:
            variance = 1 / (2 * r) ** 2
        z = ((total + 2 * r) / (TASKS * r)) / math.sqrt(variance / r)
        if abs(z) >= obf_boundary(r):
            return decision("PASS" if z > 0 else "BLOCK", r)
    return decision(INC, len(rounds))


def bayesian(rounds: Sequence[Round], rng: Random) -> DecisionRecord:
    old = new = 0
    beta = rng.betavariate
    for r, counts in enumerate(rounds, 1):
        old += counts.both + counts.minus
        new += counts.both + counts.plus
        a, b = new + 1, TASKS * r - new + 1
        c, d = old + 1, TASKS * r - old + 1
        above = sum(beta(a, b) - beta(c, d) > -0.1 for _ in range(4000))
        if above > 3900:
            return decision("PASS", r)
        if above < 100:
            return decision("BLOCK", r)
    return decision(INC, len(rounds))


def cell_name(regime: str, target: int) -> str:
    return f"{regime}/theta={target / 100:.2f}"


def simulate_cell(regime: str, target: int, quick: bool, check: bool) -> Cell:
    start = time.perf_counter()
    name = cell_name(regime, target)
    cell_seed = digest_seed(f"{BASE_SEED}|{name}")
    standard = 20 if quick else 2000
    validity = regime != "R4" and target in (0, -10)
    count = standard * (5 if validity else 1)
    records: list[Campaign] = []
    checks = 200 if check and regime == "R1" else 0
    check_seconds = 0.0
    for i in range(max(count, checks)):
        extra_start = time.perf_counter() if i >= count else 0.0
        seed = f"{cell_seed}|{i}"
        rng = Random(digest_seed(seed + "|outcomes"))
        design = setting(rng, regime, Fraction(target, 100))
        rounds = draw_rounds(rng, design, regime)
        methods = {method: arci(rounds, method == "arci_round") for method in ARCI}
        if i < checks:
            before = extra_start or time.perf_counter()
            for method in ARCI:
                if methods[method] != exact_arci(rounds, method == "arci_round"):
                    raise ArithmeticError(f"exact disagreement: {name}, campaign {i}, {method}")
            check_seconds += time.perf_counter() - before
        if i >= count:
            continue
        if i < standard:
            plus, minus = sum(r.plus for r in rounds), sum(r.minus for r in rounds)
            methods.update(
                tango=decision(tango(plus, minus, ROUNDS * TASKS), ROUNDS),
                mcnemar=decision(mcnemar(plus, minus), ROUNDS),
                bootstrap=decision(
                    classify(*bootstrap_interval(rounds, Random(digest_seed(seed + "|bootstrap")))),
                    ROUNDS,
                ),
                bayesian=bayesian(rounds, Random(digest_seed(seed + "|bayesian"))),
                obf=obf(rounds),
            )
        records.append(
            {
                "cell": name,
                "index": i,
                "theta": float(design.theta),
                "redraws": design.redraws,
                "methods": methods,
            }
        )
    return {
        "name": name,
        "seed": str(cell_seed),
        "regime": regime,
        "target": target / 100,
        "records": records,
        "redraws": sum(row["redraws"] for row in records),
        "exact_campaigns": checks,
        "seconds": time.perf_counter() - start,
        "exact_seconds": check_seconds,
    }


def binomial_prefix(k: int, n: int, p: float) -> float:
    """P(X <= k); reflect if the mode is in the requested tail."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    if k > (n + 1) * p:
        return 1 - binomial_prefix(n - k - 1, n, 1 - p)
    log_mass = (
        math.lgamma(n + 1)
        - math.lgamma(k + 1)
        - math.lgamma(n - k + 1)
        + k * math.log(p)
        + (n - k) * math.log1p(-p)
    )
    term = total = math.exp(log_mass)
    odds = (1 - p) / p
    for j in range(k, 0, -1):
        term *= j / (n - j + 1) * odds
        total += term
        if term <= 1e-16 * total:
            break
    return min(1.0, total)


@cache
def upper_cp(k: int, n: int) -> float:
    if k == n:
        return 1.0
    if k == 0:
        return -math.expm1(math.log(0.025) / n)
    lo, hi = k / n, 1.0
    for _ in range(54):
        mid = (lo + hi) / 2
        if mid in (hi, lo):
            break
        if binomial_prefix(k, n, mid) > 0.025:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def error_rate(k: int, n: int, descriptive: bool = False) -> Rate:
    lo, hi = 1 - upper_cp(n - k, n), upper_cp(k, n)
    reading = "controlled" if hi <= 0.035 else "violated" if lo > 0.025 else "indeterminate"
    return {
        "count": k,
        "rate": k / n,
        "low": lo,
        "high": hi,
        "reading": "descriptive" if descriptive else reading,
    }


def summarize(cell: Cell) -> dict[str, Metric]:
    metrics: dict[str, Metric] = {}
    for method in cell["records"][0]["methods"]:
        outcomes = [r["methods"][method] for r in cell["records"] if method in r["methods"]]
        counts = Counter(d["verdict"] for d in outcomes)
        n = len(outcomes)
        labels = (
            ("better", "worse", "no difference shown")
            if method == "mcnemar"
            else ("PASS", "BLOCK", INC)
        )
        rates = {v: counts[v] / n for v in labels}
        decided = n - counts[labels[-1]]
        rates["decisive"] = decided / n
        costs = sorted(d["launches"] for d in outcomes)
        wrong: dict[str, Rate] = {}
        if method != "mcnemar":
            for v, applies in (("PASS", cell["target"] <= -0.1), ("BLOCK", cell["target"] >= -0.1)):
                wrong[v] = error_rate(counts[v] if applies else 0, n, cell["regime"] == "R4")
                if not applies:
                    wrong[v]["reading"] = "outside null"
        total_round = sum(d["stop_round"] for d in outcomes if d["verdict"] != labels[-1])
        metrics[method] = {
            "n": n,
            "rates": rates,
            "wrong": wrong,
            "mean_launches": sum(costs) / n,
            "p90_launches": costs[math.ceil(0.9 * n) - 1],
            "mean_decision_round": total_round / decided if decided else None,
        }
    return metrics


def expectations(cells: list[Cell], metrics: dict[str, dict[str, Metric]]) -> Expectations:
    def controlled(regime: str, method: str) -> bool:
        return all(
            metrics[cell_name(regime, t)][method]["wrong"][v]["reading"] == "controlled"
            for t, v in ((0, "BLOCK"), (-10, "PASS"))
        )

    holm: dict[str, HolmRow] = {}
    for regime in ("R2a", "R2b"):
        p: list[float] = []
        violated = False
        for t, v in ((0, "BLOCK"), (-10, "PASS")):
            m = metrics[cell_name(regime, t)]["arci_default"]
            w = m["wrong"][v]
            p.append(binomial_prefix(m["n"] - w["count"], m["n"], 0.975))
            violated |= w["reading"] == "violated"
        holm[regime] = {
            "p_block": p[0],
            "p_pass": p[1],
            "p_regime": min(1.0, 2 * min(p)),
            "p_holm": 1.0,
            "violated": violated,
        }
    first, second = sorted(holm.values(), key=lambda h: h["p_regime"])
    first["p_holm"] = min(1.0, 2 * first["p_regime"])
    second["p_holm"] = max(first["p_holm"], second["p_regime"])
    for h in holm.values():
        h["violated"] &= h["p_holm"] <= 0.05

    zero = next(c for c in cells if c["name"] == cell_name("R1", 0))
    diffs = [
        r["methods"]["arci_round"]["launches"] - r["methods"]["arci_default"]["launches"]
        for r in zero["records"]
    ]
    avg = mean(diffs)
    radius = Z * stdev(diffs) / math.sqrt(len(diffs))
    return {
        "E1": all(controlled("R1", m) for m in ARCI),
        "E2_round": all(controlled(r, "arci_round") for r in REGIMES[1:-1]),
        "E2_default": any(h["violated"] for h in holm.values()),
        "holm": holm,
        "E4": [avg, avg - radius, avg + radius],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument(
        "--check-exact",
        action="store_true",
        help="validate 200 campaigns per R1 cell even in quick mode",
    )
    args = parser.parse_args()
    start = time.perf_counter()
    check = args.check_exact or not args.quick
    if check:
        check_equality()
    regimes, targets = zip(*product(REGIMES, TARGETS), strict=True)
    workers = min(4, os.cpu_count() or 1)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        cells = list(pool.map(simulate_cell, regimes, targets, repeat(args.quick), repeat(check)))
    metrics = {c["name"]: summarize(c) for c in cells}
    tables: Tables = {"cells": metrics, "expectations": expectations(cells, metrics)}
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULT-tables.md").write_text(render(tables, cells, args.quick), encoding="utf-8")
    (out / "wrong-verdicts.svg").write_text(figure(tables, cells), encoding="utf-8")
    elapsed = time.perf_counter() - start
    with (out / "results.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "base_seed": BASE_SEED,
                "quick": args.quick,
                "check_exact": check,
                "workers": workers,
                "seconds_before_json": elapsed,
                "cells": cells,
                "tables": tables,
            },
            f,
            separators=(",", ":"),
            allow_nan=False,
        )
    elapsed = time.perf_counter() - start
    print(f"{sum(len(c['records']) for c in cells)} campaigns, {elapsed:.2f} s.")
    if args.quick:
        # Only registered campaign counts grow 100-fold. Reference checks stay fixed.
        # Use the observed wall/worker-time ratio to allow for the pool's scheduling.
        fixed_share = sum(c["exact_seconds"] for c in cells) / sum(c["seconds"] for c in cells)
        estimate = elapsed * (100 - 99 * fixed_share)
        print(
            f"Estimated full wall time ({workers} workers, same machine): {estimate:.0f} s "
            f"({estimate / 60:.1f} min)."
        )


if __name__ == "__main__":
    main()
