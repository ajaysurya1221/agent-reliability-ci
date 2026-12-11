"""The README figures are generated, current and self-contained."""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

import pytest

from arci.logs import cli as logs_cli

REPO = Path(__file__).resolve().parents[3]
GENERATOR = REPO / "docs" / "assets" / "src" / "make_figures.py"
LEGACY_FIGURES = (
    "hero-light.svg",
    "hero-dark.svg",
    "where-light.svg",
    "where-dark.svg",
    "decision-light.svg",
    "decision-dark.svg",
    "gate-light.svg",
    "gate-dark.svg",
    "banner-light.svg",
    "banner-dark.svg",
)
NEW_FIGURES = (
    "mark.svg",
    "wordmark-light.svg",
    "wordmark-dark.svg",
    "replay-light.svg",
    "replay-dark.svg",
    "evidence-light.svg",
    "evidence-dark.svg",
    "features-light.svg",
    "features-dark.svg",
    "social-preview.svg",
)
FIGURES = LEGACY_FIGURES + NEW_FIGURES


def _load_generator():
    spec = importlib.util.spec_from_file_location("make_figures", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Register before exec: the module's frozen dataclasses resolve `from __future__ import
    # annotations` string annotations via sys.modules[cls.__module__].
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.modules[spec.name]
    return module


def test_generator_check_passes() -> None:
    completed = subprocess.run(
        [sys.executable, str(GENERATOR), "--check"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    generated = completed.stdout.strip().removeprefix("figures are current: ").split(", ")
    assert set(FIGURES) <= set(generated)


@pytest.mark.parametrize("name", FIGURES)
def test_figure_is_text_only_svg(name: str) -> None:
    text = (REPO / "docs" / "assets" / name).read_text("utf-8")
    assert text.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert "<title" in text
    assert "<desc" in text
    for forbidden in ("<style", "<script", "<image", "<foreignObject", "href=", "@import", "url("):
        assert forbidden not in text, forbidden
    if name != "mark.svg":
        assert re.search(r"<text\b", text)
    if name in NEW_FIGURES:
        tags = {node.tag.removeprefix(SVG) for node in _svg(name).iter()}
        allowed = {"svg", "title", "desc", "text", "rect", "circle", "line", "path", "g"}
        if name.startswith("replay-"):
            # The timed reveal, and one coloured numeral inside each pass-count line.
            allowed |= {"set", "tspan"}
            assert "set" in tags
        assert tags <= allowed


def test_banner_values_match_packaged_example(tmp_path: Path) -> None:
    """The generator's literal dot values are the packaged example's day values."""
    module = _load_generator()
    target = tmp_path / "example.json"
    out, err = io.StringIO(), io.StringIO()
    code = logs_cli.run(
        ["--example", "--tool", "claude-code", "--json", str(target)],
        now=datetime(2026, 11, 15, tzinfo=UTC),
        env={},
        home=tmp_path,
        out=out,
        err=err,
    )
    assert code == 1, err.getvalue()  # the packaged example is REAL_DROP, by design
    data = json.loads(target.read_text("utf-8"))
    tool = data["tools"][0]
    assert tool["tool"] == "claude-code"
    measure = next(m for m in tool["measures"] if m["id"] == "reasoning_tokens")
    before = tuple(Fraction(day["value"]) for day in measure["before_days"])
    after = tuple(Fraction(day["value"]) for day in measure["after_days"])
    assert len(before) == 42
    assert len(after) == 14
    assert before == tuple(Fraction(value) for value in module.BANNER_BEFORE)
    assert after == tuple(Fraction(value) for value in module.BANNER_AFTER)


@pytest.mark.parametrize("name", ("banner-light.svg", "banner-dark.svg"))
def test_banner_shows_dots_and_command(name: str) -> None:
    text = (REPO / "docs" / "assets" / name).read_text("utf-8")
    assert text.count("<circle") == 56
    for needle in ("Real", "noise?", "uvx realornoise", "ARCI"):
        assert needle in text
    assert "%" not in text
    for forbidden in ("REAL DROP", "NO DROP"):
        assert forbidden not in text


# ---------------------------------------------------------------------------------------------
# The one README theme (the banner's), held for every figure.
# ---------------------------------------------------------------------------------------------

SVG = "{http://www.w3.org/2000/svg}"
PALETTE = {
    "light": {
        "#F6F8FA",  # ground
        "#FFFFFF",  # panel, text on blue
        "#D0D7DE",  # line, neutral bar
        "#57606A",  # quiet
        "#10161D",  # ink, text on orange
        "#1F6FEB",  # blue
        "#0B57D0",  # blue for small text
        "#E8590C",  # orange
        "#9C3A06",  # orange for small text
    },
    "dark": {
        "#0D1117",  # ground, text on blue and orange
        "#151C26",  # panel
        "#2A3646",  # line, neutral bar
        "#9BA7B4",  # quiet
        "#F2F6FA",  # ink
        "#6CB6FF",  # blue, also for small text
        "#FF9F45",  # orange, also for small text
        "#4493F8",  # paired old result
        "#E0702A",  # paired new result
    },
}
# Shades the banner already had before the theme was applied to every figure.
BANNER_EXTRA = {
    "light": {"#8C959F", "#D14E0A", "#7A838D", "#636C76"},
    "dark": {"#5B6878", "#8B98A7"},
}
SANS = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
PAIRS = sorted(
    {name.rsplit("-", 1)[0] for name in FIGURES if name.endswith(("-light.svg", "-dark.svg"))}
)
MARK_PALETTE = {"#0D1117", "#3D444D", "#4493F8", "#E0702A"}
STAGE_PALETTE = MARK_PALETTE | {"#F0F6FC", "#9198A1", "#30363D"}


def _svg(name: str) -> ET.Element:
    return ET.fromstring((REPO / "docs" / "assets" / name).read_text("utf-8"))


def _mode(name: str) -> str:
    return name.removesuffix(".svg").rsplit("-", 1)[1]


@pytest.mark.parametrize("name", FIGURES)
def test_figure_colours_belong_to_the_theme(name: str) -> None:
    text = (REPO / "docs" / "assets" / name).read_text("utf-8")
    if name == "mark.svg":
        allowed = MARK_PALETTE
    elif name == "social-preview.svg":
        allowed = STAGE_PALETTE | PALETTE["dark"]
    else:
        allowed = set(PALETTE[_mode(name)])
        if name.startswith("wordmark-"):
            allowed |= MARK_PALETTE
    if name.startswith("banner-"):
        allowed |= BANNER_EXTRA[_mode(name)]
    used = {colour.upper() for colour in re.findall(r"#[0-9A-Fa-f]{3,8}\b", text)}
    assert used <= allowed, sorted(used - allowed)
    for attribute in ("fill", "stroke"):
        for value in re.findall(rf'\b{attribute}="([^"]*)"', text):
            assert value == "none" or value.upper() in allowed, (attribute, value)
    assert "rgb(" not in text
    assert "Gradient" not in text


def test_generator_palette_is_the_theme() -> None:
    module = _load_generator()
    assert module.palette(module.LIGHT) == PALETTE["light"]
    assert module.palette(module.DARK) == PALETTE["dark"]
    assert not hasattr(module, "SERIF")


@pytest.mark.parametrize("name", FIGURES)
def test_figure_uses_only_the_sans_and_mono_stacks(name: str) -> None:
    text = (REPO / "docs" / "assets" / name).read_text("utf-8")
    families = set(re.findall(r'font-family="([^"]*)"', text))
    assert families <= {SANS, MONO}, families
    assert "Georgia" not in text
    # "serif" appears only as part of the generic family "sans-serif".
    assert re.search(r"(?<!sans-)serif", text) is None
    assert "Times" not in text


def _texts(root: ET.Element) -> list[str]:
    return ["".join(node.itertext()) for node in root.iter(f"{SVG}text")]


@pytest.mark.parametrize("pair", PAIRS)
def test_light_and_dark_say_the_same(pair: str) -> None:
    light, dark = _svg(f"{pair}-light.svg"), _svg(f"{pair}-dark.svg")
    for tag in ("title", "desc"):
        light_node, dark_node = light.find(f"{SVG}{tag}"), dark.find(f"{SVG}{tag}")
        assert light_node is not None and dark_node is not None
        assert light_node.text == dark_node.text
    assert _texts(light) == _texts(dark)
    assert light.get("width") == dark.get("width")
    assert light.get("height") == dark.get("height")


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_hero_shows_one_dot_per_trial(mode: str) -> None:
    root = _svg(f"hero-{mode}.svg")
    blue, orange = ("#1F6FEB", "#E8590C") if mode == "light" else ("#6CB6FF", "#FF9F45")
    circles = list(root.iter(f"{SVG}circle"))
    assert len(circles) == 400
    grid_a, grid_b = circles[:200], circles[200:]
    assert sum(c.get("fill") == blue for c in grid_a) == 192
    assert sum(c.get("fill") == "none" for c in grid_a) == 8
    assert sum(c.get("fill") == orange for c in grid_b) == 132
    assert sum(c.get("fill") == "none" for c in grid_b) == 68
    # Passed trials come first, in reading order, and every hollow ring has a quiet stroke.
    assert [c.get("fill") for c in grid_a] == [blue] * 192 + ["none"] * 8
    assert [c.get("fill") for c in grid_b] == [orange] * 132 + ["none"] * 68
    quiet = "#57606A" if mode == "light" else "#9BA7B4"
    assert all(c.get("stroke") == quiet for c in circles if c.get("fill") == "none")
    # Each grid is 20 columns by 10 rows, and every dot lies inside the card panel.
    for grid in (grid_a, grid_b):
        assert len({c.get("cx") for c in grid}) == 20
        assert len({c.get("cy") for c in grid}) == 10
    card = next(r for r in root.iter(f"{SVG}rect") if r.get("stroke") is not None)
    left, top = float(card.get("x", "0")), float(card.get("y", "0"))
    right = left + float(card.get("width", "0"))
    bottom = top + float(card.get("height", "0"))
    for c in circles:
        cx, cy, r = (float(c.get(key, "0")) for key in ("cx", "cy", "r"))
        assert left < cx - r and cx + r < right, (cx, r)
        assert top < cy - r and cy + r < bottom, (cy, r)
    texts = _texts(root)
    assert "A 192/200" in texts
    assert "B 132/200" in texts


def _reference_cell(pair: str, column: str) -> list[Fraction]:
    reference = (REPO / "docs/REFERENCE.md").read_text("utf-8")
    header = next(line for line in reference.splitlines() if line.startswith("| baseline -> "))
    row = next(line for line in reference.splitlines() if line.startswith(f"| {pair} |"))
    columns = [cell.strip() for cell in header.strip("|").split("|")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    return [Fraction(value) for value in cells[columns.index(column)].split(" / ")]


GATE_BAR_X = 352
GATE_ROWS = (
    ("0.95 -> 0.65", "N=20"),
    ("0.95 -> 0.65", "N=200"),
    ("0.95 -> 0.75", "N=200"),
    ("0.80 -> 0.80", "N=200"),
)


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_gate_bars_are_to_scale(mode: str) -> None:
    root = _svg(f"gate-{mode}.svg")
    palette = PALETTE[mode]
    fills = (
        {"PASS": "#1F6FEB", "BLOCK": "#E8590C", "INCONCLUSIVE": "#D0D7DE"}
        if mode == "light"
        else {"PASS": "#6CB6FF", "BLOCK": "#FF9F45", "INCONCLUSIVE": "#2A3646"}
    )
    assert set(fills.values()) <= palette
    rects = list(root.iter(f"{SVG}rect"))[1:]  # the first rect is the ground
    # The bars run from GATE_BAR_X to the right margin.
    bar_total = float(root.get("width", "0")) - 64 - GATE_BAR_X
    assert bar_total == 1184
    rows: dict[float, list[ET.Element]] = {}
    for rect in rects:
        rows.setdefault(float(rect.get("y", "0")), []).append(rect)
    assert len(rows) == len(GATE_ROWS)
    texts = _texts(root)
    for (pair, column), y in zip(GATE_ROWS, sorted(rows), strict=True):
        probabilities = _reference_cell(pair, column)
        segments = sorted(rows[y], key=lambda rect: float(rect.get("x", "0")))
        widths = [float(rect.get("width", "0")) for rect in segments]
        xs = [float(rect.get("x", "0")) for rect in segments]
        # Every bar shares one scale: the same start, segments end to end, one total width.
        assert xs[0] == GATE_BAR_X, (pair, column, xs)
        for x, previous_x, previous_w in zip(xs[1:], xs, widths, strict=False):
            assert x == previous_x + previous_w, (pair, column, xs, widths)
        total = sum(widths)
        assert total == bar_total, (pair, column, total)
        expected = [
            (verdict, p)
            for verdict, p in zip(("PASS", "BLOCK", "INCONCLUSIVE"), probabilities, strict=True)
            if p
        ]
        assert len(segments) == len(expected)
        for rect, width, (verdict, p) in zip(segments, widths, expected, strict=True):
            assert rect.get("fill") == fills[verdict]
            assert abs(width - float(p) * total) <= 1, (pair, column, verdict, width)
            label = f"{verdict} {float(p * 100):.1f}%"
            if width < 60:  # too narrow for a label: none drawn
                assert label not in texts, label
    for label in (
        "INCONCLUSIVE 99.2%",
        "BLOCK 98.5%",
        "BLOCK 36.5%",
        "INCONCLUSIVE 63.5%",
        "PASS 21.8%",
        "INCONCLUSIVE 78.2%",
    ):
        assert label in texts
    for label in ("BLOCK 0.8%", "INCONCLUSIVE 1.5%"):
        assert label not in texts


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_decision_figure_names_match_the_code(mode: str) -> None:
    texts = " ".join(_texts(_svg(f"decision-{mode}.svg")))
    for needle in (
        "TYPESAFE_BASE_URL",
        "TYPESAFE_API_KEY",
        "decision_low_confidence",
        "decision_unavailable",
        "gate",
        "replay",
        "preflight",
        "report",
        "fixture",
        "http",
    ):
        assert needle in texts, needle
    # The old PNG's footer said Jev was not run; the README says it was (2026-10-03).
    assert "not run" not in texts
    assert "provenance" not in texts.lower()


# Meaning, the same in every figure: the colour of every verdict word, and the tint opacities.
MEANING = {
    "light": {
        "PASS": "#0B57D0",
        "REPRODUCED": "#0B57D0",
        "BLOCK": "#9C3A06",
        "INCONCLUSIVE": "#57606A",
        "ERROR": "#10161D",
    },
    "dark": {
        "PASS": "#6CB6FF",
        "REPRODUCED": "#6CB6FF",
        "BLOCK": "#FF9F45",
        "INCONCLUSIVE": "#9BA7B4",
        "ERROR": "#F2F6FA",
    },
}
# Text on a filled gate bar: on blue, on orange and on the neutral bar.
ON_BAR = {
    "light": {"PASS": "#FFFFFF", "BLOCK": "#10161D", "INCONCLUSIVE": "#10161D"},
    "dark": {"PASS": "#0D1117", "BLOCK": "#0D1117", "INCONCLUSIVE": "#F2F6FA"},
}
TINTS = {
    "light": {"#1F6FEB": "0.1", "#E8590C": "0.12"},
    "dark": {"#6CB6FF": "0.14", "#FF9F45": "0.16"},
}
THEMED = [name for name in LEGACY_FIGURES if not name.startswith("banner-")]
VERDICT_WORD = re.compile(r"\b(PASS|BLOCK|INCONCLUSIVE|ERROR|REPRODUCED)\b")


def _chunks(element: ET.Element, fill: str | None) -> list[tuple[str, str | None]]:
    """(text, effective fill) of every run of text in ``element`` and its tspans."""
    own = element.get("fill", fill)
    chunks = [(element.text or "", own)]
    for child in element:
        chunks += _chunks(child, own)
        chunks.append((child.tail or "", own))
    return chunks


@pytest.mark.parametrize("name", THEMED)
def test_verdict_words_are_coloured_by_meaning(name: str) -> None:
    mode = _mode(name)
    expected = ON_BAR[mode] if name.startswith("gate-") else MEANING[mode]
    seen = 0
    for text in _svg(name).iter(f"{SVG}text"):
        for chunk, fill in _chunks(text, None):
            for word in VERDICT_WORD.findall(chunk):
                assert fill == expected[word], (name, chunk, word, fill)
                seen += 1
    assert seen > 0 or name.startswith("decision-"), name


@pytest.mark.parametrize("name", THEMED)
def test_tints_use_the_theme_opacities(name: str) -> None:
    mode = _mode(name)
    root = _svg(name)
    text = (REPO / "docs" / "assets" / name).read_text("utf-8")
    for attribute in ("opacity", "stroke-opacity"):
        assert f' {attribute}="' not in text, attribute
    for element in root.iter():
        opacity = element.get("fill-opacity")
        if opacity is not None:
            assert TINTS[mode].get(element.get("fill", "")) == opacity, (name, element.attrib)


@pytest.fixture
def plugin_table() -> tuple[list[dict[str, str]], Fraction]:
    """Read the printed columns by name, independently of the generator."""
    report = (REPO / "docs/results/plugin-eval-2026-11-30/v1-v3-report.txt").read_text("utf-8")
    table = report[report.index("| Round |") :].split("\n\n", 1)[0]
    reader = csv.reader((line.strip("|") for line in table.splitlines()), delimiter="|")
    keys = [key.strip() for key in next(reader)]
    rows = [dict(zip(keys, (cell.strip() for cell in row), strict=True)) for row in reader]
    assert [int(row["Round"]) for row in rows] == list(range(1, 12))
    alpha = re.search(r"at alpha = ([\d/]+),", report)
    assert alpha is not None
    bar = 2 / Fraction(alpha[1])
    assert bar == 40
    assert [row["Round"] for row in rows if float(row["BLOCK wealth"]) >= bar] == ["11"]
    assert all(float(row["PASS wealth"]) < bar for row in rows)
    assert float(rows[-1]["BLOCK wealth"]) == 57.3692
    assert float(rows[-1]["PASS wealth"]) == 0.00350762
    return rows, bar


# The replay figure: the result in plain words first, then one column per round.
REPLAY_COLOURS = {
    "light": {
        "ground": "#F6F8FA",
        "line": "#D0D7DE",
        "quiet": "#57606A",
        "ink": "#10161D",
        "old": "#1F6FEB",
        "new": "#E8590C",
        "same": "#D0D7DE",
        "on_new": "#10161D",
    },
    "dark": {
        "ground": "#0D1117",
        "line": "#2A3646",
        "quiet": "#9BA7B4",
        "ink": "#F2F6FA",
        "old": "#4493F8",
        "new": "#E0702A",
        "same": "#2A3646",
        "on_new": "#0D1117",
    },
}
REPLAY_LEGEND = ["new version worse", "new version better", "same result", "not needed"]
REPLAY_TIMES = chr(0x00D7)  # multiplication sign
REPLAY_STEP = (0.4, 0.35)  # seconds: the first column, then the time from column to column
REPLAY_HEADING = "A real run: one instruction deleted from a Claude Code plugin"
REPLAY_GRID_LABEL = "One column per round, one square per task, worst on top."
# DejaVu Sans, a common fallback font, sets a line up to 15 % wider than the generator estimates.
REPLAY_WIDE_FONT = 1.15
# The picture says who passed how often and what to do. The scores stay in the evidence figure.
SCORE_WORDS = ("score", "bar", "40", "57.4", "margin", "mean loss", "exit", "wealth", "alpha")


@pytest.fixture
def plugin_result(plugin_table: tuple[list[dict[str, str]], Fraction]) -> dict[str, int | str]:
    """Read the plan, the pass totals and the verdict, independently of the generator."""
    rows, _ = plugin_table
    report = (REPO / "docs/results/plugin-eval-2026-11-30/v1-v3-report.txt").read_text("utf-8")
    plan = re.search(r"plan: (\d+) tasks, (\d+) rounds,", report)
    totals = re.search(
        r"^Old version passed (\d+) of (\d+) task runs\. New version passed (\d+) of (\d+)\.$",
        report,
        re.MULTILINE,
    )
    verdict = re.search(r"^VERDICT: (\w+) \(exit \d\)$", report, re.MULTILINE)
    supplied = re.search(r"^(\d+) of (\d+) registered rounds supplied$", report, re.MULTILINE)
    assert plan and totals and verdict and supplied
    tasks, cap = map(int, plan.groups())
    old, runs, new, new_runs = map(int, totals.groups())
    assert (tasks, cap) == (6, 20)
    assert (old, new, runs, new_runs) == (64, 43, 66, 66)
    assert verdict[1] == "BLOCK"
    assert (int(supplied[1]), int(supplied[2])) == (len(rows), cap)
    # The totals agree with the table of rounds: every task ran once per round on each version,
    # and the old version leads by the rounds it won minus the rounds it lost.
    assert runs == tasks * len(rows) == int(rows[-1]["Pairs"])
    assert old - new == int(rows[-1]["Minus"]) - int(rows[-1]["Plus"])
    return {
        "tasks": tasks,
        "cap": cap,
        "played": len(rows),
        "old": old,
        "new": new,
        "runs": runs,
        "verdict": verdict[1],
    }


def _reveal_time(column: int) -> str:
    first, step = REPLAY_STEP
    return f"{round(first + step * column, 2):g}s"


def _number(node: ET.Element, key: str) -> float:
    return float(node.attrib[key])


def _luminance(colour: str) -> float:
    """Relative luminance of ``#RRGGBB`` (WCAG 2)."""
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(a: str, b: str) -> float:
    lighter, darker = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_replay_says_the_result_in_plain_words(
    mode: str, plugin_result: dict[str, int | str]
) -> None:
    result, colours = plugin_result, REPLAY_COLOURS[mode]
    root = _svg(f"replay-{mode}.svg")
    height = float(root.attrib["height"])
    assert root.get("width") == "960"
    assert 480 <= height <= 600

    # Every visible line, in reading order: the result first, then the rounds.
    tasks, played, cap, runs = (result[key] for key in ("tasks", "played", "cap", "runs"))
    old_line = f"{result['old']} of {runs} passed"
    new_line = f"{result['new']} of {runs} passed"
    assert _texts(root) == [
        REPLAY_HEADING,
        "Old version",
        old_line,
        "New version",
        new_line,
        result["verdict"],
        "do not ship",
        REPLAY_GRID_LABEL,
        *REPLAY_LEGEND,
        f"Stopped after round {played} of {cap}. The answer was clear.",
        f"{tasks} tasks {REPLAY_TIMES} {played} rounds = {runs} task runs",
    ]

    # The pass counts are the largest words in the picture, in the top half. The new version's
    # count has its colour; the old version's count is ink, because blue means one thing in this
    # picture: a square on which the new version did better.
    lines = {"".join(node.itertext()): node for node in root.iter(f"{SVG}text")}
    for line, count, colour in (
        (old_line, result["old"], colours["ink"]),
        (new_line, result["new"], colours["new"]),
    ):
        node = lines[line]
        assert _number(node, "font-size") >= 44
        assert _number(node, "y") < height / 2
        (numeral,) = node.findall(f"{SVG}tspan")
        assert numeral.text == str(count)
        assert (numeral.get("fill"), numeral.get("font-weight")) == (colour, "700")
        assert node.get("fill") == colours["ink"]
    for label in ("Old version", "New version"):
        assert _number(lines[label], "font-size") >= 28
        assert _number(lines[label], "y") < height / 2
    blue = [node for node in root.iter() if colours["old"] in node.attrib.values()]
    assert len(blue) == 3  # two squares of the grid and the legend's sample
    for node in blue:
        assert node.tag == f"{SVG}rect" and node.get("fill") == colours["old"]
        assert node.get("width") == node.get("height") and not node.get("stroke")

    # The verdict is a filled badge in the new version's colour, with both lines inside it.
    (badge,) = (
        rect
        for rect in root.findall(f"{SVG}rect")
        if rect.get("fill") == colours["new"] and _number(rect, "width") > 100
    )
    left, top = _number(badge, "x"), _number(badge, "y")
    right, bottom = left + _number(badge, "width"), top + _number(badge, "height")
    assert bottom < height / 2
    for word in (str(result["verdict"]), "do not ship"):
        node = lines[word]
        assert node.get("fill") == colours["on_new"]
        assert node.get("text-anchor") == "middle"
        assert _number(node, "x") == (left + right) / 2
        assert top < _number(node, "y") - _number(node, "font-size") * 0.75
        assert _number(node, "y") < bottom
    assert _number(lines[str(result["verdict"])], "font-size") >= 44
    assert _contrast(colours["new"], colours["on_new"]) >= 4.5

    # The grid lies below the result.
    grid = root.findall(f".//{SVG}g[@id='round-grid']/{SVG}rect")
    assert min(_number(cell, "y") for cell in grid) > bottom


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_replay_text_is_plain_and_large(
    mode: str,
    plugin_table: tuple[list[dict[str, str]], Fraction],
    plugin_result: dict[str, int | str],
) -> None:
    rows, _ = plugin_table
    root = _svg(f"replay-{mode}.svg")
    visible = _texts(root)
    for line in visible:
        for word in SCORE_WORDS:
            assert word not in line.lower(), (word, line)
    title, desc = root.find(f"{SVG}title"), root.find(f"{SVG}desc")
    assert title is not None and title.text == visible[0]
    assert desc is not None and desc.text is not None
    for word in SCORE_WORDS:
        if word != "40":  # "4 same result, 0 ..." is not a 40
            assert word not in desc.text.lower(), word
    assert re.search(r"\b40\b", desc.text) is None

    # The description says everything the picture shows, round by round.
    for line in visible:
        assert line.removesuffix(".") in desc.text, line
    previous = {"Minus": 0, "Zero": 0, "Plus": 0}
    for row in rows:
        worse, same, better = (int(row[key]) - previous[key] for key in ("Minus", "Zero", "Plus"))
        assert (
            f"Round {row['Round']}: {worse} new version worse, {same} same result,"
            f" {better} new version better."
        ) in desc.text
        previous = {key: int(row[key]) for key in previous}
    assert f"Rounds {len(rows) + 1} to {plugin_result['cap']}: not needed." in desc.text
    # What the short label over the grid leaves out.
    tasks = plugin_result["tasks"]
    assert f"Each round runs all {tasks} tasks on the old and on the new version." in desc.text
    assert (
        "The squares in a column are sorted from top to bottom, so a row is not one task:"
        " new version worse on top, then same result, then new version better."
    ) in desc.text

    # Readable when GitHub scales the 960 px picture down to a phone (360 px, a factor of 0.375):
    # no small type, and the lines around the grid are larger than the smallest.
    sizes = {
        "".join(node.itertext()): _number(node, "font-size") for node in root.iter(f"{SVG}text")
    }
    assert len(sizes) == len(visible) and min(sizes.values()) >= 24
    assert visible[0] == REPLAY_HEADING and sizes[REPLAY_HEADING] >= 25
    assert sizes[REPLAY_GRID_LABEL] >= 28
    assert sizes[visible[-2]] >= 28 and visible[-2].startswith("Stopped after round ")
    assert all(sizes[entry] >= 26 for entry in REPLAY_LEGEND)
    assert sizes[visible[-1]] >= 24
    assert all("font-size" not in span.attrib for span in root.iter(f"{SVG}tspan"))


def test_replay_heading_names_the_change_as_the_recipe_does() -> None:
    """The change under test is a deleted instruction; the generator pins the recipe's words."""
    phrase = "v3 deleted the INCONCLUSIVE instruction"
    recipe = "docs/recipes/claude-plugin-eval.md"
    real_runs = (REPO / recipe).read_text("utf-8").split("## Real runs", 1)[1]
    assert phrase in real_runs.split("\n## ", 1)[0]
    assert (recipe, phrase) in _load_generator().SOURCES
    assert "one instruction deleted" in REPLAY_HEADING


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_replay_grid_matches_the_report(
    mode: str,
    plugin_table: tuple[list[dict[str, str]], Fraction],
    plugin_result: dict[str, int | str],
) -> None:
    rows, _ = plugin_table
    colours = REPLAY_COLOURS[mode]
    root = _svg(f"replay-{mode}.svg")
    grid = root.findall(f".//{SVG}g[@id='round-grid']/{SVG}rect")
    columns: dict[int, list[ET.Element]] = {}
    for cell in grid:
        columns.setdefault(int(_number(cell, "x")), []).append(cell)
    assert len(columns) == plugin_result["cap"] == 20
    assert all(len(cells) == plugin_result["tasks"] == 6 for cells in columns.values())
    assert Counter(cell.attrib["fill"] for cell in grid) == {
        colours["new"]: 23,
        colours["old"]: 2,
        colours["same"]: 41,
        "none": 54,
    }
    slots = root.findall(f".//{SVG}g[@id='round-slots']/{SVG}rect")
    assert len(slots) == len(rows) * 6
    order = list(root.iter())
    filled = 0
    for i, (_, cells) in enumerate(sorted(columns.items())):
        cells.sort(key=lambda cell: _number(cell, "y"))
        if i >= len(rows):
            # A round that was not needed: dashed outlines, never animated.
            for cell in cells:
                assert cell.get("fill") == "none" and cell.get("stroke") == colours["quiet"]
                assert cell.get("stroke-dasharray") and not len(cell)
            continue
        filled += 1
        expected: list[str] = []
        for key, name in (("Minus", "new"), ("Zero", "same"), ("Plus", "old")):
            count = int(rows[i][key]) - (int(rows[i - 1][key]) if i else 0)
            expected.extend([colours[name]] * count)
        assert [cell.get("fill") for cell in cells] == expected
        for cell in cells:
            assert cell.get("width") == cell.get("height")  # one square per task
            assert not cell.get("stroke") and not cell.get("stroke-dasharray")
            # Until its column is revealed a square is empty and shows the slot under it.
            (step,) = list(cell)
            assert step.tag == f"{SVG}set"
            # fill-opacity: Chrome ignores a timed set of fill to "none".
            assert (step.get("attributeName"), step.get("to")) == ("fill-opacity", "0")
            assert (step.get("begin"), step.get("end")) == ("0s", _reveal_time(i))
            (slot,) = (
                slot
                for slot in slots
                if (_number(slot, "x"), _number(slot, "y"))
                == (_number(cell, "x") + 0.5, _number(cell, "y") + 0.5)
            )
            assert (slot.get("fill"), slot.get("stroke")) == ("none", colours["line"])
            assert not slot.get("stroke-dasharray") and not len(slot)
            assert _number(slot, "width") == _number(cell, "width") - 1
            assert order.index(slot) < order.index(cell)
    assert (filled, len(columns) - filled) == (11, 9)

    # The legend: a sample square and a label for each of the four kinds, nothing else.
    samples = [
        rect
        for rect in root.findall(f"{SVG}rect")[1:]
        if _number(rect, "width") == _number(rect, "height")
    ]
    assert [rect.get("fill") for rect in samples] == [
        colours["new"],
        colours["old"],
        colours["same"],
        "none",
    ]
    assert samples[-1].get("stroke") == colours["quiet"] and samples[-1].get("stroke-dasharray")
    labels = [node for node in root.iter(f"{SVG}text") if "".join(node.itertext()) in REPLAY_LEGEND]
    assert ["".join(node.itertext()) for node in labels] == REPLAY_LEGEND
    for sample, label in zip(samples, labels, strict=True):
        assert _number(sample, "x") + _number(sample, "width") < _number(label, "x")
        middle = _number(sample, "y") + _number(sample, "height") / 2
        assert abs(middle - (_number(label, "y") - _number(label, "font-size") * 0.35)) <= 2


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_replay_animation_never_hides_the_result(
    mode: str, plugin_table: tuple[list[dict[str, str]], Fraction]
) -> None:
    rows, _ = plugin_table
    root = _svg(f"replay-{mode}.svg")
    filled = {
        id(cell)
        for cell in root.findall(f".//{SVG}g[@id='round-grid']/{SVG}rect")
        if cell.get("fill") != "none"
    }
    timed = [
        (parent, child) for parent in root.iter() for child in parent if child.tag == f"{SVG}set"
    ]
    assert len(timed) == len(filled) == len(rows) * 6
    ends: set[float] = set()
    for parent, step in timed:
        # Only the squares of the grid change; every change is temporary and plays once.
        assert id(parent) in filled
        assert step.get("fill") != "freeze" and "repeatCount" not in step.attrib
        assert set(step.attrib) == {"attributeName", "to", "begin", "end"}
        assert step.get("begin") == "0s"
        ends.add(float(step.attrib["end"].removesuffix("s")))
    # One column every 0.35 s from 0.4 s: the whole reveal takes about four seconds.
    assert sorted(ends) == pytest.approx([0.4 + 0.35 * i for i in range(len(rows))])
    assert 3.5 <= max(ends) <= 4.5
    # Nothing else can be hidden, at time 0 or later: no element carries a visibility or opacity
    # attribute, and every line of text is a direct child of the picture, outside any group.
    for node in root.iter():
        assert node.tag != f"{SVG}animate"
        for attribute in ("visibility", "display", "opacity", "fill-opacity", "stroke-opacity"):
            assert attribute not in node.attrib, (node.tag, attribute)
    assert list(root.iter(f"{SVG}text")) == root.findall(f"{SVG}text")
    assert len(root.findall(f"{SVG}text")) == 14


def test_replay_light_is_light_and_dark_is_dark() -> None:
    cards = {}
    for mode in ("light", "dark"):
        colours = REPLAY_COLOURS[mode]
        root = _svg(f"replay-{mode}.svg")
        card = root.findall(f"{SVG}rect")[0]
        # A rounded card with an outline, as large as the picture.
        assert _number(card, "width") >= float(root.attrib["width"]) - 2
        assert _number(card, "height") >= float(root.attrib["height"]) - 2
        assert _number(card, "rx") >= 8
        assert (card.get("fill"), card.get("stroke")) == (colours["ground"], colours["line"])
        cards[mode] = card.attrib["fill"]
        for node in root.iter(f"{SVG}text"):
            if "".join(node.itertext()) in ("BLOCK", "do not ship"):
                continue  # on the badge, not on the card: checked with the badge
            assert _contrast(node.attrib["fill"], colours["ground"]) >= 4.5, node.attrib
            for numeral in node:  # large and bold, so 3:1 is enough
                assert _contrast(numeral.attrib["fill"], colours["ground"]) >= 3, numeral.attrib
    assert cards["light"] != cards["dark"]
    assert _luminance(cards["light"]) > 0.85
    assert _luminance(cards["dark"]) < 0.05


Box = tuple[float, float, float, float]  # left, top, right, bottom


def _apart(a: Box, b: Box) -> bool:
    return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def _rect_box(rect: ET.Element) -> Box:
    x, y = _number(rect, "x"), _number(rect, "y")
    return (x, y, x + _number(rect, "width"), y + _number(rect, "height"))


@pytest.mark.parametrize("wide", (1.0, REPLAY_WIDE_FONT))
@pytest.mark.parametrize("mode", ("light", "dark"))
def test_replay_text_does_not_overlap(mode: str, wide: float) -> None:
    """Estimated text boxes stay inside the card, clear of each other and of the shapes.

    Also in a wide fallback font: there each part of a line is measured in its own weight.
    """
    module = _load_generator()
    root = _svg(f"replay-{mode}.svg")
    width, height = float(root.attrib["width"]), float(root.attrib["height"])
    boxes: dict[str, Box] = {}
    for node in root.iter(f"{SVG}text"):
        line = "".join(node.itertext())
        size, family = _number(node, "font-size"), node.attrib["font-family"]
        own = int(node.get("font-weight", "400"))
        if wide == 1.0:
            # As if the whole line had its heaviest weight.
            weights = [int(part.get("font-weight", "400")) for part in (node, *node)]
            advance = module.text_width(line, size, family, weight=max(weights))
        else:
            parts = [(node.text or "", own)]
            for span in node:
                parts.append((span.text or "", int(span.get("font-weight", str(own)))))
                parts.append((span.tail or "", own))
            assert "".join(text for text, _ in parts) == line
            advance = wide * sum(
                module.text_width(text, size, family, weight=weight) for text, weight in parts
            )
        x, y = _number(node, "x"), _number(node, "y")
        left = x - advance / 2 if node.get("text-anchor") == "middle" else x
        # From the top of a capital letter to the bottom of a descender.
        boxes[line] = (left, y - size * 0.75, left + advance, y + size * 0.25)
    assert len(boxes) == 14

    # A version name and its pass count share a line: a clear gap between them.
    for name, counted in (("Old version", "64 of 66 passed"), ("New version", "43 of 66 passed")):
        assert boxes[name][2] + 8 <= boxes[counted][0], name

    for line, box in boxes.items():
        assert box[0] >= 24 and box[2] <= width - 24, line
        assert box[1] >= 24 and box[3] <= height - 16, line
    lines = list(boxes)
    for i, line in enumerate(lines):
        for other in lines[i + 1 :]:
            assert _apart(boxes[line], boxes[other]), (line, other)

    card, *shapes = root.iter(f"{SVG}rect")
    assert _rect_box(card) == (0.5, 0.5, width - 0.5, height - 0.5)
    squares = [rect for rect in shapes if rect.get("width") == rect.get("height")]
    (badge,) = (rect for rect in shapes if rect not in squares)
    assert len(squares) == 20 * 6 + 11 * 6 + 4
    for rect in squares:
        inside = _rect_box(rect)
        assert inside[0] >= 24 and inside[2] <= width - 24 and inside[3] <= height - 16
        assert _apart(inside, _rect_box(badge))
        for line, box in boxes.items():
            assert _apart(box, inside), line
    for line, box in boxes.items():
        if line in ("BLOCK", "do not ship"):
            edge = _rect_box(badge)
            assert edge[0] + 8 <= box[0] and box[2] <= edge[2] - 8, line
            assert edge[1] + 8 <= box[1] and box[3] <= edge[3] - 8, line
        else:
            assert _apart(box, _rect_box(badge)), line


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_evidence_points_and_lines_match_report(
    mode: str, plugin_table: tuple[list[dict[str, str]], Fraction]
) -> None:
    rows, bar = plugin_table
    root = _svg(f"evidence-{mode}.svg")
    grid = [
        line
        for line in root.iter(f"{SVG}line")
        if line.get("x1") != line.get("x2") and line.get("stroke-width") == "1"
    ]
    assert len(grid) == 6
    top, bottom = min(float(g.attrib["y1"]) for g in grid), max(float(g.attrib["y1"]) for g in grid)
    left, right = (float(grid[0].attrib[key]) for key in ("x1", "x2"))
    threshold = next(line for line in root.iter(f"{SVG}line") if line.get("stroke-dasharray"))
    assert float(threshold.attrib["y1"]) == pytest.approx(
        bottom - (bottom - top) * math.log10(float(bar) * 1000) / 5, abs=0.001
    )
    old, new = ("#1F6FEB", "#E8590C") if mode == "light" else ("#4493F8", "#E0702A")
    for key, colour in (("PASS wealth", old), ("BLOCK wealth", new)):
        scores = [1.0, *(float(row[key]) for row in rows)]
        markers = [c for c in root.iter(f"{SVG}circle") if c.get("fill") == colour]
        path = next(p for p in root.iter(f"{SVG}path") if p.get("stroke") == colour)
        points = re.findall(r"[ML]([\d.]+) ([\d.]+)", path.attrib["d"])
        for i, (marker, (x, y), score) in enumerate(zip(markers, points, scores, strict=True)):
            assert (marker.get("cx"), marker.get("cy")) == (x, y)
            assert float(x) == pytest.approx(left + (right - left) * i / 20, abs=0.001)
            assert float(y) == pytest.approx(
                bottom - (bottom - top) * math.log10(score * 1000) / 5, abs=0.001
            )
    labels = _texts(root)
    assert f"decision bar {bar}" in labels
    assert f"{float(rows[-1]['BLOCK wealth']):.1f} · BLOCK at round {len(rows)}" in labels
    assert f"{float(rows[-1]['PASS wealth']):.4f}" in labels
