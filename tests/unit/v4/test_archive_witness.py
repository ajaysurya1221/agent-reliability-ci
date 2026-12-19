"""The observer has no runtime dependency on the producer. Only these tests compare them."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from bench import ledger_study, low_study
from bench.v4 import confirmation, coordinator, rehearsal
from bench.v4.reports import archive as witness

ROUND = 7_000_001
RANDOM = sha256(b"synthetic beacon for archive tests only").hexdigest()
SEED = sha256(b"tiny synthetic checkpoint test only").hexdigest()


def synthetic_lock(path: Path, **changes: Any) -> str:
    # Bind to the public predecessor and exact protocol, without generating any draws.
    source = Path(confirmation.__file__).with_name("evidence") / "registration.json"
    parent = json.loads(source.read_bytes())
    fields = dict(
        domain=coordinator.DOMAIN,
        stage="confirmation",
        round=ROUND,
        parent=parent["registration"],
        screen_result=ledger_study.digest(json.loads(source.with_name("result.json").read_bytes())),
        inputs={
            **parent["protocol"]["inputs"],
            "CONFIRMATION.md": rehearsal.hash_input(source.parent.parent / "CONFIRMATION.md"),
        },
        runtime=parent["protocol"]["runtime"],
        policy=confirmation.POLICY,
        gate=confirmation.GATE,
        roster=confirmation.ROSTER,
        counts=low_study.COUNTS,
        shard=low_study.SHARD,
        block=ledger_study.BLOCK,
        campaigns=confirmation.TOTAL,
        tape_domain=confirmation.DOMAIN,
        qualified=False,
        live_authorized=False,
    )
    fields.update(changes)
    registration = ledger_study.digest(fields)
    path.write_bytes(ledger_study.encode(dict(protocol=fields, registration=registration)) + b"\n")
    return registration


def test_complete_schedule_and_external_master_binding(tmp_path: Path) -> None:
    lock = tmp_path.resolve() / "lock.json"
    reg = synthetic_lock(lock)
    seed = witness.reviewed_seed(lock, reg, ROUND, RANDOM)
    assert seed == ledger_study.digest([coordinator.DOMAIN, reg, RANDOM])
    count = 0
    for shard, job in zip(witness.schedule(seed), confirmation.jobs(tmp_path, seed), strict=True):
        assert shard.section == job.section
        assert job.path == tmp_path / shard.section / shard.name
        assert shard.salt == bytes.fromhex(job.seed)
        assert 64 + job.count * 70 == witness.LENGTH
        count += 1
    assert count == 13_344 and count * 10_000 == confirmation.TOTAL
    for bad, number, entropy in [
        ("e" * 64, ROUND, RANDOM),
        (reg, ROUND + 1, RANDOM),
        (reg, ROUND, "e" * 63),
        (reg, witness.PARENT_ROUND, RANDOM),
        (reg.upper(), ROUND, RANDOM),
    ]:
        with pytest.raises(ValueError):
            witness.reviewed_seed(lock, bad, number, entropy)


@pytest.mark.parametrize(
    "change",
    [
        {"stage": "selection"},
        {"policy": "reference"},
        {"qualified": 0},
        {"gate": 5.0},
        {"live_authorized": True},
        {"counts": {"stress": 1}},
        {"inputs": {}},
        {"runtime": {}},
        {"screen_result": "not a digest"},
        {"screen_result": "a" * 64},
        {"parent": "0" * 64},
        {"campaigns": 0},
        {"extra": 0},
    ],
)
def test_reject_self_consistent_wrong_protocol(tmp_path: Path, change: dict[str, Any]) -> None:
    lock = tmp_path.resolve() / "lock.json"
    reg = synthetic_lock(lock, **change)
    with pytest.raises(ValueError):
        witness.reviewed_seed(lock, reg, ROUND, RANDOM)


def test_reject_rehashed_protocol_replacement(tmp_path: Path) -> None:
    lock = tmp_path.resolve() / "lock.json"
    synthetic_lock(lock)
    inputs = json.loads(lock.read_bytes())["protocol"]["inputs"]
    inputs["CONFIRMATION.md"] = "b" * 64
    reg = synthetic_lock(lock, inputs=inputs)
    with pytest.raises(ValueError, match="changed confirmation protocol"):
        witness.reviewed_seed(lock, reg, ROUND, RANDOM)


def test_reject_ambiguous_json_and_linked_lock(tmp_path: Path) -> None:
    lock = tmp_path.resolve() / "lock.json"
    reg = synthetic_lock(lock)
    raw = lock.read_bytes()
    for bad in (raw + b"\n", raw.replace(b'"gate":5', b'"gate":4,"gate":5')):
        lock.write_bytes(bad)
        with pytest.raises(ValueError, match="noncanonical"):
            witness.reviewed_seed(lock, reg, ROUND, RANDOM)
    lock.write_bytes(raw)
    os.link(lock, lock.with_name("alias.json"))
    with pytest.raises(ValueError, match="regular file"):
        witness.reviewed_seed(lock, reg, ROUND, RANDOM)


def tiny(root: Path, monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    monkeypatch.setattr(witness, "COHORTS", (("stress", 2, 4), ("historical", 1, 2)))
    monkeypatch.setattr(witness, "FILES", 5)
    monkeypatch.setattr(witness, "RUNS", 2)
    monkeypatch.setattr(witness, "LENGTH", 64 + 2 * 70)
    paths = []
    for i, job in enumerate(witness.schedule(SEED)):
        path = root / job.section / job.name
        path.parent.mkdir(parents=True, exist_ok=True)
        body = bytes([i]) * 140
        path.write_bytes(job.salt + sha256(job.salt + body).digest() + body)
        paths.append(path)
    return paths


def test_body_headers_and_schedule_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path.resolve()
    paths = tiny(root, monkeypatch)
    expected = sha256(b"".join(path.read_bytes() for path in paths)).hexdigest()
    assert expected != sha256(b"".join(path.read_bytes() for path in sorted(paths))).hexdigest()
    assert witness.tape_digest(root, SEED) == expected
    with pytest.raises(ValueError, match="salt"):
        witness.tape_digest(root, RANDOM)
    raw = paths[-1].read_bytes()
    for bad in (
        raw[:-1],
        raw + b"\0",
        raw[:-1] + b"a",
        raw[:32] + bytes(32) + raw[64:],
        paths[0].read_bytes(),
    ):
        paths[-1].write_bytes(bad)
        with pytest.raises(ValueError):
            witness.tape_digest(root, SEED)


@pytest.mark.parametrize("fault", ["missing", "unexpected", "extra_dir", "hardlink", "swap"])
def test_reject_noncanonical_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    root = tmp_path.resolve() / "snapshot"
    paths = tiny(root, monkeypatch)
    if fault == "missing":
        paths[1].unlink()
    elif fault == "unexpected":
        paths[0].with_suffix(".backup").touch()
    elif fault == "extra_dir":
        (root / "unknown").mkdir()
    elif fault == "hardlink":
        os.link(paths[1], tmp_path / "alias")
    else:
        # Detect a late replacement even if its size and bytes are identical.
        read = witness.read_file

        def changed(path: Path, stamp: witness.Identity) -> bytes:
            data = read(path, stamp)
            if path == paths[-1]:
                copy = tmp_path / "new"
                copy.write_bytes(paths[0].read_bytes())
                copy.replace(paths[0])
            return data

        monkeypatch.setattr(witness, "read_file", changed)
    with pytest.raises(ValueError):
        witness.tape_digest(root, SEED)


def test_reject_links_even_when_contents_match(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path.resolve() / "snapshot"
    paths = tiny(root, monkeypatch)
    link = root.with_name("redirect")
    try:
        link.symlink_to(root, target_is_directory=True)
    except OSError as exc:
        if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
            pytest.skip("Windows test account cannot create directory links")
        raise
    with pytest.raises(ValueError):
        witness.tape_digest(link, SEED)
    moved = paths[0].rename(root.with_name("moved"))
    paths[0].symlink_to(moved)
    with pytest.raises(ValueError):
        witness.tape_digest(root, SEED)


@pytest.mark.parametrize(
    ("mode", "attr"), [(stat.S_IFLNK, 0), (stat.S_IFREG, 0x400), (stat.S_IFDIR, 0x400)]
)
def test_platform_link_flags(mode: int, attr: int) -> None:
    info = Mock(spec=os.stat_result, st_mode=mode, st_nlink=1, st_file_attributes=attr)
    with pytest.raises(ValueError):
        witness.identity(info, directory=mode == stat.S_IFDIR)


def test_prints_only_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    root = tmp_path.resolve()
    lock = root / "lock.json"
    reg = synthetic_lock(lock)
    snapshot = root / "snapshot"
    for cohort, _, _ in witness.COHORTS:
        (snapshot / cohort).mkdir(parents=True)
    schedule = witness.schedule

    def first_only(seed: str) -> Iterator[witness.Shard]:
        yield next(schedule(seed))

    monkeypatch.setattr(witness, "schedule", first_only)
    monkeypatch.setattr(witness, "FILES", 1)
    job = next(confirmation.jobs(snapshot, ledger_study.digest([coordinator.DOMAIN, reg, RANDOM])))
    salt = bytes.fromhex(job.seed)
    body = bytes(job.count * 70)
    raw = salt + sha256(salt + body).digest() + body
    job.path.write_bytes(raw)
    assert (
        witness.main(
            [
                "--snapshot",
                str(snapshot),
                "--lock",
                str(lock),
                "--registration",
                reg,
                "--round",
                str(ROUND),
                "--randomness",
                RANDOM,
            ]
        )
        == 0
    )
    output = capsysbinary.readouterr()
    assert output.out == sha256(raw).hexdigest().encode("ascii") + b"\n" and output.err == b""


def test_isolated_observer_has_no_fallback(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    lock = root / "lock.json"
    reg = synthetic_lock(lock)
    run = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            witness.__file__,
            "--snapshot",
            str(root),
            "--lock",
            str(lock),
            "--registration",
            reg,
            "--randomness",
            RANDOM,
            "--round",
            str(ROUND),
        ],
        capture_output=True,
        check=False,
        cwd=root,
        timeout=15,
    )
    assert run.returncode == 3 and run.stdout == b"" and b"cohort inventory" in run.stderr
    assert list(root.iterdir()) == [lock]
