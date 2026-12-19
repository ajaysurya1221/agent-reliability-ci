"""Choose one dispatch map on the development draws by the registered rule. Research only.

    python -B -m bench.apex_select [--trial tuning] [--dir DIR] [--verify]

Candidates are compared per design, giving one map over the four designs. Maps are ranked
lexicographically by the rule of bench/APEX_PROTOCOL.md.

1. Peak development mean cost at most 19.75 over the settings.
2. Gap to K10 on the stress alternatives at least +0.60 points, each alternative once.
3. Every historical setting has a development lower bound above -0.45 points.
4. The weakest of the 12 historical endpoints is at least +0.15 points.
5. The largest gap on the alternatives without swaps.

A map that fails a criterion is ranked by the size of its first violation, then by the
later criteria. Exact ties go to the first map in the lock's candidate order, so the
previous policy wins a tie. Every map is evaluated. Criteria 1, 2, 4 and 5 use the
first-stage draws only. Sums are exact fractions.

Criterion 3 and its second stage, fixed in the development registration. The lower bound
is the previous study's simultaneous bound for one historical guard: the better of
Hoeffding and empirical Bernstein at its per-test level, 0.015 / 1186. After the first
stage a historical setting of a candidate is

clear   when its first-stage bound is above the limit,
failed  when its first-stage estimate is more than 0.60 points below the limit,
open    otherwise.

Every setting that is open for a candidate still in contention is drawn again up to
700,000 campaigns in total on the second-stage stream, for all candidates in contention
of its design at once. An open setting is then judged by the bound on its pooled draws.
A candidate is in contention when its first-stage peak cost satisfies criterion 1. If
some design has no such candidate, every candidate is in contention.

The protocol's sentence adds draws to every setting "within 0.60 points of that limit".
Read as a condition on the first-stage bound it would exclude every setting whose bound
at 20,000 draws is wider than 0.60 points, which includes the setting the stage exists
for. The registered reading (basis "estimate") is a condition on the first-stage estimate
from below, and a setting with a better estimate and an unresolved bound is drawn again
as well. The other reading (basis "bound": failed when the first-stage bound is more than
0.60 points below the limit) is implemented for comparison and is not registered. The
schedule lists, for every setting it draws again, the candidates the other reading
would have drawn it for.

The choice also carries the K10 critical values of the error-matched supplement and the
settings of the precision run. Neither enters the ranking.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from fractions import Fraction
from itertools import product
from pathlib import Path
from typing import Any

from bench import apex_eval as ev
from bench import apex_eval_paths as paths
from bench import apex_supplements as extra
from bench import night_eval_stats as stats
from bench import slack_select
from bench.night_eval_stats import Row
from bench.slack_select import REQUIRED
from bench.tuned.archive import read, write

VERSION = "apex-select/1"
PEAK = Fraction(1975, 100)
STRESS = Fraction(6, 1000)
ENDPOINT = Fraction(15, 10000)
CRITERIA = (
    "peak mean cost at most 19.75",
    "gap on the stress alternatives at least +0.60 points",
    "every historical lower bound above -0.45 points",
    "weakest historical endpoint at least +0.15 points",
)
TOP = 20
Pool = list[Any]


def design(r: Row) -> str:
    return f"{r['n']}:{r['m']}"


def historical(r: Row) -> bool:
    """The previous selector's historical alternatives."""
    return (
        r["target"] is not None
        and r["study"] != "stress"
        and r["layout"] == "whole_round_bootstrap"
    )


def tally(r: Row, leg: str) -> tuple[int, int]:
    """Campaigns only the leg decides correctly, and campaigns only K10 does."""
    i = r["target"] + 1
    both = r["joint"][leg][paths.K10][4 * i]
    return (
        r["methods"][leg][stats.ORDER[i]] - both,
        r["methods"][paths.K10][stats.ORDER[i]] - both,
    )


def cost(r: Row, leg: str) -> Fraction:
    hist = r["methods"][leg]["launch_hist"]
    return Fraction(sum(i * c for i, c in enumerate(hist)), r["reps"])


def bound(wins: int, losses: int, n: int, alpha: float) -> float:
    return float(stats.paired(wins, losses, n, alpha, iid=True)["lower"])


def mean(pool: Pool) -> Fraction | None:
    return pool[0] / pool[1] if pool[1] else None


