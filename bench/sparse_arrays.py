"""Matched historical resamples for the isolated low-disagreement comparison.

A stream is independent per stage, tool setup, task count and margin. Within
a stream the conditions share the sampled rounds, swaps and thinning draws.
These are Monte Carlo draws conditional on 32 archived rounds per setup.
They do not represent new live campaigns or imply independent task outcomes.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from hashlib import sha256
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench.tuned.archive import digest, read, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.fast_validator import evaluate, reference
from bench.tuned_history import COMMIT, DIGEST, History, history, load

VERSION = "arci-sparse-1"
HORIZON = 20
_BUCKET = 512
_CONFIRM = {"unchanged": 20_000, "loss_2m": 20_000, "boundary": 10_000, "incident": 5_000}
CONDITIONS = tuple(_CONFIRM)
_CHECK = 3


@dataclass(frozen=True)
class Design:
    cell: str
    tasks: int
    points: int

    @property
    def name(self) -> str:
        return f"{self.cell}-n{self.tasks}-m{self.points}"

    @property
    def margin(self) -> Fraction:
        return Fraction(self.points, 100)


DESIGNS = tuple(Design(*spec) for spec in product(("oa-tool", "an-tool"), (100, 200), (2, 3)))


def reps(stage: str, condition: str) -> int:
    if stage not in ("dev", "confirm") or condition not in CONDITIONS:
        raise ValueError("unsupported stage or condition")
    return _CONFIRM[condition] if stage == "confirm" else 8_000


def seed(stage: str, design: Design) -> str:
    if stage not in ("dev", "confirm") or design not in DESIGNS:
        raise ValueError("unsupported stage or design")
    return sha256(f"{VERSION}|{stage}|{design.name}".encode("ascii")).hexdigest()


def _panels() -> list[tuple[Design, History]]:
    blobs = load()
    sources = {name: history(blobs, name) for name in ("oa-tool", "an-tool")}
    return [(d, sources[d.cell].subset(d.tasks)) for d in DESIGNS]


def _table(panel: History) -> Any:
    """Expand each whole round into its two equally likely arm orders."""
    np = import_module("numpy")
    bits = "".join(a + b for a, b in panel.rounds).encode("ascii")
    return np.frombuffer(bits, dtype=np.uint8).reshape(-1, len(panel.tasks)) == 49


def labels(table: Any, u: Any, flip: float, condition: str) -> tuple[Any, Any]:
    """One float64 for the round, swap, incident, then one per candidate task."""
    if condition not in CONDITIONS or not 0 <= flip <= 1:
        raise ValueError("invalid condition or thinning probability")
    np = import_module("numpy")
    indices = (u[:, :, 0] * (len(table) // 2)).astype(np.int32) * 2 + (u[:, :, 1] < 0.5)
    old, new = table[indices], table[indices ^ 1]
    if condition == "incident":
        new &= (u[:, :, 2:3] >= 0.2) | (u[:, :, 3:] >= 0.4)
    elif condition != "unchanged":
        new &= u[:, :, 3:] >= (flip if condition == "loss_2m" else flip / 2)
    return old, new


def _counts(old: Any, new: Any) -> dict[str, Any]:
    return dict(
        losses=(old & ~new).sum(axis=2),
        gains=(new & ~old).sum(axis=2),
        baseline_successes=old.sum(axis=2),
    )


def _batch_stream(design: Design, stage: str) -> Any:
    np = import_module("numpy")
    return np.random.Generator(np.random.PCG64(int(seed(stage, design), 16)))


def generate_design(
    item: tuple[Design, History], *, stage: str, out: Path
) -> dict[str, dict[str, Any]]:
    d, panel = item
    np = import_module("numpy")
    rng = _batch_stream(d, stage)
    gate = Gate()
    table = _table(panel)
    flip = float(2 * d.margin / panel.pass_rate)
    sizes = {c: reps(stage, c) for c in CONDITIONS}
    arrays = {
        c: {
            key: np.empty((n, HORIZON), dtype=np.uint8)
            for key in ("losses", "gains", "baseline_successes")
        }
        | {"comparator": np.empty(n, dtype=np.int8)}
        for c, n in sizes.items()
    }
    fingerprints = {c: sha256() for c in CONDITIONS}
    full = _CHECK if stage == "confirm" else 0
    total = max(sizes.values())
    for start in range(0, total, _BUCKET):
        u = rng.random((min(_BUCKET, total - start), HORIZON, d.tasks + 3))
        for c, n in sizes.items():
            if start >= n:
                continue
            stop = min(n, start + _BUCKET)
            old, new = labels(table, u[: stop - start], flip, c)
            fingerprints[c].update(old | (new.astype(np.uint8) << 1))
            for key, values in _counts(old, new).items():
                arrays[c][key][start:stop] = values
            verdicts = evaluate(old[:, :10], new[:, :10], d.margin)
            if start == 0:
                for i in range(full):
                    if (
                        reference(gate, old[i, :10], new[i, :10], d.margin, full=True)
                        != verdicts[i]
                    ):
                        raise ValueError(f"gate mismatch for {d.name}-{c} at index {i}")
            arrays[c]["comparator"][start:stop] = verdicts

    rows: dict[str, dict[str, Any]] = {}
    for c, n in sizes.items():
        name = f"{d.name}-{c}"
        path = out / f"{name}.npz"
        with path.open("xb") as stream:
            np.savez(stream, **arrays[c])
        rows[name] = dict(
            reps=n,
            seed_sha256=seed(stage, d),
            tasks_sha256=sha256("".join(f"{t}\n" for t in panel.tasks).encode()).hexdigest(),
            pass_rate=float(panel.pass_rate),
            disagreement=float(panel.differ),
            draw_sha256=fingerprints[c].hexdigest(),
            file_sha256=digest(path),
            verified_full=full,
        )
    return rows


def generate(stage: str, out: Path, jobs: int) -> None:
    if stage not in ("dev", "confirm") or jobs <= 0:
        raise ValueError("expected dev or confirm and a positive worker count")
    out.mkdir(exist_ok=False, parents=True)
    panels = _panels()
    create = partial(generate_design, stage=stage, out=out)
    with ProcessPoolExecutor(max_workers=min(jobs, len(panels))) as pool:
        rows = {key: row for result in pool.map(create, panels) for key, row in result.items()}
    sources = {
        name: digest(Path(__file__).parent / name)
        for name in (
            "sparse_arrays.py",
            "tuned_history.py",
            "tuned/fast_validator.py",
            "tuned/competitor.py",
            "tuned/worlds.py",
        )
    }
    write(
        out / "manifest.json",
        dict(
            version=VERSION,
            stage=stage,
            comparator=COMPARATOR,
            horizon=HORIZON,
            historical_commit=COMMIT,
            input_inventory_sha256=DIGEST,
            rng="PCG64 float64, big-endian seed integer, shared within each design",
            packages={
                name: import_module(name).__version__ for name in ("numpy", "scipy", "agentstats")
            },
            sources=sources,
            scenarios=rows,
        ),
    )


def verify(out: Path, stage: str) -> int:
    manifest = read(out / "manifest.json")
    rows = manifest["scenarios"]
    if (
        manifest["version"] != VERSION
        or manifest["stage"] != stage
        or manifest["comparator"] != COMPARATOR
        or manifest["packages"]["agentstats"] != "0.14.0"
        or manifest["horizon"] != HORIZON
        or manifest["historical_commit"] != COMMIT
        or manifest["input_inventory_sha256"] != DIGEST
        or set(rows) != {f"{d.name}-{c}" for d in DESIGNS for c in CONDITIONS}
    ):
        raise ValueError("unexpected benchmark or incomplete grid")
    total = 0
    for d, c in product(DESIGNS, CONDITIONS):
        name = f"{d.name}-{c}"
        item = rows[name]
        if (
            item["seed_sha256"] != seed(stage, d)
            or item["reps"] != reps(stage, c)
            or item["verified_full"] != (_CHECK if stage == "confirm" else 0)
            or digest(out / f"{name}.npz") != item["file_sha256"]
        ):
            raise ValueError(f"invalid seed, count, parity check or checksum in {name}")
        total += item["reps"]
    return total


def audit_design(item: tuple[Design, History], *, stage: str, out: Path, count: int) -> int:
    """Regenerate the midpoint of each equal-size block, regardless of outcomes."""
    d, panel = item
    table = _table(panel)
    gate = Gate()
    np = import_module("numpy")
    flip = float(2 * d.margin / panel.pass_rate)
    for c in CONDITIONS:
        rng = _batch_stream(d, stage)
        n = reps(stage, c)
        if not 1 <= count <= n:
            raise ValueError("audit count must fit each condition")
        name = f"{d.name}-{c}"
        with np.load(out / f"{name}.npz", allow_pickle=False) as data:
            arrays = {key: data[key] for key in data.files}
        previous = 0
        for j in range(count):
            idx = ((2 * j + 1) * n) // (2 * count)
            rng.bit_generator.advance((idx - previous) * HORIZON * (d.tasks + 3))
            previous = idx + 1
            u = rng.random((1, HORIZON, d.tasks + 3))
            old, new = labels(table, u, flip, c)
            for key, values in _counts(old, new).items():
                if not np.array_equal(values[0], arrays[key][idx]):
                    raise ValueError(f"draw mismatch for {name} at index {idx}")
            if reference(gate, old[0, :10], new[0, :10], d.margin) != arrays["comparator"][idx]:
                raise ValueError(f"gate mismatch for {name} at index {idx}")
    return count * len(CONDITIONS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    audit = sub.add_parser("audit")
    audit.add_argument("--count", type=int, default=250, help="Installed checks per condition")
    for cmd in (gen, audit):
        cmd.add_argument("--jobs", type=int, default=1)
    for cmd in (gen, audit, sub.add_parser("verify")):
        cmd.add_argument("--out", type=Path, required=True)
        cmd.add_argument("--stage", choices=("dev", "confirm"), required=True)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            generate(args.stage, args.out, args.jobs)
        print(f"{verify(args.out, args.stage)} paired draws verified in {args.out}")
        if args.command == "audit":
            check = partial(audit_design, stage=args.stage, out=args.out, count=args.count)
            with ProcessPoolExecutor(max_workers=min(args.jobs, len(DESIGNS))) as pool:
                print(sum(pool.map(check, _panels())), "installed gate decisions matched")
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
