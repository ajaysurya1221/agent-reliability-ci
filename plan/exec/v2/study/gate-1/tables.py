"""Gate-1: turn the two count files into the registered criteria and tables.

    python tables.py OUT_DIR    # reads counts.jsonl and runs.jsonl in OUT_DIR;
                                # writes summary.json and tables.md

Nothing else is read. Every criterion is decided with whole numbers; percentages appear
only in the printed tables.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

# The registered bars, each as (numerator, denominator).
ERROR_BOUND = (25, 1000)  # G1, G2: a wrong-statement share is at most 2.5%
G3_BAR = (1935, 2400)  # G3: BLOCK on at least 1,935 of 2,400 planted 5-point losses, 500 tasks
G4_SLACK = (3, 100)  # G4: at most 3 points under the shipped stakes, 50 tasks
READING_HIGH = (6, 100)  # part T: a pooled share over 6% is read as evidence against
READING_LOW = ERROR_BOUND  # part T: a pooled share at or under 2.5% is read as no sign

READING_OVER_HIGH = "evidence against the bound on these records"
READING_BETWEEN = "inside what chance gives in a study this small"
READING_AT_MOST_LOW = "no sign of a problem"

BLOCK, PASS, OPEN = 0, 1, 2
HEADLINE = "scaled_1"
BASELINE = "shipped"
STAKE_SETS = ("shipped", "wide", "scaled_1", "scaled_2", "scaled_3")
CLASSICAL = ("tost", "tost_bonf", "run_t")
GATE_NAMES = {
    "shipped": "ARCI, shipped stakes (1/4, 1/2)",
    "wide": "ARCI, wide stakes",
    "scaled_1": "ARCI, scaled stake (c = 1), the headline rule",
    "scaled_2": "ARCI, scaled stakes (c = 1/2, 1)",
    "scaled_3": "ARCI, scaled stakes (c = 1/2, 1, 2)",
    "tost": "Two-margin paired test, one look",
    "tost_bonf": "Two-margin paired test after every round, corrected for the looks",
    "run_t": "Two-margin t test on run scores, one look",
}
LOSSES = (2, 5, 10)
SIZES = (500, 50)  # part K task-set sizes
JUDGED_K = 5  # part K criteria are judged at five runs per side
SIDES = ("claims_more", "claims_less")
LOSS_LABELS = ("Its own rerun", "2-point loss", "5-point loss", "10-point loss")

Row = dict[str, Any]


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


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({100 * part / whole:.2f}%)" if whole else "none"


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.2f}%" if whole else "n/a"


def over(part: int, whole: int, bar: tuple[int, int]) -> bool:
    """Is part/whole strictly above the bar? Whole numbers only."""
    return part * bar[1] > bar[0] * whole


def within(part: int, whole: int) -> bool | None:
    """Is part/whole at most 2.5% (2.5% itself included)? None with no comparisons."""
    return not over(part, whole, ERROR_BOUND) if whole else None


def reaches(part: int, whole: int) -> bool | None:
    """G3: is part/whole at least 1,935/2,400 (the bar included)? None with no comparisons."""
    return part * G3_BAR[1] >= G3_BAR[0] * whole if whole else None


def no_harm(own: int, own_total: int, base: int, base_total: int) -> bool | None:
    """G4: own/own_total >= base/base_total - 3 points, 3 points under included."""
    if not own_total or not base_total:
        return None
    num, den = G4_SLACK
    return den * own * base_total >= den * base * own_total - num * own_total * base_total


def every(values: Iterable[bool | None]) -> bool | None:
    """False if one fails; otherwise None if one could not be judged; otherwise True."""
    found = list(values)
    return False if False in found else None if None in found else True


def wrong_shares(cells: dict[str, list[int]]) -> tuple[bool | None, list[str]]:
    """(are all at most 2.5%, the names of those over it)."""
    verdicts = {name: within(*cell) for name, cell in cells.items()}
    return every(verdicts.values()), sorted(n for n, v in verdicts.items() if v is False)


def criteria(counts: list[Row]) -> dict[str, Any]:
    """G1 to G4 for each stake set: part K, five runs per side, pooled."""
    rows = pick(counts, part="K", k=JUDGED_K)
    ten = pick(rows, n=50, loss=10)
    base = gate_sum(ten, BASELINE)
    out: dict[str, Any] = {}
    for stakes in STAKE_SETS:
        g1: dict[str, list[int]] = {}
        g2: dict[str, list[int]] = {}
        for n in SIZES:
            for loss in (0, *LOSSES):
                sums = interval_sum(pick(rows, n=n, loss=loss), stakes)
                for side, name in enumerate(SIDES):
                    if loss:
                        g2[f"n{n}|loss{loss}|{name}"] = [sums[side], sums[2]]
                    else:
                        g1[f"n{n}|{name}"] = [sums[side], sums[2]]
        g1_met, g1_over = wrong_shares(g1)
        g2_met, g2_over = wrong_shares(g2)
        power = gate_sum(pick(rows, n=500, loss=5), stakes)
        own = gate_sum(ten, stakes)
        out[stakes] = {
            "G1": g1,
            "G1_met": g1_met,
            "G1_over": g1_over,
            "G2": g2,
            "G2_met": g2_met,
            "G2_over": g2_over,
            "G3": [power[BLOCK], power[3]],
            "G3_met": reaches(power[BLOCK], power[3]),
            "G4": {"own": [own[BLOCK], own[3]], "shipped": [base[BLOCK], base[3]]},
            "G4_met": no_harm(own[BLOCK], own[3], base[BLOCK], base[3]),
        }
    return out


def by_setup(counts: list[Row], stakes: str = HEADLINE) -> dict[str, Any]:
    """G1's and G3's numbers for each part K setup, and how many setups are over 2.5%."""
    rows = pick(counts, part="K", k=JUDGED_K)
    setups = sorted({row["setup"] for row in rows})
    per: dict[str, dict[str, list[int]]] = {}
    for setup in setups:
        mine = pick(rows, setup=setup)
        cell: dict[str, list[int]] = {}
        for n in SIZES:
            sums = interval_sum(pick(mine, n=n, loss=0), stakes)
            for side, name in enumerate(SIDES):
                cell[f"n{n}|{name}"] = [sums[side], sums[2]]
        power = gate_sum(pick(mine, n=500, loss=5), stakes)
        cell["G3"] = [power[BLOCK], power[3]]
        per[setup] = cell
    names = [f"n{n}|{name}" for n in SIZES for name in SIDES]
    return {
        "stakes": stakes,
        "per_setup": per,
        "setups_over_limit": {
            name: sum(1 for s in setups if within(*per[s][name]) is False) for name in names
        },
        "setups_over_limit_any": sum(
            1 for s in setups if any(within(*per[s][name]) is False for name in names)
        ),
    }


def reading(larger: int, comparisons: int) -> str | None:
    """The registered reading of part T's pooled class A share. None with no comparisons."""
    if not comparisons:
        return None
    if over(larger, comparisons, READING_HIGH):
        return READING_OVER_HIGH
    if over(larger, comparisons, READING_LOW):
        return READING_BETWEEN
    return READING_AT_MOST_LOW


