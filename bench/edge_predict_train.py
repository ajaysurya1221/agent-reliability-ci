"""Offline replay of the selected 100 by 2 development fit.

With the isolated validator on Windows and the pinned local historical Git
objects available, run from the root in PowerShell. Use an empty output path.

$env:PYTHONPATH = "src;.;.venv/Lib/site-packages"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"
.venv/validator/Scripts/python.exe -m bench.edge_predict_train --out runs/edge-replay

Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1 and the installed comparator
were used for development. Floating optimization can be platform sensitive.
Rebuilding needs the earlier next_predict lock for initialization and no
previous edge_predict data. Profiles, labels, selection and cost summaries
are developmental. Whole-round draws can violate conditional independence.

Seeds are under next-predict-dev-edge- with the stage and -01 suffix.
Each cell resets PCG64 as in next_predict_train_paths.paired. Trials share
draws. Joint fitting uses 3200 draws for each historical cell and 850 per
remaining cell. Selection uses 4200 and 1400, respectively. All 299 cells
enter the cost penalty. The integer fit and offset search use seeds 1331
and 79. Selection deliberately reuses the workloads. No field claims.

Human choices fixed in this replay
----------------------------------
The controller and feature family are design inputs. The motivating target
was the individual K10 gaps on 40 historical cells. The earlier unblinded
explorations used the same development seed prefix and suffix above.

* predict-dev-orient (1900 draws per historical cell) compared prior stakes with
  the ten-pair comparator. arm screened 83 forecast, warm-up, variance,
  floor, cap and leverage settings on 20 difficult historical cells (900
  draws each), pulse screened another 30 settings there (1200 each).
  Per-cell interpolated costs in those diagnostics assumed custom cutoffs
  and were used to prioritize further work. They are optimistic.
* pilot compared the inherited and an adaptive rule on 1800 historical
  and 500 other draws per cell. Its offset-free fits used cost targets
  18.94 and 18.92, inherited and fresh starts and shortfall weights 0.8
  and 2.4. Favorable early acceleration for dispersed changes and a weaker
  first shift led to the recorded Controller. It was chosen by judgment.
* Joint training compares the scores without offsets, then with five sets
  of offsets. These six results appear in that order in each output array.
  Selection retained mode 4 for its smaller historical shortfalls at a
  lower peak than several alternatives. The block distinguishes a leading
  block side, always-opposite tasks, change in the counts of constant tasks
  and residual variance. Each of its 16 adjustments is bounded by 24.
* A normal-increment Bellman approximation (control, 1800 draws on each
  unchanged cell and three swap cases, 34 settings) and earlier retirement
  checks or 28 extra recurrence features on joint and select did not offer
  sufficient improvement to justify the complexity. The var diagnostic
  used 1800 draws per unchanged cell. These discarded screens and the human
  choice are described here, outside the deterministic replay.
* calibration uses 10000 historical, 2200 synthetic or heterogeneous and
  2000 stress draws per cell. Inspections of small uniform intercept changes,
  a 210-member branch screen and a 540-member early versus later sweep
  motivated favoring two high-noise bins when PASS leads. The chosen
  336-member local search and all-cell cost guard use all three stages.
  Their parameters and selected cells reflect earlier inspections. Historical
  rows follow next_predict_train_paths.suite order. The apparent minimum gap
  can be much smaller than simulation noise after tuning.
"""

from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import edge_predict as method
from bench.edge_predict_calibration import Paths, audit, choose, compress
from bench.edge_predict_fit import smooth
from bench.edge_predict_paths import aug, extras, roll
from bench.edge_predict_refine import adjust, linear, refine
from bench.next_predict import policy as seed_policy
from bench.next_predict_paths import prepare_both
from bench.next_predict_train_paths import paired, suite
from bench.night_k10 import score
from bench.night_stake import LOOKS
from bench.night_stake_train import Bank, Trace
from bench.tuned.archive import dump
from bench.tuned.competitor import Gate

SIZES = {
    "joint": (3200, 850, 850),
    "select": (4200, 1400, 1400),
    "calibration": (10000, 2200, 2000),
}
Row = dict[str, Any]


