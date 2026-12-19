"""Fast checks only. The full unpacked permutation pass runs separately."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from research.audit.verify_timing import BASE, SOURCE, Slot, check_tests, holm, panels, tails


def test_direct_timing_has_no_statistics_for_zero_variation() -> None:
    def task(i: int, values: str, flags: str) -> list[Slot]:
        return [
            Slot(
                datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=4 * j + i),
                str(i),
                "j",
                {"p": 1, "f": 0, "x": -1}[c],
                flag == "y",
            )
            for j, (c, flag) in enumerate(zip(values, flags, strict=True))
        ]

    # A constant row contributes to raw and graded counts, uses no RNG, and
    # interrupts consecutive products. Undefined lags are distinct from p=1.
    constant = task(0, "ppppp", "nnnnn")
    assert tails("fixture", [constant], 257) == {
        "round": 257,
        "graded": 257,
        "lag": None,
        "timeout": None,
    }
    rows = [
        constant,
        task(1, "pxfpf", "nnnny"),
        task(2, "pffpx", "nynny"),
        task(3, "fpffp", "nnnny"),
    ]
    assert tails("fixture", rows, 257) == {
        "round": 215,
        "graded": 184,
        "lag": 144,
        "timeout": 41,
    }


def test_independent_inventory_and_adjustment() -> None:
    with pytest.raises(ValueError, match="archive"):
        panels(b"invalid")
    cohort = panels(SOURCE.read_bytes())
    results = json.loads((BASE / "results.json").read_bytes())
    assert [s["name"] for s in results["submissions"]] == list(cohort)
    assert all(len(rows) == 89 for rows in cohort.values())
    assert sum(t.reward == -1 for rows in cohort.values() for row in rows for t in row) == 898
    counts = json.loads((BASE / "draws.json").read_bytes())
    assert check_tests(results, counts) == 282
    results["submissions"][0]["tests"]["lag"]["global_holm"] = 1
    with pytest.raises(AssertionError):
        check_tests(results, counts)


def test_direct_holm_ties_caps_and_order() -> None:
    assert holm([96, 4, 5, 1, 4], 100) == {1: 5, 4: 16, 5: 16, 96: 96}
    assert holm([65, 65, 82], 100) == {65: 100, 82: 100}
    assert holm([], 100) == {}
