"""Simulation-only selection of the predictable hedge and stopping coefficients."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import next_eval as study
from bench import night_stress as stress
from bench import slack_stake_paths as fast
from bench.centered_confirmation import boundary
from bench.next_predict_train_fit import smooth
from bench.night_stake_train import Bank, Trace
from bench.slack_stake import Config
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, write
from bench.v21_compare import Job
from bench.v21_worlds import generate


def bank(n: int, m: int, domain: str, reps: int, layout: str = "taskwise") -> Bank:
    np = import_module("numpy")
    k = f"{n}:{m}"
    plan = study.grid("development", (reps, max(10, reps // 2), reps), "all", (k,))
    jobs = []
    pieces = []
    for spec in plan:
        d = Design(spec["source"], n, m)
        count = spec["reps"]
        if spec["study"] == "stress" and layout != "all" and spec["layout"] != layout:
            continue
        key = int.from_bytes(sha256(dump([domain, stress.stream_key(spec)])).digest(), "big")
        rng = np.random.default_rng(key)
        array = None if spec["layout"] == "independent" else stress.panel(d.cell, n)
        if spec["study"] == "stress":
            a, b = stress.draw(spec, array, rng, count)
        elif spec["shape"] == "heterogeneous":
            a, b = boundary(d, rng, count)
        else:
            a, b = generate(d, spec["shape"], array, rng, count)
        pieces.append(fast.encode(d, a, b))
        jobs.append(
            Job(
                "stress" if spec["study"] == "stress" else spec["stage"],
                d,
                spec["shape"],
                spec["target"],
                count,
            )
        )
    sizes = np.array([j.reps for j in jobs])
    return Bank(
        (n, m),
        jobs,
        sizes,
        np.repeat(np.arange(len(jobs)), sizes),
        np.repeat(np.array([j.target or 2 for j in jobs]), sizes),
        np.concatenate(pieces, axis=2),
    )


def trace(b: Bank, c: Config) -> Trace:
    outcome, times, idx, _ = fast.roll(*b.design, b.raw, c)
    return Trace(b, fast.features(*b.design, b.raw, idx), times, outcome == b.targets)


def metrics(b: Bank, power: Any, cost: Any) -> dict[str, float]:
    np = import_module("numpy")
    hist = np.array([j.stage in ("primary", "transfer", "challenge") for j in b.cases])
    shifted = np.array([j.shape.startswith("swap_") for j in b.cases])
    stress = np.array([j.stage == "stress" and j.target is not None for j in b.cases])
    return dict(
        peak=float(cost.max()),
        stress=float(power[stress].mean()),
        plain=float(power[stress & ~shifted].mean()),
        swaps=float(power[stress & shifted].mean()),
        hist=float(power[hist].mean()),
        mean=float(cost[stress].mean()),
    )


def optimistic(t: Trace) -> dict[str, float]:
    np = import_module("numpy")
    b = t.bank
    # A loose training screen using a common distance penalty for all looks.
    y = 176 - 4 * t.inputs[:, 1]
    tt = np.array(fast.LOOKS)[:, None]
    origin = b.origin
    p = np.zeros(len(b.cases))
    cost = p.copy()
    for x in range(45, 300, 6):
        times = np.minimum(t.times, np.where(y > x, tt, 20).min(0))
        c = 1 + 2 * np.bincount(origin, times) / b.sizes
        acc = np.bincount(origin, t.correct & (times == t.times)) / b.sizes
        ok = c <= 19.25
        cost[ok] = c[ok]
        p[ok] = acc[ok]
    return metrics(b, p, cost)


def options(n: int, m: int) -> list[Config]:
    vals = []
    for first in (4, 10):
        for boost in (95, 115, 135, 155):
            for mix in (0, 15):
                vals.append(Config(first=first, boost=boost, mix=mix))
    vals.extend(
        [
            replace(Config(), **x)
            for x in [
                dict(first=1, boost=98, plus=1),
                dict(first=4, boost=106, prior=40, shrink=1),
                dict(boost=105, block=45),
                dict(boost=145, block=-22),
                dict(boost=95, slope=3),
                dict(boost=100, slope=5),
                dict(boost=114, slope=4, block=10),
                dict(boost=135, slope=-3),
                dict(boost=150, slope=-5),
                dict(boost=140, tail=150),
                dict(boost=115, tail=10),
                dict(boost=105, guarded=28, cap=32),
                dict(boost=130, guarded=28, cap=32),
                dict(boost=115, guarded=30, cap=46, prior=35, shrink=1),
                dict(boost=125, trigger=4, warm=40, second=14),
                dict(boost=120, trigger=3, warm=95, second=20),
                dict(boost=120, trigger=3, adjust=0, pool=40),
                dict(boost=130, trigger=3, pool=65),
            ]
        ]
    )
    return vals


def refined(n: int, m: int) -> list[Config]:
    # More weight on distance to the margin to avoid underspending near a crossing.
    output = []
    for mix in (12, 25, 40, 60, 80):
        for boost in (95, 110, 125, 140, 155):
            output.append(Config(first=9, boost=boost, mix=mix, second=16, plain=17))
    rng = import_module("random").Random(9417)
    pick = rng.choice
    for _ in range(70):
        output.append(
            Config(
                first=pick((4, 8, 11, 14)),
                plus=pick((0, 3, 6)),
                second=pick((11, 15, 19, 22)),
                plain=pick((12, 16, 20, 23)),
                warm=pick((50, 67, 85)),
                trigger=pick((2, 3, 4)),
                mix=pick((15, 25, 35, 50, 60)),
                boost=pick((100, 115, 125, 135, 145, 155)),
                block=pick((-10, 0, 10, 25)),
                slope=pick((-3, -1, 0, 1, 3)),
                prior=pick((32, 45, 60)),
                pool=pick((0, 0, 25, 55)),
                shrink=pick((1, 2, 4)),
                cap=pick((36, 44, 54)),
                guarded=pick((24, 28, 31, 34)),
                tail=pick((10, 50, 120)),
            )
        )
    return output


def choose(t: Trace, limit: float, weight: float, steps: int = 22) -> Any:
    b = t.bank
    # Supply training-only weights to the existing deterministic numerical fitter.
    proxy = [
        j._replace(shape="swap50")
        if j.stage == "stress"
        else j._replace(shape="identical")
        if j.shape in ("identical", "swap50")
        else j._replace(shape="swap75")
        if j.shape == "uniform_2m"
        else j
        for j in b.cases
    ]
    return smooth(
        t._replace(bank=b._replace(cases=proxy)),
        limit=limit,
        focus=(5.0, weight),
        steps=steps,
        initial=None,
    )


def train(args: tuple[int, int, str, int, str]) -> None:
    n, m, domain, reps, out = args
    b = bank(n, m, domain, reps)
    report = []
    for i, c in enumerate(refined(n, m) if domain.startswith("hedge-b") else options(n, m)):
        t = trace(b, c)
        r = optimistic(t)
        report.append(dict(i=i, config=asdict(c), scores=r))
        print(n, m, i, *[round(v, 5) for v in r.values()], flush=True)
    write(Path(out) / f"screen-{n}-{m}.json", report)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--jobs", type=int, default=2)
    cli.add_argument("--reps", type=int, default=120)
    cli.add_argument("--domain", default="hedge-a1")
    args = cli.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(
            pool.map(
                train, [(n, m, args.domain, args.reps, str(args.out)) for n, m in study.DESIGNS]
            )
        )


if __name__ == "__main__":
    main()
