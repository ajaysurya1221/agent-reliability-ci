"""Deterministic small-path parity audit for a selected research lock.

Every simulated path gets exact replay. Stepped prefixes also compare all
quantized feature values. Edge paths use the integer implementation.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import night_stop
from bench.centered_confirmation import boundary
from bench.centered_worlds import panel_array, seed
from bench.night_stop_robust import cases, paired
from bench.night_stop_seek import project, sample
from bench.night_stop_train import sample as training_sample
from bench.sparse_arrays import Design
from bench.tuned.archive import write
from bench.v21_compare import jobs, sources
from bench.v21_worlds import generate

DOMAIN = "night-stop-verify-01"


def verify(n: int, m: int, reps: int) -> dict[str, Any]:
    np = import_module("numpy")
    p = night_stop.policy(n, m)
    checked = 0
    blocks = 0
    verdicts = np.zeros(3, dtype=np.int64)
    draws = sha256()

    def audit(d: Design, a: Any, b: Any) -> None:
        nonlocal checked, blocks
        a.setflags(write=False)
        b.setflags(write=False)
        digest = sha256((a | (b.astype(np.uint8) << 1)).tobytes()).digest()
        result, count = night_stop.score(d, a, b, len(a))
        if count != len(a) or sha256((a | (b.astype(np.uint8) << 1)).tobytes()).digest() != digest:
            raise ArithmeticError("incomplete prefix checks or mutated input")
        draws.update(digest)
        checked += count
        blocks += 1
        verdicts[:] += np.bincount(result.verdict + 1, minlength=3)

    for j in jobs(reps, reps):
        d = j.d
        if (d.tasks, d.points) != (n, m):
            continue
        rng = np.random.default_rng(seed(d, j.shape, DOMAIN))
        panel = None if j.stage == "synthetic" else panel_array(sources()[d.cell].subset(n))
        a, b = generate(d, j.shape, panel, rng, reps)
        audit(d, a, b)
    for j in cases(n, m, reps)[::9]:
        rng = np.random.default_rng(seed(j.d, j.shape, DOMAIN))
        audit(j.d, *paired(j, rng))
    d = Design("persistent", n, m)
    rng = np.random.default_rng(seed(d, "heterogeneous", DOMAIN))
    audit(d, *boundary(d, rng, reps))
    # Deliberately include vetoes, ties in evidence, and long paths.
    a = np.ones((reps, 20, n), bool)
    b = a.copy()
    a[::2, 2:4] = False
    b[::2, 2:4] = False
    b[:, :, 0 : n * m // 100] = False
    audit(d, a, b)
    # Stake screen uses compressed within-task transition patterns.
    # Check the full trajectory before any learned stopping is imposed.
    profile = p.spec
    compressed = sample(n, m, profile, "packed-verify-01", reps, reps)
    fast = project(compressed, profile)
    raw = training_sample(n, m, profile, "packed-verify-01", reps, reps)
    for k in ("verdict", "launches"):
        if not np.array_equal(getattr(fast.path, k), getattr(raw.path, k)):
            raise ArithmeticError("compressed stakes disagreement")
    return dict(
        design=[n, m],
        policy=p.digest,
        scalar_paths=checked,
        blocks=blocks,
        reps=reps,
        draws=draws.hexdigest(),
        verdicts=verdicts.tolist(),
        packed_paths=len(raw.group),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--reps", type=int, default=3)
    args = cli.parse_args()
    results = []
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        results.append(verify(n, m, args.reps))
        print(results[-1], flush=True)
    write(
        args.out,
        dict(eligible_for_ci=False, domain=DOMAIN, lock=night_stop.FINGERPRINT, designs=results),
    )