def part_t(counts: list[Row]) -> dict[str, Any]:
    """Wrong-statement counts on the tau-bench reruns, each setup at its largest budget."""
    rows = pick(counts, part="T")
    budgets: dict[str, int] = {}
    for row in rows:
        budgets[row["setup"]] = max(row["k"], budgets.get(row["setup"], 0))
    largest = [row for row in rows if row["k"] == budgets[row["setup"]]]

    def cells(chosen: list[Row]) -> dict[str, Any]:
        found: dict[str, Any] = {}
        for stakes in (HEADLINE, BASELINE):
            found[stakes] = {}
            for loss in (0, *LOSSES):
                more, less, total = interval_sum(pick(chosen, loss=loss), stakes)
                found[stakes]["class_A" if not loss else f"loss{loss}"] = {
                    "claims_more": more,
                    "claims_less": less,
                    "comparisons": total,
                }
        return found

    pooled = cells(largest)
    same = pooled[HEADLINE]["class_A"]
    larger = max(same["claims_more"], same["claims_less"])
    return {
        "largest_budget": dict(sorted(budgets.items())),
        "per_setup": {setup: cells(pick(largest, setup=setup)) for setup in sorted(budgets)},
        "pooled": pooled,
        "pooled_class_A_larger_share": [larger, same["comparisons"]],
        "reading": reading(larger, same["comparisons"]),
    }


