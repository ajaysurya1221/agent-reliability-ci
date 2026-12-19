"""Pre-confirmation search over predictable policies and fixed stopping cutoffs."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench.centered_paths import VARIANTS, paths, tables
from bench.centered_worlds import POWER, VERSION, Result, draw, panel_array, seed
from bench.sparse_arrays import Design
from bench.tuned.archive import write
from bench.tuned.fast_validator import evaluate
from bench.tuned_history import COMMIT, DIGEST, History, history, load

SETS = tuple(product((100, 200), (2, 3)))
DEV = 3000
PROTOCOL: dict[str, Any] = {
    "selection": "maximize minimum pooled gain across four endpoints over K10, then sum, "
    "lower worst-design p95, simpler policies. Shortest equivalent cap with mean <=19.5.",
    "exploration": "Stable variant added after initial failed grid. Same development stream. "
    "Explored shift start at rounds 2,3,4, amplitudes 3/4 and 1, activation by count "
    "and day-to-day sign consistency, optional second-look shift 1/3 and early futility. "
    "Specified sign consistency requires all completed rounds to share the same difference.",
    "primary": list(POWER),
    "confirm_reps": 20000,
    "boundary_reps": 100000,
    "independent_noise": [1, 6],
    "mean_limit": 20,
    "maximum": 41,
    "alpha_family": 0.05,
    "gain_vs_K10": "paired Hoeffding lower bounds above zero, Bonferroni over 4 endpoints",
    "sparse_guards": "minimum gain +15 points on swap_zero, at least -1.5 points "
    "on identical and uniform_2m, measured by point estimates.",
    "historical_scope": "Conditional on Gate 2. Equal weight for both sources and all four "
    "designs. Unresolved decisions are always misses. No field-transfer claim.",
}


def panels() -> dict[str, History]:
    blobs = load()
    return {c: history(blobs, c) for c in ("oa-tool", "an-tool")}


def search(config: tuple[int, int], *, sources: dict[str, History]) -> dict[str, Any]:
    np = import_module("numpy")
    n, p = config
    data: dict[str, list[tuple[str, str, Result, int]]] = {v: [] for v in VARIANTS}
    for src in sources:
        d = Design(src, n, p)
        panel = panel_array(sources[src].subset(n))
        for shape, target in POWER.items():
            rng = np.random.Generator(np.random.PCG64(seed(d, shape, "dev")))
            a, b = draw(d, shape, panel, rng, DEV)
            comp = evaluate(a[:, :10], b[:, :10], d.margin)
            score = int((comp == target).sum())
            for v in VARIANTS:
                r, _ = paths(d, v, a, b, checks=2)
                data[v].append((src, shape, r, score))
    results = {}
    for v, rows in data.items():
        best = None
        for cap in range(20, 8, -1):
            limit = 1 + 2 * cap
            deltas = dict.fromkeys(POWER, 0)
            costs = []
            cells = {}
            for src, shape, r, score in rows:
                cost = np.minimum(r.launches, limit)
                win = int(((r.verdict == POWER[shape]) & (r.launches <= limit)).sum())
                deltas[shape] += win - score
                cells[f"{src}:{shape}"] = dict(
                    correct=win, K10=score, mean_launches=float(cost.mean())
                )
                costs.append(cost)
            max_cost = float(np.max(np.mean(costs, axis=1)))
            if max_cost <= 19.5:
                if best is not None and deltas != best["paired_delta"]:
                    break
                best = dict(
                    variant=v,
                    stop_after=cap,
                    paired_delta=deltas,
                    max_mean=max_cost,
                    p95=int(np.percentile(costs, 95, method="inverted_cdf")),
                    policy_sha256=tables(n, p, v).digest,
                    cells=cells,
                )
        if best is None:
            raise ValueError("no feasible candidate")
        results[v] = best
    print(config, [(v, i["stop_after"], i["paired_delta"]) for v, i in results.items()], flush=True)
    return results


def select(grid: dict[str, dict[str, Any]]) -> dict[str, Any]:
    keys = [f"{n}:{m}" for n, m in SETS]
    if set(grid) != set(keys) or any(set(grid[k]) != set(VARIANTS) for k in keys):
        raise ValueError("incomplete policy grid")

    def rank(choice: tuple[str, ...]) -> tuple[int, int, int, int]:
        rows = [grid[k][v] for k, v in zip(keys, choice, strict=True)]
        scores = [sum(x["paired_delta"][target] for x in rows) for target in POWER]
        return (
            min(scores),
            sum(scores),
            -max(x["p95"] for x in rows),
            -sum(VARIANTS.index(v) for v in choice),
        )

    selected = max(product(VARIANTS, repeat=4), key=rank)
    return {
        k: {s: grid[k][v][s] for s in ("variant", "stop_after", "policy_sha256")}
        for k, v in zip(keys, selected, strict=True)
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.jobs < 1:
        parser.error("expected new output and positive jobs")
    worker = partial(search, sources=panels())
    with ProcessPoolExecutor(max_workers=min(4, args.jobs)) as pool:
        grid = {f"{n}:{p}": row for (n, p), row in zip(SETS, pool.map(worker, SETS), strict=True)}
    chosen = select(grid)
    write(
        args.out,
        dict(
            version=VERSION,
            commit=COMMIT,
            inventory=DIGEST,
            reps=DEV,
            development=grid,
            policies=chosen,
            protocol=PROTOCOL,
        ),
    )
    print(chosen)


if __name__ == "__main__":
    main()
