"""Registration replay must reject drift and run every historical test separately."""

from __future__ import annotations

import subprocess
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from research.custody import registered


def test_version_translation_is_exact(tmp_path: Path) -> None:
    current = registered.ROOT / registered.INIT
    checked = registered.historical_bytes(current)
    assert sha256(checked).hexdigest() == registered.REGISTERED
    raw = current.read_bytes().replace(b"\r\n", b"\n")
    path = tmp_path / "example.py"
    path.write_bytes(raw.replace(b"\n", b"\r\n"))
    assert registered.historical_bytes(path) == checked
    for altered in (checked, raw + b"pass\n", raw.replace(b"3.13.0", b"3.13.1")):
        path.write_bytes(altered)
        with pytest.raises(ValueError, match="unexpected"):
            registered.historical_bytes(path)
    with pytest.raises(ValueError, match="missing"):
        registered.historical_bytes(tmp_path / "missing.py")
    with pytest.raises(ValueError, match="outside"):
        registered.stage(registered.ROOT / "replay")


def test_replay_and_release_partition(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def record(args: list[str], **kwargs: Any) -> None:
        calls.append((args, kwargs))

    def create_view(path: Path) -> None:
        path.mkdir()

    monkeypatch.setattr(registered, "stage", create_view)
    monkeypatch.setattr(subprocess, "run", record)
    registered.suite()
    first, second = calls
    common = ["-B", "-m", "pytest", "-p", "no:cacheprovider"]
    assert first[0][1:6] == second[0][1:6] == common
    paths = first[0][6:]
    assert len(paths) == len(set(paths)) > 0
    assert all(p.startswith("tests/unit/") and (registered.ROOT / p).is_file() for p in paths)
    assert second[0][6:] == [f"--ignore={p}" for p in paths]
    assert first[1]["cwd"] != registered.ROOT == second[1]["cwd"]
    assert first[1]["check"] is second[1]["check"] is True


def test_stage_keeps_publication_history(tmp_path: Path) -> None:
    view = tmp_path / "history"
    registered.stage(view)
    path = "bench/v4/evidence/registration.json"
    walk = ["git", "rev-list", "--full-history", "--simplify-merges", "HEAD", "--", path]
    assert subprocess.check_output(walk, cwd=view) == subprocess.check_output(
        walk, cwd=registered.ROOT
    )
    assert (view / registered.INIT).read_bytes() == registered.historical_bytes(
        registered.ROOT / registered.INIT
    )
