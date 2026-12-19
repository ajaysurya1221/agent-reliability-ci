"""Non-scoring checks for the observer's simultaneous descriptive family."""

from __future__ import annotations

import json
from importlib import import_module
from math import log, sqrt
from pathlib import Path
from typing import Any

import pytest

from bench import low_k10
from bench.v4 import confirmation
from bench.v4.assurance97 import breakdown
from bench.v4.reports import archive
from tests.unit.v4.test_archive_witness import RANDOM, ROUND, synthetic_lock


def test_normalized_calibration_is_distinct_from_tilted_development(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    breakdown.check_calibration()
    # All eight point fits met the target on their own calibration draws.
    fits = json.loads(low_k10.PATH.read_bytes())
    for key, row in fits["cells"].items():
        block, inc, passed = row["counts"]["both_law"]
        assert block + inc + passed == 200_000
        large = "/200/" in key
        assert passed * (72 if large else 40) <= 200_000
        assert block * (50 if large else 40) <= 200_000
    # The tilted validation results answer a different question. They are never
    # eligible to replace the comparator used on the confirmation draws.
    development = low_k10.PATH.parent / "v4" / "k10-dev.json"
    tilted = json.loads(development.read_bytes())
    assert len(tilted["cells"]) == 24
    for side, exceeded in (("PASS", 11), ("BLOCK", 12)):
        point_misses = 0
        for cell in tilted["cells"].values():
            estimate = cell["validation"][side]
            d = cell["target_denominators"][side]
            point_misses += int(estimate["matched"] * d > tilted["draws_per_split"])
            assert estimate["matched_interval"][0] * d <= tilted["units_per_one"]
        assert point_misses == exceeded
    monkeypatch.setattr(low_k10, "PATH", development)
    with pytest.raises(ValueError, match="wrong K10 calibration"):
        breakdown.check_calibration()
    mixed = tmp_path / "modified.json"
    fits["cells"]["B/200/2"]["critical_milli"]["law"]["pass_contract"] += 1
    mixed.write_bytes(archive.encode(fits))
    monkeypatch.setattr(low_k10, "PATH", mixed)
    with pytest.raises(ValueError, match="wrong K10 calibration"):
        breakdown.check_calibration()


def test_complete_family_and_no_surviving_subsets() -> None:
    cells = confirmation.roster()["low"]
    groups = breakdown.groups(cells)
    assert len(groups) == 45 and sum(k.startswith("law/") for k in groups) == 24
    assert groups["law/D/100/2/0.50"] == list(range(0, 432, 24))
    assert len(groups["loss/0.75"]) == 144
    assert len(groups["margin/2"]) == 216
    assert len(groups["design/200/2"]) == 108
    assert len(groups["design-loss/200/2/0.75"]) == 36
    assert breakdown.PER_TAIL == 0.05 / 114
    for bad in (cells[:-1], [cells[1], *cells[1:]]):
        with pytest.raises(ValueError, match="incomplete"):
            breakdown.groups(bad)
    with pytest.raises(ValueError, match="invalid low law"):
        breakdown.groups([dict(cells[0], target=-1), *cells[1:]])


def fixture(section: str, n: int = 3) -> tuple[breakdown.Panel, Any, Any]:
    np = pytest.importorskip("numpy")
    grid = confirmation.roster()[section]
    panel = breakdown.Panel(section, grid)
    width = len(grid)
    tape = np.ones((n, width, 70), np.uint8)
    tape[:, :, 0] = 5
    tape[:, :, 9:69] = 11
    tape[:, :, 69] = 5
    # Synthetic chronology only. No outcomes are drawn from a registered seed.
    seed = archive.digest([breakdown.DOMAIN, "synthetic/1"])
    order = breakdown.order(seed, section, 2000, n, width)
    original = import_module("bench.v4.confirmation")._order
    assert np.array_equal(
        order, original(archive.digest([confirmation.DOMAIN, seed]), section, 2000, n, width)
    )
    return panel, tape, order


def test_all_18_replicates_count_as_one_observation_per_stream() -> None:
    np = pytest.importorskip("numpy")
    panel, tape, order = fixture("low")
    target = panel.targets
    tape[0, :, 1] = target
    tape[0, :, 21:45] = 10 + target[:, None]
    tape[1, :, 2] = target
    tape[:, :, 5] = target  # both_law is its own fixed-look diagnostic.
    panel.add(tape[:1], order[:1])
    with pytest.raises(ValueError, match="insufficient"):
        panel.finish()
    panel.add(tape[1:], order[1:])
    report = panel.finish()
    assert len(report) == 45
    assert sum("candidate_launches" in item for item in report.values()) == 24
    for key, row in report.items():
        size = row["per_stream"]
        assert row["streams"] == 3 and row["admissions"] == 3 * size
        assert row["candidate_minus_raw"] == dict(
            sum=0, squares=2 * size**2, mean=0, lower=-1, upper=1
        )
        if key.startswith("law/"):
            cost = row["candidate_launches"]
            assert size == 18 and cost["mean"] == 5 and cost["squares"] == 3 * (5 * 18) ** 2
            assert "lower" not in cost and cost["upper"] == 41
        a = row["arms"]
        assert a["candidate"]["correct"] == a["K10"]["correct"] == size
        assert a["candidate"]["inconclusive"] == 2 * size
        assert a["candidate"]["wrong"] == 0
        assert a["both_law"]["correct"] == 3 * size
        assert a["both_law"]["mean_launches"] == a["K10"]["mean_launches"] == 20
    # A partitioned and one-shot traversal give identical integer moments.
    replay = breakdown.Panel("low", panel.cells)
    replay.add(np.ascontiguousarray(tape), order)
    assert report == replay.finish()


def test_stream_level_bernstein_and_cost_bound() -> None:
    panel, tape, order = fixture("low", 300)
    tape[0, :, 1] = panel.targets
    tape[0, :, 21:45] = 10 + panel.targets[:, None]
    tape[1, :, 2] = panel.targets
    panel.add(tape, order)
    report = panel.finish()["law/B/200/2/0.75"]
    t = log(2 * 114 / 0.05)
    radius = sqrt(2 * (2 / 299) * t / 300) + 7 * 2 * t / (3 * 299)
    assert report["candidate_minus_raw"]["upper"] == pytest.approx(radius)
    assert report["candidate_minus_raw"]["lower"] == pytest.approx(-radius)
    assert report["candidate_launches"]["upper"] == pytest.approx(5 + 7 * 38 * t / (3 * 299))


def test_marks_legacy_and_fitted_boundary_errors_separately() -> None:
    panel, tape, order = fixture("boundary")
    tape[0, :, 2:9] = 2
    tape[1, :, 2:9] = 0
    tape[1, :8, 5] = 1
    panel.add(tape, order)
    report = panel.finish()
    assert len(report) == 16
    for key, row in report.items():
        raw = row["arms"]["K10"]
        assert raw["false_pass"] == raw["false_block"] == 1 / 3
        if key.startswith("concentrated_boundary"):
            assert set(row["arms"]).isdisjoint(breakdown.DIAGNOSTICS)
        else:
            assert row["arms"]["both_law"]["false_block"] == 0
            assert row["arms"]["both_law"]["false_pass"] == 1 / 3
        assert row["target_pass"] == (1 / 72 if "/200/" in key else 1 / 40)
        assert row["target_block"] == (1 / 50 if "/200/" in key else 1 / 40)
    tape[1, 8, 5] = 1
    with pytest.raises(ValueError, match="concentrated"):
        panel.add(tape, order)


def test_ledger_history_and_counts_match_registered_replay() -> None:
    np = pytest.importorskip("numpy")
    panel, tape, order = fixture("low")
    tape[:, :, 0] = 41
    tape[:, :, 1] = 2
    tape[:, :, 21:33] = 12
    tape[:, :, 33:45] = 10
    tape[0, :, 33:45] = 13  # Count the ERROR in the denominator.
    tape[2, :, 69] = 0  # Most assignments fall back to capped Apex.
    panel.add(tape, order)
    locked = confirmation.Cohort("low", panel.cells)
    locked.add(tape, order)
    reference = locked.finish()
    report = panel.finish()
    by_law = [row for k, row in report.items() if k.startswith("law/")]
    correct = sum(r["arms"]["candidate"]["correct"] for r in by_law)
    raw = sum(r["arms"]["K10"]["correct"] for r in by_law)
    assert correct - raw == reference["limits"]["vs_K10"]["sum"]
    totals = [
        sum(r["arms"]["candidate"][k] for r in by_law)
        for k in ("block", "inconclusive", "passed", "errors")
    ]
    assert (
        totals == np.array([r["counts"]["candidate"] for r in reference["cells"]]).sum(0).tolist()
    )
    assert totals[3] > 0 and sum(totals) == 3 * 432
    assert sum(r["arms"]["candidate"]["launches"] for r in by_law) == sum(
        r["launches"]["candidate"] for r in reference["cells"]
    )


def test_bad_order_and_impossible_fixtures_fail() -> None:
    panel, tape, order = fixture("low")
    with pytest.raises(ValueError):
        panel.add(tape, order * 0)
    for col, bad in ((69, 4), (69, 2), (2, 3), (8, 3), (33, 0)):
        forged = tape.copy()
        forged[0, 0, col] = bad
        with pytest.raises(ValueError):
            panel.add(forged, order)
    assert panel.streams == 0


def test_cli_refuses_incomplete_archive(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lock = tmp_path.resolve() / "synthetic.json"
    reg = synthetic_lock(lock)
    args = [
        "--snapshot",
        str(tmp_path.resolve()),
        "--lock",
        str(lock),
        "--registration",
        reg,
        "--round",
        str(ROUND),
        "--randomness",
        RANDOM,
        "--tape-sha256",
        "d" * 64,
    ]
    assert breakdown.main(args) == 3
    out = capsys.readouterr()
    assert "inventory" in out.err and not out.out
