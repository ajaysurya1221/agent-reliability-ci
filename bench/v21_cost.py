"""Cost replication on the 11 retrospective high-cost development cells.

This is a diagnostic on simulated draws, with the entire 504-cell family in
the one-sided allowance. Untested cells still have their original estimates.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from math import log, sqrt
from pathlib import Path
from typing import Any

from bench.centered_worlds import panel_array, seed
from bench.sparse_arrays import Design
from bench.tuned.archive import read, write
from bench.v21 import policy
from bench.v21_compare import ROOT, fingerprints, sources
from bench.v21_paths import score
from bench.v21_worlds import generate

DOMAIN = "v21-development-cost-194-01"
FAMILY = 504
ALPHA = 0.015
MINIMUM = 19.4
REPS = 30000
BATCH = 2000


def replicate(row: dict[str, Any]) -> dict[str, Any]:
    np = import_module("numpy")
    d = Design(row["source"], row["n"], row["m"])
    shape = row["shape"]
    panel = None if row["stage"] == "synthetic" else panel_array(sources()[d.cell].subset(d.tasks))
    rng = np.random.default_rng(seed(d, shape, DOMAIN))
    digest = sha256()
    checks = 0
    chunks = []
    for _ in range(REPS // BATCH):
        a, b = generate(d, shape, panel, rng, BATCH)
        digest.update(a | (b.astype(np.uint8) << 1))
        result, count = score(d, a, b, checks=8)
        checks += count
        chunks.append(result.launches)
    cost = np.concatenate(chunks)
    if len(cost) != REPS or not np.isin(cost, np.arange(3, 42, 2)).all():
        raise ValueError("invalid cost")
    mean = float(cost.mean())
    upper = mean + 38 * sqrt(log(FAMILY / ALPHA) / (2 * REPS))
    return dict(
        design=d.name,
        shape=shape,
        policy=policy(d.tasks, d.points).digest,
        old_mean=row["methods"]["v21"][3],
        mean=mean,
        upper=upper,
        over_budget_upper=upper > 20,
        exact_checks=checks,
        draws=digest.hexdigest(),
        maximum=int(cost.max()),
        histogram=np.bincount(cost).tolist(),
    )


def study() -> dict[str, Any]:
    previous = ROOT / "v21_results.json"
    original = read(previous)
    if original["hashes"] != fingerprints() or len(original["rows"]) != FAMILY:
        raise ValueError("unexpected development revision")
    rows = [replicate(row) for row in original["rows"] if row["methods"]["v21"][3] >= MINIMUM]
    if len(rows) != 11 or len({row["draws"] for row in rows}) != len(rows):
        raise ValueError("unexpected inventory")
    return dict(
        eligible_for_ci=False,
        retrospective=True,
        domain=DOMAIN,
        family=FAMILY,
        alpha=ALPHA,
        minimum=MINIMUM,
        batch=BATCH,
        reps=REPS,
        source_sha256=sha256(previous.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        code_sha256=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    write(parser.parse_args().out, study())
