"""Exploratory policy search on disjoint seeded development draws only.

Read older screen settings with Config(**row["config"]). Later options
default to disabled. Scores from these searches are calibration traces.
Only night_shrink_bench uses the separate comparison seed.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any, NamedTuple

from bench.centered_worlds import panel_array, seed
from bench.night_shrink import Config, candidate
from bench.night_shrink_paths import Frame, Walk, prepare, walk
from bench.sparse_arrays import Design
from bench.tuned.archive import dump
from bench.v21_compare import SETS, Job, jobs, sources
from bench.v21_worlds import generate


class Sample(NamedTuple):
    design: Design
    cells: list[Job]
    frames: list[Frame]
    reps: int


def sample(n: int, m: int, reps: int, domain: str, full: bool = False) -> Sample:
    if not domain.startswith("night-shrink-"):
        raise ValueError("separate development domains required")
    np = import_module("numpy")
    cells = [
        j
        for j in jobs(reps, reps)
        if (j.d.tasks, j.d.points) == (n, m)
        and (
            full
            or j.stage != "synthetic"
            or j.d.cell in ("noise10", "noise40", "noise60", "noise80")
        )
    ]
    rows = []
    for j in cells:
        panel = None if j.stage == "synthetic" else panel_array(sources()[j.d.cell].subset(n))
        a, b = generate(
            j.d, j.shape, panel, np.random.default_rng(seed(j.d, j.shape, domain)), reps
        )
        rows.append(prepare(j.d, a, b))
    frames = []
    for t in range(20):
        fields = [
            np.concatenate(
                [(row[t][k] + i * reps if k == 0 else row[t][k]) for i, row in enumerate(rows)]
            )
            for k in range(len(Frame._fields))
        ]
        frames.append(Frame(*fields))
    return Sample(Design("dev", n, m), cells, frames, reps)


def report(data: Sample, run: Walk, stop: Any) -> dict[str, Any]:
    np = import_module("numpy")
    y = np.array([j.target or 0 for j in data.cells])
    cost = stop.reshape(-1, data.reps).mean(1)
    active = (stop == run.launches).reshape(-1, data.reps)
    scores = ((run.verdict.reshape(-1, data.reps) == y[:, None]) & active).mean(1)

    def rate(stage: str, shape: str = "") -> float:
        return float(
            scores[
                [j.stage == stage and (not shape or j.shape == shape) for j in data.cells]
            ].mean()
        )

    worst = data.cells[int(np.argmax(cost))]
    endpoints = [j.stage == "synthetic" and j.shape in ("loss0", "loss8") for j in data.cells]
    return dict(
        endpoints=float(scores[endpoints].mean()),
        primary=rate("primary"),
        unchanged=rate("transfer", "identical"),
        transfer=rate("transfer"),
        challenge=rate("challenge"),
        half=rate("challenge", "swap50"),
        threequarters=rate("challenge", "swap75"),
        peak=float(cost.max()),
        worst=worst.d.name + "/" + worst.shape,
        objective=float(
            (scores[[j.stage not in ("synthetic", "stress") for j in data.cells]]).mean()
        ),
        mean=float(cost.mean()),
    )


def optimize(data: Sample, run: Walk, c: Config, peak: float) -> tuple[Config, dict[str, Any]]:
    np = import_module("numpy")
    n, m = data.design.tasks, data.design.points
    times = np.arange(20, dtype=np.int32)[:, None]
    gaps = np.stack([f.gap for f in data.frames])
    best = -1.0
    winner = c
    chosen: dict[str, Any] = {}
    for start, decay, gap in product((3, 5, 7), (0, 4, 8), (0, 20, 35)):
        at_risk = times >= start
        trace = np.where(at_risk, run.distance + decay * (times - start), -1)
        minstop = run.launches
        if gap:
            early = (times >= c.gate) & (100 * gaps <= gap * n * m * times)
            minstop = np.minimum(minstop, np.where(early, 2 * times + 1, 41).min(0))
        lo, hi = 60, 281
        while hi - lo > 1:
            x = (lo + hi) // 2
            stop = np.minimum(minstop, np.where(trace > x, 2 * times + 1, 41).min(0))
            if stop.reshape(-1, data.reps).mean(1).max() <= peak:
                lo = x
            else:
                hi = x
        stop = np.minimum(minstop, np.where(trace > lo, 2 * times + 1, 41).min(0))
        measures = report(data, run, stop)
        v = measures["objective"] + 0.4 * measures["primary"] + 0.1 * measures["unchanged"]
        if v > best:
            best = v
            winner = replace(c, start=start, threshold=lo, decay=decay, gap=gap)
            chosen = measures
    return winner, chosen


def configs(n: int, m: int) -> list[Config]:
    base = Config(first_p=12 if n * m == 200 else 19, first_b=19 if n * m == 200 else 24)
    out = [base]
    for a, b, k in [
        (80, 90, 2),
        (120, 120, 2),
        (150, 150, 2),
        (100, 100, 6),
        (125, 120, 6),
        (85, 100, 8),
        (135, 130, 1),
    ]:
        out.append(replace(base, pass_scale=a, block_scale=b, prior=k))
    for odds, atom in [(2, 25), (8, 50), (32, 80), (128, 50), (1024, 85)]:
        out.append(replace(base, odds=odds, atom=atom))
    for ap, ab in ((8, 8), (8, 23), (20, 20), (24, 28), (28, 32)):
        out.append(replace(base, first_p=ap, first_b=ab))
    for ceiling in (23, 27, 30):
        out.append(replace(base, ceiling=ceiling))
    for boost in (0, 150, 200):
        out.append(replace(base, boost=boost))
    return out


def refined(n: int, m: int) -> list[Config]:
    base = Config(odds=8, first_p=12 if n * m <= 300 else 14, first_b=18, ceiling=21, signal=100)
    out = []
    for cap, sig in product((18, 21, 23, 25), (0, 50, 100, 150)):
        out.append(replace(base, ceiling=cap, signal=sig))
    for a, b, k in (
        (85, 95, 1),
        (95, 110, 4),
        (100, 125, 2),
        (110, 135, 4),
        (125, 125, 2),
        (85, 100, 6),
        (80, 90, 2),
        (150, 150, 1),
    ):
        out.append(replace(base, pass_scale=a, block_scale=b, prior=k))
    for odds, atom in ((1, 25), (2, 50), (4, 50), (8, 80), (32, 50), (64, 75)):
        out.append(replace(base, odds=odds, atom=atom))
    for a, b in ((7, 9), (9, 14), (10, 23), (12, 15), (14, 21), (16, 19), (21, 24)):
        out.append(replace(base, first_p=a, first_b=b))
    for boost in (0, 50, 125, 175, 250):
        out.append(replace(base, boost=boost))
    return out


def fit(arg: tuple[int, int, int, str]) -> list[dict[str, Any]]:
    n, m, reps, domain = arg
    data = sample(n, m, reps, domain)
    out = []
    cases = refined(n, m) if domain.endswith("v2") else configs(n, m)
    for c in cases:
        run = walk(data.design, data.frames, candidate(n, m, c))
        win, stats = optimize(data, run, c, 19.15)
        out.append(dict(n=n, m=m, config=asdict(win), metrics=stats))
        print(
            (n, m),
            len(out),
            *(round(stats[k], 4) for k in ("primary", "unchanged", "challenge", "objective")),
            flush=True,
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reps", type=int, default=250)
    parser.add_argument("--domain", default="night-shrink-screen-v1")
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("new output needed")
    designs = [(100, 2), (100, 3)] if args.quick else SETS
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(fit, [(n, m, args.reps, args.domain) for n, m in designs]))
    args.out.write_bytes(
        dump(dict(domain=args.domain, reps=args.reps, results=rows, eligible_for_ci=False))
    )


if __name__ == "__main__":
    main()
