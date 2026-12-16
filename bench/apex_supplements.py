"""Registered supplements of the Apex study. None enters the scorecard or the selection.

Error-matched K10. The comparator at another critical value is the installed gate at
another confidence level. The statistic, the decision at a given value and the package
fallbacks are those of bench.apex_review_resim, whose copy agreed with the K10 leg on
every reviewed campaign. A campaign's PASS score is the largest critical value at which
the gate still passes it. The value for a design is the smallest multiple of 0.001 at
which the number of passes stays within the allowed count in every exact-margin setting
with independent task draws. No floor at the package's own value is applied.

Committed coin. PASS is declared when PASS wealth is at least 40U and BLOCK when BLOCK
wealth is at least 40(1 - U). With p and q the two capped shares, the two events overlap
with probability max(0, p + q - 1), and an overlap is a hold. The sums here keep the
shares as supplied (raw) and after the hold (net).

Research only. Nothing here is eligible for CI.
"""

from __future__ import annotations

from fractions import Fraction
from importlib import import_module
from itertools import pairwise
from math import floor, isfinite, sqrt
from statistics import NormalDist
from typing import Any

from bench import apex_review_resim as resim
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design

CONTRACT = "K10@contract"
ORDINARY = "K10@2.5%"
BOUNDS = {100: Fraction(1, 40), 200: Fraction(1, 72)}
# Scores are stored for calibration. A score beyond this never binds a usable value.
CAP = 99.0
STEP = 1000
SIDES = ("PASS", "BLOCK")
COIN = tuple(
    f"{kind}_{side}"
    for kind in ("raw", "net", "square", "with_K10", "with_policy")
    for side in SIDES
)


def lines(n: int) -> dict[str, Fraction]:
    """Each line of a design and the largest false PASS rate it has to keep."""
    if n not in BOUNDS:
        raise ValueError("requires 100 or 200 tasks")
    out = {CONTRACT: BOUNDS[n]}
    if n == 200:
        out[ORDINARY] = Fraction(1, 40)
    return out


def matched(name: str) -> bool:
    return name in (CONTRACT, ORDINARY)


def nominal() -> float:
    """The package's own two-sided 95% value, to label a line that falls below it."""
    return NormalDist().inv_cdf(0.975)


def parts(d: Design, old: Any, new: Any) -> Any:
    return resim.parts(d, old, new)


def pass_scores(d: Design, p: Any) -> Any:
    """Per campaign, the gate passes at every critical value up to this one."""
    np = import_module("numpy")
    up, _ = resim.scores(d, p)
    if np.isnan(up).any():
        raise ArithmeticError("undefined K10 score")
    return np.clip(up, -CAP, CAP)


def decide(d: Design, old: Any, new: Any, p: Any, critical: float | None = None) -> Any:
    """The gate's decisions at one critical value for both directions, or at its own."""
    if critical is None:
        return resim.decide(d, old, new, p).verdict
    if not isfinite(critical) or not 0 < critical < CAP:
        raise ValueError("invalid critical value")
    return resim.decide(d, old, new, p, (critical, critical)).verdict


def keep(reps: int) -> int:
    """Scores kept per exact-margin setting: enough for every line's order statistic."""
    return reps // 40 + 1


def merge(top: Any, scores: Any, size: int) -> Any:
    """The largest `size` values seen so far, in descending order."""
    np = import_module("numpy")
    joined = scores if top is None else np.concatenate((top, scores))
    if len(joined) > size:
        joined = np.partition(joined, len(joined) - size)[len(joined) - size :]
    return np.sort(joined)[::-1]


def needed(scores: list[float], reps: int, bound: Fraction) -> float:
    """A critical value has to exceed this for the passes to stay within the bound."""
    allowed = floor(bound * reps)
    if len(scores) != min(reps, keep(reps)) or allowed >= len(scores):
        raise ValueError("too few stored scores")
    if any(a < b for a, b in pairwise(scores)):
        raise ValueError("scores are not in descending order")
    return scores[allowed]


