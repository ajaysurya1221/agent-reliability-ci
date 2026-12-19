"""Disjoint paired development rehearsal for stress and dedicated low retention.

Print and retain the --plan digest before drawing, then run with --freeze
DIGEST --out NEW.json. Use --check FILE for full replay with one BLAS thread
per worker. This module uses only generated development inputs. No checkpoints,
registration, network, policy choice, evaluation samples or live permissions.

Per roster, retain all 432 positions in each of 2,000 independent chronological
streams. Natural Apex keeps its original stopping time without bank clipping.
Prior is frozen Apex on a separate ledger. Both are distinct from Bellman-5.
The inherited cohort and arithmetic verifier retain full per-position evidence.
A second routing pass checks paired moments against complete stream scores.

Forecast the five pooled power gates only. First scale observed moments to
60,000 streams at identical rates. Separately apply a Bayesian bootstrap to
whole paired stream vectors. Within each cohort, draw Dirichlet weights with
one unit per observed stream and sample 60,000 whole vectors with replacement.
This keeps dependence among contrasts and between positions sharing a ledger.
Reapply the original empirical Bernstein bounds, with full support even for
one-sided observed samples. This model cannot invent unseen stream types or
account for changes in the workloads. Between cohorts, report a union floor
and a marginal ceiling. Monte Carlo coverage describes simulation noise only.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from math import log
from pathlib import Path
from typing import Any

from bench import ledger_bounds as audit
from bench import ledger_results, low_replay, low_stats, low_study
from bench.frontier import study, tables
from bench.night_eval_stats import Row
from bench.v4 import confirmation, control, historical, k10
from bench.v4 import diagnostics as d
from bench.v4.independent import ROOT, encode, pinned

DOMAIN = "arci-v4-development/natural-retention/1"
STREAMS = 2000
WIDTH = 432
FUTURE = 60000
SIMULATIONS = 32768
MC_BATCH = 256
MC_TAIL = 0.05 / (2 * 9)
COLUMNS = {"stress": ("retention", "vs_K10"), "low": ("retention", "vs_K10", "vs_prior")}
ROSTERS = {
    "stress": "5f250d4a1849bfcf780d8dbc3993b33ed683d1589f09424c07896f2012dbffa6",
    "low": "d49a69b91864cc65730f259c32b0cd27916749b744570fd9facb8010dad00282",
}
SOURCES = {
    **historical.SOURCES,
    "v4/confirmation.py": "84123204991e298c6e9b43ac1fc7ab3ec624ede7751c00658a64bb2dbfa433bd",
    "ledger_results.py": "7ad7c38fd8f2ea40453bcd493312241a4d3d84b971cd728f96ad4bc3057f9f58",
    "ledger_study.py": "6f29a72d431eaa6e2d2f3af9f31ffa599dfebfe9a31f7c4cc324f788d4db23d5",
    "low_draw.py": "bc5ea6cb97817a4f9718fd66ed8b664c99c44ecec0851bd787f356cc6872e2df",
    "frontier/released.py": "133f3c4981afaff525d802bf9be809ff625991819d1d3a06ba2ea2b356074d60",
    "low_calibration.json": "c750f1be6b62ff48a88cbaa1ab47160582e01fff6f6eb1afd5e54109ff1cc2c5",
    "low_k10.py": "db8a7f7ab38042bfeec113e48263b1372dbeab9745bccee4c4025b33470667b5",
    "v4/historical.py": "5d30c518aa498b8285a85c8d2963a0495affa8b836d28ed4086908293dfb1aae",
    "low_paths.py": "fc2a9e960d2e8d0ea63cf4908f74a37ba80bbbfcb2a704ebfd37cce3c88239a4",
}


def plan() -> Row:
    for name, digest in SOURCES.items():
        pinned(ROOT / "bench" / name, digest)
    pinned(ROOT / "src/arci/launch_ledger.py", historical.LEDGER)
    grid = confirmation.roster()
    tables.arrays()
    for section, expected in ROSTERS.items():
        if (
            sha256(encode(grid[section])).hexdigest() != expected
            or low_study.COUNTS[section] != FUTURE
            or len(grid[section]) != WIDTH
        ):
            raise ValueError("unexpected development roster")
    return dict(
        domain=DOMAIN,
        stage="development",
        streams=STREAMS,
        width=WIDTH,
        rosters=ROSTERS,
        policy="bellman-5",
        gate=confirmation.GATE,
        opening=0,
        capacity=60,
        allowance=20,
        script_sha256=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        sources=SOURCES,
        ledger_sha256=historical.LEDGER,
        actions_sha256=tables.DIGEST,
        block_sha256=control.DIGEST,
        versions=k10.VERSIONS,
        k10_sources=k10.PINS,
        package=k10.PACKAGE,
        power_alpha=low_stats.POWER,
        cost_alpha=low_stats.COST,
        error_alpha=low_stats.DIRECTION,
        diagnostic_alpha=low_stats.DIAGNOSTIC,
        retention_floor=-0.01,
        parity=0.01,
        columns=COLUMNS,
        forecast=dict(
            model="paired-stream Bayesian bootstrap",
            streams=FUTURE,
            repetitions=SIMULATIONS,
            batch=MC_BATCH,
            mc_tail=MC_TAIL,
            scope="five pooled power gates",
        ),
    )


def seed(section: str, i: int) -> str:
    if section not in ROSTERS or type(i) is not int or not 0 <= i < WIDTH:
        raise ValueError("unexpected development position")
    return sha256(encode([DOMAIN, section, "draw", i])).hexdigest()


def batch(job: tuple[str, int, Row]) -> bytes:
    section, i, c = job
    return import_module("bench.v4.confirmation")._draw(c, seed(section, i), STREAMS)


def limits(totals: Any, squares: Any, n: int) -> tuple[Any, Any]:
    np = import_module("numpy")
    t = log(2 / low_stats.POWER)
    variance = (n * squares - totals**2) / (n**2 * (n - 1))
    if (variance < 0).any():
        raise ValueError("inconsistent paired moments")
    radius = np.sqrt(2 * t * variance) + (7 / 3) * 2 * WIDTH * t / (n - 1)
    return (totals / n - radius) / WIDTH, (totals / n + radius) / WIDTH


def events(section: str, lower: Any, upper: Any) -> Row:
    retention = lower[:, 0] > -0.01
    lead = lower[:, 1] > 0
    if section == "stress":
        return dict(retention=retention, lead=lead, all_power=retention & lead)
    if section != "low":
        raise ValueError("unexpected power family")
    prior = lower[:, 2] > 0
    parity = ~lead & (lower[:, 1] > -0.01) & (upper[:, 1] < 0.01)
    return dict(
        retention=retention,
        lead_prior=prior,
        raw_superiority=lead,
        raw_parity=parity,
        raw_parity_or_lead=lead | parity,
        all_power=retention & prior & (lead | parity),
    )


def forecast(section: str, values: Any) -> Row:
    np = import_module("numpy")
    if (
        values.shape != (STREAMS, len(COLUMNS[section]))
        or values.dtype != np.int64
        or (abs(values) > WIDTH).any()
    ):
        raise ValueError("expected complete paired stream vectors")
    factor = FUTURE // STREAMS
    sums, squares = values.sum(0) * factor, (values**2).sum(0) * factor
    lo, hi = limits(sums[None, :], squares[None, :], FUTURE)
    scenario: Row = {}
    for j, label in enumerate(COLUMNS[section]):
        radius = audit.penalty(int(sums[j]), int(squares[j]), FUTURE, 2 * WIDTH, low_stats.POWER)
        verified = (int(sums[j]) / FUTURE - radius) / WIDTH
        audit.match(float(lo[0, j]), verified, "scaled historical support")
        scenario[label] = dict(lower=float(lo[0, j]), upper=float(hi[0, j]))
    fixed = {k: bool(x[0]) for k, x in events(section, lo, hi).items()}
    # Group identical vectors. Aggregation of Dirichlet weights adds parameters.
    vectors, multiplicity = np.unique(values, axis=0, return_counts=True)
    rng = np.random.default_rng(study.seed(DOMAIN, "forecast", section))
    successes: dict[str, int] = dict.fromkeys(fixed, 0)
    for _ in range(SIMULATIONS // MC_BATCH):
        weights = rng.dirichlet(multiplicity.astype(float), size=MC_BATCH)
        counts = rng.multinomial(FUTURE, weights).astype(np.int64)
        lo, hi = limits(counts @ vectors, counts @ (vectors**2), FUTURE)
        for k, flag in events(section, lo, hi).items():
            successes[k] += int(flag.sum())
    prediction = {
        k: dict(
            simulated_passes=v,
            predictive_pass=v / SIMULATIONS,
            mc_lower=1 - audit.binomial(SIMULATIONS - v, SIMULATIONS, MC_TAIL),
            mc_upper=audit.binomial(v, SIMULATIONS, MC_TAIL),
        )
        for k, v in successes.items()
    }
    return dict(
        same_rates=scenario,
        same_rates_checks=fixed,
        unique_vectors=len(vectors),
        predictive=prediction,
    )


def verify(section: str, grid: list[Row], tape: Any, order: Any, result: Row) -> Row:
    np = import_module("numpy")
    compact = np.empty((*order.shape, 28), np.uint8)
    compact[:, :, :3] = tape[:, :, :3]
    if (tape[:, :, 69] & 2).any():
        raise ValueError("unexpected missingness")
    compact[:, :, 3] = (tape[:, :, 69] & 1) | ((tape[:, :, 69] & 4) >> 1)
    compact[:, :, 4:] = tape[:, :, 21:45]
    active, routes = d.paths(compact, order)
    audit.match(routes, result["routes"], "route counts")
    paid, code, _ = low_replay.project(active, order)
    prior, prior_cost = ledger_results.project(tape, order)
    actual = np.take_along_axis(paid, order, axis=1).astype(np.int64)
    excess = (actual - 20).cumsum(1)
    peak = int((excess - np.minimum(0, np.minimum.accumulate(excess, axis=1))).max())
    if int(excess.max()) > 0 or peak != result["max_excess"] or peak > 60 or int(paid.max()) > 41:
        raise ArithmeticError("window audit failed")
    target = np.asarray([c["target"] + 1 for c in grid])
    hits = (code == target).sum(1, dtype=np.int64)
    baseline = dict(retention=tape[:, :, 1], vs_K10=tape[:, :, 2], vs_prior=prior)
    values = np.column_stack(
        [hits - (baseline[k] == target).sum(1, dtype=np.int64) for k in COLUMNS[section]]
    )
    sums, squares = values.sum(0), (values**2).sum(0)
    lo, hi = limits(sums[None, :], squares[None, :], STREAMS)
    for j, k in enumerate(COLUMNS[section]):
        saved = result["limits"][k]
        audit.match(int(sums[j]), saved["sum"], "paired sum")
        audit.match(int(squares[j]), saved["squares"], "paired second moment")
        audit.match(float(lo[0, j]), saved["lower"], "lower limit")
        if "upper" in saved:
            audit.match(float(hi[0, j]), saved["upper"], "upper limit")
    checks = {k: bool(x[0]) for k, x in events(section, lo, hi).items()}
    if section == "low":
        expected = (
            "superiority"
            if checks["raw_superiority"]
            else ("parity" if checks["raw_parity"] else "unresolved")
        )
        audit.match(expected, result["classification"], "classification")
    ancillary: Row = dict(apex=[], prior=[])
    for i, row in enumerate(result["cells"]):
        for k, a in (("candidate", paid), ("apex", tape[:, :, 0]), ("prior", prior_cost)):
            hist = np.bincount(a[:, i], minlength=42).tolist()
            audit.match(sum(j * c for j, c in enumerate(hist)), row["launches"][k], "histogram")
            if k == "candidate":
                audit.match(hist, row["hist"], "candidate charges")
            else:
                ancillary[k].append(hist)
    return dict(
        checks=checks,
        prefix=int(excess.max()),
        maximum=int(paid.max()),
        other_histograms=ancillary,
        stream_deltas=values.tolist(),
        forecast=forecast(section, values),
    )


def replay(pool: ProcessPoolExecutor, section: str) -> Row:
    np = import_module("numpy")
    grid = confirmation.roster()[section]
    tape = np.empty((STREAMS, WIDTH, 70), np.uint8)
    digest = sha256()
    jobs = [(section, i, c) for i, c in enumerate(grid)]
    for i, raw in enumerate(pool.map(batch, jobs)):
        digest.update(bytes.fromhex(seed(section, i)))
        digest.update(raw)
        tape[:, i] = np.frombuffer(raw, np.uint8).reshape(STREAMS, 70)
        if (i + 1) % 72 == 0:
            print(section, i + 1, WIDTH, flush=True)
    order_key = sha256(encode([DOMAIN, "chronology"])).hexdigest()
    order = import_module("bench.v4.confirmation")._order(order_key, section, 0, STREAMS, WIDTH)
    cohort = confirmation.Cohort(section, grid)
    cohort.add(tape, order)
    result = cohort.finish()
    confirmation.validate_cohort(section, grid, result, STREAMS)
    return dict(
        tape_sha256=digest.hexdigest(),
        order_sha256=sha256(order.astype("<u4").tobytes()).hexdigest(),
        cohort=result,
        **verify(section, grid, tape, order, result),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=6)
    parser.add_argument("--freeze")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan", action="store_true")
    group.add_argument("--out", type=Path)
    group.add_argument("--check", type=Path)
    args = parser.parse_args()
    proposal = plan()
    digest = sha256(encode(proposal)).hexdigest()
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
        sections = {s: replay(pool, s) for s in ROSTERS}
    joint = historical.joint([x["forecast"]["predictive"]["all_power"] for x in sections.values()])
    if sha256(encode(plan())).hexdigest() != digest:
        raise ValueError("plan changed during development replay")
    output = (
        encode(
            dict(
                stage="development",
                qualified=False,
                live_authorized=False,
                eligible_for_ci=False,
                eligible_for_selection=False,
                plan=proposal,
                plan_sha256=digest,
                sections=sections,
                joint_pooled_forecast=joint,
            )
        )
        + b"\n"
    )
    if previous is not None:
        if previous != output:
            raise ValueError("retention replay mismatch")
    elif args.out is not None:
        with args.out.open("xb") as f:
            f.write(output)
    print({k: v["checks"] for k, v in sections.items()}, joint)


if __name__ == "__main__":
    main()
