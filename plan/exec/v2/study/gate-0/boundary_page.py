"""Gate-0: write boundary.md from the simulation outputs in boundary/.

    python boundary_page.py     # reads boundary/*.json next to this file, writes boundary.md

No registered data is read. The inputs come from boundary.py, null_c1.py and, for the
last section, from gate0.py and tables.py run on the output of synthetic.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from boundary import PATTERN
from tables import GATE_NAMES, median_width

HERE = Path(__file__).parent
DRIFTS = ("0.5", "0.75", "1", "1.5", "2", "3")
# Variance of a run's pass rate on 500 independent tasks, in squared points.
NOISE = sum(rate * (1 - rate) for rate in PATTERN) / len(PATTERN) / 500 * 100 * 100
INTRO = """# Gate-0: what the gates do when the proof's conditions hold exactly

Written before any registered outcome was read. Every number on this page comes from
hand-made pass rates and a seeded random generator. No registered data is involved.

- **Pass rates.** Out of every 20 tasks, 7 never pass, 5 always pass, and 8 pass with
  probability 0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8 or 0.9. The mean pass rate is 45% on 500
  tasks and 42% on 50 tasks.
- **Runs.** Every run is drawn fresh and independently, so the conditions in
  [PROOF.md](PROOF.md) hold exactly.
- **Planted loss.** Each pass on the new side is turned into a fail with probability
  (loss) / (mean pass rate), so the true loss is exactly 0, 2, 5 or 10 points.
- **Budget.** Five runs per side, with a look after every round.

Scripts: [boundary.py](boundary.py), [null_c1.py](null_c1.py), [synthetic.py](synthetic.py),
[study_noise.py](study_noise.py), [boundary_page.py](boundary_page.py). Outputs:
[boundary/](boundary/).
"""
NOTES = """What this shows, before the real count:

- The interval is wrong well under 2.5% of the time on each side, as the proof requires.
- On 500 tasks the headline rule blocks about two thirds of exact 5-point losses within
  five rounds. Criterion C3 asks for 70%. Section 5 shows how rarely that is reached.
- The classical tests with the same two margins decide more often. The paired test at one
  look, the paired test corrected for five looks, and the t test on run scores all block
  more 5-point losses than the headline rule, and stay near or under 2.5% wrong here.
- The paired test checked after every round without a correction blocks a 2-point loss more
  than 2.5% of the time. No other two-margin gate does.
- The shipped rule (margin 10) passes almost every 5-point loss, and cannot decide a loss
  of exactly 10 points.
