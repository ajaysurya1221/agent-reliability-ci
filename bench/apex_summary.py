"""Rebuild every reported number of the Apex study from the scored pack. Research only.

    python -B -m bench.apex_summary [--trial tuning] [--dir DIR] [--verify] [--spot-check]
                                    [--allow-missing]

The primary and historical requirements are those of bench.slack_summary, read through
its own check on the selected map against K10 with the previous study's inference and
allocation. The same tables are built for the previous policy on the same draws. The
comparison of the two policies, the split by task count and every supplement are
descriptive: their bounds use the registered per-test level and lie outside the
registered family.

Two registered supplements have packs of their own: the precision run, whenever the
choice lists a setting for it, and the out-of-family suite. Both have to belong to the
scored choice. For the study itself a missing one is a failed check, unless
--allow-missing is given, and then the results name every missing supplement under
supplements.missing. A trial records that list and goes on.

Boundary rates are reported per layout and task count, because the bounds differ: 1/40
per direction at 100 tasks, 1/72 for PASS and 1/50 for BLOCK at 200 tasks. Every
exact-margin setting whose observed rate is above its bound is listed. The bounds are
guaranteed with independent task draws only (layouts independent and taskwise). The
other layouts measure sensitivity to dependence.

Exit codes: 0 when both requirements hold, 4 when the primary or the historical
requirement fails, 3 when a pack, a registration, the stored results or a spot check
does not verify or a registered supplement is missing. A trial pack on part of the grid
has no requirements and exits 0.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from hashlib import sha256
from importlib import import_module
from math import sqrt
from pathlib import Path
from typing import Any

from bench import apex_eval as ev
from bench import apex_eval_paths as paths
from bench import apex_supplements as extra
from bench import next_eval, slack_summary
from bench import night_eval_stats as stats
from bench.night_eval_stats import Row
from bench.slack_select import REQUIRED
from bench.tuned.archive import read, write

PRIOR = ev.PRIOR
EXIT_CHECK = 3
EXIT_REQUIREMENT = 4
LOSSES = {"0.5": "half_m", "0.75": "near_below", "1.25": "near_above"}
LAYOUTS = ("taskwise", "mixture50", "whole_round")
SPLITS = ("all", "no_swap", "with_swap")
SHARES = tuple(i / 10 for i in range(11))
TASKS = (100, 200)
# The error bounds of the fixed constraints, per task count and direction.
BOUNDS = {100: {"PASS": 1 / 40, "BLOCK": 1 / 40}, 200: {"PASS": 1 / 72, "BLOCK": 1 / 50}}
UNIT_BOUNDS = {200: {"PASS": 1 / 40, "BLOCK": 1 / 40}}
GUARANTEED = ("independent", "taskwise")
SUPPLEMENT_PACKS = ("deep", "out_of_family")


def contrast(r: Row, other: str = paths.K10) -> Row:
    """One analysed row or group. Against K10 this is the previous study's own record."""
    if other == paths.K10:
        return slack_summary.contrast(r)
    a, b = r["metrics"][PRIOR], r["metrics"][other]
    gap = r["paired"][PRIOR][other]
    return dict(
        cells=r.get("cells", 1),
        draws=r["reps"],
        policy=a["accuracy"],
        reference=b["accuracy"],
        delta=gap["delta"],
        lower=gap["lower"],
        wins=gap["wins"],
        losses=gap["losses"],
        mean=a["mean"],
        reference_mean=b["mean"],
    )


def swapped(r: Row) -> bool:
    return r["shape"].startswith("swap_")


def alternatives(rows: list[Row], split: str = "all") -> list[Row]:
    found = [r for r in rows if r["study"] == "stress" and r["target"] is not None]
    if split == "all":
        return found
    return [r for r in found if swapped(r) == (split == "with_swap")]


def pool(report: Row, rows: list[Row], leg: str, other: str = paths.K10) -> Row | None:
    """A descriptive pooled contrast with the previous study's pooled bound."""
    if not rows:
        return None
    alpha = report["protocol"]["allocation"]["per_test"]
    seen = [paths.view(r, leg, other) for r in rows]
    done = [v | stats.summary([v], alpha, individual=True) for v in seen]
    name = next(k for k in done[0]["metrics"] if k != PRIOR)
    return contrast(next_eval.pooled(done, alpha), name) | dict(registered=False)