def sample(stage: str, c: method.Controller) -> tuple[Trace, Any]:
    np = import_module("numpy")
    rows = suite(100, 2, *SIZES[stage])
    if len(rows) != 299:
        raise ValueError("unexpected development grid")
    total = sum(row["reps"] for row in rows)
    gate = Gate()
    x = np.empty((len(LOOKS), 62, total), np.int16)
    start = 0
    times = []
    correct = []
    k10 = []
    jobs = []
    for r in rows:
        j, a, b = paired(r, f"next-predict-dev-edge-{stage}-01")
        jobs.append(j)
        if j.stage in ("transfer", "primary", "challenge"):
            k10.append((score(j.d, a, b, gate).verdict == j.target).mean())
        else:
            k10.append(0.0)
        raw, frames = prepare_both(j.d, a, b)
        out, tm, d, _ = roll(raw, frames, c)
        block = aug(raw, d, extras(a, b))
        if np.max(np.abs(block)) > 32767:
            raise ValueError("feature overflow")
        x[:, :, start : start + j.reps] = block
        start += j.reps
        times.append(tm)
        correct.append(out == (j.target or 2))
    sizes = np.array([j.reps for j in jobs])
    bank = Bank(
        (100, 2),
        jobs,
        sizes,
        np.repeat(np.arange(len(jobs)), sizes),
        np.repeat([j.target or 2 for j in jobs], sizes),
        None,
    )
    return Trace(bank, x, np.concatenate(times), np.concatenate(correct)), np.array(k10)


def report(tr: Trace, k: Any, dots: Any) -> Row:
    np = import_module("numpy")
    b = tr.bank
    stop = np.minimum(tr.times, np.where(dots < 0, np.array(LOOKS)[:, None], 20).min(0))
    costs = 1 + 2 * np.bincount(b.origin, stop) / b.sizes
    wins = np.bincount(b.origin, tr.correct & (stop == tr.times)) / b.sizes
    active = k > 0
    gap = wins[active] - k[active]
    return dict(
        cells=len(b.cases),
        trajectories=int(b.sizes.sum()),
        peak=float(costs.max()),
        historical=float(wins[active].mean()),
        k10=float(k[active].mean()),
        behind=int((gap < 0).sum()),
        worst_difference=float(gap.min()),
        total_shortfall=float(np.maximum(-gap, 0).sum()),
    )


def save(path: Path, document: Row) -> None:
    with path.open("xb") as f:
        f.write(dump(document) + b"\n")


def finish(
    c: method.Controller,
    cuts: Any,
    offset: Any,
    stages: list[Paths],
    training: list[Row],
    selection: list[Row],
) -> tuple[Row, Row]:
    change = choose(stages)
    final = offset[:, :16].copy()
    for i, v in enumerate(change):
        final[i, [4, 6]] += v
    if abs(final).max() > 24:
        raise ValueError("invalid final offset")
    profile = dict(
        eligible_for_ci=False, controller=asdict(c), cut=cuts.tolist(), offset=final.tolist()
    )
    study = dict(
        eligible_for_ci=False,
        policy=method.fingerprint(profile),
        training=training,
        selection=selection,
        change=change,
        adjusted={stage: audit(p, change) for stage, p in zip(SIZES, stages, strict=True)},
        scope=(
            "Development tuning across all three stages. Selection used the same historical "
            "panels. Whole-round draws can violate conditional task independence. Costs are "
            "sample means."
        ),
    )
    return profile, study


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    root: Path = parser.parse_args().out
    root.mkdir(parents=True, exist_ok=False)
    c = method.Controller()
    tr, k = sample("joint", c)
    np = import_module("numpy")
    cuts = smooth(
        tr, limit=18.95, initial=np.array(seed_policy(100, 2).cuts), k10=k, strength=1.8, steps=27
    )
    dots = linear(tr, cuts)
    training = [report(tr, k, dots)]
    schedules = []
    for mode in range(5):
        offset, tune = refine(tr, k, dots, mode)
        schedules.append(offset)
        training.append(report(tr, k, tune))
    stages = [compress(tr, k, adjust(tr, dots, 4, schedules[4]))]
    del tr, k, dots
    tr, k = sample("select", c)
    dots = linear(tr, cuts)
    selection = [report(tr, k, dots)]
    for mode, adj in enumerate(schedules):
        selection.append(report(tr, k, adjust(tr, dots, mode, adj)))
    stages.append(compress(tr, k, adjust(tr, dots, 4, schedules[4])))
    del tr, k, dots
    tr, k = sample("calibration", c)
    stages.append(compress(tr, k, adjust(tr, linear(tr, cuts), 4, schedules[4])))
    del tr, k
    profile, study = finish(c, cuts, schedules[4], stages, training, selection)
    save(root / "edge_predict_lock.json", profile)
    save(root / "edge_predict_development.json", study)
    digest = sha256(dump(profile)).hexdigest()
    print("Replayed policy digest", digest)
    if digest != method.EXPECTED:
        raise SystemExit("replay digest mismatch")


if __name__ == "__main__":
    main()
