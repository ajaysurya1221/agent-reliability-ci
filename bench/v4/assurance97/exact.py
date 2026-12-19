"""Read-only, hash-selected scalar audit of the witnessed Bellman-5 confirmation.

Use an immutable snapshot and the externally checked lock, beacon and complete
archive digest. This audit neither produces confirmation tapes nor authorizes
release. See EXACT.md for the independent custody and failure rules.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from heapq import nsmallest
from importlib import import_module
from itertools import islice
from pathlib import Path
from typing import Any, NamedTuple

from bench import ledger_policy, v21
from bench.frontier import online
from bench.ledger_policy import ERROR, INC, Outcome
from bench.low_study import Job
from bench.sparse_arrays import Design
from bench.v4 import confirmation, draw, scalar
from bench.v4.assurance97 import terminal
from bench.v4.reports import archive
from bench.v4.reports.archive import require

DOMAIN = "arci-bellman-5/observer-exact/1"
TAKE = 8
DEADLINES = range(9, 21)
ROUTES: tuple[tuple[scalar.Route, int], ...] = (("direct", 21), ("local", 33))


class Sample(NamedTuple):
    job: Job
    records: tuple[tuple[int, bytes], ...]


def indices(seed: str, job: Job) -> tuple[int, ...]:
    """Lowest eight (digest, row) pairs. Return indices in regeneration order."""
    archive.hex64(seed)
    require(job.count >= TAKE, "short sample population")
    prefix = archive.encode([DOMAIN, seed, job.section, job.index, job.offset])[:-1] + b","
    state = sha256(prefix)

    def rank(i: int) -> tuple[bytes, int]:
        h = state.copy()
        h.update(f"{i}]".encode("ascii"))
        return h.digest(), i

    return tuple(sorted(nsmallest(TAKE, range(job.count), key=rank)))


def from_tape(seed: str, job: Job, raw: bytes) -> Sample:
    """Take the selected rows from the exact bytes covered by the external pin."""
    salt = bytes.fromhex(job.seed)
    require(
        len(raw) == 64 + 70 * job.count
        and len(salt) == 32
        and raw[:32] == salt
        and raw[32:64] == sha256(salt + raw[64:]).digest(),
        f"wrong checkpoint identity or checksum {job.path}",
    )
    records = tuple((i, raw[64 + 70 * i : 64 + 70 * (i + 1)]) for i in indices(seed, job))
    return Sample(job, records)


def _pairs(
    d: Design, old: Any, new: Any, masks: tuple[Any, Any] | None, i: int
) -> list[scalar.Row]:
    """Reconstruct missing arms independently of draw.pairs and the float path."""
    rows: list[scalar.Row] = []
    for t in range(20):
        rows.append(
            [
                (
                    None if masks is not None and masks[0][i, t, k] else int(old[i, t, k]),
                    None if masks is not None and masks[1][i, t, k] else int(new[i, t, k]),
                )
                for k in range(d.tasks)
            ]
        )
    return rows


def _settlement(outcome: Outcome, cap: int, where: str) -> None:
    # The minimum opening credit for an admissible deadline, including discovery.
    opening = max(0, 1 + 2 * cap - 20)
    after = min(opening if outcome.code == ERROR else 60, opening + 20 - outcome.launches)
    if not 3 <= outcome.launches <= 1 + 2 * cap or outcome.settle(opening) != after:
        raise terminal.ExactnessVeto(f"ledger mismatch {where} cap {cap}")


def check_row(d: Design, rows: Sequence[scalar.Row], record: bytes, where: str) -> int:
    """Check prior, observable bits, direct and local routes using integer products."""
    require(len(rows) == 20 and len(record) == 70, "malformed audit row")
    natural = ledger_policy.prefix(d, rows, balance=60)
    if natural != (record[0], record[1]):
        raise terminal.ExactnessVeto(f"legacy Apex mismatch {where}")
    stop = natural.launches // 2
    missing = sum(x is None for row in rows[:stop] for pair in row for x in pair)
    failed = missing * v21.ERROR_DENOMINATOR > 2 * d.tasks * stop
    bit = online.observable(d, rows[:2])
    stable = bit and all(a == b for (a, _), (b, _) in zip(rows[0], rows[1], strict=True))
    if record[69] != int(bit) + 2 * int(failed) + 4 * int(stable):
        raise terminal.ExactnessVeto(f"history or missingness bit mismatch {where}")
    # Legacy Apex can report BLOCK on the same pair as excessive missingness.
    # The candidate must give ERROR priority at that stop, never before it.
    prior = scalar.run(d, rows, 20, "prior", terminal.VARIANT)
    if prior != (natural.launches, ERROR if failed else natural.code):
        raise terminal.ExactnessVeto(f"prior mismatch {where}")
    comparisons = 0
    for cap in DEADLINES:
        clipped = Outcome(1 + 2 * cap, INC) if stop > cap else prior
        _settlement(clipped, cap, where)
        for route, start in ROUTES:
            answer = scalar.run(d, rows, cap, route, terminal.VARIANT)
            rounds, code = divmod(record[start + cap - 9], 5)
            if answer != (1 + 2 * rounds, code):
                raise terminal.ExactnessVeto(
                    f"{where} {route} cap {cap} expected {answer}, tape {(1 + 2 * rounds, code)}"
                )
            _settlement(answer, cap, where)
            comparisons += 1
    return comparisons


def inspect(sample: Sample) -> tuple[bytes, int]:
    """Regenerate in the original batch sizes, consuming even unsampled draws."""
    job, records = sample
    rng = import_module("numpy").random.default_rng(int(job.seed, 16))
    spec = job.spec
    name = "oof-" + spec["population"] if "family" in spec else spec["source"]
    d = Design(name, spec["n"], spec["m"])
    require(len(records) == len(dict(records)) == TAKE, "bad row sample")
    seen = 0
    checks = 0
    digest = sha256(bytes.fromhex(job.seed))
    for start in range(0, job.count, 2000):
        size = min(job.count - start, 2000)
        old, new, masks = draw.sample(spec, d, rng, size)
        for i, record in records:
            if start <= i < start + size:
                rows = _pairs(d, old, new, masks, i - start)
                where = f"{job.section}/{job.index}/{job.offset}/{i}"
                checks += check_row(d, rows, record, where)
                digest.update(i.to_bytes(4, "big") + record)
                seen += 1
        del old, new, masks
    require(seen == TAKE and checks == TAKE * 24, "incomplete scalar audit")
    return digest.digest(), checks


def _results(samples: Iterator[Sample], workers: int) -> Iterator[tuple[bytes, int]]:
    if workers == 1:
        yield from map(inspect, samples)
        return
    with ProcessPoolExecutor(max_workers=workers) as pool:
        while batch := list(islice(samples, 4 * workers)):
            yield from pool.map(inspect, batch)


def audit(
    *,
    snapshot: Path,
    lock: Path,
    registration: str,
    number: int,
    randomness: str,
    tape_sha256: str,
    workers: int = 1,
) -> dict[str, str | int]:
    """Return a receipt only if the entire expected population was inspected."""
    require(type(workers) is int and workers > 0, "invalid worker count")
    archive.hex64(tape_sha256)
    seed = archive.reviewed_seed(lock, registration, number, randomness)
    shards = list(archive.schedule(seed))
    require(len(shards) == archive.FILES == 13344, "bad shard count")
    before = archive.inventory(snapshot, shards)
    require(archive.tape_digest(snapshot, seed) == tape_sha256, "external tape digest mismatch")
    require(terminal.check() == 30_816, "terminal coverage")
    witness = sha256()

    def samples() -> Iterator[Sample]:
        for job, expected in zip(confirmation.jobs(snapshot, seed), shards, strict=True):
            require(
                job.path == snapshot / expected.section / expected.name
                and bytes.fromhex(job.seed) == expected.salt
                and job.count == 10_000
                and job.finalists == ("bellman-5",),
                "observer schedule mismatch",
            )
            raw = archive.read_file(job.path, before[job.path])
            witness.update(raw)
            yield from_tape(seed, job, raw)

    evidence = sha256(archive.encode([DOMAIN, seed, tape_sha256]))
    count = checks = 0
    for digest, n in _results(samples(), workers):
        evidence.update(digest)
        count += 1
        checks += n
    require(count == 13_344 and checks == 2_562_048, "incomplete exactness audit")
    require(witness.hexdigest() == tape_sha256, "audited bytes changed")
    require(archive.inventory(snapshot, shards) == before, "snapshot changed during audit")
    require(
        archive.reviewed_seed(lock, registration, number, randomness) == seed,
        "changed registration",
    )
    terminal.check_policy()
    return dict(
        domain=DOMAIN,
        registration=registration,
        round=number,
        seed=seed,
        tape_sha256=tape_sha256,
        rows_sha256=evidence.hexdigest(),
        block_sha256=terminal.BLOCK_SHA256,
        shards=count,
        rows=count * TAKE,
        comparisons=checks,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--registration", required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--randomness", required=True)
    parser.add_argument(
        "--tape-sha256", required=True, help="externally authenticated archive digest"
    )
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        result = audit(
            snapshot=args.snapshot,
            lock=args.lock,
            registration=args.registration,
            number=args.round,
            randomness=args.randomness,
            tape_sha256=args.tape_sha256,
            workers=args.workers,
        )
    except ArithmeticError as exc:
        print("Scalar audit failed.", exc, file=sys.stderr)
        return 4
    except (OSError, ValueError, TypeError, LookupError, RuntimeError, ImportError) as exc:
        print("Audit evidence refused.", exc, file=sys.stderr)
        return 3
    print(archive.encode(result).decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