def edges(
    rows: list[Row],
    rate: Callable[[Row, str], float],
    bounds: dict[int, dict[str, float]] | None = None,
    more: Callable[[Row, str], Row] | None = None,
) -> Row:
    """Exact-margin rates per layout and task count, each against its own bound.

    Inside one layout, task count and direction the bound is one number, so the setting
    with the largest rate is also the one closest to or furthest above its bound. Every
    setting above its bound is listed, whatever its layout.
    """
    limits = BOUNDS if bounds is None else bounds
    table: Row = {}
    above: list[Row] = []
    for layout in ("independent", *LAYOUTS):
        for n in TASKS:
            found = [r for r in rows if r["target"] is None and r["layout"] == layout]
            found = [r for r in found if r["n"] == n]
            if not found or n not in limits:
                continue
            entry: Row = dict(cells=len(found), bound_guaranteed=layout in GUARANTEED)
            for side in extra.SIDES:
                bound = limits[n][side]
                worst = max(found, key=lambda r, side=side: rate(r, side))
                entry[side] = dict(
                    setting=slack_summary.label(worst),
                    rate=rate(worst, side),
                    bound=bound,
                    ratio=rate(worst, side) / bound,
                    settings_above_bound=sum(rate(r, side) > bound for r in found),
                    **({} if more is None else more(worst, side)),
                )
                above += [
                    dict(
                        setting=slack_summary.label(r),
                        layout=layout,
                        tasks=n,
                        direction=side,
                        rate=rate(r, side),
                        bound=bound,
                        ratio=rate(r, side) / bound,
                        bound_guaranteed=layout in GUARANTEED,
                    )
                    for r in found
                    if rate(r, side) > bound
                ]
            table.setdefault(layout, {})[str(n)] = entry
    return dict(layouts=table, above_bound=above)


def tables(report: Row, analysed: Row, leg: str, other: str = paths.K10) -> Row:
    """Every group table of one leg against one comparator."""
    name = paths.K10 if other == paths.K10 else "reference"
    groups = analysed["breakdown"]
    rows = analysed["rows"]

    def group(key: str) -> Row | None:
        return contrast(groups[key], name) if key in groups else None

    def three(prefix: str) -> Row:
        return dict(
            all=group(prefix if prefix != "stress" else "stress/all"),
            no_swap=group(prefix + "/no_swap"),
            with_swap=group(prefix + "/with_swap"),
        )

    raw = report["rows"]
    historical = [r for r in rows if r["layout"] == "whole_round_bootstrap"]
    out: Row = dict(
        alternatives=three("stress"),
        closest=three("stress/closest"),
        designs={d: three("stress/design/" + d) for d in ev.DESIGN_KEYS},
        losses={
            k: dict(
                all=group("stress/effect/" + v),
                no_swap=group("stress/shape/" + v),
                with_swap=group("stress/shape/swap_" + v),
            )
            for k, v in LOSSES.items()
        },
        layouts={k: group("stress/layout/" + k) for k in LAYOUTS},
        tasks={
            str(n): {
                s: pool(report, [r for r in alternatives(raw, s) if r["n"] == n], leg, other)
                for s in SPLITS
            }
            for n in (100, 200)
        },
        endpoints={k: group(k) for k in REQUIRED},
        historical_groups=dict(
            all=group("historical/all"),
            designs={d: group("historical/design/" + d) for d in ev.DESIGN_KEYS},
        ),
        historical_settings=[
            dict(setting=slack_summary.label(r), **contrast(r, name)) for r in historical
        ],
    )
    if historical:
        low = min(historical, key=lambda r: r["paired"][PRIOR][name]["lower"])
        out["weakest_historical"] = dict(setting=slack_summary.label(low), **contrast(low, name))
    worst = max(rows, key=lambda r: r["metrics"][PRIOR]["upper"])
    top = max(rows, key=lambda r: r["metrics"][PRIOR]["mean"])
    out["cost"] = dict(
        peak_mean=top["metrics"][PRIOR]["mean"],
        peak_mean_setting=slack_summary.label(top),
        peak_upper=worst["metrics"][PRIOR]["upper"],
        peak_upper_setting=slack_summary.label(worst),
        upper_over_20=sum(r["metrics"][PRIOR]["upper"] > 20 for r in rows),
        mean_over_20=sum(r["metrics"][PRIOR]["mean"] > 20 for r in rows),
        max_launches=max(r["metrics"][PRIOR]["maximum"] for r in rows),
    )
    # Observed decision rates at the exact margin. The registered directional checks
    # are those of requirements(). This table is descriptive.
    out["boundary_rates"] = edges(raw, lambda r, side: r["methods"][leg][side] / r["reps"])
    return out


