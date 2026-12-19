"""Replay mechanics on synthetic tapes only. No registered or held-out data."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bench import ledger_study as ls
from bench import low_stats, low_study
from bench.night_eval_stats import Row
from bench.v4 import confirmation as c

KEY = ls.digest("offline-v4-layout-test-only")


def test_exact_schedule_and_disjoint_domains(tmp_path: Path) -> None:
    grid = c.roster()
    jobs = list(c.jobs(tmp_path, KEY))
    assert len(jobs) == len({j.path for j in jobs}) == len({j.seed for j in jobs}) == 13_344
    assert sum(j.count for j in jobs) == c.TOTAL == 133_440_000
    for name, width in low_stats.WIDTH.items():
        assert sum(j.count for j in jobs if j.section == name) == width * low_study.COUNTS[name]
    assert len(grid["low"]) == 18 * 24
    assert sum(j.spec.get("full_agentstats", False) for j in jobs) == 72
    assert all(j.spec.get("family") not in ("transport", "transfer") for j in jobs)
    with pytest.raises(ValueError, match="smoke seed"):
        next(c.jobs(tmp_path, ls.digest(c.SMOKE)))
    with pytest.raises(ValueError, match="digest"):
        next(c.jobs(tmp_path, "ab"))
    job = jobs[0]
    assert job.seed == ls.digest([c.DOMAIN, KEY, "stress", 0, 0])
    for bad in (
        replace(job, index=1),
        replace(job, offset=1),
        replace(job, count=10),
        replace(job, finalists=("reference",)),
        replace(job, spec=dict(job.spec, n=9)),
    ):
        with pytest.raises(ValueError, match="unsupported"):
            c.checkpoint(bad, seed=KEY)


def test_partial_or_corrupt_certificate_cannot_generate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError, match="root entries"):
        c.replay(tmp_path, KEY, "f" * 64)
    job = next(c.jobs(tmp_path, KEY))

    for name in c.roster():
        (tmp_path / name).mkdir()
    with pytest.raises(ValueError, match="shard inventory"):
        c.storage_digest(tmp_path, KEY)
    job.path.write_bytes(b"short")
    with pytest.raises(ValueError, match="checkpoint size"):
        c.read_checkpoint(job)
    salt = bytes.fromhex(job.seed)
    body = bytes(70 * job.count)
    data = salt + sha256(salt + body).digest() + body
    job.path.write_bytes(data)
    assert c.read_checkpoint(job) == data

    def different_digest(root: Path, seed: str) -> str:
        return sha256(data).hexdigest()

    monkeypatch.setattr(c, "storage_digest", different_digest)
    with pytest.raises(ValueError, match="externally pinned"):
        c.replay(tmp_path, KEY, "0" * 64)
    for altered in (data[:-1] + b"\x01", bytes(32) + sha256(bytes(32) + body).digest() + body):
        job.path.write_bytes(altered)
        with pytest.raises(ValueError, match="identity or checksum"):
            c.read_checkpoint(job)


def _fixtures(width: int) -> tuple[Any, Any]:
    """Natural PASS at round 20, eligible history and divergent early routes."""
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    tape = np.full((3, width, 70), 2, np.uint8)
    tape[:, :, 0] = 41
    tape[:, :, 9:69] = 11
    tape[:, :, 21:33] = 12  # Direct PASS at round 2.
    tape[:, :, 33:45] = 10  # Local BLOCK at round 2.
    tape[:, :, 69] = 5
    return tape, np.stack([np.roll(np.arange(width), j) for j in range(3)])


def test_boundary_direct_and_observed_overlap_without_shared_credit() -> None:
    grid = c.roster()["boundary"]
    data, order = _fixtures(16)
    cohort = c.Cohort("boundary", grid)
    cohort.add(data, order)
    report = cohort.finish()
    assert report["routes"] == {"direct": 24, "local": 15, "prior": 9}
    assert report["forced_cold"]["launches"] == 15
    assert report["cold"]["launches"] == 15
    rows = report["cells"]
    assert len(rows[0]["intervals"]) == 7 and len(rows[8]["intervals"]) == 1
    assert all(r["counts"]["candidate"] == [0, 0, 3, 0] for r in report["enabled"])
    assert any(r["counts"]["candidate"][0] for r in rows)
    assert all(r["launches"]["apex"] == 123 for r in rows)
    assert sum(r["launches"]["prior"] for r in rows) <= 3 * 16 * 20
    c.validate_cohort("boundary", grid, report, 3)
    report["forced_excess"] = 61
    with pytest.raises(ValueError, match="window"):
        c.validate_cohort("boundary", grid, report, 3)
    report["forced_excess"] = 0
    report["enabled"][0]["error"][0]["allowed"] = 0.5
    with pytest.raises(ValueError):
        c.validate_cohort("boundary", grid, report, 3)


def test_bad_chronology_bits_and_diagnostic_contamination() -> None:
    cells = c.roster()["boundary"]
    data, order = _fixtures(16)
    with pytest.raises(ValueError, match="chronology"):
        c.Cohort("boundary", cells).add(data, order * 0)
    for col, value in ((69, 4), (69, 2), (69, 8), (1, 3), (0, 40), (21, 0), (33, 0)):
        altered = data.copy()
        altered[0, 0, col] = value
        with pytest.raises(ValueError):
            c.Cohort("boundary", cells).add(altered, order)
    data[0, 8, 3] = 1
    with pytest.raises(ValueError, match="concentrated"):
        c.Cohort("boundary", cells).add(data, order)


def test_synthetic_full_width_counts_not_powered_evidence() -> None:
    grid = c.roster()
    observed: Row = {}
    rebuilt: Row = {}
    for name, cells in grid.items():
        data, order = _fixtures(len(cells))
        cohort = c.Cohort(name, cells)
        cohort.add(data, order)
        observed[name] = cohort.finish()
        rebuilt[name] = c.validate_cohort(name, cells, observed[name], 3)
    flags = c.decisions(rebuilt)
    assert flags == low_stats.check(observed)
    assert not all(flags.values())
    assert flags["window"] and flags["cap"]
    assert not flags["directions"] and not flags["guards"]
    with pytest.raises(ValueError, match="stream count"):
        c.audit(observed)
    # Both raw tails matter at the strict parity threshold.
    gap = rebuilt["low"]["limits"]["vs_K10"]
    gap.update(lower=-0.009, upper=0.010)
    assert not c.decisions(rebuilt)["low_parity_or_lead"]
    gap.update(upper=0.009)
    assert c.decisions(rebuilt)["low_parity_or_lead"]
    gap.update(lower=-0.01)
    assert not c.decisions(rebuilt)["low_parity_or_lead"]
    rebuilt["boundary"]["cells"][0]["intervals"].pop("K10")
    with pytest.raises(ValueError, match="families"):
        c.decisions(rebuilt)
