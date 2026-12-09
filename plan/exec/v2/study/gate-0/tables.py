"""Gate-0: turn the four count files into the registered criteria and tables.

    python tables.py OUT_DIR    # reads counts.jsonl, runs.jsonl, shuffles.jsonl and
                                # reports.jsonl in OUT_DIR; writes summary.json and tables.md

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
LOSSES = (2, 5, 10)
GATE_NAMES = {
    "drop_any": "Score dropped at all",
    "drop_2pt": "Score dropped 2 points or more",
    "drop_5pt": "Score dropped 5 points or more",
    "wilson": "Wilson 95% intervals do not overlap",
    "fisher": "Fisher exact test, one look",
    "sign": "Exact paired sign test, one look",
    "sign_peek": "Paired sign test after every round",
    "tost": "Two-margin paired test, one look",
    "tost_peek": "Two-margin paired test after every round, uncorrected",
    "tost_bonf": "Two-margin paired test after every round, corrected for the looks",
    "run_t": "Two-margin t test on run scores, one look",
    "arci_shipped": "ARCI as shipped (margin 10)",
    "arci_2_10": "ARCI two-margin (2 and 10)",
    "arci_2_5": "ARCI two-margin (2 and 5), the headline rule",
    "arci_2_5_wide": "ARCI two-margin (2 and 5), wide stakes",
}
# The two directories whose report file names carry the other scaffold's name.
DISPUTED = (
    "nano-agent-agentica-org_DeepSWE-Preview",
    "r2e-gym-agentica-org__DeepSWE-preview__temp0",
)
READINGS = {
    (True, False): "C1 held and the drift test found nothing.",
    (True, True): "Run totals vary more than independent tasks give, but the share of wrong "
    "interval statements stayed at or under 2.5% on this data.",
    (False, True): "C1 failed, and run totals vary more than independent tasks give. If no "
    "shuffled version reaches the real count, dependence between tasks within a run is the "
    "cause, and ARCI's claims need round clustering or a wider tolerance on data like this.",
    (False, False): "C1 failed and the drift test does not explain why. Reported as an "
    "unexplained failure.",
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
    """Median interval width in points, over every comparison in the rows.

    With an even number of comparisons it is the mean of the two middle widths.
    """
    widths: dict[int, int] = {}
    for row in rows:
        for width, count in row["interval"][stakes]["width"]:
            widths[width] = widths.get(width, 0) + count
    total = sum(widths.values())
    if not total:
        return None
    middle: list[int] = []
    seen = 0
    for width in sorted(widths):
        seen += widths[width]
        while len(middle) < 2 and seen > (total - 1 + len(middle)) // 2:
            middle.append(width)
    return (middle[0] + middle[1]) / 4  # grid steps are half points


def mean_drop(rows: Iterable[Row]) -> float | None:
    """Mean of (old score minus new score), in points, over every comparison in the rows."""
    drop = trials = 0
    for row in rows:
        drop += row["drop_sum"]
        trials += row["splits"] * row["n"] * row["k"]
    return 100 * drop / trials if trials else None


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({100 * part / whole:.2f}%)" if whole else "none"


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.2f}%" if whole else "n/a"


def within(part: int, whole: int) -> bool | None:
    """Is part/whole at most 2.5%? None when there is nothing to judge."""
    return Fraction(part, whole) <= LIMIT if whole else None


def every(values: Iterable[bool | None]) -> bool | None:
    """False if one fails; otherwise None if one could not be judged; otherwise True."""
    found = list(values)
    return False if False in found else None if None in found else True


def criteria(counts: list[Row], keep: Callable[[Row], bool] = lambda row: True) -> dict[str, Any]:
    """C1 to C3 for each stake set, on the rows that `keep` selects, at five runs per side."""
    rows = [row for row in counts if keep(row)]
    same = pick(rows, **{"class": "A"}, version="real", k=5)
    planted = pick(rows, **{"class": "B"}, k=5)
    out: dict[str, Any] = {}
    for stakes, gate in (("shipped", "arci_2_5"), ("wide", "arci_2_5_wide")):
        c1: dict[str, Any] = {}
        c2: dict[str, Any] = {}
        verdicts: dict[str, Any] = {}
        for n in (500, 50):
            more, less, total = interval_sum(pick(same, n=n), stakes)
            c1[f"n{n}"] = {"says_loss": more, "says_gain": less, "comparisons": total}
            for loss in LOSSES:
                more, less, total = interval_sum(pick(planted, n=n, loss=loss), stakes)
                c2[f"n{n}|loss{loss}"] = {
                    "says_more": more,
                    "says_less": less,
                    "comparisons": total,
                }
            a = gate_sum(pick(same, n=n), gate)
            two = gate_sum(pick(planted, n=n, loss=2), gate)
            five = gate_sum(pick(planted, n=n, loss=5), gate)
            verdicts[f"n{n}"] = {
                "same": list(a),
                "loss2": list(two),
                "loss5": list(five),
                "loss10": list(gate_sum(pick(planted, n=n, loss=10), gate)),
            }
        power = verdicts["n500"]["loss5"]
        out[stakes] = {
            "C1": c1,
            "C1_over": sorted(
                f"{size}|{side}"
                for size, cell in c1.items()
                for side in ("says_loss", "says_gain")
                if within(cell[side], cell["comparisons"]) is False
            ),
            "C1_met": every(
                within(cell[side], cell["comparisons"])
                for cell in c1.values()
                for side in ("says_loss", "says_gain")
            ),
            "C2": c2,
            "C2_met": every(
                within(cell[side], cell["comparisons"])
                for cell in c2.values()
                for side in ("says_more", "says_less")
            ),
            "C3": [power[BLOCK], power[3]],
            "C3_met": Fraction(power[BLOCK], power[3]) >= Fraction(7, 10) if power[3] else None,
            "verdicts_B_P_U_total": verdicts,
        }
    return out


def c1_by_setup(counts: list[Row]) -> dict[str, Any]:
    """How much C1's four numbers rest on single setups (shipped stakes, real data)."""
    same = pick(counts, **{"class": "A"}, version="real", k=5)
    setups = sorted({row["old"] for row in same})
    out: dict[str, Any] = {}
    for n in (500, 50):
        rows = pick(same, n=n)
        per = {setup: interval_sum(pick(rows, old=setup), "shipped") for setup in setups}
        whole = interval_sum(rows, "shipped")
        for side, name in ((0, "says_loss"), (1, "says_gain")):
            without = [
                Fraction(whole[side] - per[s][side], whole[2] - per[s][2])
                for s in setups
                if whole[2] > per[s][2]
            ]
            out[f"n{n}|{name}"] = {
                "pooled": [whole[side], whole[2]],
                "per_setup": {s: [per[s][side], per[s][2]] for s in setups},
                "setups_over_limit": sum(
                    1 for s in setups if within(per[s][side], per[s][2]) is False
                ),
                "leave_one_setup_out_percent": [
                    round(100 * float(min(without)), 3),
                    round(100 * float(max(without)), 3),
                ]
                if without
                else None,
            }
    return out


