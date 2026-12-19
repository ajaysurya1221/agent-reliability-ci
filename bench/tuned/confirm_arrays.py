"""Primary simulation archives in the isolated agentstats 0.14.0 environment.

One generator stream per cell feeds both decisions. Hash the full paired labels
before discarding them and retain the round counts needed for local policies.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.tuned.archive import digest, read, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.fast_validator import evaluate, reference
from bench.tuned.worlds import Scenario, World, primary

VERSION = "arci-bellman-1"
HORIZON = 20
_BATCH = 512
_CHECK = 3


def seed(stage: str, s: Scenario) -> str:
    if stage not in ("dev2", "confirm") or s not in primary():
        raise ValueError("only dev2 and confirm streams on primary scenarios are supported")
    return sha256(f"{VERSION}|{stage}|{s.name}".encode("ascii")).hexdigest()


def labels(u: Any, table: Any) -> tuple[Any, Any]:
    """Apply the same three cutoffs per task as the primary branch of World.draw."""
    both, baseline, either = table.T
    return u < baseline, (u < both) | ((baseline <= u) & (u < either))


def generate_cell(s: Scenario, *, stage: str, out: Path, reps: int | None) -> dict[str, Any]:
    if reps is not None and (stage != "dev2" or reps <= 0):
        raise ValueError("only dev2 accepts a positive replicate override")
    seed_hex = seed(stage, s)
    np = import_module("numpy")
    gate = Gate()
    rng = np.random.Generator(np.random.PCG64(int(seed_hex, 16)))
    table = np.array(World(s).tables[0], dtype=np.float64)
    count = s.replicates if reps is None else reps
    arrays = {
        key: np.empty((count, HORIZON), dtype=np.uint8)
        for key in ("losses", "gains", "baseline_successes")
    }
    arrays["comparator"] = np.empty(count, dtype=np.int8)
    fingerprint = sha256()
    for start in range(0, count, _BATCH):
        stop = min(count, start + _BATCH)
        u = rng.random((stop - start, HORIZON, s.tasks), dtype=np.float64)
        old, new = labels(u, table)
        # The digest covers the C-order labels, one byte per task pair, old + 2*new.
        fingerprint.update(old | (new.astype(np.uint8) << 1))
        arrays["losses"][start:stop] = (old & ~new).sum(axis=2)
        arrays["gains"][start:stop] = (new & ~old).sum(axis=2)
        arrays["baseline_successes"][start:stop] = old.sum(axis=2)
        verdicts = evaluate(old[:, :10], new[:, :10], s.margin)
        if start == 0:
            for i in range(min(_CHECK, count)):
                actual = reference(gate, old[i, :10], new[i, :10], s.margin, full=True)
                if actual != verdicts[i]:
                    raise ValueError(f"gate mismatch for {s.name} at index {i}")
        arrays["comparator"][start:stop] = verdicts
    path = out / f"{s.name}.npz"
    with path.open("xb") as stream:
        np.savez(stream, **arrays)
    return dict(
        seed_sha256=seed_hex,
        reps=count,
        draw_sha256=fingerprint.hexdigest(),
        file_sha256=digest(path),
        verified_full=min(_CHECK, count),
    )


def generate(stage: str, out: Path, jobs: int, reps: int | None = None) -> None:
    if stage not in ("dev2", "confirm") or jobs <= 0:
        raise ValueError("expected dev2 or confirm and a positive worker count")
    if reps is not None and (stage != "dev2" or reps <= 0):
        raise ValueError("only dev2 accepts a positive replicate override")
    out.mkdir(exist_ok=False, parents=True)
    scenarios = primary()
    create = partial(generate_cell, stage=stage, out=out, reps=reps)
    if jobs == 1:
        cells = list(map(create, scenarios))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(scenarios))) as pool:
            cells = list(pool.map(create, scenarios))
    provenance = {
        name: import_module(name).__version__ for name in ("numpy", "scipy", "agentstats")
    }
    sources = {
        name: digest(Path(__file__).with_name(name))
        for name in ("confirm_arrays.py", "worlds.py", "fast_validator.py", "competitor.py")
    }
    write(
        out / "manifest.json",
        dict(
            version=VERSION,
            stage=stage,
            comparator=COMPARATOR,
            horizon=HORIZON,
            rng="PCG64 float64, big-endian seed integer",
            packages=provenance,
            sources=sources,
            scenarios={s.name: row for s, row in zip(scenarios, cells, strict=True)},
        ),
    )


def verify(out: Path, stage: str) -> int:
    manifest = read(out / "manifest.json")
    rows = manifest["scenarios"]
    if (
        manifest["version"] != VERSION
        or manifest["stage"] != stage
        or manifest["comparator"] != COMPARATOR
        or manifest["horizon"] != HORIZON
        or set(rows) != {s.name for s in primary()}
    ):
        raise ValueError("unexpected benchmark or incomplete grid")
    total = 0
    for s in primary():
        item = rows[s.name]
        if (
            item["seed_sha256"] != seed(stage, s)
            or item["reps"] < 1
            or (stage == "confirm" and item["reps"] != s.replicates)
            or item["verified_full"] != min(_CHECK, item["reps"])
            or digest(out / f"{s.name}.npz") != item["file_sha256"]
        ):
            raise ValueError(f"invalid seed, count, parity check or checksum in {s.name}")
        total += item["reps"]
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--jobs", type=int, default=1)
    gen.add_argument("--reps", type=int)
    for cmd in (gen, sub.add_parser("verify")):
        cmd.add_argument("--out", type=Path, required=True)
        cmd.add_argument("--stage", choices=("dev2", "confirm"), required=True)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            generate(args.stage, args.out, args.jobs, args.reps)
        print(f"{verify(args.out, args.stage)} paired draws verified in {args.out}")
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
