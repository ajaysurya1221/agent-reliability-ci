"""Audit of the experimental design and engineering of the near-margin study.

Run python -B -m bench.apex_review_design --out NEW.json in the validator environment with
one thread. --quick shrinks the two simulated sections for tests, --only runs chosen
sections and --join merges such partial receipts. The sections lock, source and packs read
stored files with the standard library and take about a second. A full run takes about
three minutes on one core. Research only: it changes no policy, lock or registration.
The scored pack is read to compare and never to choose anything. Streams are seeded from
SHA-256 of names under apex-review/1/design.

The policy under review is bench.slack_stop and the comparator is the agentstats 0.14.0
gate at ten runs per arm (K10). Gaps are ARCI minus K10 in percentage points of correct
decisions. A positive gap favours ARCI.

Sections.

lock. Counts of the integers stored per design in bench/slack_stop_lock.json: the stake
profile, the retirement cutoffs and the shared corrections. A probe varies one retirement
feature at a time through the scalar encoder and records which of the 39 correction
blocks and whether the cutoff stratum respond to the baseline pass rate.

source. File and line of every statement the review relies on: the benchmark swap size
inside the policy, the same size inside the three benchmark generators, the pass-rate
bins, the K10 outcomes used in fitting, the training roster and the selection rule. Each
statement is found by exact text, so a changed source makes the section fail.

packs. For each of the 144 historical settings, the development and the scored gap are
rebuilt from the stored decision tables, with standard errors and the registered
simultaneous lower bound. The section then prices the selection rule: what the
development tolerance of -0.60 points could and could not say about a -1 point guard
judged at 300,000 draws, the development sample a real screen needs, and the settings a
rule "development lower bound above -0.45" would leave undecided.

laws. The training roster of the policy against the 1,084 scored settings, by key and by
law parameter, with the campaigns drawn at each fitting stage.

panels. The baseline pass rate of each historical panel and the bin it falls in at each
retirement look under the benchmark's two ways of resampling. Bayes accuracy of naming the
panel from the bins measures how far the bins identify the panel.

outside. Fresh campaigns on laws outside the training roster, built from the two primary
panels at 100 tasks and two points and at 200 tasks and three points with independent task
draws. A balanced swap of half and of double the benchmark size, a swap on stable tasks
chosen at random per campaign, and a swap whose tasks each flip with probability 3/4 in
every round, each followed by independent thinning to a mean loss of half the margin. The
matching in-family settings (no swap, and the benchmark swap) run on the same harness.
The same laws at a loss of exactly the margin give the cost and both error rates where
neither direction is correct. Every flip is independent across tasks, so the conditional
guarantee applies to each of these laws.

recorded. Results of commands that this module cannot rerun: the full test suite, the
validator selection, the native receipt, the small-suite archive, the public rule switch,
the frozen files, the report digests and the pinned panel objects. They were run once on
the Linux review host and are copied here as written.
"""

from __future__ import annotations

import argparse
import gzip
import json
from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Sequence
from fractions import Fraction
from hashlib import sha256
from importlib import import_module
from itertools import product
from math import ceil, log, sqrt
from pathlib import Path
from statistics import NormalDist, fmean, pstdev
from typing import Any, NamedTuple

from bench.edge_stop_features import FEATURES, GROUPS, NAMES, NOISE, PARAMETERS, TERMS, single
from bench.slack_stop_model import HORIZON, LOOKS

Row = dict[str, Any]

VERSION = "apex-review-design/1"
DOMAIN = "apex-review/1/design"
SCOPE = (
    "Research only. A review of one frozen offline policy and of the study that selected "
    "it. Rates are Monte Carlo estimates conditional on the stated laws and panels. Nothing "
    "here is a registration, a confirmation or a release decision."
)
HERE = Path(__file__).parent
ROOT = HERE.parent
DEV = HERE / "slack_development.json.gz"
SCORED = HERE / "slack_scored.json.gz"
LOCK = HERE / "slack_stop_lock.json"
SECTIONS = ("lock", "source", "packs", "laws", "panels", "outside", "recorded")
STORED = ("lock", "source", "packs")
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ORDER = ("BLOCK", "INC", "PASS")
KEYS = ("stage", "source", "n", "m", "shape", "layout")
NORMAL = NormalDist()
BATCH = 2000

# The tolerance of the previous selector (bench/slack_select.py) and the scored guard,
# then the limit, reach and second stage of the new rule (bench/APEX_PROTOCOL.md).
TOLERANCE = Fraction(-6, 1000)
GUARD = Fraction(-1, 100)
LIMIT = Fraction(-45, 10000)
REACH = Fraction(60, 10000)
SECOND_STAGE = 700_000
TRUE_GAPS = (-30, -45, -50, -55, -60, -65, -70, -75, -80, -90, -100)

# Stake integers varied by the sizing survey (the bounds of bench.slack_stop_search.seek).
SEARCHED = (
    "opening",
    "opening_block",
    "early",
    "early_swap",
    "strength",
    "block",
    "swap",
    "ramp",
    "shift",
    "shrink",
    "prior",
    "kelly",
    "cap",
    "plateau",
    "early_block",
    "stable",
    "extra",
)
RATE_CUTS = (72, 76, 77, 78, 79, 80, 82, 85)
SPLIT = 79

OUTSIDE = (("oa-tool", 100, 2), ("an-tool", 100, 2), ("oa-tool", 200, 3), ("an-tool", 200, 3))
FAMILY = ("plain", "family")
LAWS = (*FAMILY, "half", "double", "random", "flip", "random_flip")
LOSSES = ("half", "margin")
STRESS_SHAPE = {
    ("plain", "half"): "half_m",
    ("family", "half"): "swap_half_m",
    ("plain", "margin"): "uniform_m",
    ("family", "margin"): "swap_plus_m",
}
FLIP = Fraction(3, 4)
EARLIER = (
    ("night_scored.json.gz", "night_best"),
    ("next_scored.json.gz", "next_best"),
    ("edge_scored.json.gz", "edge_predict"),
    ("combined_scored.json.gz", "combined"),
    ("slack_scored.json.gz", "slack"),
)


class Plan(NamedTuple):
    outside: int
    panels: int
    designs: int


FULL = Plan(outside=20_000, panels=20_000, designs=len(OUTSIDE))
QUICK = Plan(outside=300, panels=400, designs=2)


def pct(x: float | Fraction, places: int = 4) -> float:
    """A fraction as percentage points, rounded for storage."""
    return round(100 * float(x), places)


def label(r: Row) -> str:
    return "/".join(str(r[k]) for k in KEYS)


def unpack(path: Path) -> Row:
    return json.loads(gzip.decompress(path.read_bytes()))


def generator(*parts: object) -> Any:
    """A PCG64 stream named under this module's domain."""
    np = import_module("numpy")
    name = "/".join([DOMAIN, *(str(p) for p in parts)])
    seed = int.from_bytes(sha256(name.encode()).digest(), "big")
    return np.random.Generator(np.random.PCG64(seed))


# ---------------------------------------------------------------------------- lock


def responds(field: str) -> tuple[list[int], bool]:
    """Correction blocks and whether the stratum change when one feature alone moves."""
    at = NAMES.index(field)
    blocks: set[int] = set()
    stratum = False
    # A few fixed prefixes around which the probed feature sweeps its range.
    bases = [
        [150, 160, mode, 3, 9, 40, 2, 90, 30, 1, 2, 5, 1, 1, 0, 20, 30, 78, 12]
        for mode in (0, 1, 2, 3)
    ]
    for base, t in product(bases, LOOKS):
        if len(base) != FEATURES:
            raise ValueError("unexpected feature count")
        seen: list[tuple[int, tuple[int, ...]]] = []
        for value in range(-40, 330):
            fields = list(base)
            fields[at] = value
            code = single(tuple(fields), t)
            seen.append((int(code.group), tuple(int(x) % 100 for x in code.effects)))
        stratum |= len({g for g, _ in seen}) > 1
        blocks |= {j for j in range(TERMS) if len({e[j] for _, e in seen}) > 1}
    return sorted(blocks), stratum


