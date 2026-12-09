"""Tests for tables.py on hand-made count rows. No registered data is read."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gate0
import tables

GATES = gate0.GATES


def row(
    cls: str,
    n: int,
    *,
    setup: str = "a",
    loss: int | None = 0,
    version: str = "real",
    splits: int = 200,
    more: int = 0,
    less: int = 0,
    block: int = 0,
    widths: tuple[tuple[int, int], ...] = ((10, 200),),
) -> dict[str, Any]:
    stats = {"claims_more": more, "claims_less": less, "lo_sum": 0, "hi_sum": 0}
    return {
        "class": cls,
        "version": version,
        "old": setup,
        "new": setup,
        "loss": loss,
        "set": "all" if n == 500 else "s0",
        "n": n,
        "k": 5,
        "splits": splits,
        "drop_sum": 0,
        "gates": {gate: [block, splits - block, 0] for gate in GATES},
        "interval": {
            name: {**stats, "width": [list(pair) for pair in widths]}
            for name in ("shipped", "wide")
        },
    }


def test_median_width_is_the_true_median() -> None:
    assert tables.median_width([row("A", 500, widths=((10, 1),))], "shipped") == 5.0
    assert tables.median_width([row("A", 500, widths=((10, 1), (12, 1)))], "shipped") == 5.5
    assert tables.median_width([row("A", 500, widths=((10, 2), (12, 1)))], "shipped") == 5.0
    assert tables.median_width([row("A", 500, widths=((10, 1), (12, 2)))], "shipped") == 6.0
    assert (
        tables.median_width([row("A", 500, widths=((8, 2), (10, 1), (13, 3)))], "shipped") == 5.75
    )
    assert tables.median_width([], "shipped") is None


def test_limit_is_two_and_a_half_percent_inclusive() -> None:
    assert tables.within(60, 2400) is True
    assert tables.within(61, 2400) is False
    assert tables.within(0, 0) is None
    assert tables.every([True, None]) is None
    assert tables.every([True, False]) is False
    assert tables.every([None, False]) is False  # a failure stands even with an empty cell
    assert tables.every([]) is True


def counts(more_500: int, block_5pt: int) -> list[dict[str, Any]]:
    rows = [row("A", 500, more=more_500), row("A", 50, less=5)]
    rows += [row("A", 500, version="shuffle-0", more=199), row("A", 500, version="shuffle-10")]
    for n in (500, 50):
        for loss in (2, 5, 10):
            rows.append(row("B", n, loss=loss, block=block_5pt if (n, loss) == (500, 5) else 0))
    return rows


def test_criteria_read_the_registered_cells() -> None:
    found = tables.criteria(counts(5, 140))["shipped"]
    assert found["C1"]["n500"] == {"says_loss": 5, "says_gain": 0, "comparisons": 200}
    assert found["C1"]["n50"] == {"says_loss": 0, "says_gain": 5, "comparisons": 200}
    assert found["C1_met"] is True  # 5 of 200 is exactly 2.5%; shuffled rows are not counted
    assert found["C1_over"] == []
    assert found["C2_met"] is True
    assert found["C3"] == [140, 200] and found["C3_met"] is True
    worse = tables.criteria(counts(6, 139))["shipped"]
    assert worse["C1_met"] is False and worse["C3_met"] is False
    assert worse["C1_over"] == ["n500|says_loss"]
    # Nothing to judge is not the same as holding.
    empty = tables.criteria([row("A", 500)])["shipped"]
    assert empty["C1_met"] is None and empty["C2_met"] is None and empty["C3_met"] is None


def test_same_by_version_orders_versions_by_number() -> None:
    found = tables.same_by_version(counts(5, 140))["shipped|n500"]
    assert found["real"] == [5, 0, 200]
    assert found["shuffled"] == [[199, 0, 200], [0, 0, 200]]  # shuffle-0 before shuffle-10
    assert found["shuffled_total"] == [199, 0, 400]
    assert found["shuffled_at_least_real"] == 1


def test_c1_by_setup_counts_setups_over_the_limit() -> None:
    rows = [row("A", 500, setup=name, more=more) for name, more in (("a", 0), ("b", 6), ("c", 5))]
    found = tables.c1_by_setup(rows)["n500|says_loss"]
    assert found["pooled"] == [11, 600]
    assert found["setups_over_limit"] == 1
    assert found["leave_one_setup_out_percent"] == [1.25, 2.75]


def test_run_effect_matches_a_direct_calculation() -> None:
    names = tuple(f"t{i}" for i in range(6))
    runs = (0b000111, 0b001011, 0b000111, 0b110011, 0b000011, 0b000111, 0, 0b111111, 0b1, 0b11)
    data = gate0.Data(names, {"x": runs, "flat": (0b000111,) * 10})
    params = gate0.Params(subsets=0, spread_shuffles=19)
    run_rows = gate0.run_rows(data, params)
    spreads = [r for setup in data.runs for r in gate0.rows_spread(data, params, setup)]
    found = tables.run_effect(run_rows, spreads)
    assert found["left_out"] == ["flat"]  # its tasks never vary, so it has no ratio
    totals = [run.bit_count() for run in runs]
    mean = sum(totals) / 10
    variance = sum((t - mean) ** 2 for t in totals) / 9
    expected = 0.0
    for i in range(6):
        s = sum(run >> i & 1 for run in runs)
        expected += s * (10 - s) / 90
    assert abs(found["per_setup"]["x"]["ratio"] - variance / expected) < 1e-12
    assert found["pooled"]["shuffled_versions"] == 19
    assert 0 < found["pooled"]["p_value"] <= 1
    assert tables.run_effect(run_rows[1:], spreads[1:])["pooled"] is None


def test_headline_and_reading_are_fixed_by_the_counts() -> None:
    summary = {"all": tables.criteria(counts(5, 140))}
    found = tables.headline(summary)
    assert found["n500_says_loss"] == [5, 200] and found["n500_blocks_5pt"] == [140, 200]
    assert found["n50_undecided_same"] == [0, 200]
    assert set(tables.READINGS) == {(True, True), (True, False), (False, True), (False, False)}
    # The four readings are the registration's own sentences, word for word.
    page = Path(__file__).resolve().parents[2] / "PREREGISTRATION-gate-0.md"
    registered = {}
    for line in page.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) == 3 and cells[0] in ("holds", "fails") and cells[1].startswith("p "):
            registered[(cells[0] == "holds", cells[1] == "p ≤ 0.05")] = cells[2]
    assert registered == tables.READINGS
    effect = {"run_effect": True}
    both = {"C1_met": False, "C1_over": ["n50|says_loss", "n500|says_gain"]}
    small = {"C1_met": False, "C1_over": ["n50|says_loss"]}
    assert tables.reading(both, effect) == tables.READINGS[(False, True)]
    assert tables.reading(small, effect) == tables.READINGS[(False, False)]
    assert tables.reading({"C1_met": True, "C1_over": []}, effect) == tables.READINGS[(True, True)]
    assert tables.reading({"C1_met": None, "C1_over": []}, effect) is None
    assert tables.reading(small, None) is None
    assert len(tables.DISPUTED) == 2 and all(name in gate0.SETUPS for name in tables.DISPUTED)
    assert tuple(tables.GATE_NAMES) == GATES
    pairs = gate0.one_factor_pairs(gate0.SETUPS)
    assert sum(1 for a, b in pairs if a in tables.DISPUTED or b in tables.DISPUTED) == 16
