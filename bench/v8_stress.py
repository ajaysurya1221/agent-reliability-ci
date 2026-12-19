"""Independent diagnostics. These cells never enter policy choice or the scorecard."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.change_tuned import TunedState, build_rule
from arci.schema import Verdict
from bench.centered_compare import stop
from bench.centered_dev import panels
from bench.centered_paths import paths
from bench.centered_worlds import STRESS, Result, agentstats, draw, panel_array, seed, tango
from bench.sparse_arrays import DESIGNS, Design
from bench.tuned.archive import read, write
from bench.tuned.competitor import Gate
from bench.tuned_history import History
from bench.v8_compare import ROOT, audit, registered

STREAM = "v8-descriptive-01"
N = 2000
MISSING_N = 100
FRACTIONS = tuple(range(11))
CURVE = tuple(f"diffuse_{i}_quarters" for i in FRACTIONS)
COUPLED = ("independent_arms", "half_coupled", "coupled_arms")
MISSING = ("mcar_1pct", "mcar_6pct", "selective")
SHAPES = (*CURVE, *STRESS, "partial_swap", "flaky_only", "small_gains", *COUPLED)


def make(d: Design, panel: Any, shape: str, rng: Any, n: int = N) -> tuple[Any, Any]:
    np = import_module("numpy")
    m = float(d.margin)
    if shape in STRESS:
        return draw(d, shape, panel, rng, n)
    if shape not in SHAPES:
        raise ValueError("unknown diagnostic")
    if shape in COUPLED:
        u = rng.random((n, 20, d.tasks))
        v = rng.random(u.shape)
        prob = COUPLED.index(shape) / 2
        return u < 0.8, np.where(rng.random(u.shape) < prob, u, v) < 0.8 - m
    if shape == "flaky_only":
        # Half the tasks are deterministic ties. All regression is
        # distributed across the other, stochastically graded half.
        a = np.ones((n, 20, d.tasks), bool)
        b = a.copy()
        q = d.tasks // 2
        a[:, :, :q] = rng.random((n, 20, q)) < 0.8
        b[:, :, :q] = rng.random((n, 20, q)) < 0.8 - 4 * m
        return a, b
    a, b = draw(d, "identical", panel, rng, n)
    rate = float(panel.mean())
    if shape in CURVE:
        b &= rng.random(b.shape) >= CURVE.index(shape) * m / (4 * rate)
    elif shape == "small_gains":
        b |= rng.random(b.shape) < 0.5 * m / (1 - rate)
    elif shape == "partial_swap":
        # Choose stable tasks once, flip them with 75% probability per round.
        k = d.tasks * d.points // 50
        rows = np.arange(n)[:, None]
        for pool in (
            np.flatnonzero(panel.all(axis=(0, 1))),
            np.flatnonzero(~panel.any(axis=(0, 1))),
        ):
            if len(pool) < k:
                raise ValueError("not enough stable tasks")
            subset = pool[np.argpartition(rng.random((n, len(pool))), k - 1, axis=1)[:, :k]]
            b[rows, :, subset] ^= rng.random((n, k, 20)) < 0.75
    else:
        raise ValueError("unknown shape")
    return a, b


def expected_loss(d: Design, panel: Any, shape: str) -> float:
    """Net baseline minus candidate success probability under each draw law."""
    m = float(d.margin)
    if shape in CURVE:
        return CURVE.index(shape) * m / 4
    if shape in (*COUPLED, *MISSING):
        return m
    return {
        "partial_swap": 0.0,
        "flaky_only": 2 * m,
        "small_gains": -m / 2,
        "mixed_2m": 2 * m,
        "half_m": m / 2,
        "random_arm": 0.0,
        "candidate_incident": 0.08 * float(panel.mean()),
        "outage": 0.8 * m,
        "swap_plus_m": m,
        "conc_det_m": m,
        "uniform_m": m,
    }[shape]


def stats(r: Result) -> dict[str, Any]:
    np = import_module("numpy")
    hist = np.bincount(r.launches.astype(int))
    return dict(
        PASS=int((r.verdict == 1).sum()),
        BLOCK=int((r.verdict == -1).sum()),
        INC=int((r.verdict == 0).sum()),
        mean=float(r.launches.mean()),
        p95=int(np.percentile(r.launches, 95, method="inverted_cdf")),
        maximum=int(r.launches.max()),
        above20=int((r.launches > 20).sum()),
        launch_histogram={str(i): int(n) for i, n in enumerate(hist) if n},
    )


def missing(d: Design, panel: Any, shape: str) -> dict[str, Any]:
    np = import_module("numpy")
    rng = np.random.default_rng(seed(d, shape, STREAM))
    a, b = draw(d, "uniform_m", panel, rng, MISSING_N)
    if shape == "selective":
        # Preferentially hide candidate failures under an exact mean margin.
        ma = np.zeros_like(a)
        mb = (a & ~b) & (rng.random(a.shape) < 0.9)
    else:
        rate = {"mcar_1pct": 0.01, "mcar_6pct": 0.06}[shape]
        ma, mb = rng.random(a.shape) < rate, rng.random(b.shape) < rate
    aa = np.where(ma, -1, a)
    bb = np.where(mb, -1, b)
    records: dict[str, Any] = {}
    for version in ("v8", "v7"):
        rule = build_rule(
            "audit",
            [f"t{i:03d}" for i in range(d.tasks)],
            20,
            margin=str(d.margin),
            centered=version == "v7",
            centered_v2=version == "v8",
        )
        totals = {
            v.value: 0 for v in (Verdict.PASS, Verdict.BLOCK, Verdict.INCONCLUSIVE, Verdict.ERROR)
        }
        costs = []
        for i in range(len(a)):
            state = TunedState(rule)
            for old, new in zip(aa[i], bb[i], strict=True):
                state.step_pairs(
                    [
                        (None if x < 0 else x, None if y < 0 else y)
                        for x, y in zip(old.tolist(), new.tolist(), strict=True)
                    ]
                )
                if state.held or state.verdict != Verdict.INCONCLUSIVE:
                    break
            totals[state.verdict.value] += 1
            costs.append(1 + 2 * state.round)
        counts = np.bincount(costs)
        records[version] = dict(
            counts=totals,
            mean=sum(costs) / MISSING_N,
            launch_histogram={str(i): int(n) for i, n in enumerate(counts) if n},
        )
    records["expected_loss"] = expected_loss(d, panel, shape)
    records["draw_sha256"] = sha256((aa + 1 + 3 * (bb + 1)).astype(np.uint8)).hexdigest()
    return records


def run_design(
    d: Design, *, sources: dict[str, History], policies: dict[str, Any]
) -> dict[str, Any]:
    np = import_module("numpy")
    scorer = import_module("bench.v8_paths").score
    panel = panel_array(sources[d.cell].subset(d.tasks))
    key = f"{d.tasks}:{d.points}"
    limit = read(ROOT / "centered_lock.json")["policies"][key]["stop_after"]
    result = {}
    gate = Gate()
    for shape in SHAPES:
        rng = np.random.default_rng(seed(d, shape, STREAM))
        a, b = make(d, panel, shape, rng)
        newer = scorer(d, a, b, policies[key])
        audit(d, a, b, newer, 2)
        legacy = stop(paths(d, "stable", a, b, checks=2)[0], limit)
        sparse, sparse_checks = paths(d, "sparse", a, b, checks=2)
        other = agentstats(d, a, b, gate, 10, checks=1)
        raw = tango(d, (a & ~b).sum(2), (b & ~a).sum(2))
        result[shape] = dict(
            draw_sha256=sha256(a | (b.astype(np.uint8) << 1)).hexdigest(),
            expected_loss=expected_loss(d, panel, shape),
            simulated_loss=float(a.mean() - b.mean()),
            v8=stats(newer),
            v7=stats(legacy),
            sparse=stats(sparse),
            sparse_checks=sparse_checks,
            K10=stats(other),
            Tango=stats(raw),
        )
    return dict(design=d.name, complete=result, missing={s: missing(d, panel, s) for s in MISSING})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--lock-sha256", required=True)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    policies = registered(args.lock, args.lock_sha256)
    worker = partial(run_design, sources=panels(), policies=policies)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        cells = list(pool.map(worker, DESIGNS))
    if registered(args.lock, args.lock_sha256) != policies:
        raise ValueError("lock changed during study")
    write(
        args.out,
        dict(
            scope="Diagnostic only. Counts include unresolved outcomes and errors.",
            stream=STREAM,
            lock_sha256=args.lock_sha256,
            reps=N,
            missing_reps=MISSING_N,
            cells=cells,
        ),
    )
    print(
        len(cells) * N * len(SHAPES), "complete", len(cells) * MISSING_N * len(MISSING), "missing"
    )
