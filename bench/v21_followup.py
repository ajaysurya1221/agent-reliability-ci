"""Fresh cost diagnostic for the lone observed mean above 20.

Selection is retrospective. The bound concerns this one familiar panel
under the simulated law only. Never replace a development cell with this.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from math import log, sqrt
from pathlib import Path
from typing import Any

from bench.tuned.archive import read, write
from bench.v21_compare import (
    ROOT,
    Design,
    fingerprints,
    generate,
    panel_array,
    policy,
    score,
    seed,
    sources,
)


def followup() -> dict[str, Any]:
    np = import_module("numpy")
    original = read(ROOT / "v21_results.json")
    if original["hashes"] != fingerprints():
        raise ValueError("unexpected source revision")
    (row,) = [r for r in original["rows"] if r["methods"]["v21"][3] > 20]
    d = Design(row["source"], row["n"], row["m"])
    shape = row["shape"]
    panel = panel_array(sources()[d.cell].subset(d.tasks))
    domain = "v21-peak-followup"
    rng = np.random.default_rng(seed(d, shape, domain))
    h = sha256()
    chunks = []
    for _ in range(50):
        a, b = generate(d, shape, panel, rng, 2000)
        h.update(a | (b.astype(np.uint8) << 1))
        chunks.append(score(d, a, b, checks=3)[0].launches)
    cost = np.concatenate(chunks)
    return dict(
        eligible_for_ci=False,
        retrospective=True,
        domain=domain,
        design=d.name,
        shape=shape,
        method=policy(d.tasks, d.points).digest,
        draws=h.hexdigest(),
        reps=len(cost),
        initial_mean=row["methods"]["v21"][3],
        mean=float(cost.mean()),
        maximum=int(cost.max()),
        single_cell_upper_985=float(cost.mean() + 38 * sqrt(log(1 / 0.015) / (2 * len(cost)))),
        histogram=np.bincount(cost).tolist(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    write(parser.parse_args().out, followup())