def profiles(first: Row) -> dict[str, dict[str, Row]]:
    """First-stage sums of every candidate, classified as the previous selector did."""
    out: dict[str, dict[str, Row]] = {}
    for d, names in first["protocol"]["legs"].items():
        out[d] = {
            c: dict(
                peak=Fraction(0),
                peak_setting=None,
                stress=[Fraction(0), 0],
                no_swap=[Fraction(0), 0],
                with_swap=[Fraction(0), 0],
                historical=[Fraction(0), 0],
                endpoints={k: [Fraction(0), 0] for k in REQUIRED},
            )
            for c in names
        }
    for r in first["rows"]:
        for c, acc in out[design(r)].items():
            spent = cost(r, c)
            if spent > acc["peak"]:
                acc.update(peak=spent, peak_setting=ev.label(r))
            if r["target"] is None:
                continue
            wins, losses = tally(r, c)
            gap = Fraction(wins - losses, r["reps"])
            pools: list[Pool] = []
            if r["study"] == "stress":
                swap = r["shape"].startswith("swap_")
                pools = [acc["stress"], acc["with_swap" if swap else "no_swap"]]
            elif r["layout"] == "whole_round_bootstrap":
                pools = [acc["historical"]]
                name = r["stage"] + "/endpoint/" + r["shape"]
                if name in acc["endpoints"]:
                    pools.append(acc["endpoints"][name])
            for pool in pools:
                pool[0] += gap
                pool[1] += 1
    return out


def contention(table: dict[str, dict[str, Row]]) -> dict[str, list[str]]:
    """Candidates that can still be chosen once the first-stage costs are known."""
    within = {
        d: [c for c, acc in found.items() if acc["peak"] <= PEAK] for d, found in table.items()
    }
    if all(within.values()):
        return within
    return {d: list(found) for d, found in table.items()}


def first_stage(r: Row, leg: str, rule: Row, alpha: float) -> Row:
    wins, losses = tally(r, leg)
    n = r["reps"]
    estimate = (wins - losses) / n
    lower = bound(wins, losses, n, alpha)
    gauge = estimate if rule["basis"] == "estimate" else lower
    if lower > rule["limit"]:
        status = "clear"
    elif gauge < rule["limit"] - rule["band"]:
        status = "failed"
    else:
        status = "open"
    return dict(wins=wins, losses=losses, draws=n, estimate=estimate, lower=lower, status=status)


def schedule(first: Row) -> Row:
    """The second stage that follows from a development pack, with its concrete counts."""
    p = first["protocol"]
    if p["phase"] != "development":
        raise ValueError("expected a development pack")
    rule = p["stage2"]
    alpha = p["allocation"]["per_test"]["power"]
    field = contention(profiles(first))
    found: list[Row] = []
    for i, (r, spec) in enumerate(zip(first["rows"], p["cells"], strict=True)):
        added = rule["total"] - r["reps"]
        if not historical(r) or added < 2:
            continue
        seen = {c: first_stage(r, c, rule, alpha) for c in field[design(r)]}
        names = [c for c, one in seen.items() if one["status"] == "open"]
        if names:
            floor = rule["limit"] - rule["band"]
            found.append(
                dict(
                    index=i,
                    label=ev.label(r),
                    spec=spec | dict(reps=added),
                    triggers=names,
                    bound_within_band=[c for c in names if seen[c]["lower"] >= floor],
                )
            )
    return dict(
        rule=rule | dict(alpha=alpha),
        development=first["pack_sha256"],
        contention=field,
        legs={
            d: [paths.BASE, *(c for c in names if c != paths.BASE)] for d, names in field.items()
        },
        settings=found,
        draws=sum(s["spec"]["reps"] for s in found),
    )


def guards(first: Row, second: Row | None, plan: Row) -> dict[str, dict[str, list[Row]]]:
    """Criterion 3 for every candidate and historical setting after both stages."""
    p = first["protocol"]
    rule = p["stage2"]
    alpha = p["allocation"]["per_test"]["power"]
    listed = {s["label"]: s for s in plan["settings"]}
    more: dict[str, Row] = {}
    if second is not None:
        q = second["protocol"]
        if q["phase"] != "development2" or ev.digest(q["arguments"]["schedule"]) != ev.digest(plan):
            raise ValueError("the second stage does not follow from the first")
        more = {ev.label(r): r for r in second["rows"]}
        if set(more) != set(listed):
            raise ValueError("incomplete second stage")
    elif listed:
        raise ValueError("the second stage is required")
    out: dict[str, dict[str, list[Row]]] = {
        d: {c: [] for c in names} for d, names in p["legs"].items()
    }
    for i, r in enumerate(first["rows"]):
        if not historical(r):
            continue
        name = ev.label(r)
        for c, entries in out[design(r)].items():
            one = first_stage(r, c, rule, alpha)
            if one["status"] == "open" and name in listed and c in listed[name]["triggers"]:
                wins, losses = tally(more[name], c)
                wins, losses = wins + one["wins"], losses + one["losses"]
                n = r["reps"] + more[name]["reps"]
                one = dict(
                    wins=wins,
                    losses=losses,
                    draws=n,
                    estimate=(wins - losses) / n,
                    lower=bound(wins, losses, n, alpha),
                    status="second stage",
                    first_estimate=one["estimate"],
                    first_lower=one["lower"],
                )
            elif one["status"] == "open":
                # Out of contention, or a trial registered without a second stage.
                one["status"] = "open, not drawn again"
            entries.append(dict(index=i, label=name, **one))
    return out


