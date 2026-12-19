"""Fresh, fixed-size historical precision study of bellman-5. Development only.

Run python -B -m bench.v4.historical --plan and retain the printed digest
before generating any outcomes. Run again with --freeze DIGEST --out NEW.json
or --check historical-dev.json in the pinned validator. Use one BLAS thread
per worker. The signed-off protocol for any future study is separate.

Each replicate is one full, independently permuted 144-position stream with
an empty bank. K10 uses the same paired tasks at ten rounds. Natural Apex
uses its own original stopping time up to 20 rounds, without ledger clipping.
Only bellman-5 is constrained by the bank. Paired guard differences take the
values -1, 0 or 1. Endpoints use integer sums of differences per stream, not
a fictitious sample of independent positions.

For planning only, predict 300,000 fresh streams per marginal comparison.
Put a Dirichlet(1/2,...,1/2) prior on all possible integer difference bins,
including unobserved ones. Draw the multinomial law from its posterior, then
draw new counts and reapply the original paired lower bound in each replicate.
This accounts for uncertainty in the fitted law under the assumed model. It
does not validate exchangeability or guarantee future performance. Bound
joint assurance between a union floor and the weakest marginal, without
multiplying dependent probabilities. The simultaneous Monte Carlo intervals
describe numerical uncertainty only. The cost projection instead scales the
observed histogram and has no probability interpretation. No schedule, policy,
selection, evaluation, transport or qualification data are changed by this run.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from math import fsum, log, sqrt
from pathlib import Path
from typing import Any

from bench import ledger_bounds as audit
from bench import low_audit, low_replay, low_stats
from bench.frontier import study, tables
from bench.night_eval_stats import Row
from bench.v4 import control, k10
from bench.v4 import diagnostics as d
from bench.v4.independent import ROOT, encode, pinned

DOMAIN = "arci-v4-development/historical-precision/1"
SECTION = "historical"
STREAMS = 60_000
WIDTH = 144
BLOCK = 2_000
FUTURE = 300_000
SIMULATIONS = 65_536
MC_TAIL = 0.05 / (2 * (WIDTH + len(audit.ENDPOINTS)))
SOURCES = {
    **d.PINS,
    "v4/scalar.py": "f8bacc7fb103511de0339c56f64890cf1229d72f0acacd3ce834404c6fa54289",
    "v4/diagnostics.py": "04c91a7dfe413ce42b2e09b8bbce7a5de1b880cef143d811ea5897fd3dfc6a52",
    "v4/independent.py": "52f1c1dc6132fbb62b822ce6b0d247cabede399bbca170d8293122d3dd98512f",
    "v4/k10.py": "02b655334f6aa356cfa42d7b3ea2c1724506731f03fb5359be9959bf0a446763",
    "night_eval_stats.py": "201df7e1be1c03c5d8690eacba745f4eea7182700dd2710a346ae95690717032",
    "low_stats.py": "87e373998123ce713703a7ca9abcc915e04159a8fd7c1957f75d21b91007e92e",
    "frontier/online.py": "e3d5d16b96ea67731e646d835266b16af7f0f971feb45c6e1be3ab85dd66e0b6",
    "night_stress.py": "193ff579d06678da5c4de7f42e01c9c5b2350c325eda5d71831e71e43e7b38a5",
    "ledger_policy.py": "a68e57f95f23e7b636bc8619c9cee7ec7a7c5e27871016d3e702390fdc22ece6",
}
LEDGER = "0e23887c4c69f443a90619cde5cb46cf02305a210b503c963328c1ccfe5be699"


def plan() -> Row:
    for name, h in SOURCES.items():
        pinned(ROOT / "bench" / name, h)
    pinned(ROOT / "src/arci/launch_ledger.py", LEDGER)
    control.packed()
    tables.arrays()
    if (
        len(d.cells(SECTION)) != WIDTH
        or len(audit.ENDPOINTS) != 12
        or d.GATE != 5
        or control.Variant(100, True, True) != d.VARIANT
        or d.POWER != 0.015 / 162
        or low_stats.COST != 0.015 / 1084
        or low_audit.COUNTS[SECTION] != FUTURE
    ):
        raise ValueError("changed historical design")
    return dict(
        domain=DOMAIN,
        stage="development",
        streams=STREAMS,
        positions=WIDTH,
        block=BLOCK,
        controls=dict(
            rule="bellman-5",
            settings=d.VARIANT._asdict(),
            gate=d.GATE,
            opening=0,
            capacity=60,
            allowance=20,
            maximum=41,
        ),
        roster_sha256=d.ROSTERS[SECTION],
        sources=SOURCES,
        ledger_sha256=LEDGER,
        script_sha256=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        block_sha256=control.DIGEST,
        actions_sha256=tables.DIGEST,
        versions=k10.VERSIONS,
        k10_sources=k10.PINS,
        package=k10.PACKAGE,
        guard_floor=-0.01,
        endpoint_floor=0,
        power_alpha=d.POWER,
        cost_alpha=low_stats.COST,
        forecast=dict(
            streams=FUTURE,
            replicates=SIMULATIONS,
            prior_per_bin=0.5,
            monte_carlo_tail=MC_TAIL,
            scope="144 guards and 12 endpoints only",
        ),
    )


def key() -> str:
    return sha256(encode(plan())).hexdigest()


def projected_lower(counts: Any, is_guard: bool) -> Any:
    """Vectorized registered lower limits on hypothetical 300k count tables."""
    np = import_module("numpy")
    width = counts.shape[1] // 2
    if (
        width < 1
        or (is_guard and width != 1)
        or counts.shape[1] != 2 * width + 1
        or counts.dtype.kind != "i"
        or (counts < 0).any()
        or (counts.sum(1) != FUTURE).any()
    ):
        raise ValueError("invalid future difference counts")
    values = np.arange(-width, width + 1, dtype=np.int64)
    total, squares = counts @ values, counts @ (values**2)
    alpha = d.POWER / (2 if is_guard else 1)
    t = log(2 / alpha)
    variance = (FUTURE * squares - total**2) / (FUTURE**2 * (FUTURE - 1))
    penalty = np.sqrt(2 * t * variance) + (7 / 3) * 2 * width * t / (FUTURE - 1)
    if is_guard:
        penalty = np.minimum(penalty, sqrt(-2 * log(alpha) / FUTURE))
    lower = (total / FUTURE - penalty) / width
    return np.maximum(-1.0, lower) if is_guard else lower


def forecast(hist: list[int], label: int | str) -> Row:
    np = import_module("numpy")
    if sum(hist) != STREAMS or any(type(x) is not int or x < 0 for x in hist):
        raise ValueError("invalid development histogram")
    guard = type(label) is int
    seed = study.seed(DOMAIN, "posterior-predictive", label)
    rng = np.random.default_rng(seed)
    probs = rng.dirichlet(np.array(hist) + 0.5, size=SIMULATIONS)
    future = rng.multinomial(FUTURE, probs).astype(np.int64)
    lower = projected_lower(future, guard)
    clears = int((lower > (-0.01 if guard else 0)).sum())
    scaled = np.array([hist], dtype=np.int64) * (FUTURE // STREAMS)
    return dict(
        same_rates_lower=float(projected_lower(scaled, guard)[0]),
        simulated_passes=clears,
        predictive_pass=clears / SIMULATIONS,
        mc_lower=1 - audit.binomial(SIMULATIONS - clears, SIMULATIONS, MC_TAIL),
        mc_upper=audit.binomial(clears, SIMULATIONS, MC_TAIL),
    )


def joint(items: list[Row]) -> Row:
    return dict(
        comparisons=len(items),
        union_floor=max(0.0, 1 - fsum(1 - x["predictive_pass"] for x in items)),
        marginal_ceiling=min(x["predictive_pass"] for x in items),
        mc_union_floor=max(0.0, 1 - fsum(1 - x["mc_lower"] for x in items)),
        mc_marginal_ceiling=min(x["mc_upper"] for x in items),
    )


def profile(charges: Any, code: Any) -> Row:
    np = import_module("numpy")
    hist = np.bincount(charges, minlength=42).tolist()
    return dict(
        counts=np.bincount(code, minlength=4).tolist(), hist=hist, launches=int(charges.sum())
    )


def comparison(ours: Any, theirs: Any, target: int) -> Row:
    np = import_module("numpy")
    joint_counts = np.bincount(4 * ours + theirs, minlength=16).reshape(4, 4)
    hits = ours == target
    other = theirs == target
    return dict(
        verdict_pairs=joint_counts.tolist(),
        wins=int((hits & ~other).sum()),
        losses=int((other & ~hits).sum()),
        ties=int((hits == other).sum()),
    )


def cell(index: int, spec: Row, data: Any) -> Row:
    np = import_module("numpy")
    paid, code, raw, natural, apex = data.T
    target = spec["target"] + 1
    candidate = profile(paid, code)
    hist = candidate["hist"]
    pair = comparison(code, raw, target)
    guard = d.guard(pair["wins"], pair["losses"], STREAMS)
    prediction = forecast([pair["losses"], pair["ties"], pair["wins"]], index)
    factor = FUTURE // STREAMS
    audit.match(
        prediction["same_rates_lower"],
        d.guard(factor * pair["wins"], factor * pair["losses"], FUTURE)["lower"],
        "guard projection",
    )
    return dict(
        index=index,
        design=spec,
        candidate=candidate,
        K10=profile(np.full_like(raw, 20), raw),
        natural_apex=profile(natural, apex),
        vs_K10=pair,
        guard=guard,
        vs_natural=comparison(code, apex, target),
        natural_vs_K10=comparison(apex, raw, target),
        cost_upper=audit.cost_upper(hist, STREAMS),
        same_rates_cost_upper=audit.cost_upper([factor * x for x in hist], FUTURE),
        forecast=prediction,
    )


def summarize(grid: list[Row], data: Any) -> Row:
    np = import_module("numpy")
    if data.shape != (STREAMS, WIDTH, 5) or data.dtype != np.uint8:
        raise ValueError("invalid stream matrix")
    rows = [cell(i, c, data[:, i]) for i, c in enumerate(grid)]
    truth = np.array([c["target"] + 1 for c in grid], np.int8)
    code, raw, apex = (data[:, :, k] for k in (1, 2, 4))
    endpoints = d.endpoints(grid, code, raw)
    delta = (code == truth).astype(np.int8) - (raw == truth)
    for name, item in endpoints.items():
        ids = [i for i, c in enumerate(grid) if c["stage"] + "/endpoint/" + c["shape"] == name]
        width = len(ids)
        values = delta[:, ids].sum(1, dtype=np.int64)
        hist = np.bincount(values + width, minlength=2 * width + 1).tolist()
        item["difference_hist"] = hist
        item["forecast"] = forecast(hist, name)
        factor = FUTURE // STREAMS
        penalty = audit.penalty(
            item["sum"] * factor, item["squares"] * factor, FUTURE, 2 * width, d.POWER
        )
        audit.match(
            item["forecast"]["same_rates_lower"],
            (item["sum"] / STREAMS - penalty) / width,
            "endpoint projection",
        )
    totals: Row = {}
    for name, x in (("candidate", code), ("K10", raw), ("natural_apex", apex)):
        totals[name] = dict(
            correct=int((x == truth).sum()),
            wrong=int((x == 2 - truth).sum()),
            errors=int((x == 3).sum()),
            launches=sum(r[name]["launches"] for r in rows),
        )
    a = [r["forecast"] for r in rows]
    b = [e["forecast"] for e in endpoints.values()]
    return dict(
        cells=rows,
        endpoints=endpoints,
        totals=totals,
        guard_misses=[r["index"] for r in rows if not r["guard"]["noninferior"]],
        endpoint_misses=[name for name, r in endpoints.items() if not r["superior"]],
        cost_misses=[r["index"] for r in rows if r["cost_upper"] > 20],
        projection=dict(
            guards=joint(a),
            endpoints=joint(b),
            power=joint(a + b),
            same_rates_guard_misses=[i for i, p in enumerate(a) if p["same_rates_lower"] <= -0.01],
            same_rates_endpoint_misses=[
                k for k, e in endpoints.items() if e["forecast"]["same_rates_lower"] <= 0
            ],
            same_rates_cost_misses=[r["index"] for r in rows if r["same_rates_cost_upper"] > 20],
        ),
    )


def project(tape: Any, order: Any) -> tuple[Any, Row]:
    np = import_module("numpy")
    active, routes = d.paths(tape, order)
    paid, code, cut = low_replay.project(active, order)
    charged = np.take_along_axis(paid, order, axis=1).astype(np.int64)
    excess = (charged - 20).cumsum(1)
    window = excess - np.minimum(0, np.minimum.accumulate(excess, axis=1))
    if (
        cut.any()
        or paid.max() > 41
        or excess.max() > 0
        or window.max() > 60
        or (tape[:, :, 2] > 2).any()
        or (code > 2).any()
    ):
        raise ArithmeticError("invalid historical projection")
    records = np.stack((paid, code, tape[:, :, 2], tape[:, :, 0], tape[:, :, 1]), axis=2)
    return records, dict(
        routes=routes,
        prefix=int(excess.max()),
        window=int(window.max()),
        maximum=int(paid.max()),
        launches=int(paid.sum()),
    )


def run(pool: ProcessPoolExecutor) -> Row:
    np = import_module("numpy")
    grid = d.cells(SECTION)
    root = study.seed(DOMAIN)
    records = np.empty((STREAMS, WIDTH, 5), np.uint8)
    blocks = []
    for start in range(0, STREAMS, BLOCK):
        jobs = [
            (SECTION, c, study.seed(root, SECTION, i, start), BLOCK) for i, c in enumerate(grid)
        ]
        tape = np.empty((BLOCK, WIDTH, 28), np.uint8)
        draws, outputs = sha256(), sha256()
        for i, (part, digest) in enumerate(pool.map(d.batch, jobs)):
            tape[:, i] = part
            draws.update(digest)
            outputs.update(part.tobytes())
        key = study.seed(root, "block", start)
        ((cols, order),) = study.chronologies(SECTION, key, BLOCK, 1, 1, WIDTH)
        if not np.array_equal(cols, np.arange(WIDTH)):
            raise ValueError("unexpected bank structure")
        data, ledger = project(tape, order)
        records[start : start + BLOCK] = data
        blocks.append(
            dict(
                start=start,
                draws_sha256=draws.hexdigest(),
                tape_sha256=outputs.hexdigest(),
                order_sha256=sha256(order.astype("<u4").tobytes()).hexdigest(),
                records_sha256=sha256(data.tobytes()).hexdigest(),
                ledger=ledger,
            )
        )
        print("completed streams", start + BLOCK, STREAMS, flush=True)
    return dict(blocks=blocks, **summarize(grid, records))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=3)
    parser.add_argument("--freeze")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--out", type=Path)
    mode.add_argument("--check", type=Path)
    args = parser.parse_args()
    protocol = plan()
    digest = sha256(encode(protocol)).hexdigest()
    if args.plan:
        print(digest)
        return
    previous = None
    if args.check is not None:
        previous = args.check.read_bytes().replace(b"\r\n", b"\n")
        if json.loads(previous)["plan_sha256"] != digest:
            parser.error("changed replay plan")
    elif args.freeze != digest or args.out is None or args.out.exists():
        parser.error("require a matching --freeze SHA256 and new --out")
    k10.check_sources()
    print("frozen development plan", digest, flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        result = run(pool)
    if digest != key():
        raise ValueError("plan changed while running")
    record = (
        encode(
            dict(
                plan=protocol,
                plan_sha256=digest,
                stage="development",
                qualified=False,
                live_authorized=False,
                eligible_for_ci=False,
                eligible_for_selection=False,
                **result,
            )
        )
        + b"\n"
    )
    if previous is not None:
        if previous != record:
            raise ValueError("historical precision replay mismatch")
    elif args.out is not None:
        with args.out.open("xb") as f:
            f.write(record)
    print(result["guard_misses"], result["endpoint_misses"], result["projection"])


if __name__ == "__main__":
    main()
