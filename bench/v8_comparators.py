"""Independent v8 comparator precomputation. New RNG domain, no v8 policy access."""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any, NamedTuple

from bench.centered_compare import CLINC_SHA256, REGISTRATION, stop, transfer, validate
from bench.centered_dev import SETS, panels
from bench.centered_paths import paths, tables
from bench.centered_worlds import (
    POWER,
    Result,
    agentstats,
    draw,
    independent,
    panel_array,
    seed,
    tango,
)
from bench.sparse_arrays import Design
from bench.tuned.archive import digest, dump, read, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned_history import COMMIT, DIGEST, History
from bench.v8_calibration import NOISE, calibrated

ROOT = Path(__file__).parent
PROTOCOL = ROOT / "v8_protocol.json"
VERSION = "arci-v8-blind-01"
REPS = 100_000
BATCH = 2_000
METHODS = ("v7", "K10", "K7", "Tango", "Tango10")
SOURCES = ("oa-tool", "an-tool")
EXTRA = ("clinc", "oa-tool-from201", "an-tool-from201", "oa-tool-from401", "an-tool-from401")
STAGES = ("confirm", "transfer", "boundary")
FILES = (
    "v8_comparators.py",
    "v8_calibration.py",
    "v8_calibration.json",
    "centered_worlds.py",
    "centered_paths.py",
    "centered_compare.py",
    "tuned/fast_validator.py",
    "tuned/competitor.py",
)


class Job(NamedTuple):
    stage: str
    d: Design
    shape: str

    @property
    def name(self) -> str:
        return f"{self.stage}-{self.d.name}-{self.shape}"

    @property
    def key(self) -> str:
        return f"{self.d.tasks}:{self.d.points}"

    @property
    def stream(self) -> int:
        return seed(self.d, self.shape, VERSION + "-" + self.stage)


def jobs(stage: str) -> list[Job]:
    if stage == "boundary":
        return [
            Job(stage, Design("independent", n, m), str(noise))
            for (n, m), noise in product(SETS, NOISE)
        ]
    if stage not in STAGES:
        raise ValueError("unknown v8 stage")
    return [
        Job(stage, Design(c, n, m), s)
        for (n, m), c, s in product(SETS, SOURCES if stage == "confirm" else EXTRA, POWER)
        if not (n == 200 and c.endswith("from401"))
    ]


def protocol() -> dict[str, Any]:
    return dict(
        version=VERSION,
        commit=COMMIT,
        history=DIGEST,
        clinc=CLINC_SHA256,
        reference=REGISTRATION,
        methods=list(METHODS),
        agentstats=COMPARATOR,
        versions={p: import_module(p).__version__ for p in ("numpy", "scipy", "agentstats")},
        seeds={j.name: f"{j.stream:032x}" for stage in STAGES for j in jobs(stage)},
        code_lf_sha256={
            name: sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in FILES
        },
        reps=REPS,
        batch=BATCH,
        target=POWER,
        primary="Equal weight across 8 designs per endpoint. Unresolved counts as a miss.",
        bounds="Subtract sqrt(2 log(9/.025) / n) from each paired gain and add 38 "
        "sqrt(log(96/.025)/(2 n)) to each mean cost.",
        preview="Four positive K10 lower bounds, pooled positive v7 lower bound, no "
        "endpoint loss over 1pp vs v7, 96 cost upper bounds <=20, maximum <=41.",
        leadership="Preview and four positive raw Tango lower bounds. Tango10 is a "
        "secondary hard-cap calibration.",
        boundary="Two noise levels, all four registrations. Diagnose each side with "
        "exact one-sided simultaneous 95% binomial bounds over 16 rates per method.",
        goals=dict(pooled_correct=0.96, pooled_mean=13),
        purpose="Fresh simulation streams conditional on previously inspected panels. "
        "No field claim.",
    )


def pin() -> str:
    expected = protocol()
    if expected != read(PROTOCOL):
        raise ValueError("comparator registration differs")
    return sha256(dump(expected)).hexdigest()


def batches(job: Job, sources: dict[str, History]) -> Iterator[tuple[Any, Any]]:
    rng = import_module("numpy").random.default_rng(job.stream)
    d = job.d
    panel = None if job.stage == "boundary" else panel_array(sources[d.cell].subset(d.tasks))
    for _ in range(REPS // BATCH):
        if panel is None:
            yield independent(d, int(job.shape), rng, BATCH)
        else:
            yield draw(d, job.shape, panel, rng, BATCH)


def blind(job: Job, *, sources: dict[str, History], folder: Path, locked: str) -> str:
    np = import_module("numpy")
    out = folder / (job.name + ".npz")
    receipt = out.with_suffix(".json")
    if receipt.exists():
        meta = read(receipt)
        if (
            meta["sha256"] != digest(out)
            or meta["registration"] != locked
            or meta["cell"] != job.name
        ):
            raise ValueError("unrecognized existing checkpoint")
        return job.name
    gate = Gate()
    lock = read(ROOT / "centered_lock.json")
    validate(lock)
    d = job.d
    policy = lock["policies"][job.key]
    if tables(d.tasks, d.points, "stable").digest != policy["policy_sha256"]:
        raise ValueError("v7 registration differs")
    multiplier = read(ROOT / "v8_calibration.json")["design"][job.key]["multiplier"]
    output = np.empty((len(METHODS), 2, REPS), dtype=np.int8)
    check = 0
    h = sha256()
    for i, (a, b) in enumerate(batches(job, sources)):
        h.update(a | (b.astype(np.uint8) << 1))
        loss = (a & ~b).sum(2, dtype=np.int32)
        gain = (b & ~a).sum(2, dtype=np.int32)
        ref, count = paths(d, "stable", a, b, checks=1)
        check += count
        step = Result(ref.verdict, ref.launches)
        res = (
            stop(step, policy["stop_after"]),
            agentstats(d, a, b, gate, 10, checks=int(i % 10 == 0), full=i == 0),
            agentstats(d, a, b, gate, 7, checks=int(i % 10 == 0), full=i == 0),
            tango(d, loss, gain),
            calibrated(d, loss, gain, multiplier),
        )
        for k, r in enumerate(res):
            output[k, 0, i * BATCH : (i + 1) * BATCH] = r.verdict
            output[k, 1, i * BATCH : (i + 1) * BATCH] = r.launches
    if (
        not np.isin(output[:, 0], (-1, 0, 1)).all()
        or output[:, 1].min() < 1
        or output[:, 1].max() > 41
    ):
        raise ValueError("invalid comparator results")
    with out.open("xb") as stream:
        np.savez(stream, output=output)
    write(
        receipt,
        dict(
            cell=job.name,
            registration=locked,
            sha256=digest(out),
            draw_sha256=h.hexdigest(),
            v7_checks=check,
            agentstats_checks_per_k=5,
        ),
    )
    return job.name


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--register", action="store_true")
    args = parser.parse_args()
    if args.register:
        write(PROTOCOL, protocol())
    fingerprint = pin()
    args.folder.mkdir(parents=True, exist_ok=True)
    sources = panels() | transfer()
    work = [j for stage in STAGES for j in jobs(stage)]
    fn = partial(blind, sources=sources, folder=args.folder, locked=fingerprint)
    print("registered", fingerprint, flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i, name in enumerate(pool.map(fn, work), 1):
            print(i, name, flush=True)
    if pin() != fingerprint:
        raise ValueError("comparator registration changed")


if __name__ == "__main__":
    main()