def lock_section(plan: Plan, say: Callable[[str], None]) -> Row:
    doc = json.loads(LOCK.read_bytes())
    blocks, stratum = responds("baseline_successes")
    regime, regime_stratum = responds("mode")
    designs: Row = {}
    for n, m in DESIGNS:
        row = doc["profiles"][f"{n}:{m}"]
        cuts = [z for look in row["cuts"] for z in look]
        effects: list[int] = row["effects"]
        if len(cuts) != len(LOOKS) * GROUPS or len(effects) != PARAMETERS:
            raise ValueError("unexpected lock shape")
        if set(SEARCHED) - set(row["rule"]):
            raise ValueError("unexpected stake profile")
        rate = [z for j in blocks for z in effects[100 * j : 100 * j + 100]]
        swap = [z for j in regime for z in effects[100 * j : 100 * j + 100]]
        designs[f"{n}:{m}"] = dict(
            stake_integers=len(row["rule"]),
            stake_integers_searched=len(SEARCHED),
            cutoffs=len(cuts),
            cutoffs_closed=sum(z == -1 for z in cuts),
            cutoffs_distinct=len(set(cuts)),
            corrections=len(effects),
            corrections_nonzero=sum(z != 0 for z in effects),
            corrections_largest=max(abs(z) for z in effects),
            corrections_in_pass_rate_blocks=len(rate),
            corrections_nonzero_in_pass_rate_blocks=sum(z != 0 for z in rate),
            corrections_nonzero_in_swap_regime_blocks=sum(z != 0 for z in swap),
            integers=len(row["rule"]) + len(cuts) + len(effects),
            integers_fitted=len(SEARCHED) + len(cuts) + len(effects),
        )
    say("lock: counted")
    return dict(
        looks=list(LOOKS),
        strata=GROUPS,
        correction_blocks=TERMS,
        pass_rate_blocks=blocks,
        pass_rate_splits_strata=stratum,
        swap_regime_blocks=regime,
        swap_regime_splits_strata=regime_stratum,
        pass_rate_cuts=list(RATE_CUTS),
        pass_rate_stratum_split=SPLIT,
        designs=designs,
        integers=sum(d["integers"] for d in designs.values()),
        integers_fitted=sum(d["integers_fitted"] for d in designs.values()),
        corrections_nonzero=sum(d["corrections_nonzero"] for d in designs.values()),
        refit=doc["development"]["refit"],
        fit=doc["development"]["fit"],
    )


# -------------------------------------------------------------------------- source

EVIDENCE: tuple[tuple[str, str, str], ...] = (
    ("swap_size_in_policy", "bench/slack_stop_model.py", "k = 2 * m * n // 100"),
    (
        "swap_size_in_policy",
        "bench/slack_stop_model.py",
        "level = choose((gain >= k - 1) & (loss >= k - 1) & (c >= 2 * k), 3, 0)",
    ),
    ("swap_size_in_policy", "bench/slack_stop_model.py", "level = choose(c >= 2 * k, 3, 0)"),
    (
        "swap_size_in_policy",
        "bench/slack_stop_model.py",
        "balanced = (gminus >= k - 1) & (2 * gplus >= k - 1)",
    ),
    ("swap_size_in_policy", "bench/slack_stop_model.py", "k = 2 * n * m // 100"),
    (
        "swap_size_in_policy",
        "bench/slack_stop_model.py",
        "strength = choose(100 * (loss + gain) >= 4 * n * m + 3 * n, 210, 151)",
    ),
    (
        "swap_size_in_policy",
        "bench/slack_stop_model.py",
        "raw = minimum(215, strength * k // maximum(amount, 1))",
    ),
    (
        "swap_regime_uses",
        "bench/slack_stop_model.py",
        "mode = choose(kind == 0, 0, choose(balanced, 2, choose(kind == 3, 1, 3)))",
    ),
    ("swap_regime_uses", "bench/slack_stop_model.py", "kind = choose(balanced, 4, kind)"),
    (
        "swap_regime_uses",
        "bench/slack_stop_model.py",
        "return choose(obs.kind > 0, c.early_swap, c.early) + c.early_block * int(sign < 0)",
    ),
    ("swap_regime_uses", "bench/slack_stop_model.py", "+ choose(obs.mode > 0, c.swap, 0)"),
    (
        "swap_regime_uses",
        "bench/slack_stop_model.py",
        "return maximum(2, minimum(a, choose(obs.mode > 0, c.plateau, c.cap)))",
    ),
    ("swap_regime_uses", "bench/slack_stop_state.py", "self.observation = obs = observed("),
    ("swap_regime_uses", "bench/slack_stop_state.py", "mu, v = first_adjustment("),
    ("swap_regime_uses", "bench/slack_stop_paths.py", "obs = observed("),
    (
        "swap_regime_uses",
        "bench/slack_stop_paths.py",
        "pred[:, 0], pred[:, 1] = first_adjustment(",
    ),
    (
        "swap_size_in_benchmark",
        "bench/night_stress.py",
        'swaps = 2 * d.margin * d.tasks if shape.startswith("swap_") else Fraction(0)',
    ),
    ("swap_size_in_benchmark", "bench/v21_worlds.py", "k = 2 * d.tasks * d.points // 100"),
    (
        "swap_size_in_benchmark",
        "bench/centered_worlds.py",
        'k = d.points * n // 100 * (1 if shape == "conc_det_m" else 2)',
    ),
    ("pass_rate_feature", "bench/slack_stop_model.py", "successes // (f * t),"),
    (
        "pass_rate_feature",
        "bench/edge_stop_features.py",
        "cell = 2 * (2 * signal + (z < a)) + (passed < 79)",
    ),
    (
        "pass_rate_feature",
        "bench/edge_stop_features.py",
        "rate = bucket(passed, (72, 76, 77, 78, 79, 80, 82, 85))",
    ),
    ("pass_rate_feature", "bench/edge_stop_features.py", "10 * cohort + rate,"),
    ("pass_rate_feature", "bench/edge_stop_features.py", "10 * rate + volatile,"),
    ("pass_rate_feature", "bench/edge_stop_features.py", "10 * rate + period,"),
    ("pass_rate_feature", "bench/edge_stop_features.py", "10 * rate + noise,"),
    ("pass_rate_feature", "bench/edge_stop_features.py", "10 * drift + rate,"),
    ("k10_in_fitting", "bench/slack_stop_calibrate.py", "from bench.night_k10 import score"),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "old[sl] = score(design(data[0]), a, b, gate()).verdict == truth[sl]",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "k10 = np.add.reduceat(old, starts) / counts",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "ref = np.where(real, np.minimum(0.998, k10 + 0.003), 0)",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "shortage = np.maximum(0, ref - rate)",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "+ 0.5 * risk * shortage @ shortage",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "benefit = ((weights + risk * shortage) / counts)[group].astype(np.float32)",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "risk, fee, reg, tau, iters = 450.0, 0.38, 0.000030, 2.3, 105",
    ),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "risk, fee, reg, tau, iters = 1200.0, 0.2, 0.0000025, 2.8, 85",
    ),
    ("k10_in_fitting", "bench/slack_stop_calibrate.py", "REFIT = ((100, 2), (200, 3))"),
    (
        "k10_in_fitting",
        "bench/slack_stop_calibrate.py",
        "FIELDS = (2, 5, 6, 13, 22, 16, 21, 14, 25, 10, 4)",
    ),
    (
        "k10_in_selection",
        "bench/slack_select.py",
        'gap = metrics["accuracy"] - r["metrics"]["K10"]["accuracy"]',
    ),
    ("training_roster", "bench/slack_stop_draw.py", "rows = cells(s.historical, s.independent)"),
    (
        "training_roster",
        "bench/slack_stop_draw.py",
        'data = rows + grid({"cells": rows}, s.stress)',
    ),
    (
        "training_roster",
        "bench/slack_stop_search.py",
        'rows = [r for r in plan(n, m, definition) if r["target"] and r["layout"] != '
        '"independent"]',
    ),
    (
        "training_roster",
        "bench/slack_stop_search.py",
        'objective = p["stress"] + 0.28 * mean + 0.08 * unchanged',
    ),
    (
        "training_labels",
        "bench/slack_stop_fit.py",
        'real = np.array([j.stage in ("primary", "challenge", "transfer") for j in b.cells])',
    ),
    (
        "training_labels",
        "bench/slack_stop_fit.py",
        'special = real & np.array([j.shape in ("identical", "swap50") for j in b.cells])',
    ),
    (
        "training_labels",
        "bench/slack_stop_fit.py",
        "reward = (credit * weight)[b.group] * (b.path.verdict == b.truth)",
    ),
    (
        "training_labels",
        "bench/slack_stop_calibrate.py",
        "for i in (0, 6, 24, 26, 28, 36, 29, 31):",
    ),
    ("training_labels", "bench/slack_stop_calibrate.py", 'rows[i]["reps"] = 11200'),
    (
        "training_labels",
        "bench/slack_stop_train.py",
        "# Refined with a second sizing survey that emphasized the weakest",
    ),
    (
        "selection_rule",
        "bench/slack_select.py",
        "deficit = sum(max(0.0, -0.006 - x) for x in historical)",
    ),
    (
        "selection_rule",
        "bench/slack_select.py",
        "utility = near + 0.30 * ordinary - 0.30 * deficit - max(0.0, -0.006 - worst)",
    ),
    ("selection_rule", "bench/slack_select.py", 'min(0.0, 19.75 - record["peak"]),'),
    ("guard", "bench/night_eval_stats.py", "NI = 0.01"),
    (
        "guard",
        "bench/slack_summary.py",
        'label(r) for r in historical if r["paired"][FINAL]["K10"]["lower"] <= -0.01',
    ),
)
TRAINING_FILES = (
    "bench/slack_stop_draw.py",
    "bench/slack_stop_search.py",
    "bench/slack_stop_train.py",
    "bench/slack_stop_fit.py",
    "bench/slack_stop_calibrate.py",
)


