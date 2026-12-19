"""Control stopping prices on additional near-margin perturbations.

Development only. The empirical tasks are paired under independent or shared
round sampling. A separate 50/50 mixture is included on the screen. Balanced
swaps preserve the rate before candidate thinning. No policy sees a panel
identity, distortion model, target, or future observations at scoring time.
"""

from __future__ import annotations

import argparse
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench import night_stop_robust as robust
from bench.centered_confirmation import boundary
from bench.centered_worlds import panel_array, seed
from bench.night_stop_adjust import Tune, solve
from bench.night_stop_fit import PROFILES, decode
from bench.night_stop_model import HORIZON, LOOKS, Node, Profile, Tree, create
from bench.night_stop_paths import Path as Outcomes
from bench.night_stop_paths import full
from bench.night_stop_train import Batch, sample, stats, summary
from bench.night_stop_value import ValueSpec, strata
from bench.sparse_arrays import Design
from bench.tuned.archive import write
from bench.v21_compare import Job, jobs, sources

CONFIGS = {
    "base": ValueSpec(),
    **{
        key: ValueSpec(shift=kind)
        for key, kind in (
            ("direction", "support_direction"),
            ("support", "support_growth"),
            ("arms", "variance_growth"),
        )
    },
    "coarse": ValueSpec(shift="support_direction", thresholds=(3,), rates=(30, 60, 90)),
    "narrow": ValueSpec(shift="support_direction", thresholds=(2, 10), rates=(20, 40, 60, 80)),
    "rare": ValueSpec(shift="rare_losses", thresholds=(2, 9)),
    "fine": ValueSpec(shift="support_growth", thresholds=(2, 5, 8, 12, 16)),
    "pulse": ValueSpec(shift="rare_losses", thresholds=(2, 5, 8, 12)),
    "tiers": ValueSpec(shift="variance_growth", thresholds=(2, 5, 8, 12, 16)),
    "wide": ValueSpec(shift="support_growth", thresholds=(2, 10), rates=(20, 40, 60, 80)),
    "sparse": ValueSpec(shift="rare_losses", thresholds=(1, 6), rates=(20, 40, 60, 80)),
}
WEIGHTED = {
    f"{market}-{name}": (market, spec)
    for name, spec in CONFIGS.items()
    for market in ("focus", "light", "priority")
}


def altered(
    d: Design, data: Any, layout: str, swap: int, q: int, rng: Any, reps: int
) -> tuple[Any, Any]:
    np = import_module("numpy")
    flat = data.reshape(-1, d.tasks)
    width = 1 if layout == "whole" else d.tasks
    idx = rng.integers(len(flat), size=(reps, HORIZON, width), dtype=np.int32)
    if layout == "half":
        coin = rng.integers(2, size=(reps, HORIZON, 1), dtype=np.int8)
        idx = np.where(coin, idx[:, :, :1], idx)
    elif layout not in ("whole", "individual"):
        raise ValueError("unknown empirical design")
    j = np.arange(d.tasks)
    a, b = flat[idx, j], flat[idx ^ 1, j]
    if swap:
        k = 2 * d.tasks * d.points // 100
        pos = np.flatnonzero(flat.all(0))[:k]
        neg = np.flatnonzero(~flat.any(0))[:k]
        if min(len(pos), len(neg)) != k:
            raise ValueError("insufficient stable tasks")
        b[:, :, pos] = False
        b[:, :, neg] = True
    # Loss q*m/4 in expectation. All cuts are computed before sampling.
    threshold = q * d.points * flat.size
    den = 400 * int(flat.sum())
    if not 0 <= threshold <= den:
        raise ValueError("bad thinning law")
    b &= rng.integers(den, size=b.shape, dtype=np.int32) >= threshold
    return a, b


def empirical(
    n: int, m: int, profile: Profile, domain: str, reps: int, layouts: tuple[str, ...]
) -> Batch:
    np = import_module("numpy")
    work: list[Job] = []
    paths = []
    for job in jobs(1, 1):
        d = job.d
        if (d.tasks, d.points) != (n, m) or job.shape != "identical":
            continue
        data = panel_array(sources()[d.cell].subset(n))
        for mode, swap, q in product(layouts, (0, 1), range(2, 6)):
            shape = f"{mode}:{swap}:{q}"
            rng = np.random.default_rng(seed(d, shape, "night-stop-" + domain))
            a, b = altered(d, data, mode, swap, q, rng, reps)
            paths.append(full(d, a, b, profile))
            # These are cost-only constraints, including near-margin cases.
            work.append(Job("stress", d, shape, None, reps))
    d = Design("persistent", n, m)
    rng = np.random.default_rng(seed(d, "heterogeneous", "night-stop-" + domain))
    a, b = boundary(d, rng, reps)
    paths.append(full(d, a, b, profile))
    work.append(Job("stress", d, "heterogeneous", None, reps))
    path = Outcomes(*(np.concatenate([x[j] for x in paths], axis=-1) for j in range(4)))
    group = np.repeat(np.arange(len(work)), reps)
    return Batch(
        path,
        work,
        np.full(len(group), 2),
        group,
        np.arange(len(work)) * reps,
        np.full(len(work), reps),
    )


