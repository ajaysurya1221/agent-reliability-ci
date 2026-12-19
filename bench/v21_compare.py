"""Paired, exploratory comparison on previously used panels and new synthetic draws.

Run with the isolated validator and the repository src on PYTHONPATH.
This is not the independent, timestamped confirmation experiment.
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any, NamedTuple

from arci.centered import DESIGNS
from bench.centered_compare import panels, stop, summarize, transfer
from bench.centered_dev import SETS
from bench.centered_paths import paths
from bench.centered_worlds import POWER, agentstats, panel_array, seed, tango
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read
from bench.tuned.competitor import Gate
from bench.v8_calibration import calibrated
from bench.v8_paths import score as v8
from bench.v21 import VERSION, initial_policy, policy
from bench.v21_paths import score
from bench.v21_worlds import SHAPES, generate, grid

ROOT = Path(__file__).parent
COLUMNS = (
    "PASS",
    "BLOCK",
    "INC",
    "mean_launches",
    "p95",
    "maximum",
    "above20",
    "correct",
    "only_selected",
    "only_other",
)
DOMAIN = "review-v21-exploratory-01"


class Job(NamedTuple):
    stage: str
    d: Design
    shape: str
    target: int | None
    reps: int


@cache
def sources() -> dict[str, Any]:
    return panels() | transfer()


@cache
def gate() -> Gate:
    return Gate()


@cache
def meta(key: str) -> tuple[dict[str, Any], float]:
    locked = read(ROOT / "v8_lock.json")["policies"][key]
    scale = read(ROOT / "v8_calibration.json")["design"][key]["multiplier"]
    return locked, scale


def jobs(reps: int, synthetic: int) -> list[Job]:
    if min(reps, synthetic) < 1:
        raise ValueError("expected positive replications")
    work = []
    for n, m in SETS:
        for name, h in sources().items():
            if len(h.tasks) < n:
                continue
            primary = name in ("oa-tool", "an-tool")
            for s, y in (SHAPES if primary else POWER).items():
                stage = (
                    "primary" if primary and s in POWER else "challenge" if primary else "transfer"
                )
                work.append(Job(stage, Design(name, n, m), s, y, reps))
        work.extend(
            Job("synthetic", d, shape, target, synthetic) for d, shape, target in grid(n, m)
        )
    return work


def compare(job: Job) -> dict[str, Any]:
    np = import_module("numpy")
    stage, d, s, y, reps = job
    panel = None if stage == "synthetic" else panel_array(sources()[d.cell].subset(d.tasks))
    rng = np.random.default_rng(seed(d, s, DOMAIN))
    a, b = generate(d, s, panel, rng, reps)
    selected, checks = score(d, a, b)
    first, initial_checks = score(d, a, b, initial=True)
    baseline, checked = paths(d, "stable", a, b, checks=1)
    locked, multiplier = meta(f"{d.tasks}:{d.points}")
    losses = (a & ~b).sum(2, dtype=np.int32)
    gains = (b & ~a).sum(2, dtype=np.int32)
    answers = dict(
        selected=selected,
        initial=first,
        v8=v8(d, a, b, locked),
        v7=stop(baseline, DESIGNS[d.tasks, d.points][1]),
        v7_20=baseline,
        K10=agentstats(d, a, b, gate(), 10, checks=1),
        Tango=tango(d, losses, gains),
        Tango10=calibrated(d, losses, gains, multiplier),
    )
    scores = summarize(answers, y)
    scores["v21"] = scores.pop("selected")
    return dict(
        stage=stage,
        source=d.cell,
        n=d.tasks,
        m=d.points,
        shape=s,
        target=y,
        reps=reps,
        draws=sha256(a | (b.astype(np.uint8) << 1)).hexdigest(),
        exact_checks=dict(v21=checks, initial=initial_checks, v7=checked, K10=1),
        methods={k: [row.get(c) for c in COLUMNS] for k, row in scores.items()},
    )


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows or len({r["draws"] for r in rows}) != len(rows):
        raise ValueError("empty or duplicate draws")
    by_stage = {}
    for stage in ("primary", "transfer", "challenge", "synthetic"):
        group = [r for r in rows if r["stage"] == stage]
        summary = {}
        for method in rows[0]["methods"]:
            costs = [r["methods"][method][3] for r in group]
            rates = {}
            if stage != "synthetic":
                for name in ["all", *sorted({r["shape"] for r in group})]:
                    subset = [r for r in group if r["shape"] == name or name == "all"]
                    rates[name] = sum(r["methods"][method][7] for r in subset) / sum(
                        r["reps"] for r in subset
                    )
            summary[method] = dict(
                correct=rates,
                mean=sum(costs) / len(costs),
                worst_mean=max(costs),
                overruns=sum(c > 20 for c in costs),
            )
        by_stage[stage] = summary
    return by_stage


def fingerprints() -> dict[str, str]:
    scripts = [
        ROOT / name
        for name in (
            "v21.py",
            "v21_paths.py",
            "v21_search.py",
            "v21_refine.py",
            "v21_worlds.py",
            "v21_compare.py",
            "v8_paths.py",
            "centered_paths.py",
            "centered_worlds.py",
            "centered_dev.py",
            "centered_compare.py",
            "v8_calibration.py",
            "v8_calibration.json",
            "v8_lock.json",
            "tuned_history.py",
            "tuned/competitor.py",
            "tuned/fast_validator.py",
            "sparse_arrays.py",
            "sparse_clinc_panel.json",
        )
    ]
    scripts.extend(
        ROOT.parent / "src" / "arci" / name
        for name in (
            "_v8_tables.py",
            "bellman.py",
            "sparse.py",
            "centered.py",
            "centered_v2.py",
            "change_tuned.py",
        )
    )
    return {
        p.relative_to(ROOT.parent).as_posix(): sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for p in scripts
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--reps", type=int, default=3000)
    parser.add_argument("--synthetic", type=int, default=1000)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("use a new output path")
    work = jobs(args.reps, args.synthetic)
    hashes = fingerprints()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = []
        for i, row in enumerate(pool.map(compare, work), 1):
            rows.append(row)
            if i % 25 == 0:
                print(i, len(work), flush=True)
    if hashes != fingerprints():
        raise ValueError("source changed during scoring")
    report: dict[str, Any] = dict(
        version=VERSION,
        domain=DOMAIN,
        use="Development only. Familiar panels, whole-round bootstrap and "
        "synthetic independent curves. No release or field claim.",
        eligible_for_ci=False,
        python=sys.version,
        versions={p: import_module(p).__version__ for p in ("numpy", "scipy", "agentstats")},
        threads={k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")},
        hashes=hashes,
        policies={f"{n}:{m}": policy(n, m).digest for n, m in SETS},
        initial_policies={f"{n}:{m}": initial_policy(n, m).digest for n, m in SETS},
        columns=COLUMNS,
        summary=aggregate(rows),
        rows=rows,
    )
    with args.out.open("xb") as f:
        f.write(dump(report) + b"\n")
    print(report["summary"]["primary"])


if __name__ == "__main__":
    main()
