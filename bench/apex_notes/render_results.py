"""Render the tables of bench/APEX_RESULTS.md from a results file. Orchestrator's helper.

    python3 bench/apex_notes/render_results.py bench/apex_results.json bench/apex_choice.json

Reads only the two JSON files and prints Markdown. Every number is a field of the results
file written by bench.apex_summary; nothing is recomputed from draws here. Not pinned.
"""

from __future__ import annotations

import json
import sys
from typing import Any

Row = dict[str, Any]


def pct(x: float | None, digits: int = 2) -> str:
    return "n/a" if x is None else f"{100 * x:.{digits}f}%"


def pts(x: float | None, digits: int = 2) -> str:
    return "n/a" if x is None else f"{100 * x:+.{digits}f}".replace("-", "\u2212")


def table(head: list[str], rows: list[list[str]], right: int = 1) -> str:
    out = ["| " + " | ".join(head) + " |"]
    out.append("|" + "|".join("---" if i < right else "---:" for i in range(len(head))) + "|")
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def versus(name: str, g: Row) -> list[str]:
    return [
        name,
        str(g["cells"]),
        pct(g["arci"]),
        pct(g["k10"]),
        pts(g["delta"]),
        pts(g["lower"]),
        f"{g['mean']:.2f}",
        pct(g["arci_wrong"], 3),
        pct(g["k10_wrong"], 3),
    ]


VS = [
    "Group",
    "Settings",
    "ARCI correct",
    "K10 correct",
    "Gap (points)",
    "Lower bound",
    "Mean launches",
    "ARCI wrong",
    "K10 wrong",
]


def between(name: str, g: Row) -> list[str]:
    return [
        name,
        str(g["cells"]),
        pct(g["policy"]),
        pct(g["reference"]),
        pts(g["delta"]),
        pts(g["lower"]),
        f"{g['mean']:.2f}",
        f"{g['reference_mean']:.2f}",
    ]


BT = [
    "Group",
    "Settings",
    "Selected",
    "Previous",
    "Gap (points)",
    "Lower bound",
    "Selected launches",
    "Previous launches",
]

SPLITS = (("all", "All"), ("no_swap", "No swaps"), ("with_swap", "With swaps"))


def block(title: str, leg: Row, diff: Row | None = None) -> None:
    print(f"#### {title}\n")
    rows = [versus(lab, leg["alternatives"][k]) for k, lab in SPLITS]
    print(table(VS, rows))
    for key, lab in (("losses", "loss/margin"), ("designs", "design"), ("tasks", "tasks")):
        rows = []
        for name, parts in leg[key].items():
            rows += [versus(f"{lab} {name}, {part.lower()}", parts[k]) for k, part in SPLITS]
        print(table(VS, rows))
    rows = [versus(name, g) for name, g in leg["layouts"].items()]
    print(table(VS, rows))
    if diff is not None:
        rows = [between(lab, diff["alternatives"][k]) for k, lab in SPLITS]
        for key, lab in (("losses", "loss/margin"), ("designs", "design")):
            for name, parts in diff[key].items():
                rows += [between(f"{lab} {name}, {part.lower()}", parts[k]) for k, part in SPLITS]
        print(table(BT, rows))


def history(leg: Row, diff: Row, req: Row, label: str) -> None:
    print(f"#### Historical settings, {label}\n")
    g = leg["historical_groups"]
    rows = [versus("All 144", g["all"])]
    rows += [versus(d, x) for d, x in g["designs"].items()]
    rows += [versus(k, x) for k, x in leg["endpoints"].items()]
    print(table(VS, rows))
    checks = req["checks"]
    print(f"- Historical settings below the guard: {len(checks['historical_misses'])}")
    for s in checks["historical_misses"]:
        print(f"  - `{s}`")
    print(f"- Endpoints missed: {checks['missed_endpoints']}")
    print(
        f"- Cost bound misses: {len(checks['cost_misses'])}; "
        f"cap misses: {len(checks['cap_misses'])}"
    )
    print(
        f"- Directional checks: {checks['directional_checks']}, misses "
        f"{len(checks['directional_misses'])}; worst {json.dumps(checks['worst_directional'])}"
    )
    print(f"- Overview: {json.dumps(req['overview'])}")
    print(f"- primary_simulation_pass: {req['primary_simulation_pass']}")
    print(f"- historical_simulation_pass: {req['historical_simulation_pass']}\n")
    worst = sorted(leg["historical_settings"], key=lambda s: s["lower"])[:12]
    other = {s["setting"]: s for s in diff["historical_settings"]}
    rows = [
        [
            f"`{s['setting']}`",
            str(s["draws"]),
            pct(s["arci"]),
            pct(s["k10"]),
            pts(s["delta"], 3),
            pts(s["lower"], 3),
            f"{s['mean']:.2f}",
            pts(other[s["setting"]]["delta"], 3) if s["setting"] in other else "",
        ]
        for s in worst
    ]
    head = [
        "Setting",
        "Draws",
        "ARCI",
        "K10",
        "Gap",
        "Lower bound",
        "Mean launches",
        "Selected minus previous",
    ]
    print(table(head, rows))


