"""Optional local inventory check. Never execute the supplied code or print private data."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from arci.hashing import hash_bytes
from arci.importers import loads_json


def _git(mirror: Path, *args: str) -> list[str]:
    # A partial clone must not contact its promisor. Ignore replacement refs.
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(
        ["git", "--no-replace-objects", "--git-dir", str(mirror), *args],
        env=env,
        stderr=subprocess.DEVNULL,
        timeout=60,
        encoding="ascii",
    ).splitlines()


def inventory(
    kit: Path, mirror: Path, source_sha256: str, panel_sha256: str
) -> dict[str, int | bool]:
    roster = kit / "source.lock"
    panel = kit / "panel.json"
    if any(p.is_symlink() for p in (kit, mirror, roster, panel)):
        raise ValueError("linked input")
    raw, data = roster.read_bytes(), panel.read_bytes()
    if hash_bytes(raw) != source_sha256 or hash_bytes(data) != panel_sha256:
        raise ValueError("wrong input digest")
    revisions = raw.decode("ascii").splitlines()
    tasks = loads_json(data.decode("utf-8"))["tasks"]
    if (
        len(revisions) != 1001
        or len(set(revisions)) != 1001
        or any(not re.fullmatch("[0-9a-f]{40}", r) for r in revisions)
        or not isinstance(tasks, list)
        or len(tasks) != 100
        or (mirror / "info" / "grafts").exists()
        or _git(mirror, "rev-parse", "--is-bare-repository") != ["true"]
    ):
        raise ValueError("invalid local inventory")
    walk = ("rev-list", "--first-parent", "--max-count=1001")
    if _git(mirror, *walk, revisions[-1])[::-1] != revisions:
        raise ValueError("nonconsecutive revisions")
    objects = _git(
        mirror, *walk, "--objects", "--missing=print", "--no-object-names", revisions[-1]
    )
    return dict(
        commits=len(revisions),
        tasks=len(tasks),
        missing_objects=sum(line.startswith("?") for line in objects),
        shallow=_git(mirror, "rev-parse", "--is-shallow-repository") == ["true"],
        builds_verified=False,
    )