def requirements(analysed: Row, extra_groups: list[str]) -> Row:
    """The previous study's checks and its two pass flags, word for word."""
    groups = {
        k: slack_summary.contrast(r)
        for k, r in analysed["breakdown"].items()
        if (k.count("/") <= 2 and "boundary" not in k and "/panel/" not in k) or k in extra_groups
    }
    evidence = slack_summary.checks(analysed["rows"], groups)
    safe = not any(evidence[k + "_misses"] for k in ("cost", "cap", "directional"))
    return dict(
        checks=evidence,
        primary_simulation_pass=safe and evidence["near_margin_lead"],
        historical_simulation_pass=safe
        and not evidence["missed_endpoints"]
        and not evidence["historical_misses"],
        historical=slack_summary.describe(
            [r for r in analysed["rows"] if r["layout"] == "whole_round_bootstrap"]
        ),
        stress=slack_summary.describe([r for r in analysed["rows"] if r["study"] == "stress"]),
        independent=slack_summary.describe(
            [r for r in analysed["rows"] if r["layout"] == "independent"]
        ),
        boundary_maximum_observed_rates=slack_summary.boundaries(analysed["rows"]),
        overview=analysed["overview"][PRIOR],
    )


def swap_share(table: Row) -> Row | None:
    """The pooled gap as the share of swap workloads moves, each half's make-up fixed."""
    quiet, swap = table["alternatives"]["no_swap"], table["alternatives"]["with_swap"]
    if quiet is None or swap is None:
        return None

    def cross(a: float, b: float) -> float | None:
        if a == b or not 0 <= a / (a - b) <= 1:
            return None
        return a / (a - b)

    return dict(
        curve=[
            dict(
                share=s,
                delta=(1 - s) * quiet["delta"] + s * swap["delta"],
                lower=(1 - s) * quiet["lower"] + s * swap["lower"],
            )
            for s in SHARES
        ],
        break_even=cross(quiet["delta"], swap["delta"]),
        break_even_lower=cross(quiet["lower"], swap["lower"]),
        registered_share=0.5,
    )


def coin(report: Row) -> Row:
    """Expected committed-coin credit of the selected map on the scored draws."""

    def pooled(rows: list[Row]) -> Row | None:
        if not rows:
            return None
        n = sum(r["reps"] for r in rows)
        out: Row = dict(cells=len(rows), draws=n)
        for against, leg in (("K10", paths.K10), ("policy", paths.FINAL)):
            parts = [
                (
                    r["reps"],
                    extra.coin_gap(
                        r["coin"],
                        side := stats.ORDER[r["target"] + 1],
                        r["methods"][leg][side],
                        r["reps"],
                        against,
                    ),
                )
                for r in rows
            ]
            out["credit"] = sum(w * v["credit"] for w, v in parts) / n
            out["raw_credit"] = sum(w * v["raw"] for w, v in parts) / n
            out["minus_" + against] = dict(
                delta=sum(w * v["delta"] for w, v in parts) / n,
                se=sqrt(sum((w * v["se"]) ** 2 for w, v in parts)) / n,
            )
        return out

    rows = report["rows"]
    found = edges(
        rows,
        lambda r, side: r["coin"]["net_" + side] / r["reps"],
        more=lambda r, side: dict(deterministic=r["methods"][paths.FINAL][side] / r["reps"]),
    )
    return dict(
        rule=(
            "Expected credit per campaign after the hold: min(1, wealth / 40) of the correct "
            "side less the probability that both sides fire. Never sampled coins. Errors are "
            "standard errors of the mean paired difference."
        ),
        alternatives={s: pooled(alternatives(rows, s)) for s in SPLITS},
        designs={
            d: {
                s: pooled([r for r in alternatives(rows, s) if f"{r['n']}:{r['m']}" == d])
                for s in SPLITS
            }
            for d in ev.DESIGN_KEYS
        },
        tasks={
            str(n): {s: pooled([r for r in alternatives(rows, s) if r["n"] == n]) for s in SPLITS}
            for n in (100, 200)
        },
        historical=pooled([r for r in rows if r["layout"] == "whole_round_bootstrap"]),
        boundary_maximum_rates=found["layouts"],
        boundary_settings_above_bound=found["above_bound"],
    )