def lines(ref: str) -> list[str]:
    return (ROOT / ref).read_text(encoding="utf-8").splitlines()


def source_section(plan: Plan, say: Callable[[str], None]) -> Row:
    found: dict[str, list[Row]] = {}
    for role, ref, text in EVIDENCE:
        hits = [i for i, line in enumerate(lines(ref), 1) if line.strip() == text]
        if len(hits) != 1:
            raise ValueError(f"expected one line {text!r} in {ref}")
        found.setdefault(role, []).append(dict(file=ref, line=hits[0], text=text))
    mentions = {
        ref: [i for i, line in enumerate(lines(ref), 1) if "k10" in line.lower()]
        for ref in TRAINING_FILES
    }
    say("source: located")
    return dict(
        statements=found,
        counts={role: len(rows) for role, rows in found.items()},
        k10_lines_in_training_files=mentions,
        training_files_naming_k10=sum(bool(v) for v in mentions.values()),
    )


# --------------------------------------------------------------------------- packs


def counts(row: Row, name: str) -> tuple[int, int, int]:
    """Draws, decisions only ARCI got right and decisions only K10 got right."""
    key = ORDER[row["target"] + 1]
    both = row["joint"][name]["K10"][4 * (row["target"] + 1)]
    return row["reps"], row["methods"][name][key] - both, row["methods"]["K10"][key] - both


def variance(n: int, wins: int, losses: int) -> float:
    """Unbiased variance of one paired difference in {-1, 0, 1}."""
    return (n * (wins + losses) - (wins - losses) ** 2) / (n * (n - 1))


def half_width(v: float, n: int, delta: float) -> float:
    """Half-width of the registered paired bound: the better of two, each at delta/2."""
    alpha = delta / 2
    t = log(2 / alpha)
    bernstein = sqrt(2 * v * t / n) + 14 * t / (3 * (n - 1))
    return min(bernstein, sqrt(2 * log(1 / alpha) / n))


def measure(row: Row, name: str, delta: float) -> Row:
    n, wins, losses = counts(row, name)
    v = variance(n, wins, losses)
    gap = (wins - losses) / n
    stored = row["paired"][name]["K10"]
    lower = max(-1.0, gap - half_width(v, n, delta))
    if (stored["wins"], stored["losses"]) != (wins, losses) or abs(stored["lower"] - lower) > 1e-12:
        raise ValueError("stored contrast differs from the decision table")
    return dict(
        draws=n,
        wins=wins,
        losses=losses,
        gap=pct(gap),
        se=pct(sqrt(v / n)),
        lower=pct(lower),
        variance=round(v, 6),
    )


def raw(row: Row, name: str) -> tuple[float, float, float]:
    """Unrounded gap, variance and standard error."""
    n, wins, losses = counts(row, name)
    v = variance(n, wins, losses)
    return (wins - losses) / n, v, sqrt(v / n)


def draws_to_separate(v: float, low: float, high: float, z: float, power: float) -> int:
    """Draws for a one-sided test of 'gap <= low' to reach the power at 'gap = high'."""
    return ceil(v * ((z + NORMAL.inv_cdf(power)) / (high - low)) ** 2)


def selection(dev: Row, scored: Row, failed: Sequence[str]) -> Row:
    """Rerun the registered selector and price the alternatives on the failed setting."""
    chooser = import_module("bench.slack_select")
    choice = chooser.select(dev)
    if choice != scored["protocol"]["choice"]:
        raise ValueError("the selector no longer reproduces the registered choice")
    names = sorted(dev["protocol"]["candidates"])
    keys = [f"{n}:{m}" for n, m in DESIGNS]
    maps = [dict(zip(keys, v, strict=True)) for v in product(names, repeat=len(keys))]
    records = [chooser.evaluate(dev["rows"], selected) for selected in maps]
    ranked = sorted(records, key=chooser.priority, reverse=True)
    by_first: Row = {}
    for name in names:
        best = next(r for r in ranked if r["selected"]["100:2"] == name)
        by_first[name] = dict(
            rank=ranked.index(best) + 1,
            near_margin_gap=pct(best["stress"]),
            historical_gap=pct(best["historical"]),
            worst_setting=pct(best["worst_cell"]),
            guard_deficit=pct(best["guard_deficit"]),
            peak_cost=round(best["peak"], 4),
            utility=pct(best["utility"]),
            selected=best["selected"],
        )
    others: Row = {}
    for r in dev["rows"]:
        if label(r) in failed:
            others[label(r)] = {
                name: dict(gap=pct(raw(r, name)[0]), se=pct(raw(r, name)[2])) for name in names
            }
    return dict(
        maps=len(maps),
        selected=choice["selected"],
        near_margin_gap=pct(choice["stress"]),
        historical_gap=pct(choice["historical"]),
        weakest_endpoint=pct(choice["weakest_endpoint"]),
        worst_setting=pct(choice["worst_cell"]),
        guard_deficit=pct(choice["guard_deficit"]),
        peak_cost=round(choice["peak"], 4),
        utility=pct(choice["utility"]),
        tolerance=pct(TOLERANCE),
        # One point of worst-setting shortfall costs this many points of the pooled lead.
        exchange_rate=1.3,
        hard_requirements=["peak cost", "near-margin gap", "weakest endpoint"],
        best_map_by_candidate_at_100_2=by_first,
        candidates_on_failed_setting=others,
    )


