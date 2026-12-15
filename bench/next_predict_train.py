"""Rebuild next_predict from its development draws in a new directory.

The 31-way forecast exploration informed a human choice recorded as Model().
The fitted continuation and offset selection stages are deterministic given
that choice and the numerical environment. See NEXT_PREDICT.md.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from dataclasses import asdict, replace
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci import bellman, sparse
from arci.hashing import hash_record
from bench import next_predict as candidate
from bench.next_predict_train_fit import fit, smooth
from bench.next_predict_train_paths import Model, Row, build, packed, roll, suite, table
from bench.night_stake import HORIZON, LOOKS, Config, policy
from bench.night_stake_paths import predictors
from bench.night_stake_paths import roll as stock_roll
from bench.night_stake_train import Trace, stats
from bench.tuned.archive import dump

SETS = ((100, 2), (100, 3), (200, 2), (200, 3))
SCREEN = "next-predict-dev-screen-1"
FIT: Row = dict(
    out="train1",
    domain="next-predict-dev-joint-01",
    reps=1600,
    syn=700,
    stress=640,
    cost=18.98,
    steps=28,
    design="",
)
CHOICE: Row = dict(
    input="train1",
    out="screen1",
    domain="next-predict-dev-choice-01",
    reps=2400,
    syn=1050,
    stress=1000,
    design="",
)


def report(tr: Trace, cut: Any) -> dict[str, Any]:
    np = import_module("numpy")
    accuracy, cost = stats(tr, cut)
    bank = tr.bank
    peak = int(cost.argmax())

    def value(stage: str, shape: str | None = None, values: Any = accuracy) -> float:
        return float(
            values[
                [j.stage == stage and (shape is None or shape == j.shape) for j in bank.cases]
            ].mean()
        )

    raw = np.bincount(bank.origin, tr.correct) / bank.sizes
    h = bank.cases[peak]
    return dict(
        primary=value("primary"),
        challenge=value("challenge"),
        unchanged=value("transfer", "identical"),
        transfer=value("transfer"),
        half=value("challenge", "swap50"),
        three=value("challenge", "swap75"),
        half_max=value("challenge", "swap50", raw),
        half_cost=value("challenge", "swap50", cost),
        peak=float(cost[peak]),
        worst=h.d.cell + "/" + h.shape,
        stress_peak=max(
            (float(v) for j, v in zip(bank.cases, cost, strict=True) if j.stage == "stress"),
            default=None,
        ),
        real_peak=max(
            float(v)
            for j, v in zip(bank.cases, cost, strict=True)
            if j.stage in ("primary", "transfer", "challenge")
        ),
    )


def candidates(rule: Config) -> Iterator[tuple[Config, Model | None]]:
    c = Model()
    yield rule, None
    for mode in range(7):
        yield rule, replace(c, mode=mode)
    for hedge in (0, 50, 150, 200):
        yield rule, replace(c, hedge=hedge)
    for threshold in (15, 70, 110):
        yield rule, replace(c, threshold=threshold)
    for odds in (1, 2, 20, 60):
        yield rule, replace(c, odds=odds)
    for first in (0, 20, 55, 75):
        yield rule, replace(c, first=first)
    for radius in (1,):
        yield rule, replace(c, radius=radius)
    for strength in (50, 75, 120):
        yield rule, replace(c, strength=strength)
    for cap in (24, 30, 36, 46):
        yield replace(rule, conserve=cap), replace(c, radius=1)


def screen() -> Row:
    rows = []
    np = import_module("numpy")
    for n, m in SETS[:3]:
        bank, frames = packed(n, m, SCREEN, suite(n, m, 420))
        p = policy(n, m)
        cut = np.asarray(p.cuts, dtype=np.int32)
        group = []
        for rule, c in candidates(p.config):
            if c is None:
                out, t, d, _ = stock_roll(n, m, bank.raw, rule)
            else:
                out, t, d = roll(n, m, bank.raw, frames, rule, c)
            tr = Trace(bank, predictors(n, m, bank.raw, d), t, out == bank.targets)
            scores = report(tr, cut)
            group.append(
                dict(n=n, m=m, rule=asdict(rule), model=asdict(c) if c else None, scores=scores)
            )
        rows.append(group)
    return dict(eligible_for_ci=False, domain=SCREEN, reps=420, groups=rows)


def tune(n: int, m: int) -> Row:
    np = import_module("numpy")
    p = policy(n, m)
    c, rule = Model(), p.config
    rows = suite(n, m, FIT["reps"], FIT["syn"], FIT["stress"], mixed=False)
    tr = build(n, m, c, rule, FIT["domain"], rows)
    cut = np.asarray(p.cuts, np.int32)
    result = {}

    def record(name: str, w: Any) -> None:
        if w.shape[1] < tr.inputs.shape[1]:
            w = np.pad(w, ((0, 0), (0, tr.inputs.shape[1] - w.shape[1])))
        stats = report(tr, w)
        result[name] = dict(cut=w.tolist(), scores=stats)

    record("stock", cut)
    focus = (6.0, 8.0)
    target = FIT["cost"]
    w = fit(tr, limit=target, start=cut, cycles=5, focus=focus)
    record("polished", w)
    record("smooth", smooth(tr, limit=target, initial=cut, focus=focus, steps=FIT["steps"]))
    record("fresh", smooth(tr, limit=target, initial=None, focus=(8.0, 6.0), steps=FIT["steps"]))
    return dict(n=n, m=m, model=asdict(c), rule=asdict(rule), cells=len(rows), profiles=result)


def measure(x: dict[str, Any], key: str) -> float:
    primary, unchanged, half = {
        "100:2": (0.78, 0.86, 0.73),
        "100:3": (0.97, 0.995, 0.925),
        "200:2": (0.97, 0.99, 0.936),
        "200:3": (0.996, 0.999, 0.995),
    }[key]
    return (
        2.0 * x["primary"]
        + 1.5 * x["unchanged"]
        + 1.3 * x["half"]
        + 0.65 * x["transfer"]
        + 0.5 * x["challenge"]
        + 0.35 * x["three"]
        - 3 * max(0, primary - x["primary"])
        - 6 * max(0, unchanged - x["unchanged"])
        - 3 * max(0, half - x["half"])
        - 1.2 * max(0, x["peak"] - 19.20)
    )


def select(n: int, m: int, training: bytes) -> Row:
    np = import_module("numpy")
    # Preserve the original canonical JSON key order for exact ties.
    control = json.loads(training)["result"]
    spec = Model(**control["model"])
    rule = Config(**control["rule"])
    rows = suite(n, m, CHOICE["reps"], CHOICE["syn"], CHOICE["stress"], mixed=True)
    tr = build(n, m, spec, rule, CHOICE["domain"], rows)
    rank: list[Row] = []
    for name, profile in control["profiles"].items():
        w = np.asarray(profile["cut"], np.int32)
        for adj in (
            (0, 0, 0, 0, 0, 0),
            (-1, -1, 0, 0, 0, 0),
            (0, -1, -1, -1, -1, -1),
            (-1, -1, -1, -1, -1, -1),
            (-1, -1, -2, -2, -2, -2),
            (-2, -2, -2, -2, -2, -2),
            (-3, -3, -3, -3, -3, -3),
        ):
            weights = w.copy()
            weights[:, 0] = np.clip(weights[:, 0] + adj, -48, 48)
            scores = report(tr, weights)
            score = measure(scores, f"{n}:{m}")
            rank.append(
                dict(name=name, offset=adj, cut=weights.tolist(), metrics=scores, utility=score)
            )
    best = max(rank, key=lambda r: r["utility"])
    _, cost = stats(tr, np.asarray(best["cut"], np.int32))
    idx = np.argsort(-cost)[:15]
    worst = [(tr.bank.cases[k].d.cell, tr.bank.cases[k].shape, float(cost[k])) for k in idx]
    return dict(
        n=n,
        m=m,
        cells=len(rows),
        rule=control["rule"],
        model=control["model"],
        ranked=rank,
        best=best,
        worst=worst,
        training=sha256(training).hexdigest(),
    )


def settings(values: Row) -> Row:
    return {k: v for k, v in values.items() if k not in ("input", "out", "design")}


def development(designs: Row) -> Row:
    summary: Row = {}

    for label in ("primary", "half", "three", "challenge", "transfer", "unchanged"):
        counts = {
            key: (5 if key[:3] == "100" else 3) if label in ("transfer", "unchanged") else 1
            for key in designs
        }
        summary[label] = sum(
            v["selection_metrics"][label] * counts[k] for k, v in designs.items()
        ) / sum(counts.values())
    for k in ("peak", "stress_peak"):
        summary[k] = max(d["selection_metrics"][k] for d in designs.values())
    study = dict(
        version=candidate.VERSION,
        eligible_for_ci=False,
        scope=(
            "Development selection only. Reused historical panels and independent simulated cells. "
            "Mean costs are empirical. Selection influenced the reported rates and mixed-layout "
            "costs. The shared-round draws may violate conditional task independence."
        ),
        design_notes=(
            "Training included 508 core cells and 384 taskwise and shared-round cost cells. "
            "Selection reused the laws with fresh streams and included 192 additional "
            "mixed-layout cells."
        ),
        rate_keys=(
            "Half and three denote 50% and 75% intermittent swaps. Unchanged is identical transfer."
        ),
        training=settings(FIT),
        selection=settings(CHOICE),
        designs=designs,
        summary=summary,
    )
    return study


def save(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--skip-screen", action="store_true", help="start with the recorded forecast choice"
    )
    args = parser.parse_args()
    root: Path = args.out
    root.mkdir(parents=True, exist_ok=False)
    spec = Model()
    if table(spec.odds, spec.atom, spec.concentration, spec.first) != candidate.table():
        raise ValueError("the recorded predictor differs from the search model")
    if not args.skip_screen:
        save(root / "first.json", dump(screen()))
    training = {}
    for n, m in SETS:
        data = dump(dict(eligible_for_ci=False, settings=FIT, result=tune(n, m)))
        save(root / f"train1-{n}-{m}.json", data)
        training[n, m] = data
    profiles = {}
    designs = {}
    for n, m in SETS:
        raw = training[n, m]
        t = json.loads(raw)["result"]
        b = select(n, m, raw)
        save(
            root / f"screen1-{n}-{m}.json",
            dump(dict(eligible_for_ci=False, settings=CHOICE, result=b)),
        )
        key = f"{n}:{m}"
        best = b["best"]
        rule = dict(rule=b["rule"], cut=best["cut"])
        profiles[key] = rule
        digest = hash_record(
            dict(
                version=candidate.VERSION,
                design=(n, m),
                profile=rule,
                predictions=candidate.table(),
                initial=sparse.INITIAL[n],
                threshold=bellman.TARGET,
                cap=HORIZON,
                looks=LOOKS,
                unit=candidate.UNIT,
            )
        )
        designs[key] = dict(
            policy=digest,
            training_cells=t["cells"],
            selection_cells=b["cells"],
            continuation=best["name"],
            adjustment=best["offset"],
            training_metrics=t["profiles"][best["name"]]["scores"],
            selection_metrics=best["metrics"],
        )
    lock = dump(dict(eligible_for_ci=False, profiles=profiles))
    save(root / "next_predict_lock.json", lock + b"\n")
    save(root / "next_predict_development.json", dump(development(designs)) + b"\n")
    actual = sha256(lock).hexdigest()
    print("Replayed policy digest", actual)
    if actual != candidate.EXPECTED:
        raise SystemExit("replayed policy differs, retain the outputs for comparison")


if __name__ == "__main__":
    main()
