"""Re-evaluate the chosen shrinkage policy with K10 and Centered 2.1.

Use the isolated validator, one BLAS thread and --out NEW.json.
Repeated panels are development inputs. Draws from these bootstraps
need not satisfy the task independence required by the product proof.
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.centered_compare import summarize
from bench.centered_dev import SETS
from bench.centered_worlds import agentstats, panel_array, seed
from bench.night_shrink import VERSION, policy, score
from bench.tuned.archive import dump
from bench.v21_compare import COLUMNS, Job, aggregate, fingerprints, gate, jobs, sources
from bench.v21_paths import score as reference
from bench.v21_worlds import generate

DOMAIN = "night-shrink-development-01"


def inputs() -> dict[str, str]:
    d = fingerprints()
    for filename in (
        "night_shrink.py",
        "night_shrink_paths.py",
        "night_shrink_bench.py",
        "night_shrink_seek.py",
        "night_shrink_search.py",
        "night_shrink_calibrate.py",
        "night_shrink_joint.py",
        "night_shrink_calibration.json",
        "night_shrink_joint.json",
        "night_shrink_guard.json",
    ):
        b = Path(__file__).with_name(filename).read_bytes().replace(b"\r\n", b"\n")
        d["bench/" + filename] = sha256(b).hexdigest()
    return d


def evaluate(job: Job) -> dict[str, Any]:
    np = import_module("numpy")
    stage, d, s, target, reps = job
    panel = None if stage == "synthetic" else panel_array(sources()[d.cell].subset(d.tasks))
    a, b = generate(d, s, panel, np.random.default_rng(seed(d, s, DOMAIN)), reps)
    draws = sha256(a | (b.astype(np.uint8) << 1)).hexdigest()
    a.flags.writeable = b.flags.writeable = False
    selected, checks = score(d, a, b)
    base, audits = reference(d, a, b)
    answers = dict(selected=selected, v21=base, K10=agentstats(d, a, b, gate(), 10, checks=1))
    scores = summarize(answers, target)
    scores["shrink"] = scores.pop("selected")
    return dict(
        stage=stage,
        source=d.cell,
        n=d.tasks,
        m=d.points,
        shape=s,
        target=target,
        reps=reps,
        draws=draws,
        exact_checks=dict(shrink=checks, v21=audits, K10=1),
        methods={k: [row.get(c) for c in COLUMNS] for k, row in scores.items()},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--reps", type=int, default=3000)
    parser.add_argument("--synthetic", type=int, default=1000)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("new output path required")
    work = jobs(args.reps, args.synthetic)
    hashes = inputs()
    rows = []
    with ProcessPoolExecutor(max_workers=2) as pool:
        for i, row in enumerate(pool.map(evaluate, work), 1):
            rows.append(row)
            if not i % 28:
                print(i, len(work), flush=True)
    if hashes != inputs():
        raise ValueError("sources changed during scoring")
    report = dict(
        version=VERSION,
        domain=DOMAIN,
        use="Development only. Shared whole-round bootstrap and synthetic draws. "
        "No field, independence or release claim.",
        eligible_for_ci=False,
        python=sys.version,
        versions={p: import_module(p).__version__ for p in ("numpy", "scipy", "agentstats")},
        threads={k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")},
        hashes=hashes,
        policies={f"{n}:{m}": policy(n, m).digest for n, m in SETS},
        columns=COLUMNS,
        summary=aggregate(rows),
        rows=rows,
    )
    with args.out.open("xb") as f:
        f.write(dump(report) + b"\n")
    print(report["summary"])


if __name__ == "__main__":
    main()