def reading(shipped: dict[str, Any], pooled: dict[str, Any] | None) -> str | None:
    """The fixed reading of C1 with C4. A C1 failure through 50-task numbers only is
    read as not explained by the drift test, whatever its p-value."""
    c1_met = shipped["C1_met"]
    if c1_met is None or not pooled:
        return None
    if c1_met is False and not any(name.startswith("n500") for name in shipped["C1_over"]):
        return READINGS[(False, False)]
    return READINGS[(c1_met, pooled["run_effect"])]


def run_effect(runs: list[Row], shuffles: list[Row]) -> dict[str, Any]:
    """C4: is the spread of run totals larger than independent tasks would give?

    The ratio compares the sample variance of the ten run totals with the sum of the
    per-task sample variances. The p-value is exact: it is the rank of the real statistic
    among those of the shuffled versions, which keep every task's pass count. A setup
    whose tasks never vary has no ratio and is left out.
    """
    spreads = {row["setup"]: row for row in shuffles}
    versions = len(next(iter(spreads.values()))["shuffled_spread"])
    scale = RUNS * (RUNS - 1)
    per_setup: dict[str, Any] = {}
    left_out: list[str] = []
    pooled_real = Fraction(0)
    pooled_shuffled = [Fraction(0)] * versions
    for row in sorted(pick(runs, set="all"), key=lambda r: r["setup"]):
        expected = Fraction(
            sum(s * (RUNS - s) * count for s, count in enumerate(row["task_passes"])), scale
        )
        if expected == 0:
            left_out.append(row["setup"])
            continue
        mine = spreads[row["setup"]]
        ratio = Fraction(mine["spread"], scale) / expected
        as_large = sum(1 for value in mine["shuffled_spread"] if value >= mine["spread"])
        per_setup[row["setup"]] = {
            "pass_rate": sum(row["run_totals"]) / (RUNS * row["n"]),
            "run_totals": row["run_totals"],
            "ratio": float(ratio),
            "p_value": (1 + as_large) / (1 + versions),
        }
        pooled_real += ratio
        pooled_shuffled = [
            total + Fraction(value, scale) / expected
            for total, value in zip(pooled_shuffled, mine["shuffled_spread"], strict=True)
        ]
    if not per_setup:
        return {"per_setup": {}, "left_out": left_out, "pooled": None}
    as_large = sum(1 for value in pooled_shuffled if value >= pooled_real)
    p_value = Fraction(1 + as_large, 1 + versions)
    return {
        "per_setup": per_setup,
        "left_out": left_out,
        "pooled": {
            "mean_ratio": float(pooled_real / len(per_setup)),
            "p_value": float(p_value),
            "run_effect": p_value <= Fraction(1, 20),
            "shuffled_versions": versions,
        },
    }