def headline(summary: dict[str, Any]) -> dict[str, Any]:
    """The numbers of the registered headline sentence."""
    main = summary["criteria"][HEADLINE]
    same = summary["part_T"]["pooled"][HEADLINE]["class_A"]
    return {
        "X": main["G1"]["n500|claims_more"][0],
        "Y": main["G1"]["n500|claims_less"][0],
        "comparisons": main["G1"]["n500|claims_more"][1],
        "Z": main["G3"][0],
        "Z_comparisons": main["G3"][1],
        "X_prime": same["claims_more"],
        "Y_prime": same["claims_less"],
        "comparisons_prime": same["comparisons"],
    }


def skipped(counts: list[Row], part: str) -> list[list[Any]]:
    """[setup, task set, loss, budgets] for each planted combination that has no row."""
    rows = pick(counts, part=part)
    want = {
        (row["setup"], row["set"], loss, row["k"]) for row in pick(rows, loss=0) for loss in LOSSES
    }
    have = {(row["setup"], row["set"], row["loss"], row["k"]) for row in rows}
    missing: dict[tuple[str, str, int], list[int]] = {}
    for setup, name, loss, k in sorted(want - have):
        missing.setdefault((setup, name, loss), []).append(k)
    return [[*key, ks] for key, ks in sorted(missing.items())]


def stakes_used(counts: list[Row]) -> dict[tuple[int, int], dict[str, list[int]]]:
    """The stakes of each rule for every (tasks, budget). They may not differ between rows."""
    found: dict[tuple[int, int], dict[str, list[int]]] = {}
    for row in counts:
        key = (row["n"], row["k"])
        if found.setdefault(key, row["stakes"]) != row["stakes"]:
            raise ValueError(f"two rows with n={key[0]}, k={key[1]} disagree on the stakes")
    return dict(sorted(found.items()))


def summarize(counts: list[Row]) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "criteria": criteria(counts),
        "by_setup": by_setup(counts),
        "part_T": part_t(counts),
        "skipped_planted": skipped(counts, "K"),
        "skipped_planted_T": skipped(counts, "T"),
        "stakes": {f"n{n}|k{k}": stakes for (n, k), stakes in stakes_used(counts).items()},
    }
    summary["headline"] = headline(summary)
    return summary


# --- tables.md ----------------------------------------------------------------------------


def verdict(met: bool | None) -> str:
    return "not judged" if met is None else "met" if met else "NOT met"


def runs_per_side(k: int) -> str:
    return f"{k} run{'s' if k > 1 else ''} per side"