def matched(report: Row) -> Row:
    """K10 at the registered critical values against both policies on the scored draws."""
    rows = report["rows"]
    out: Row = dict(critical=report["protocol"]["critical"], lines={})
    for line in (extra.CONTRACT, extra.ORDINARY):
        having = [r for r in rows if line in r["methods"]]
        if not having:
            continue
        quiet = alternatives(having, "no_swap")
        scopes = {
            "taskwise_no_swap": [r for r in quiet if r["layout"] == "taskwise"],
            "no_swap": quiet,
        }
        entry: Row = {}
        for scope, found in scopes.items():
            for label, part in (
                ("all", found),
                ("100", [r for r in found if r["n"] == 100]),
                ("200", [r for r in found if r["n"] == 200]),
            ):
                entry.setdefault(scope, {})[label] = dict(
                    selected=pool(report, part, paths.FINAL, line),
                    previous=pool(report, part, paths.BASE, line),
                    selected_against_plain_K10=pool(report, part, paths.FINAL),
                )
        edge = [r for r in having if paths.keeps_scores(r)]
        entry["boundary_rates"] = {
            d: dict(
                cells=len(found),
                bound=float(extra.lines(int(d.split(":")[0]))[line]),
                false_pass=max(r["methods"][line]["PASS"] / r["reps"] for r in found),
                false_block=max(r["methods"][line]["BLOCK"] / r["reps"] for r in found),
                plain_false_pass=max(r["methods"][paths.K10]["PASS"] / r["reps"] for r in found),
            )
            for d in ev.DESIGN_KEYS
            if (found := [r for r in edge if f"{r['n']}:{r['m']}" == d])
        }
        out["lines"][line] = entry
    return out


def unit(report: Row) -> Row | None:
    """The selected map with both initial capitals equal to one, 200 tasks only."""
    rows = [r for r in report["rows"] if paths.UNIT in r["methods"]]
    if not rows:
        return None
    alpha = report["protocol"]["allocation"]["per_test"]
    done = [
        v | stats.summary([v], alpha, individual=True)
        for v in (paths.view(r, paths.UNIT) for r in rows)
    ]
    worst = max(done, key=lambda r: r["metrics"][PRIOR]["upper"])
    directions: list[Row] = []
    for r in done:
        if r["layout"] in ("independent", "taskwise"):
            for side, x in r["metrics"][PRIOR]["wrong_upper"].items():
                directions.append(
                    dict(setting=slack_summary.label(r), direction=side, upper=x, ratio=40 * x)
                )
    found = edges(done, lambda r, side: r["metrics"][PRIOR][side] / r["reps"], UNIT_BOUNDS)
    return dict(
        rule="Both initial capitals equal to one, so each direction has the bound 1/40.",
        settings=len(rows),
        alternatives={
            s: dict(
                against_K10=pool(report, alternatives(rows, s), paths.UNIT),
                registered_capitals=pool(report, alternatives(rows, s), paths.FINAL),
            )
            for s in SPLITS
        },
        cost=dict(
            peak_mean=max(r["metrics"][PRIOR]["mean"] for r in done),
            peak_upper=worst["metrics"][PRIOR]["upper"],
            peak_upper_setting=slack_summary.label(worst),
            upper_over_20=sum(r["metrics"][PRIOR]["upper"] > 20 for r in done),
            max_launches=max(r["metrics"][PRIOR]["maximum"] for r in done),
        ),
        directional_checks=len(directions),
        directional_misses=[v for v in directions if v["ratio"] > 1],
        worst_directional=max(directions, key=lambda v: v["ratio"]) if directions else None,
        boundary_maximum_observed_rates=found["layouts"],
        boundary_settings_above_bound=found["above_bound"],
    )