def record(names: tuple[str, ...], parts: tuple[Row, ...], limit: float) -> Row:
    """Every criterion of one map from the per-design sums of its candidates."""

    def pooled(key: str) -> Fraction | None:
        return mean([sum(a[key][0] for a in parts), sum(a[key][1] for a in parts)])

    worst = max(parts, key=lambda a: a["peak"])
    ends = {
        k: mean(
            [sum(a["endpoints"][k][0] for a in parts), sum(a["endpoints"][k][1] for a in parts)]
        )
        for k in REQUIRED
    }
    known = {k: v for k, v in ends.items() if v is not None}
    weakest = min(known, key=lambda k: known[k]) if known else None
    held = [a for a in parts if a["guard"] is not None]
    low = min(held, key=lambda a: a["guard"]["lower"])["guard"] if held else None
    stress, quiet = pooled("stress"), pooled("no_swap")
    values: tuple[Any, ...] = (
        worst["peak"],
        stress,
        None if low is None else low["lower"],
        None if weakest is None else known[weakest],
    )
    shortfall: tuple[Any, ...] = (
        values[0] - PEAK,
        0 if stress is None else STRESS - stress,
        0 if low is None else limit - low["lower"],
        0 if weakest is None else ENDPOINT - known[weakest],
    )
    # Criterion 3 is strict. A bound exactly at the limit fails with no shortfall.
    passes = [v <= 0 for v in shortfall]
    if low is not None and low["lower"] <= limit:
        passes[2] = False
    return dict(
        selected=dict(zip(ev.DESIGN_KEYS, names, strict=True)),
        peak=float(worst["peak"]),
        peak_setting=worst["peak_setting"],
        stress=None if stress is None else float(stress),
        guard=None if low is None else low["lower"],
        guard_setting=None if low is None else low["label"],
        weakest_endpoint=None if weakest is None else float(known[weakest]),
        weakest_endpoint_name=weakest,
        no_swap=None if quiet is None else float(quiet),
        with_swap=None if pooled("with_swap") is None else float(pooled("with_swap") or 0),
        historical=None if pooled("historical") is None else float(pooled("historical") or 0),
        passes=passes,
        violations=[0.0 if ok else float(v) for ok, v in zip(passes, shortfall, strict=True)],
        first_failure=next((i + 1 for i, ok in enumerate(passes) if not ok), None),
        priority=(
            *((1, 0) if ok else (0, -v) for ok, v in zip(passes, shortfall, strict=True)),
            Fraction(0) if quiet is None else quiet,
        ),
    )