def criteria_table(summary: dict[str, Any]) -> list[str]:
    lines = [
        f"Part K, {runs_per_side(JUDGED_K)}, pooled. The registered criteria are those of "
        f"`{HEADLINE}`; the other rows are secondary.",
        "",
        "| Stakes | G1: largest of four shares | G1 | G2: largest of twelve shares | G2 "
        "| G3: blocks a 5-point loss, 500 tasks | G3 | G4: blocks a 10-point loss, 50 tasks "
        "| shipped blocks | G4 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for stakes in STAKE_SETS:
        cell = summary["criteria"][stakes]

        def worst(cells: dict[str, list[int]]) -> str:
            judged = [(c, t) for c, t in cells.values() if t]
            if not judged:
                return "none"
            top = judged[0]
            for c, t in judged[1:]:
                if c * top[1] > top[0] * t:
                    top = (c, t)
            return share(*top)

        g4 = cell["G4"]
        lines.append(
            f"| {stakes} | {worst(cell['G1'])} | {verdict(cell['G1_met'])} "
            f"| {worst(cell['G2'])} | {verdict(cell['G2_met'])} "
            f"| {share(*cell['G3'])} | {verdict(cell['G3_met'])} "
            f"| {share(*g4['own'])} | {share(*g4['shipped'])} | {verdict(cell['G4_met'])} |"
        )
    num, den = ERROR_BOUND
    lines += [
        "",
        f"Bars: G1 and G2 at most {100 * num / den:g}% each; G3 at least "
        f"{G3_BAR[0]:,} of {G3_BAR[1]:,}; G4 at least the shipped share minus "
        f"{100 * G4_SLACK[0] / G4_SLACK[1]:g} points.",
        "",
    ]
    return lines


def gate_table(counts: list[Row], part: str, n: int, k: int, gates: Iterable[str]) -> list[str]:
    rows = pick(counts, part=part, n=n, k=k)
    groups = [pick(rows, loss=loss) for loss in (0, *LOSSES)]
    sizes = [sum(row["splits"] for row in group) for group in groups]
    lines = [
        "Comparisons: "
        + ", ".join(
            f"{label} {size}"
            for label, size in zip(
                ("no loss", "2-point", "5-point", "10-point"), sizes, strict=True
            )
        )
        + ".",
        "",
        "| Gate | " + " | ".join(f"{label}: B / P / U" for label in LOSS_LABELS) + " |",
        "|---|---|---|---|---|",
    ]
    for gate in gates:
        cells = []
        for group in groups:
            b, p, u, total = gate_sum(group, gate)
            cells.append(" / ".join(percent(v, total) for v in (b, p, u)))
        lines.append(f"| {GATE_NAMES[gate]} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def interval_table(counts: list[Row]) -> list[str]:
    rows = pick(counts, part="K", k=JUDGED_K)
    lines = [
        "| Tasks | Planted loss | Stakes | Claims more than the truth "
        "| Claims less than the truth |",
        "|---|---|---|---|---|",
    ]
    for n in SIZES:
        for loss in (0, *LOSSES):
            chosen = pick(rows, n=n, loss=loss)
            for stakes in STAKE_SETS:
                more, less, total = interval_sum(chosen, stakes)
                lines.append(
                    f"| {n} | {loss or 'none'} | {stakes} | {share(more, total)} "
                    f"| {share(less, total)} |"
                )
    return [*lines, ""]


def setup_table(found: dict[str, Any]) -> list[str]:
    lines = [
        f"Stakes: `{found['stakes']}`. On an agent against itself, claims more means the "
        "interval says the new side is worse.",
        "",
        "| Setup | 500 tasks: claims more / claims less | 50 tasks: claims more / claims less "
        "| Blocks a 5-point loss (500 tasks) |",
        "|---|---|---|---|",
    ]
    for setup, cell in found["per_setup"].items():
        cells = [
            f"{cell[f'n{n}|claims_more'][0]} / {cell[f'n{n}|claims_less'][0]} "
            f"of {cell[f'n{n}|claims_more'][1]}"
            for n in SIZES
        ]
        lines.append(f"| {setup} | {cells[0]} | {cells[1]} | {share(*cell['G3'])} |")
    lines += [
        "",
        "Setups whose own share is above 2.5%: "
        + ", ".join(f"{name}: {count}" for name, count in found["setups_over_limit"].items())
        + f"; on any of the four: {found['setups_over_limit_any']}.",
        "",
    ]
    return lines


def tau_tables(counts: list[Row], runs: list[Row], found: dict[str, Any]) -> list[str]:
    rows = pick(counts, part="T")
    totals = {row["setup"]: row for row in runs}
    lines = [
        "Pooled over the setups, each at its largest budget:",
        "",
        "| Stakes | Planted loss | Claims more than the truth | Claims less than the truth |",
        "|---|---|---|---|",
    ]
    for stakes, cells in found["pooled"].items():
        for name, cell in cells.items():
            label = "none" if name == "class_A" else name.removeprefix("loss")
            lines.append(
                f"| {stakes} | {label} | {share(cell['claims_more'], cell['comparisons'])} "
                f"| {share(cell['claims_less'], cell['comparisons'])} |"
            )
    larger, total = found["pooled_class_A_larger_share"]
    lines += [
        "",
        f"Larger pooled share of `{HEADLINE}` on an agent against itself: "
        f"{share(larger, total)}. Registered reading: {found['reading'] or 'none'}.",
        "",
    ]
    for setup in sorted({row["setup"] for row in rows}):
        mine = pick(rows, setup=setup)
        for k in sorted({row["k"] for row in mine}):
            n = mine[0]["n"]
            lines += [f"### {setup}: {n} tasks, {runs_per_side(k)}", ""]
            if setup in totals:
                passes = totals[setup]["run_totals"]
                lines += [f"Passes of each run: {', '.join(str(p) for p in passes)}.", ""]
            lines += gate_table(counts, "T", n, k, STAKE_SETS)[:-1]
            lines += [
                "",
                "| Stakes | "
                + " | ".join(f"{label}: claims more / claims less" for label in LOSS_LABELS)
                + " |",
                "|---|---|---|---|---|",
            ]
            for stakes in STAKE_SETS:
                cells = []
                for loss in (0, *LOSSES):
                    more, less, total = interval_sum(pick(mine, k=k, loss=loss), stakes)
                    cells.append(f"{more} / {less} of {total}" if total else "none")
                lines.append(f"| {stakes} | " + " | ".join(cells) + " |")
            lines.append("")
    return lines


def stake_table(counts: list[Row]) -> list[str]:
    lines = [
        "Each stake is a/64; the table gives a.",
        "",
        "| Tasks | Runs per side | " + " | ".join(STAKE_SETS) + " |",
        "|---|---|" + "---|" * len(STAKE_SETS),
    ]
    for (n, k), stakes in stakes_used(counts).items():
        cells = [", ".join(str(a) for a in stakes[name]) for name in STAKE_SETS]
        lines.append(f"| {n} | {k} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def tables(counts: list[Row], runs: list[Row], summary: dict[str, Any]) -> str:
    text = ["# Gate-1 tables", "", "## Criteria", ""]
    text += criteria_table(summary)
    text += ["## Part K: gates", "", "B = BLOCK, P = PASS, U = undecided.", ""]
    for n in SIZES:
        for k in sorted({row["k"] for row in pick(counts, part="K", n=n)}):
            text += [f"### {n} tasks, {runs_per_side(k)}", ""]
            text += gate_table(counts, "K", n, k, (*STAKE_SETS, *CLASSICAL))
    text += [f"## Part K: wrong interval statements, {runs_per_side(JUDGED_K)}", ""]
    text += interval_table(counts)
    text += [f"## Part K: per setup, {runs_per_side(JUDGED_K)}", ""]
    text += setup_table(summary["by_setup"])
    text += ["## Part T: tau-bench reruns", ""]
    text += tau_tables(counts, runs, summary["part_T"])
    text += ["## The stakes each rule used", ""]
    text += stake_table(counts)
    return "\n".join(text)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    counts, runs = read(out / "counts.jsonl"), read(out / "runs.jsonl")
    summary = summarize(counts)
    (out / "summary.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "tables.md").write_text(tables(counts, runs, summary), encoding="utf-8")
    shown = {
        "criteria": summary["criteria"][HEADLINE],
        "headline": summary["headline"],
        "reading": summary["part_T"]["reading"],
        "setups_over_limit": summary["by_setup"]["setups_over_limit"],
    }
    print(json.dumps(shown, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
