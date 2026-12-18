"""No real selection or confirmation outcomes here."""

from __future__ import annotations

import gzip
import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pytest

from bench import ledger_study as ledger
from bench import low_study
from bench.v4 import confirmation, coordinator, screen


def test_distinct_later_round_and_verified_winner() -> None:
    first = screen.publication.ROUND + 1
    parent = dict(protocol=dict(round=first), registration="a" * 64)
    doc = dict(
        selected="bellman-5",
        failures=[],
        domain=screen.DOMAIN,
        stage="selection",
        registration=parent["registration"],
        qualified=False,
        live_authorized=False,
    )
    digest = ledger.digest(doc)
    coordinator.successor(parent, doc, digest, first + 1)
    for round_number in (first - 1, first):
        with pytest.raises(ValueError):
            coordinator.successor(parent, doc, digest, round_number)
    with pytest.raises(ValueError, match="unwitnessed"):
        coordinator.successor(parent, doc, "e" * 64, first + 1)
    for field, value in [
        ("selected", None),
        ("registration", "c" * 64),
        ("failures", ["miss"]),
        ("qualified", True),
        ("live_authorized", True),
        ("stage", "development"),
    ]:
        bad = {**doc, field: value}
        with pytest.raises(ValueError, match="did not advance"):
            coordinator.successor(parent, bad, ledger.digest(bad), first + 1)


def test_reject_missed_screen_before_writing(tmp_path: Path) -> None:
    with (
        patch("bench.v4.screen.run_screen", return_value=4),
        pytest.raises(ValueError, match="failed predecessor"),
    ):
        coordinator.lock(tmp_path, tmp_path, "a" * 64, screen.publication.ROUND + 1)
    assert not list(tmp_path.iterdir())


def test_atomic_install_and_resume(tmp_path: Path) -> None:
    path = tmp_path.resolve() / "bank/0001.bin"
    salt = ledger.digest([confirmation.DOMAIN, "1" * 64, "fixture", 1, 0])
    job = low_study.Job("fixture", 1, 0, 1, salt, {}, path, ("fixture",))
    body = b"0" * 70
    raw = bytes.fromhex(salt) + sha256(bytes.fromhex(salt) + body).digest() + body
    with patch("bench.v4.confirmation.checkpoint", return_value=raw) as generate:
        assert coordinator.materialize((job, "1" * 64)) == 1
        assert coordinator.materialize((job, "1" * 64)) == 0
        assert generate.call_count == 1
        with pytest.raises(ValueError, match="wrong seed"):
            coordinator.materialize((job, "4" * 64))
        path.write_bytes(raw[:-1] + b"4")
        with pytest.raises(ValueError):
            coordinator.materialize((job, "1" * 64))
        assert generate.call_count == 1 and path.read_bytes() != raw


def test_reject_unsafe_stores(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    (root / "unknown").touch()
    for location, key in [(root, "?"), (root, "1" * 64), (screen.HERE, "1" * 64)]:
        with pytest.raises(ValueError):
            coordinator.store(location, key, 1)


@pytest.mark.parametrize("passed", [True, False])
def test_replay_archived_on_success_or_miss(tmp_path: Path, passed: bool) -> None:
    digest = "4" * 64
    target = tmp_path / "result.json.gz"
    proof = dict(seed="a" * 64)
    checks = dict(guards=passed)
    obj = dict(
        results={},
        checks=checks,
        tapes=digest,
        domain=confirmation.DOMAIN,
        seed=proof["seed"],
        policy=confirmation.POLICY,
        campaigns=confirmation.TOTAL,
        simulation_pass=passed,
        eligible_for_ci=False,
        live_authorized=False,
        qualified=False,
    )
    with (
        patch("bench.v4.confirmation.replay", return_value=obj),
        patch("bench.v4.confirmation.audit", return_value=checks),
    ):
        assert coordinator.finish(tmp_path, proof, digest, target, lambda: None) == (
            0 if passed else 4
        )
        assert json.loads(gzip.decompress(target.read_bytes())) == dict(proof=proof, replay=obj)
        with pytest.raises(ValueError):
            coordinator.finish(tmp_path, proof, digest, target, lambda: None)
        obj["qualified"] = True
        with pytest.raises(ValueError, match="scope"):
            coordinator.finish(tmp_path, proof, digest, tmp_path / "bad.gz", lambda: None)


def test_corrupt_late_file_blocks_before_worker_pool(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    seed = "7" * 64
    job = list(confirmation.jobs(root, seed))[-1]
    job.path.parent.mkdir()
    job.path.write_bytes(b"wrong")
    with patch("bench.v4.coordinator.ProcessPoolExecutor") as pool, pytest.raises(ValueError):
        coordinator.store(root, seed, 1)
    assert not pool.called
