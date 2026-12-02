"""Compare the registered fields of two saved Forward 1 runs."""

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path


HERE = Path(__file__).resolve().parent
PARTS = ("Plans and cutoffs", "Audit counts and qualification", "Evaluate counts and sums", "Outcomes")
ABSENT = object()
NINE_PLACES = Decimal("0.000000001")


def read_saved():
    ours = json.loads((HERE / "recount.json").read_text(), parse_float=Decimal)
    reference = json.loads((HERE.parent / "output" / "results.json").read_text(), parse_float=Decimal)
    return ours, reference


def at(data, *keys):
    for key in keys:
        if not isinstance(data, dict) or key not in data:
            return ABSENT
        data = data[key]
    return data


def same(field, left, right):
    if left is ABSENT or right is ABSENT:
        return False
    if field in ("c_plus", "c_minus"):
        return Decimal(left).quantize(NINE_PLACES) == Decimal(right).quantize(NINE_PLACES)
    return type(left) is type(right) and left == right


def registered_pairs(ours, ref):
    for design in ("F", "P4", "O4", "ARCI"):
        for guess in (5, 20, 50):
            plan = f"{design}|s={guess}"
            is_arci = design == "ARCI"
            fields = ("cap", "marked") if is_arci else ("R", "marked", "c_plus", "c_minus")
            for field in fields:
                yield (PARTS[0], plan, "", "", field,
                       at(ours, "plans", plan, field), at(ref, "plans", plan, field))
            yield (PARTS[1], plan, "", "", "qualifies",
                   at(ours, "qualifies", plan), at(ref, "plans", plan, "qualifies"))
            for mu in (-300, -200, -110, -100, -90, 0, 100):
                for s in (0, 5, 20, 50, 100):
                    for layout in ("same", "split"):
                        truth = f"mu={mu}|s={s}|{layout}"
                        if mu == -100:
                            for field in ("PASS", "BLOCK"):
                                yield (PARTS[1], plan, truth, "", field,
                                       at(ours, "audit", plan, truth, field),
                                       at(ref, "audit", plan, truth, field, "count"))
                        if is_arci:
                            continue
                        evaluate = at(ours, "evaluate", plan, truth)
                        original = at(ref, "head_to_heads", plan, "truths", truth)
                        for method in ("arci", "rival"):
                            for field in ("PASS", "BLOCK", "INCONCLUSIVE", "sum_rounds"):
                                yield (PARTS[2], plan, truth, method, field,
                                       at(evaluate, method, field), at(original, method, field))
                        yield (PARTS[2], plan, truth, "arci", "near_threshold_looks",
                               at(evaluate, "arci", "near_threshold"), at(original, "near_threshold_looks"))
            if not is_arci:
                yield (PARTS[3], plan, "", "", "outcome",
                       at(ours, "outcomes", plan), at(ref, "head_to_heads", plan, "outcome"))
    yield (PARTS[3], "overall", "", "", "outcome", at(ours, "overall"), at(ref, "overall_outcome"))


def render_value(value):
    return "(missing)" if value is ABSENT else str(value).replace("|", r"\|")


def compare(ours, ref):
    counts = Counter()
    differing = Counter()
    differences = []
    for part, plan, truth, method, field, left, right in registered_pairs(ours, ref):
        counts[part] += 1
        if not same(field, left, right):
            differing[part] += 1
            differences.append((part, plan, truth, method, field, left, right))
    lines = ["# Forward 1 independent comparison", "",
             "| Part | Values compared | Values differing |", "|---|---:|---:|"]
    for part in PARTS:
        lines.append(f"| {part} | {counts[part]:,} | {differing[part]:,} |")
    lines += [f"| **Total** | **{counts.total():,}** | **{differing.total():,}** |", "",
              "Cutoffs were compared at nine decimal places. Counts, flags and outcome labels used exact equality.",
              "", "## Differences", ""]
    if differences:
        lines += ["| Part | Plan | Truth | Method | Measure | Recount | Reference |", "|---|---|---|---|---|---|---|"]
        for difference in differences:
            lines.append("| " + " | ".join(map(render_value, difference)) + " |")
    else:
        lines.append("All registered comparison fields matched.")
    return "\n".join(lines) + "\n", len(differences)


if __name__ == "__main__":
    markdown, differences = compare(*read_saved())
    (HERE / "comparison.md").write_text(markdown)
    print(f"Comparison saved with {differences} differing values.")
    raise SystemExit(int(bool(differences)))
