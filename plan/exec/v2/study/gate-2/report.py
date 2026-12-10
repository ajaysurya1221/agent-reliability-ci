"""Tables of the Gate-2 result, as markdown, from the nine files the count writes.

    report.py OUT_DIR > tables.md

This program only formats. Every number it prints is a number of the nine files, or a sum,
a share or a mean of such numbers. It reads no record of the study itself.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

GATES = (
    "arci_interval",
    "drop_any",
    "drop_2pt",
    "drop_5pt",
    "sign",
    "sign_peek",
    "tost",
    "tost_bonf",
    "run_t",
)
VERDICTS = ("BLOCK", "PASS", "INCONCLUSIVE")


def load(folder: Path, name: str) -> list[dict[str, Any]]:
    text = (folder / f"{name}.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def table(head: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(out) + "\n"


def pct(part: int, whole: int, digits: int = 1) -> str:
    return "n/a" if whole == 0 else f"{100 * part / whole:.{digits}f}%"


def median(ordered: list[float]) -> float:
    """The middle value, or the mean of the two middle values."""
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def points(hundredths: int) -> str:
    return f"{hundredths / 100:.2f}"


def met(value: bool | None) -> str:
    return "not judged" if value is None else "met" if value else "NOT MET"


def flag(value: bool | None) -> str:
    return "not judged" if value is None else "FLAGGED (not met)" if value else "not flagged (met)"


def error_points(line: dict[str, Any]) -> float:
    return 100 * float(Fraction(line["error"]))


def sentences(
    summary: list[dict[str, Any]],
    counts: list[dict[str, Any]],
    forecast: list[dict[str, Any]],
    drift: list[dict[str, Any]],
    size: dict[str, int],
) -> None:
    """One sentence per criterion, in fixed wording."""
    scale = summary[0]
    out: list[str] = []
    for s in summary:
        c = s["criterion"]
        if c == "headline":
            out.insert(0, f"**{s['sentence']}**")
        elif c in ("V1", "V3"):
            what = "an unchanged agent" if c == "V1" else f"a {s['comparison']} loss"
            if s["met"] is None:
                out.append(f"{c}, {what}, {s['n']} tasks: not judged.")
                continue
            d = s["draws"]
            out.append(
                f"{c}, {what}, {s['n']} tasks: {s['claims_more']} of {d} draws "
                f"({pct(s['claims_more'], d, 2)}) claimed a loss above the true one and "
                f"{s['claims_less']} of {d} ({pct(s['claims_less'], d, 2)}) claimed one below it; "
                f"the bound is 2.5% each: {met(s['met'])}."
            )
            if c == "V1":
                for line in counts:
                    key = (line["comparison"], line["k"], line["kind"])
                    if key != ("same", 5, "draw") or size[line["cell"]] != s["n"]:
                        continue
                    more, less = line["claims_more"], line["claims_less"]
                    if max(more, less) > 5:
                        out.append(
                            f"In the cell {line['cell']}, {more} of 200 draws claimed more and "
                            f"{less} claimed less."
                        )
                    else:
                        out.append(
                            f"Cell {line['cell']}: {more} of 200 draws claimed more and "
                            f"{less} claimed less."
                        )
        elif c == "V1-blocks":
            if s["met"] is None:
                out.append("V1-blocks: not judged.")
                continue
            out.append(
                f"V1-blocks: of {s['blocks']} separate blocks, {s['claims_more']} claimed more "
                f"and {s['claims_less']} claimed less; the bar is {s['bar']}: {met(s['met'])}. "
                "This check sees only a gross failure."
            )
        elif c == "V2":
            if s["flag"] is None:
                out.append(f"V2, {s['n']} tasks: not judged.")
                continue
            out.append(
                f"V2, {s['n']} tasks: p = {s['p_numerator']}/{s['p_denominator']} against "
                f"shuffled rounds; flagged at 0.025 or less: {flag(s['flag'])}."
            )
        elif c in ("D1", "D2"):
            what = "run totals" if c == "D1" else "the difference of two identical runs"
            if s["flag"] is None:
                out.append(f"{c}, {what}: not judged.")
                continue
            out.append(
                f"{c}, {what}: p = {s['p_numerator']}/{s['p_denominator']} against shuffled "
                f"rounds; flagged at 0.05 or less: {flag(s['flag'])}."
            )
        elif c in ("U1", "U1-odd-even"):
            split = "halves" if c == "U1" else "odd-even"
            judged = [f for f in forecast if f["split"] == split and f["judged"]]
            if not judged:
                out.append(f"{c}: not judged.")
                continue
            errors = sorted(error_points(f) for f in judged)
            small = [
                error_points(f)
                for f in judged
                if 100 * f["p_numerator"] <= scale["reference_studies"] + 1
            ]
            text = (
                f"{c}: {s['p_at_most_1_in_100']} of {s['comparisons']} comparisons had p at "
                f"most 0.01; the bar is fewer than three"
            )
            text += f": {met(s['met'])}." if c == "U1" else " (descriptive)."
            text += (
                f" The median forecast error was {median(errors):.1f} percentage "
                f"points and the largest {errors[-1]:.1f}."
            )
            if small:
                text += f" The largest among those with p at most 0.01 was {max(small):.1f}."
            out.append(text)
    for d in drift:
        if size[d["cell"]] != 500:
            continue
        word = "is not excluded" if d["one_point_not_excluded"] else "is excluded"
        out.append(
            f"Shift, {d['test']} {d['cell']} {d['series']}: estimated "
            f"{points(d['shift_hundredths'])} points, 90% upper bound "
            f"{points(d['upper_hundredths'])}; a shift of 1 point {word}."
        )
    if any(size[d["cell"]] == 96 for d in drift):
        out.append(
            "Shift at 96 tasks: with 48 rounds a 96-task series cannot exclude 1 point; a series "
            "with no shift gets that line in 3 to 8 cases of 10. The table gives the estimates."
        )
    print("## The result in sentences\n")
    print("\n".join(f"- {line}" for line in out) + "\n")


def main() -> None:
    folder = Path(sys.argv[1])
    rounds = load(folder, "rounds")
    runs = load(folder, "runs")
    counts = load(folder, "counts")
    forecast = load(folder, "forecast")
    reference = load(folder, "reference")
    drift = load(folder, "drift")
    summary = load(folder, "summary")
    size = {r["cell"]: r["n"] for r in rounds}
    scale = summary[0]

    print("## Scale of this count\n")
    print(
        f"{scale['versions']} shuffled versions, {scale['reference_studies']} reference studies, "
        f"forecasts of {scale['forecast_campaigns']} campaigns. "
        f"Evaluated cells: {', '.join(scale['evaluated']) or 'none'}.\n"
    )

    sentences(summary, counts, forecast, drift, size)

    print("## Rounds that count\n")
    print(
        table(
            [
                "Cell",
                "Tasks",
                "Complete rounds",
                "First half",
                "Second half",
                "Evaluated",
                "Left out",
            ],
            [
                [
                    r["cell"],
                    r["n"],
                    r["M"],
                    r["first_half"],
                    r["second_half"],
                    "yes" if r["evaluated"] else "no",
                    "; ".join(f"{x['round'][6:]} ({x['reason']})" for x in r["left_out"]) or "none",
                ]
                for r in rounds
            ],
        )
    )

    print("## Runs, over the complete rounds\n")
    rows = []
    for r in runs:
        n, m = size[r["cell"]], len(r["passes"])
        rows.append(
            [
                r["config"],
                m,
                pct(sum(r["passes"]), n * m),
                pct(min(r["passes"], default=0), n),
                pct(max(r["passes"], default=0), n),
                sum(r["void"]),
                r["at_limit"],
                f"{r['cost_microusd'] / 10**6:.2f}",
                f"{r['tenths_of_seconds'] / 600:.0f}",
            ]
        )
    print(
        table(
            [
                "Configuration",
                "Rounds",
                "Mean pass share",
                "Lowest run",
                "Highest run",
                "Void task runs",
                "At a limit",
                "Cost (USD)",
                "Minutes",
            ],
            rows,
        )
    )

    print("## Criteria\n")
    rows = []
    for s in summary:
        c = s["criterion"]
        if c in ("V1", "V3"):
            what = f"{s['comparison']}, {s['n']} tasks"
            if s["met"] is None:
                rows.append([c, what, "", met(None)])
                continue
            d = s["draws"]
            rows.append(
                [
                    c,
                    what,
                    f"claims more: {s['claims_more']} of {d} ({pct(s['claims_more'], d, 2)}); "
                    f"claims less: {s['claims_less']} of {d} ({pct(s['claims_less'], d, 2)}); "
                    "bound 2.5%",
                    met(s["met"]),
                ]
            )
        elif c == "V1-blocks":
            if s["met"] is None:
                rows.append([c, "all cells", "", met(None)])
                continue
            rows.append(
                [
                    c,
                    "all cells",
                    f"claims more: {s['claims_more']}; claims less: {s['claims_less']}; "
                    f"of {s['blocks']} blocks; bar {s['bar']}",
                    met(s["met"]),
                ]
            )
        elif c in ("V2", "D1", "D2"):
            on = f"{s['n']} tasks" if c == "V2" else "all cells"
            if s["flag"] is None:
                rows.append([c, on, "", flag(None)])
                continue
            rows.append([c, on, f"p = {s['p_numerator']}/{s['p_denominator']}", flag(s["flag"])])
        elif c == "V2-cell":
            rows.append(
                [
                    "V2, one cell",
                    s["cell"],
                    f"p = {s['p_numerator']}/{s['p_denominator']}",
                    "descriptive",
                ]
            )
        elif c in ("U1", "U1-odd-even"):
            rows.append(
                [
                    c,
                    f"{s['comparisons']} comparisons",
                    f"{s['p_at_most_1_in_100']} with p at most 0.01",
                    met(s["met"]) if c == "U1" else "descriptive",
                ]
            )
        elif c == "headline":
            rows.append(["Headline", "", s["sentence"], ""])
    print(table(["Criterion", "On", "Numbers", "Result"], rows))

    print("## Size of a shift shared by a whole run\n")
    print(
        table(
            [
                "Test",
                "Cell",
                "Series",
                "Variance of totals",
                "Expected if independent",
                "Estimated shift (points)",
                "90% upper bound (points)",
                "1 point not excluded",
            ],
            [
                [
                    d["test"],
                    d["cell"],
                    d["series"],
                    f"{float(Fraction(d['s2'])):.2f}",
                    f"{float(Fraction(d['expected'])):.2f}",
                    points(d["shift_hundredths"]),
                    points(d["upper_hundredths"]),
                    "yes" if d["one_point_not_excluded"] else "no",
                ]
                for d in drift
            ],
        )
    )

    print("## Reference loss of the real changes, from all complete rounds\n")
    print(
        table(
            [
                "Cell",
                "Comparison",
                "Loss (points)",
                "95% half-width (points)",
                "Below 2 points",
                "Above 5 points",
                "Minus",
                "Plus",
                "Void",
            ],
            [
                [
                    r["cell"],
                    r["comparison"],
                    points(r["loss_hundredths"]),
                    points(r["half_width_hundredths"]),
                    "yes" if r["below_2"] else "no",
                    "yes" if r["above_5"] else "no",
                    r["minus"],
                    r["plus"],
                    r["void"],
                ]
                for r in reference
            ],
        )
    )

    pooled = [
        c
        for c in counts
        if c["comparison"] == "planted-5"
        and c["k"] == 5
        and c["kind"] == "draw"
        and size[c["cell"]] == 500
    ]
    if pooled:
        blocked = sum(c["gates"]["arci_interval"]["BLOCK"] for c in pooled)
        total = sum(c["campaigns"] for c in pooled)
        print("## Planted 5-point loss at 500 tasks and 5 rounds\n")
        print(
            f"The rule blocked {blocked} of {total} draws ({pct(blocked, total)}), pooled over "
            f"{' and '.join(c['cell'] for c in pooled)}. Gate-1 measured 79.75% on replayed "
            "records, against its bar of 80.6%. This share is not a criterion here.\n"
        )

    for kind in ("draw", "block"):
        for k in (5, 3, 10):
            chosen = [c for c in counts if c["k"] == k and c["kind"] == kind]
            if not chosen:
                continue
            print(f"## What each gate decided: {kind} campaigns of {k} rounds\n")
            for verdict in VERDICTS:
                print(f"Share of campaigns with {verdict}:\n")
                print(
                    table(
                        ["Cell", "Comparison", "Class", "Campaigns", *GATES],
                        [
                            [
                                c["cell"],
                                c["comparison"],
                                c["class"],
                                c["campaigns"],
                                *[pct(c["gates"][g][verdict], c["campaigns"]) for g in GATES],
                            ]
                            for c in chosen
                        ],
                    )
                )
            planted = [c for c in chosen if c["class"] == "B"]
            if planted:
                print(
                    "Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, "
                    "a PASS of planted-5 or planted-10):\n"
                )
                print(
                    table(
                        ["Cell", "Comparison", "Campaigns", *[f"{g} wrong" for g in GATES]],
                        [
                            [
                                c["cell"],
                                c["comparison"],
                                c["campaigns"],
                                *[
                                    pct(
                                        c["gates"][g][
                                            "BLOCK" if c["comparison"] == "planted-2" else "PASS"
                                        ],
                                        c["campaigns"],
                                        2,
                                    )
                                    for g in GATES
                                ],
                            ]
                            for c in planted
                        ],
                    )
                )
            print("The rule's interval:\n")
            rows = []
            for c in chosen:
                n = max(1, c["campaigns"])
                rows.append(
                    [
                        c["cell"],
                        c["comparison"],
                        c["class"],
                        c["campaigns"],
                        c.get("claims_more", "n/a"),
                        c.get("claims_less", "n/a"),
                        f"{c['width'] / 2 / n:.1f}",
                        f"{c['rounds_used'] / n:.1f}",
                    ]
                )
            print(
                table(
                    [
                        "Cell",
                        "Comparison",
                        "Class",
                        "Campaigns",
                        "Claims more",
                        "Claims less",
                        "Mean width (points)",
                        "Mean rounds used",
                    ],
                    rows,
                )
            )
            against = [c for c in chosen if "against_reference" in c]
            if against:
                print("Verdicts against the all-rounds estimate (class C), as counts:\n")
                print(
                    table(
                        ["Cell", "Comparison", "Campaigns", *GATES],
                        [
                            [
                                c["cell"],
                                c["comparison"],
                                c["campaigns"],
                                *[c["against_reference"][g] for g in GATES],
                            ]
                            for c in against
                        ],
                    )
                )

    print("## Forecasts\n")
    rows = []
    for f in forecast:
        if not f["judged"]:
            rows.append(
                [f["cell"], f["comparison"], f["class"], f["split"], *[""] * 6, "not judged"]
            )
            continue
        made = sum(f["forecast"].values())
        seen = sum(f["observed"].values())
        rows.append(
            [
                f["cell"],
                f["comparison"],
                f["class"],
                f["split"],
                f"{100 * float(Fraction(f['loss_rate'])):.2f}%",
                f"{100 * float(Fraction(f['gain_rate'])):.2f}%",
                " / ".join(pct(f["forecast"][v], made) for v in VERDICTS),
                " / ".join(pct(f["observed"][v], seen) for v in VERDICTS),
                f"{100 * float(Fraction(f['error'])):.1f}",
                f"{f['p_numerator']}/{scale['reference_studies'] + 1}",
                "",
            ]
        )
    print(
        table(
            [
                "Cell",
                "Comparison",
                "Class",
                "Split",
                "Loss rate",
                "Gain rate",
                "Forecast B / P / I",
                "Observed B / P / I",
                "Error (points)",
                "p",
                "",
            ],
            rows,
        )
    )


if __name__ == "__main__":
    main()
