"""Fixed-sample Monte Carlo accounting for the overnight development comparison.

All inference here conditions on a particular simulation law and the registered
panel. Bounds quantify simulation noise, never extrapolation to another panel.
The familywise budget covers all reported confirmatory directions simultaneously.

For individual cells each draw is an independent simulation. For launch costs
we combine Hoeffding, the empirical Bernstein bound (Maurer & Pontil, 2009,
Theorem 4, applied to the reflected [0,1] variable), and an exact-binomial
tail envelope. Each component receives a third of the cost allocation. For
launches on an integer grid, E[L] equals the minimum plus the sum of grid
increments times the probabilities that L reaches those levels. Bound each
tail by an exact one-sided Clopper-Pearson upper limit with Bonferroni across
levels. No normal approximation or additional randomization is required.

Paired power differences are in [-1,1]. Split the power allocation over
Hoeffding and empirical Bernstein in individual cells. Groups may be
nonidentical, so use independent bounded-difference Hoeffding there.
All estimates are prespecified and use every draw, including inconclusives.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from importlib import import_module
from math import ceil, log, sqrt
from typing import Any

ALPHA = {"power": 0.015, "cost": 0.015, "error": 0.02}
NI = 0.01
HIST_SIZE = 42
ORDER = ("BLOCK", "INC", "PASS")
Row = dict[str, Any]


def support(method: str) -> range:
    if method == "K10":
        return range(20, 21)
    if method in ("Tango", "Tango10"):
        return range(4, 21 if method == "Tango10" else 41, 2)
    return range(3, 42, 2)


def group_keys(row: Row) -> tuple[str, ...]:
    """Do not combine boundary rows with rows that have a power target."""
    stage = row["stage"]
    if row["target"] is None:
        stage += "/boundary"
    design = f"{row['n']}:{row['m']}"
    shape, source = row["shape"], row["source"]
    return (
        stage,
        f"{stage}/design/{design}",
        f"{stage}/panel/{source}",
        f"{stage}/endpoint/{shape}",
        f"{stage}/design/{design}/endpoint/{shape}",
        f"{stage}/layout/{row['layout']}",
    )


def allocation(plan: list[Row], methods: int, candidates: int) -> Row:
    power = [r for r in plan if r["target"] is not None]
    groups = {k for r in power for k in group_keys(r)}
    sizes = {
        "power": (len(power) + len(groups)) * candidates * (methods - 1),
        "error": (2 * len(plan) - len(power)) * methods,
        "cost": len(plan) * methods,
    }
    return dict(family_sizes=sizes, per_test={k: ALPHA[k] / v for k, v in sizes.items()})


def cp_upper(events: int, n: int, delta: float) -> float:
    """One-sided exact-binomial upper confidence bound."""
    if not 0 <= events <= n or n < 1 or not 0 < delta < 1:
        raise ValueError("invalid binomial tail")
    if events == n:
        return 1.0
    if not events:
        return 1 - delta ** (1 / n)
    # betainccinv avoids losing precision by forming 1-delta.
    value = float(import_module("scipy.special").betainccinv(events + 1, n - events, delta))
    if not events / n <= value <= 1:
        raise ArithmeticError("invalid binomial confidence bound")
    return value


def bernstein(total: int, squares: int, n: int, width: int, delta: float) -> float:
    if n < 2 or width < 0 or not 0 < delta < 1:
        raise ValueError("invalid empirical Bernstein inputs")
    variance = (n * squares - total * total) / (n * (n - 1))
    t = log(2 / delta)
    return sqrt(2 * variance * t / n) + 7 * width * t / (3 * (n - 1))


def costs(hist: Sequence[int], method: str, delta: float | None) -> Row:
    levels = support(method)
    n = sum(hist)
    if (
        n < 2
        or len(hist) != HIST_SIZE
        or any(type(v) is not int or v < 0 or (v and i not in levels) for i, v in enumerate(hist))
    ):
        raise ValueError("invalid launch histogram")
    total = sum(i * c for i, c in enumerate(hist))
    squares = sum(i * i * c for i, c in enumerate(hist))
    mean = total / n

    def quantile(q: int) -> int:
        rank = ceil(n * q / 100)
        return next(i for i in levels if sum(hist[: i + 1]) >= rank)

    out: Row = dict(
        mean=mean,
        minimum=next(i for i in levels if hist[i]),
        p50=quantile(50),
        p95=quantile(95),
        p99=quantile(99),
        maximum=quantile(100),
        above20=sum(hist[21:]),
    )
    if delta is not None:
        alpha = delta / 3
        top = levels[-1]
        width = top - levels[0]
        exact = levels[0] + levels.step * sum(
            cp_upper(sum(hist[i:]), n, alpha / (len(levels) - 1)) for i in levels[1:]
        )
        limits = dict(
            hoeffding=min(top, mean + width * sqrt(log(1 / alpha) / (2 * n))),
            empirical_bernstein=min(top, mean + bernstein(total, squares, n, width, alpha)),
            exact_binomial_tails=exact,
        )
        out.update(
            upper=min(limits.values()),
            upper_components=limits,
            budget_clear=min(limits.values()) <= 20,
        )
    return out


def paired(wins: int, losses: int, n: int, delta: float, *, iid: bool) -> Row:
    if min(wins, losses) < 0 or wins + losses > n or n < 2 or not 0 < delta < 1:
        raise ValueError("invalid paired counts")
    alpha = delta / 2 if iid else delta
    gap = (wins - losses) / n
    limits = {"hoeffding": max(-1.0, gap - sqrt(2 * log(1 / alpha) / n))}
    if iid:
        limits["empirical_bernstein"] = max(
            -1.0, gap - bernstein(wins - losses, wins + losses, n, 2, alpha)
        )
    lower = max(limits.values())
    return dict(
        wins=wins,
        losses=losses,
        ties=n - wins - losses,
        delta=gap,
        lower=lower,
        lower_components=limits,
        noninferior=lower > -NI,
        superior=lower > 0,
    )


def counts(row: Row, method: str) -> tuple[int, int, int]:
    raw = row["methods"][method]
    return tuple(raw[key] for key in ORDER)


def validate(row: Row, methods: tuple[str, ...], candidates: tuple[str, ...]) -> None:
    n = row["reps"]
    if set(row["methods"]) != set(methods) or set(row["joint"]) != set(candidates):
        raise ValueError("missing or unexpected method")
    for m in methods:
        totals = counts(row, m)
        hist = row["methods"][m]["launch_hist"]
        if sum(totals) != n or sum(hist) != n or any(type(v) is not int or v < 0 for v in totals):
            raise ValueError("invalid verdict totals")
        costs(hist, m, None)
    for name in candidates:
        if set(row["joint"][name]) != set(methods) - {name}:
            raise ValueError("missing or unexpected contrast")
        for other, table in row["joint"][name].items():
            if (
                len(table) != 9
                or any(type(x) is not int or x < 0 for x in table)
                or tuple(sum(table[3 * i : 3 * i + 3]) for i in range(3)) != counts(row, name)
                or tuple(sum(table[i::3]) for i in range(3)) != counts(row, other)
            ):
                raise ValueError("unmatched decision table")


def summary(rows: list[Row], alpha: Row, *, individual: bool) -> Row:
    """Summaries are weighted by the number of independent simulation draws."""
    first = rows[0]
    power = first["target"] is not None
    if any((r["target"] is not None) != power for r in rows):
        raise ValueError("mixed boundary and power estimands")
    n = sum(r["reps"] for r in rows)
    results: Row = {}
    for method in first["methods"]:
        raw = [r["methods"][method] for r in rows]
        hist = [sum(x["launch_hist"][i] for x in raw) for i in range(HIST_SIZE)]
        metrics = costs(hist, method, alpha["cost"] if individual else None)
        totals = {key: sum(x[key] for x in raw) for key in ORDER}
        metrics.update(totals)
        if power:
            right = sum(counts(r, method)[r["target"] + 1] for r in rows)
            wrong = n - right - totals["INC"]
            metrics.update(correct=right, accuracy=right / n, wrong=wrong)
        if individual:
            errors = {}
            for sign, key in ((1, "PASS"), (-1, "BLOCK")):
                if sign != first["target"]:
                    errors[key] = cp_upper(totals[key], n, alpha["error"])
            metrics["wrong_upper"] = errors
            if first["layout"] == "independent" and method not in ("Tango", "Tango10", "K10"):
                cap = (
                    {"PASS": 1 / 72, "BLOCK": 1 / 50}
                    if first["n"] == 200
                    else {"PASS": 0.025, "BLOCK": 0.025}
                )
                metrics["within_error_limits"] = all(x <= cap[k] for k, x in errors.items())
        else:
            metrics.update(
                worst_cell_mean=max(r["metrics"][method]["mean"] for r in rows),
                worst_cell_upper=max(r["metrics"][method]["upper"] for r in rows),
                cost_misses=sum(not r["metrics"][method]["budget_clear"] for r in rows),
            )
        results[method] = metrics
    paired_power: Row = {}
    if power:
        for name, contrasts in first["joint"].items():
            paired_power[name] = {}
            for other in contrasts:
                both = sum(r["joint"][name][other][4 * (1 + r["target"])] for r in rows)
                left = results[name]["correct"] - both
                right = results[other]["correct"] - both
                paired_power[name][other] = paired(left, right, n, alpha["power"], iid=individual)
    return dict(metrics=results, paired=paired_power)


def analyze(rows: list[Row], protocol: Row) -> Row:
    """The full registered data must be present before any decisions are reported."""
    if len(rows) != len(protocol["cells"]):
        raise ValueError("incomplete study")
    groups: dict[str, list[Row]] = defaultdict(list)
    report: list[Row] = []
    digests = set()
    alpha = protocol["allocation"]["per_test"]
    for raw, spec in zip(rows, protocol["cells"], strict=True):
        if any(raw[k] != v for k, v in spec.items()) or raw["draw_sha256"] in digests:
            raise ValueError("unexpected cell or duplicate draw stream")
        digests.add(raw["draw_sha256"])
        validate(raw, tuple(protocol["methods"]), tuple(protocol["candidates"]))
        row = raw | summary([raw], alpha, individual=True)
        report.append(row)
        for k in group_keys(row):
            groups[k].append(row)
    breakdown = {
        key: dict(
            cells=len(group),
            reps=sum(r["reps"] for r in group),
            **summary(group, alpha, individual=False),
        )
        for key, group in groups.items()
    }
    return dict(rows=report, breakdown=breakdown)
