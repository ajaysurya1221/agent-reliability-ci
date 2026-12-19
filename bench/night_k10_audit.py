"""Independent, reproducible full-decision spot checks of the K10 accelerator.

The isolated installed gate evaluates every draw. It performs the additional
reliability bootstrap on the first draw of each design and family. Checks are
independent of all method selection and of both scored runs.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.night_eval import runtime
from bench.night_k10 import score
from bench.night_oracle import DESIGNS
from bench.sparse_arrays import Design
from bench.tuned.archive import read, write
from bench.tuned.competitor import Gate
from bench.tuned.fast_validator import reference

SEED = 5589291037
TYPES = ("clean", "shared", "fixed", "rare")
SIZE = 256


def sample(rng: Any, n: int, m: int, kind: str) -> tuple[Any, Any]:
    np = import_module("numpy")
    shape = (SIZE, 10, n)
    bias = rng.uniform(0.6, 0.91, (SIZE, 1, 1))
    if kind == "clean":
        old = rng.random(shape) < bias
        new = old ^ (rng.random(shape) < rng.uniform(0.005, 0.15, (SIZE, 1, 1)))
        new &= rng.random(shape) > rng.uniform(0, m / 50, (SIZE, 1, 1))
    elif kind == "shared":
        old = rng.random(shape) < bias + rng.normal(0, 0.1, (SIZE, 10, 1))
        new = rng.random(shape) < bias - m / 100 + rng.normal(0, 0.1, (SIZE, 10, 1))
    elif kind == "fixed":
        count = rng.integers(n // 2, n + 1, (SIZE, 1, 1))
        old = np.broadcast_to(np.arange(n) < count, shape)
        new = np.broadcast_to(np.arange(n) < count - m * n // 100, shape).copy()
        new[::2, :, 0] = rng.random((SIZE // 2, 10)) < 0.8
    elif kind == "rare":
        old = rng.random(shape) < rng.uniform(0.0005, 0.007, (SIZE, 1, 1))
        new = rng.random(shape) < rng.uniform(0.0005, 0.007, (SIZE, 1, 1))
        old[::2] = ~old[::2]
        new[::2] = ~new[::2]
    else:
        raise ValueError("unrecognized validation scenario")
    return old, new


def audit() -> dict[str, Any]:
    env = runtime()
    np = import_module("numpy")
    rng = np.random.Generator(np.random.PCG64(SEED))
    gate = Gate()
    rows = []
    for n, m in DESIGNS:
        for kind in TYPES:
            d = Design(kind, n, m)
            a, b = sample(rng, n, m, kind)
            results = score(d, a, b, gate, full=True)
            counts: Counter[int] = Counter()
            for index, (x, y) in enumerate(zip(a, b, strict=True)):
                exact = reference(gate, x, y, d.margin)
                if exact != results.verdict[index] or results.launches[index] != 20:
                    raise ValueError(f"comparator mismatch at {d.name}, draw {index}")
                counts[exact] += 1
            rows.append(
                dict(
                    n=n,
                    m=m,
                    kind=kind,
                    draws=SIZE,
                    draw_sha256=sha256((a | (b.astype(np.uint8) << 1)).tobytes()).hexdigest(),
                    passed=counts[1],
                    blocked=counts[-1],
                    unresolved=counts[0],
                )
            )
    return dict(
        runtime=env,
        seed=SEED,
        rows=rows,
        checked=len(rows) * SIZE,
        full_bootstraps=len(rows),
        eligible_for_ci=False,
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = audit()
    if args.out:
        write(args.out, result)
    elif read(Path(__file__).with_suffix(".json")) != result:
        raise ValueError("K10 audit receipt differs")
    print(result["checked"], "matched installed K10 decisions")


if __name__ == "__main__":
    main()
