"""Gate-0: turn counts.jsonl and runs.jsonl into the registered criteria and tables.

    python tables.py OUT_DIR    # reads counts.jsonl, runs.jsonl and shuffles.jsonl in OUT_DIR,
                                # writes OUT_DIR/summary.json and OUT_DIR/tables.md

Nothing here reads a report file. Every number is a sum or ratio of registered counts.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Iterable
from fractions import Fraction
from pathlib import Path
from typing import Any

BLOCK, PASS, OPEN = 0, 1, 2
RUNS = 10
LIMIT = Fraction(1, 40)
MODELS = ("qwen3-32b", "deepswe", "devstral")
GATE_NAMES = {
    "drop_any": "Score dropped at all",
    "drop_2pt": "Score dropped 2 points or more",
    "drop_5pt": "Score dropped 5 points or more",
    "wilson": "Wilson 95% intervals do not overlap",
    "fisher": "Fisher exact test, one look",
    "sign": "Exact paired sign test, one look",
    "sign_peek": "Paired sign test after every round",
    "tost": "Fixed-sample two-margin paired test, one look",
    "tost_peek": "The same two-margin test after every round",
    "arci_shipped": "ARCI as shipped (margin 10)",
    "arci_2_10": "ARCI two-margin (2 and 10)",
    "arci_2_5": "ARCI two-margin (2 and 5)",
    "arci_2_5_wide": "ARCI two-margin (2 and 5), wider stakes",
}

Row = dict[str, Any]


def model_of(setup: str) -> str:
    lowered = setup.lower()
    return "qwen3-32b" if "qwen" in lowered else "deepswe" if "deepswe" in lowered else "devstral"


def read(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def pick(rows: Iterable[Row], **want: Any) -> list[Row]:
    return [row for row in rows if all(row[key] == value for key, value in want.items())]


def gate_sum(rows: Iterable[Row], gate: str) -> tuple[int, int, int, int]:
    """(BLOCK, PASS, INCONCLUSIVE, comparisons) for one gate over some rows."""
    block = passed = undecided = 0
    for row in rows:
        b, p, o = row["gates"][gate]
        block, passed, undecided = block + b, passed + p, undecided + o
    return block, passed, undecided, block + passed + undecided


def interval_sum(rows: Iterable[Row], stakes: str) -> tuple[int, int, int]:
    """(claims more than the truth, claims less than the truth, comparisons)."""
    more = less = total = 0
    for row in rows:
        stats = row["interval"][stakes]
        more, less, total = (
            more + stats["claims_more"],
            less + stats["claims_less"],
            total + row["splits"],
        )
    return more, less, total


def median_width(rows: Iterable[Row], stakes: str) -> float | None:
    """Median interval width in points, over every comparison in the rows."""
    widths: dict[int, int] = {}
    for row in rows:
        for width, count in row["interval"][stakes]["width"]:
            widths[width] = widths.get(width, 0) + count
    total = sum(widths.values())
    if not total:
        return None
    seen = 0
    for width in sorted(widths):
        seen += widths[width]
        if 2 * seen >= total:
            return width / 2
    return None


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({100 * part / whole:.2f}%)" if whole else "none"


def within(part: int, whole: int) -> bool:
    return whole > 0 and Fraction(part, whole) <= LIMIT


def criteria(
    counts: list[Row], keep: Callable[[Row], bool] = lambda row: True, *, shuffled: bool = False
) -> dict[str, Any]:
    """C1 to C3 for each stake set, on the rows that `keep` selects.

    With shuffled=True the same-agent rows are the shuffled versions instead of the real one.
    """
    rows = [row for row in counts if keep(row)]
    same = [
        row for row in pick(rows, **{"class": "A"}, k=5) if (row["version"] != "real") == shuffled
    ]
    planted = pick(rows, **{"class": "B"}, k=5)
    out: dict[str, Any] = {}
    for stakes, gate in (("shipped", "arci_2_5"), ("wide", "arci_2_5_wide")):
        c1: dict[str, Any] = {}
        c2: dict[str, Any] = {}
        for n in (500, 50):
            more, less, total = interval_sum(pick(same, n=n), stakes)
            c1[f"n{n}"] = {"says_loss": more, "says_gain": less, "comparisons": total}
            block_same = gate_sum(pick(same, n=n), gate)
            block_two = gate_sum(pick(planted, n=n, loss=2), gate)
            pass_five = gate_sum(pick(planted, n=n, loss=5), gate)
            c2[f"n{n}"] = {
                "block_same": [block_same[BLOCK], block_same[3]],
                "block_2pt": [block_two[BLOCK], block_two[3]],
                "pass_5pt": [pass_five[PASS], pass_five[3]],
            }
        power = gate_sum(pick(planted, n=500, loss=5), gate)
        out[stakes] = {
            "C1": c1,
            "C1_met": all(
                within(cell["says_loss"], cell["comparisons"])
                and within(cell["says_gain"], cell["comparisons"])
                for cell in c1.values()
            ),
            "C2": c2,
            "C2_met": all(within(*pair) for cell in c2.values() for pair in cell.values()),
            "C3": [power[BLOCK], power[3]],
            "C3_met": power[3] > 0 and Fraction(power[BLOCK], power[3]) >= Fraction(7, 10),
        }
    return out


def run_effect(runs: list[Row], shuffles: list[Row]) -> dict[str, Any]:
    """C4: is the spread of run totals larger than independent tasks would give?

    The ratio compares the sample variance of the ten run totals with the sum of the
    per-task sample variances. The p-value is exact: it is the rank of the real spread
    among the spreads of the shuffled versions, which keep every task's pass count.
    """
    spreads = {row["setup"]: row for row in shuffles}
    out: dict[str, Any] = {}
    versions = len(next(iter(spreads.values()))["shuffled_spread"])
    pooled_real = Fraction(0)
    pooled_shuffled = [Fraction(0)] * versions
    for row in sorted(pick(runs, set="all"), key=lambda r: r["setup"]):
        totals = row["run_totals"]
        scale = RUNS * (RUNS - 1)
        expected = Fraction(
            sum(s * (RUNS - s) * count for s, count in enumerate(row["task_passes"])), scale
        )
        mine = spreads[row["setup"]]
        ratio = Fraction(mine["spread"], scale) / expected
        as_large = sum(1 for value in mine["shuffled_spread"] if value >= mine["spread"])
        out[row["setup"]] = {
            "pass_rate": sum(totals) / (RUNS * row["n"]),
            "run_totals": totals,
            "ratio": float(ratio),
            "p_value": (1 + as_large) / (1 + versions),
            "above_1_5": ratio > Fraction(3, 2),
        }
        pooled_real += ratio
        pooled_shuffled = [
            total + Fraction(value, scale) / expected
            for total, value in zip(pooled_shuffled, mine["shuffled_spread"], strict=True)
        ]
    as_large = sum(1 for value in pooled_shuffled if value >= pooled_real)
    p_value = Fraction(1 + as_large, 1 + versions)
    out["pooled"] = {
        "mean_ratio": float(pooled_real / len(spreads)),
        "p_value": float(p_value),
        "run_effect": p_value <= Fraction(1, 20),
        "shuffled_versions": versions,
    }
    return out


def same_by_version(counts: list[Row]) -> dict[str, Any]:
    """C1's two counts for the real data and for each replayed shuffled version."""
    out: dict[str, Any] = {}
    same = pick(counts, **{"class": "A"}, k=5)
    for stakes in ("shipped", "wide"):
        for n in (500, 50):
            rows = pick(same, n=n)
            per_version: dict[str, list[int]] = {}
            for version in sorted({row["version"] for row in rows}):
                more, less, total = interval_sum(pick(rows, version=version), stakes)
                per_version[version] = [more, less, total]
            real = sum(per_version["real"][:2])
            others = [sum(v[:2]) for name, v in per_version.items() if name != "real"]
            out[f"{stakes}|n{n}"] = {
                "real": per_version["real"],
                "shuffled": [v for name, v in per_version.items() if name != "real"],
                "shuffled_at_least_real": sum(1 for value in others if value >= real),
            }
    return out


