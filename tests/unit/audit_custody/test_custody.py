"""Public study records retained for historical replay, with no outcome generation."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from research.custody import (
    GATE2,
    HERE,
    NOTE,
    NOTE0,
    ROOT,
    STUDIES,
    pack,
    restored,
    verify,
)


def test_original_loaders_work_without_checkout_objects() -> None:
    original = os.environ.get("GIT_OBJECT_DIRECTORY")
    with restored() as env:
        folder = Path(env["GIT_OBJECT_DIRECTORY"])
        assert folder.is_dir() and "GIT_ALTERNATE_OBJECT_DIRECTORIES" not in env
        assert env["GIT_NO_REPLACE_OBJECTS"] == env["GIT_NO_LAZY_FETCH"] == "1"
        # Neither the worktree HEAD nor the private Note-0 author metadata is supplied.
        for query in ("HEAD", NOTE):
            absent = subprocess.run(
                ["git", "cat-file", "-e", query], env=env, cwd=ROOT, capture_output=True
            )
            assert absent.returncode != 0
        checked = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                "from bench.tuned_history import load\n"
                "from bench.real_changes import load_candidates\n"
                "print(len(load()), len(load_candidates()))",
            ],
            env=env,
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        assert checked.stdout.strip() == b"519 448"
    assert os.environ.get("GIT_OBJECT_DIRECTORY") == original
    assert not folder.exists()


def test_transport_and_data_have_separate_pins() -> None:
    index = "".join(f"{study.sha256}  {study.name}\n" for study in STUDIES)
    assert (HERE / "SHA256SUMS").read_text(encoding="ascii") == index
    for study in STUDIES:
        archive = (HERE / study.name).read_bytes()
        with pytest.raises(ValueError, match="archive checksum"):
            verify(study, archive[:-1])
    data = verify(NOTE0, (HERE / NOTE0.name).read_bytes())
    data["study-log.jsonl"] += b"\n"
    changed = pack(data)
    with pytest.raises(ValueError, match="manifest"):
        verify(replace(NOTE0, sha256=sha256(changed).hexdigest()), changed)
    data["../unexpected"] = b"ignored?"
    extra = pack(data)
    with pytest.raises(ValueError, match="unexpected member"):
        verify(replace(NOTE0, sha256=sha256(extra).hexdigest()), extra)


def test_pins_match_both_git_loaders() -> None:
    from bench import real_changes, tuned_history

    assert GATE2.root == tuned_history.COMMIT
    assert GATE2.folder == tuned_history.DIR
    assert [(len(paths), digest) for paths, digest in GATE2.groups] == [
        (519, tuned_history.DIGEST),
        (448, real_changes.CHANGE_DIGEST),
    ]


def test_note0_every_snapshot_matches_blind_recount_and_prefix_decisions() -> None:
    files = verify(NOTE0, (HERE / NOTE0.name).read_bytes())
    raw = files["recount-B/grades-B.jsonl"]
    assert sha256(raw).hexdigest() == (
        "42565e2a06c3e47321b914d02a28c28a7380506266d2194869aba5fd652908d7"
    )
    grades = [json.loads(line) for line in raw.splitlines()]
    blind = {(r["campaign"], r["round"], r["side"], r["task_id"]): r["outcome"] for r in grades}
    assert len(grades) == len(blind) == 256
    for case, stop, final in (("M2-NOTE", 1, "BLOCK"), ("M2-CONTROL", 6, "PASS")):
        base = f"campaigns/{case}/campaign"
        previous = None
        for i in range(stop + 1):
            folder = f"{base}/round-{i:03d}" if i else f"{base}/discovery"
            for side in ("baseline", "candidate") if i else ("baseline",):
                rows = files[f"{folder}/{side}.snapshot.jsonl"].splitlines()
                assert len(rows) == 16
                for line in rows:
                    row = json.loads(line)
                    assert row["outcome"] == blind.pop((case, i, side, row["task_id"]))
            if i:
                record = json.loads(files[f"{folder}/decision.json"])
                assert record["previous_sha256"] == previous
                assert record["rule_sha256"] == files[f"{base}/rule.sha256"].decode().strip()
                assert record["rounds_supplied"] == record["stopped_at_round"] == i
                assert record["verdict"] == (final if i == stop else "INCONCLUSIVE")
                assert record["history"][-1]["pairs"] == i * 16
                assert len(record["inputs"]) == 2 * i
                for item in record["inputs"]:
                    filename = f"{base}/round-{item['rounds'][0]:03d}/{item['arm']}.snapshot.jsonl"
                    assert item["sha256"] == sha256(files[filename]).hexdigest()
                previous = record["record_sha256"]
    assert not blind