def diagnostics(b: Batch, trees: tuple[Tree, ...]) -> dict[str, Any]:
    np = import_module("numpy")
    power, cost = stats(b, trees)
    top = np.argsort(-cost)[:6]
    return dict(
        peak=float(cost.max()),
        over=int((cost > 19.45).sum()),
        worst=[(b.cells[i].d.cell, b.cells[i].shape, float(cost[i])) for i in top],
        average=float(cost.mean()),
        power=float(power[b.truth[b.starts] != 2].mean()) if (b.truth != 2).any() else None,
        heterogeneous=float(cost[-1]) if b.cells[-1].shape == "heterogeneous" else None,
    )


def optimize(
    n: int,
    m: int,
    profile: Profile,
    domain: str,
    reps: int,
    synthetic: int,
    additional: int,
    screen: int,
    extra: int,
    variants: tuple[str, ...],
    tune: Tune,
) -> dict[str, Any]:
    fit = sample(n, m, profile, domain + "-fit", reps, synthetic)
    more = robust.sample(n, m, profile, domain + "-extra", additional)
    risk = empirical(n, m, profile, domain + "-stress", additional, ("whole", "individual"))
    combined = robust.combine(robust.combine(fit, more), risk)
    review = sample(n, m, profile, domain + "-screen", screen, screen // 2)
    mid = robust.sample(n, m, profile, domain + "-mid", extra)
    adverse = empirical(n, m, profile, domain + "-new", extra, ("whole", "individual", "half"))
    print("sampled", n, m, len(combined.group), flush=True)
    result: dict[str, Any] = {}
    always = tuple((Node(0, 0, -1, -1),) for _ in LOOKS)
    for name in variants:
        market, spec = WEIGHTED[name] if name in WEIGHTED else ("base", CONFIGS[name])
        trees, iterations = solve(combined, spec, tune, market=market)
        _, width = strata(m, spec)
        c = create(n, m, profile, trees)
        entry = dict(
            digest=c.digest,
            profile=profile._asdict(),
            strata=spec._asdict(),
            limits=[[q.threshold for q in row[-width:]] for row in trees],
        )
        if decode(n, m, entry) != (profile, trees):
            raise ValueError("controller did not round-trip")
        s = summary(review, trees)
        result[name] = dict(
            controller=entry,
            adjustments=iterations,
            fit=summary(fit, trees),
            screen=s,
            intermediate=diagnostics(mid, trees),
            stress=diagnostics(adverse, trees),
        )
        r = result[name]
        if market != "base":
            r["market"] = market
            r["unpruned"] = summary(review, always)
        print(
            n,
            m,
            name,
            iterations,
            [round(v["accuracy"], 4) for v in s["groups"].values()],
            round(s["transfer_unchanged"], 4),
            s["hardest"][:2],
            r["intermediate"]["worst"][0],
            r["stress"]["worst"][:2],
            flush=True,
        )
    return dict(
        n=n,
        m=m,
        domain=domain,
        variants=result,
        eligible_for_ci=False,
        fit_reps=reps,
        synthetic_reps=synthetic,
        stress_reps=additional,
        screen_reps=screen,
        extra_reps=extra,
        tune=tune._asdict(),
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--n", type=int, required=True)
    cli.add_argument("--m", type=int, required=True)
    cli.add_argument("--domain", default="extended-01")
    cli.add_argument("--reps", type=int, default=1400)
    cli.add_argument("--synthetic", type=int, default=350)
    cli.add_argument("--additional", type=int, default=300)
    cli.add_argument("--screen", type=int, default=1100)
    cli.add_argument("--extra", type=int, default=350)
    cli.add_argument("--budget", type=float, default=18.86)
    cli.add_argument("--stress-budget", type=float, default=17.8)
    cli.add_argument("--steps", type=int, default=21)
    cli.add_argument(
        "--variants",
        nargs="+",
        choices=sorted(CONFIGS | WEIGHTED),
        default=("base", "arms", "direction", "support"),
    )
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    p = PROFILES[args.n, args.m]
    tune = Tune(
        price=0.018 if (args.n, args.m) == (100, 2) else 0.010,
        budget=args.budget,
        stress_budget=args.stress_budget,
        steps=args.steps,
    )
    output = optimize(
        args.n,
        args.m,
        p,
        args.domain,
        args.reps,
        args.synthetic,
        args.additional,
        args.screen,
        args.extra,
        tuple(args.variants),
        tune,
    )
    write(args.out, output)


if __name__ == "__main__":
    main()
