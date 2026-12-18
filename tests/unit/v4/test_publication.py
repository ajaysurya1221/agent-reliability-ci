"""Exercise publication order with fixtures only."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from bench import ledger_study as ledger
from bench.v4 import publication as p
from bench.v4 import screen

COMMIT = "a" * 40
LOCK = {"protocol": {"round": screen.PREVIOUS_ROUND + 1}, "registration": "a" * 64}


def test_no_missing_or_rewritten_evidence(tmp_path: Path) -> None:
    root = tmp_path / "unpublished"
    with patch.object(p, "history", return_value=[]):
        assert p.audit(root) == "development"
    for older, newer in (([], [COMMIT]), ([COMMIT, COMMIT], []), ([COMMIT], [COMMIT, COMMIT])):
        with patch.object(p, "history", side_effect=[older, newer]), pytest.raises(ValueError):
            p.audit(root)


def test_standalone_push(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "evidence"
    root.mkdir()
    (root / "registration.json").write_bytes(ledger.encode(LOCK) + b"\n")
    event = tmp_path / "push.json"
    monkeypatch.setenv("GITHUB_SHA", COMMIT)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    with (
        patch.object(p, "history", side_effect=[[COMMIT], []] * 3),
        patch.object(screen, "make_lock", return_value=LOCK),
        patch.object(screen, "first_introduction") as first,
    ):
        for forced in (False, True):
            data = dict(ref=screen.BRANCH, after=COMMIT, before="b" * 40, forced=forced)
            event.write_bytes(ledger.encode(data))
            if forced:
                with pytest.raises(ValueError, match="unexpected"):
                    p.audit(root)
            else:
                assert p.audit(root).startswith("pending")
                first.assert_called_once_with(screen.HERE.parents[1], data, p.LOCK)
        (root / "activity.json").touch()
        with pytest.raises(ValueError, match="incomplete"):
            p.audit(root)


def test_require_bound_replay(tmp_path: Path) -> None:
    lock = tmp_path / "registration.json"
    lock.write_bytes(ledger.encode(LOCK) + b"\n")
    for name in (*p.CAPTURES, "result.json"):
        (tmp_path / name).touch()
    with (
        patch.object(p, "history", side_effect=[[COMMIT], ["e" * 40]] * 3),
        patch.object(screen, "make_lock", return_value=LOCK),
        patch.object(screen, "check_publication", side_effect=[COMMIT, "0" * 40]),
    ):
        assert p.audit(tmp_path).startswith("requires complete")
        with pytest.raises(ValueError, match="wrong first"):
            p.audit(tmp_path)
        lock.write_bytes(ledger.encode(LOCK) + b"  \n")
        with pytest.raises(ValueError, match="changed public lock"):
            p.audit(tmp_path)
