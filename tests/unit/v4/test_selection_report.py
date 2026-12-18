"""Use only archived development rows to check descriptive reporting."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from bench.frontier import report, selection
from bench.v4 import planning, publication
from bench.v4.reports import selection as tables


def test_report_charges_all_admissions_and_shows_losses() -> None:
    studies = selection.read(planning.DEV / "rehearsal-result.json")["studies"]
    outside = report.audit_section("outside", {0: studies["outside"]})
    (line,) = tables.pooled({"outside": outside})
    assert "6,144 / 60,416" in line
    assert "39.502 / 16.125" in line and "-2.214" in line
    positions = studies["mixed"]["panels"][0]["positions"]
    rows = tables.details(positions)
    assert len(rows) == 24
    assert any(
        "D/200/2/0.75\u00d7" in r and "30.479 / 22.087" in r and "35.611 | 36.075 | 23.055" in r
        for r in rows
    )
    for invalid in [positions[:-1], positions + positions[:1]]:
        with pytest.raises(ValueError):
            tables.details(invalid)


def test_require_completed_publication(tmp_path: Path) -> None:
    with (
        patch.object(publication, "audit", return_value="development"),
        pytest.raises(ValueError, match="incomplete publication"),
    ):
        tables.render(tmp_path, "a" * 64)
