"""Synthetic generated roster, process observations and release-gate isolation."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from arci.hashing import canonical_json
from arci.launch_ledger import POLICY, check_windows
from bench.frontier import online, shadow
from bench.frontier.shadow_workload import roster
from bench.sparse_arrays import Design
from bench.v4 import control, scalar
from bench.v4.internal_rehearsal import generated as gen
from bench.v4.internal_rehearsal import generated_agent, generated_wheel
from bench.v4.pilot import replay


def test_fixture_action_and_disjoint_roster() -> None:
    stream = scalar.Stream(control.OPTIONS["bellman"])
    routes: set[str] = set()
    charges: list[int] = []
    tasks: set[str] = set()
    controls = 0
    for i, slot in enumerate(roster(generated_wheel.SEED), 1):
        job = json.loads(gen.job(slot, i, {}))
        assert job["domain"] == gen.DOMAIN
        if slot.control:
            assert i <= 64 and not job["faults"]
            controls += 1
        for task in slot.tasks():
            tasks.add(task.identifier)
            assert task.grade(generated_agent.answer(task.prompt, task.sandbox, False))
            assert not task.grade(generated_agent.answer(task.prompt, task.sandbox, True))
        rows = [(1, int(j >= job["faults"])) for j in range(slot.n)]
        routes.add(online.route(stream.history, stable=stream.stable, required=5))
        result = stream.step(Design(slot.family, slot.n, slot.points), [rows] * 20)
        charges.append(result.launches)
    assert routes == {"local", "prior", "direct"}
    assert len(tasks) == 12000 and len(charges) == 80 and controls == 16
    assert sum(charges) == 708 and check_windows(charges) <= 60
    assert not any(gen.FLAGS.values())


def test_command_and_journal(tmp_path: Path) -> None:
    sequence, slot = next(
        (i, s)
        for i, s in enumerate(roster(generated_wheel.SEED), 1)
        if i > 10 and not s.control and i % 3 == 0
    )
    source = gen.job(slot, sequence, {})
    file = tmp_path / "current.json"
    file.write_bytes(source)
    for n, arm in ((0, "baseline"), (1, "candidate"), (1, "baseline")):
        variant = "new" if arm == "candidate" else "old"
        folder = tmp_path / slot.campaign_id / ("discovery" if n == 0 else "round-001")
        folder.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                sys.executable,
                "-IB",
                str(generated_wheel.AGENT),
                str(file),
                variant,
                str(folder / f"{arm}.snapshot.jsonl"),
            ],
            check=True,
            env={**os.environ, "ARCI_CHANGE_ROUND": str(n), "ARCI_CHANGE_ARM": arm},
        )
    calls = gen.dispatches(tmp_path, slot, sequence, 3, source)
    assert [d.arm for d in calls] == ["baseline", "candidate", "baseline"]
    assert all(d.requests == slot.n and d.paid == 0 for d in calls)
    with pytest.raises(ValueError, match="incomplete"):
        gen.dispatches(tmp_path, slot, sequence, 5, source)
    with pytest.raises(ValueError, match="journal"):
        gen.dispatches(tmp_path, slot, sequence, 3, source + b" ")
    (tmp_path / slot.campaign_id / "discovery" / "baseline.snapshot.jsonl").write_bytes(b"altered")
    with pytest.raises(ValueError, match="journal"):
        gen.dispatches(tmp_path, slot, sequence, 3, source)


def test_pre_discovery_commitment() -> None:
    slot = roster(generated_wheel.SEED)[0]
    stream = "b" * 64
    pins = dict(
        stream=stream,
        registration_sha256="c" * 64,
        quote_sha256="d" * 64,
        policy_sha256="e" * 64,
        tables_sha256=generated_wheel.TABLES,
    )
    before = replay.State(pins["registration_sha256"], "f" * 64)
    expected = gen.opening(slot, before, pins)
    assert expected["deadline"] == 9 and expected["route"] == "local"
    gen.check_opening(json.loads(canonical_json(expected)), expected)
    for key in ("quote_sha256", "policy_sha256", "stream", "registration_sha256", "tables_sha256"):
        altered = json.loads(canonical_json(expected))
        altered["admission"]["enrollment"][key] = "0" * 64
        with pytest.raises(ValueError, match="admission"):
            gen.check_opening(altered, expected)
    for key, val in (("campaign_sha256", "1" * 64), ("completed", False), ("opening_credit", 60)):
        altered = json.loads(canonical_json(expected))
        altered["admission"][key] = val
        with pytest.raises(ValueError, match="admission"):
            gen.check_opening(altered, expected)
    with pytest.raises(ValueError, match="admission"):
        gen.check_opening(dict(expected, deadline=20), expected)


def test_must_replay_the_same_64_entries() -> None:
    # Only checkpoint binding is under test. These placeholders are not valid receipts.
    receipt = shadow.Receipt(
        stream="1" * 64,
        policy=POLICY,
        sequence=1,
        campaign_sha256="2" * 64,
        opening=0,
        limit=19,
        attempts=3,
        verdict="BLOCK",
        manifest_sha256="3" * 64,
        charged=3,
        balance=17,
        previous_sha256="4" * 64,
        sha256="5" * 64,
    )
    entry = shadow.Entry(receipt=receipt, exit_code=1, dispatches=[])
    index = shadow.Archive(
        registration_sha256="6" * 64,
        review_sha256="7" * 64,
        head_sha256=receipt.sha256,
        entries=[entry] * 64,
    )
    gen.check_prefix(index, None)
    checkpoint = gen.Checkpoint(index.checkpoint(64), "8" * 64)
    with pytest.raises(ValueError, match="prefix"):
        gen.check_prefix(index, checkpoint)
    index.entries.extend([entry] * 16)
    gen.check_prefix(index, checkpoint)
    index.entries[63] = entry.model_copy(update=dict(exit_code=2))
    with pytest.raises(ValueError, match="prefix"):
        gen.check_prefix(index, checkpoint)


def test_reject_unpinned_interpreter() -> None:
    with pytest.raises(ValueError, match="POSIX"):
        gen.run(Path("python"))
