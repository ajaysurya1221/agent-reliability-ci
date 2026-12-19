"""Check the screening evidence chain without requiring a live beacon service."""

from __future__ import annotations

import json
from pathlib import Path
from shutil import copyfile

import pytest

from bench.frontier import selection
from bench.frontier.beacon import publication
from bench.night_eval_stats import Row


def _registered(_: int) -> Row:
    return selection.read(selection.EVIDENCE / "selection_lock.json")


def _copy(tmp_path: Path) -> None:
    for suffix in ("activity", "lock", "beacon", "result"):
        path = selection.EVIDENCE / f"selection_{suffix}.json"
        copyfile(path, tmp_path / path.name)


def test_envelope_does_not_grant_release(monkeypatch: pytest.MonkeyPatch) -> None:
    # The pinned numerical runtime checks the actual index in the separate CI step.
    monkeypatch.setattr(selection, "lock", _registered)
    summary = publication.check(selection.EVIDENCE)
    assert "No qualification or release" in summary


@pytest.mark.parametrize(
    "field,value",
    [
        ("timestamp", "2026-12-17T18:18:00Z"),
        ("timestamp", "2026-12-17T18:15:33"),
        ("ref", "refs/heads/main"),
        ("after", "a" * 40),
        ("id", True),
    ],
)
def test_requires_early_matching_event(tmp_path: Path, field: str, value: object) -> None:
    _copy(tmp_path)
    path = tmp_path / "selection_activity.json"
    doc = selection.read(path)
    doc[field] = value
    path.write_text(json.dumps(doc), encoding="ascii")
    with pytest.raises(ValueError, match="publication"):
        publication.check(tmp_path)


def test_cannot_promote_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _copy(tmp_path)
    monkeypatch.setattr(selection, "lock", _registered)
    path = tmp_path / "selection_result.json"
    doc = selection.read(path)
    doc["qualified"] = True
    path.write_text(json.dumps(doc), encoding="ascii")
    with pytest.raises(ValueError, match="decision"):
        publication.check(tmp_path)
