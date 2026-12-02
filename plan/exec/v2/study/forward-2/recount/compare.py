"""Compare the registered Forward 2 fields after the independent run is saved."""

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path


HERE = Path(__file__).resolve().parent
PARTS = ("Plan fields", "Audit PASS counts", "Audit BLOCK counts", "Classifications")
MISSING = object()


def at(data, *path):
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return MISSING
        data = data[key]
    return data


def pairs(ours, reference):
    for design in ("F", "P4", "O4"):
        for guess in (5, 20, 50):
            plan = f"{design}|s={guess}"
            for field in ("R", "K", "cutoff", "marked"):
                yield (PARTS[0], plan, "", field,
                       at(ours, "plans", plan, field), at(reference, "plans", plan, field))
            for s in (0, 5, 20, 50, 100):
                for layout in ("same", "split"):
                    truth = f"mu=-100|s={s}|{layout}"
                    for part, field in zip(PARTS[1:3], ("PASS", "BLOCK"), strict=True):
                        yield (part, plan, truth, field, at(ours, "audit", plan, truth, field),
                               at(reference, "audit", plan, truth, field, "count"))
            yield (PARTS[3], plan, "", "classification", at(ours, "classification", plan),
                   at(reference, "plans", plan, "classification"))


def display(value):
    if value is MISSING:
        return "(missing)"
    return str(value).replace("|", r"\|")


def compare(ours, reference):
    compared, differing = Counter(), Counter()
    differences = []
    for part, plan, truth, field, left, right in pairs(ours, reference):
        compared[part] += 1
        if left is MISSING or right is MISSING or type(left) is not type(right) or left != right:
            differing[part] += 1
            differences.append((plan, truth, field, left, right))
    lines = [
        "# Forward 2 independent comparison", "",
        "| Part | Values compared | Values differing |", "|---|---:|---:|",
        *(f"| {p} | {compared[p]} | {differing[p]} |" for p in PARTS),
        f"| **Total** | **{compared.total()}** | **{differing.total()}** |", "",
        "Each of the nine plans contributes four plan fields (R, K, cutoff and marked), "
        "ten counts per direction and one classification. Cutoffs use exact decimal equality.", "",
        "## Differences", "",
    ]
    if differences:
        lines += ["| Plan | Truth | Field | Recount | Reference |", "|---|---|---|---:|---:|"]
        for row in differences:
            lines.append("| " + " | ".join(map(display, row)) + " |")
    else:
        lines.append("All values matched.")
    return "\n".join(lines) + "\n", differing.total()


def main():
    ours = json.loads((HERE / "recount.json").read_text(), parse_float=Decimal)
    reference = json.loads((HERE.parent / "output" / "results.json").read_text(), parse_float=Decimal)
    markdown, differences = compare(ours, reference)
    (HERE / "comparison.md").write_text(markdown)
    print(f"{differences} differing values.")
    if differences:
        # Only show field names to diagnose reference schema differences.
        for path in ((), ("plans",), ("plans", "F|s=5"), ("audit", "F|s=5"),
                     ("audit", "F|s=5", "mu=-100|s=0|same")):
            node = at(reference, *path)
            if isinstance(node, dict):
                print(path, list(node))
    return int(bool(differences))


if __name__ == "__main__":
    raise SystemExit(main())
