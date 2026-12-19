"""Disjoint history fixtures cannot produce enrollment, release or API authority."""

import json
from pathlib import Path

import pytest

from arci.hashing import canonical_json, hash_bytes
from arci.schema import Verdict
from bench.v4.internal_rehearsal import history as h
from bench.v4.internal_rehearsal import history_inputs
from bench.v4.internal_rehearsal.history_agent import respond


def test_synthetic_process_and_closed_authority(capsys: pytest.CaptureFixture[str]) -> None:
    assert h.main([]) == 0
    captured = capsys.readouterr()
    assert not captured.err
    report = json.loads(captured.out)
    assert report["domain"] == h.DOMAIN
    assert report["synthetic"] is True
    assert all(report[k] is False for k in ("eligible_for_ci", "qualified", "live_authorized"))
    assert "local_inventory" not in report
    assert report["revisions"] == 1001
    assert report["reference"] == dict(
        campaigns=1000,
        source_errors=1,
        reference_launches=14000,
        ledger_launches=13556,
        closing=50,
        max_window_excess=60,
        decisive=903,
        retained=902,
        lost=1,
        truncated=35,
        gates=h.retention(1000, 903, 902),
    )
    assert all(report["reference"]["gates"].values())
    assert report["controls"] == dict(regressions=50, improvements=50, launches=400)
    assert report["isolated_canary"]["reference_launches"] == 29
    assert report["isolated_canary"]["ledger_launches"] == 19
    assert report["isolated_canary"]["gates"]["coverage"] is False
    assert len(set(report["fixture_digests"].values())) == 3


def test_released_stops_and_failures() -> None:
    assert h.campaign("reference", 1, respond) == h.Observation(Verdict.PASS, 29)
    assert h.campaign("reference", 2, respond) == h.Observation(Verdict.INCONCLUSIVE, 41)
    assert h.campaign("reference", 7, respond) == h.Observation(Verdict.PASS, 11)
    assert h.campaign("reference", 18, respond) == h.Observation(Verdict.ERROR, 3)
    assert h.campaign("controls", 50, respond) == h.Observation(Verdict.BLOCK, 5)
    assert h.campaign("controls", 51, respond) == h.Observation(Verdict.PASS, 3)
    assert h.project([h.Observation(Verdict.ERROR, 3)])["closing"] == 0
    with pytest.raises(ValueError, match="command error"):
        h.campaign("reference", 18, lambda _: respond(0))


@pytest.mark.parametrize(
    ("decisive", "allowed"), [(100, 0), (131, 0), (132, 1), (168, 1), (169, 2), (1000, 2)]
)
def test_both_simultaneous_bounds(decisive: int, allowed: int) -> None:
    assert all(h.retention(1000, decisive, decisive - allowed).values())
    gates = h.retention(1000, decisive, decisive - allowed - 1)
    assert gates["retention"] and gates["absolute_loss"]
    assert not gates["retention_confidence"] or not gates["absolute_confidence"]


def test_incomplete_counts_and_point_misses() -> None:
    assert not h.retention(999, 100, 100)["coverage"]
    assert not h.retention(1000, 99, 99)["decisive"]
    assert not h.retention(1000, 100, 94)["retention"]
    assert not h.retention(1000, 1000, 989)["absolute_loss"]
    for bad in ((True, 1, 1), (5, 6, 4), (5, 4, 5), (5, 4, -1)):
        with pytest.raises(ValueError):
            h.retention(*bad)


def test_ambiguous_command_cannot_be_restarted(tmp_path: Path) -> None:
    stream = tmp_path / "fixture"
    attempts = 0

    def interrupted(revision: int) -> bytes:
        nonlocal attempts
        attempts += 1
        if attempts == 4:
            raise TimeoutError
        return respond(revision)

    with pytest.raises(TimeoutError):
        h.capture(stream, "canary", interrupted)
    raw = stream.read_bytes()
    with pytest.raises(ValueError, match="launch"):
        h.replay(stream, "canary", hash_bytes(raw), {})
    with pytest.raises(FileExistsError):
        h.capture(stream, "canary", respond)
    assert stream.read_bytes() == raw


def test_recovery_rejects_partial_reordered_or_padded_evidence(tmp_path: Path) -> None:
    stream = tmp_path / "fixture"
    digest = h.capture(stream, "canary", respond)
    assert h.replay(stream, "canary", digest, {}) == [h.Observation(Verdict.PASS, 29)]
    with pytest.raises(ValueError, match="changed"):
        h.replay(stream, "canary", digest, {0: respond(1)})
    with pytest.raises(ValueError, match="reordered"):
        h.replay(stream, "controls", digest, {})
    raw = stream.read_bytes()
    for altered in (
        raw + raw,
        raw[:-5],
        raw.replace(b"PASS", b"BLOCK"),
        raw.replace(b"canary 1", b"canary 2"),
        raw.replace(b"0 ", b"1 ", 1),
    ):
        stream.write_bytes(altered)
        with pytest.raises(ValueError, match="unwitnessed"):
            h.replay(stream, "canary", digest, {})
        with pytest.raises(ValueError):
            h.replay(stream, "canary", hash_bytes(altered), {})


def test_metadata_pin_and_missing_object_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commits = [f"{k:040x}" for k in range(1, 1002)]
    source = ("\n".join(commits) + "\n").encode()
    tasks = canonical_json({"tasks": list(range(100))})
    (tmp_path / "source.lock").write_bytes(source)
    (tmp_path / "panel.json").write_bytes(tasks)
    mirror = tmp_path / "mirror"
    mirror.mkdir()

    def local_git(repo: Path, *args: str) -> list[str]:
        assert repo == mirror
        if args[0] == "rev-parse":
            return ["true"]
        assert args[-1] == commits[-1] and "--first-parent" in args
        if "--objects" in args:
            assert "--missing=print" in args
            return [*commits, "?" + "d" * 40]
        return commits[::-1]

    monkeypatch.setattr(history_inputs, "_git", local_git)
    expected = hash_bytes(source), hash_bytes(tasks)
    assert history_inputs.inventory(tmp_path, mirror, *expected) == dict(
        commits=1001, tasks=100, missing_objects=1, shallow=True, builds_verified=False
    )
    commits[1], commits[2] = commits[2], commits[1]
    with pytest.raises(ValueError, match="nonconsecutive"):
        history_inputs.inventory(tmp_path, mirror, *expected)
    (tmp_path / "panel.json").write_bytes(tasks + b"\n")
    with pytest.raises(ValueError, match="digest"):
        history_inputs.inventory(tmp_path, mirror, *expected)


def test_private_inputs_stay_out_of_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert h.main(["--kit", str(tmp_path / "private")]) == 3
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == "Invalid internal history rehearsal.\n"
