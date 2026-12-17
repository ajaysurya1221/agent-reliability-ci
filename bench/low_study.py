"""Offline staged selection and confirmation. See LOW_PROTOCOL.md.

Trial data never participate in selection. Registration and computation are
offline. Publish each registration before its public randomness is available,
and verify drand provenance separately. Command exit 3 means invalid evidence,
4 means a completed confirmation missed one or more gates.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import zlib
from collections.abc import Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module
from itertools import islice
from pathlib import Path
from typing import Any

from bench import apex_eval, ledger_bounds, low_audit, low_draw, low_replay, low_stats
from bench import ledger_study as ls
from bench.night_eval_stats import Row

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VERSION = "low-disagreement/1"
SHARD = 10_000
COUNTS = dict(ls.COUNTS, low=60000, boundary=200000)
STAGES = {
    "trial": dict.fromkeys(COUNTS, 3),
    "selection": dict(stress=1000, historical=4000, other=1000, outside=16, low=2000, boundary=16),
    "confirmation": COUNTS,
}
EXTRA = (
    "LOW_PROTOCOL.md",
    "low_tables.bin",
    "low_calibration.json",
    "ledger_bounds.py",
    "ledger_results.py",
    "ledger_beacon.json",
    "ledger_registration.json",
    "apex_limits.py",
    "margin_information.py",
)


def roster() -> dict[str, list[Row]]:
    groups = ls.roster(False)
    diffuse = [
        r
        for r in groups["outside"]
        if r["family"] == "loss_curve" and r["population"] in ("D", "B") and r["quarters"] == 4
    ]
    if len(diffuse) != 8:
        raise ValueError("unexpected boundary roster")
    groups["boundary"] = diffuse + [
        dict(r, family="concentrated_boundary", key="concentrated_boundary/" + r["key"])
        for r in diffuse
    ]
    return groups


def _unique(items: list[tuple[str, Any]]) -> Row:
    obj = dict(items)
    if len(items) != len(obj):
        raise ValueError("duplicate JSON key")
    return obj


def _read(path: Path) -> Row:
    if path.is_symlink():
        raise ValueError("redirected study file")
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    value = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    # Keep NaN and infinities out of comparisons, including unused fields.
    ls.encode(value)
    return value


def _path(stage: str, file: str) -> Path:
    if stage not in ("selection", "confirmation"):
        raise ValueError("no registration for this stage")
    prefix = "low_selection" if stage == "selection" else "low"
    return HERE / f"{prefix}_{file}.json"


def _pins(parent: Row) -> Row:
    pins = parent["inputs"].copy()
    paths = [HERE / f for f in EXTRA]
    paths.extend(p for p in sorted(HERE.glob("low_*.py")) if p.name != "low_dev.py")
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing or redirected study input {path.name}")
        raw = path.read_bytes()
        if path.suffix != ".bin":
            raw = raw.replace(b"\r\n", b"\n")
        pins["bench/" + path.name] = sha256(raw).hexdigest()
    return pins


def _envelope(doc: Row, seed: str, tape_hash: str) -> Row:
    if not re.fullmatch("[0-9a-f]{64}", tape_hash):
        raise ValueError("invalid tape digest")
    p = doc["protocol"]
    return dict(
        registration=doc["registration"],
        seed=seed,
        tapes=tape_hash,
        policy=p["policy"],
        trial=p["trial"],
        live_authorized=False,
        eligible_for_ci=False,
    )


def _selection(number: int) -> tuple[str, str]:
    """Recompute the choice before the second registration and at every replay."""
    doc, seed = identity("selection")
    if number <= doc["protocol"]["round"]:
        raise ValueError("confirmation requires a later round than selection")
    item = _read(HERE / "low_selection.json.gz")
    envelope = _envelope(doc, seed, item["tapes"])
    if set(item) != set(envelope) | {"selected", "results"} or ls.encode(
        {k: item[k] for k in envelope}
    ) != ls.encode(envelope):
        raise ValueError("wrong selection identity")
    results = item["results"]
    if set(results) != set(doc["protocol"]["finalists"]):
        raise ValueError("wrong selection finalists")
    # Canonical JSON sorts object keys. Restore the registered order before
    # replaying selection, including any deterministic tie breaker.
    results = {name: results[name] for name in doc["protocol"]["finalists"]}
    grid = roster()
    for summary in results.values():
        if low_audit.validate_results(summary, grid, STAGES["selection"]) != low_stats.check(
            summary
        ):
            raise ValueError("selection arithmetic mismatch")
    winner = import_module("bench.low_select").select(results)
    if winner not in results or winner != item["selected"]:
        raise ValueError("selection winner mismatch")
    return winner, ls.digest(item)


def register(number: int, stage: str) -> Row:
    trial = stage == "trial"
    if stage not in STAGES or type(number) is not int or (number != 0 if trial else number <= 0):
        raise ValueError("trial needs round zero, registered stages need a positive round")
    legacy, _ = ls.identity(False)
    if legacy["registration"] != ledger_bounds.REGISTRATION:
        raise ValueError("legacy study changed")
    parent = legacy["protocol"]
    if not trial and number <= parent["round"]:
        raise ValueError("use fresh randomness after the ledger study")
    selection = None
    chooser = import_module("bench.low_select")
    if stage == "confirmation":
        winner, selection = _selection(number)
        names = [winner]
        policy = chooser.policy(winner)
    else:
        names = list(chooser.FINALISTS)
        policy = ls.digest(names)
    if (
        not names
        or not all(type(k) is str and k for k in names)
        or len(set(names)) != len(names)
        or not re.fullmatch("[0-9a-f]{64}", policy)
    ):
        raise ValueError("invalid finalist identity")
    grid = roster()
    counts = STAGES[stage].copy()
    p = dict(
        version=VERSION,
        domain=f"{VERSION}/{stage}",
        stage=stage,
        trial=trial,
        round=number,
        source=apex_eval.SOURCE,
        ledger=legacy["registration"],
        gate=parent["gate"],
        capacity=60,
        opening=0,
        counts=counts,
        block=ls.BLOCK,
        shard=SHARD,
        finalists=names,
        selection=selection,
        policy=policy,
        inputs=_pins(parent),
        panels=parent["panels"],
        runtime=parent["runtime"],
        roster=ls.digest(grid),
        draws=sum(len(v) * counts[k] for k, v in grid.items()),
        live_authorized=False,
        eligible_for_ci=False,
    )
    return dict(protocol=p, registration=ls.digest(p))


def identity(stage: str) -> tuple[Row, str]:
    if stage == "trial":
        doc = register(0, stage)
        return doc, ls.digest(["low-trial-only", doc["registration"]])
    doc = _read(_path(stage, "registration"))
    number = doc["protocol"]["round"]
    if ls.encode(register(number, stage)) != ls.encode(doc):
        raise ValueError("registration and current inputs differ")
    beacon = _read(_path(stage, "beacon"))
    if (
        type(beacon["round"]) is not int
        or beacon["round"] != number
        or beacon["registration"] != doc["registration"]
        or not re.fullmatch("[0-9a-f]{192}", beacon["signature"])
        or sha256(bytes.fromhex(beacon["signature"])).hexdigest() != beacon["randomness"]
    ):
        raise ValueError("wrong beacon or registration")
    if (
        stage == "confirmation"
        and beacon["randomness"] == _read(_path("selection", "beacon"))["randomness"]
    ):
        raise ValueError("reused selection randomness")
    return doc, apex_eval.derive(doc["registration"], beacon["randomness"])


@dataclass(frozen=True)
class Job(ls.Job):
    finalists: tuple[str, ...]


def jobs(doc: Row, seed: str, root: Path) -> Iterator[Job]:
    p = doc["protocol"]
    grid = roster()
    if ls.digest(grid) != p["roster"]:
        raise ValueError("roster changed")
    for name, cells in grid.items():
        size = p["counts"][name]
        for offset in range(0, size, SHARD):
            for i, cell in enumerate(cells):
                salt = ls.digest([p["domain"], seed, name, i, offset])
                yield Job(
                    name,
                    i,
                    offset,
                    min(SHARD, size - offset),
                    salt,
                    cell,
                    root / name / f"{i:04}-{offset:06}.bin",
                    tuple(p["finalists"]),
                )


def unpack(job: Job) -> bytes:
    if job.path.is_symlink():
        raise ValueError("redirected checkpoint")
    data = job.path.read_bytes()
    body = data[64:]
    width = low_draw.HEADER + low_draw.DEADLINES * len(job.finalists)
    if (
        len(body) != width * job.count
        or data[:32] != bytes.fromhex(job.seed)
        or data[32:64] != sha256(data[:32] + body).digest()
    ):
        raise ValueError(f"corrupt checkpoint {job.path.name}")
    return body


def _generate(job: Job) -> bytes:
    return low_draw.generate(job.spec, job.seed, job.count, job.finalists)


def execute(job: Job) -> int:
    if not job.path.exists():
        salt = bytes.fromhex(job.seed)
        body = _generate(job)
        ls.write_new(job.path, salt + sha256(salt + body).digest() + body)
    unpack(job)
    return job.count


def _run(work: Iterator[Job], workers: int, expected: int) -> None:
    """Bound outstanding work so a rejected checkpoint halts a large run promptly."""
    done = finished = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(execute, job) for job in islice(work, 2 * workers)}
        while pending:
            batch, pending = wait(pending, return_when=FIRST_COMPLETED)
            for item in batch:
                done += item.result()
                finished += 1
                if finished % 100 == 0 or done == expected:
                    print("verified campaigns", done, flush=True)
            pending.update(pool.submit(execute, job) for job in islice(work, len(batch)))
    if done != expected:
        raise ValueError("incomplete study")


def audit(doc: Row, seed: str, root: Path, *, replay: bool = False) -> str:
    h = sha256()
    seen: set[str] = set()
    chosen: dict[tuple[str, str], Job] = {}
    total = 0
    for job in jobs(doc, seed, root):
        if job.seed in seen:
            raise ValueError("repeated campaign stream")
        seen.add(job.seed)
        h.update(bytes.fromhex(job.seed))
        h.update(unpack(job))
        total += job.count
        key = (job.section, job.spec.get("family", job.spec.get("layout", "")))
        if key not in chosen or job.seed < chosen[key].seed:
            chosen[key] = job
    if total != doc["protocol"]["draws"]:
        raise ValueError("incomplete study")
    if replay:
        for job in chosen.values():
            if _generate(job) != unpack(job):
                raise ArithmeticError(f"replay mismatch {job.section}/{job.index}")
    return h.hexdigest()


def summarize(doc: Row, seed: str, root: Path, *, verify: bool = False) -> Row:
    stage = doc["protocol"]["stage"]
    tape_hash = audit(doc, seed, root, replay=verify)
    results = low_replay.report(doc, seed, root, tape_hash)
    item = _envelope(doc, seed, tape_hash)
    if stage == "confirmation":
        (summary,) = results.values()
        flags = low_stats.check(summary)
        item.update(results=summary, checks=flags, simulation_pass=all(flags.values()))
        low_audit.audit(item)
    else:
        for result in results.values():
            if low_audit.validate_results(result, roster(), STAGES[stage]) != low_stats.check(
                result
            ):
                raise ValueError("inconsistent summary")
        choice = import_module("bench.low_select").select(results) if stage == "selection" else None
        if stage == "selection" and choice not in results:
            raise ValueError("unknown selection winner")
        item.update(results=results, selected=choice)
    if identity(stage) != (doc, seed) or audit(doc, seed, root) != tape_hash:
        raise ValueError("inputs changed during replay")
    output = root / "results.json"
    if not verify and not output.exists():
        ls.write_new(output, ls.encode(item) + b"\n")
    if not ls.equivalent(_read(output), item):
        raise ValueError("stored results differ")
    return item


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("register", "run", "summarize", "verify"))
    parser.add_argument("--stage", choices=tuple(STAGES), required=True)
    parser.add_argument("--round", type=int)
    parser.add_argument("--root", type=Path, default=ROOT / "runs" / "low")
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 9))
    args = parser.parse_args(argv)
    try:
        if args.action == "register":
            if args.stage == "trial" or not args.round:
                raise ValueError("register a future public round")
            doc = register(args.round, args.stage)
            ls.write_new(_path(args.stage, "registration"), ls.encode(doc) + b"\n")
            print(doc["registration"], doc["protocol"]["draws"])
            return 0
        if args.round is not None:
            raise ValueError("round applies only at registration")
        doc, seed = identity(args.stage)
        root = args.root / args.stage / seed
        expected = doc["protocol"]["draws"]
        print("Study", doc["registration"], "draws", expected, "root", root, flush=True)
        if args.action == "run":
            _run(jobs(doc, seed, root), args.workers, expected)
            if identity(args.stage) != (doc, seed):
                raise ValueError("changed inputs")
        else:
            result = summarize(doc, seed, root, verify=args.action == "verify")
            print("tapes", result["tapes"], "outcome", result.get("checks", result.get("selected")))
            if args.stage == "confirmation" and not result["simulation_pass"]:
                return 4
    except (
        OSError,
        ValueError,
        TypeError,
        LookupError,
        AttributeError,
        ArithmeticError,
        RuntimeError,
        ImportError,
        EOFError,
        zlib.error,
    ) as exc:
        print("Study refused.", exc, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
