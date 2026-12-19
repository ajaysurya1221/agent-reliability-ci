"""Development forecast for the 52 unresolved G5 directions on the 'other' roster.

Use python -B -m bench.v4.direction_forecast --check bench/v4/direction-forecast.json
in the numerical validator, with one BLAS thread per worker. --out writes a new
receipt. Only the original 4k diagnostic identifies the tails. Fresh draws here
score uncapped natural Apex, never a full routed stream. This cannot replace
any of the 712 tests, enter selection, or establish eligibility or qualification.

Assume the pinned 'other' laws, independent positions, uniform permutation and
independent future streams. On these exact-margin laws, the pair draws for
different tasks and rounds are independent (the two arms need not be). Thus the
directional anytime guarantee applies conditionally on the pre-campaign history,
including route and deadline. A prior-route error is a subset of an uncapped
natural error. For local and direct, bound the entire rule by directional alpha,
including any internal two-round test. Never condition on that test passing.
With natural error p <= alpha and direct-or-local probability r <= R, this gives
P(error) <= (1-r)p + r*alpha <= (1-R)p + R*alpha. R uses the pinned cost pilot,
whose quiet and stable votes dominate the observable votes. It bounds the
probability averaged over chronology, not a worst-case pre-campaign history.

Spend 0.005 for the existing simultaneous pilot upper bounds and 0.045 across
52 fresh one-sided natural limits. Conditional on the old tail selection, with
at least 95% joint confidence each resulting binomial clearance lower bound
applies to its own 60k test. Plug-in projections use the same pessimistic route
assumptions with estimated p and have no coverage guarantee. Dependence between
tails is allowed. The 95% planning threshold flags uncertainties only.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from functools import cache
from hashlib import sha256
from importlib import import_module
from math import fsum
from pathlib import Path

from bench import apex_stop, ledger_bounds, night_stress, v21_worlds
from bench.ledger_policy import selected
from bench.night_eval_stats import Row, cp_upper
from bench.v4 import archived, cost, diagnostics
from bench.v4.independent import ROOT, encode, pinned

DOMAIN = "arci-v4-development/direction-forecast/1"
DIAGNOSTIC = "963c3b328eacc66328643edd11d721ba72d5cebe0cb084fd4035a5cf3b7a14d9"
PILOT = "2843e4f75f007f46270906f9877f900f900d9484df83345ddc2b430f8e5f2f0d"
PINS = {
    **diagnostics.PINS,
    "v4/cost.py": "3feab983b6857c35a48ee6923efc00536aaf949652d742267fdd03ec7eaf73ac",
    "v4/diagnostics.py": "04c91a7dfe413ce42b2e09b8bbce7a5de1b880cef143d811ea5897fd3dfc6a52",
    "v21_worlds.py": "ce334df048de3efb1d25793a0e135046d40f0150136e448595e507b9ee39157f",
    "night_stress.py": "193ff579d06678da5c4de7f42e01c9c5b2350c325eda5d71831e71e43e7b38a5",
    "ledger_policy.py": "a68e57f95f23e7b636bc8619c9cee7ec7a7c5e27871016d3e702390fdc22ece6",
    "night_eval_stats.py": "201df7e1be1c03c5d8690eacba745f4eea7182700dd2710a346ae95690717032",
}
DRAWS = 100_000
BATCH = 2_000
STREAMS = 60_000
TAIL = 0.045 / 52
DIRECTION = 0.015 / 712
PLANNING = 0.95
Job = tuple[int, Row, list[tuple[int, int]]]


def validate(spec: Row) -> None:
    if (
        spec["target"] is not None
        or spec["reps"] != STREAMS
        or spec["n"] not in (100, 200)
        or spec["m"] not in (2, 3)
    ):
        raise ValueError("unexpected margin or design")
    margin = Fraction(spec["m"], 100)
    design = spec["study"], spec["layout"], spec["shape"]
    if design == ("core", "independent", "loss4") and spec["source"].startswith("noise"):
        noise = int(spec["source"][5:])
        if noise in v21_worlds.NOISE and Fraction(5 * 4 * spec["m"], 2000) == margin:
            return
    if design == ("stress", "taskwise", "uniform_m") and spec["swap_pairs"] == 0:
        panel = night_stress.panel(spec["source"], spec["n"])
        rate = Fraction(int(panel.sum()), int(panel.size))
        if rate * Fraction(*spec["thinning"]) == margin == Fraction(spec["loss"]):
            return
    raise ValueError("unverified independence or margin")


def jobs() -> list[Job]:
    for name, digest in PINS.items():
        path = ROOT / "bench" / name
        if name == "v4/scalar.py":
            archived.check_scalar(path, digest)
        else:
            pinned(path, digest)
    doc: Row = json.loads(pinned(Path(__file__).with_name("diagnostics-dev.json"), DIAGNOSTIC))
    section = doc["sections"]["other"]
    if (
        doc["variant"] != "bellman-5"
        or doc["gate"] != 5
        or doc["domain"] != diagnostics.DOMAIN
        or doc["sources"] != diagnostics.PINS
        or doc["direction_alpha"] != DIRECTION
        or section["streams"] != 4000
        or section["roster_sha256"] != diagnostics.ROSTERS["other"]
    ):
        raise ValueError("changed diagnostic")
    grid = diagnostics.cells("other")
    result: list[Job] = []
    for i, row in enumerate(section["routed"]["cells"]):
        if i != row["index"]:
            raise ValueError("invalid original position")
        pairs = [(x["code"], x["denominator"]) for x in row["directions"] if not x["within"]]
        if pairs:
            validate(grid[i])
            result.append((i, grid[i], pairs))
    if Counter(c["layout"] for _, c, _ in result) != {"independent": 23, "taskwise": 14} or (
        Counter(d for _, _, pairs in result for _, d in pairs) != {40: 14, 72: 25, 50: 13}
    ):
        raise ValueError("changed set of unresolved tails")
    return result


def pilot() -> Row:
    doc: Row = json.loads(pinned(Path(__file__).with_name("cost-dev.json"), PILOT))
    section = doc["sections"]["other"]
    width = cost.SIZES["other"]
    total = doc["pilot"] * width
    h, js = cost.routes(
        width, cost.upper(section["quiet"], total), cost.upper(section["stable"], total)
    )
    if (
        doc["domain"] != cost.DOMAIN
        or section["roster_sha256"] != diagnostics.ROSTERS["other"]
        or tuple(doc["gates"]) != cost.GATES
        or section["direct_upper"] != h
        or section["local_upper"] != list(js)
    ):
        raise ValueError("unreproduced pilot")
    j = js[cost.GATES.index(5)]
    return dict(
        n=total,
        quiet=section["quiet"],
        stable=section["stable"],
        pilot_tail=cost.PILOT_TAIL,
        direct_upper=h,
        local_upper=j,
        either_upper=min(1.0, h + j),
    )


@cache
def cutoff(denominator: int) -> int:
    """Last 60k event count whose original one-sided CP limit clears alpha."""
    if denominator not in (40, 72, 50):
        raise ValueError("unexpected tail")
    low, high = 0, STREAMS
    while high - low > 1:
        mid = (low + high) // 2
        if cp_upper(mid, STREAMS, DIRECTION) <= 1 / denominator:
            low = mid
        else:
            high = mid
    if not (
        ledger_bounds.binomial(low, STREAMS, DIRECTION)
        <= 1 / denominator
        < ledger_bounds.binomial(high, STREAMS, DIRECTION)
    ):
        raise ArithmeticError("inconsistent binomial boundary")
    return low


def forecast(code: int, denominator: int, hits: int, route: float) -> Row:
    if code not in (0, 2) or not 0 <= route <= 1:
        raise ValueError("invalid direction or route probability")
    limit = cutoff(denominator)
    alpha = 1 / denominator
    upper = cp_upper(hits, DRAWS, TAIL)
    ledger_bounds.match(upper, ledger_bounds.binomial(hits, DRAWS, TAIL), "natural CP")

    def mix(p: float) -> float:
        return (1 - route) * min(p, alpha) + route * alpha

    special = import_module("scipy.special")
    a, b = limit + 1, STREAMS - limit
    plugin, bound = mix(hits / DRAWS), mix(upper)
    return dict(
        code=code,
        denominator=denominator,
        events=hits,
        natural_cp_upper=upper,
        mixed_plugin=plugin,
        mixed_upper=bound,
        event_cutoff=limit,
        clear_plugin=float(special.betaincc(a, b, plugin)),
        clear_lower=float(special.betaincc(a, b, bound)),
        fail_upper=float(special.betainc(a, b, bound)),
    )


def natural(job: Job) -> Row:
    np = import_module("numpy")
    i, spec, _ = job
    digest = sha256(encode([DOMAIN, "other", i, spec, DRAWS, BATCH]))
    counts = np.zeros(3, dtype=np.int64)
    checked = 0
    for start in range(0, DRAWS, BATCH):
        n = min(DRAWS - start, BATCH)
        d, old, new, _, _ = cost.sample("other", i, spec, start, n, domain=DOMAIN)
        result, replayed = apex_stop.score(d, old, new, selected(d), checks=1)
        code = result.verdict.astype(np.int64) + 1
        paid = result.launches
        if (
            not 1 <= replayed <= n
            or (code < 0).any()
            or (code > 2).any()
            or (paid < 3).any()
            or (paid > 41).any()
            or (paid % 2 == 0).any()
        ):
            raise ArithmeticError("invalid natural path")
        counts += np.bincount(code, minlength=3)
        checked += int(replayed)
        for arm in (old, new):
            digest.update(np.packbits(arm).tobytes())
        digest.update(code.astype(np.uint8).tobytes())
        digest.update(paid.astype(np.uint8).tobytes())
    return dict(index=i, counts=counts.tolist(), checked=checked, sha256=digest.hexdigest())


def report(work: list[Job], route: Row, rows: list[Row]) -> Row:
    cells: list[Row] = []
    tails: list[Row] = []
    unresolved: list[list[int]] = []
    for (i, _, pairs), row in zip(work, rows, strict=True):
        counts = row["counts"]
        if row["index"] != i or len(counts) != 3 or min(counts) < 0 or sum(counts) != DRAWS:
            raise ValueError("invalid position or natural counts")
        directions = [forecast(k, d, counts[k], route["either_upper"]) for k, d in pairs]
        unresolved.extend([i, t["code"]] for t in directions if t["clear_lower"] < PLANNING)
        cells.append({**row, "directions": directions})
        tails.extend(directions)
    return dict(
        domain=DOMAIN,
        stage="development",
        purpose="planning only, natural Apex plus route envelope, no full-stream test",
        eligible_for_selection=False,
        eligible_for_ci=False,
        qualified=False,
        live_authorized=False,
        diagnostic_sha256=DIAGNOSTIC,
        cost_sha256=PILOT,
        sources=PINS,
        roster_sha256=diagnostics.ROSTERS["other"],
        variant="bellman-5",
        draws_per_law=DRAWS,
        batch=BATCH,
        pilot=route,
        pilot_family_alpha=0.005,
        natural_cp_tail=TAIL,
        joint_confidence=0.95,
        future_streams=STREAMS,
        direction_alpha=DIRECTION,
        cells=cells,
        summary=dict(
            directions=len(tails),
            min_clear_lower=min(t["clear_lower"] for t in tails),
            min_clear_plugin=min(t["clear_plugin"] for t in tails),
            all_52_union_lower=max(0.0, 1 - fsum(t["fail_upper"] for t in tails)),
            planning_threshold=PLANNING,
            unresolved=unresolved,
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    files = parser.add_mutually_exclusive_group(required=True)
    files.add_argument("--out", type=Path)
    files.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        parser.error("choose a fresh path")
    if args.check is not None and not args.check.is_file():
        parser.error("missing archive")
    work, route = jobs(), pilot()
    print("development laws", len(work), "either route upper", route["either_upper"], flush=True)
    rows: list[Row] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(natural, work):
            rows.append(row)
            print(len(rows), "of", len(work), "position", row["index"], flush=True)
    doc = report(work, route, rows)
    cost.save_or_check(doc, args.out, args.check)
    print(doc["summary"], flush=True)


if __name__ == "__main__":
    main()
