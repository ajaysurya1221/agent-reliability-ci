"""Descriptive first crossings only. Never use a post-hoc replay as a release decision."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from fractions import Fraction
from functools import cache
from itertools import combinations, pairwise
from math import comb, sqrt
from statistics import median
from typing import Any, NamedTuple

from arci.suite_stats import (
    RunningWealth,
    SuitePlanError,
    SuiteRule,
    check_rule_plan,
    default_max_errored_pairs,
)

from .records import K, N, Submission, Trial

MARGINS = {"10pt": Fraction(1, 10), "5pt": Fraction(1, 20), "2pt": Fraction(1, 50)}
SCREEN = "0.1pt"
POLICIES = ("default_tolerance", "adversarial")
VERDICTS = ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
SPLITS = {"sequential": ((0, 1), (2, 3)), "interleaved": ((0, 2), (1, 3))}
ALL = tuple(range(K))
DECISIONS = tuple(f"{m}_{p}" for m in MARGINS for p in POLICIES)


class Counts(NamedTuple):
    minus: int
    zero: int
    plus: int
    errors: int


class Decision(NamedTuple):
    verdict: str
    round: int


def counts(
    a: Submission, b: Submission, base: tuple[int, ...] = ALL, cand: tuple[int, ...] = ALL
) -> list[Counts]:
    out: list[Counts] = []
    for i, j in zip(base, cand, strict=True):
        pairs = [(x[i], y[j]) for x, y in zip(a.rows, b.rows, strict=True)]
        out.append(count_pairs(pairs))
    return out


def count_pairs(pairs: Sequence[tuple[Trial, Trial]]) -> Counts:
    frequencies = Counter(
        None if x.error or y.error else int(y.passed) - int(x.passed) for x, y in pairs
    )
    return Counts(frequencies[-1], frequencies[0], frequencies[1], frequencies[None])


def reverse(rows: Sequence[Counts]) -> list[Counts]:
    return [Counts(c.plus, c.zero, c.minus, c.errors) for c in rows]


@cache
def rule(label: str, cap: int, uncapped: bool = False) -> SuiteRule:
    delta = Fraction(1, 1000) if label == SCREEN else MARGINS[label]
    tolerance = N * cap if uncapped else default_max_errored_pairs(N, cap)
    return SuiteRule(Fraction(1, 20), delta, (Fraction(1, 4), Fraction(1, 2)), N, cap, tolerance)


def eligibility(label: str, cap: int, uncapped: bool) -> dict[str, Any]:
    plan = rule(label, cap, uncapped)
    try:
        warnings = check_rule_plan(plan)
    except SuitePlanError as exc:
        return {"eligible": False, "reason": str(exc), "max_errors": plan.max_errored_pairs}
    return {"eligible": True, "warnings": list(warnings), "max_errors": plan.max_errored_pairs}


def replay(rows: Sequence[Counts], label: str) -> dict[str, Decision]:
    """Reuse the same exact wealth path for BOTH policies. Only the ERROR cutoff differs."""
    cap = len(rows)
    plan = rule(label, cap)
    passed, blocked = RunningWealth(plan, 1), RunningWealth(plan, -1)
    errors = 0
    first_error: Decision | None = None
    end = Decision("INCONCLUSIVE", cap)
    for j, cell in enumerate(rows, 1):
        errors += cell.errors
        if first_error is None and errors > plan.max_errored_pairs:
            first_error = Decision("ERROR", j)
        passed.advance(*cell)
        blocked.advance(*cell)
        if passed.crossed() or blocked.crossed():
            if passed.crossed() and blocked.crossed():
                raise ArithmeticError("Opposite directions crossed together")
            end = Decision("PASS" if passed.crossed() else "BLOCK", j)
            break
    return {"default_tolerance": first_error or end, "adversarial": end}


def aa_record(s: Submission) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for split, (base, cand) in SPLITS.items():
        path = counts(s, s, base, cand)
        output[split] = {
            m: {policy: decision._asdict() for policy, decision in replay(path, m).items()}
            for m in MARGINS
        }
        output[split]["loss_passes"] = sum(row[i].passed for row in s.rows for i in base) - sum(
            row[i].passed for row in s.rows for i in cand
        )
    return output


def frequencies(values: Iterable[str]) -> dict[str, int]:
    counts = Counter(values)
    return {v: counts[v] for v in VERDICTS}


def aa_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for split in SPLITS:
        group = [s["aa"][split] for s in records]
        summary[split] = {
            m: {p: frequencies(s[m][p]["verdict"] for s in group) for p in POLICIES}
            for m in MARGINS
        }
        summary[split]["observed_drop_ge_5pt"] = sum(
            s["loss_passes"] * 100 >= 5 * N * 2 for s in group
        )
    return summary


def _uncertainty(a: Submission, b: Submission) -> dict[str, Any]:
    left, right = a.n_pass, b.n_pass
    delta = [x - y for x, y in zip(left, right, strict=True)]
    gap = sum(delta)
    scale = 100 / (N * K)
    # Independent Bernoulli samples within each task vs sampling tasks themselves.
    fixed = sum(k * (K - k) for k in left + right) / (K - 1)
    population = (N * sum(d * d for d in delta) - gap**2) / (N - 1)
    out: dict[str, Any] = {
        "gap_points": gap * scale,
        "gap_passes": gap,
        "missing_low_points": (gap - sum(b.n_error)) * scale,
        "missing_high_points": (gap + sum(a.n_error)) * scale,
    }
    for label, variance in (("fixed", fixed), ("task", population)):
        se = sqrt(variance)
        out[label + "_low_points"] = (gap - 1.96 * se) * scale
        out[label + "_high_points"] = (gap + 1.96 * se) * scale
        out[label + "_z"] = int(se > 0 and gap > 1.96 * se)
    # PR 101's planning heuristic: biased plug-in p(1-p); tied gaps need infinity.
    out["planning_trials"] = None if not gap else 2.8**2 * fixed * (K - 1) / gap**2
    return out


def pair_rows(subs: list[Submission]) -> list[dict[str, Any]]:
    ranked = sorted(subs, key=lambda s: (-sum(s.n_pass), s.id))
    adjacent = {(s.id, t.id) for s, t in pairwise(ranked)}
    rows: list[dict[str, Any]] = []
    for a, b in combinations(ranked, 2):
        path = counts(a, b)
        decisions: dict[str, Decision] = {}
        for prefix, seq in (("", path), ("reverse_", reverse(path))):
            for m in MARGINS:
                for policy, decision in replay(seq, m).items():
                    decisions[prefix + m + "_" + policy] = decision
            decisions[prefix + "screen"] = replay(seq, SCREEN)["adversarial"]
        u = _uncertainty(a, b)
        rows.append(
            {
                "baseline_id": a.id,
                "candidate_id": b.id,
                "gap_points": u.pop("gap_points"),
                "gap_passes": u.pop("gap_passes"),
                **{name: d.verdict for name, d in decisions.items()},
                **{name + "_round": d.round for name, d in decisions.items()},
                **u,
                "errored_pairs": sum(cell.errors for cell in path),
                "same_checksum": int(a.signature == b.signature),
                "adjacent": int((a.id, b.id) in adjacent),
            }
        )
    return rows


def _band(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "n": len(rows),
        "arci": sum(r["screen"] == "BLOCK" for r in rows),
        "fixed_z": sum(r["fixed_z"] for r in rows),
        "task_z": sum(r["task_z"] for r in rows),
    }


def _tally(rows: list[dict[str, Any]], prefix: str) -> dict[str, Any]:
    return {
        m: {p: frequencies(r[prefix + m + "_" + p] for r in rows) for p in POLICIES}
        for m in MARGINS
    }


def pair_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    adj = [r for r in rows if r["adjacent"]]
    positive = [r["planning_trials"] for r in adj if r["gap_passes"]]
    # With five attempts on every task, switching p̂(1-p̂) to the sample
    # variance multiplies each finite planning estimate by the same K/(K-1).
    sample = [x * K / (K - 1) for x in positive]
    ties = [float("inf")] * (len(adj) - len(positive))
    planning = {
        "positive_adjacent": len(positive),
        "median_positive": median(positive),
        "median_with_ties": median(positive + ties),
        "median_positive_sample_variance": median(sample),
        "median_with_ties_sample_variance": median(sample + ties),
        "positive_over_50": sum(x > 50 for x in positive),
    }
    bands = []
    for lo, hi in [(0, 2), (2, 5), (5, 10), (10, 100)]:
        subset = [
            r
            for r in rows
            if lo * N * K <= 100 * r["gap_passes"]
            and (hi == 100 or 100 * r["gap_passes"] < hi * N * K)
        ]
        bands.append({"lo": lo, "hi": hi, **_band(subset)})
    return {
        "total": len(rows),
        "adjacent": len(adj),
        "ties": sum(r["gap_passes"] == 0 for r in rows),
        "adjacent_ties": len(adj) - len(positive),
        "adjacent_counts": _band(adj),
        "median_adjacent_points": median(r["gap_points"] for r in adj),
        "planning": planning,
        "bands": bands,
        "replays": _tally(rows, ""),
        "reverse_replays": _tally(rows, "reverse_"),
        "screen_reverse_blocks": sum(r["reverse_screen"] == "BLOCK" for r in rows),
        "mean_rounds": {k: sum(r[k + "_round"] for r in rows) / len(rows) for k in DECISIONS},
        "default_error_changes": sum(
            r["10pt_default_tolerance"] == "ERROR" and r["10pt_adversarial"] != "INCONCLUSIVE"
            for r in rows
        ),
        "zero_in_missing_range": sum(r["missing_low_points"] <= 0 for r in rows),
    }


def exact_tail(a: Sequence[int], b: Sequence[int], differ: bool) -> dict[str, Any]:
    """Convolve integer hypergeometric counts, independent relabeling within each task."""
    dist = Counter({0: 1})
    observed = 0
    for x, y in zip(a, b, strict=True):
        n = x + y
        observed += int(x != y) if differ else abs(x - y)
        single: Counter[int] = Counter()
        for i in range(max(0, n - K), min(K, n) + 1):
            value = int(2 * i != n) if differ else abs(2 * i - n)
            single[value] += comb(K, i) * comb(K, n - i)
        combined: Counter[int] = Counter()
        for k, weight in single.items():
            for j, v in dist.items():
                combined[j + k] += weight * v
        dist = combined
    total = dist.total()
    tail = sum(v for k, v in dist.items() if k >= observed)
    return {
        "observed": observed,
        "mean": sum(k * v for k, v in dist.items()) / total,
        "p": tail / total,
        "exact": str(Fraction(tail, total)),
    }
