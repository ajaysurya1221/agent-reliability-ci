"""Build the lock of the Apex finalists from the archived prototype and the shortlist.

Run python -B -m bench.apex_stop_lock --out NEW.json. The fitted integers are read from
the four pol_final_<n>_<m>.npz files inside bench/apex_notes/scratch-src-2.tar.gz, with
a reader written here for the plain integer arrays those files hold, so that no numerical
package takes part. Nothing is fitted or changed. The candidate names come from
bench/apex_shortlist.json. The lock is research only and never eligible for CI.
"""

from __future__ import annotations

import argparse
import ast
import io
import struct
import tarfile
import zipfile
from collections.abc import Sequence
from functools import cache
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench import slack_stop
from bench.apex_stop_state import (
    BLOCK,
    EARLY,
    FIELDS,
    FUTILITY,
    HIGHEST,
    LATE,
    LOWEST,
    OFF,
    PREVIOUS,
    VERSION,
    Tables,
    build,
    corrected,
)
from bench.slack_stop_model import HORIZON
from bench.tuned.archive import dump, read

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "bench/apex_notes/scratch-src-2.tar.gz"
ARCHIVE_SHA256 = "ddb77d5d409b53d107c5f1a691e047e66beeb99e8632cacf760831d332367916"
SHORTLIST = "bench/apex_shortlist.json"
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
LIMIT = 12
# SHA-256 of each archived file, noted when the files were first read from the scratch
# directory of the prototype, before this builder existed.
MEMBERS = {
    "100:2": "d8be15b2764a5d78cf03cd9c1b7c375088edd809f7713e93da6e57004de1ae3f",
    "100:3": "3ad5102c4211ab34e369affc82c10f161c5de6b838a312c9902d05aa9e65e1fd",
    "200:2": "3ac06195ae4ada1e310da036b4bdd29fdafaf82613ea6be9326d270bb21f8cd5",
    "200:3": "9e858c227f0154ceb25a8d51af39c05223854c8c82abdf6d7f80db2a791de7f5",
}
SCOPE = (
    "Offline research candidates for the Apex study. Every candidate keeps the stakes, "
    "forecaster, shifts, capitals and threshold of the previous policy and changes only "
    "when a campaign is retired as inconclusive. The shifts were chosen on tuning draws, "
    "which are not evidence. No release, pilot or live call follows from this lock."
)


def member(n: int, m: int) -> str:
    return f"proto-family/pol_final_{n}_{m}.npz"


def integers(raw: bytes) -> tuple[tuple[int, ...], list[int]]:
    """Shape and values of one little-endian int64 array in the NPY format, version 1."""
    if raw[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("unsupported array file")
    (size,) = struct.unpack("<H", raw[8:10])
    header: Any = ast.literal_eval(raw[10 : 10 + size].decode("latin-1"))
    shape = tuple(int(v) for v in header["shape"])
    if header["descr"] != "<i8" or header["fortran_order"]:
        raise ValueError("expected a C-ordered int64 array")
    count = 1
    for v in shape:
        count *= v
    body = raw[10 + size :]
    if len(body) != 8 * count:
        raise ValueError("truncated array")
    return shape, list(struct.unpack(f"<{count}q", body))


@cache
def archived(n: int, m: int) -> dict[str, tuple[tuple[int, ...], tuple[int, ...]]]:
    """The four integer arrays of one archived policy file, by name."""
    blob = (ROOT / ARCHIVE).read_bytes()
    if sha256(blob).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("the archive of the prototype has changed")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        handle = tar.extractfile(member(n, m))
        if handle is None:
            raise ValueError("missing archived policy")
        raw = handle.read()
    if sha256(raw).hexdigest() != MEMBERS[f"{n}:{m}"]:
        raise ValueError("the archived policy has changed")
    out: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as pack:
        for name in ("effects", "table", "delta", "fields"):
            shape, values = integers(pack.read(name + ".npy"))
            out[name] = shape, tuple(values)
    return out


@cache
def tables(n: int, m: int) -> Tables:
    """The prototype's corrections and futility thresholds, checked against its effects."""
    data = archived(n, m)
    previous = slack_stop.policy(n, m)
    if (
        data["fields"] != ((len(FIELDS),), FIELDS)
        or data["delta"][0] != (len(FIELDS) * BLOCK,)
        or data["table"][0] != (HORIZON, 4)
        or data["effects"][0] != (len(previous.effects),)
    ):
        raise ValueError("unexpected archived arrays")
    flat = data["delta"][1]
    delta = tuple(flat[BLOCK * i : BLOCK * (i + 1)] for i in range(len(FIELDS)))
    grid = data["table"][1]
    rows = [grid[4 * t : 4 * t + 4] for t in range(HORIZON)]
    if any(set(row) != {OFF} for t, row in enumerate(rows) if t not in FUTILITY):
        raise ValueError("a futility threshold outside the ten registered looks")
    if corrected(previous.effects, delta) != data["effects"][1]:
        raise ValueError("the corrections do not reproduce the archived effects")
    return Tables(delta, tuple(rows[t] for t in FUTILITY))


def content(n: int, m: int) -> str:
    """Digest of the archived integers themselves, independent of the file encoding."""
    data = archived(n, m)
    return sha256(dump({k: [list(v[0]), list(v[1])] for k, v in sorted(data.items())})).hexdigest()


def lock(shortlist: Path) -> dict[str, Any]:
    raw = shortlist.read_bytes()
    chosen = read(shortlist)["candidates"]
    if set(chosen) != {f"{n}:{m}" for n, m in DESIGNS}:
        raise ValueError("expected one candidate list per design")
    profiles: dict[str, Any] = {}
    for n, m in DESIGNS:
        key = f"{n}:{m}"
        names = [str(v) for v in chosen[key]]
        if not names or names[0] != PREVIOUS or len(set(names)) != len(names) or len(names) > LIMIT:
            raise ValueError("expected at most 12 distinct candidates led by the previous policy")
        previous = slack_stop.policy(n, m)
        t = tables(n, m)
        profiles[key] = dict(
            previous=previous.digest,
            archived=dict(member=member(n, m), sha256=MEMBERS[key], content=content(n, m)),
            delta=[list(row) for row in t.delta],
            futility=[list(row) for row in t.futility],
            candidates=[dict(name=v, digest=build(previous, v, t).digest) for v in names],
        )
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        archive=dict(path=ARCHIVE, sha256=ARCHIVE_SHA256),
        shortlist=dict(path=SHORTLIST, sha256=sha256(raw.replace(b"\r\n", b"\n")).hexdigest()),
        shifts=dict(early_looks=list(EARLY), late_looks=list(LATE), range=[LOWEST, HIGHEST]),
        fields=list(FIELDS),
        futility_looks=list(FUTILITY),
        off=OFF,
        profiles=profiles,
    )


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--shortlist", type=Path, default=ROOT / SHORTLIST)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args(argv)
    doc = lock(args.shortlist)
    with args.out.open("xb") as file:
        file.write(dump(doc) + b"\n")
    digest = sha256(args.out.read_bytes()).hexdigest()
    print("Locked", sum(len(v["candidates"]) for v in doc["profiles"].values()), "as", digest)


if __name__ == "__main__":
    main()
