"""Capture the allowlisted execution environment before creating the campaign."""

import hashlib
import json
import platform
import subprocess
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from arci import __version__

CI_FIELDS = ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")


def capture_git(cwd: Path, ignore: Sequence[Path] = ()) -> dict[str, object] | None:
    """The commit of cwd and whether it has changes.

    Untracked files below an ignored directory are no changes. A continued campaign ignores the
    campaign directories, which ARCI itself wrote (record 0046).
    """

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "--no-optional-locks", *args],
            cwd=cwd,
            capture_output=True,
            check=True,
            text=True,
            errors="replace",
        ).stdout.strip()

    def untracked_only_in(folders: Sequence[Path]) -> bool:
        top = Path(git("rev-parse", "--show-toplevel")).resolve()
        for entry in git("status", "--porcelain", "-z", "--untracked-files=all").split("\0"):
            if entry and not (
                entry.startswith("?? ")
                and any((top / entry[3:]).is_relative_to(folder) for folder in folders)
            ):
                return False
        return True

    try:
        commit = git("rev-parse", "--verify", "HEAD")
        if ignore:
            clean = untracked_only_in([folder.resolve() for folder in ignore])
            return {"commit": commit, "dirty": not clean}
        return {
            "commit": commit,
            "dirty": bool(git("status", "--porcelain", "--untracked-files=normal")),
        }
    except (OSError, subprocess.CalledProcessError):
        return None


_SIDES = ("baseline", "candidate")


def build_provenance(
    *,
    templates: Sequence[str],
    fmt: str,
    git: dict[str, object] | None,
    env: Mapping[str, str],
    now: datetime,
) -> dict[str, object]:
    if now.utcoffset() is None:
        raise ValueError("start time needs a UTC offset")
    data: dict[str, object] = {
        "schema": "arci-provenance/1",
        "arci_version": __version__,
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "format": fmt,
        # Labelled by side so a reader knows which template each digest belongs to.
        "template_sha256": {
            (_SIDES[i] if i < len(_SIDES) else f"template_{i + 1}"): hashlib.sha256(
                t.encode()
            ).hexdigest()
            for i, t in enumerate(templates)
        },
        "started_at": now.astimezone(UTC).isoformat(),
    }
    if git is not None:
        data["git"] = {"commit": git["commit"], "dirty": git["dirty"]}
    if env.get("GITHUB_ACTIONS") == "true":
        data["ci"] = {key: env[key] for key in CI_FIELDS if key in env}
    return data


def write_provenance(path: Path, data: Mapping[str, object]) -> None:
    with path.open("x", encoding="utf-8") as stream:
        print(json.dumps(dict(data), sort_keys=True, indent=2), file=stream)