def version_number(version: str) -> int:
    return -1 if version == "real" else int(version.removeprefix("shuffle-"))


def same_by_version(counts: list[Row]) -> dict[str, Any]:
    """C1's two counts for the real data and for each replayed shuffled version."""
    out: dict[str, Any] = {}
    same = pick(counts, **{"class": "A"}, k=5)
    for stakes in ("shipped", "wide"):
        for n in (500, 50):
            rows = pick(same, n=n)
            versions = sorted({row["version"] for row in rows}, key=version_number)
            per_version = {
                version: list(interval_sum(pick(rows, version=version), stakes))
                for version in versions
            }
            real = per_version.get("real")
            shuffled = [per_version[v] for v in versions if v != "real"]
            out[f"{stakes}|n{n}"] = {
                "real": real,
                "shuffled": shuffled,
                "shuffled_total": [sum(v[i] for v in shuffled) for i in range(3)],
                "shuffled_at_least_real": sum(1 for v in shuffled if sum(v[:2]) >= sum(real[:2]))
                if real
                else None,
            }
    return out


def report_lists(reports: list[Row]) -> dict[str, Any]:
    """What the report files call the tasks that did not pass (all counted as fails)."""
    totals: dict[str, int] = {}
    for row in reports:
        for key, value in row["ids"].items():
            totals[key] = totals.get(key, 0) + value
    return {"runs": len(reports), "ids_summed_over_runs": dict(sorted(totals.items()))}


