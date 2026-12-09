"""Fetch the rerun records Gate-1 counts, pinned to one commit of the source repository.

Source: GitHub repository sierra-research/tau-bench (MIT), directory
historical_trajectories. Each file is one agent on one task suite: a JSON list of
records, one record per (task_id, trial).

The script prints structure only: file names, sizes, hashes, record keys and the counts
of records, tasks and trials. It never reads a value other than task_id and trial, so it
is safe to run before the registration is pushed.

    python fetch.py download DATA_DIR      # download, then write MANIFEST.sha256
    python fetch.py verify DATA_DIR        # compare DATA_DIR with MANIFEST.sha256
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import NamedTuple

REPOSITORY = "sierra-research/tau-bench"
COMMIT = "59a200c6d575d595120f1cb70fea53cef0632f6b"
HOST = "https://raw.githubusercontent.com"
DIRECTORY = "historical_trajectories"
FILES = (
    "gpt-4o-airline.json",
    "gpt-4o-retail.json",
    "sonnet-35-new-airline.json",
    "sonnet-35-new-retail.json",
)
KEYS = ("info", "reward", "task_id", "traj", "trial")
MANIFEST = Path(__file__).with_name("MANIFEST.sha256")


class Shape(NamedTuple):
    """What the structure check learns about one file. No outcome is in it."""

    records: int
    tasks: int
    trials: int
    keys: tuple[str, ...]
    pairs_once: bool
    grid_complete: bool


# (records, tasks, trials) from the first download; the check fails if a file differs.
EXPECTED: dict[str, tuple[int, int, int]] = {
    "gpt-4o-airline.json": (200, 50, 4),
    "gpt-4o-retail.json": (460, 115, 4),
    "sonnet-35-new-airline.json": (400, 50, 8),
    "sonnet-35-new-retail.json": (920, 115, 8),
}


def get(url: str) -> bytes:
    last: Exception | None = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=300) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            time.sleep(2**attempt)
    raise SystemExit(f"cannot fetch {url}: {last}")


def source_path(name: str) -> str:
    return f"{DIRECTORY}/{name}"


def download(data: Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for name in FILES:
        path = source_path(name)
        body = get(f"{HOST}/{REPOSITORY}/{COMMIT}/{path}")
        (data / name).write_bytes(body)
        digest = hashlib.sha256(body).hexdigest()
        lines.append(f"{digest}  {name}  {len(body)}  {path}")
        print(f"{digest[:12]}  {len(body):>9}  {path}")
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    structure(data)
    print(f"wrote {MANIFEST.name}: {len(lines)} files at commit {COMMIT}")


def manifest() -> list[tuple[str, str, int]]:
    rows: list[tuple[str, str, int]] = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        digest, name, size, _source = line.split("  ", 3)
        rows.append((digest, name, int(size)))
    return rows


def verify(data: Path) -> None:
    rows = manifest()
    if [name for _, name, _ in rows] != list(FILES):
        raise SystemExit(f"manifest does not list exactly the {len(FILES)} expected files")
    for digest, name, size in rows:
        body = (data / name).read_bytes()
        if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
            raise SystemExit(f"hash mismatch: {name}")
    structure(data)
    print(f"verified {len(rows)} files against {MANIFEST.name}")


def shape(raw: bytes, name: str) -> Shape:
    """Read task_id and trial of every record, and the key names. Nothing else is touched."""
    if not raw.lstrip(b" \t\r\n").startswith(b"["):
        # A byte-order mark or UTF-16 would be read differently by two readers.
        raise SystemExit(f"{name}: file does not start with '['")
    records = json.loads(raw.decode("utf-8"))
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise SystemExit(f"{name}: not a list of objects")
    keys: set[str] = set()
    pairs: list[tuple[int, int]] = []
    for record in records:
        keys.update(record)
        task, trial = record.get("task_id"), record.get("trial")
        if type(task) is not int or type(trial) is not int:
            raise SystemExit(f"{name}: a record lacks an integer task_id or trial")
        pairs.append((task, trial))
    tasks = {task for task, _ in pairs}
    trials = {trial for _, trial in pairs}
    distinct = set(pairs)
    return Shape(
        records=len(records),
        tasks=len(tasks),
        trials=len(trials),
        keys=tuple(sorted(keys)),
        pairs_once=len(distinct) == len(pairs),
        grid_complete=len(distinct) == len(tasks) * len(trials),
    )


def structure(data: Path) -> None:
    """Checks that do not depend on, and do not reveal, any outcome."""
    for name in FILES:
        found = shape((data / name).read_bytes(), name)
        print(
            f"{name}: {found.records} records, {found.tasks} tasks, {found.trials} trials, "
            f"keys {','.join(found.keys)}, pairs once {found.pairs_once}, "
            f"grid complete {found.grid_complete}"
        )
        if found.keys != KEYS:
            raise SystemExit(f"{name}: record keys are {found.keys}, expected {KEYS}")
        if not found.pairs_once:
            raise SystemExit(f"{name}: a (task_id, trial) pair appears more than once")
        expected = EXPECTED.get(name)
        if expected is not None and (found.records, found.tasks, found.trials) != expected:
            raise SystemExit(f"{name}: expected (records, tasks, trials) = {expected}")
    print(f"structure ok: {len(FILES)} files")


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("download", "verify"):
        print(__doc__)
        return 2
    (download if argv[1] == "download" else verify)(Path(argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
