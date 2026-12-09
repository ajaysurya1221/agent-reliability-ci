"""Gate-0: draw the result chart from counts.jsonl.

    python chart.py OUT_DIR N    # N is 50 or 500; writes OUT_DIR/gates-N.svg

Three panels share one list of gates, at five runs per side: how often each gate blocks
an agent compared with its own rerun, how often it ships a planted 5-point loss, and how
often it stays undecided on that loss. The numbers are the ones in tables.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

from tables import BLOCK, OPEN, PASS, gate_sum, pick, read

ROWS = (
    ("drop_any", "Score dropped at all"),
    ("drop_2pt", "Score dropped 2 points or more"),
    ("drop_5pt", "Score dropped 5 points or more"),
    ("wilson", "Wilson intervals do not overlap"),
    ("fisher", "Fisher exact test"),
    ("sign", "Paired sign test, one look"),
    ("sign_peek", "Paired sign test, every round"),
    ("tost", "Two-margin paired test, one look"),
    ("tost_peek", "Same test every round, uncorrected"),
    ("tost_bonf", "Same test every round, corrected"),
    ("run_t", "Two-margin t test on run scores"),
    ("arci_shipped", "ARCI as shipped (margin 10)"),
    ("arci_2_5", "ARCI two-margin (2 and 5)"),
)
ACCENT = {"arci_shipped", "arci_2_5"}
PANELS = (
    ("Blocks an unchanged agent", "wrong: it is its own rerun", True),
    ("Ships a 5-point loss", "a miss under two-margin scoring", True),
    ("Undecided on that loss", "the cost of not guessing", False),
)
LABEL_WIDTH, PANEL_WIDTH, GAP, ROW, TOP, BAR = 268, 200, 36, 30, 96, 14
STYLE = """
  .surface { fill: #ffffff; }
  .title { font: 600 17px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #191919; }
  .sub, .head2 { font: 13px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #666666; }
  .head { font: 600 13px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #191919; }
  .row { font: 13px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #191919; }
  .rowstrong { font: 600 13px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #191919; }
  .value { font: 12px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #191919;
           font-variant-numeric: tabular-nums; }
  .note { font: 11px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #666666; }
  .axis { stroke: #c2c2c2; stroke-width: 1; }
  .limit { stroke: #666666; stroke-width: 1; }
  .bar { fill: #b8b8b8; }
  .accent { fill: #257de0; }
  @media (prefers-color-scheme: dark) {
    .surface { fill: #191919; }
    .title, .head, .row, .rowstrong, .value { fill: #efefef; }
    .sub, .head2, .note { fill: #9c9c9c; }
    .axis { stroke: #474747; }
    .limit { stroke: #9c9c9c; }
    .bar { fill: #5c5c5c; }
    .accent { fill: #338ced; }
  }
"""


def shares(counts: list[dict], n: int) -> dict[str, tuple[float, float, float]]:
    same = pick(counts, **{"class": "A"}, version="real", n=n, k=5)
    five = pick(counts, **{"class": "B"}, loss=5, n=n, k=5)
    out: dict[str, tuple[float, float, float]] = {}
    for gate, _ in ROWS:
        a, b = gate_sum(same, gate), gate_sum(five, gate)
        if not a[3] or not b[3]:
            raise SystemExit(
                f"no comparisons to draw for {n} tasks (class A {a[3]}, class B {b[3]})"
            )
        out[gate] = (100 * a[BLOCK] / a[3], 100 * b[PASS] / b[3], 100 * b[OPEN] / b[3])
    return out


def bar(x: float, y: float, width: float, css: str) -> str:
    """A bar that is square at the baseline and rounded at the data end."""
    if width < 0.5:
        return ""
    r = min(4.0, width)
    return (
        f'<path class="{css}" d="M{x:.1f},{y:.1f} h{width - r:.1f} a{r:.1f},{r:.1f} 0 0 1 '
        f"{r:.1f},{r:.1f} v{BAR - 2 * r:.1f} a{r:.1f},{r:.1f} 0 0 1 -{r:.1f},{r:.1f} "
        f'h-{width - r:.1f} z"/>'
    )


def text(value: float) -> str:
    return "0%" if value == 0 else f"{value:.1f}%" if value >= 10 else f"{value:.2f}%"


def draw(counts: list[dict], n: int) -> str:
    data = shares(counts, n)
    width = LABEL_WIDTH + len(PANELS) * (PANEL_WIDTH + GAP) + 8
    height = TOP + len(ROWS) * ROW + 62
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" '
        f'aria-label="How often each release gate was wrong or undecided on {n} tasks">',
        f"<style>{STYLE}</style>",
        f'<rect class="surface" width="{width}" height="{height}"/>',
        f'<text class="title" x="16" y="28">Release gates on real agent reruns: {n} tasks, '
        "five runs per side</text>",
        '<text class="sub" x="16" y="48">Share of comparisons. Source: Gate-0 replay of the '
        "KTH “On Randomness in Agentic Evals” records.</text>",
    ]
    for p, (title, subtitle, limit) in enumerate(PANELS):
        x0 = LABEL_WIDTH + p * (PANEL_WIDTH + GAP)
        scale = (PANEL_WIDTH - 46) / 100
        parts.append(f'<text class="head" x="{x0}" y="{TOP - 26}">{title}</text>')
        parts.append(f'<text class="head2" x="{x0}" y="{TOP - 10}">{subtitle}</text>')
        bottom = TOP + len(ROWS) * ROW
        parts.append(f'<line class="axis" x1="{x0}" y1="{TOP - 2}" x2="{x0}" y2="{bottom}"/>')
        if limit:
            xl = x0 + 2.5 * scale
            parts.append(
                f'<line class="limit" x1="{xl:.1f}" y1="{TOP - 2}" x2="{xl:.1f}" y2="{bottom}"/>'
            )
            parts.append(f'<text class="note" x="{xl + 3:.1f}" y="{bottom + 14}">2.5% line</text>')
        for i, (gate, _) in enumerate(ROWS):
            y = TOP + i * ROW + (ROW - BAR) / 2
            value = data[gate][p]
            css = "accent" if gate in ACCENT else "bar"
            parts.append(bar(x0, y, value * scale, css))
            parts.append(
                f'<text class="value" x="{x0 + value * scale + 6:.1f}" y="{y + BAR - 3:.1f}">'
                f"{text(value)}</text>"
            )
    for i, (gate, name) in enumerate(ROWS):
        y = TOP + i * ROW + ROW / 2 + 4
        css = "rowstrong" if gate in ACCENT else "row"
        parts.append(
            f'<text class="{css}" x="{LABEL_WIDTH - 12}" y="{y}" text-anchor="end">{name}</text>'
        )
    parts.append(
        f'<text class="note" x="16" y="{height - 14}">Only the two-margin gates claim to catch '
        "a 5-point loss; the 2.5% line is their bound. Other gates are shown against the same "
        "scoring for comparison.</text>"
    )
    parts.append("</svg>")
    return "\n".join(part for part in parts if part) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[2] not in ("50", "500"):
        print(__doc__)
        return 2
    out, n = Path(argv[1]), int(argv[2])
    (out / f"gates-{n}.svg").write_text(draw(read(out / "counts.jsonl"), n), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