def rates(layouts: Row, title: str) -> None:
    print(f"#### {title}\n")
    rows = []
    for layout, by in layouts.items():
        for tasks, x in by.items():
            for side in ("PASS", "BLOCK"):
                s = x[side]
                rows.append(
                    [
                        f"{layout}, {tasks} tasks, false {side}",
                        "yes" if x.get("bound_guaranteed") else "no",
                        pct(s["rate"], 3),
                        pct(s["bound"], 3),
                        f"{s['ratio']:.2f}",
                        str(s["settings_above_bound"]),
                    ]
                )
    head = ["Layout", "Bound guaranteed", "Worst rate", "Bound", "Ratio", "Settings above"]
    print(table(head, rows))


def apex_mean(c: Row) -> float:
    return float(c["apex"]["mean_launches"])


def main() -> None:
    with open(sys.argv[1]) as f:
        r: Row = json.load(f)
    choice: Row | None = None
    if len(sys.argv) > 2:
        with open(sys.argv[2]) as f:
            choice = json.load(f)
    print(f"- evidence: {r['evidence']}; settings {r['settings']}; draws {r['draws']:,}")
    print(f"- registration `{r['registration']}`, round {r['round']}, seed `{r['seed']}`")
    print(f"- scored pack `{r['scored']}`")
    print(f"- selected: {json.dumps(r['choice']['selected'])}")
    print(
        f"- selection passes all: {r['choice']['passes_all']}; "
        f"first failure: {r['choice']['first_failure']}"
    )
    print(f"- scalar checks: {json.dumps(r['scalar_checks'])}\n")

    block("Selected map against K10", r["selected"], r["selected_minus_previous"])
    block("Previous policy against K10, same draws", r["previous"])

    print("#### Swap share\n")
    for name in ("selected", "previous"):
        s = r["swap_share"][name]
        print(
            f"- {name}: break-even {pct(s['break_even'])}, "
            f"with lower bound {pct(s['break_even_lower'])}"
        )
    rows = [
        [
            pct(a["share"], 0),
            pts(a["delta"]),
            pts(a["lower"]),
            pts(b["delta"]),
            pts(b["lower"]),
        ]
        for a, b in zip(
            r["swap_share"]["selected"]["curve"], r["swap_share"]["previous"]["curve"], strict=True
        )
    ]
    head = ["Swap share", "Selected gap", "Lower", "Previous gap", "Lower"]
    print("\n" + table(head, rows, right=0))

    for name in ("selected", "previous"):
        c = r[name]["cost"]
        print(f"- {name} cost: {json.dumps(c)}")
    print()
    history(r["selected"], r["selected_minus_previous"], r["requirements"], "selected map")
    history(
        r["previous"], r["selected_minus_previous"], r["previous_requirements"], "previous policy"
    )
    rates(r["selected"]["boundary_rates"]["layouts"], "Exact-margin error rates, selected map")
    print(f"Above bound: {json.dumps(r['selected']['boundary_rates']['above_bound'])}\n")
    rates(r["previous"]["boundary_rates"]["layouts"], "Exact-margin error rates, previous policy")
    print(f"Above bound: {json.dumps(r['previous']['boundary_rates']['above_bound'])}\n")

    s = r["supplements"]
    print(f"#### Supplements (missing: {s['missing']})\n")
    em = s["error_matched_K10"]
    print(f"Critical values: {json.dumps(em['critical'])}\n")
    for line, body in em["lines"].items():
        print(f"**{line}** boundary: {json.dumps(body['boundary_rates'])}\n")
        rows = []
        for group in ("all", "no_swap", "taskwise_no_swap"):
            if group not in body:
                continue
            for tasks, legs in body[group].items():
                for leg, g in legs.items():
                    if g:
                        rows.append(versus(f"{group}, {tasks} tasks, {leg}", g))
        print(table(VS, rows))

    coin = s["coin"]
    print("**Committed coin, expected credit**\n")
    rows = []
    for key in ("alternatives", "designs", "tasks"):
        for name, g in coin[key].items():
            parts = g if "credit" in g else None
            for sub, x in [(name, parts)] if parts else g.items():
                label = name if parts else f"{name}, {sub}"
                rows.append(
                    [
                        label,
                        str(x["cells"]),
                        pct(x["credit"]),
                        pts(x["minus_K10"]["delta"]),
                        f"{100 * x['minus_K10']['se']:.3f}",
                        pts(x["minus_policy"]["delta"]),
                        f"{100 * x['minus_policy']['se']:.3f}",
                    ]
                )
    head = ["Group", "Settings", "Credit", "Minus K10", "se", "Minus deterministic", "se"]
    print(table(head, rows))
    print(f"Historical: {json.dumps(coin['historical'])}\n")
    rates(coin["boundary_maximum_rates"], "Coin exact-margin rates")
    print(f"Coin settings above bound: {len(coin['boundary_settings_above_bound'])}")
    for x in coin["boundary_settings_above_bound"]:
        print(f"  - {json.dumps(x)}")
    print()

    u = s["unit_capital_200"]
    print("**1/40 at 200 tasks**\n")
    rows = []
    for k, lab in SPLITS:
        rows.append(versus(f"{lab}, 1/40", u["alternatives"][k]["against_K10"]))
        rows.append(
            versus(f"{lab}, registered capitals", u["alternatives"][k]["registered_capitals"])
        )
    print(table(VS, rows))
    print(f"Cost: {json.dumps(u['cost'])}")
    print(
        f"Directional checks {u['directional_checks']}, misses {len(u['directional_misses'])}, "
        f"worst {json.dumps(u['worst_directional'])}\n"
    )
    rates(u["boundary_maximum_observed_rates"], "1/40 exact-margin rates")
    print(f"Above bound: {json.dumps(u['boundary_settings_above_bound'])}\n")

    d = s.get("deep") or {}
    print(f"**Precision run** ({s['deep_settings']})\n")
    rows = []
    for x in d.get("settings", []):
        for leg in ("selected", "previous"):
            y = x[leg]
            rows.append(
                [
                    f"`{x['setting']}`",
                    leg,
                    f"{x['draws']:,}",
                    pts(y["delta"], 3),
                    f"{100 * y['se']:.3f}",
                    pts(y["lower"], 3),
                    str(y["clears_guard"]),
                ]
            )
    if rows:
        head = ["Setting", "Leg", "Draws", "Gap", "se", "Lower bound", "Clears the guard"]
        print(table(head, rows, right=2))

    o = s.get("out_of_family") or {}
    if o:
        print(
            f"**Out-of-family suite** ({o['domain']}, {o['draws']:,} draws, "
            f"evidence {o['evidence']})\n"
        )
        print(f"Equal family weight: {json.dumps(o['equal_family_weight'])}\n")
        rows = []
        for fam, f in o["families"].items():
            for leg, x in f["legs"].items():
                rows.append(
                    [
                        fam,
                        leg,
                        str(f["cells"]),
                        pct(x["correct"]),
                        pct(x["wrong"], 3),
                        f"{x['mean_launches']:.2f}",
                        f"{x['peak_mean_launches']:.2f}",
                        pct(x.get("worst_false_pass"), 2) if "worst_false_pass" in x else "",
                        pct(x.get("worst_false_block"), 2) if "worst_false_block" in x else "",
                    ]
                )
            rows.append(
                [
                    fam,
                    "gaps",
                    "",
                    f"apex minus K10 {pts(f['apex_minus_K10'])}",
                    f"slack minus K10 {pts(f['slack_stop_minus_K10'])}",
                    f"apex minus slack {pts(f['apex_minus_slack_stop'])}",
                    "",
                    "",
                    "",
                ]
            )
        head = [
            "Family",
            "Leg",
            "Cells",
            "Correct",
            "Wrong",
            "Mean launches",
            "Peak mean",
            "Worst false PASS",
            "Worst false BLOCK",
        ]
        print(table(head, rows, right=2))
        cells: list[Row] = o["cells"]
        over = sorted(
            (c for c in cells if c["apex"]["mean_launches"] > 20),
            key=apex_mean,
            reverse=True,
        )
        print(f"Cells with selected mean above 20 launches: {len(over)} of {len(o['cells'])}")
        for c in over[:10]:
            print(
                f"  - `{c['key']}` selected {c['apex']['mean_launches']:.2f}, "
                f"previous {c['slack_stop']['mean_launches']:.2f}"
            )
    if choice is not None:
        print("\n#### Selection\n")
        print(f"- maps ranked: {choice['maps']}; passes all: {choice['passes_all']}")
        print(f"- criteria of the selected map: {json.dumps(choice['criteria'])}")
        print(f"- previous policy's map: {json.dumps(choice['previous'])}")
        print(f"- second stage: {json.dumps(choice['second_stage'])[:1500]}")
        print(f"- deep: {[d['label'] for d in choice['deep']]}")
        for dsg, found in choice["candidates"].items():
            rows = [
                [
                    c,
                    f"{x['peak']:.3f}",
                    pts(x["stress"]),
                    pts(x["no_swap"]),
                    pts(x["guard"], 3),
                    f"`{x['guard_setting']}`",
                ]
                for c, x in found.items()
            ]
            print(f"\n{dsg}\n")
            head = [
                "Candidate",
                "Peak cost",
                "432 gap",
                "No-swap gap",
                "Worst guard bound",
                "Setting",
            ]
            print(table(head, rows))


if __name__ == "__main__":
    main()
