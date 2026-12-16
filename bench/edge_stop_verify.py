"""Dedicated implementation replay for the frozen offline candidate.

The experiment exercises each empirical, synthetic, stress and additional
coupling case. The diagnostic has no role in estimating competitive power.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import edge_stop
from bench.centered_worlds import seed
from bench.edge_stop_draw import Sample, plan
from bench.edge_stop_model import Policy
from bench.edge_stop_paths import score_with
from bench.next_stop_train import draw
from bench.sparse_arrays import Design
from bench.tuned.archive import write

DOMAIN = "edge-stop/1/exact-check-01"


def corners(p: Policy) -> int:
    """Exercise complete treatment reversals, aliasing, and volatile baselines."""
    np = import_module("numpy")
    d = Design("corners", 100, 2)
    rng = np.random.default_rng(seed(d, "dense", DOMAIN))
    old = rng.random((128, 20, 100)) < 0.5
    new = rng.random(old.shape) < 0.5
    old[:2] = False
    old[2:4] = True
    new[:4] = ~old[:4]
    old[4:20, 1] = ~old[4:20, 0]
    new[4:20, :2] = old[4:20, :2]
    new[20:40] = ~old[20:40]
    old[40:64, 2:] = False
    new[40:64] = old[40:64]
    old.setflags(write=False)
    new.setflags(write=False)
    _, first = score_with(d, old, new, p, checks=len(old))
    _, second = score_with(d, old, old, p, checks=len(old))
    if first + second != 2 * len(old):
        raise ArithmeticError("missed corner-case path")
    return first + second


def verify(p: Policy, reps: int) -> dict[str, Any]:
    if type(reps) is not int or reps < 1:
        raise ValueError("positive repetitions required")
    np = import_module("numpy")
    jobs = plan(Sample(DOMAIN, reps, reps, reps, reps))
    inputs = sha256()
    outputs = sha256()
    checked = 0
    for offset in range(0, len(jobs), 32):
        batch = jobs[offset : offset + 32]
        rows = [draw(j, np.random.default_rng(seed(j.d, j.shape, DOMAIN))) for j in batch]
        a = np.concatenate([row[0] for row in rows])
        b = np.concatenate([row[1] for row in rows])
        a.setflags(write=False)
        b.setflags(write=False)
        encoded = (a | (b.astype(np.uint8) << 1)).tobytes()
        result, count = score_with(batch[0].d, a, b, p, checks=len(a))
        if count != len(a) or encoded != (a | (b.astype(np.uint8) << 1)).tobytes():
            raise ArithmeticError("missed trajectory or modified input")
        inputs.update(encoded)
        outputs.update(result.verdict.astype(np.int8).tobytes())
        outputs.update(result.launches.astype(np.uint8).tobytes())
        checked += count
    if len(jobs) != 407:
        raise ArithmeticError("unexpected grid")
    return dict(
        eligible_for_ci=False,
        policy=p.digest,
        domain=DOMAIN,
        reps=reps,
        cells=len(jobs),
        checked=checked,
        extra_corner_paths=corners(p),
        labels_sha256=inputs.hexdigest(),
        outcomes_sha256=outputs.hexdigest(),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--reps", type=int, default=4)
    opt = cli.parse_args()
    audit = verify(edge_stop.policy(100, 2), opt.reps)
    print(audit["checked"], "exact campaign checks passed")
    write(opt.out, audit)
