"""Development-only simultaneous launch bounds on all 1,084 legacy positions.

The target for each position averages over its uniformly permuted chronology
and fresh independent draws. A non-switching path costs at most natural Apex A.
The direct path costs at most 41. A local path can exceed A only after a quiet
two-round prefix. Bound its positive excess by R, allowing any admitted cap.
A focal draw is independent of its preceding positions, including bank credit.
Thus E[A + H*(41-A) + J*R] upper-bounds the target, for H and J upper bounds
on the probabilities of direct and local opening. Since the events are disjoint
and R <= 41-A, one can cap J at 1-H after maximizing the direct probability.

Independent pilot counts bound compatibility and stability on each roster by
Bernoulli KL (the equal-mean binomial mgf dominates the heterogeneous product).
Focal simulation is independent of that entire pilot. For X equal to the
bounded expression above, and each fixed positive lambda below 1/21, the product
of (1 + lambda*(20-X)) divided by exp(n*lambda*(20-E[X])) is a nonnegative
supermartingale. Inverting Ville's inequality gives an upper bound valid at
every checkpoint. Allocate across rosters, rates, positions, gates and lambdas
by union bound. This is development evidence only, never qualification.

Run with --out NEW.json or reproduce all bounds with --check COST.json using
the same validator. The roster and prefix digests bind the position order and
the per-position pilot counts. Each focal digest binds (A + 42*quiet) bytes
then R bytes in each deterministic batch. Unresolved means the upper bound
exceeds 20, not that the policy overspent. In particular the conservative
41-launch local envelope can leave inexpensive policies unresolved.

Timing checks before this run used separate diagnostic seeds 1234512 and
123451214. These draws, the prefix pilot, and all focal draws are ineligible
for selection, confirmation and qualification. The local envelope for stress
363-365 requires the unchanged three-point reference path at caps 9 through
20. The bounds do not cover an alternative three-point local wager there.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from math import comb, fsum, log
from pathlib import Path
from typing import Any

from bench import apex_stop, low_study
from bench.frontier import draw
from bench.ledger_policy import selected
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v4 import control, paths, scalar

DOMAIN = "arci-v4-cost-development/1"
SIZES = {"stress": 432, "historical": 144, "other": 508}
GATES = (3, 4, 5)
RATES = (0.04, 0.025, 0.014, 0.008, 0.004, 0.002)
PILOT = 512
LOOKS = (768, 2304, 6912, 20736)
PILOT_TAIL = 0.005 / (2 * len(SIZES))
FOCAL_TAIL = 0.045 / (sum(SIZES.values()) * len(GATES) * len(RATES))


def digest(item: object) -> str:
    return sha256(json.dumps(item, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def seed(section: str, i: int, offset: int, *, domain: str = DOMAIN) -> int:
    phase = "prefix" if offset == -1 else "focal"
    return int(digest([domain, phase, section, i, offset]), 16)


def upper(k: int, n: int, alpha: float = PILOT_TAIL) -> float:
    if not (0 <= k <= n and n > 0 and 0 < alpha < 1):
        raise ValueError("invalid pilot counts")
    x = lo = k / n
    hi = 1.0
    for _ in range(55):
        p = (lo + hi) / 2
        if p >= 1:
            break
        kl = (k * log(x / p) if k else 0) + (n - k) * log((1 - x) / (1 - p))
        if kl > -log(alpha):
            hi = p
        else:
            lo = p
    return min(1.0, hi + 1e-12)


def tail(t: int, k: int, p: float) -> float:
    """Uniform t-subset of heterogeneous Bernoulli trials, mean rate <= p.

    The count pgf is proportional to the derivative of order N-t in x of
    product_i(x + 1-p_i + p_i*z) at x=0. For Im z > 0 all roots in x lie
    strictly below the real axis or at -1. Their convex hull excludes 0.
    By Gauss-Lucas this persists under differentiation. Thus the pgf has
    only real nonpositive roots, so the count is Poisson-binomial. Hoeffding's
    comparison bounds its upper tail by the binomial when k-1 >= t*p.
    """
    if k > t:
        return 0.0
    if k - 1 < t * p:
        return 1.0
    return min(1.0, fsum(comb(t, j) * p**j * (1 - p) ** (t - j) for j in range(k, t + 1)) + 1e-12)


def routes(width: int, quiet: float, stable: float) -> tuple[float, tuple[float, ...]]:
    if width <= 56 or not 0 <= stable <= quiet <= 1:
        raise ValueError("invalid roster")
    # Drop the focal position, then sample a uniform subset of its predecessors.
    q = min(1.0, quiet * width / (width - 1))
    s = min(1.0, stable * width / (width - 1))

    def direct(t: int) -> float:
        return tail(t, (3 * t + 3) // 4, q)

    h = (fsum(direct(t) for t in range(8, 16)) + (width - 16) * direct(16)) / width
    # Ignoring the two additional compatible votes conservatively enlarges J.
    js = tuple(
        (2 + fsum(tail(t, g, s) for t in range(2, 56)) + (width - 56) * tail(56, g, s)) / width
        for g in GATES
    )
    return h, js


def sample(
    section: str, i: int, spec: Row, offset: int, count: int, *, domain: str = DOMAIN
) -> tuple[Design, Any, Any, Any, Any]:
    np = import_module("numpy")
    d = Design(spec["source"], spec["n"], spec["m"])
    n = d.tasks
    rng = np.random.default_rng(seed(section, i, offset, domain=domain))
    a, b, masks = draw.sample(spec, d, rng, count)
    if masks is not None:
        raise ValueError("legacy roster must have complete observations")
    a.setflags(write=False)
    b.setflags(write=False)
    x, y = a[:, :2], b[:, :2]
    flips = (x[:, 0] != x[:, 1]).sum(1)
    changed = (x != y).sum((1, 2))
    repeated = ((x[:, 0] != y[:, 0]) & (x[:, 1] != y[:, 1]) & (x[:, 0] == x[:, 1])).sum(1)
    quiet = (100 * flips <= 4 * n) & (100 * changed <= 16 * n) & (100 * repeated <= n)
    return d, a, b, quiet, quiet & (flips == 0)


def pilot(job: tuple[str, int, Row]) -> tuple[int, int]:
    _, _, _, q, s = sample(*job, -1, PILOT)
    return int(q.sum()), int(s.sum())


def local(d: Design, a: Any, b: Any) -> Any:
    """Uniform cap envelope in the three-point design shared by the five variants."""
    np = import_module("numpy")
    n, m = d.tasks, d.points
    if m != 3 or any(control.affected(n, m, v) for v in control.OPTIONS.values()):
        raise ValueError("local envelope requires the common policy")
    # Use the very same two-round handoff as the registered frontier generator.
    init = import_module("bench.low_paths")._opening(n, m, a[:, :2], b[:, :2])
    loss = (a & ~b).sum(2, dtype=np.int32)
    gain = (b & ~a).sum(2, dtype=np.int32)
    baseline = a.sum(2, dtype=np.int32).cumsum(1, dtype=np.int32)
    variant = control.OPTIONS["reference"]
    data, edge = paths.deadlines(n, m, loss, gain, variant, init, baseline)
    # Charge the entire horizon for numerical edge rows. Check a scalar row
    # per batch, preserving the original task order, at every deadline.
    costs = 1 + 2 * (data.astype(np.int32) // 5)
    if (costs > 1 + 2 * np.arange(9, 21)).any() or (costs < 5).any():
        raise ArithmeticError("invalid local charge")
    rows = [
        list(zip(map(int, x), map(int, y), strict=True)) for x, y in zip(a[0], b[0], strict=True)
    ]
    if not edge[0]:
        for c in range(9, 21):
            if scalar.run(d, rows, c, "local", variant).launches != costs[0, c - 9]:
                raise ArithmeticError("local cap replay mismatch")
    return np.where(edge, 41, costs.max(1))


def bounds(logs: Any, count: int, *, tail: float = FOCAL_TAIL) -> list[float]:
    # The simultaneous event holds at all looks, including adaptive stopping.
    cutoff = -log(tail)
    return [
        min(
            41.0,
            min(20 + (cutoff - float(v)) / (count * lmb) for v, lmb in zip(row, RATES, strict=True))
            + 1e-9,
        )
        for row in logs
    ]


def focal(
    job: tuple[str, int, Row, float, tuple[float, ...]],
    *,
    domain: str = DOMAIN,
    looks: tuple[int, ...] = LOOKS,
    tail: float = FOCAL_TAIL,
    envelope_positions: tuple[int, ...] = (363, 364, 365),
) -> Row:
    np = import_module("numpy")
    section, i, spec, h, js = job
    audit_local = section == "stress" and i in envelope_positions
    logs = np.zeros((len(js), len(RATES)))
    total = quiet_count = excess = count = 0
    rates = np.array(RATES)
    local_rates = np.minimum(1 - h, np.array(js))
    evidence = sha256()
    limits = [41.0] * len(js)
    for target in looks:
        while count < target:
            size = min(2048, target - count)
            d, a, b, q, _ = sample(section, i, spec, count, size, domain=domain)
            outcome, _ = apex_stop.score(d, a, b, selected(d), checks=1)
            cost = outcome.launches.astype(np.int64)
            if ((cost < 3) | (cost > 41) | (cost % 2 == 0)).any():
                raise ArithmeticError("invalid natural charge")
            switch = q & (cost >= 5)
            room = switch * (41 - cost)
            if audit_local and switch.any():
                room[switch] = np.maximum(0, local(d, a[switch], b[switch]) - cost[switch])
            envelope = cost + h * (41 - cost) + local_rates[:, None] * room
            logs += np.log1p((20 - envelope[:, :, None]) * rates).sum(1)
            evidence.update(bytes((cost + 42 * q).astype(np.uint8)))
            evidence.update(bytes(room.astype(np.uint8)))
            total += int(cost.sum())
            excess += int(room.sum())
            quiet_count += int(q.sum())
            count += size
        limits = bounds(logs, count, tail=tail)
        if max(limits) <= 20:
            break
    return dict(
        n=count,
        total=total,
        quiet=quiet_count,
        room=excess,
        upper=limits,
        sha256=evidence.hexdigest(),
    )


def experiment(pool: ProcessPoolExecutor) -> Row:
    groups = low_study.roster()
    out: Row = {}
    for section, width in SIZES.items():
        cells = groups[section]
        if len(cells) != width:
            raise ValueError("changed roster")
        jobs = [(section, i, c) for i, c in enumerate(cells)]
        prefixes = list(pool.map(pilot, jobs, chunksize=4))
        quiet, stable = (sum(x) for x in zip(*prefixes, strict=True))
        q, s = upper(quiet, PILOT * width), upper(stable, PILOT * width)
        h, js = routes(width, q, s)
        print(section, "prefix", quiet, stable, h, js, flush=True)
        rows = []
        for i, row in enumerate(pool.map(focal, [(*job, h, js) for job in jobs])):
            rows.append(row)
            if (
                (i + 1) % 64 == 0
                or row["upper"][0] > 20
                or (section == "stress" and i in (363, 364, 365))
            ):
                print(section, i, row["n"], [round(v, 4) for v in row["upper"]], flush=True)
        out[section] = dict(
            roster_sha256=digest(cells),
            prefix_sha256=digest(prefixes),
            quiet=quiet,
            stable=stable,
            direct_upper=h,
            local_upper=js,
            cells=rows,
            unresolved=[
                [i for i, r in enumerate(rows) if r["upper"][j] > 20] for j in range(len(GATES))
            ],
        )
    return dict(
        domain=DOMAIN,
        qualified=False,
        live_authorized=False,
        pilot=PILOT,
        looks=LOOKS,
        gates=GATES,
        rates=RATES,
        joint_confidence=0.95,
        sections=out,
    )


def save_or_check(doc: Row, out: Path | None, check: Path | None) -> None:
    """Exact replay in the pinned environment, including every cost and digest."""
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    if check is not None:
        if out is not None or check.read_text(encoding="ascii") != raw:
            raise ValueError("cost replay differs from the archived run")
    elif out is not None:
        with out.open("x", encoding="ascii", newline="\n") as f:
            f.write(raw)
    else:
        raise ValueError("choose --out or --check")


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
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        doc = experiment(pool)
    save_or_check(doc, args.out, args.check)


if __name__ == "__main__":
    main()
