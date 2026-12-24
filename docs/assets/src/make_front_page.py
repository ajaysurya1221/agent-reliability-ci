"""Draw the README figures that share the look of arcievals.com.

Standard library only, deterministic, no network. ``--write`` regenerates the files in
``docs/assets/``; ``--check`` regenerates them in memory and exits 1 if one is missing or differs.

- ``answers-{light,dark}.svg``: the three answers as three signs.
- ``run-{light,dark}.svg``: the plugin comparison of 30 Nov 2026, one column per round.
- ``crossing-{light,dark}.svg``: both evidence scores from that run on a log scale.

Every number comes from ``docs/results/plugin-eval-2026-11-30/v1-v3-report.txt``. The report counts
the tasks that got worse, got better or stayed the same in each round. It does not name them, so
the order inside a column carries no meaning. Red is for what failed or stopped, nothing else.

Lettering is Libre Franklin (SIL Open Font License, see ``letters/LICENSE.txt``), kept as outlines
in ``letters/libre-franklin.json``, 1000 units per em. Every machine shows the same letters and no
font is fetched. ``make_figures.py`` draws the older figures, which released pages still load.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

SRC = Path(__file__).resolve().parent
ASSETS = SRC.parent
REPORT = ASSETS.parent / "results/plugin-eval-2026-11-30/v1-v3-report.txt"
LETTERS = json.loads((SRC / "letters/libre-franklin.json").read_text("utf-8"))
W = 830

SKY, INK, HOT, WHITE = "#BFE3FF", "#1B1DA8", "#E8360A", "#FFFFFF"
HOT_ON_DARK = "#FF5326"


@dataclass(frozen=True)
class Theme:
    field: str  # a filled ground
    ink: str  # lettering and what passed
    on_ink: str  # lettering on a filled ink shape
    hot: str  # what failed or stopped
    warm: str  # the tint under the failing score


LIGHT = Theme(SKY, INK, WHITE, HOT, "#FFC9B0")
DARK = Theme(INK, SKY, INK, HOT_ON_DARK, "#7A2A1C")


@dataclass(frozen=True)
class Round:
    worse: int
    better: int
    same: int
    pass_score: float
    block_score: float


@dataclass(frozen=True)
class Run:
    tasks: int
    cap: int
    bar: int
    trials: int
    old: int
    new: int
    rounds: tuple[Round, ...]


def read_run() -> Run:
    """Read the printed report, and stop if its rows, totals and verdict disagree."""
    report = REPORT.read_text("utf-8")
    plan = re.search(r"plan: (\d+) tasks, (\d+) rounds,", report)
    alpha = re.search(r"at alpha = (\d+/\d+),", report)
    total = re.search(
        r"Old version passed (\d+) of (\d+) task runs\. New version passed (\d+) of \2\.", report
    )
    if not (plan and alpha and total) or "VERDICT: BLOCK (exit 1)" not in report:
        raise ValueError(f"{REPORT.name}: missing plan, alpha, totals or verdict")
    tasks, cap = map(int, plan.groups())
    old, trials, new = map(int, total.groups())
    bar = 2 / Fraction(alpha[1])
    rounds: list[Round] = []
    before = (0, 0, 0)
    for row in re.findall(r"^\| \d+ \|.*\|$", report, re.M):
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        minus, zero, plus, errored = map(int, cells[2:6])
        worse, same, better = (
            now - then for now, then in zip((minus, zero, plus), before, strict=True)
        )
        rounds.append(Round(worse, better, same, float(cells[6]), float(cells[7])))
        if errored or int(cells[0]) != len(rounds) or worse + better + same != tasks:
            raise ValueError(f"{REPORT.name}: inconsistent counts at round {len(rounds)}")
        before = (minus, zero, plus)
    crossed = [i for i, r in enumerate(rounds, 1) if r.block_score >= bar]
    lost = sum(r.worse for r in rounds) - sum(r.better for r in rounds)
    if crossed != [len(rounds)] or tasks * len(rounds) != trials or old - new != lost:
        raise ValueError(f"{REPORT.name}: the rounds do not add up to the totals")
    return Run(tasks, cap, int(bar), trials, old, new, tuple(rounds))


# ------------------------------------------------------------------ lettering and shapes


def n(value: float) -> str:
    return "0" if abs(value) < 0.05 else f"{value:.1f}".removesuffix(".0")


def width(text: str, size: float, weight: int = 900, track: float = 0) -> float:
    face = LETTERS[str(weight)]
    total = sum(face["glyphs"][c][0] for c in text)
    total += sum(face["kern"].get(a + b, 0) for a, b in itertools.pairwise(text))
    return (total + track * (len(text) - 1)) * size / 1000


def outline(shape: str, x: float, y: float, k: float) -> str:
    """Place one glyph. Relative moves keep the files small."""
    out: list[str] = []
    px = py = sx = sy = 0.0
    for op, args in re.findall(r"([MLCZ])([^MLCZ]*)", shape):
        if op == "Z":
            out.append("z")
            px, py = sx, sy
            continue
        v = [round(float(a) * k + (y if i % 2 else x), 1) for i, a in enumerate(args.split())]
        if op == "M":
            out.append(f"M{n(v[0])} {n(v[1])}")
            sx, sy = v
        else:
            steps = (n(a - (py if i % 2 else px)) for i, a in enumerate(v))
            out.append(op.lower() + " ".join(steps))
        px, py = v[-2:]
    return "".join(out).replace(" -", "-")


def words(
    text: str,
    x: float,
    y: float,
    size: float,
    fill: str,
    weight: int = 700,
    track: float = 0,
    align: str = "start",
    room: float | None = None,
) -> str:
    """One line of lettering on baseline y. ``room`` is the width it must fit in."""
    wide = width(text, size, weight, track)
    if room is not None and wide > room:
        raise ValueError(f"{text!r} is {wide:.0f} wide, more than {room:.0f}")
    x -= {"start": 0, "middle": wide / 2, "end": wide}[align]
    face, k, out = LETTERS[str(weight)], size / 1000, []
    for i, char in enumerate(text):
        advance, shape = face["glyphs"][char]
        out.append(outline(shape, x, y, k))
        x += (advance + track + face["kern"].get(text[i : i + 2], 0)) * k
    return f'<path fill="{fill}" d="{"".join(out)}"/>'


def square(x: float, y: float, s: float) -> str:
    return f"M{n(x)} {n(y)}h{n(s)}v{n(s)}h{n(-s)}z"


def shape(points: Iterable[tuple[float, float]], x: float, y: float, w: float, h: float) -> str:
    return "M" + "L".join(f"{n(x + a * w)} {n(y + b * h)}" for a, b in points) + "z"


CROSS = (
    (0.22, 0), (0.5, 0.28), (0.78, 0), (1, 0.22), (0.72, 0.5), (1, 0.78),
    (0.78, 1), (0.5, 0.72), (0.22, 1), (0, 0.78), (0.28, 0.5), (0, 0.22),
)  # fmt: skip
OCTAGON = (
    (0.2929, 0), (0.7071, 0), (1, 0.2929), (1, 0.7071),
    (0.7071, 1), (0.2929, 1), (0, 0.7071), (0, 0.2929),
)  # fmt: skip
ARROW = ((0, 0), (0.64, 0), (1, 0.5), (0.64, 1), (0, 1))


def path(fill: str, d: str) -> str:
    return f'<path fill="{fill}" d="{d}"/>'


def stroke(colour: str, wide: float, d: str, extra: str = "") -> str:
    return f'<path fill="none" stroke="{colour}" stroke-width="{n(wide)}"{extra} d="{d}"/>'


def ring(cx: float, cy: float, r: float, wide: float, colour: str) -> str:
    """A circle left open at the top: the question is still open."""
    gap = math.radians(33)
    x, y = r * math.sin(gap), -r * math.cos(gap)
    arc = f"M{n(cx + x)} {n(cy + y)}A{n(r)} {n(r)} 0 1 1 {n(cx - x)} {n(cy + y)}"
    return stroke(colour, wide, arc)


def stop(cx: float, cy: float, s: float, theme: Theme) -> list[str]:
    return [
        path(theme.hot, shape(OCTAGON, cx - s / 2, cy - s / 2, s, s)),
        words("STOP", cx, cy + s * 0.113, s * 0.315, WHITE, 900, -30, "middle", room=s * 0.9),
    ]


def document(height: float, title: str, description: str, body: Sequence[str]) -> str:
    size = round(height)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {size}" width="{W}" '
        f'height="{size}" role="img">\n<title>{title}</title>\n<desc>{description}</desc>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


# ------------------------------------------------------------------ the figures


def answers(theme: Theme) -> str:
    """Three words, three shapes. The word ARCI prints is under each sign."""
    height, cy, s = 306, 128, 188
    left, middle, right = 34, W / 2, W - 34 - s / 2
    body = [
        path(theme.field, f"M0 0h{W}v{height}h-{W}z"),
        path(theme.ink, shape(ARROW, left, cy - 64, 206, 128)),
        words("SHIP", left + 17, cy + 21, 58, theme.on_ink, 900, -30),
        ring(middle, cy, s / 2 - 9, 18, theme.ink),
        *stop(right, cy, s, theme),
    ]
    for i, line in enumerate(("NOT", "ENOUGH", "EVIDENCE", "YET")):
        body.append(words(line, middle, cy - 25 + i * 24, 25, theme.ink, 900, -20, "middle", 148))
    for word, x in (
        ("PASS", left + 103),
        ("INCONCLUSIVE", middle),
        ("BLOCK", right),
    ):
        body.append(words(word, x, height - 32, 32, theme.ink, 700, 0, "middle"))
    return document(
        height,
        "The three answers",
        "Three signs. An arrow says SHIP, and ARCI prints PASS. An open ring says NOT ENOUGH "
        "EVIDENCE YET, and ARCI prints INCONCLUSIVE. A stop sign says STOP, and ARCI prints BLOCK.",
        body,
    )


def run_figure(theme: Theme, run: Run) -> str:
    """One column per round, one square per task. The sign covers the rounds nobody had to run."""
    played = len(run.rounds)
    body: list[str] = []
    for x, name, score in ((0, "Old version", run.old), (415, "New version", run.new)):
        text = str(score)
        body += [
            words(name, x, 27, 32, theme.ink, 900, -10),
            words(text, x - 3, 112, 92, theme.ink, 900, -30),
            words(f"of {run.trials} passed", x + width(text, 92, 900, -30) + 9, 112, 32, theme.ink),
        ]
    c, top = W / run.cap, 142
    same = better = worse = unused = ""
    for column in range(run.cap):
        x = column * c
        if column >= played:
            unused += "".join(square(x + 3, top + i * c + 3, c - 6) for i in range(run.tasks))
            continue
        r = run.rounds[column]
        for i in range(run.tasks):
            y = top + i * c
            if i < r.worse:
                worse += shape(CROSS, x + 1.5, y + 1.5, c - 3, c - 3)
            elif i < r.worse + r.better:
                better += square(x + 1.5, y + 1.5, c - 3) + square(x + 13, y + 13, c - 26)
            else:
                same += square(x + 1.5, y + 1.5, c - 3)
    bottom = top + run.tasks * c
    body += [
        path(theme.ink, same),
        f'<path fill="{theme.ink}" fill-rule="evenodd" d="{better}"/>',
        path(theme.hot, worse),
        stroke(theme.ink, 1.5, unused, ' stroke-opacity=".35"'),
        *stop((played * c + W) / 2, (top + bottom) / 2, 222, theme),
        words(f"Stopped at round {played}", 0, bottom + 40, 32, theme.ink, 900, -10),
        words(f"of {run.cap} allowed", W, bottom + 40, 32, theme.ink, 700, 0, "end"),
    ]
    y = bottom + 92
    x = 0.0
    for label, fill, mark in (
        ("same", theme.ink, square(0.5, y - 22, 23)),
        ("worse", theme.hot, ""),
        ("better", theme.ink, ""),
    ):
        if label == "worse":
            mark = shape(CROSS, x, y - 23, 25, 25)
        if label == "better":
            mark = square(x, y - 22, 23) + square(x + 7, y - 15, 9)
        body.append(f'<path fill="{fill}" fill-rule="evenodd" d="{mark}"/>')
        body.append(words(label, x + 34, y, 30, theme.ink))
        x += 34 + width(label, 30, 700) + 36
    body.append(words("One column per round", W, y, 30, theme.ink, 700, 0, "end", W - x))
    return document(
        y + 14,
        "One instruction deleted from a plugin",
        f"Old version: {run.old} of {run.trials} passed. New version: {run.new} of {run.trials} "
        f"passed. Each column is one round of {run.tasks} tasks, sorted by result, so a row is not "
        f"one task. The new version did worse on "
        f"{min(r.worse for r in run.rounds)} or {max(r.worse for r in run.rounds)} tasks in every "
        f"round. ARCI said stop at round {played} of {run.cap}.",
        body,
    )


def crossing(theme: Theme, run: Run) -> str:
    """Both scores after every round. The first to reach the bar gives the answer."""
    left, right, top, bottom = 82, W - 4, 74, 398
    played = len(run.rounds)

    def at(i: int, score: float) -> tuple[float, float]:
        x = left + (right - left) * i / run.cap
        return x, bottom - (bottom - top) * (math.log10(score) + 3) / 5

    def line(points: Sequence[tuple[float, float]]) -> str:
        return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in points)

    block = [at(0, 1), *(at(i, r.block_score) for i, r in enumerate(run.rounds, 1))]
    passed = [at(0, 1), *(at(i, r.pass_score) for i, r in enumerate(run.rounds, 1))]
    bar_y = at(0, run.bar)[1]
    end, last = block[-1], run.rounds[-1]
    body = [
        path(theme.warm, f"{line(block)}L{n(end[0])} {n(at(0, 1)[1])}z"),
        stroke(theme.ink, 1, "".join(f"M{left} {n(at(0, s)[1])}H{right}" for s in (0.001, 1))),
        stroke(
            theme.ink,
            4,
            f"M{left} {n(bar_y)}H{right}",
            ' stroke-dasharray="1 9" stroke-linecap="round"',
        ),
        stroke(theme.ink, 6, line(passed), ' stroke-dasharray="14 9"'),
        stroke(theme.hot, 7, line(block), ' stroke-linejoin="round"'),
        path(theme.ink, square(passed[-1][0] - 9, passed[-1][1] - 9, 18)),
        path(theme.hot, shape(OCTAGON, end[0] - 15, end[1] - 15, 30, 30)),
        words("The first score to reach 40 decides", 0, 28, 32, theme.ink, 900, -12),
        words(str(run.bar), left - 14, bar_y + 11, 30, theme.ink, 900, 0, "end"),
        words("1", left - 14, at(0, 1)[1] + 10, 28, theme.ink, 700, 0, "end"),
        words(".001", left - 14, bottom, 28, theme.ink, 700, 0, "end"),
        words(f"BLOCK {last.block_score:.1f}", end[0] + 30, bar_y + 42, 32, theme.ink, 900, -10),
        words(f"PASS {last.pass_score:.4f}", end[0] + 30, passed[-1][1] + 10, 30, theme.ink),
        words("round 1", at(1, 1)[0], bottom + 42, 28, theme.ink, 700, 0, "middle"),
        words(str(played), end[0], bottom + 42, 28, theme.ink, 900, 0, "middle"),
        words(str(run.cap), right, bottom + 42, 28, theme.ink, 700, 0, "end"),
    ]
    return document(
        bottom + 58,
        "Evidence after every round",
        f"A log scale over {run.cap} rounds. The BLOCK score rises from 1 to "
        f"{last.block_score:.1f} and passes the bar of {run.bar} at round {played}. The PASS "
        f"score falls from 1 to {last.pass_score:.4f}. The remaining rounds were not needed.",
        body,
    )


def figures() -> dict[str, str]:
    run = read_run()
    return {
        f"{name}-{mode}.svg": draw
        for mode, theme in (("light", LIGHT), ("dark", DARK))
        for name, draw in (
            ("answers", answers(theme)),
            ("run", run_figure(theme, run)),
            ("crossing", crossing(theme, run)),
        )
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draw the README's front page figures.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="regenerate the files")
    mode.add_argument("--check", action="store_true", help="compare the committed files")
    args = parser.parse_args(argv)
    drawn = figures()
    if args.write:
        for name, svg in drawn.items():
            (ASSETS / name).write_bytes(svg.encode())
        print("wrote " + ", ".join(drawn))
        return 0
    stale = [
        name
        for name, svg in drawn.items()
        if not (ASSETS / name).is_file() or (ASSETS / name).read_text("utf-8") != svg
    ]
    if stale:
        print("missing or stale: " + ", ".join(stale), file=sys.stderr)
        return 1
    print("figures are current: " + ", ".join(drawn))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