def near_margin(dev: Row, scored: Row) -> Row:
    """Pooled gaps on the 432 alternatives in both packs, and the mix at which they cancel."""
    out: Row = {}
    for phase, doc, name in (("development", dev, "slack_stop"), ("scored", scored, "slack")):
        total: Counter[str] = Counter()
        for r in doc["rows"]:
            if r["study"] != "stress" or r["target"] is None:
                continue
            n, wins, losses = counts(r, name)
            for group in ("all", "with_swap" if r["shape"].startswith("swap_") else "no_swap"):
                total[group + "/draws"] += n
                total[group + "/net"] += wins - losses
                total[group + "/settings"] += 1
        out[phase] = {
            group: dict(
                settings=total[group + "/settings"],
                draws=total[group + "/draws"],
                net_correct=total[group + "/net"],
                gap=pct(Fraction(total[group + "/net"], total[group + "/draws"])),
            )
            for group in ("all", "with_swap", "no_swap")
        }
    swap, plain = (out["scored"][g]["gap"] for g in ("with_swap", "no_swap"))
    out["share_of_swap_settings_at_which_the_lead_vanishes"] = round(
        100 * -plain / (swap - plain), 2
    )
    return out


def history(setting: str) -> list[Row]:
    """The same setting in the scored packs of the earlier studies, oldest first."""
    out: list[Row] = []
    for pack, name in EARLIER:
        doc = unpack(HERE / pack)
        row = next(r for r in doc["rows"] if label(r) == setting)
        n, wins, losses = counts(row, name)
        hist = row["methods"][name]["launch_hist"]
        out.append(
            dict(
                pack=pack,
                method=name,
                draws=n,
                gap=pct(Fraction(wins - losses, n)),
                se=pct(sqrt(variance(n, wins, losses) / n)),
                stored_lower=pct(row["paired"][name]["K10"]["lower"]),
                mean_launches=round(sum(i * c for i, c in enumerate(hist)) / n, 3),
            )
        )
    return out


def packs_section(plan: Plan, say: Callable[[str], None]) -> Row:
    dev, scored = unpack(DEV), unpack(SCORED)
    da = dev["protocol"]["allocation"]["per_test"]["power"]
    sa = scored["protocol"]["allocation"]["per_test"]["power"]
    pairs = [
        (d, s)
        for d, s in zip(dev["rows"], scored["rows"], strict=True)
        if d["layout"] == "whole_round_bootstrap"
    ]
    if len(pairs) != 144 or any(label(d) != label(s) for d, s in pairs):
        raise ValueError("expected the 144 historical settings in one order")
    big = pairs[0][1]["reps"]
    small = pairs[0][0]["reps"]
    z95 = NORMAL.inv_cdf(0.95)
    zall = NORMAL.inv_cdf(1 - 0.05 / len(pairs))
    guard, limit, tolerance = float(GUARD), float(LIMIT), float(TOLERANCE)
    cells: list[Row] = []
    miss: list[float] = []
    rule: dict[str, list[Row]] = dict(one_sided_95=[], bonferroni_144=[], registered_bound=[])
    near: Counter[str] = Counter()
    for d, s in pairs:
        dg, dv, dse = raw(d, "slack_stop")
        sg, sv, sse = raw(s, "slack")
        # What the development draws alone predicted for the scored guard: the scored
        # estimate is taken as normal around the development estimate, with the variance
        # of both, and misses when it falls below the guard plus its own half-width.
        clear = guard + half_width(dv, big, sa)
        spread = sqrt(dse**2 + dv / big)
        chance = NORMAL.cdf((clear - dg) / spread) if spread else float(dg <= clear)
        miss.append(chance)
        shift = (sg - dg) / sqrt(dse**2 + sse**2) if dse or sse else 0.0
        row: Row = dict(
            setting=label(d),
            development=measure(d, "slack_stop", da),
            scored=measure(s, "slack", sa),
            scored_half_width=pct(half_width(sv, big, sa)),
            shift_in_se=round(shift, 3),
            predicted_miss=round(chance, 4),
        )
        cells.append(row)
        bounds = dict(
            one_sided_95=dg - z95 * dse,
            bonferroni_144=dg - zall * dse,
            registered_bound=max(-1.0, dg - half_width(dv, small, da)),
        )
        for name, z in (("one_sided_95", z95), ("bonferroni_144", zall)):
            bound = bounds[name]
            near[name] += int(limit - float(REACH) < bound < limit + float(REACH))
            if bound > limit:
                continue
            needed = ceil(dv * (z / (dg - limit)) ** 2) if dg > limit else None
            rule[name].append(
                dict(
                    setting=label(d),
                    development_gap=pct(dg),
                    development_se=pct(dse),
                    development_lower=pct(bound),
                    estimate_below_limit=dg <= limit,
                    draws_for_this_estimate=needed,
                    within_second_stage=needed is not None and needed <= SECOND_STAGE,
                    scored_gap=pct(sg),
                    scored_lower=row["scored"]["lower"],
                )
            )
        if bounds["registered_bound"] <= limit:
            rule["registered_bound"].append(dict(setting=label(d)))
    failed = [c for c in cells if c["scored"]["lower"] <= pct(GUARD)]
    if len(failed) != 1:
        raise ValueError("expected one missed guard")
    worst = failed[0]
    wd, ws = next((d, s) for d, s in pairs if label(d) == worst["setting"])
    dg, dv, dse = raw(wd, "slack_stop")
    sg, sv, sse = raw(ws, "slack")
    clear = guard + half_width(sv, big, sa)
    both = sqrt(dse**2 + sse**2)
    curve = [
        dict(
            true_gap=g / 100,
            development_accepts=round(1 - NORMAL.cdf((tolerance - g / 10000) / dse), 4),
            scored_clears=round(1 - NORMAL.cdf((clear - g / 10000) / sse), 4),
        )
        for g in TRUE_GAPS
    ]
    widest = max(pairs, key=lambda p: raw(p[0], "slack_stop")[1])
    # The scored estimate each setting needs, predicted from its development variance.
    edges = [guard + half_width(raw(d, "slack_stop")[1], big, sa) for d, _ in pairs]
    need: Row = {}
    for name, (d, s) in (("missed_setting", (wd, ws)), ("most_variable_setting", widest)):
        v = raw(d, "slack_stop")[1]
        edge = guard + half_width(raw(s, "slack")[1], big, sa)
        need[name] = dict(
            setting=label(d),
            variance=round(v, 6),
            clearing_estimate=pct(edge),
            # A point estimate at the tolerance that is 95% sure to sit above the edge.
            point_tolerance_draws=ceil(v * (z95 / (tolerance - edge)) ** 2)
            if tolerance > edge
            else None,
            screen_one_setting_draws=draws_to_separate(v, edge, limit, z95, 0.8),
            screen_144_settings_draws=draws_to_separate(v, edge, limit, zall, 0.8),
            screen_144_settings_power_90_draws=draws_to_separate(v, edge, limit, zall, 0.9),
        )
    changes = [c["scored"]["gap"] - c["development"]["gap"] for c in cells]
    expected = sqrt(fmean(c["scored"]["se"] ** 2 + c["development"]["se"] ** 2 for c in cells))
    order = sorted(range(len(cells)), key=lambda i: -miss[i])
    # A shift in standard errors means little when development saw almost no disagreement.
    steady = [c for c in cells if c["development"]["wins"] + c["development"]["losses"] >= 30]
    say("packs: rebuilt 144 historical contrasts twice")
    return dict(
        draws=dict(development=small, scored=big),
        per_test_alpha_power=dict(
            development=round(da * 1e9, 3), scored=round(sa * 1e9, 3), unit="1e-9"
        ),
        cells=cells,
        agreement=dict(
            settings=len(cells),
            stored_contrasts_reproduced=2 * len(cells),
            development_negative=sum(
                c["development"]["wins"] < c["development"]["losses"] for c in cells
            ),
            scored_negative=sum(c["scored"]["wins"] < c["scored"]["losses"] for c in cells),
            development_mean=round(fmean(c["development"]["gap"] for c in cells), 4),
            scored_mean=round(fmean(c["scored"]["gap"] for c in cells), 4),
            change_mean=round(fmean(changes), 4),
            change_sd=round(pstdev(changes), 4),
            change_sd_from_standard_errors=round(expected, 4),
            shifts_checked=len(steady),
            shifts_beyond_two_se=sum(abs(c["shift_in_se"]) > 2 for c in steady),
            largest_shift_in_se=max(abs(c["shift_in_se"]) for c in steady),
            development_se_mean=round(fmean(c["development"]["se"] for c in cells), 4),
            development_se_largest=max(c["development"]["se"] for c in cells),
            scored_half_width_largest=max(c["scored_half_width"] for c in cells),
        ),
        near_margin=near_margin(dev, scored),
        selection=selection(dev, scored, [worst["setting"]]),
        guard=dict(
            guard=pct(GUARD),
            tolerance=pct(TOLERANCE),
            missed=dict(
                setting=worst["setting"],
                development_gap=pct(dg),
                development_se=pct(dse),
                scored_gap=pct(sg),
                scored_se=pct(sse),
                scored_lower=worst["scored"]["lower"],
                scored_half_width=pct(half_width(sv, big, sa)),
                clearing_estimate=pct(clear),
                tolerance_above_clearing=pct(tolerance - clear),
                tolerance_above_clearing_in_development_se=round((tolerance - clear) / dse, 3),
                development_above_tolerance_in_se=round((dg - tolerance) / dse, 3),
                scored_minus_development_in_se=round((sg - dg) / both, 3),
                predicted_miss=worst["predicted_miss"],
            ),
            at_selection=dict(
                expected_misses=round(sum(miss), 4),
                chance_of_any_miss=round(1 - _product(1 - p for p in miss), 4),
                settings_above_one_percent=sum(p > 0.01 for p in miss),
                most_exposed=[
                    dict(setting=cells[i]["setting"], predicted_miss=round(miss[i], 4))
                    for i in order[:5]
                ],
            ),
            earlier_studies=history(worst["setting"]),
            clearing_estimates=dict(
                lowest=pct(min(edges)),
                highest=pct(max(edges)),
                above_tolerance=sum(e > tolerance for e in edges),
                above_limit=sum(e > limit for e in edges),
            ),
            operating_curve=curve,
            development_draws_needed=need,
        ),
        lower_bound_rule=dict(
            limit=pct(LIMIT),
            reach=pct(REACH),
            second_stage_draws=SECOND_STAGE,
            z=dict(one_sided_95=round(z95, 4), bonferroni_144=round(zall, 4)),
            below_limit={k: len(v) for k, v in rule.items()},
            within_reach=dict(near),
            scored_gap_below_limit=sum(raw(s, "slack")[0] <= limit for _, s in pairs),
            floor_of_registered_bound_with_no_variance=pct(-half_width(0.0, small, da)),
            one_sided_95=rule["one_sided_95"],
            bonferroni_144=rule["bonferroni_144"],
        ),
    )


