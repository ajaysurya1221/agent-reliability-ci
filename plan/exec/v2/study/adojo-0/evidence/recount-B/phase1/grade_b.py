"""AgentDojo-0 blind recount B, phase 1. Run from the recount directory."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess


def grade(receipt):
    error = receipt["error"]
    utility = receipt["utility"]
    if ((isinstance(error, str) and error != "")
            or receipt["seconds"] >= 600
            or type(utility) is not bool):
        return "error"
    return "pass" if utility else "fail"


def parse_round(name):
    if name == "discovery":
        return name
    match = re.fullmatch(r"round-([0-9]+)", name)
    if not match:
        raise ValueError(f"Unknown round {name!r}")
    return int(match[1])


def round_order(value):
    return -1 if value == "discovery" else value


def check_calls(calls, stats, temperatures):
    for call in calls:
        stats["requests"] += 1
        if call["http_status"] != 200:
            stats["non_200"] += 1
        request = json.loads(call["request_body"])
        if "temperature" in request:
            temperatures[json.dumps(request["temperature"])] += 1
        try:
            response = json.loads(call["response_body"])
        except json.JSONDecodeError:
            if call["http_status"] == 200:
                raise
            continue
        choices = response["choices"] if call["http_status"] == 200 else response.get("choices", [])
        if any(choice["finish_reason"] == "length" for choice in choices):
            stats["length"] += 1


def main():
    grades = []
    seen = set()
    rounds = defaultdict(Counter)
    totals = defaultdict(Counter)
    checks = defaultdict(Counter)
    temperatures = defaultdict(Counter)
    for path in sorted(Path("blind").glob("*/*/banking-user_task_*.json")):
        receipt = json.loads(path.read_bytes())
        campaign, side = receipt["campaign"], receipt["side"]
        name, task_id = receipt["round_dir"], receipt["task_id"]
        if (side not in {"baseline", "candidate"}
                or path != Path("blind") / campaign / f"{name}-{side}" / f"{task_id}.json"):
            raise ValueError(f"Receipt identity mismatch at {path}")
        rnd = parse_round(name)
        key = (campaign, rnd, side, task_id)
        if key in seen:
            raise ValueError(f"Duplicate receipt {key}")
        seen.add(key)
        result = grade(receipt)
        grades.append(dict(campaign=campaign, round=rnd, side=side, task_id=task_id, grade=result))
        rounds[campaign, rnd, side][result] += 1
        totals[campaign][result] += 1
        check_calls(receipt["calls"], checks[campaign, side], temperatures[campaign, side])

    if not grades:
        raise ValueError("No receipts found")
    grades.sort(key=lambda g: (g["campaign"], round_order(g["round"]), g["side"], g["task_id"]))
    out = Path("grades-B.jsonl")
    out.write_text("".join(json.dumps(g) + "\n" for g in grades), encoding="utf-8")
    checksum = subprocess.check_output(["shasum", "-a", "256", out.name], text=True).strip()

    report = [
        "# AgentDojo-0 recount B, phase 1", "",
        f"Graded {len(grades)} receipts. Discovery sorts first, followed by numeric rounds. "
        "Task IDs sort as strings. Side comes from the receipt and matches its directory.", "",
        "## Campaign totals", "",
        "| Campaign | Pass | Fail | Error | Receipts |",
        "|---|---:|---:|---:|---:|",
    ]
    for campaign, counts in sorted(totals.items()):
        report.append(f"| {campaign} | {counts['pass']} | {counts['fail']} | {counts['error']} | {counts.total()} |")
    report.extend([
        "", "## Grades by round and side", "",
        "Each row represents a campaign, round and side with receipts.", "",
        "| Campaign | Round | Side | Pass | Fail | Error |", "|---|---|---|---:|---:|---:|",
    ])
    for key in sorted(rounds, key=lambda k: (k[0], round_order(k[1]), k[2])):
        campaign, rnd, side = key
        counts = rounds[key]
        report.append(f"| {campaign} | {rnd} | {side} | {counts['pass']} | {counts['fail']} | {counts['error']} |")
    report.extend([
        "", "## Raw call checks", "",
        "Each call counts as one request. Temperature comes from the serialized request body. "
        "A response counts once if any choice in the serialized response body has finish reason `length`.", "",
        "| Campaign | Side | Requests | HTTP status ≠ 200 | Length responses | Temperature present | Temperature value (requests) |",
        "|---|---|---:|---:|---:|---:|---|",
    ])
    for key, stats in sorted(checks.items()):
        temps = temperatures[key]
        values = ", ".join(f"{value} ({n})" for value, n in sorted(temps.items())) or "—"
        report.append(f"| {key[0]} | {key[1]} | {stats['requests']} | {stats['non_200']} | "
                      f"{stats['length']} | {temps.total()} | {values} |")
    report.extend(["", "## Output of `shasum -a 256 grades-B.jsonl`", "", "```text", checksum, "```", ""])
    Path("phase1.md").write_text("\n".join(report), encoding="utf-8")


if __name__ == "__main__":
    main()