def above(need: float) -> float:
    """The smallest multiple of 0.001 that is strictly greater."""
    if not isfinite(need) or need >= CAP:
        raise ArithmeticError("no usable critical value")
    k = max(1, floor(need * STEP) + 1)
    while k / STEP <= need:
        k += 1
    return k / STEP


def calibrate(rows: list[Row]) -> Row:
    """One value per design and line from the exact-margin settings that carry scores."""
    found: dict[str, dict[str, list[tuple[float, str]]]] = {}
    for r in rows:
        scores = r.get("k10_pass_scores")
        if scores is None:
            continue
        if r["target"] is not None or r["layout"] not in ("independent", "taskwise"):
            raise ValueError("scores outside an exact-margin setting with independent tasks")
        label = "/".join(str(r[k]) for k in ("stage", "source", "n", "m", "shape", "layout"))
        entry = found.setdefault(f"{r['n']}:{r['m']}", {})
        for name, bound in lines(r["n"]).items():
            entry.setdefault(name, []).append((needed(scores, r["reps"], bound), label))
    out: Row = {}
    for design, entry in sorted(found.items()):
        out[design] = {}
        for name, values in entry.items():
            need, label = max(values)
            out[design][name] = dict(
                critical=above(need),
                needed=need,
                binding=label,
                settings=len(values),
                bound=str(lines(int(design.split(":")[0]))[name]),
                below_package=above(need) < nominal(),
            )
    return out


def coin_zero() -> Row:
    return dict.fromkeys(COIN, 0.0)


def coin_update(acc: Row, credit: tuple[Any, Any], policy: Any, k10: Any) -> None:
    """Add one batch. `policy` and `k10` are the deterministic decisions on the same arms."""
    np = import_module("numpy")
    p, q = (np.asarray(x, dtype=np.float64) for x in credit)
    if (
        p.shape != policy.shape
        or q.shape != policy.shape
        or not (np.isfinite(p).all() and np.isfinite(q).all())
        or min(p.min(), q.min()) < 0
        or max(p.max(), q.max()) > 1
    ):
        raise ArithmeticError("invalid coin credit")
    # A deterministic verdict needs its side at the threshold, so its share is one.
    if (p[policy == 1] != 1).any() or (q[policy == -1] != 1).any():
        raise ArithmeticError("coin credit disagrees with the deterministic verdict")
    hold = np.maximum(0.0, p + q - 1)
    for side, raw, sign in (("PASS", p, 1), ("BLOCK", q, -1)):
        net = raw - hold
        acc["raw_" + side] += float(raw.sum())
        acc["net_" + side] += float(net.sum())
        acc["square_" + side] += float((net * net).sum())
        acc["with_K10_" + side] += float(net[k10 == sign].sum())
        acc["with_policy_" + side] += float(net[policy == sign].sum())


def coin_check(acc: Row, reps: int) -> None:
    if set(acc) != set(COIN) or any(type(v) is not float or not isfinite(v) for v in acc.values()):
        raise ValueError("invalid coin record")
    slack = 1e-6 * reps
    for side in SIDES:
        net, raw = acc["net_" + side], acc["raw_" + side]
        if (
            not -slack <= acc["square_" + side] <= net + slack
            or not -slack <= net <= raw + slack
            or raw > reps + slack
            or not -slack <= acc["with_K10_" + side] <= net + slack
            or not -slack <= acc["with_policy_" + side] <= net + slack
        ):
            raise ValueError("inconsistent coin record")


def coin_gap(acc: Row, side: str, other: int, reps: int, against: str = "K10") -> Row:
    """Mean net credit on one side minus the rate of a deterministic leg, with its error.

    `other` is the number of campaigns in which the deterministic leg chose that side.
    """
    mean = acc["net_" + side] / reps
    gap = mean - other / reps
    second = (acc["square_" + side] - 2 * acc[f"with_{against}_{side}"] + other) / reps
    return dict(
        credit=mean,
        raw=acc["raw_" + side] / reps,
        delta=gap,
        se=sqrt(max(0.0, second - gap * gap) / reps),
    )
