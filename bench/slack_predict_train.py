"""Offline fitting on common development draws, never on scored streams."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench import edge_predict, next_best, night_stress, slack_predict
from bench.edge_predict_fit import smooth
from bench.edge_predict_paths import extras
from bench.edge_predict_refine import linear, refine
from bench.next_predict import table as reference
from bench.next_predict_train_paths import paired, suite
from bench.night_k10 import score
from bench.night_stake import HORIZON, LOOKS
from bench.night_stake_train import Bank, Trace
from bench.tuned.archive import dump, read
from bench.tuned.competitor import Gate

from .slack_predict import CLASSES, Controller, Table
from .slack_predict_paths import groups, inputs, prepare, roll

DESIGNS = tuple(product((100, 200), (2, 3)))
DOMAIN = "next-predict-dev-slack-predict-"
HIST = ("primary", "challenge", "transfer")
Row = dict[str, Any]
PILOT = {
    (100, 2): Controller(14, 20, 14, 131, early=1, block=9, strong=4),
    (100, 3): Controller(12, 20, 12, 130, early=1, block=8, strong=3),
    (200, 2): Controller(9, 14, 9, 130, early=1, block=8, strong=4),
    (200, 3): Controller(8, 14, 8, 127, early=1, block=8, strong=5),
}


CONFIG = {
    (100, 2): Controller(
        14, 20, 14, 140, early=2, sticky=-10, strong=4, block=10, cap=48, ceiling=34
    ),
    (100, 3): Controller(
        12, 16, 14, 140, early=2, sticky=-10, strong=3, block=25, prior=75, cap=54, ceiling=34
    ),
    (200, 2): Controller(9, 16, 10, 130, early=4, block=10, cap=42),
    (200, 3): Controller(6, 16, 12, 127, early=3, block=25, strong=5, cap=36, intermittent=-20),
}


def plan(n: int, m: int, hist: int, synth: int, stress: int) -> list[Row]:
    jobs = suite(n, m, hist, synth, stress)
    for q in jobs:
        if q["stage"] == "stress":
            level = night_stress.QUARTERS[q["shape"]]
            q["target"] = 1 if level < 4 else -1 if level > 4 else None
    return jobs


def learn() -> Table:
    """Fit grouped first and second moments, shrunk toward the previous prior."""
    np = import_module("numpy")
    tallies = [np.zeros((CLASSES, 3 * t + 2, 3), np.int64) for t in range(HORIZON)]
    for n, m in DESIGNS:
        for r in plan(n, m, 350, 0, 120):
            j, a, b = paired(r, DOMAIN + "moments-01")
            data, frames = prepare(j.d, a, b)
            for t, (q, f) in enumerate(zip(data, frames, strict=True)):
                kind = groups(n, m, t, q)
                width = 3 * t + 2
                k = width * kind[f.row] + f.col
                for i in range(3):
                    count = np.bincount(k, weights=f.counts[:, i], minlength=CLASSES * width)
                    tallies[t][:, :, i] += count.reshape(CLASSES, width).astype(np.int64)
        print("learned", n, m, flush=True)
    result = []
    for t, counts in enumerate(tallies):
        block = []
        for kind, rows in enumerate(counts):
            layer = []
            old = reference()[t][min(kind, 3)]
            for (loss, tie, gain), (mu, v) in zip(rows, old, strict=True):
                prior = 500
                volume = int(loss + tie + gain) + prior
                x = round((256 * int(gain - loss) + prior * mu) / volume)
                y = round(
                    (256 * int(gain + loss) + prior * (v + mu * mu / 256)) / volume - x * x / 256
                )
                layer.append((x, max(0, min(y, 256))))
            block.append(tuple(layer))
        result.append(tuple(block))
    return tuple(result)


def sample(
    n: int,
    m: int,
    c: Controller,
    p: Table,
    label: str,
    sizes: tuple[int, int, int],
    cuts: Any = None,
) -> tuple[Trace, Any, Any, Any]:
    np = import_module("numpy")
    plan0 = plan(n, m, *sizes)
    reps = sum(r["reps"] for r in plan0)
    gate = Gate()
    # During adjustment the linear scores are fixed. Retain only the feature
    # rows read by edge_predict_refine.bins and edge_predict.bucket.
    keep = (3, 6, 11, 12, 30, 33, 34)
    x = np.empty((len(LOOKS), 62 if cuts is None else len(keep), reps), np.int16)
    linear_scores = None if cuts is None else np.empty((len(LOOKS), reps), np.int32)
    times = np.empty(reps, np.int32)
    correct = np.empty(reps, bool)
    start = 0
    jobs = []
    k10 = []
    previous = []
    for r in plan0:
        j, a, b = paired(r, DOMAIN + label)
        jobs.append(j)
        full = j.stage in HIST or (j.stage == "stress" and j.target is not None)
        k10.append((score(j.d, a, b, gate).verdict == j.target).mean() if full else 0.0)
        if j.stage in HIST:
            prior = edge_predict if (n, m) == (100, 2) else next_best
            previous.append((prior.score(j.d, a, b, checks=0)[0].verdict == j.target).mean())
        else:
            previous.append(0.0)
        data, frames = prepare(j.d, a, b)
        v, t, dist, _ = roll(n, m, data, frames, c, p)
        stop = start + j.reps
        times[start:stop] = t
        correct[start:stop] = v == (j.target or 2)
        block = inputs(n, m, data, dist, extras(a, b))
        if abs(block).max() >= 32768:
            raise ValueError("overflow in continuation data")
        if cuts is None:
            x[:, :, start:stop] = block
        else:
            if linear_scores is None:
                raise ValueError("missing linear retirement scores")
            x[:, :, start:stop] = block[:, keep]
            linear_scores[:, start:stop] = np.einsum("ijk,ij->ik", block, cuts)
        start = stop
    counts = np.array([j.reps for j in jobs])
    bank = Bank(
        (n, m),
        jobs,
        counts,
        np.repeat(np.arange(len(jobs)), counts),
        np.repeat([j.target or 2 for j in jobs], counts),
        None,
    )
    features = x if cuts is None else [dict(zip(keep, row, strict=True)) for row in x]
    return (
        Trace(bank, features, times, correct),
        np.asarray(k10),
        np.asarray(previous),
        linear_scores,
    )


def report(tr: Trace, k: Any, dots: Any, previous: Any) -> Row:
    np = import_module("numpy")
    b = tr.bank
    horizon = np.where(dots < 0, np.array(LOOKS)[:, None], HORIZON).min(0)
    stop = np.minimum(horizon, tr.times)
    costs = 1 + 2 * np.bincount(b.origin, stop) / b.sizes
    wins = np.bincount(b.origin, tr.correct & (tr.times == stop)) / b.sizes
    worst = b.cases[int(costs.argmax())]
    info: Row = dict(
        max_cost=float(costs.max()), worst=worst.shape + "/" + worst.d.cell, cases=len(b.cases)
    )
    raw = np.bincount(b.origin, tr.correct) / b.sizes
    for title, mask in [
        ("historical", [j.stage in HIST for j in b.cases]),
        ("unchanged", [j.shape == "identical" for j in b.cases]),
        ("swaps50", [j.shape == "swap50" for j in b.cases]),
        ("stress", [j.stage == "stress" and j.target is not None for j in b.cases]),
        *[
            (shape, [j.stage == "stress" and j.shape.endswith("/" + shape) for j in b.cases])
            for shape in night_stress.QUARTERS
        ],
    ]:
        info[title] = [round(float(v[mask].mean()), 5) for v in (wins, k, costs, raw, previous)]
    return info


def save(file: Path, r: Row) -> None:
    with file.open("xb") as f:
        f.write(dump(r) + b"\n")


def audit(root: Path, n: int, m: int) -> None:
    """Separate development stream for sample costs and paired decision totals."""
    np = import_module("numpy")
    domain = DOMAIN + "audit-01"
    gate = Gate()
    rows: list[Row] = []
    for spec in plan(n, m, 3200, 1600, 2200):
        j, a, b = paired(spec, domain)
        value, exact = slack_predict.score(j.d, a, b, checks=1)
        if not exact or not np.isin(value.launches, np.arange(3, 42, 2)).all():
            raise ArithmeticError("invalid development campaign")
        row: Row = dict(
            stage=j.stage,
            shape=j.shape,
            source=j.d.cell,
            target=j.target,
            reps=j.reps,
            cost=float(value.launches.mean()),
            checks=exact,
        )
        if j.target is not None and (j.stage in HIST or j.stage == "stress"):
            control = score(j.d, a, b, gate)
            row.update(
                correct=int((value.verdict == j.target).sum()),
                k10=int((control.verdict == j.target).sum()),
            )
        rows.append(row)
    maximum = max(r["cost"] for r in rows)
    record = dict(
        eligible_for_ci=False,
        development=True,
        domain=domain,
        policy=slack_predict.policy(n, m).digest,
        max_cost=maximum,
        cells=rows,
    )
    save(root / f"audit-{n}-{m}.json", record)
    print("peak development mean", maximum, flush=True)


def run(root: Path, n: int, m: int, mode: str, p: Table) -> None:
    np = import_module("numpy")
    c = PILOT[n, m] if mode == "pilot" else CONFIG[n, m]
    sizes = {"pilot": (720, 300, 420), "fit": (1580, 400, 580), "adjust": (2650, 1300, 1800)}
    w = None
    if mode == "adjust":
        fit = read(root / f"fit-{n}-{m}.json")
        if fit["controller"] != asdict(c):
            raise ValueError("stale fitted controller")
        w = np.asarray(fit["cuts"], np.int32)
    tr, k, previous, dots = sample(n, m, c, p, mode + "-01", sizes[mode], w)
    print("loaded", n, m, mode, flush=True)
    historical = np.asarray([j.stage in HIST for j in tr.bank.cases])
    goal = np.where(historical, np.minimum(0.9998, np.maximum(k, previous) + 0.006), 0.0)
    if mode == "adjust":
        if w is None or dots is None:
            raise ValueError("missing retirement scores")
        print("unadjusted", report(tr, k, dots, previous), flush=True)
        offsets, dots = refine(tr, goal, dots, 4, limit=19.23, target=0.0, cycles=5)
        offsets = offsets[:, :16]
    else:
        pilot = mode == "pilot"
        targets = (
            np.where(historical, k, 0.0)
            if pilot
            else np.maximum(0.0, np.maximum(goal - 0.035, (goal - 0.18) / 0.82))
        )
        w = smooth(
            tr,
            limit=18.8 if pilot else 19.12,
            k10=targets,
            strength=0.4 if pilot else 1.7,
            steps=22 if pilot else 25,
            initial=None,
        )
        offsets = np.zeros((len(LOOKS), 16), np.int32)
        dots = linear(tr, w)
    result = report(tr, k, dots, previous)
    print(result, flush=True)
    save(
        root / f"{mode}-{n}-{m}.json",
        dict(controller=asdict(c), cuts=w.tolist(), offsets=offsets.tolist(), train=result),
    )


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument(
        "--mode", choices=("learn", "pilot", "fit", "adjust", "bundle", "audit"), required=True
    )
    cli.add_argument("--design", nargs=2, type=int)
    args = cli.parse_args()
    root: Path = args.out
    if args.mode == "learn":
        root.mkdir(parents=True, exist_ok=False)
        save(root / "prior.json", dict(prior=learn()))
        return
    p = read(root / "prior.json")["prior"]
    if args.mode == "bundle":
        profiles = {}
        for n, m in DESIGNS:
            item = read(root / f"adjust-{n}-{m}.json")
            profiles[f"{n}:{m}"] = {k: item[k] for k in ("controller", "cuts", "offsets")}
        save(
            root / "slack_predict_lock.json",
            dict(eligible_for_ci=False, prior=p, profiles=profiles),
        )
        return
    if args.design is None or tuple(args.design) not in DESIGNS:
        cli.error("select one supported design")
    n, m = args.design
    if args.mode == "audit":
        expected = Path(slack_predict.__file__).with_name("slack_predict_lock.json")
        if read(root / "slack_predict_lock.json") != read(expected):
            raise ValueError("generated development lock differs from checked-in rule")
        audit(root, n, m)
        return
    run(root, n, m, args.mode, p)


if __name__ == "__main__":
    main()