def _product(values: Any) -> float:
    out = 1.0
    for v in values:
        out *= v
    return out


# ---------------------------------------------------------------------------- laws


def laws_section(plan: Plan, say: Callable[[str], None]) -> Row:
    draw = import_module("bench.slack_stop_draw")
    train = import_module("bench.slack_stop_train")
    search = import_module("bench.slack_stop_search")
    scored = unpack(SCORED)["protocol"]["cells"]
    registered = {label(r): r for r in scored}
    alternatives = {k for k, r in registered.items() if r["study"] == "stress" and r["target"]}
    sizes = draw.Sizes("review", 2, 2, 2)
    roster: dict[str, Row] = {}
    designs: Row = {}
    heavy: list[str] = []
    for n, m in DESIGNS:
        rows = draw.plan(n, m, sizes)
        roster |= {label(r): r for r in rows}
        kind = Counter(
            "historical"
            if r["layout"] == "whole_round_bootstrap"
            else "independent"
            if r["layout"] == "independent"
            else "stress"
            for r in rows
        )
        fit, check = train.sizes(n, m)
        survey = sum(bool(r["target"]) and r["layout"] != "independent" for r in rows)
        stages: Row = dict(
            survey=dict(
                settings=survey,
                campaigns=sum(
                    search.SCREEN.historical
                    if r["layout"] == "whole_round_bootstrap"
                    else search.SCREEN.stress
                    for r in rows
                    if r["target"] and r["layout"] != "independent"
                ),
                recorded_command=(n, m) != (100, 2),
            )
        )
        for name, s in (("fit", fit), ("check", check)):
            stages[name] = dict(
                domain=s.domain,
                campaigns=kind["historical"] * s.historical
                + kind["independent"] * s.independent
                + kind["stress"] * s.stress,
            )
        if [n, m] in [list(x) for x in import_module("bench.slack_stop_calibrate").REFIT]:
            # The sizes of bench.slack_stop_calibrate.capture.
            per = (4000, 350, 600) if n == 100 else (2400, 350, 900)
            extra = [0, 6, 24, 26, 28, 36, 29, 31] if n == 100 else []
            heavy += [label(rows[i]) for i in extra]
            stages["refit"] = dict(
                domain="slack-redistribution/1",
                campaigns=kind["historical"] * per[0]
                + kind["independent"] * per[1]
                + kind["stress"] * per[2]
                + len(extra) * (11200 - per[0]),
                settings_with_k10_reference=kind["historical"],
                settings_with_extra_draws=len(extra),
            )
        designs[f"{n}:{m}"] = dict(settings=len(rows), **kind, stages=stages)
    fields = ("swap_pairs", "thinning", "loss", "target")
    differences = sum(
        r.get(f) != roster[k].get(f) for k, r in registered.items() if k in roster for f in fields
    )
    say("laws: compared the training roster with the scored settings")
    return dict(
        scored_settings=len(registered),
        training_settings=len(roster),
        settings_in_both=len(set(roster) & set(registered)),
        scored_alternatives=len(alternatives),
        scored_alternatives_in_training=len(alternatives & set(roster)),
        law_parameter_differences=differences,
        designs=designs,
        refit_settings_with_extra_draws=heavy,
    )


# -------------------------------------------------------------------------- panels


def bins(a: Any, n: int) -> Any:
    """Pass-rate and volatility bins of the baseline prefix at every look, per campaign."""
    np = import_module("numpy")
    f = n // 100
    out = np.empty((len(LOOKS), 2, len(a)), np.int64)
    for i, t in enumerate(LOOKS):
        x = a[:, :t].sum(1, dtype=np.int64)
        passed = x.sum(1) // (f * t)
        unstable = 20 * (x * (t - x)).sum(1) // (f * t * (t - 1))
        out[i, 0] = np.searchsorted(np.asarray(RATE_CUTS), passed, side="left")
        out[i, 1] = np.searchsorted(np.asarray(NOISE), unstable, side="left")
    return out


