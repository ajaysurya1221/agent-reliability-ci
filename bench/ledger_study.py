"""Immutable offline campaign tapes. See LEDGER_PROTOCOL.md for registration and use."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from bench import apex_eval, ledger_draw
from bench.night_eval_stats import Row

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REGISTRATION = HERE / "ledger_registration.json"
BEACON = HERE / "ledger_beacon.json"
VERSION = "launch-ledger/1"
SHARD = 20000
BLOCK = 2000
GATE = "9b4f9a02660aadc02500aa3897efb6c45c7c1663"
COUNTS = {"stress": 60000, "historical": 300000, "other": 60000, "outside": 20000, "low": 20000}
SIZES = {"stress": 432, "historical": 144, "other": 508, "outside": 236, "low": 432}
EXTRA = (
    "src/arci/launch_ledger.py",
    "bench/ledger_study.py",
    "bench/ledger_results.py",
    "bench/ledger_draw.py",
    "bench/ledger_policy.py",
    "bench/LEDGER_PROTOCOL.md",
    "bench/apex_choice.json",
    "bench/apex_oof_registration.json",
    "bench/apex_scored_registration.json",
)


def encode(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(obj: object) -> str:
    return sha256(encode(obj)).hexdigest()


def read(path: Path) -> Row:
    obj = json.loads(path.read_bytes())
    if not isinstance(obj, dict):
        raise ValueError("expected JSON object")
    return obj


def write_new(path: Path, body: bytes) -> None:
    """Atomic no-clobber install. Incomplete temp files are never considered checkpoints."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        out.write(body)
        out.flush()
        os.fsync(out.fileno())
    try:
        os.link(temporary, path)
    finally:
        temporary.unlink()


def roster(trial: bool) -> dict[str, list[Row]]:
    full = read(HERE / "apex_scored_registration.json")["protocol"]["cells"]
    extra = read(HERE / "apex_oof_registration.json")["protocol"]["cells"]
    groups: dict[str, list[Row]] = {name: [] for name in COUNTS}
    for r in full:
        if r["layout"] == "whole_round_bootstrap":
            section = "historical"
        elif r["study"] == "stress" and r["target"] is not None:
            section = "stress"
        else:
            section = "other"
        groups[section].append(r)
    groups["outside"] = extra
    low = [
        r
        for r in extra
        if r["family"] == "loss_curve"
        and r["population"] in ("B", "D")
        and r["quarters"] in (2, 3, 5)
    ]
    groups["low"] = low * 18
    if {k: len(v) for k, v in groups.items()} != SIZES:
        raise ValueError("changed study grid")
    if trial:
        groups["outside"] = [
            next(r for r in extra if r["family"] == family)
            for family in (
                "loss_curve",
                "concentrated",
                "swap_size",
                "unbalanced",
                "intermittent",
                "shared",
                "missing",
            )
        ]
        return {k: v[:8] for k, v in groups.items()}
    return groups


def register(round_number: int, trial: bool) -> Row:
    if (
        type(round_number) is not int
        or (round_number <= 0 and not trial)
        or (trial and round_number != 0)
    ):
        raise ValueError("trial round must be zero, registration needs a positive round")
    groups = roster(trial)
    counts = {k: (16 if trial else v) for k, v in COUNTS.items()}
    pins = apex_eval.inputs()
    previous = read(HERE / "apex_scored_registration.json")["protocol"]
    actual = {
        k: apex_eval.digest([v.tasks, v.rounds])
        for k, v in sorted(apex_eval.next_eval.sources().items())
    }
    if actual != previous["panels"]:
        raise ValueError("historical panels differ from the registered Gate 2 panels")
    if pins != previous["sources"]:
        raise ValueError("old Apex dependencies changed")
    for name in EXTRA:
        path = ROOT / name
        if path.is_symlink():
            raise ValueError("redirected study input")
        pins[name] = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    runtime = apex_eval.runtime()
    del runtime["zlib"]
    protocol = dict(
        version=VERSION,
        trial=trial,
        round=round_number,
        capacity=60,
        opening=0,
        counts=counts,
        shard=SHARD,
        block=BLOCK,
        domain=VERSION + ("/trial" if trial else "/scored"),
        gate=GATE,
        roster=digest(groups),
        inputs=pins,
        runtime=runtime,
        panels=previous["panels"],
        draws=sum(len(v) * counts[k] for k, v in groups.items()),
        eligible_for_ci=False,
    )
    return {"protocol": protocol, "registration": digest(protocol)}


def identity(trial: bool) -> tuple[Row, str]:
    if trial:
        doc = register(0, True)
        return doc, digest(["local-smoke-only", doc["registration"]])
    doc = read(REGISTRATION)
    number = doc["protocol"]["round"]
    if encode(register(number, False)) != encode(doc):
        raise ValueError("registration does not match local inputs")
    beacon = read(BEACON)
    if (
        beacon["round"] != number
        or beacon["registration"] != doc["registration"]
        or not re.fullmatch("[0-9a-f]{192}", beacon["signature"])
        or sha256(bytes.fromhex(beacon["signature"])).hexdigest() != beacon["randomness"]
    ):
        raise ValueError("wrong beacon, signature digest or registration")
    return doc, apex_eval.derive(doc["registration"], beacon["randomness"])