def rank(first: Row, second: Row | None = None) -> Row:
    """Apply the rule to verified packs. No file or registration is read here."""
    p = first["protocol"]
    if p["phase"] != "development" or set(p["legs"]) != set(ev.DESIGN_KEYS):
        raise ValueError("expected a development pack over the four designs")
    rule = p["stage2"]
    table = profiles(first)
    plan = schedule(first)
    held = guards(first, second, plan)
    for d, found in table.items():
        for c, acc in found.items():
            entries = held[d][c]
            acc["guard"] = min(entries, key=lambda g: g["lower"]) if entries else None
    options = [table[d] for d in ev.DESIGN_KEYS]
    maps = [
        record(names, tuple(options[i][c] for i, c in enumerate(names)), rule["limit"])
        for names in product(*(list(found) for found in options))
    ]
    order = sorted(range(len(maps)), key=lambda i: maps[i]["priority"], reverse=True)
    place = {i: k + 1 for k, i in enumerate(order)}
    best = maps[order[0]]
    selected: dict[str, str] = best["selected"]
    usual = next(i for i, m in enumerate(maps) if set(m["selected"].values()) == {paths.BASE})

    def public(i: int) -> Row:
        return {k: v for k, v in maps[i].items() if k != "priority"} | dict(rank=place[i])

    rows = first["rows"]
    stress = [r for r in rows if r["study"] == "stress" and r["target"] is not None]
    ends = {r["stage"] + "/endpoint/" + r["shape"] for r in rows if historical(r)}
    deep_rule = p["deep"]
    chosen = [g for d in ev.DESIGN_KEYS for g in held[d][selected[d]]]
    deep = [
        dict(
            index=g["index"],
            label=g["label"],
            estimate=g["estimate"],
            draws=g["draws"],
            spec=p["cells"][g["index"]] | dict(reps=deep_rule["reps"]),
        )
        for g in sorted(chosen, key=lambda g: g["index"])
        if g["estimate"] < deep_rule["below"]
    ]
    calibration = extra.calibrate(rows)
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        evidence=p["evidence"],
        complete=len(rows) == 1084
        and len(stress) == 432
        and sum(map(historical, rows)) == 144
        and set(REQUIRED) <= ends,
        selected=selected,
        digests={d: p["candidates"][d]["digests"][c] for d, c in selected.items()},
        criteria=public(order[0]),
        previous=public(usual),
        passes_all=best["first_failure"] is None,
        first_failure=None
        if best["first_failure"] is None
        else CRITERIA[best["first_failure"] - 1],
        rule=dict(
            criteria=list(CRITERIA),
            peak=float(PEAK),
            stress=float(STRESS),
            guard=rule["limit"],
            endpoint=float(ENDPOINT),
            stage2=rule,
            alpha=p["allocation"]["per_test"]["power"],
            deep=deep_rule,
            ties="first map in the lock's candidate order, designs in the registered order",
        ),
        maps=len(maps),
        ranking=[public(i) for i in order[:TOP]],
        candidates={
            d: {
                c: dict(
                    peak=float(acc["peak"]),
                    peak_setting=acc["peak_setting"],
                    stress=None if mean(acc["stress"]) is None else float(mean(acc["stress"]) or 0),
                    no_swap=None
                    if mean(acc["no_swap"]) is None
                    else float(mean(acc["no_swap"]) or 0),
                    guard=None if acc["guard"] is None else acc["guard"]["lower"],
                    guard_setting=None if acc["guard"] is None else acc["guard"]["label"],
                )
                for c, acc in found.items()
            }
            for d, found in table.items()
        },
        guards=sorted(chosen, key=lambda g: g["index"]),
        second_stage=dict(
            settings=[s["label"] for s in plan["settings"]],
            only_by_estimate=[s["label"] for s in plan["settings"] if not s["bound_within_band"]],
            draws=plan["draws"],
            contention=plan["contention"],
        ),
        calibration=calibration,
        critical={
            d: {k: v["critical"] for k, v in found.items()} for d, found in calibration.items()
        },
        deep=deep,
        development=dict(
            pack=first["pack_sha256"], registration=first["registration"], seed=first["seed"]
        ),
        development2=None
        if second is None
        else dict(
            pack=second["pack_sha256"], registration=second["registration"], seed=second["seed"]
        ),
    )


def select(first: Row, second: Row | None = None) -> Row:
    """Verify the packs, apply the rule and compare a complete grid with the old selector."""
    ev.check(first)
    if second is not None:
        ev.check(second)
        if second["seed"] == first["seed"] or {r["draw_sha256"] for r in first["rows"]} & {
            r["draw_sha256"] for r in second["rows"]
        }:
            raise ValueError("the second stage repeats first-stage draws")
    choice = rank(first, second)
    if choice["complete"]:
        for entry in (choice["criteria"], choice["previous"]):
            theirs = slack_select.evaluate(
                ev.analyze(first, entry["selected"])["rows"],
                dict.fromkeys(ev.DESIGN_KEYS, ev.PRIOR),
            )
            for mine, other in (
                (entry["peak"], theirs["peak"]),
                (entry["stress"], theirs["stress"]),
                (entry["weakest_endpoint"], theirs["weakest_endpoint"]),
                (entry["historical"], theirs["historical"]),
            ):
                if abs(mine - other) > 1e-12:
                    raise ArithmeticError("the previous selector reads the map differently")
    return choice


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial", choices=paths.TRIALS)
    cli.add_argument("--dir", type=Path, default=ev.HERE)
    cli.add_argument("--verify", action="store_true")
    a = cli.parse_args(argv)
    mode = a.trial or "development"
    try:
        first = ev.unpack(ev.located(a.dir, mode, "development", "pack"))
        second = None
        if schedule(first)["settings"]:
            second = ev.unpack(ev.located(a.dir, mode, "development2", "pack"))
        choice = select(first, second)
        out = ev.located(a.dir, mode, "scored", "choice")
        if a.verify:
            if ev.digest(read(out)) != ev.digest(choice):
                raise ValueError("stored choice differs")
        else:
            write(out, choice)
    except (KeyError, ValueError, TypeError, ArithmeticError, ImportError, OSError) as exc:
        print(f"Refused. {exc}", file=sys.stderr)
        return ev.EXIT_REFUSED
    print("Selected", choice["selected"], "from", choice["maps"], "maps")
    print("Passes every criterion" if choice["passes_all"] else "Fails: " + choice["first_failure"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
