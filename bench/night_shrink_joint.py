"""Calibration with additional historical losses near the decision boundary.

Both independent task resampling and shared paired rounds preserve the
empirical marginal law. Independent thinning of candidate successes induces
a true loss of j*m/4. Balanced fixed swaps leave that mean unchanged.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from hashlib import sha256
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench.centered_worlds import panel_array, seed
from bench.night_shrink import Config, candidate
from bench.night_shrink_calibrate import objective
from bench.night_shrink_paths import Frame, prepare, stopped, walk
from bench.night_shrink_search import Sample, report, sample
from bench.night_shrink_seek import frontier
from bench.tuned.archive import dump, read
from bench.v21_compare import Job, sources

DOMAIN = "night-shrink-joint-v1"


def examples(job: Job, domain: str, include_mixture: bool = False) -> list[tuple[Job, Any, Any]]:
    np = import_module("numpy")
    d, reps = job.d, job.reps
    panel = panel_array(sources()[d.cell].subset(d.tasks))
    flat = panel.reshape(-1, d.tasks)
    layouts = ["taskwise", "shared"]
    if include_mixture:
        layouts.append("mixture")
    trials = []
    for layout, j, swap in product(layouts, (2, 3, 4, 5), (False, True)):
        shape = f"{layout}-{'swap' if swap else 'plain'}-{j}"
        rng = np.random.default_rng(seed(d, shape, domain))
        idx = rng.integers(
            len(flat), size=(reps, 20, 1 if layout == "shared" else d.tasks), dtype=np.int32
        )
        if layout == "mixture":
            idx = np.where(rng.integers(2, size=(reps, 20, 1)), idx, idx[:, :, :1])
        columns = np.arange(d.tasks)
        a, b = flat[idx, columns], flat[idx ^ 1, columns]
        if swap:
            k = d.tasks * d.points // 50
            yes = np.flatnonzero(flat.all(0))
            no = np.flatnonzero(~flat.any(0))
            if min(len(yes), len(no)) < k:
                raise ValueError("insufficient stable tasks")
            b[:, :, yes[:k]] = False
            b[:, :, no[:k]] = True
        thinning = j * d.points / (400 * float(panel.mean()))
        if not 0 < thinning < 1:
            raise ValueError("invalid thinning")
        b &= rng.random(b.shape) >= thinning
        stress = Job("stress", d, shape, 1 if j < 4 else -1 if j > 4 else None, reps)
        trials.append((stress, a, b))
    return trials


def expanded(n: int, m: int, reps: int, domain: str) -> Sample:
    np = import_module("numpy")
    base = sample(n, m, reps, domain, full=True)
    cells = base.cells.copy()
    extra = []
    for source in base.cells:
        if source.shape != "identical":
            continue
        for item, a, b in examples(source, domain):
            cells.append(item)
            extra.append(prepare(item.d, a, b))
    frames = []
    for t, f in enumerate(base.frames):
        pieces = []
        for k, field in enumerate(f):
            more = [
                (row[t][k] + i * reps if k == 0 else row[t][k])
                for i, row in enumerate(extra, len(base.cells))
            ]
            pieces.append(np.concatenate([field, *more]))
        frames.append(Frame(*pieces))
    return Sample(base.design, cells, frames, reps)


def fit(arg: tuple[list[dict[str, Any]], int, float, bool]) -> list[dict[str, Any]]:
    choices, reps, cost, guard = arg
    choices = sorted(choices, key=lambda row: -row["score"])[: 1 if guard else 2]
    n, m = choices[0]["n"], choices[0]["m"]
    data = expanded(n, m, reps, DOMAIN)
    results = []
    for i, r in enumerate(choices):
        c = Config(**r["config"])
        run = walk(data.design, data.frames, candidate(n, m, c))
        before = report(data, run, stopped(data.design, data.frames, run, c).launches)
        cfg, row = frontier(
            data,
            run,
            c if guard else replace(c, interior=20),
            cost,
            criterion=objective,
            guard=guard,
        )
        results.append(
            dict(
                n=n,
                m=m,
                source=r["config"],
                initial=before,
                config=asdict(cfg),
                metrics=row,
                score=objective(row),
            )
        )
        print(
            (n, m),
            i,
            round(before["peak"], 3),
            *(round(row[k], 4) for k in ("primary", "unchanged", "challenge", "endpoints", "peak")),
            row["worst"],
            flush=True,
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reps", type=int, default=480)
    parser.add_argument("--cost", type=float, default=18.85)
    parser.add_argument(
        "--guard",
        action="store_true",
        help="refine each joint winner on the same calibration draws",
    )
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("new output needed")
    prior = read(args.input)
    groups = prior["results"]
    if args.guard and (
        prior["domain"] != DOMAIN or prior["reps"] != args.reps or prior["cost"] != args.cost
    ):
        raise ValueError("guard refinement requires matching joint draws")
    digest = sha256(args.input.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(fit, [(group, args.reps, args.cost, args.guard) for group in groups]))
    document = dict(
        domain=DOMAIN,
        reps=args.reps,
        cost=args.cost,
        source=digest,
        results=rows,
        eligible_for_ci=False,
    )
    with args.out.open("xb") as out:
        out.write(dump(document) + b"\n")


if __name__ == "__main__":
    main()
