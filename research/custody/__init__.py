"""Offline custody of the public Gate-2 and Note-0 outcome records."""

from __future__ import annotations

import io
import os
import subprocess
import tarfile
import tempfile
import zlib
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GATE = "9b4f9a02660aadc02500aa3897efb6c45c7c1663"
NOTE = "3a63511d95a298be13745b72e740257b1135ee90"
NOTE_FOLDER = "plan/exec/v2/study/note-0/evidence"
NOTE_TREE = "6345ee967b26b06cb9dccb97940b9b5a4a111945"
OFFLINE = {
    "GIT_ALLOW_PROTOCOL": "",
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_OPTIONAL_LOCKS": "0",
}

ROUNDS = [f"round-{i:02d}" for i in (*range(1, 17), *range(24, 29), *range(38, 49))]
BASE = ("an-agent", "oa-agent", "an-tool", "oa-tool")
CHANGES = (
    "an-agent-bare",
    "an-agent-effort",
    "an-agent-old",
    "oa-agent-effort",
    "oa-agent-swap",
    "an-tool-effort",
    "oa-tool-swap",
)
BASELINES = (
    "HASHES.sha256",
    "agent_suite_ids.txt",
    "tool_suite_ids.txt",
    "configs.json",
    "out/a/rounds.jsonl",
    "out/b/rounds.jsonl",
    "data/state.json",
    *(
        f"data/{r}/{c}-base-{i}.{s}"
        for r in ROUNDS
        for c in BASE
        for i in (1, 2)
        for s in ("jsonl", "meta.json")
    ),
)
CANDIDATES = tuple(
    f"data/{r}/{c}.{s}" for r in ROUNDS for c in CHANGES for s in ("jsonl", "meta.json")
)


def note_files() -> tuple[str, ...]:
    files = ["study-log.jsonl", "recount-B/grades-B.jsonl", "recount-B/recount-B.md"]
    for case, stop in (("NOTE", 1), ("CONTROL", 6)):
        base = f"campaigns/M2-{case}/campaign"
        for name in (
            "rule.yaml",
            "rule.sha256",
            "verdict.txt",
            "discovery/baseline.snapshot.jsonl",
        ):
            files.append(f"{base}/{name}")
        for i in range(1, stop + 1):
            for name in ("decision.json", "baseline.snapshot.jsonl", "candidate.snapshot.jsonl"):
                files.append(f"{base}/round-{i:03d}/{name}")
    return tuple(files)


@dataclass(frozen=True)
class Study:
    name: str
    root: str
    folder: str
    groups: tuple[tuple[tuple[str, ...], str], ...]
    sha256: str

    def entries(self) -> dict[str, tuple[str, str]]:
        """Archive member -> Git type and lookup. Only Gate-2 needs commit lookup."""
        entries: dict[str, tuple[str, str]] = {}
        if self.root == GATE:
            entries["_git/commit"] = "commit", self.root
        entries["_git/root"] = "tree", self.root + "^{tree}"
        for files, _ in self.groups:
            for file in files:
                full = str(PurePosixPath(self.folder, file))
                entries[file] = "blob", f"{self.root}:{full}"
                for parent in PurePosixPath(full).parents:
                    if parent.parts:
                        entries[f"_git/trees/{parent}.tree"] = "tree", f"{self.root}:{parent}"
        return dict(sorted(entries.items()))


GATE2 = Study(
    "gate-2.tar.xz",
    GATE,
    "plan/exec/v2/study/gate-2",
    (
        (BASELINES, "f0a5187a3328f9362ec8fb8bb16afd7054a121c4628e547761ccb0fc2044bd2b"),
        (CANDIDATES, "2e1c651edb2a289d544735c0adca372f31c1e42e867cca59262155a9858b0931"),
    ),
    "93fd82138f12299111f1dd8eee3a1723a10ea7ea10c462ce6ce788b8d7000985",
)
NOTE0 = Study(
    "note-0.tar.xz",
    NOTE_TREE,
    "",
    ((note_files(), "501866fcfb78effc8316db22d235c7913c61486ae915ae9701598c797e9d1a12"),),
    "d285906255e6406654f9f28710187c79345d0d114b3e11eb2f9837b1c2a4780e",
)
STUDIES = (GATE2, NOTE0)