- The sign test checked after every round blocks an unchanged agent more than 2.5% of the time.
- On 50 tasks the headline rule is undecided most of the time, at every loss up to 5 points.
"""


def load(name: str) -> Any:
    return json.loads((HERE / "boundary" / name).read_text(encoding="utf-8"))


def pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.2f}%"


def boundary_section(rows: list[dict[str, Any]]) -> list[str]:
    out = [
        "## 1. Each gate at the exact boundaries",
        "",
        f"{rows[0]['splits']} fresh comparisons per cell "
        "([boundary/boundary.json](boundary/boundary.json)). "
        "B = BLOCK, P = PASS (or ships), U = undecided.",
        "",
    ]
    for n in (500, 50):
        cells = {row["loss"]: row for row in rows if row["n"] == n}
        drops = ", ".join(
            f"{100 * row['drop_sum'] / (row['splits'] * n * row['rounds']):.2f}"
            for row in cells.values()
        )
        out += [
            f"### {n} tasks",
            "",
            f"Mean score drop in the four cells, in points: {drops}.",
            "",
            "| Gate | No loss: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U "
            "| 10-point loss: B / P / U |",
            "|---|---|---|---|---|",
        ]
        for gate, name in GATE_NAMES.items():
            line = f"| {name} |"
            for row in cells.values():
                line += " " + " / ".join(pct(v, row["splits"]) for v in row["gates"][gate]) + " |"
            out.append(line)
        out += [
            "",
            "| Interval | True loss | Says more than the truth | Says less than the truth "
            "| Median width (points) |",
            "|---|---|---|---|---|",
        ]
        for stakes in ("shipped", "wide"):
            for loss, row in cells.items():
                stats = row["interval"][stakes]
                out.append(
                    f"| {stakes} stakes | {loss} | {pct(stats['claims_more'], row['splits'])} "
                    f"| {pct(stats['claims_less'], row['splits'])} "
                    f"| {median_width([row], stakes)} |"
                )
        out.append("")
    return [*out, NOTES]


def c1_fails(study: dict[str, Any]) -> bool:
    return any(
        40 * study[f"{n}|5"][side] > study[f"{n}|5"]["comparisons"]
        for n in (500, 50)
        for side in ("says_loss", "says_gain")
    )


def mean_and_top(studies: list[dict[str, Any]], cell: str, field: str) -> tuple[str, str]:
    shares = [study[cell][field] / study[cell]["comparisons"] for study in studies]
    return f"{100 * sum(shares) / len(shares):.2f}%", f"{100 * max(shares):.2f}%"


def null_section(studies: list[dict[str, Any]]) -> list[str]:
    out = [
        "## 2. How noisy criterion C1 is",
        "",
        "The real count reuses each setup's ten runs in every split, so its pooled shares are",
        "noisier than the number of comparisons suggests. To measure that noise,",
        f"[null_c1.py](null_c1.py) builds {len(studies)} synthetic studies. Each has 12 setups",
        "of 10 independent runs on 500 tasks, and is counted exactly as class A is counted on",
        "the real data ([boundary/null_c1.json](boundary/null_c1.json)).",
        "",
        "| Tasks | Runs per side | Interval says loss: mean, largest study "
        "| Interval says gain: mean, largest study | Sign test after every round BLOCKs: mean, "
        "largest |",
        "|---|---|---|---|---|",
    ]
    for n in (500, 50):
        for k in (1, 2, 3, 5):
            cells = [
                ", ".join(mean_and_top(studies, f"{n}|{k}", field))
                for field in ("says_loss", "says_gain", "block_sign_peek")
            ]
            out.append(f"| {n} | {k} | " + " | ".join(cells) + " |")
    failed = sum(c1_fails(study) for study in studies)
    top = max(
        study[f"{n}|5"][side] / study[f"{n}|5"]["comparisons"]
        for study in studies
        for n in (500, 50)
        for side in ("says_loss", "says_gain")
    )
    out += [
        "",
        f"C1 (its four numbers, five runs per side) failed in {failed} of {len(studies)} "
        f"synthetic studies. The largest single number was {100 * top:.2f}%. So with independent",
        f"tasks C1 rarely fails by bad luck. {len(studies)} studies cannot rule out a chance of",
        "a few percent.",
        "",
    ]
    return out


def drift_section() -> list[str]:
    out = [
        "## 3. How much run drift C1 can detect",
        "",
        "The same synthetic studies, but now every run of every setup moves as a whole: all of",
        "its flaky tasks shift by one common amount, so that the run's pass rate moves by the",
        "standard deviation shown (`null_c1.py --drift`). 40 studies per row. With independent",
        f"tasks a run's pass rate has a standard deviation of {NOISE**0.5:.2f} points on 500",
        "tasks. The second column is the variance of run totals this drift gives, as a",
        "multiple of that: it is what criterion C4's ratio would be on average.",
        "",
        "| Drift of a run's pass rate (s.d., points) | Variance ratio | Studies where C1 fails "
        "| 500 tasks: says loss, says gain (mean) | 50 tasks: says loss, says gain (mean) "
        "| Two-margin paired test, one look, BLOCKs an unchanged agent (500 tasks, mean) |",
        "|---|---|---|---|---|---|",
    ]
    fails: dict[str, str] = {}
    for drift in DRIFTS:
        studies = load(f"drift-{drift}.json")
        failed = sum(c1_fails(study) for study in studies)
        fails[drift] = f"{failed} of {len(studies)}"
        cells = [
            ", ".join(
                mean_and_top(studies, f"{n}|5", side)[0] for side in ("says_loss", "says_gain")
            )
            for n in (500, 50)
        ]
        tost = mean_and_top(studies, "500|5", "block_tost")[0]
        ratio = 1 + float(drift) ** 2 / NOISE
        out.append(
            f"| {drift} | {ratio:.1f} | {failed} of {len(studies)} | {cells[0]} | {cells[1]} "
            f"| {tost} |"
        )
    out += [
        "",
        f"- C1 failed in {fails['0.5']} studies when a run's pass rate drifted by half a point,",
        f"  in {fails['0.75']} at three quarters of a point, and in {fails['1']} at one point.",
        "  So C1 on 500 tasks is a sharp test of run drift. It starts to fail once the",
        "  variance of run totals is about one and a half times what independent tasks give.",
        "- If C1 holds on the real data, drift of about half a point per run is not ruled out.",
        "- The 50-task shares react far less: their means stay under 2.5% up to a drift of",
        "  2 points. On a small suite, task-level noise swamps the drift.",
        "- The paired test at one look blocks an unchanged agent only at large drift, because",
        "  a BLOCK needs a loss above the 2-point tolerance. Drift hurts it at the 2-point and",
        "  5-point boundaries first, which the gate tables of section 4 show.",
        "",
    ]
    return out


def synthetic_section(summary: dict[str, Any]) -> list[str]:
    out = [
        "## 4. The whole count, run on a synthetic study that drifts",
        "",
        "[synthetic.py](synthetic.py) builds one more synthetic study in the registered file",
        "layout. In four of its twelve setups, each run shifts all of its flaky tasks by one",
        "common amount (standard deviation 4 points of pass probability). One setup passes so",
        "rarely that most of its planted losses are skipped. `gate0.py` and `tables.py` were",
        "run on it ([boundary/drift-summary.json](boundary/drift-summary.json); every table,",
        "with all fifteen gates, is in [boundary/drift-tables.md](boundary/drift-tables.md)).",
        "",
        "| Shipped stakes, five runs per side | Says loss | Says gain |",
        "|---|---|---|",
    ]
    for n in (500, 50):
        cell = summary["same_by_version"][f"shipped|n{n}"]
        for label, (more, less, total) in (
            ("drifting data", cell["real"]),
            ("same data shuffled within tasks", cell["shuffled_total"]),
        ):
            out.append(
                f"| {n} tasks, {label} | {more} of {total} ({pct(more, total)}) "
                f"| {less} of {total} ({pct(less, total)}) |"
            )
    main, pooled = summary["all"]["shipped"], summary["C4"]["pooled"]
    words = {True: "holds", False: "fails", None: "cannot be judged"}
    out += [
        "",
        f"- On this study C1 {words[main['C1_met']]}, C2 {words[main['C2_met']]} and "
        f"C3 {words[main['C3_met']]}.",
        f"- The run-drift test (C4) reports a mean variance ratio of {pooled['mean_ratio']:.2f} "
        f"and p = {pooled['p_value']:.3f}.",
        f"- Skipped planted-loss combinations: {len(summary['skipped_planted'])}.",
        f'- The fixed reading for this outcome: "{summary["reading"]}"',
        "- So the registered test can fail, the drift test can see why, and the shuffled",
        "  versions show what the same data would give without drift.",
        "",
    ]
    return out


def spread_cells(shares: list[float]) -> str:
    mean = sum(shares) / len(shares)
    sd = (sum((x - mean) ** 2 for x in shares) / len(shares)) ** 0.5
    over = sum(x > 0.025 for x in shares)
    return (
        f"{100 * mean:.2f}% | {100 * sd:.2f} | {100 * max(shares):.2f}% | {over} of {len(shares)}"
    )


def noise_section(studies: list[dict[str, Any]]) -> list[str]:
    def shares(loss: int, gate: str, code: int) -> list[float]:
        return [s[str(loss)]["gates"][gate][code] / s[str(loss)]["splits"] for s in studies]

    def claims(loss: int, field: str) -> list[float]:
        return [
            s[str(loss)]["interval"]["shipped"][field] / s[str(loss)]["splits"] for s in studies
        ]

    out = [
        "## 5. How much the pooled shares move from study to study",
        "",
        f"[study_noise.py](study_noise.py) builds {len(studies)} synthetic studies of the",
        "registered size (12 setups of 10 independent runs on 500 tasks) and counts each one at",
        "five runs per side on the registered splits, with 2-point and 5-point losses planted",
        "as registered ([boundary/study-noise.json](boundary/study-noise.json)). Every",
        "assumption holds, so all the movement below is chance. Each study has 2,400",
        "comparisons per loss.",
        "",
        "| Share, 500 tasks | Mean | S.d. across studies (points) | Largest study "
        "| Studies over 2.5% |",
        "|---|---|---|---|---|",
    ]
    rows = [
        ("Interval says loss, own rerun", claims(0, "claims_more")),
        ("Interval says gain, own rerun", claims(0, "claims_less")),
        ("Interval says more than a planted 2 points", claims(2, "claims_more")),
        ("Interval says less than a planted 2 points", claims(2, "claims_less")),
        ("Interval says more than a planted 5 points", claims(5, "claims_more")),
        ("Interval says less than a planted 5 points", claims(5, "claims_less")),
    ]
    for gate in ("arci_2_5", "tost", "tost_bonf", "run_t", "tost_peek"):
        rows.append((f"{GATE_NAMES[gate]}: BLOCKs a 2-point loss", shares(2, gate, 0)))
        rows.append((f"{GATE_NAMES[gate]}: PASSes a 5-point loss", shares(5, gate, 1)))
    out += [f"| {name} | {spread_cells(values)} |" for name, values in rows]
    out += [
        "",
        "| Blocks a 5-point loss, 500 tasks | Mean | Smallest study | Largest study "
        "| Studies at 70% or more |",
        "|---|---|---|---|---|",
    ]
    for gate in ("arci_2_5", "arci_2_5_wide", "tost", "tost_bonf", "run_t"):
        values = shares(5, gate, 0)
        out.append(
            f"| {GATE_NAMES[gate]} | {100 * sum(values) / len(values):.1f}% "
            f"| {100 * min(values):.1f}% | {100 * max(values):.1f}% "
            f"| {sum(v >= 0.7 for v in values)} of {len(values)} |"
        )
    power = shares(5, "arci_2_5", 0)
    over = {
        gate: (
            sum(v > 0.025 for v in shares(2, gate, 0)),
            sum(v > 0.025 for v in shares(5, gate, 1)),
        )
        for gate in ("tost", "tost_bonf", "run_t")
    }
    top = max(max(shares(2, gate, 0) + shares(5, gate, 1)) for gate in over)
    reached = sum(v >= 0.7 for v in power)
    sides = ("claims_more", "claims_less")
    widest = max(max(claims(loss, side)) for loss in (0, 2, 5) for side in sides)
    out += [
        "",
        f"- The headline rule blocked {100 * min(power):.1f}% to {100 * max(power):.1f}% of",
        f"  5-point losses and reached 70% in {reached} of {len(power)} studies. So",
        "  criterion C3 is expected to fail on data as noisy as these hand-made rates. It can",
        "  hold only if real runs have fewer tasks that flip between runs.",
        "- The paired test at one look, the paired test corrected for the looks and the t test",
        "  on run scores are 2.5% tests, and the losses are planted exactly on their margins.",
        "  So they sit near 2.5% wrong by design. With every assumption true they went over",
        f"  2.5% in {over['tost'][0]} and {over['tost'][1]}, {over['tost_bonf'][0]} and "
        f"{over['tost_bonf'][1]}, and {over['run_t'][0]} and {over['run_t'][1]} of {len(power)}",
        "  studies (BLOCK of a 2-point loss, PASS of a 5-point loss). The largest single",
        f"  share was {100 * top:.2f}%. A rival a little over 2.5% on the real data is chance.",
        f"- The interval's own shares never passed 2.5% here. Its largest was {100 * widest:.2f}%.",
        "",
    ]
    return out


def main() -> int:
    text = [INTRO]
    text += boundary_section(load("boundary.json"))
    text += null_section(load("null_c1.json"))
    text += drift_section()
    text += synthetic_section(load("drift-summary.json"))
    text += noise_section(load("study-noise.json"))
    (HERE / "boundary.md").write_text("\n".join(text), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
