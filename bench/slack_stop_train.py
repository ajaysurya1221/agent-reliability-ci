"""Calibration and validation on development-only draws.

Usage for a local fit is described in slack_stop.md. These commands never
contact a provider or read any scored stream.
"""

from __future__ import annotations

from dataclasses import asdict
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.edge_stop_paths import decisions
from bench.night_stop_train import Batch
from bench.slack_stop_draw import Sizes, combine, design, plan, stream
from bench.slack_stop_fit import Tuning, adjust, start
from bench.slack_stop_model import Config
from bench.slack_stop_paths import full
from bench.slack_stop_state import Policy, build
from bench.tuned.archive import dump

TRAIN = Sizes("calibration/2", 2500, 650, 1150)
CHECK = Sizes("development/2", 2600, 800, 1300)
RUN = Path("runs/slack_stop")


def fit_path(n: int, m: int) -> Path:
    return RUN / ("tier-refine.json" if (n, m) == (100, 2) else f"candidate-{n}-{m}.json")


def sizes(n: int, m: int) -> tuple[Sizes, Sizes]:
    if (n, m) == (100, 2):
        return Sizes("tier-train/1", 1950, 260, 520), Sizes("tier-check/1", 2400, 240, 460)
    return TRAIN, CHECK


def sample(n: int, m: int, c: Config, s: Sizes) -> Batch:
    rows = plan(n, m, s)
    example = design(rows[0])
    return combine(rows, [full(example, a, b, c) for a, b in stream(rows, s)])


def fit(n: int, m: int, c: Config, b: Batch, q: Tuning) -> Policy:
    cuts, margins = start(b, q)
    effects = adjust(b, margins, q)
    return build(n, m, c, tuple(tuple(row) for row in cuts.tolist()), tuple(effects.tolist()))


def profile(policy: Policy) -> dict[str, Any]:
    return dict(
        rule=asdict(policy.config), cuts=policy.cuts, effects=policy.effects, digest=policy.digest
    )


def unpack(n: int, m: int, data: dict[str, Any]) -> Policy:
    p = build(
        n, m, Config(**data["rule"]), tuple(tuple(x) for x in data["cuts"]), tuple(data["effects"])
    )
    if p.digest != data["digest"]:
        raise ValueError("digest mismatch")
    return p


def results(b: Batch, p: Policy) -> dict[str, Any]:
    np = import_module("numpy")
    r = decisions(b.path, np.asarray(p.cuts, np.int16), np.asarray(p.effects, np.int16))
    score = np.add.reduceat(r.verdict == b.truth, b.starts) / b.sizes
    cost = np.add.reduceat(r.launches, b.starts) / b.sizes
    summary = {}
    for stage in ("primary", "transfer", "challenge", "synthetic", "stress"):
        keep = np.array([j.stage == stage and bool(j.target) for j in b.cells])
        if keep.any():
            summary[stage] = dict(
                power=float(score[keep].mean()),
                cost=float(cost[keep].mean()),
                count=int(keep.sum()),
            )
    for label in ("unchanged", "swap", "plain", "half_m", "near_below", "near_above"):
        ids = []
        for k, j in enumerate(b.cells):
            if label == "unchanged":
                ok = j.stage == "transfer" and j.shape == "identical"
            else:
                test = j.shape.startswith("swap_")
                select = (
                    test
                    if label == "swap"
                    else not test
                    if label == "plain"
                    else j.shape.removeprefix("swap_") == label
                )
                ok = j.stage == "stress" and bool(j.target) and select
            if ok:
                ids.append(k)
        if ids:
            summary[label] = dict(
                power=float(score[ids].mean()), cost=float(cost[ids].mean()), count=len(ids)
            )
    top = np.argsort(-cost)[:12]
    return dict(
        summary=summary,
        peak=float(cost.max()),
        over=int((cost > 20).sum()),
        largest=[
            dict(
                index=int(i), shape=b.cells[i].shape, source=b.cells[i].d.cell, cost=float(cost[i])
            )
            for i in top
        ],
        repaired=int(b.path.edge.sum()),
        scores=score.tolist(),
        costs=cost.tolist(),
    )


def brief(x: dict[str, Any]) -> str:
    groups = " ".join(f"{k}={v['power'] * 100:.2f}" for k, v in x["summary"].items())
    return f"{groups} peak={x['peak']:.2f} over={x['over']}"


def tuning(n: int, m: int) -> Tuning:
    if (n, m) == (100, 2):
        return Tuning(
            historical=18.62,
            stress=18.0,
            synthetic=17.60,
            history_weight=1.75,
            iterations=36,
            tau=2.60,
            penalty=0.215,
            fee=0.000023,
            laps=68,
        )
    return Tuning(
        historical=18.5,
        stress=18.15,
        synthetic=17.75,
        history_weight=1.5,
        iterations=34,
        tau=3.15,
        penalty=0.145,
        fee=0.000028,
        laps=60,
    )


def screen(n: int, m: int) -> Config:
    import json

    if (n, m) == (100, 2):
        # Refined with a second sizing survey that emphasized the weakest
        # unchanged and intermittent cases. These are input hyperparameters.
        return Config(
            opening=16,
            opening_block=17,
            early=21,
            early_swap=15,
            strength=560,
            block=56,
            swap=-92,
            ramp=7,
            shift=-1,
            shrink=5,
            prior=57,
            kelly=9,
            cap=48,
            plateau=33,
            forecast=4,
            early_block=1,
            stable=60,
            extra=35,
        )
    ranking = json.loads((RUN / f"screen-{n}-{m}.json").read_bytes())
    return Config(**ranking[0]["rule"])


def develop(n: int, m: int) -> None:
    import time

    t0 = time.monotonic()
    c = screen(n, m)
    q = tuning(n, m)
    print(n, m, "fit", flush=True)
    training, check = sizes(n, m)
    b = sample(n, m, c, training)
    print(n, m, "path", round(time.monotonic() - t0), flush=True)
    p = fit(n, m, c, b, q)
    train = results(b, p)
    del b
    print(n, m, "training", round(time.monotonic() - t0), brief(train), flush=True)
    data = dict(policy=profile(p), settings=q._asdict(), train=train)
    RUN.mkdir(parents=True, exist_ok=True)
    out = fit_path(n, m)
    out.write_bytes(dump(data))
    b = sample(n, m, c, check)
    val = results(b, p)
    data["validation"] = val
    out.write_bytes(dump(data))
    print(n, m, "validation", round(time.monotonic() - t0), brief(val), flush=True)


if __name__ == "__main__":
    import sys

    for arg in sys.argv[1:]:
        tasks, points = map(int, arg.split(":"))
        develop(tasks, points)