def deep(report: Row | None) -> Row | None:
    """The precision run: each near-guard historical setting against the -1 guard."""
    if report is None:
        return None
    alpha = report["protocol"]["allocation"]["per_test"]
    out: list[Row] = []
    for r in report["rows"]:
        entry: Row = dict(setting=slack_summary.label(r), draws=r["reps"])
        for leg in (paths.FINAL, paths.BASE):
            v = paths.view(r, leg)
            gap = (v | stats.summary([v], alpha, individual=True))["paired"][PRIOR][paths.K10]
            n = r["reps"]
            spread = sqrt(max(0.0, (gap["wins"] + gap["losses"]) / n - gap["delta"] ** 2) / n)
            entry["selected" if leg == paths.FINAL else "previous"] = dict(
                delta=gap["delta"],
                se=spread,
                lower=gap["lower"],
                clears_guard=gap["lower"] > -stats.NI,
                estimate_above_guard=gap["delta"] > -stats.NI,
            )
        out.append(entry)
    return dict(
        pack=report["pack_sha256"],
        registration=report["registration"],
        draws=report["draws"],
        settings=out,
        note="Bounds use the registered per-test level and lie outside the registered family.",
    )


def outside(report: Row, p: Row, suite: Row | None) -> Row | None:
    """The out-of-family report, only from a suite registered with the scored choice.

    `p` is the scored pack's protocol as its check returned it.
    """
    if suite is None:
        return None
    choice = p["arguments"]["choice"]
    found = import_module("bench.apex_oof").report(suite)
    q = suite["protocol"]
    if (
        q["arguments"]["choice"]
        != dict(sha256=ev.digest(choice), selected=choice["selected"], digests=choice["digests"])
        or q["selected"] != p["selected"]
        or q["evidence"] != p["evidence"]
        or suite["seed"] == report["seed"]
    ):
        raise ValueError("the out-of-family run belongs to another choice or study")
    return found


def absent(choice: Row, far: Row | None, suite: Row | None) -> list[str]:
    """Registered supplements with a pack of their own that was not supplied."""
    missing: list[str] = []
    if far is None and choice["deep"]:
        missing.append(SUPPLEMENT_PACKS[0])
    if suite is None:
        missing.append(SUPPLEMENT_PACKS[1])
    return missing


def summary(
    report: Row,
    far: Row | None = None,
    suite: Row | None = None,
    *,
    allow_missing: bool = False,
) -> Row:
    p = ev.check(report)
    q = None if far is None else ev.check(far)
    if p["phase"] != "scored" or (q is not None and q["phase"] != "deep"):
        raise ValueError("expected the scored pack and the precision pack")
    if (
        far is not None
        and q is not None
        and (
            far["seed"] == report["seed"]
            or q["evidence"] != p["evidence"]
            or ev.digest(q["arguments"]["choice"]) != ev.digest(p["arguments"]["choice"])
        )
    ):
        raise ValueError("the precision run belongs to another choice or repeats a seed")
    missing = absent(p["arguments"]["choice"], far, suite)
    if missing and p["evidence"] and not allow_missing:
        raise ValueError("missing registered supplement: " + ", ".join(missing))
    beyond = outside(report, p, suite)
    chosen = ev.analyze(report, paths.FINAL)
    usual = ev.analyze(report, paths.BASE)
    versus = ev.analyze(report, paths.FINAL, paths.BASE)
    complete = len(report["rows"]) == 1084
    if p["evidence"] and (
        not complete
        or p["arguments"]["counts"] != list(ev.REFERENCE)
        or report["draws"] != 99_600_000
        or p["allocation"]["family_sizes"] != {"power": 1186, "cost": 4336, "error": 2544}
        or len(p["extra_groups"]) != 35
    ):
        raise ValueError("wrong study")
    first = tables(report, chosen, paths.FINAL)
    second = tables(report, usual, paths.BASE)
    choice = p["arguments"]["choice"]
    out: Row = dict(
        eligible_for_ci=False,
        live_authorized=False,
        evidence=p["evidence"],
        complete=complete,
        scope=p["scope"],
        scored=report["pack_sha256"],
        registration=report["registration"],
        seed=report["seed"],
        round=report["round"],
        randomness=report["randomness"],
        draws=report["draws"],
        settings=len(report["rows"]),
        choice=dict(
            sha256=ev.digest(choice),
            selected=choice["selected"],
            digests=choice["digests"],
            passes_all=choice["passes_all"],
            first_failure=choice["first_failure"],
            development=choice["development"],
            development2=choice["development2"],
        ),
        primary_simulation_pass=None,
        historical_simulation_pass=None,
        selected=first,
        previous=second,
        selected_minus_previous=tables(report, versus, paths.FINAL, paths.BASE),
        swap_share=dict(selected=swap_share(first), previous=swap_share(second)),
        supplements=dict(
            coin=coin(report),
            error_matched_K10=matched(report),
            unit_capital_200=unit(report),
            deep=deep(far),
            deep_settings=[s["label"] for s in choice["deep"]],
            out_of_family=beyond,
            missing=missing,
        ),
        scalar_checks=report["scalar_checks"],
    )
    if complete:
        mine = requirements(chosen, p["extra_groups"])
        out.update(
            primary_simulation_pass=mine["primary_simulation_pass"],
            historical_simulation_pass=mine["historical_simulation_pass"],
            requirements=mine,
            previous_requirements=requirements(usual, p["extra_groups"]),
        )
    return out


