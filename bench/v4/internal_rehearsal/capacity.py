"""Size a future replay using only deterministic, non-scoring engineering fixtures."""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from bench import ledger_study as ledger
from bench.low_study import Job
from bench.night_eval_stats import Row
from bench.v4 import confirmation, draw
from bench.v4.assurance97 import exact, terminal
from bench.v4.coordinator import require
from bench.v4.reports import archive

DOMAIN = "arci-internal-rehearsal/capacity/1"


def layout(root: Path) -> dict[str, Job]:
    """Compare all coordinates but never dispatch a job with a confirmation salt."""
    key = ledger.digest([DOMAIN, "layout-only"])
    fixtures: dict[str, Job] = {}
    count = 0
    seen: set[str] = set()
    for job, shard in zip(confirmation.jobs(root, key), archive.schedule(key), strict=True):
        require(
            (job.section, job.path.name, bytes.fromhex(job.seed)) == shard
            and job.count == archive.RUNS
            and job.seed not in seen,
            "changed confirmation layout",
        )
        seen.add(job.seed)
        count += 1
        if job.section not in fixtures:
            fixtures[job.section] = replace(
                job,
                seed=ledger.digest([DOMAIN, "fixture", job.section]),
                path=root / (job.section + ".fixture"),
            )
    require(
        count == archive.FILES and count * archive.RUNS == confirmation.TOTAL, "incomplete layout"
    )
    require(not (seen & {job.seed for job in fixtures.values()}), "fixture overlaps schedule")
    return fixtures


def generate(job: Job) -> bytes:
    require(job.seed == ledger.digest([DOMAIN, "fixture", job.section]), "non-fixture seed")
    body = draw.generate((job.spec, int(job.seed, 16), job.count, terminal.VARIANT)).tobytes()
    salt = bytes.fromhex(job.seed)
    return salt + sha256(salt + body).digest() + body


def widest() -> float:
    """Measure one full 2,000 x 508 projection block. Retain no score."""
    np = import_module("numpy")
    cells = confirmation.roster()["other"]
    require(len(cells) == 508, "unexpected cohort")
    tape = np.full((ledger.BLOCK, len(cells), draw.WIDTH), 2, np.uint8)
    tape[:, :, 0] = 41
    tape[:, :, 9:69] = 11
    tape[:, :, 21:33] = 12
    tape[:, :, 33:45] = 10
    tape[:, :, 69] = 5
    order = np.stack([np.roll(np.arange(len(cells)), j) for j in range(len(tape))])
    start = perf_counter()
    cohort = confirmation.Cohort("other", cells)
    cohort.add(tape, order)
    elapsed = perf_counter() - start
    require(sum(cohort.routes.values()) == ledger.BLOCK * len(cells), "incomplete projection")
    return elapsed


def run(root: Path) -> Row:
    jobs = layout(root)
    terminal.check_policy()
    key = ledger.digest([DOMAIN, "scalar"])
    elapsed: Row = {}
    fingerprints: list[str] = []
    generation = scalar = 0.0
    comparisons = 0
    for name, width, streams in archive.COHORTS:
        job = jobs[name]
        count = width * (streams // archive.RUNS)
        start = perf_counter()
        ledger.write_new(job.path, generate(job))
        raw = confirmation.read_checkpoint(job)
        require(len(raw) == archive.LENGTH, "wrong fixture size")
        # Match the two regenerations in verification and observation.
        for _ in range(2):
            require(generate(job) == raw, "fixture regeneration differs")
        seconds = (perf_counter() - start) / 3
        start = perf_counter()
        stamp, checks = exact.inspect(exact.from_tape(key, job, raw))
        audit = perf_counter() - start
        fingerprints.append(sha256(raw + stamp).hexdigest())
        comparisons += checks
        elapsed[name] = dict(shards=count, seconds_per_generation=seconds, scalar_seconds=audit)
        generation += count * seconds
        scalar += count * audit
    require(comparisons == 6 * 8 * 24, "short exact rehearsal")
    block = widest()
    projection = confirmation.TOTAL * block / (ledger.BLOCK * 508)
    peak_kib = None
    if sys.platform == "linux":
        resource = import_module("resource")
        peak_kib = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return dict(
        domain=DOMAIN,
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
        fixture_digest=ledger.digest(fingerprints),
        fixture_shards=len(jobs),
        schedule_shards=archive.FILES,
        comparisons=comparisons,
        single_archive_bytes=archive.FILES * archive.LENGTH,
        timings=elapsed,
        projection_block_seconds=block,
        fixture_peak_rss_kib=peak_kib,
        serial_hours=dict(
            single_generation=generation / 3600,
            scalar_audit=scalar / 3600,
            one_projection=projection / 3600,
            modeled_subtotal=(3 * generation + 2 * projection + scalar) / 3600,
        ),
        scope="One fixture per cohort. Excludes full storage I/O, reporting and custody overhead.",
    )


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        print(json.dumps(run(Path(temp).resolve()), allow_nan=False, sort_keys=True))