def manifest(files: tuple[str, ...], contents: dict[str, bytes]) -> str:
    rows = "".join(f"{sha256(contents[f]).hexdigest()}  {f}\n" for f in sorted(files))
    return sha256(rows.encode()).hexdigest()


def git_bytes(kind: str, body: bytes) -> bytes:
    return f"{kind} {len(body)}\0".encode() + body


def source(study: Study, env: dict[str, str]) -> dict[str, bytes]:
    """Read the exact historical subset without checking it out or executing it."""
    entries = study.entries()
    queries = "".join(f"{query}\n" for _, query in entries.values())
    stream = io.BytesIO(
        subprocess.check_output(
            ["git", "cat-file", "--batch"], cwd=ROOT, env=env | OFFLINE, input=queries.encode()
        )
    )
    result: dict[str, bytes] = {}
    for name, (kind, _) in entries.items():
        header = stream.readline().split()
        if len(header) != 3 or header[1] != kind.encode():
            raise ValueError(f"missing historical {kind} for {name}")
        body = stream.read(int(header[2]))
        oid = sha1(git_bytes(kind, body), usedforsecurity=False).hexdigest()
        if oid.encode() != header[0] or stream.read(1) != b"\n":
            raise ValueError(f"corrupt Git object for {name}")
        result[name] = body
    if stream.read():
        raise ValueError("unexpected extra Git data")
    return result


def pack(contents: dict[str, bytes]) -> bytes:
    output = io.BytesIO()
    with tarfile.open(mode="w:xz", fileobj=output, format=tarfile.USTAR_FORMAT, preset=5) as tar:
        for name, body in sorted(contents.items()):
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return output.getvalue()


def verify(study: Study, archive: bytes) -> dict[str, bytes]:
    """Check the transport pin before decompression. Never extract archive paths."""
    if sha256(archive).hexdigest() != study.sha256:
        raise ValueError(f"archive checksum mismatch for {study.name}")
    contents: dict[str, bytes] = {}
    with tarfile.open(mode="r:xz", fileobj=io.BytesIO(archive)) as tar:
        for info, name in zip(tar, study.entries(), strict=True):
            if not info.isreg() or info.name != name:
                raise ValueError(f"unexpected member instead of {name}")
            stream = tar.extractfile(info)
            if stream is None:
                raise ValueError(f"empty member for {name}")
            contents[name] = stream.read()
    for files, expected in study.groups:
        if manifest(files, contents) != expected:
            raise ValueError(f"evidence manifest mismatch for {study.name}")
    return contents


@contextmanager
def restored() -> Generator[dict[str, str], None, None]:
    """Yield an isolated child environment. Never add objects to the checkout."""
    with tempfile.TemporaryDirectory(prefix="arci-custody-") as directory:
        env = {**os.environ, **OFFLINE, "GIT_OBJECT_DIRECTORY": directory}
        env.pop("GIT_ALTERNATE_OBJECT_DIRECTORIES", None)
        for study in STUDIES:
            contents = verify(study, (HERE / study.name).read_bytes())
            for name, (kind, _) in study.entries().items():
                raw = git_bytes(kind, contents[name])
                oid = sha1(raw, usedforsecurity=False).hexdigest()
                path = Path(directory, oid[:2], oid[2:])
                path.parent.mkdir(exist_ok=True)
                if not path.exists():
                    path.write_bytes(zlib.compress(raw))
            if source(study, env) != contents:
                raise ValueError(f"Git path mismatch in {study.name}")
        yield env