def spot_checks(report: Row) -> int:
    """Draw the registered sample of settings again, one after another, and compare."""
    p = report["protocol"]
    rows = ev.analyze(report, paths.FINAL)["rows"]
    chosen = {
        max(
            (i for i, r in enumerate(rows) if r["layout"] == layout),
            key=lambda i: rows[i]["metrics"][PRIOR]["upper"],
        )
        for layout in {r["layout"] for r in rows}
    }
    guards = [i for i, r in enumerate(rows) if r["layout"] == "whole_round_bootstrap"]
    if guards:
        chosen.add(min(guards, key=lambda i: rows[i]["paired"][PRIOR][paths.K10]["lower"]))
    for j in range(p["spot_check"]["sample"]):
        pick = sha256(f"{report['seed']}/spot-check/{j}".encode("ascii")).digest()
        chosen.add(int.from_bytes(pick, "big") % len(rows))
    draws = 0
    for i in sorted(chosen):
        again = paths.cell(p["cells"][i], seed=report["seed"], **ev.settings(p))
        if ev.digest(again) != ev.digest(report["rows"][i]):
            raise ArithmeticError("replication failed for " + slack_summary.label(again))
        draws += again["reps"]
        print("Matched", slack_summary.label(again), flush=True)
    return draws


def verdict(result: Row) -> int:
    """Zero unless a requirement that was evaluated fails."""
    flags = (result["primary_simulation_pass"], result["historical_simulation_pass"])
    return EXIT_REQUIREMENT if False in flags else 0


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial", choices=paths.TRIALS)
    cli.add_argument("--dir", type=Path, default=ev.HERE)
    cli.add_argument("--verify", action="store_true")
    cli.add_argument("--spot-check", action="store_true")
    cli.add_argument("--allow-missing", action="store_true")
    a = cli.parse_args(argv)
    mode = a.trial or "scored"
    try:
        report = ev.unpack(ev.located(a.dir, mode, "scored", "pack"))
        ev.chain(ev.check(report), a.dir)
        far_path = ev.located(a.dir, mode, "deep", "pack")
        far = ev.unpack(far_path) if far_path.exists() else None
        suite_path = a.dir / ("apex_oof_smoke.json.gz" if a.trial else "apex_oof.json.gz")
        suite: Any = ev.unpack(suite_path) if suite_path.exists() else None
        result = summary(report, far, suite, allow_missing=a.allow_missing)
        out = ev.located(a.dir, mode, "scored", "results")
        if a.verify:
            if ev.digest(result) != ev.digest(read(out)):
                raise ValueError("stored summary differs")
        else:
            write(out, result)
        print("Summarized", result["scored"])
        if result["supplements"]["missing"]:
            print("Missing supplements:", ", ".join(result["supplements"]["missing"]))
        if a.spot_check:
            print(spot_checks(report), "replications matched")
    except (KeyError, ValueError, TypeError, ArithmeticError, ImportError, OSError) as exc:
        print(f"Failed. {exc}", file=sys.stderr)
        return EXIT_CHECK
    print(
        "Primary requirement:",
        result["primary_simulation_pass"],
        "Historical requirement:",
        result["historical_simulation_pass"],
    )
    return verdict(result)


if __name__ == "__main__":
    raise SystemExit(main())
