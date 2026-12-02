"""Compare the requested scalar fields by identity, after the recount is saved."""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "output-1b/results.json"
MISSING = object()


def recount_fields(data):
    arithmetic = {
        (shape, rule): value
        for shape, row in data["part1"].items()
        for rule, value in row.items()
    }
    simulation = {
        (name, rule, field): value
        for name, row in data["part2"].items()
        for rule, counts in row.items()
        for field, value in counts.items()
    }
    replay = {
        (label, rule, field): value
        for label, row in data["part3"].items()
        for rule, result in row.items()
        for field, value in result.items()
    }
    return arithmetic, simulation, replay


def original_fields(data):
    arithmetic, simulation, replay = {}, {}, {}
    for row in data["part1"]:
        shape = f"{row['tasks']} x {row['margin']}, {row['path'].lower()}"
        for rule, value in row["rounds"].items():
            key = shape, rule
            if key in arithmetic:
                raise ValueError(f"Duplicate arithmetic row {key}")
            arithmetic[key] = value
    for name, row in data["part2"].items():
        for rule, counts in row["rules"].items():
            for verdict, outcome in counts["outcomes"].items():
                if "count" in outcome:
                    simulation[name, rule, verdict] = outcome["count"]
            if "total_rounds" in counts:
                simulation[name, rule, "sum_rounds"] = counts["total_rounds"]
    for row in data["part3"]["campaigns"]:
        for field, source in (("round", "first_round"), ("verdict", "verdicts")):
            for rule, value in row[source].items():
                key = row["label"], rule, field
                if key in replay:
                    raise ValueError(f"Duplicate replay row {key}")
                replay[key] = value
    return arithmetic, simulation, replay


def display(value):
    return "missing" if value is MISSING else json.dumps(value)


def main():
    independent = (HERE / "recount.json").read_bytes()
    rec = recount_fields(json.loads(independent))
    if tuple(map(len, rec)) != (21, 270, 84):
        raise ValueError("Saved recount lacks the requested number of fields")
    original = ORIGINAL.read_bytes()
    ref = original_fields(json.loads(original))

    rows, differences = [], []
    for part, (left, right) in enumerate(zip(rec, ref, strict=True), 1):
        keys = sorted(left.keys() | right.keys())
        count = 0
        for key in keys:
            a, b = left.get(key, MISSING), right.get(key, MISSING)
            if type(a) is not type(b) or a != b:
                count += 1
                differences.append(
                    f"| {part} | {' / '.join(key)} | {display(a)} | {display(b)} |"
                )
        rows.append(f"| {part} | {len(keys)} | {count} |")
    lines = [
        "# Stakes 1b independent comparison", "",
        "| Part | Values compared | Differing |", "|---|---:|---:|", *rows, "",
        "Part 1 compares the first specified decision round on seven paths for three rules. "
        "Part 2 compares four verdict counts and the integer sum of stopping rounds for "
        "each of 18 scenarios and three rules. Part 3 compares the first decided round "
        "(including null) and verdict for each of 14 campaigns and three rules.", "",
    ]
    if differences:
        lines += ["## Differences", "", "| Part | Field | Recount | Original |",
                  "|---|---|---|---|", *differences, ""]
    else:
        lines += ["All requested fields matched exactly.", ""]
    lines += ["## Compared files", "",
              "| File | SHA-256 |", "|---|---|",
              f"| recount.json | `{hashlib.sha256(independent).hexdigest()}` |",
              f"| ../output-1b/results.json | `{hashlib.sha256(original).hexdigest()}` |"]
    (HERE / "comparison.md").write_text("\n".join(lines) + "\n")
    print("\n".join(rows))
    return int(bool(differences))


if __name__ == "__main__":
    raise SystemExit(main())
