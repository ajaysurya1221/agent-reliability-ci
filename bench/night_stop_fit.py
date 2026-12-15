"""Rebuild first-stage continuation controllers from the development panels.

The command line encodes the design and budget. Model selection, stake
screens, intermediate coupling checks and reruns on pre-existing panels all
count as development, regardless of the seed domain used.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from bench import night_stop_robust as robust
from bench.night_stop_adjust import Tune, solve
from bench.night_stop_model import LOOKS, Profile, Tree, create
from bench.night_stop_train import Batch, sample, stats, summary
from bench.night_stop_value import ValueSpec, extract, strata
from bench.tuned.archive import write

PROFILES = {
    (100, 2): Profile(numerator=2, denominator=3, start_pass=18, persistent_block=110),
    (100, 3): Profile(amplitude=1, start_pass=12, start_block=16, persistent_pass=110),
    (200, 2): Profile(
        amplitude=1,
        interpolate=2,
        passing=90,
        blocking=90,
        start_pass=10,
        start_block=12,
        persistent_block=80,
    ),
    (200, 3): Profile(),
}


def decode(n: int, m: int, doc: dict[str, Any]) -> tuple[Profile, tuple[Tree, ...]]:
    profile = Profile(**doc["profile"])
    key = doc["strata"]
    base, count = strata(m, ValueSpec(**key))
    cuts = doc["limits"]
    if len(cuts) != len(LOOKS) or any(len(row) != count for row in cuts):
        raise ValueError("invalid controller shape")
    if any(type(k) is not int or not -1 <= k <= 320 for row in cuts for k in row):
        raise ValueError("invalid threshold")
    trees = tuple(extract(base, row) for row in cuts)
    if create(n, m, profile, trees).digest != doc["digest"]:
        raise ValueError("wrong controller fingerprint")
    return profile, trees


def diagnostics(b: Batch, trees: tuple[Tree, ...]) -> dict[str, Any]:
    rate, cost = stats(b, trees)
    return dict(
        max_cost=float(cost.max()),
        mean=float(cost.mean()),
        above=int((cost > 20).sum()),
        curve=[float(rate[j::9].mean()) if j != 4 else None for j in range(9)],
        curve_cost=[float(cost[j::9].mean()) for j in range(9)],
        worst=sorted(
            [(float(c), job.d.name, job.shape) for c, job in zip(cost, b.cells, strict=True)],
            reverse=True,
        )[:6],
    )


def train(
    n: int,
    m: int,
    profile: Profile,
    spec: ValueSpec,
    tuning: Tune,
    domain: str,
    reps: int,
    synthetic: int,
    extra: int,
    screen: int,
    variants: tuple[str, ...],
) -> dict[str, Any]:
    fit = sample(n, m, profile, domain + "-fit", reps, synthetic)
    review = sample(n, m, profile, domain + "-screen", screen, screen // 2)
    new = robust.sample(n, m, profile, domain + "-stress", extra)
    output: dict[str, Any] = {}
    for variant in variants:
        if variant == "all":
            experiment = robust.combine(
                fit, robust.sample(n, m, profile, domain + "-extend", extra)
            )
        else:
            experiment = fit
        used = spec._replace(coupling=0) if variant == "blind" else spec
        trees, iterations = solve(experiment, used, tuning)
        _, width = strata(m, used)
        controller = create(n, m, profile, trees)
        entry = dict(
            digest=controller.digest,
            profile=profile._asdict(),
            strata=dict(
                coupling=used.coupling,
                rates=used.rates,
                stability=used.stability,
                direction=used.direction,
            ),
            limits=[[node.threshold for node in tree[-width:]] for tree in trees],
        )
        if decode(n, m, entry) != (profile, trees):
            raise ValueError("controller did not round-trip")
        output[variant] = dict(
            controller=entry,
            adjustments=iterations,
            fit=summary(fit, trees),
            screen=summary(review, trees),
            stress=diagnostics(new, trees),
        )
        s = output[variant]["screen"]
        print(
            n,
            m,
            variant,
            controller.digest,
            [round(x["accuracy"], 4) for x in s["groups"].values()],
            s["transfer_unchanged"],
            s["worst"],
            output[variant]["stress"]["max_cost"],
            flush=True,
        )
    return dict(
        n=n,
        m=m,
        domain=domain,
        fit_reps=reps,
        synthetic_reps=synthetic,
        stress_reps=extra,
        screen_reps=screen,
        config={
            k: v
            for k, v in spec._asdict().items()
            if k not in ("shift", "thresholds", "split_flexible")
        },
        tune=tuning._asdict(),
        variants=output,
        eligible_for_ci=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", required=True, type=int)
    parser.add_argument("--m", required=True, type=int)
    parser.add_argument("--reps", type=int, default=3000)
    parser.add_argument("--synthetic", type=int, default=800)
    parser.add_argument("--screen", type=int, default=2000)
    parser.add_argument("--extra", type=int, default=400)
    parser.add_argument("--domain", default="adjusted-01")
    parser.add_argument("--budget", type=float, default=19)
    parser.add_argument("--stress-budget", type=float, default=18.3)
    parser.add_argument(
        "--variants", nargs="+", choices=("regular", "all", "blind"), default=("regular", "all")
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    n, m = args.n, args.m
    spec = ValueSpec()
    tuning = Tune(
        price=0.018 if (n, m) == (100, 2) else 0.010,
        budget=args.budget,
        stress_budget=args.stress_budget,
    )
    result = train(
        n,
        m,
        PROFILES[n, m],
        spec,
        tuning,
        args.domain,
        args.reps,
        args.synthetic,
        args.extra,
        args.screen,
        tuple(args.variants),
    )
    write(args.out, result)


if __name__ == "__main__":
    main()