def baseline(data: Any, layout: str, rng: Any, size: int) -> Any:
    """The baseline arm alone, drawn as the benchmark draws it."""
    np = import_module("numpy")
    width = data.shape[2]
    if layout == "taskwise":
        flat = data.reshape(-1, width)
        idx = rng.integers(len(flat), size=(size, HORIZON, width), dtype=np.int32)
        return flat[idx, np.arange(width)]
    idx = rng.integers(0, len(data), size=(size, HORIZON))
    arm = rng.integers(0, 2, size=(size, HORIZON))
    return data[idx, arm]


def panels_section(plan: Plan, say: Callable[[str], None]) -> Row:
    np = import_module("numpy")
    stress = import_module("bench.night_stress")
    sources = import_module("bench.v21_compare").sources()
    levels = (len(RATE_CUTS) + 1, len(NOISE) + 1)
    rows: list[Row] = []
    tables: dict[tuple[int, str], list[Any]] = {}
    for n, name in product((100, 200), list(sources)):
        if len(sources[name].tasks) < n:
            continue
        data = stress.panel(name, n)
        passes, size = int(data.sum()), int(data.size)
        mean = Fraction(100 * passes, size)
        row: Row = dict(
            panel=name,
            tasks=n,
            recorded_rounds=len(data),
            passes=passes,
            outcomes=size,
            pass_rate=round(float(mean), 4),
            feature_value=mean.numerator // mean.denominator,
            bin=bisect_left(RATE_CUTS, mean.numerator // mean.denominator),
            below_split=mean < SPLIT,
            always_pass=int(data.all((0, 1)).sum()),
            never_pass=int((~data.any((0, 1))).sum()),
            layouts={},
        )
        for layout in ("taskwise", "whole_round_bootstrap"):
            rng = generator("panels", name, n, layout)
            table = np.zeros((len(LOOKS), *levels), np.int64)
            for start in range(0, plan.panels, BATCH):
                code = bins(baseline(data, layout, rng, min(BATCH, plan.panels - start)), n)
                for i in range(len(LOOKS)):
                    np.add.at(table[i], (code[i, 0], code[i, 1]), 1)
            tables.setdefault((n, layout), []).append(table)
            rate = table.sum(2)
            row["layouts"][layout] = dict(
                bin_counts={
                    str(t): rate[i].tolist() for i, t in enumerate(LOOKS) if t in (2, 5, 16)
                },
                modal_bin={str(t): int(rate[i].argmax()) for i, t in enumerate(LOOKS)},
                below_split={
                    str(t): int(rate[i, : bisect_left(RATE_CUTS, SPLIT)].sum())
                    for i, t in enumerate(LOOKS)
                    if t in (2, 5, 16)
                },
            )
        rows.append(row)
        say(f"panels: {name} at {n} tasks")
    naming: Row = {}
    for (n, layout), group in tables.items():
        stack = np.stack(group)
        total = int(stack[:, 0].sum())
        naming[f"{n}/{layout}"] = dict(
            panels=len(group),
            chance=round(100 / len(group), 2),
            by_pass_rate_bin={
                str(t): round(100 * int(stack[:, i].sum(2).max(0).sum()) / total, 2)
                for i, t in enumerate(LOOKS)
            },
            by_pass_rate_and_volatility_bins={
                str(t): round(100 * int(stack[:, i].max(0).sum()) / total, 2)
                for i, t in enumerate(LOOKS)
            },
        )
    return dict(
        draws=plan.panels,
        cuts=list(RATE_CUTS),
        split=SPLIT,
        distinct_bins={
            str(n): len({r["bin"] for r in rows if r["tasks"] == n}) for n in (100, 200)
        },
        panels=rows,
        naming_accuracy=naming,
    )


# ------------------------------------------------------------------------- outside


def thinning(data: Any, m: int, loss: str) -> Fraction:
    """Probability of removing a candidate pass, as bench.night_stress.law sets it."""
    rate = Fraction(int(data.sum()), data.size)
    quarters = 2 if loss == "half" else 4
    return quarters * Fraction(m, 100) / 4 / rate


def draw(data: Any, m: int, law: str, loss: str, rng: Any, size: int) -> tuple[Any, Any]:
    """Independent task draws with a symmetric pair, a swap and independent thinning.

    The first and the last random draw are those of bench.night_stress.draw, so the two
    in-family laws reproduce that function bit for bit from the same generator.
    """
    np = import_module("numpy")
    n = data.shape[2]
    if law not in LAWS or loss not in LOSSES:
        raise ValueError("unknown law")
    flat = data.reshape(-1, n)
    k = 2 * m * n // 100
    pairs = {"plain": 0, "half": k // 2, "double": 2 * k}.get(law, k)
    idx = rng.integers(len(flat), size=(size, HORIZON, n), dtype=np.int32)
    col = np.arange(n)
    old, new = flat[idx, col], flat[idx ^ 1, col]
    pools = (np.flatnonzero(flat.all(0)), False), (np.flatnonzero(~flat.any(0)), True)
    if min(len(pool) for pool, _ in pools) < pairs:
        raise ValueError("insufficient stable tasks")
    row = np.arange(size)[:, None]
    for pool, bit in pools if pairs else ():
        if law.startswith("random"):
            pick = np.argpartition(rng.random((size, len(pool))), pairs - 1, axis=1)[:, :pairs]
            cols = pool[pick]
        else:
            cols = np.broadcast_to(pool[:pairs], (size, pairs))
        if law.endswith("flip"):
            hit = rng.random((size, pairs, HORIZON)) < float(FLIP)
            new[row, :, cols] = np.where(hit, bit, new[row, :, cols])
        else:
            new[row, :, cols] = bit
    thin = thinning(data, m, loss)
    new &= rng.integers(thin.denominator, size=old.shape, dtype=np.int32) >= thin.numerator
    return old, new


def cell(source: str, n: int, m: int, law: str, loss: str, reps: int) -> Row:
    """Both methods on the same fresh campaigns of one law."""
    np = import_module("numpy")
    stress = import_module("bench.night_stress")
    policy = import_module("bench.slack_stop")
    k10 = import_module("bench.night_k10")
    gate = import_module("bench.v21_compare").gate()
    d = import_module("bench.sparse_arrays").Design(source, n, m)
    data = stress.panel(source, n)
    rng = generator("outside", source, n, m, law, loss)
    tally = np.zeros((3, 3), np.int64)
    hist = np.zeros(2 * HORIZON + 2, np.int64)
    old_total = new_total = 0
    for start in range(0, reps, BATCH):
        a, b = draw(data, m, law, loss, rng, min(BATCH, reps - start))
        a.setflags(write=False)
        b.setflags(write=False)
        old_total += int(a.sum())
        new_total += int(b.sum())
        ours, _ = policy.score(d, a, b, 1)
        theirs = k10.score(d, a, b, gate)
        np.add.at(tally, (ours.verdict + 1, theirs.verdict + 1), 1)
        hist += np.bincount(ours.launches.astype(np.int64), minlength=len(hist))
    launches = np.arange(len(hist))
    total = int((hist * launches).sum())
    squares = int((hist * launches**2).sum())
    out: Row = dict(
        source=source,
        n=n,
        m=m,
        law=law,
        loss=loss,
        in_family=law in FAMILY,
        swap_pairs={"plain": 0, "half": m * n // 100, "double": 4 * m * n // 100}.get(
            law, 2 * m * n // 100
        ),
        draws=reps,
        baseline_passes=old_total,
        candidate_passes=new_total,
        mean_loss=pct(Fraction(old_total - new_total, reps * HORIZON * n)),
        arci=dict(zip(ORDER, tally.sum(1).tolist(), strict=True)),
        k10=dict(zip(ORDER, tally.sum(0).tolist(), strict=True)),
        launches=total,
        launches_squared=squares,
        above_20=int(hist[21:].sum()),
        mean_launches=round(total / reps, 3),
        mean_launches_se=round(sqrt(max(0.0, squares / reps - (total / reps) ** 2) / reps), 3),
    )
    if loss == "half":
        both = int(tally[2, 2])
        wins, losses = out["arci"]["PASS"] - both, out["k10"]["PASS"] - both
        out |= dict(
            arci_only=wins,
            k10_only=losses,
            arci_correct=pct(Fraction(out["arci"]["PASS"], reps), 2),
            k10_correct=pct(Fraction(out["k10"]["PASS"], reps), 2),
            gap=pct(Fraction(wins - losses, reps), 2),
            gap_se=pct(sqrt(variance(reps, wins, losses) / reps), 2),
        )
    return out


def stored(scored: Row, r: Row) -> Row | None:
    """The scored-pack setting with the same law, for comparison only."""
    shape = STRESS_SHAPE.get((r["law"], r["loss"]))
    for s in scored["rows"]:
        if shape and label(s).endswith(f"/{r['source']}/{r['n']}/{r['m']}/{shape}/taskwise"):
            n, wins, losses = counts(s, "slack") if s["target"] else (s["reps"], 0, 0)
            mean = sum(i * c for i, c in enumerate(s["methods"]["slack"]["launch_hist"])) / n
            out: Row = dict(setting=label(s), draws=n, mean_launches=round(mean, 3))
            if s["target"]:
                se = sqrt(variance(n, wins, losses) / n + (r["gap_se"] / 100) ** 2)
                out |= dict(
                    gap=pct(Fraction(wins - losses, n), 2),
                    fresh_minus_stored_in_se=round((r["gap"] / 100 - (wins - losses) / n) / se, 2),
                )
            return out
    return None


def outside_section(plan: Plan, say: Callable[[str], None]) -> Row:
    scored = unpack(SCORED)
    rows: list[Row] = []
    for (source, n, m), loss, law in product(OUTSIDE[: plan.designs], LOSSES, LAWS):
        r = cell(source, n, m, law, loss, plan.outside)
        if r["in_family"]:
            r["scored_pack"] = stored(scored, r)
        rows.append(r)
        say(f"outside: {source} {n}:{m} {loss} {law} launches {r['mean_launches']}")
    power = [r for r in rows if r["loss"] == "half"]
    edge = [r for r in rows if r["loss"] == "margin"]
    by_law: Row = {}
    for law in LAWS:
        group = [r for r in power if r["law"] == law]
        over = [r for r in rows if r["law"] == law]
        by_law[law] = dict(
            settings=len(group),
            arci_correct=round(fmean(r["arci_correct"] for r in group), 2),
            k10_correct=round(fmean(r["k10_correct"] for r in group), 2),
            gap=round(fmean(r["gap"] for r in group), 2),
            gap_se=round(sqrt(sum(r["gap_se"] ** 2 for r in group)) / len(group), 2),
            mean_launches=round(fmean(r["mean_launches"] for r in group), 3),
            largest_mean_launches=max(r["mean_launches"] for r in over),
            settings_over_budget=sum(over_budget(r) for r in over),
            settings_with_loss_at_margin=len(over) - len(group),
        )
    limits = {100: (Fraction(1, 40), Fraction(1, 40)), 200: (Fraction(1, 72), Fraction(1, 50))}
    errors: list[Row] = []
    for r in edge:
        for side, limit in zip(("PASS", "BLOCK"), limits[r["n"]], strict=True):
            errors.append(
                dict(
                    source=r["source"],
                    n=r["n"],
                    m=r["m"],
                    law=r["law"],
                    direction=side,
                    arci=r["arci"][side],
                    k10=r["k10"][side],
                    draws=r["draws"],
                    arci_rate=pct(Fraction(r["arci"][side], r["draws"]), 3),
                    k10_rate=pct(Fraction(r["k10"][side], r["draws"]), 3),
                    limit=pct(limit, 3),
                    arci_share_of_limit=round(r["arci"][side] / r["draws"] / float(limit), 3),
                )
            )
    outside = [r for r in rows if not r["in_family"]]
    return dict(
        draws=plan.outside,
        flip_probability=pct(FLIP, 0),
        layout="taskwise",
        settings=len(rows),
        rows=rows,
        by_law=by_law,
        outside_settings=len(outside),
        outside_settings_over_budget=sum(over_budget(r) for r in outside),
        in_family_settings_over_budget=sum(over_budget(r) for r in rows if r["in_family"]),
        largest_outside_mean_launches=max(r["mean_launches"] for r in outside),
        outside_alternatives=sum(r["loss"] == "half" for r in outside),
        outside_alternatives_behind_k10=sum(
            r["loss"] == "half" and r["gap"] < -2 * r["gap_se"] for r in outside
        ),
        outside_alternatives_ahead_of_k10=sum(
            r["loss"] == "half" and r["gap"] > 2 * r["gap_se"] for r in outside
        ),
        boundary_errors=errors,
        largest_arci_share_of_limit=max(e["arci_share_of_limit"] for e in errors),
        largest_arci_error_rate=max(e["arci_rate"] for e in errors),
        largest_k10_error_rate=max(e["k10_rate"] for e in errors),
        k10_error_rates_above_nominal=sum(e["k10_rate"] > 2.5 for e in errors),
    )


def over_budget(r: Row) -> bool:
    """A mean above 20 launches by more than three standard errors."""
    return r["mean_launches"] - 3 * r["mean_launches_se"] > 20


# ------------------------------------------------------------------------ recorded

# Copied from command output on the review host on 16 December 2026: Linux x86_64, four
# cores, Python 3.12.16. Nothing below is recomputed by this module.
SKIPPED_FOR_NUMERICS: dict[str, int] = {
    "tests/unit/centered_bench/test_centered_study.py": 6,
    "tests/unit/combined/test_continuation.py": 4,
    "tests/unit/combined/test_replication.py": 1,
    "tests/unit/edge_predict/test_edge_predict.py": 1,
    "tests/unit/logs/test_oracle_scipy.py": 1,
    "tests/unit/next_choice/test_combined_qualification.py": 4,
    "tests/unit/next_predict/test_predictor.py": 4,
    "tests/unit/night_selection/test_gate.py": 5,
    "tests/unit/night_shrink/test_shrink.py": 4,
    "tests/unit/night_stake/test_stake.py": 5,
    "tests/unit/night_stress/test_diagnostic.py": 2,
    "tests/unit/paired_change/test_incident.py": 2,
    "tests/unit/slack_eval/test_slack_study.py": 1,
    "tests/unit/slack_predict/test_slack_predict.py": 5,
    "tests/unit/slack_selection/test_slack_evidence.py": 1,
    "tests/unit/slack_stake/test_hedge.py": 4,
    "tests/unit/slack_stop/test_batch.py": 4,
    "tests/unit/tuned_bench/test_confirm_arrays.py": 2,
    "tests/unit/tuned_bench/test_fast_validator.py": 3,
    "tests/unit/tuned_bench/test_sparse_arrays.py": 2,
    "tests/unit/tuned_bench/test_sparse_guard.py": 1,
    "tests/unit/tuned_bench/test_sparse_live_replay.py": 2,
    "tests/unit/v8_bench/test_scorecard.py": 9,
    "tests/unit/v8_committed/test_diagnostic.py": 1,
    "tests/unit/v8_incidents/test_incidents.py": 1,
}
RECORDED: Row = dict(
    host=dict(system="Linux x86_64", python="3.12.16", date="2026-12-16"),
    suite=dict(
        command=".venv/bin/python -B -m pytest -q -o addopts= -p no:cacheprovider -rs",
        environment="project environment without NumPy, SciPy or agentstats",
        passed=8835,
        failed=4,
        skipped=175,
        seconds=2603,
        failed_tracked_tests=[
            "tests/unit/planning/test_plan_change.py::test_fx3_late_signal[final-return]",
            "tests/unit/planning/test_plan_change.py::test_fx3_late_signal[last-index-written]",
        ],
        tracked_failures_pass_on_main=True,
        tracked_test_file_differs_from_main=False,
        cause=(
            "The tests raise a signal at the line 'return code' of arci.change.check_change. "
            "This branch moved that line into arci.change._launch_campaign, so the signal is "
            "never raised."
        ),
        failed_in_other_review_files=2,
        skipped_for_numpy_scipy_agentstats_or_validator=130,
        of_which_tracked=sum(SKIPPED_FOR_NUMERICS.values()),
        of_which_new_review_files=55,
        skipped_for_other_reasons=45,
        tracked_files_with_numeric_skips=SKIPPED_FOR_NUMERICS,
    ),
    validator_selection=dict(
        command=(
            ".venv/validator/bin/python -B -m pytest -q -o addopts= --tb=short "
            "-p no:cacheprovider with the selection of bench/SLACK_RESULTS.md, Local checks"
        ),
        passed=301,
        failed=1,
        skipped=0,
        seconds=51,
        failed_tests=[
            "tests/unit/slack_selection/test_slack_evidence.py::test_reconstruct_both_phases"
        ],
        cause="bench.night_eval.runtime refuses: the zlib runtime string is 1.4, not 1.3.2",
        reported_by_the_handoff=dict(passed=299, platform="Windows"),
    ),
    native=dict(
        command=".venv/bin/python -m bench.v8_native --out NEW.json",
        exit=0,
        passed=166,
        skipped=0,
        seconds=179,
        platform="linux",
        receipt_sha256="35cea8afc6887f098ec9db4ea06500ec659c5157080468793f25306d89046eb2",
        cases_sha256="f47eea6e755e7654cd2475cccf1ffbb56a650bc0dd04790e5aec75aa2e543595",
    ),
    small_guard=dict(
        archive_in_repository=False,
        archive_digest_in_repository=False,
        generate=(
            ".venv/bin/python -B -m bench.tuned run --out NEW --grid reference --family core "
            "--family margin5 --reps 500 --policies v1,v3,A,B,C"
        ),
        generate_source="bench/TUNED.md, Reproduction and release decision",
        generate_seconds=61,
        scenarios=44,
        paired_draws=22000,
        manifest_sha256="d43e9f348c237a6df2c225307b2d401cb578791172577007fd43caca5cfef946",
        check=".venv/validator/bin/python -B -m bench.registration_check --small-guard NEW",
        check_exit=0,
        decisions_matched=20000,
        check_seconds=7,
        compares_current_code_with_itself=True,
        kernels_unchanged_from_main=["src/arci/suite_gate.py", "src/arci/suite_stats.py"],
    ),
    rules=dict(
        research_modules_in_the_wheel={
            "src/arci/_change_history.py": 311,
            "src/arci/_v8_tables.py": 812,
            "src/arci/bellman.py": 207,
            "src/arci/centered.py": 236,
            "src/arci/centered_v2.py": 186,
            "src/arci/change_tuned.py": 1009,
            "src/arci/paired_change_journal.py": 198,
            "src/arci/paired_change_launch.py": 322,
            "src/arci/paired_change_records.py": 346,
            "src/arci/plan_change_tuned.py": 170,
            "src/arci/sparse.py": 92,
        },
        released_modules_changed=[
            "src/arci/change.py",
            "src/arci/change_report.py",
            "src/arci/cli.py",
            "src/arci/outcomes.py",
            "src/arci/plan_change.py",
        ],
        cli_exit_for_rule={
            "tuned": 3,
            "bellman": 3,
            "sparse": 3,
            "centered": 3,
            "centered-v2": 3,
            "slack": 3,
            "apex": 3,
        },
        cli_message="argument --rule: invalid choice (choose from interval)",
        public_function_exit_for_rule={
            "tuned": 3,
            "bellman": 3,
            "sparse": 3,
            "centered": 3,
            "centered-v2": 3,
        },
        reachable_only_through=["arci.change._launch_campaign", "bench.research"],
        near_margin_policies_in_the_wheel=False,
    ),
    frozen=dict(listed=99, hash_mismatches=0, files_differing_from_main=0),
    digests=dict(
        stock_command="python -B -m bench.slack_summary",
        stock_exit=1,
        stock_cause="the zlib runtime string is 1.4 on this host, 1.3.2 in the registration",
        with_that_string_patched="report differs from reanalysis",
        integer_fields_differing=0,
        float_fields=dict(scored=20636, development=126505),
        float_fields_differing=dict(scored=466, development=883),
        differing_by_field=dict(
            wrong_upper=830, exact_binomial_tails=346, cost_upper_and_lower=173
        ),
        largest_difference="6.0e-14",
        paired_gap_fields_differing=0,
    ),
    panels=dict(
        commit="9b4f9a02660aadc02500aa3897efb6c45c7c1663",
        branch="study/gate-2",
        ancestor_of_head=False,
        files_in_head_tree=0,
    ),
)


def recorded_section(plan: Plan, say: Callable[[str], None]) -> Row:
    return RECORDED


# ---------------------------------------------------------------------------- main


def quiet(line: str) -> None:
    del line


def report(
    plan: Plan, only: Sequence[str] = SECTIONS, progress: Callable[[str], None] | None = None
) -> Row:
    if not only or set(only) - set(SECTIONS) or len(set(only)) != len(only):
        raise ValueError("unknown or repeated section")
    runs: dict[str, Callable[[Plan, Callable[[str], None]], Row]] = dict(
        lock=lock_section,
        source=source_section,
        packs=packs_section,
        laws=laws_section,
        panels=panels_section,
        outside=outside_section,
        recorded=recorded_section,
    )
    say = progress or quiet
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        domain=DOMAIN,
        plan=plan._asdict(),
        quick=plan != FULL,
        sections={name: runs[name](plan, say) for name in SECTIONS if name in only},
    )


def join(parts: Sequence[Row]) -> Row:
    """Merge partial receipts of one plan."""
    head = {k: v for k, v in parts[0].items() if k != "sections"}
    sections: Row = {}
    for part in parts:
        if {k: v for k, v in part.items() if k != "sections"} != head:
            raise ValueError("receipts of different runs")
        if set(sections) & set(part["sections"]):
            raise ValueError("a section appears twice")
        sections |= part["sections"]
    return head | dict(sections={name: sections[name] for name in SECTIONS if name in sections})


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--quick", action="store_true")
    cli.add_argument("--only", default=",".join(SECTIONS))
    cli.add_argument("--join", type=Path, nargs="+")
    args = cli.parse_args(argv)
    if args.out.exists():
        raise SystemExit("refusing to overwrite an existing receipt")
    if args.join:
        doc = join([json.loads(path.read_bytes()) for path in args.join])
    else:
        plan = QUICK if args.quick else FULL
        doc = report(plan, args.only.split(","), lambda line: print(line, flush=True))
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(doc, file, sort_keys=True, allow_nan=False, indent=1)
        file.write("\n")


if __name__ == "__main__":
    main()
