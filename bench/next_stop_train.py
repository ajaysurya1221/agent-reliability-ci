"""Rebuild a selected offline controller on the original development draws.

The whole-panel, independent-task and mixed layouts are deliberately separate
from the variable-coupling diagnostic. All sampled panels, including earlier
transfer panels, were available for training and selection. A terminal class
is required for a positive training reward. Empirical near-margin and exact
boundary costs also constrain the policy when no reward is assigned.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from hashlib import sha256
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench.centered_confirmation import boundary
from bench.centered_worlds import panel_array, seed
from bench.next_stop_model import LABEL, StakeSpec, create
from bench.next_stop_paths import full, mapped
from bench.night_stop_adjust import Tune, solve
from bench.night_stop_extend import altered
from bench.night_stop_model import FEATURES, LOOKS, Tree
from bench.night_stop_paths import Path as Outcomes
from bench.night_stop_robust import cases, paired
from bench.night_stop_train import Batch, stats
from bench.night_stop_value import ValueSpec, extract, strata
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read
from bench.v21_compare import Job, jobs, sources
from bench.v21_worlds import generate

HERE = Path(__file__).resolve().parent
RECEIPT = HERE / "next_stop_recipe.json"


def work(
    n: int, m: int, reps: int, ordinary: int, extra: int, layouts: tuple[str, ...]
) -> list[Job]:
    data = [j for j in jobs(reps, ordinary) if (j.d.tasks, j.d.points) == (n, m)]
    extra_jobs: list[Job] = []
    for j in data:
        if j.shape == "identical":
            for layout, swap, q in product(layouts, (0, 1), range(2, 6)):
                extra_jobs.append(Job("stress", j.d, f"{layout}:{swap}:{q}", None, extra))
    extra_jobs.append(Job("stress", Design("persistent", n, m), "heterogeneous", None, extra))
    return data + cases(n, m, extra) + extra_jobs


def draw(j: Job, rng: Any) -> tuple[Any, Any]:
    d = j.d
    if j.stage == "intermediate":
        return paired(j, rng)
    if j.shape == "heterogeneous":
        return boundary(d, rng, j.reps)
    panel = None if j.stage == "synthetic" else panel_array(sources()[d.cell].subset(d.tasks))
    if j.stage == "stress":
        layout, s, q = j.shape.split(":")
        return altered(d, panel, layout, int(s), int(q), rng, j.reps)
    return generate(d, j.shape, panel, rng, j.reps)


def batch(
    n: int,
    m: int,
    spec: StakeSpec,
    domain: str,
    reps: int,
    ordinary: int,
    extra: int,
    layouts: tuple[str, ...],
) -> Batch:
    np = import_module("numpy")
    tasks = work(n, m, reps, ordinary, extra, layouts)
    sizes = np.array([j.reps for j in tasks])
    starts = np.cumsum(sizes) - sizes
    group = np.repeat(np.arange(len(tasks)), sizes)
    truth = np.repeat(np.array([j.target or 2 for j in tasks]), sizes)
    N = len(group)
    result = Outcomes(
        np.empty((len(LOOKS), len(FEATURES) + 8, N), np.int16),
        np.empty(N, np.int8),
        np.empty(N, np.int16),
        None,
    )
    start = 0
    arrays: list[tuple[Any, Any]] = []
    pending = 0
    for i, j in enumerate(tasks):
        rng = np.random.default_rng(seed(j.d, j.shape, "next-stop-" + domain))
        arrays.append(draw(j, rng))
        pending += j.reps
        if pending >= 3000 or i + 1 == len(tasks):
            a = np.concatenate([x[0] for x in arrays])
            b = np.concatenate([x[1] for x in arrays])
            subset = full(j.d, a, b, spec)
            for k in range(3):
                result[k][..., start : start + pending] = subset[k]
            start += pending
            pending = 0
            arrays.clear()
    return Batch(result, tasks, truth, group, starts, sizes)


def summary(b: Batch, trees: tuple[Tree, ...] | None) -> dict[str, Any]:
    np = import_module("numpy")
    if trees is None:
        power = np.add.reduceat(b.path.verdict == b.truth, b.starts) / b.sizes
        cost = np.add.reduceat(b.path.launches, b.starts) / b.sizes
    else:
        power, cost = stats(b, trees)
    result: dict[str, Any] = {}
    for stage in ("primary", "transfer", "challenge", "synthetic", "stress", "intermediate"):
        ids = [i for i, j in enumerate(b.cells) if j.stage == stage]
        known = [i for i in ids if b.cells[i].target is not None]
        result[stage] = dict(
            accuracy=float(power[known].mean()) if known else None,
            cost=float(cost[ids].mean()),
            worst=float(cost[ids].max()),
            over=int((cost[ids] > 19.65).sum()),
        )

    def score(predicate: Callable[[Job], bool]) -> float:
        return float(power[[i for i, j in enumerate(b.cells) if predicate(j)]].mean())

    top = np.argsort(-cost)[:10]
    return dict(
        groups=result,
        unchanged=score(lambda j: j.stage == "transfer" and j.shape == "identical"),
        swap50=score(lambda j: j.shape == "swap50"),
        swap75=score(lambda j: j.shape == "swap75"),
        primary=score(lambda j: j.stage == "primary"),
        max_cost=float(cost.max()),
        highest=[(b.cells[k].d.cell, b.cells[k].shape, float(cost[k])) for k in top],
        panel=[
            (j.d.cell, j.shape, float(power[k]), float(cost[k]))
            for k, j in enumerate(b.cells)
            if j.stage in ("primary", "transfer", "challenge")
        ],
    )


def conditioned(b: Batch, variant: int) -> Batch:
    return b._replace(path=mapped(b.path, b.cells[0].d.points, variant))


def freeze(entry: dict[str, Any], *, refit: bool = False, screen: bool = False) -> dict[str, Any]:
    n, m = entry["n"], entry["m"]
    p = StakeSpec(**entry["profile"])
    run = entry["selected"]
    variant, shift, cuts, market = run["params"]
    spec = ValueSpec(shift=shift, thresholds=tuple(cuts))
    base, width = strata(m, spec)
    limits = run["limits"]
    if len(limits) != len(LOOKS) or any(len(row) != width for row in limits):
        raise ValueError("inconsistent threshold dimensions")
    trees = tuple(extract(base, row) for row in limits)
    if refit:
        train = batch(
            n,
            m,
            p,
            entry["domain"] + "-train",
            entry["reps"],
            entry["synth"],
            entry["extra"],
            ("whole", "individual"),
        )
        learn = conditioned(train, variant)
        fitted, loops = solve(learn, spec, Tune(**entry["tune"]), market=market)
        if (
            fitted != trees
            or loops != run["iterations"]
            or dump(summary(learn, fitted)) != dump(run["fit"])
        ):
            raise ArithmeticError("training did not reproduce")
        del train, learn
    if screen:
        size = entry["screen"]
        watch = batch(
            n,
            m,
            p,
            entry["domain"] + "-screen",
            size,
            size // 2,
            entry["check"],
            ("whole", "individual", "half"),
        )
        result = summary(conditioned(watch, variant), trees)
        if dump(result) != dump(run["screen"]):
            raise ArithmeticError("screen did not reproduce")
    branches = trees[0][:-width]
    if any(t[:-width] != branches for t in trees):
        raise ValueError("non-shared branch structure")
    allowance = entry.get("allowance", [0, 0])
    model = create(n, m, p, trees, variant, (allowance[0], allowance[1]))
    return dict(
        profile=p._asdict(),
        branches=branches,
        limits=limits,
        variant=variant,
        allowance=allowance,
        digest=model.digest,
    )


def build(recipe: dict[str, Any]) -> dict[str, Any]:
    if recipe["eligible_for_ci"] is not False or recipe["version"] != LABEL:
        raise ValueError("unexpected calibration source")
    source = recipe["designs"]
    designs = {}
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        key = f"{n}:{m}"
        item = source[key]
        if (item["n"], item["m"]) != (n, m):
            raise ValueError("incorrect registered design")
        allowance = item["allowance"]
        if "supplement" in item:
            matches = [r for r in item["supplement"]["curve"] if r["allowance"] == allowance]
            if len(matches) != 1 or dump(matches[0]) != dump(item["screen_result"]):
                raise ValueError("allowance missing from calibration grid")
        elif any(allowance):
            raise ValueError("allowance was never calibrated")
        designs[key] = freeze(item)
    return dict(
        version=LABEL,
        eligible_for_ci=False,
        designs=designs,
        receipt=sha256(dump(recipe)).hexdigest(),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--recipe", type=Path, default=RECEIPT)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--refit", nargs="+", default=())
    cli.add_argument("--screen", nargs="+", default=())
    args = cli.parse_args()
    recipe = read(args.recipe)
    for key in sorted(set(args.refit) | set(args.screen)):
        freeze(recipe["designs"][key], refit=key in args.refit, screen=key in args.screen)
        print(key, "verified", flush=True)
    payload = dump(build(recipe))
    with args.out.open("xb") as file:
        file.write(payload + b"\n")
    print(sha256(payload).hexdigest())
