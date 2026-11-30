from datetime import UTC, datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import pytest

from arci.change_budget import Budget, BudgetTracker
from arci.change_provenance import CI_FIELDS, build_provenance, capture_git, write_provenance
from arci.hashing import hash_bytes
from arci.importers import loads_json
from arci.importers.claude_plugin_eval import launch_cost


@pytest.mark.parametrize(
    ("budget", "stopped", "reason"),
    [
        (Budget(max_launches=5), 2, "launches"),
        (Budget(max_minutes=Fraction(2)), 2, "minutes"),
        (Budget(max_cost_usd=Fraction(5)), 2, "cost"),
        (Budget(max_launches=2), 0, "launches"),
        (Budget(max_cost_usd=Fraction(2)), 0, "cost"),
    ],
)
def test_round_admission(budget: Budget, stopped: int, reason: str) -> None:
    clock = [11.0]
    tracker = BudgetTracker(budget, lambda: clock[0])
    tracker.start()
    tracker.record_launch(Fraction(1))
    for _ in range(stopped):
        assert tracker.admit_round() == (True, ())
        tracker.record_launch(Fraction(1))
        tracker.record_launch(Fraction(1))
        clock[0] += 60
    assert tracker.admit_round() == (False, (reason,))
    summary = tracker.summary()
    assert summary["launches"] == 1 + 2 * stopped
    assert summary["cost_usd"] == str(1 + 2 * stopped)
    assert summary["elapsed_minutes"] == str(stopped)
    if reason == "cost":
        assert summary["admission_estimates_usd"] == ["2"] * (stopped + 1)


def test_estimate_tracks_largest_launch_and_lists_every_exhausted_cap() -> None:
    tracker = BudgetTracker(
        Budget(3, Fraction(1), Fraction(3)), iter([1.0, 1.0, 61.0, 61.0]).__next__
    )
    tracker.start()
    tracker.record_launch(Fraction(1))
    assert tracker.admit_round() == (True, ())
    tracker.record_launch(Fraction(3))
    tracker.record_launch(Fraction(2))
    assert tracker.admit_round() == (False, ("launches", "minutes", "cost"))
    assert tracker.summary() == {
        "launches": 3,
        "elapsed_minutes": "1",
        "cost_usd": "6",
        "caps": {"max_launches": "3", "max_minutes": "1", "max_cost_usd": "3"},
        "admission_estimates_usd": ["2", "6"],
        "reasons": ["launches", "minutes", "cost"],
    }


def test_missing_cost_and_unsupported_format_refused() -> None:
    budget = Budget(max_cost_usd=Fraction(1))
    for fmt in ("junit", "csv", "jsonl", "promptfoo"):
        with pytest.raises(ValueError, match="results in this format do not report cost"):
            budget.validate_format(fmt)
    budget.validate_format("claude-plugin-eval")
    tracker = BudgetTracker(budget)
    tracker.start()
    with pytest.raises(ValueError, match="missing or invalid launch cost"):
        tracker.record_launch(None)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b'{"costUsd":0.000000000000000000001,"judgeCostUsd":10}', Fraction(1, 10**21)),
        (b'{"costUsd":0,"cases":[{}]}', Fraction(0)),
        (
            b'{"cases":[{"arms":{"with":[{"costUsd":0.1,"judgeCostUsd":23},{"costUsd":0.2}],"without":[{"costUsd":0.003}]}}]}',
            Fraction(303, 1000),
        ),
        (b'{"cases":[{"arms":{"with":[{"costUsd":1},{}]}}]}', None),
        (b'{"cases":[]}', None),
        (b"{}", None),
        (b"no", None),
        (b'{"costUsd":null}', None),
        (b'{"costUsd":true}', None),
        (b'{"costUsd":-2}', None),
        (b'{"costUsd":"2"}', None),
        (b'{"costUsd":NaN}', None),
        (b'{"costUsd":1,"costUsd":1}', None),
    ],
)
def test_cost(raw: bytes, expected: Fraction | None) -> None:
    assert launch_cost(raw) == expected


def test_capture_before_campaign_files(tmp_path: Path) -> None:
    # Read-only git fixture: the recorded status changes once the campaign file exists.
    import subprocess

    def fake(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs["cwd"] == tmp_path and "--no-optional-locks" in argv
        output = (
            "a" * 40
            if "rev-parse" in argv
            else "?? provenance.json"
            if any(tmp_path.iterdir())
            else ""
        )
        return subprocess.CompletedProcess(argv, 0, stdout=output)

    with patch("arci.change_provenance.subprocess.run", side_effect=fake):
        git = capture_git(tmp_path)
        assert git == {"commit": "a" * 40, "dirty": False}
        env = {k: "field" for k in CI_FIELDS} | {"GITHUB_ACTIONS": "true", "TOKEN": "secret"}
        now = datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=3)))
        data = build_provenance(
            templates=["secret /home/private"], fmt="jsonl", git=git, env=env, now=now
        )
        path = tmp_path / "provenance.json"
        write_provenance(path, data)
        assert capture_git(tmp_path) == {"commit": "a" * 40, "dirty": True}
    assert loads_json(path.read_text()) == data
    assert set(data) == {
        "schema",
        "arci_version",
        "python_implementation",
        "python_version",
        "system",
        "release",
        "machine",
        "format",
        "template_sha256",
        "started_at",
        "git",
        "ci",
    }
    assert data["ci"] == {k: "field" for k in CI_FIELDS}
    assert data["started_at"] == now.astimezone(UTC).isoformat()
    assert data["template_sha256"] == {"baseline": hash_bytes(b"secret /home/private")}
    assert "secret" not in path.read_text() and "/home/" not in path.read_text()
    data = build_provenance(templates=[], fmt="jsonl", git=None, env={"TOKEN": "secret"}, now=now)
    assert "ci" not in data and "git" not in data
    assert capture_git(tmp_path) is None
    with patch("arci.change_provenance.subprocess.run", side_effect=FileNotFoundError):
        assert capture_git(tmp_path) is None
