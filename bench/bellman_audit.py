"""Run the installed agentstats gate on a fixed subset of the confirmed streams."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib import import_module
from pathlib import Path

from bench.tuned.competitor import Gate
from bench.tuned.confirm_arrays import HORIZON, labels, seed, verify
from bench.tuned.fast_validator import reference
from bench.tuned.worlds import Scenario, World, primary


def audit(s: Scenario, *, base: Path) -> int:
    """Check the midpoint of each of 1000 equal blocks, independent of verdicts."""
    np = import_module("numpy")
    gate = Gate()
    with np.load(base / (s.name + ".npz"), allow_pickle=False) as data:
        verdicts = data["comparator"]
        losses, gains, successes = data["losses"], data["gains"], data["baseline_successes"]
    table = np.array(World(s).tables[0], dtype=np.float64)
    bitgen = np.random.PCG64(int(seed("confirm", s), 16))
    generator = np.random.Generator(bitgen)
    stride = s.replicates // 1000
    previous = 0
    for idx in range(stride // 2, s.replicates, stride):
        # Each generated float64 consumes one 64-bit PCG64 output.
        bitgen.advance((idx - previous) * HORIZON * s.tasks)
        old, new = labels(generator.random((HORIZON, s.tasks)), table)
        previous = idx + 1
        if not (
            np.array_equal((old & ~new).sum(axis=1), losses[idx])
            and np.array_equal((~old & new).sum(axis=1), gains[idx])
            and np.array_equal(old.sum(axis=1), successes[idx])
        ):
            raise ValueError(f"draw mismatch at {s.name} #{idx}")
        if reference(gate, old[:10], new[:10], s.margin) != verdicts[idx]:
            raise ValueError(f"agentstats disagreement at {s.name} #{idx}")
    return 1000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    verify(args.input, "confirm")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        results = pool.map(partial(audit, base=args.input), primary())
        print(sum(results), "confirmation draws and installed gate decisions matched")


if __name__ == "__main__":
    main()