def gate_table(counts: list[Row], n: int, k: int) -> list[str]:
    same = pick(counts, **{"class": "A"}, version="real", n=n, k=k)
    planted = pick(counts, **{"class": "B"}, n=n, k=k)
    lines = [
        f"### {n} tasks, {k} run{'s' if k > 1 else ''} per side",
        "",
        "| Gate | BLOCKs a copy of itself | BLOCKs a 2-point loss | Ships a 5-point loss "
        "| Undecided on a 5-point loss | BLOCKs a 5-point loss | Ships a 10-point loss |",
        "|---|---|---|---|---|---|---|",
    ]
    for gate, name in GATE_NAMES.items():
        a = gate_sum(same, gate)
        two = gate_sum(pick(planted, loss=2), gate)
        five = gate_sum(pick(planted, loss=5), gate)
        ten = gate_sum(pick(planted, loss=10), gate)
        lines.append(
            f"| {name} | {share(a[BLOCK], a[3])} | {share(two[BLOCK], two[3])} "
            f"| {share(five[PASS], five[3])} | {share(five[OPEN], five[3])} "
            f"| {share(five[BLOCK], five[3])} | {share(ten[PASS], ten[3])} |"
        )
    return [*lines, ""]


def interval_table(counts: list[Row]) -> list[str]:
    lines = [
        "| Tasks | Runs per side | Version | Stakes | Says loss | Says gain "
        "| Median width (points) |",
        "|---|---|---|---|---|---|---|",
    ]
    same = pick(counts, **{"class": "A"})
    for n in (500, 50):
        for k in sorted({row["k"] for row in same}):
            for version in ("real", "shuffled"):
                rows = [
                    row
                    for row in pick(same, n=n, k=k)
                    if (row["version"] == "real") == (version == "real")
                ]
                for stakes in ("shipped", "wide"):
                    more, less, total = interval_sum(rows, stakes)
                    lines.append(
                        f"| {n} | {k} | {version} | {stakes} | {share(more, total)} "
                        f"| {share(less, total)} | {median_width(rows, stakes)} |"
                    )
    return [*lines, ""]