@dataclass(frozen=True)
class Job:
    section: str
    index: int
    offset: int
    count: int
    seed: str
    spec: Row
    path: Path


def jobs(doc: Row, seed: str, root: Path) -> Iterator[Job]:
    p = doc["protocol"]
    groups = roster(p["trial"])
    for name, entries in groups.items():
        size = p["counts"][name]
        for offset in range(0, size, SHARD):
            for i, entry in enumerate(entries):
                salt = digest([p["domain"], seed, name, i, offset])
                yield Job(
                    name,
                    i,
                    offset,
                    min(SHARD, size - offset),
                    salt,
                    entry,
                    root / name / f"{i:04}-{offset:06}.bin",
                )


def unpack(job: Job) -> bytes:
    if job.path.is_symlink():
        raise ValueError("redirected checkpoint")
    data = job.path.read_bytes()
    body = data[64:]
    if (
        len(body) != ledger_draw.WIDTH * job.count
        or data[:32] != bytes.fromhex(job.seed)
        or data[32:64] != sha256(data[:32] + body).digest()
    ):
        raise ValueError(f"corrupt checkpoint {job.path.name}")
    return body


def execute(job: Job) -> int:
    if not job.path.exists():
        salt = bytes.fromhex(job.seed)
        tape = ledger_draw.generate(job.spec, job.seed, job.count)
        write_new(job.path, salt + sha256(salt + tape).digest() + tape)
    unpack(job)
    return job.count


def audit(doc: Row, seed: str, root: Path, *, replay: bool = False) -> str:
    h = sha256()
    total = 0
    seen: set[str] = set()
    chosen: dict[str, Job] = {}
    for job in jobs(doc, seed, root):
        if job.seed in seen:
            raise ValueError("repeated random stream")
        seen.add(job.seed)
        tape = unpack(job)
        h.update(bytes.fromhex(job.seed))
        h.update(tape)
        total += job.count
        key = job.section + "/" + job.spec.get("family", job.spec.get("layout", ""))
        if key not in chosen or job.seed < chosen[key].seed:
            chosen[key] = job
    if total != doc["protocol"]["draws"]:
        raise ValueError("incomplete study")
    if replay:
        for job in chosen.values():
            if ledger_draw.generate(job.spec, job.seed, job.count) != unpack(job):
                raise ArithmeticError(f"tape replay failed for {job.section}/{job.index}")
    return h.hexdigest()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("register", "run", "verify", "summarize"))
    parser.add_argument("--round", type=int)
    parser.add_argument("--trial", action="store_true")
    parser.add_argument("--root", type=Path, default=ROOT / "runs" / "ledger")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args(argv)
    try:
        if args.action == "register":
            if args.trial or not args.round:
                raise ValueError("register a future public round")
            doc = register(args.round, False)
            write_new(REGISTRATION, encode(doc) + b"\n")
            print(doc["registration"], doc["protocol"]["draws"])
            return 0
        if args.round is not None:
            raise ValueError("cannot change round after registration")
        doc, seed = identity(args.trial)
        root = args.root / ("trial" if args.trial else "scored") / seed
        print(
            "Study",
            doc["registration"],
            "draws",
            doc["protocol"]["draws"],
            "root",
            root,
            flush=True,
        )
        if args.action == "run":
            done = 0
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                for index, count in enumerate(pool.map(execute, jobs(doc, seed, root)), 1):
                    done += count
                    if index % 20 == 0 or done == doc["protocol"]["draws"]:
                        print("verified campaigns", done, flush=True)
        if args.action == "verify" or args.action == "summarize":
            from bench.ledger_results import report

            tape_hash = audit(doc, seed, root, replay=args.action == "verify")
            result = report(doc, seed, root, tape_hash)
            if identity(args.trial) != (doc, seed) or audit(doc, seed, root) != tape_hash:
                raise ValueError("inputs changed while summarizing")
            output = root / "results.json"
            if args.action == "summarize" and not output.exists():
                write_new(output, encode(result) + b"\n")
            stored = read(output)
            if not equivalent(stored, result):
                raise ValueError("stored results differ")
            print("tapes", tape_hash, "checks", result["checks"], flush=True)
            if not args.trial and not result["simulation_pass"]:
                return 4
        elif identity(args.trial) != (doc, seed):
            raise ValueError("inputs changed during run")
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        ArithmeticError,
        ImportError,
        RuntimeError,
    ) as exc:
        print("Study refused.", exc, file=sys.stderr)
        return 3
    return 0


def equivalent(saved: Any, current: Any) -> bool:
    """Exact integers and keys. Only derived floating values have an absolute tolerance."""
    if type(saved) is not type(current):
        return False
    if isinstance(current, dict):
        return saved.keys() == current.keys() and all(
            equivalent(saved[k], v) for k, v in current.items()
        )
    if isinstance(current, list):
        return len(saved) == len(current) and all(
            equivalent(a, b) for a, b in zip(saved, current, strict=True)
        )
    if isinstance(current, float):
        return abs(saved - current) <= 1e-12
    return bool(saved == current)


if __name__ == "__main__":
    raise SystemExit(main())
