"""Higher-precision selection diagnostic for the tight 100 by 2 design.

All five prioritized continuations use identical action tables and see the
same draws. Inspect the union of the largest four reported mean launch costs
in each fit and screen, restricted to means >=18.65. The selection and
the fresh estimates here are development information. No confidence claim.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.centered_worlds import panel_array, seed
from bench.night_stop_fit import decode
from bench.night_stop_paths import full, prune
from bench.tuned.archive import dump, read, write
from bench.v21_compare import jobs, sources
from bench.v21_worlds import generate

SOURCE = Path(__file__).with_name("night_stop_ext_100_2_f.json")
DOMAIN = "night-stop-budget-priority-01"


def check(reps: int) -> dict[str, Any]:
    np = import_module("numpy")
    doc = read(SOURCE)
    candidates = doc["variants"]
    cells = {
        (source, shape)
        for entry in candidates.values()
        for stage in ("fit", "screen")
        for source, shape, value in entry[stage]["hardest"]
        if value >= 18.65
    }
    designs = {name: decode(100, 2, value["controller"]) for name, value in candidates.items()}
    if len({p for p, _ in designs.values()}) != 1:
        raise ValueError("need identical stake profiles")
    profile = next(iter(designs.values()))[0]
    rows = []
    for j in jobs(reps, reps):
        d = j.d
        if (d.tasks, d.points) != (100, 2) or (d.cell, j.shape) not in cells:
            continue
        data = None if j.stage == "synthetic" else panel_array(sources()[d.cell].subset(d.tasks))
        rng = np.random.default_rng(seed(d, j.shape, DOMAIN))
        draws = {key: [] for key in designs}
        edges = 0
        for k in range(0, reps, 1000):
            a, b = generate(d, j.shape, data, rng, min(reps - k, 1000))
            path = full(d, a, b, profile)
            edges += int(path.edge.sum())
            for key, (_, trees) in designs.items():
                draws[key].append(prune(path, trees).launches)
        results = {}
        for key, raw in draws.items():
            values = np.concatenate(raw)
            results[key] = dict(
                mean=float(values.mean()), standard_error=float(values.std(ddof=1) / reps**0.5)
            )
        rows.append(dict(name=d.name, shape=j.shape, estimates=results, near_float_boundary=edges))
    if len(rows) != len(cells):
        raise ValueError("incomplete matched selection")
    peaks = {key: max(row["estimates"][key]["mean"] for row in rows) for key in designs}
    print(peaks)
    return dict(
        domain=DOMAIN,
        reps=reps,
        rows=rows,
        source_sha256=sha256(dump(doc)).hexdigest(),
        eligible_for_ci=False,
        maxima=peaks,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--reps", type=int, default=9000)
    args = cli.parse_args()
    write(args.out, check(args.reps))