def change_table(counts: list[Row], runs: list[Row], k: int) -> list[str]:
    """Class C at 500 tasks: reference loss from all ten runs, then each gate's verdicts."""
    totals = {row["setup"]: row["run_totals"] for row in pick(runs, set="all")}
    lines = [
        f"### Real one-factor changes, 500 tasks, {k} run{'s' if k > 1 else ''} per side",
        "",
        "| Old → new | Loss over all ten runs (points) | ± 2 s.e. | ARCI 2/5: B / P / undecided "
        "| Interval, median width | Shipped: B / P / undecided "
        "| Two-margin test, one look: B / P / undecided | Score dropped at all: B |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in sorted(
        pick(counts, **{"class": "C"}, n=500, k=k), key=lambda r: (r["old"], r["new"])
    ):
        old, new = totals[row["old"]], totals[row["new"]]
        loss = (sum(old) - sum(new)) / (RUNS * 500) * 100

        def variance(values: list[int]) -> float:
            mean = sum(values) / RUNS
            return sum((v - mean) ** 2 for v in values) / (RUNS - 1)

        se = ((variance(old) + variance(new)) / RUNS) ** 0.5 / 500 * 100
        cells = [
            " / ".join(str(v) for v in row["gates"][gate])
            for gate in ("arci_2_5", "arci_shipped", "tost")
        ]
        lines.append(
            f"| {row['old']} → {row['new']} | {loss:+.2f} | {2 * se:.2f} | {cells[0]} "
            f"| {median_width([row], 'shipped')} | {cells[1]} | {cells[2]} "
            f"| {row['gates']['drop_any'][BLOCK]} of {row['splits']} |"
        )
    return [*lines, ""]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    counts, runs = read(out / "counts.jsonl"), read(out / "runs.jsonl")
    shuffles = read(out / "shuffles.jsonl")
    summary: dict[str, Any] = {
        "all": criteria(counts),
        "without_model": {
            model: criteria(counts, lambda row, m=model: model_of(row["old"]) != m)
            for model in MODELS
        },
        "by_setup": {
            setup: criteria(counts, lambda row, s=setup: row["old"] == s)
            for setup in sorted({row["old"] for row in counts})
        },
        "shuffled": criteria(counts, shuffled=True),
        "same_by_version": same_by_version(counts),
        "C4": run_effect(runs, shuffles),
        "skipped_planted": sorted(
            {
                (row["old"], row["set"], loss)
                for row in pick(counts, **{"class": "A"}, version="real")
                for loss in (2, 5, 10)
            }
            - {(row["old"], row["set"], row["loss"]) for row in pick(counts, **{"class": "B"})}
        ),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    text = ["# Gate-0 tables", "", "## Interval on same-agent comparisons", ""]
    text += interval_table(counts)
    text += ["## Gates", ""]
    for n in (500, 50):
        for k in sorted({row["k"] for row in counts}):
            text += gate_table(counts, n, k)
    text += ["## Real changes", ""]
    for k in sorted({row["k"] for row in counts}):
        text += change_table(counts, runs, k)
    (out / "tables.md").write_text("\n".join(text), encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("all", "C4")}, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
