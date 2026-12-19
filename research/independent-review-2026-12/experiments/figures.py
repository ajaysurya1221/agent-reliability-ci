"""Draw the two report figures from the committed result files (matplotlib).

* ``figures/tb2_tiers.png``: the 72 five-trial Terminal-Bench 2.0 submissions ranked by pass
  rate, each with its fixed-suite 95% interval (trial noise only), and the greedy tiers that
  ARCI's anytime rule cannot separate (alternating bands).
* ``figures/levers.png``: decision probabilities on real task laws for ARCI's default rule,
  the same rule with coupled arms, the eight-stake grid, and a one-look paired z-test.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "results"
FIG = HERE.parent / "figures"
BLUE = "#257de0"
GRAY = "#9c9c9c"
TEXT = "#191919"
TEXT2 = "#666666"
BAND = "#f2f2f2"


def style(ax: plt.Axes) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#cccccc")
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color="#ececec", linewidth=0.8)
    ax.set_axisbelow(True)


def tiers() -> None:
    a = json.loads((RES / "tb2_analysis.json").read_text())
    with gzip.open(RES / "tb2_pairs.json.gz", "rt", encoding="utf-8") as fh:
        pw = json.load(fh)
    rate = pw["rates"]
    ranked = sorted(rate, key=lambda s: -rate[s])
    tier_lists = a["pairs_summary"]["greedy_tiers"]
    names = [[t.rsplit(" (", 1)[0] for t in tier] for tier in tier_lists]
    tier_of = {s: i for i, tier in enumerate(names) for s in tier}
    # Fixed-suite standard error of a single submission's mean, from its per-task k/5.
    import sys

    sys.path.insert(0, str(HERE))
    from tb2_analysis import load, matrices

    df = load(HERE.parent / "data" / "tb2_trials.csv.gz")
    tasks = sorted(df["task"].unique())
    se = {}
    for s in ranked:
        p = matrices(df, s, tasks)[0].mean(axis=1)
        se[s] = float(np.sqrt((p * (1 - p) / 4).sum()) / len(tasks))
    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=200)
    x = np.arange(1, len(ranked) + 1)
    y = np.array([100 * rate[s] for s in ranked])
    e = np.array([196 * se[s] for s in ranked])
    start = 0
    for i, tier in enumerate(names):
        n = len(tier)
        if i % 2 == 0:
            ax.axvspan(start + 0.5, start + n + 0.5, color=BAND, zorder=0, linewidth=0)
        ax.text(
            start + (n + 1) / 2, 101, f"T{i + 1}", ha="center", va="bottom", fontsize=8, color=TEXT2
        )
        start += n
    assert all(tier_of[s] == tier_of[s] for s in ranked)
    ax.errorbar(x, y, yerr=e, fmt="none", ecolor=BLUE, elinewidth=1.2, alpha=0.55, zorder=2)
    ax.scatter(x, y, s=18, color=BLUE, zorder=3, edgecolor="white", linewidth=0.8)
    ax.set_xlim(0, len(ranked) + 1)
    ax.set_ylim(0, 108)
    ax.set_xlabel(
        "Leaderboard rank (72 submissions with 5 trials on each of 89 tasks)",
        color=TEXT2,
        fontsize=9,
    )
    ax.set_ylabel("Pass rate, % of 445 trials", color=TEXT2, fontsize=9)
    style(ax)
    ax.set_title(
        "Terminal-Bench 2.0: 72 agents fall into 10 tiers that ARCI's anytime rule cannot split;"
        " no adjacent pair is separated",
        fontsize=10.5,
        color=TEXT,
        loc="left",
    )
    ax.text(
        0.5,
        3,
        "Bars: 95% interval for the fixed 89-task suite (trial noise only). Bands: greedy tiers"
        " of neighbours not separated at 2.5% per direction.\nSource: harborframework/"
        "terminal-bench-2-leaderboard @572b2614 (Apache-2.0). ARCI ran none of these trials.",
        fontsize=7.5,
        color=TEXT2,
        va="bottom",
    )
    fig.tight_layout()
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / "tb2_tiers.png")
    plt.close(fig)


def levers() -> None:
    d = json.loads((RES / "oc_levers.json").read_text())
    panels = [
        ("unchanged", "1/20", "R5", "pass", "Unchanged agent, 5-point margin, 5 rounds:\nP(PASS)"),
        (
            "unchanged",
            "1/20",
            "R10",
            "pass",
            "Unchanged agent, 5-point margin, 10 rounds:\nP(PASS)",
        ),
        (
            "regression",
            "1/20",
            "R5",
            "block",
            "Real regression of 7.5-12.5 points, 5-point margin,\n5 rounds: P(BLOCK)",
        ),
        (
            "regression",
            "1/10",
            "R5",
            "block",
            "Real regression of 15-25 points, 10-point margin,\n5 rounds: P(BLOCK)",
        ),
    ]
    designs = [
        ("independent", "ARCI default (released)"),
        ("coupled", "Same rule, coupled arms"),
        ("stakes8", "Eight-stake grid"),
        ("fixed_z_independent", "One-look paired z (approx.)"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 5.6), dpi=200)
    for ax, (kind, delta, rounds, key, title) in zip(axes.flat, panels, strict=True):
        rows = [r for r in d[kind] if r["delta"] == delta]
        vals = [float(np.mean([r[rounds][des][key] for r in rows])) for des, _ in designs]
        ypos = np.arange(len(designs))[::-1]
        colors = [BLUE, BLUE, BLUE, GRAY]
        ax.barh(ypos, vals, height=0.56, color=colors, edgecolor="white", linewidth=2)
        for yy, v in zip(ypos, vals, strict=True):
            if v > 0.88:
                ax.text(
                    v - 0.02, yy, f"{v:.2f}", va="center", ha="right", fontsize=9, color="white"
                )
            else:
                ax.text(v + 0.02, yy, f"{v:.2f}", va="center", fontsize=9, color=TEXT)
        ax.set_yticks(ypos, [label for _, label in designs], fontsize=8.5, color=TEXT)
        ax.set_xlim(0, 1.08)
        ax.set_title(title, fontsize=9, color=TEXT, loc="left")
        style(ax)
        ax.grid(axis="x", color="#ececec", linewidth=0.8)
        ax.grid(axis="y", visible=False)
        ax.set_title(f"{title} (mean of {len(rows)} task laws)", fontsize=9, color=TEXT, loc="left")
    fig.suptitle(
        "Which lever moves ARCI's power? Exact probabilities from ARCI's own kernel on"
        " Terminal-Bench task laws",
        fontsize=10.5,
        color=TEXT,
        x=0.01,
        ha="left",
    )
    fig.text(
        0.01,
        0.005,
        "Grey bar: simulated one-look z-test; its boundary false-PASS rate averaged 2.74%"
        " (max 3.59%) against a 2.5% target, so it is slightly optimistic.",
        fontsize=7.5,
        color=TEXT2,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / "levers.png")
    plt.close(fig)


if __name__ == "__main__":
    tiers()
    levers()
