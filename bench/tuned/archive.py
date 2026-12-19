"""Shared draws, local and external results. Only the local worker imports ARCI."""

from __future__ import annotations

import gzip
import json
from collections.abc import Callable, Generator, Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from functools import cached_property
from hashlib import file_digest, sha256
from pathlib import Path
from typing import Any

from bench.tuned.worlds import Round, Sample, Scenario, World, primary, reference

VERSION = "arci-tuned-study/1"


def dump(x: object) -> bytes:
    return json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def write(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, sort_keys=True, allow_nan=False, indent=2)
        file.write("\n")


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_bytes())


@contextmanager
def output(path: Path) -> Generator[gzip.GzipFile]:
    """A deterministic gzip header keeps independent reruns byte comparable."""
    with (
        path.open("xb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=1, mtime=0) as stream,
    ):
        yield stream


@dataclass(frozen=True)
class Job:
    stage: str
    name: str
    reps: int
    methods: dict[str, int]

    @cached_property
    def scenario(self) -> Scenario:
        return next(s for s in primary() + reference() if s.name == self.name)

    @property
    def cap(self) -> int:
        return max(self.scenario.cap, *self.methods.values())


def load_jobs(path: Path) -> list[Job]:
    manifest = read(path / "manifest.json")
    if manifest["version"] != VERSION:
        raise ValueError("unknown study version")
    jobs = [Job(**job) for job in manifest["jobs"]]
    expected = {s.name for s in primary() + reference()}
    if len(set(j.name for j in jobs) & expected) != len(jobs):
        raise ValueError("unknown or repeated scenario")
    if manifest.get("lock_sha256"):
        path_lock = path / "lock.json"
        lock = read(path_lock)
        if (
            digest(path_lock) != manifest["lock_sha256"]
            or lock["dev_sha256"] != manifest["dev_sha256"]
            or lock["infeasible"]
        ):
            raise ValueError("development lock mismatch")
        caps = {tuple(map(int, entry.split(":"))) for entry in lock["caps"]}
        for job in jobs:
            s = job.scenario
            if (
                len(job.methods) != 1
                or job.stage != "confirm"
                or any(
                    (s.tasks, int(s.margin * 100), k) not in caps or name != f"{lock['policy']}@{k}"
                    for name, k in job.methods.items()
                )
            ):
                raise ValueError("confirmation jobs differ from lock")
    return jobs


def run_jobs(
    func: Callable[[tuple[Job, Path]], None], jobs: list[Job], out: Path, workers: int
) -> None:
    out.mkdir(parents=True, exist_ok=False)
    if workers == 1:
        for j in jobs:
            func((j, out))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            list(pool.map(func, ((j, out) for j in jobs)))


def local(item: tuple[Job, Path]) -> None:
    from bench.tuned.policies import evaluate

    job, path = item
    world = World(job.scenario)
    cap = job.cap
    with output(path / (job.name + ".jsonl.gz")) as out:
        for i in range(job.reps):
            sample = world.draw(job.stage, i, cap)
            key = sha256(dump([job.stage, job.name, i, sample])).hexdigest()
            answers = evaluate(world.scenario, sample, job.methods)
            out.write(dump([i, key, sample, answers]) + b"\n")


def table_digests(jobs: list[Job]) -> dict[str, str]:
    from bench.tuned_policy import precompute

    return {
        f"{j.scenario.tasks}:{j.scenario.margin}:{k}": precompute(
            j.scenario.tasks, j.scenario.margin, k
        ).digest()
        for j in jobs
        for method, k in j.methods.items()
        if method.startswith("C@")
    }


def run(jobs: list[Job], out: Path, workers: int, lock_bytes: bytes | None = None) -> None:
    tables = table_digests(jobs)
    run_jobs(local, jobs, out, workers)
    if lock_bytes:
        (out / "lock.json").write_bytes(lock_bytes)
    checksums = {j.name: digest(out / (j.name + ".jsonl.gz")) for j in jobs}
    write(
        out / "manifest.json",
        dict(
            version=VERSION,
            policy_tables=tables,
            lock_sha256=sha256(lock_bytes).hexdigest() if lock_bytes else None,
            dev_sha256=json.loads(lock_bytes)["dev_sha256"] if lock_bytes else None,
            jobs=[asdict(j) for j in jobs],
            checksums=checksums,
        ),
    )


def records(root: Path, job: Job) -> Iterator[tuple[int, str, Sample, dict[str, tuple[str, int]]]]:
    path = root / (job.name + ".jsonl.gz")
    if digest(path) != read(root / "manifest.json")["checksums"][job.name]:
        raise ValueError("draw archive checksum mismatch")
    cap = job.cap
    n = job.scenario.tasks
    expected = 5 if job.scenario.family in ("as-default", "drift") else 0
    with gzip.open(path, "rb") as rows:
        total = 0
        for i, row in enumerate(rows):
            total += 1
            idx, key, raw, answers = json.loads(row)
            if (
                i >= job.reps
                or idx != i
                or key != sha256(dump([job.stage, job.name, i, raw])).hexdigest()
            ):
                raise ValueError("mismatched draw hash or replicate index")
            sample = Sample(tuple(Round(*r) for r in raw[0]), tuple(raw[1]))
            if len(sample.committed) != expected or any(
                len(x) != n or set(x) - set("01") for x in sample.committed
            ):
                raise ValueError("invalid stored baseline")
            if len(sample.rounds) != cap or set(answers) != set(job.methods):
                raise ValueError("missing rounds or local procedure")
            if any(len(x) != n or set(x) - set("01?") for pair in sample.rounds for x in pair):
                raise ValueError("invalid draw matrix")
            yield idx, key, sample, answers
        if total != job.reps:
            raise ValueError("incomplete draw archive")
