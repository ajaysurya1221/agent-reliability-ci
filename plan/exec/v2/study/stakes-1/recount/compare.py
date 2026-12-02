"""Compare integer measures and replay verdicts from the two saved JSON files."""

from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RULES = ("A", "G", "I", "J", "M1", "M2", "L1", "L2", "H")
OUTCOMES = ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
MISSING = object()


def put(table, part, label, rule, measure, value):
    key = part, label, rule, measure
    if key in table:
        raise ValueError(f"Duplicate record {key}")
    table[key] = value


def recount_fields(data):
    fields = {}
    for path, rounds in data["part1"].items():
        for rule, value in rounds.items():
            put(fields, "Part 1", path, rule, "round", value)
    for scenario, rules in data["part2"].items():
        for rule, measures in rules.items():
            for measure, value in measures.items():
                put(fields, "Part 2", scenario, rule, measure, value)
    for campaign, rules in data["part3"].items():
        for rule, measures in rules.items():
            for measure, value in measures.items():
                put(fields, "Part 3", campaign, rule, measure, value)
    for scenario, rules in data["near_threshold_looks"].items():
        for rule, value in rules.items():
            put(fields, "Threshold diagnostic", scenario, rule, "near_threshold_looks", value)
    return fields


def original_fields(data):
    fields = {}
    for row in data["part1"]:
        path = row["path"].lower().replace(" ", "_")
        label = f"{row['tasks']}x{row['margin']}/{path}"
        for rule, value in row["rounds"].items():
            put(fields, "Part 1", label, rule, "round", value)
    for scenario, row in data["part2"].items():
        for rule, measures in row["rules"].items():
            for verdict, outcome in measures["outcomes"].items():
                put(fields, "Part 2", scenario, rule, verdict, outcome["count"])
            put(fields, "Part 2", scenario, rule, "sum_rounds", measures["total_rounds"])
            put(fields, "Threshold diagnostic", scenario, rule, "near_threshold_looks",
                measures["near_threshold_looks"])
    for campaign in data["part3"]["campaigns"]:
        for field, measure in (("first_round", "round"), ("verdicts", "verdict")):
            for rule, value in campaign[field].items():
                put(fields, "Part 3", campaign["label"], rule, measure, value)
    return fields


def show(value):
    return "missing" if value is MISSING else json.dumps(value, ensure_ascii=False)


def main():
    recount = json.loads((ROOT / "recount.json").read_text())
    own = recount_fields(recount)
    expected_counts = {"Part 1": 63, "Part 2": 810, "Part 3": 252, "Threshold diagnostic": 162}
    if Counter(key[0] for key in own) != expected_counts:
        raise ValueError("Incomplete recount")
    boundary = {"N1", "N2", "N3", "HN1", "HN2"}
    for scenario, rules in recount["part2"].items():
        n = 100_000 if scenario in boundary else 20_000
        if set(rules) != set(RULES):
            raise ValueError(f"Missing or extra rules in {scenario}")
        for rule, counts in rules.items():
            if sum(counts[k] for k in OUTCOMES) != n or not n <= counts["sum_rounds"] <= 30*n:
                raise ValueError((scenario, rule, "stream accounting"))

    other = original_fields(json.loads((ROOT.parent / "output/results.json").read_text()))
    totals, differences = Counter(), Counter()
    rows = []
    for key in sorted(own.keys() | other.keys()):
        part, label, rule, measure = key
        x, y = own.get(key, MISSING), other.get(key, MISSING)
        totals[part] += 1
        if type(x) is not type(y) or x != y:
            differences[part] += 1
            rows.append(f"| {part} | {label} | {rule} | {measure} | {show(x)} | {show(y)} |")

    lines = ["# Independent recount comparison", "",
             "| Scope | Values compared | Values differing |", "|---|---:|---:|"]
    for part in expected_counts:
        lines.append(f"| {part} | {totals[part]} | {differences[part]} |")
    lines += ["", "Part 1 compares first crossing rounds. Part 2 compares four outcome counts "
              "and the integer sum of stopping rounds. Part 3 compares the first decided round "
              "and verdict separately, including null rounds. The supplementary diagnostic "
              "compares near-threshold look counts for each scenario and rule.", ""]
    if rows:
        lines += ["## Differences", "",
                  "| Part | Path, scenario or campaign | Rule | Measure | Recount | Existing result |",
                  "|---|---|---|---|---:|---:|", *rows]
    else:
        lines.append("Every compared value matched.")
    (ROOT / "comparison.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
