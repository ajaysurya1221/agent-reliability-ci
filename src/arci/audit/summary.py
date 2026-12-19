"""Descriptive summaries. A diagnostic flag is never a statistical verdict."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb
from typing import Any

from arci.audit.diagnostics import CLEAR, FLAG, NA, SEED, Test, adjust, diagnostics
from arci.audit.inputs import Arm, Trial
from arci.suite_stats import SuiteRule, check_rule_plan, default_max_errored_pairs


def _cells(arm: Arm) -> dict[str, list[Trial]]:
    groups: dict[str, list[Trial]] = defaultdict(list)
    for row in arm.trials:
        groups[row.task].append(row)
    return groups


def _planning(n: int, k: int, margin: Fraction | None) -> dict[str, object]:
    if margin is None:
        return {"status": NA, "reason": "Set --margin to the largest tolerable mean loss."}
    if n * k > 100000:
        return {"status": NA, "margin": str(margin), "reason": "Grid exceeds the pair limit."}
    rule = SuiteRule(
        Fraction(1, 20),
        margin,
        (Fraction(1, 4), Fraction(1, 2)),
        n,
        k,
        default_max_errored_pairs(n, k),
    )
    try:
        notes = check_rule_plan(rule)
    except ValueError as exc:
        return {"status": FLAG, "margin": str(margin), "reason": str(exc)}
    return {
        "status": CLEAR,
        "margin": str(margin),
        "notes": notes,
        "reason": "Default pair-mode reachability check passed. Power is unknown.",
    }


def _arm(arm: Arm, tests: list[Test], margin: Fraction | None) -> dict[str, Any]:
    rows = arm.trials
    groups = _cells(arm)
    rounds: dict[int, Counter[str]] = defaultdict(Counter)
    contributions: list[tuple[int, int]] = []
    pairs = 0
    flips = 0
    varying = 0
    changed_checksums = 0
    for trials in groups.values():
        passed = sum(t.outcome == "pass" for t in trials)
        failed = sum(t.outcome == "fail" for t in trials)
        contributions.append((passed * failed, comb(passed + failed, 2)))
        flips += passed * failed
        pairs += comb(passed + failed, 2)
        varying += int(bool(passed * failed))
        changed_checksums += int(len({t.checksum for t in trials if t.checksum}) > 1)
        for t in trials:
            rounds[t.round][t.outcome] += 1
    leave_one = [(flips - x) / (pairs - n) for x, n in contributions if n < pairs]
    n = len(groups)
    k = max(rounds)
    missing = n * k - len(rows)
    timed = Counter(t.outcome for t in rows if t.timeout)
    timeout_known = sum(t.timeout is not None for t in rows)
    checksums = sum(t.checksum is not None for t in rows)
    return {
        "reader": arm.reader,
        "sha256": arm.sha256,
        "tasks": n,
        "rows": len(rows),
        "last_round": k,
        "integrity": {
            "status": FLAG if missing or changed_checksums else CLEAR,
            "missing_slots": missing,
            "varying_checksum_tasks": changed_checksums,
            "checksum_rows": checksums,
            "version_check": FLAG
            if changed_checksums
            else CLEAR
            if checksums == len(rows) and len(rows) > n
            else NA,
        },
        "rounds": [
            {
                "round": r,
                "pass": c["pass"],
                "fail": c["fail"],
                "error": c["error"],
                "missing": n - c.total(),
            }
            for r, c in sorted(rounds.items())
        ],
        "errors": sum(t.outcome == "error" for t in rows),
        "timeouts": {
            "known_rows": timeout_known,
            "count": timed.total() if timeout_known else None,
            "graded_as": dict(sorted(timed.items())) if timeout_known else None,
            "status": FLAG
            if timed["pass"] or timed["fail"]
            else CLEAR
            if timeout_known == len(rows)
            else NA,
        },
        "noise": {
            "graded_pairs": pairs,
            "leave_one_task_out": [min(leave_one), max(leave_one)] if leave_one else None,
            "disagreements": flips,
            "mixed_tasks": varying,
            "rate": flips / pairs if pairs else None,
            "status": CLEAR if pairs else NA,
        },
        "planning": _planning(n, k, margin)
        if not missing
        else {"status": NA, "reason": "Incomplete grid."},
        "diagnostics": [asdict(test) for test in tests],
    }


def _noise(counts: list[tuple[int, int, int]]) -> dict[str, object]:
    """Condition on each pooled number of passes, then count all arm allocations."""
    if not counts or sum(n for n, _, _ in counts) > 2000 or max(n for n, _, _ in counts) > 50:
        return {
            "status": NA,
            "reason": "Need matched complete tasks, up to 50 repeats and 2,000 pairs.",
        }
    masses = {0: 1}
    differently_scored = [1]
    observed_changed = sum(a != b for _, a, b in counts)
    expected = Fraction(0)
    observed = sum(abs(a - b) for _, a, b in counts)
    for n, a, b in counts:
        total = a + b
        weights: Counter[int] = Counter()
        for i in range(max(0, total - n), min(n, total) + 1):
            weights[abs(total - 2 * i)] += comb(n, i) * comb(n, total - i)
        same = weights[0]
        unequal = weights.total() - same
        expected += Fraction(unequal, weights.total())
        if unequal:
            differently_scored = [
                u * same + v * unequal
                for u, v in zip([*differently_scored, 0], [0, *differently_scored], strict=True)
            ]
        updated: Counter[int] = Counter()
        for score, mass in masses.items():
            for change, multiplicity in weights.items():
                updated[score + change] += mass * multiplicity
        masses = dict(updated)
    denominator = sum(masses.values())
    tail = sum(v for key, v in masses.items() if key >= observed)
    changed = Fraction(sum(differently_scored[observed_changed:]), sum(differently_scored))
    with localcontext() as ctx:
        ctx.prec = 10
        absolute_text = str(Decimal(tail) / Decimal(denominator))
        changed_text = str(Decimal(changed.numerator) / Decimal(changed.denominator))
    return {
        "status": FLAG if tail * 20 <= denominator else CLEAR,
        "tasks": len(counts),
        "observed_changed": observed_changed,
        "p_changed": float(changed) or None,
        "p_changed_text": changed_text,
        "expected_changed": float(expected),
        "absolute_pass_difference": observed,
        "p_absolute": tail / denominator or None,
        "p_absolute_text": absolute_text,
        "tail_numerator": str(tail),
        "tail_denominator": str(denominator),
        "reason": "Exploratory. Assumes within-task label exchangeability and independent tasks.",
    }


def _validate_pair(left: Arm, right: Arm, common: set[str]) -> None:
    if "inspect" in (left.reader, right.reader):
        if left.inspect_score is None or left.inspect_score != right.inspect_score:
            raise ValueError("Use the same Inspect scorer, score key and threshold in both logs.")
        a, b = dict(left.inspect_ids), dict(right.inspect_ids)
        if any(task not in a or a[task] != b.get(task) for task in common):
            raise ValueError("Use consistent Inspect sample ID types in both logs.")
    if "promptfoo" in (left.reader, right.reader):
        # Providers and prompts can differ. Each shared task needs one declared
        # grading definition across all repeats and both selected cells.
        grades: dict[str, str] = {}
        for arm in (left, right):
            if len(arm.promptfoo_grades) != len(arm.trials):
                raise ValueError("Use promptfoo exports with grading details on both sides.")
            for task, grade in arm.promptfoo_grades:
                if task in common and (grade is None or grades.setdefault(task, grade) != grade):
                    raise ValueError(
                        "Shared promptfoo tasks need matching assertions and thresholds."
                    )


def compare(left: Arm, right: Arm) -> dict[str, object]:
    before, after = _cells(left), _cells(right)
    common = before.keys() & after.keys()
    _validate_pair(left, right, common)
    counts: list[tuple[int, int, int]] = []
    aligned = lo = hi = different = unknown = 0
    for task in sorted(common):
        a, b = before[task], after[task]
        hashes = {t.checksum for t in a + b if t.checksum}
        if len(hashes) > 1:
            different += 1
            continue
        if not all(t.checksum for t in a + b):
            unknown += 1
        if (
            len(a) != len(b)
            or any(t.outcome == "error" for t in a + b)
            or any(
                u.round != i or v.round != i for i, (u, v) in enumerate(zip(a, b, strict=True), 1)
            )
        ):
            continue
        n = len(a)
        x = sum(t.outcome == "pass" for t in a)
        y = sum(t.outcome == "pass" for t in b)
        counts.append((n, x, y))
        aligned += sum(u.outcome != v.outcome for u, v in zip(a, b, strict=True))
        lo += abs(x - y)
        hi += min(x + y, 2 * n - x - y)
    return {
        "common_tasks": len(common),
        "only_baseline": len(before) - len(common),
        "only_candidate": len(after) - len(common),
        "checksum_mismatches": different,
        "checksum_unknown": unknown,
        "eligible_tasks": len(counts),
        "excluded_common_tasks": len(common) - len(counts),
        "alignment": {
            "status": NA if not counts else FLAG if lo != hi else CLEAR,
            "observed": aligned,
            "minimum": lo,
            "maximum": hi,
            "pairs": sum(n for n, _, _ in counts),
        },
        "noise_floor": _noise(counts),
    }


def summarize(arms: dict[str, Arm], margin: Fraction | None) -> dict[str, Any]:
    comparison = compare(arms["baseline"], arms["candidate"]) if "candidate" in arms else None
    results = {key: diagnostics(arm.trials) for key, arm in arms.items()}
    adjust([test for suite in results.values() for test in suite])
    data: dict[str, Any] = {
        "schema": "arci-audit/1",
        "diagnostic_only": True,
        "scope": "Observed repeats cannot certify independence or clear a change.",
        "method": {
            "seed": SEED,
            "adjustment": "Holm within this audit across available slot tests",
            "level": 0.05,
            "noise_floor": "separate, exploratory conditional comparison",
        },
        "arms": {key: _arm(arm, results[key], margin) for key, arm in arms.items()},
    }
    if comparison is not None:
        data["comparison"] = comparison
    return data