def gate_table(counts: list[Row], n: int, k: int) -> list[str]:
    same = pick(counts, **{"class": "A"}, version="real", n=n, k=k)
    planted = {loss: pick(counts, **{"class": "B"}, n=n, k=k, loss=loss) for loss in LOSSES}
    sizes = [sum(row["splits"] for row in rows) for rows in (same, *planted.values())]
    drops = [mean_drop(rows) for rows in (same, *planted.values())]
    lines = [
        f"### {n} tasks, {k} run{'s' if k > 1 else ''} per side",
        "",
        "Comparisons: "
        + ", ".join(
            f"{label} {size}"
            for label, size in zip(
                ("no loss", "2-point", "5-point", "10-point"), sizes, strict=True
            )
        )
        + ". Mean score drop, in points: "
        + ", ".join("n/a" if d is None else f"{d:.2f}" for d in drops)
        + ".",
        "",
        "B = BLOCK, P = PASS or ships, U = undecided.",
        "",
        "| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U "
        "| 10-point loss: B / P / U |",
        "|---|---|---|---|---|",
    ]
    for gate, name in GATE_NAMES.items():
        cells = []
        for rows in (same, *planted.values()):
            b, p, u, total = gate_sum(rows, gate)
            cells.append(" / ".join(percent(v, total) for v in (b, p, u)))
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "The same counts when an undecided gate is forced to choose:",
        "",
        "| Gate | Holds its own rerun, if undecided means hold | Holds a 2-point loss, same "
        "| Ships a 5-point loss, if undecided means ship | Ships a 10-point loss, same |",
        "|---|---|---|---|---|",
    ]
    for gate, name in GATE_NAMES.items():
        a, two = gate_sum(same, gate), gate_sum(planted[2], gate)
        five, ten = gate_sum(planted[5], gate), gate_sum(planted[10], gate)
        lines.append(
            f"| {name} | {percent(a[BLOCK] + a[OPEN], a[3])} "
            f"| {percent(two[BLOCK] + two[OPEN], two[3])} "
            f"| {percent(five[PASS] + five[OPEN], five[3])} "
            f"| {percent(ten[PASS] + ten[OPEN], ten[3])} |"
        )
    return [*lines, ""]


def interval_table(counts: list[Row]) -> list[str]:
    lines = [
        "| Tasks | Runs per side | Data | Stakes | Says loss | Says gain | Median width (points) |",
        "|---|---|---|---|---|---|---|",
    ]
    same = pick(counts, **{"class": "A"})
    for n in (500, 50):
        for k in sorted({row["k"] for row in same}):
            for version in ("real", "shuffled within tasks"):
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


def planted_interval_table(counts: list[Row]) -> list[str]:
    lines = [
        "| Tasks | Planted loss | Stakes | Says more than the planted loss "
        "| Says less than the planted loss | Median width (points) |",
        "|---|---|---|---|---|---|",
    ]
    planted = pick(counts, **{"class": "B"}, k=5)
    for n in (500, 50):
        for loss in LOSSES:
            rows = pick(planted, n=n, loss=loss)
            for stakes in ("shipped", "wide"):
                more, less, total = interval_sum(rows, stakes)
                lines.append(
                    f"| {n} | {loss} | {stakes} | {share(more, total)} | {share(less, total)} "
                    f"| {median_width(rows, stakes)} |"
                )
    return [*lines, ""]


def setup_table(counts: list[Row], effect: dict[str, Any]) -> list[str]:
    same = pick(counts, **{"class": "A"}, version="real", k=5)
    five = pick(counts, **{"class": "B"}, k=5, loss=5, n=500)
    lines = [
        "| Setup | Pass rate | Variance ratio | Drift p-value | 500 tasks: says loss / says gain "
        "| 50 tasks: says loss / says gain | Headline rule blocks a 5-point loss (500 tasks) |",
        "|---|---|---|---|---|---|---|",
    ]
    for setup in sorted({row["old"] for row in same}):
        cells = []
        for n in (500, 50):
            more, less, total = interval_sum(pick(same, old=setup, n=n), "shipped")
            cells.append(f"{more} / {less} of {total}")
        drift = effect["per_setup"].get(setup)
        power = gate_sum(pick(five, old=setup), "arci_2_5")
        lines.append(
            f"| {setup} | "
            + (
                f"{100 * drift['pass_rate']:.1f}% | {drift['ratio']:.2f} | {drift['p_value']:.3f}"
                if drift
                else "n/a | n/a | n/a"
            )
            + f" | {cells[0]} | {cells[1]} | {share(power[BLOCK], power[3])} |"
        )
    return [*lines, ""]


