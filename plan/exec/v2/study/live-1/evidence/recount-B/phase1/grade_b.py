"""Independently grade Live-1 blind receipts from the current directory."""

import base64
import binascii
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def grade(receipt, key):
    exchanges = receipt["exchanges"]
    if not exchanges or any(
        item["fault"] is not None or item["status"] != 200 for item in exchanges
    ):
        return "error"
    last = exchanges[-1]
    if last["ended"] - receipt["started"] >= 180:
        return "error"
    try:
        raw = base64.b64decode(last["response_b64"], validate=True)
        response = json.loads(raw, parse_constant=reject_constant)
    except (ValueError, binascii.Error):
        return "error"
    if (
        not isinstance(response, dict)
        or response.get("done") is not True
        or response.get("model") != receipt["model"]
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
    line = content.strip()
    if len(line.splitlines()) != 1:
        return "fail"
    fields = re.split(r"\s+", line.removesuffix("."), maxsplit=1)
    if len(fields) != 2 or fields[0] != key["order_id"]:
        return "fail"
    phone = fields[1].translate(str.maketrans("", "", " ()-"))
    return "pass" if phone == key["phone"].replace(" ", "") else "fail"


def sort_key(row):
    number = row["round"]
    return row["campaign"], 0 if number == "discovery" else number, row["side"], row["task_id"]


def main():
    manifest = json.loads(Path("tasks.json").read_bytes())
    keys = {task["seed"]: task["key"] for task in manifest["study"]}
    rows = []
    for path in Path("blind").glob("*/*.json"):
        receipt = json.loads(path.read_bytes())
        number = receipt["change_round"]
        rows.append({
            "campaign": receipt["campaign"],
            "round": "discovery" if number in (0, None) else number,
            "side": receipt["change_arm"],
            "task_id": receipt["task_id"],
            "grade": grade(receipt, keys[receipt["seed"]]),
        })
    rows.sort(key=sort_key)
    groups = defaultdict(Counter)
    with Path("grades-B.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, separators=(",", ":")) + "\n")
            groups[row["campaign"], row["round"], row["side"]][row["grade"]] += 1

    checksum = subprocess.check_output(["shasum", "-a", "256", "grades-B.jsonl"], text=True)
    report = [
        "# Live-1 recount B, phase 1",
        "",
        f"Graded {len(rows):,} receipts. Round 0 is discovery. Side comes from `change_arm`.",
        "",
        "| Campaign | Round | Side | Pass | Fail | Error |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for (campaign, number, side), counts in groups.items():
        report.append(
            f"| {campaign} | {number} | {side} | "
            f"{counts['pass']} | {counts['fail']} | {counts['error']} |"
        )
    report.extend(["", "```text", checksum.rstrip("\n"), "```", ""])
    Path("phase1.md").write_text("\n".join(report), encoding="utf-8")


if __name__ == "__main__":
    main()
