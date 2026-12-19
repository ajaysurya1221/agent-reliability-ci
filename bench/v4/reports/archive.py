"""Independent read-only witness of the Bellman-5 confirmation tape digest.

Use the reviewed registration ID and a separately authenticated round/randomness.
This tool verifies archive identities and bytes only. It cannot authenticate a
beacon, make storage immutable, regenerate outcomes, or establish qualification.
Run this file directly with Python -I -S -B on a separate immutable snapshot.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from collections.abc import Iterator, Sequence
from hashlib import sha256
from pathlib import Path
from typing import Any, NamedTuple

# Independent constants for the one public screen and its frozen successor format.
PARENT = "def5b161efd4e3b74f14e159d44ece6a8e2a315d456a500bd78a46af959e751f"
PARENT_ROUND = 6_738_372
SCREEN_RESULT = "7031f9e51d77b027de592ec4a5290ab2dae1c2dcb23a2bc1d4abd324355bb087"
CONFIRMATION = "71f60255526aa5ae496658c6f49d35f3ac9241d15acdf45d08332867b4d26804"
INPUTS = "099f47057740a42c87e974da7d539035c941281f642b75d5f578b07fbe18e298"
RUNTIME = "c6959f0f7880a60638557a8506475d44cb1a27c552361da7c5d62f39d6b23c63"
ROSTER = "f478e9f7e9894855ef5a8279f598329f1eb637a1caf31767c2ef02c012324dd9"
DOMAIN = "arci-v4-powered-confirmation/1"
TAPE = "arci-bellman-5/confirmation-tape/1"
COHORTS = (
    ("stress", 432, 60_000),
    ("historical", 144, 300_000),
    ("other", 508, 60_000),
    ("outside", 236, 20_000),
    ("low", 432, 60_000),
    ("boundary", 16, 200_000),
)
RUNS = 10_000
LENGTH = 64 + 70 * RUNS
FILES = 13_344


class Shard(NamedTuple):
    section: str
    name: str
    salt: bytes


class Identity(NamedTuple):
    device: int
    inode: int
    size: int
    modified: int
    changed: int


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def hex64(value: str) -> str:
    require(
        type(value) is str and re.fullmatch("[a-f0-9]{64}", value) is not None,
        "expected a lowercase SHA-256 value",
    )
    return value


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(value: object) -> str:
    return sha256(encode(value)).hexdigest()


def identity(info: os.stat_result, directory: bool = False) -> Identity:
    # Junctions and other Windows reparse points may not look like symlinks.
    require(not (getattr(info, "st_file_attributes", 0) & 0x400), "reparse point")
    if directory:
        require(stat.S_ISDIR(info.st_mode), "expected real directory")
    else:
        require(
            stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "expected single-link regular file"
        )
    return Identity(info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def absolute(path: Path) -> None:
    require(path.is_absolute() and ".." not in path.parts, "absolute path required")
    for parent in reversed(path.parents):
        identity(parent.lstat(), True)
    require(path.resolve(strict=True) == path, "noncanonical path")


def read_file(path: Path, stamp: Identity) -> bytes:
    require(identity(path.lstat()) == stamp, "changed file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    # Do not block on a substituted FIFO. The underlying store must remain immutable.
    with os.fdopen(os.open(path, flags | getattr(os, "O_NONBLOCK", 0)), "rb") as stream:
        # Windows fstat and lstat may report different ctime semantics. Compare
        # ctime only within the same API, while binding both views to the inode.
        opened = identity(os.fstat(stream.fileno()))
        require(opened[:-1] == stamp[:-1], "substituted file")
        raw = stream.read(stamp.size + 1)
        require(
            identity(os.fstat(stream.fileno())) == opened and len(raw) == stamp.size,
            "truncated or changed file",
        )
    require(identity(path.lstat()) == stamp, "changed file")
    return raw


def reviewed_seed(lock: Path, registration: str, number: int, randomness: str) -> str:
    hex64(registration)
    hex64(randomness)
    require(type(number) is int and PARENT_ROUND < number < 2**32, "expected a later round")
    absolute(lock)
    stamp = identity(lock.lstat())
    require(0 < stamp.size <= 1024 * 1024, "unexpected lock length")
    raw = read_file(lock, stamp)
    doc: dict[str, Any] = json.loads(raw.decode("ascii"))
    # Canonical bytes also reject duplicate keys, trailing input and nonfinite numbers.
    require(
        type(doc) is dict
        and set(doc) == {"registration", "protocol"}
        and raw == encode(doc) + b"\n",
        "noncanonical registration",
    )
    p: dict[str, Any] = doc["protocol"]
    require(
        type(p) is dict and doc["registration"] == registration == digest(p),
        "registration digest mismatch",
    )
    fixed = dict(
        domain=DOMAIN,
        stage="confirmation",
        round=number,
        parent=PARENT,
        screen_result=SCREEN_RESULT,
        policy="bellman-5",
        gate=5,
        roster=ROSTER,
        counts={name: n for name, _, n in COHORTS},
        shard=RUNS,
        block=2000,
        campaigns=133_440_000,
        tape_domain=TAPE,
        qualified=False,
        live_authorized=False,
    )
    require(
        set(p) == set(fixed) | {"inputs", "runtime"}
        and encode({k: p[k] for k in fixed}) == encode(fixed),
        "wrong confirmation protocol",
    )
    inputs: dict[str, Any] = p["inputs"]
    require(
        type(inputs) is dict and inputs.get("CONFIRMATION.md") == CONFIRMATION,
        "missing or changed confirmation protocol",
    )
    require(
        digest({k: v for k, v in inputs.items() if k != "CONFIRMATION.md"}) == INPUTS
        and digest(p["runtime"]) == RUNTIME,
        "inherited inputs or runtime changed",
    )
    return digest([DOMAIN, registration, randomness])


def schedule(seed: str) -> Iterator[Shard]:
    """Section, then starting offset, then position. Never sort by filename."""
    hex64(seed)
    for name, width, reps in COHORTS:
        require(reps % RUNS == 0, "incomplete shard")
        for start in range(0, reps, RUNS):
            for index in range(width):
                salt = sha256(encode([TAPE, seed, name, index, start])).digest()
                yield Shard(name, f"{index:04d}-{start:06d}.bin", salt)


def inventory(root: Path, shards: list[Shard]) -> dict[Path, Identity]:
    absolute(root)
    tree = {root: identity(root.lstat(), True)}
    names: dict[str, set[str]] = {k: set() for k, _, _ in COHORTS}
    for job in shards:
        names[job.section].add(job.name)
    require({p.name for p in root.iterdir()} == names.keys(), "unexpected cohort inventory")
    for section, keys in names.items():
        folder = root / section
        tree[folder] = identity(folder.lstat(), True)
        require(tree[folder].device == tree[root].device, "cross-device cohort")
        require({p.name for p in folder.iterdir()} == keys, "unexpected checkpoint inventory")
        for name in keys:
            path = folder / name
            stamp = identity(path.lstat())
            require(
                stamp.device == tree[root].device and stamp.size == LENGTH,
                f"invalid checkpoint size or device {section}/{name}",
            )
            tree[path] = stamp
    return tree


def tape_digest(snapshot: Path, seed: str) -> str:
    """Verify the raw 32-byte salt, 32-byte checksum and 10,000 fixed-width records."""
    shards = list(schedule(seed))
    require(
        len(shards)
        == len({x.salt for x in shards})
        == len({(x.section, x.name) for x in shards})
        == FILES,
        "bad schedule",
    )
    before = inventory(snapshot, shards)
    witness = sha256()
    for job in shards:
        path = snapshot / job.section / job.name
        raw = read_file(path, before[path])
        require(raw[:32] == job.salt, f"wrong salt {job.section}/{job.name}")
        body_hash = sha256(job.salt)
        body_hash.update(memoryview(raw)[64:])
        require(raw[32:64] == body_hash.digest(), f"bad checksum {job.section}/{job.name}")
        witness.update(raw)
    require(inventory(snapshot, shards) == before, "snapshot changed during inspection")
    return witness.hexdigest()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--registration", required=True, help="externally reviewed confirmation ID")
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--randomness", required=True, help="authenticated drand randomness")
    args = parser.parse_args(argv)
    try:
        seed = reviewed_seed(args.lock, args.registration, args.round, args.randomness)
        result = tape_digest(args.snapshot, seed)
        require(
            reviewed_seed(args.lock, args.registration, args.round, args.randomness) == seed,
            "changed registration",
        )
    except (OSError, ValueError, TypeError, LookupError, RuntimeError) as exc:
        print("Archive refused.", exc, file=sys.stderr)
        return 3
    sys.stdout.buffer.write(result.encode("ascii") + b"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
