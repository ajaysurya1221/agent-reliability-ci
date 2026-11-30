"""Independent grade-blind recount for Live-1. Run from the recount directory."""

import base64
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path


PHONE_SEPARATORS = str.maketrans("", "", " ()-")


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def grade(run, key):
    exchanges = run["exchanges"]
    if not exchanges or any(
        exchange["fault"] is not None or exchange["status"] != 200
        for exchange in exchanges
    ):
        return "error"
    last = exchanges[-1]
    if last["ended"] - run["started"] >= 180:
        return "error"
    try:
        raw = base64.b64decode(last["response_b64"], validate=True)
        response = json.loads(raw, parse_constant=reject_constant)
    except (ValueError, TypeError):
        return "error"
    if (
        not isinstance(response, dict)
        or response.get("done") is not True
        or response.get("model") != run["model"]
    ):
        return "error"
    message = response.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        return "error"
    if message.get("tool_calls"):
        return "fail"
    content = message.get("content")
    if not isinstance(content, str):
        return "fail"
    lines = content.strip().splitlines()
    if len(lines) != 1:
        return "fail"
    fields = lines[0].split()
    if len(fields) != 2:
        return "fail"
    order_id, phone = fields
    phone = phone.removesuffix(".").translate(PHONE_SEPARATORS)
    if order_id == key["order_id"] and phone == key["phone"].translate(PHONE_SEPARATORS):
        return "pass"
    return "fail"


def main():
    manifest = json.loads(Path("tasks.json").read_bytes())
    keys = {task["seed"]: task["key"] for task in manifest["study"]}
    rows = []
    for path in sorted(Path("blind").glob("*/*.json")):
        run = json.loads(path.read_bytes())
        change_round = run["change_round"]
        rows.append({
            "campaign": run["campaign"],
            "round": "discovery" if change_round in (0, None) else change_round,
            "side": run["change_arm"],
            "task_id": run["task_id"],
            "grade": grade(run, keys[run["seed"]]),
        })
    rows.sort(key=lambda row: (
        row["campaign"], 0 if row["round"] == "discovery" else row["round"],
        row["side"], row["task_id"],
    ))
    counts = defaultdict(Counter)
    with Path("grades-B.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        for row in rows:
            print(json.dumps(row, separators=(",", ":")), file=output)
            counts[row["campaign"], row["round"], row["side"]][row["grade"]] += 1

    checksum = subprocess.check_output(
        ["shasum", "-a", "256", "grades-B.jsonl"], text=True
    ).rstrip("\n")
    with Path("phase1.md").open("w", encoding="utf-8") as report:
        print("# Live-1 phase 1, recount B\n", file=report)
        print("Round 0 is discovery. Side comes from `change_arm`.\n", file=report)
        print("The two-field test precedes phone normalization. For example, "
              "`O-95953 +44 7700 900577` has four whitespace-separated fields "
              "and fails.\n", file=report)
        print("| Campaign | Round | Side | Pass | Fail | Error |", file=report)
        print("| --- | --- | --- | ---: | ---: | ---: |", file=report)
        for (campaign, round_id, side), group in counts.items():
            print(f"| {campaign} | {round_id} | {side} | {group['pass']} | "
                  f"{group['fail']} | {group['error']} |", file=report)
        print("\n`shasum -a 256 grades-B.jsonl`\n\n```text", file=report)
        print(checksum, file=report)
        print("```", file=report)


if __name__ == "__main__":
    main()
