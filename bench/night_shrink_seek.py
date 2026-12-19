"""Choose a stopping frontier subject to a development cost ceiling."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from importlib import import_module
from math import floor
from pathlib import Path
from typing import Any

from bench.night_shrink import Config, candidate
from bench.night_shrink_paths import Walk, features, priority, walk
from bench.night_shrink_search import SETS, Sample, report, sample
from bench.tuned.archive import dump


def objective(row: dict[str, Any]) -> float:
    return (
        row["objective"]
        + 0.50 * row["primary"]
        + 0.25 * row["unchanged"]
        + 0.1 * row["half"]
        + 0.05 * row["threequarters"]
    )


def frontier(
    data: Sample,
    run: Walk,
    base: Config,
    peak: float = 19.05,
    *,
    criterion: Callable[[dict[str, Any]], float] = objective,
    guard: bool = False,
) -> tuple[Config, dict[str, Any]]:
    np = import_module("numpy")
    x = features(data.design, data.frames)
    t = np.arange(20, dtype=np.int16)[:, None]
    budget = floor((peak - 1) * data.reps / 2)
    alive = 2 * t + 1 < run.launches
    cells = len(data.cells)

    def evaluate(c: Config) -> tuple[Config, dict[str, Any]]:
        # For every next round on the unretired path, find the least
        # threshold admitting all prefix looks through that launch. Its
        # within-cell order statistic enforces an exact empirical budget.
        cuts = priority(run, x, c)
        necessary = np.maximum.accumulate(cuts, axis=0)
        order = (
            np.where(alive, necessary, 10000)
            .reshape(20, cells, data.reps)
            .transpose(1, 0, 2)
            .reshape(cells, -1)
        )
        order.partition(budget, axis=1)
        limit = int(order[:, budget].min()) - 1
        stop = np.minimum(run.launches, np.where(cuts > limit, 2 * t + 1, 41).min(0))
        row = report(data, run, stop)
        if row["peak"] > peak + 1e-8:
            raise ArithmeticError("budget frontier mismatch")
        return replace(c, threshold=limit), row

    choices = {
        "decay": (0, 3, 6, 9, 12),
        "start": (3, 4, 5, 6, 7),
        "instability": (0, 1, 2, 3, 4, 6) if base.selective or base.hedge else (0, 2, 4, 6, 8, 12),
        "separation": (-3, -1, 0, 2, 4, 6),
        "risk": (-7, -4, -2, 0, 3, 6),
        "persistence": (-12, -6, -3, 0, 4, 8),
        "bias": (-40, -20, -10, 0, 10, 20, 40),
    }
    if any(j.stage == "stress" for j in data.cells):
        choices = {
            "interior": (0, 5, 10, 20, 30, 50, 80, 120),
            "knot": (3, 4, 5, 6, 7, 8, 9),
            **choices,
            "separation": (-2, 0, 2, 4, 6, 9, 12),
        }
    if guard:
        choices = {
            "guard": (-5, -2, 0, 1, 2, 4, 6, 8, 12),
            "stability": (-12, -8, -4, 0, 2, 4, 6, 10, 14),
            **choices,
            "risk": (-18, -12, -7, -4, -2, 0, 3, 6, 10, 15),
        }
    cfg, stats = evaluate(base)
    for _ in range(2):
        for name, opts in choices.items():
            for v in opts:
                if getattr(cfg, name) == v:
                    continue
                case, row = evaluate(replace(cfg, **{name: v}))
                if criterion(row) > criterion(stats):
                    cfg, stats = case, row
    return cfg, stats


def alternatives(n: int, m: int) -> list[Config]:
    c = Config(
        dynamic=True,
        decay=6,
        instability=8,
        separation=2,
        odds=8,
        first_p=12,
        first_b=18,
        ceiling=19,
        signal=50,
    )
    return [
        c,
        replace(c, signal=0, ceiling=22),
        replace(c, odds=2, atom=35, ceiling=21),
        replace(c, odds=4, atom=65, ceiling=18, signal=20),
        replace(c, odds=4, prior=6, block_scale=120, ceiling=20),
        replace(c, prior=5, pass_scale=90, block_scale=110, ceiling=20, signal=100),
        replace(c, odds=4, pass_scale=90, block_scale=85, first_b=14, ceiling=18),
        replace(c, odds=32, pass_scale=95, block_scale=125, first_b=20, ceiling=20),
        replace(c, odds=32, first_b=22, first_p=19, ceiling=22, signal=0),
        replace(c, odds=8, first_b=14, first_p=8, ceiling=20),
        replace(c, odds=12, pass_scale=110, block_scale=135, first_b=22, ceiling=20, prior=4),
        replace(
            c, odds=8, pass_scale=120, block_scale=120, first_p=16, first_b=22, ceiling=23, prior=4
        ),
    ]


def selective(n: int, m: int) -> list[Config]:
    # Reduce disagreement forecasts until confirmed by repeated changes.
    # Near zero-signal regimes a modest variance correction on flickering
    # baseline tasks offsets the adverse skew of their log returns.
    c = Config(
        dynamic=True,
        decay=6,
        instability=2,
        separation=2,
        odds=3,
        atom=65,
        first_p=15,
        first_b=18,
        ceiling=19,
        signal=50,
        selective=50,
    )
    return [
        c,
        replace(c, hedge=6),
        replace(c, hedge=12),
        replace(c, hedge=6, selective=0, odds=8),
        replace(c, hedge=8, atom=20, odds=2, selective=80),
        replace(c, hedge=6, atom=95, odds=2, selective=30),
        replace(
            c,
            hedge=6,
            odds=6,
            signal=100,
            first_p=12,
            first_b=16,
            ceiling=20,
            prior=5,
            pass_scale=90,
            block_scale=110,
        ),
        replace(c, hedge=6, signal=0, first_p=18, first_b=21, ceiling=22, selective=25),
        replace(c, hedge=8, signal=0, first_p=17, first_b=16, ceiling=20, prior=4, pass_scale=85),
        replace(c, hedge=6, signal=15, first_p=14, first_b=13, ceiling=18, prior=4, block_scale=85),
        replace(
            c,
            hedge=4,
            signal=25,
            first_p=13,
            first_b=17,
            ceiling=18,
            prior=6,
            pass_scale=90,
            block_scale=90,
            odds=12,
        ),
        replace(
            c,
            hedge=6,
            signal=25,
            first_p=12,
            first_b=14,
            ceiling=17,
            prior=4,
            pass_scale=90,
            block_scale=85,
            odds=2,
        ),
        replace(
            c,
            hedge=6,
            signal=65,
            first_p=12,
            first_b=17,
            ceiling=21,
            prior=2,
            pass_scale=100,
            block_scale=120,
            odds=2,
            atom=50,
        ),
        replace(
            c,
            hedge=4,
            signal=80,
            first_p=14,
            first_b=13,
            ceiling=20,
            prior=4,
            pass_scale=105,
            block_scale=90,
            odds=5,
            atom=40,
        ),
    ]


def angled(n: int, m: int) -> list[Config]:
    c = selective(n, m)[8] if n * m == 200 else selective(n, m)[3]
    c = replace(c, instability=1, risk=0, decay=6, separation=4)
    q = replace(c, uncertain=True, warm=14)
    out = [c, q, replace(q, warm=0), replace(q, warm=18), replace(q, warm=10)]
    for pct, scale in ((30, 100), (60, 100), (60, 115), (90, 90)):
        out.append(replace(q, taper=pct, pass_scale=scale, block_scale=scale + 10))
    out.extend(
        (
            replace(q, atom=85, odds=4, selective=0, hedge=6, signal=45),
            replace(q, atom=25, odds=16, selective=0, hedge=8, signal=0, ceiling=21),
            replace(
                q,
                atom=65,
                odds=2,
                selective=30,
                signal=60,
                first_p=13,
                first_b=16,
                hedge=6,
                ceiling=18,
                prior=4,
                pass_scale=85,
                block_scale=90,
            ),
            replace(
                q,
                atom=50,
                odds=5,
                selective=35,
                signal=10,
                hedge=12,
                ceiling=20,
                prior=3,
                pass_scale=95,
                block_scale=100,
                boost=0,
                taper=40,
            ),
            replace(
                q,
                atom=75,
                odds=6,
                selective=10,
                signal=25,
                hedge=6,
                ceiling=20,
                prior=3,
                pass_scale=105,
                block_scale=115,
                boost=0,
                taper=70,
            ),
        )
    )
    return out


def fit(arg: tuple[int, int, int, str]) -> list[dict[str, Any]]:
    n, m, reps, domain = arg
    data = sample(n, m, reps, domain)
    result = []
    cases = (
        angled(n, m)
        if domain.endswith("v3")
        else selective(n, m)
        if domain.endswith("v2")
        else alternatives(n, m)
    )
    for i, c in enumerate(cases):
        p = candidate(n, m, c)
        run = walk(data.design, data.frames, p)
        cfg, row = frontier(data, run, c)
        result.append(dict(n=n, m=m, config=asdict(cfg), metrics=row))
        print(
            (n, m),
            i,
            *(round(row[k], 4) for k in ("primary", "unchanged", "challenge", "objective")),
            flush=True,
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reps", type=int, default=240)
    parser.add_argument("--domain", default="night-shrink-frontier-v1")
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("new output needed")
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(fit, [(n, m, args.reps, args.domain) for n, m in SETS]))
    args.out.write_bytes(
        dump(dict(domain=args.domain, reps=args.reps, results=rows, eligible_for_ci=False))
    )


if __name__ == "__main__":
    main()
