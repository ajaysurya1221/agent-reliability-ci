"""Compare two completed Forward 3 runs. The independent file is always read first."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
MISSING = object()
PLANS = "Plan sizes, caps, cutoffs and flags"
CRITICAL = "A2 critical counts"
AUDIT = "Audit counts"
PASSES = "Audit decisions"
EVALUATE = "Evaluation counts and round sums"
NEAR = "Near-threshold looks"
OUTCOMES = "Head-to-head outcomes"
READING = "Reading rule"


def read_saved():
    def load(path):
        return json.loads(path.read_text(), parse_float=Decimal)

    independent = load(HERE / "recount.json")
    original = load(HERE.parent / "output" / "results.json")
    return independent, original


def show_schema(data, path=()):
    """Print field names and types, collapsing repeated method and truth records."""
    if isinstance(data, dict):
        keys = list(data)
        if keys and ("|s=" in keys[0] or keys[0].startswith("mu=")):
            keys = keys[:1]
        for key in keys:
            show_schema(data[key], (*path, key))
    elif isinstance(data, list) and data:
        show_schema(data[0], (*path, "[0]"))
    else:
        print("/".join(path), type(data).__name__)


def at(data, *keys):
    for key in keys:
        if not isinstance(data, dict) or key not in data:
            return MISSING
        data = data[key]
    return data


def equal(field, left, right):
    if left is MISSING or right is MISSING:
        return False
    if field in ("c_plus", "c_minus"):
        return format(left, ".9f") == format(right, ".9f")
    return type(left) is type(right) and left == right


def display(value):
    if value is MISSING:
        return "(missing)"
    return str(value).replace("|", r"\|")


def pairs(ours, ref):
    for variant in ("A0", "A1", "A2", "F", "P4", "O4", "B4"):
        is_arci = variant in ("A0", "A1", "A2")
        for guess in (5, 20, 50):
            method = f"{variant}|s={guess}"
            fields = ("cap", "bar", "marked") if is_arci else ("R", "marked", "c_plus", "c_minus")
            for field in fields:
                path = ("plans", method, field)
                yield PLANS, path, at(ours, *path), at(ref, *path)
            if variant == "A2":
                for field in ("k_plus", "k_minus"):
                    path = ("plans", method, field)
                    yield CRITICAL, path, at(ours, *path), at(ref, *path)
            path = ("passes_audit", method)
            yield PASSES, path, at(ours, *path), at(ref, "plans", method, "passes_audit")
            for mu in (-300, -200, -110, -100, -90, 0, 100):
                for share in (0, 5, 20, 50, 100):
                    for layout in ("same", "split"):
                        truth = f"mu={mu}|s={share}|{layout}"
                        if mu == -100:
                            for field in ("PASS", "BLOCK"):
                                path = ("audit", method, truth, field)
                                yield AUDIT, path, at(ours, *path), at(ref, *path, "count")
                        for field in ("PASS", "BLOCK", "INCONCLUSIVE", "sum_rounds"):
                            path = ("evaluate", method, truth, field)
                            yield EVALUATE, path, at(ours, *path), at(ref, *path)
                        if is_arci:
                            path = ("near_threshold_looks", method, truth)
                            yield NEAR, path, at(ours, *path), at(
                                ref, "near_threshold_looks", "evaluate", truth, method)
                            if mu == -100:
                                path = ("audit_near_threshold_looks", method, truth)
                                yield NEAR, path, at(ours, *path), at(
                                    ref, "near_threshold_looks", "audit", truth, method)
            if is_arci:
                for design in ("F", "P4", "O4", "B4"):
                    pair = f"{method} vs {design}|s={guess}"
                    yield OUTCOMES, (pair, "outcome"), at(ours, "outcomes", pair), at(
                        ref, "head_to_heads", pair, "outcome")
    for mu in (0, -200):
        for guess in (5, 20, 50):
            truth = f"mu={mu}|s={guess}|same"
            for variant in ("A0", "A1", "A2"):
                path = ("plan_near_threshold_looks", truth, variant)
                yield NEAR, path, at(ours, *path), at(
                    ref, "near_threshold_looks", "plan", truth, variant)
    for variant in ("A1", "A2"):
        mapping = {"cond1": "cond1", "cond2": "cond2", "cond3": "cond3",
                   "classification": "outcome", "improved": "losses_removed",
                   "worsened": "losses_added", "changed": "outcomes_changed",
                   "insufficient_reduction": "cap_above_90_percent",
                   "qualified_comparisons": "qualified_comparisons"}
        for field, primary_field in mapping.items():
            path = ("reading_rule", variant, field)
            yield READING, path, at(ours, *path), at(ref, "reading_rule", variant, primary_field)


def compare(ours, reference):
    counts, different = Counter(), Counter()
    diffs = []
    for part, path, left, right in pairs(ours, reference):
        counts[part] += 1
        if not equal(path[-1], left, right):
            different[part] += 1
            diffs.append((part, " / ".join(path), left, right))
    lines = ["# Forward 3 independent comparison", "",
             "| Part | Values compared | Values differing |", "|---|---:|---:|"]
    for part in (PLANS, CRITICAL, AUDIT, PASSES, EVALUATE, NEAR, OUTCOMES, READING):
        lines.append(f"| {part} | {counts[part]:,} | {different[part]:,} |")
    lines += [f"| **Total** | **{counts.total():,}** | **{different.total():,}** |",
              "", "Cutoffs use nine decimal places. Integers, booleans and labels use exact equality.",
              "", "## Differences", ""]
    if diffs:
        lines += ["| Part | Field | Recount | Primary |", "|---|---|---|---|"]
        lines.extend("| " + " | ".join(map(display, row)) + " |" for row in diffs)
    else:
        lines.append("All listed values matched.")
    (HERE / "comparison.md").write_text("\n".join(lines) + "\n")
    return len(diffs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", action="store_true", help="display primary field names and types")
    args = parser.parse_args()
    ours, reference = read_saved()
    if args.schema:
        show_schema(reference)
    else:
        count = compare(ours, reference)
        print(f"Comparison saved with {count} differing values.")
        raise SystemExit(int(bool(count)))


if __name__ == "__main__":
    main()