def change_table(counts: list[Row], runs: list[Row], k: int) -> list[str]:
    """Class C at 500 tasks: reference loss from all ten runs, then some gates' verdicts."""
    totals = {row["setup"]: row["run_totals"] for row in pick(runs, set="all")}
    lines = [
        f"### Real one-factor changes, 500 tasks, {k} run{'s' if k > 1 else ''} per side",
        "",
        "B / P / U are counts of comparisons. * marks a pair whose label is disputed.",
        "",
        "| Old → new | Loss over all ten runs (points) | ± 2 s.e. | Headline rule: B / P / U "
        "| Interval, median width | ARCI as shipped: B / P / U "
        "| Two-margin paired test, one look: B / P / U | Score dropped at all: B |",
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
        mark = " *" if row["old"] in DISPUTED or row["new"] in DISPUTED else ""
        lines.append(
            f"| {row['old']} → {row['new']}{mark} | {loss:+.2f} | {2 * se:.2f} | {cells[0]} "
            f"| {median_width([row], 'shipped')} | {cells[1]} | {cells[2]} "
            f"| {row['gates']['drop_any'][BLOCK]} of {row['splits']} |"
        )
    return [*lines, ""]


def headline(summary: dict[str, Any]) -> dict[str, Any]:
    """The numbers of the registered headline sentence."""
    main = summary["all"]["shipped"]
    c1, verdicts = main["C1"], main["verdicts_B_P_U_total"]
    return {
        "n500_says_loss": [c1["n500"]["says_loss"], c1["n500"]["comparisons"]],
        "n500_says_gain": [c1["n500"]["says_gain"], c1["n500"]["comparisons"]],
        "n50_says_loss": [c1["n50"]["says_loss"], c1["n50"]["comparisons"]],
        "n50_says_gain": [c1["n50"]["says_gain"], c1["n50"]["comparisons"]],
        "n500_blocks_5pt": [verdicts["n500"]["loss5"][BLOCK], verdicts["n500"]["loss5"][3]],
        "n50_undecided_same": [verdicts["n50"]["same"][OPEN], verdicts["n50"]["same"][3]],
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    counts, runs = read(out / "counts.jsonl"), read(out / "runs.jsonl")
    shuffles, reports = read(out / "shuffles.jsonl"), read(out / "reports.jsonl")
    effect = run_effect(runs, shuffles)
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
        "C1_by_setup": c1_by_setup(counts),
        "same_by_version": same_by_version(counts),
        "C4": effect,
        "reports": report_lists(reports),
        "skipped_planted": sorted(
            {
                (row["old"], row["set"], loss)
                for row in pick(counts, **{"class": "A"}, version="real")
                for loss in LOSSES
            }
            - {(row["old"], row["set"], row["loss"]) for row in pick(counts, **{"class": "B"})}
        ),
    }
    summary["headline"] = headline(summary)
    summary["reading"] = reading(summary["all"]["shipped"], effect["pooled"])
    (out / "summary.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    text = ["# Gate-0 tables", "", "## Interval on same-agent comparisons", ""]
    text += interval_table(counts)
    text += ["## Interval on planted losses, five runs per side", ""]
    text += planted_interval_table(counts)
    text += ["## Per setup, five runs per side", ""]
    text += setup_table(counts, effect)
    text += ["## Gates", ""]
    for n in (500, 50):
        for k in sorted({row["k"] for row in counts}):
            text += gate_table(counts, n, k)
    text += ["## Real changes", ""]
    for k in sorted({row["k"] for row in counts}):
        text += change_table(counts, runs, k)
    (out / "tables.md").write_text("\n".join(text), encoding="utf-8")
    shown = {
        "criteria": {
            key: summary["all"]["shipped"][key]
            for key in ("C1", "C1_met", "C2", "C2_met", "C3", "C3_met")
        },
        "C4": effect["pooled"],
        "headline": summary["headline"],
        "reading": summary["reading"],
    }
    print(json.dumps(shown, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
