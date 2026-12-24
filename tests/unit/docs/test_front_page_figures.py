"""The README's front page figures are generated, and agree with the printed plugin report."""

from __future__ import annotations

import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "docs/assets"
GENERATOR = ASSETS / "src/make_front_page.py"
SVG = "{http://www.w3.org/2000/svg}"
NAMES = ("answers", "run", "crossing")
RED = {"light": "#E8360A", "dark": "#FF5326"}


def _svg(name: str, mode: str) -> ET.Element:
    return ET.fromstring((ASSETS / f"{name}-{mode}.svg").read_text("utf-8"))


def _paths(root: ET.Element, colour: str) -> list[str]:
    return [p.get("d", "") for p in root.iter(f"{SVG}path") if p.get("fill") == colour]


def _report_rows() -> list[list[str]]:
    report = (ROOT / "docs/results/plugin-eval-2026-11-30/v1-v3-report.txt").read_text("utf-8")
    rows = re.findall(r"^\| \d+ \|.*\|$", report, re.M)
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


def test_figures_match_their_generator() -> None:
    completed = subprocess.run(
        [sys.executable, "-B", str(GENERATOR), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr


@pytest.mark.parametrize("mode", ("light", "dark"))
@pytest.mark.parametrize("name", NAMES)
def test_figures_are_self_contained_and_described(name: str, mode: str) -> None:
    text = (ASSETS / f"{name}-{mode}.svg").read_text("utf-8")
    for forbidden in ("<style", "<script", "<image", "<text", "href", "url(", "@import"):
        assert forbidden not in text, forbidden
    root = _svg(name, mode)
    other = _svg(name, "dark" if mode == "light" else "light")
    for tag in ("title", "desc"):
        assert root.findtext(f"{SVG}{tag}")
        assert root.findtext(f"{SVG}{tag}") == other.findtext(f"{SVG}{tag}")
    assert root.get("viewBox") == other.get("viewBox")


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_run_draws_every_loss_in_the_report(mode: str) -> None:
    rows = _report_rows()
    assert [int(row[0]) for row in rows] == list(range(1, 12))
    worse = int(rows[-1][2])
    # The largest red path holds one cross for each task that got worse. The others are the
    # stop sign and the cross in the key.
    crosses = max(path.count("M") for path in _paths(_svg("run", mode), RED[mode]))
    assert crosses == worse == 23
    description = _svg("run", mode).findtext(f"{SVG}desc") or ""
    assert "64 of 66 passed" in description and "43 of 66 passed" in description
    assert "stop at round 11 of 20" in description


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_crossing_has_a_point_for_every_round(mode: str) -> None:
    rows = _report_rows()
    lines = [
        path.get("d", "")
        for path in _svg("crossing", mode).iter(f"{SVG}path")
        if path.get("stroke-width") in ("6", "7")
    ]
    assert [len(line.split("L")) for line in lines] == [len(rows) + 1] * 2
    description = _svg("crossing", mode).findtext(f"{SVG}desc") or ""
    assert f"{float(rows[-1][7]):.1f}" in description
    assert f"{float(rows[-1][6]):.4f}" in description
    assert [row[0] for row in rows if float(row[7]) >= 40] == ["11"]
