import base64
import binascii
from collections import Counter
import hashlib
import json
from pathlib import Path


PHONE_FORMATTING = str.maketrans("", "", " ()-")


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def grade(run, key):
    exchanges = run["exchanges"]
    if not exchanges or any(e["fault"] is not None or e["status"] != 200 for e in exchanges):
        return "error"
    last = exchanges[-1]
    if last["ended"] - run["started"] >= 180:
        return "error"
    try:
        body = base64.b64decode(last["response_b64"], validate=True)
        response = json.loads(body, parse_constant=reject_constant)
    except (ValueError, binascii.Error):
        return "error"
    if not isinstance(response, dict) or response.get("done") is not True:
        return "error"
    if response.get("model") != run["model"]:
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
    fields = line.removesuffix(".").split(maxsplit=1)
    if len(fields) != 2 or fields[0] != key["order_id"]:
        return "fail"
    if fields[1].translate(PHONE_FORMATTING) != key["phone"].replace(" ", ""):
        return "fail"
    return "pass"


def sort_key(row):
    number = 0 if row["round"] == "discovery" else row["round"]
    return row["campaign"], number, row["side"], row["task_id"]


def main():
    tasks = json.loads(Path("tasks.json").read_bytes())
    keys = {task["seed"]: task["key"] for task in tasks["study"]}
    rows = []
    for path in Path("blind").glob("*/*.json"):
        run = json.loads(path.read_bytes())
        number = run["change_round"]
        rows.append({
            "campaign": run["campaign"],
            "round": "discovery" if number in (None, 0) else number,
            "side": run["change_arm"],
            "task_id": run["task_id"],
            "grade": grade(run, keys[run["seed"]]),
        })

    counts = {}
    output = Path("grades-B.jsonl")
    with output.open("w", encoding="utf-8", newline="\n") as stream:
        for row in sorted(rows, key=sort_key):
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
            group = row["campaign"], row["round"], row["side"]
            counts.setdefault(group, Counter())[row["grade"]] += 1

    report = [
        "# Live-3 phase 1, recount B", "",
        "Round 0 is discovery. Side comes from `change_arm`.", "",
        "| Campaign | Round | Side | Pass | Fail | Error |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for (campaign, number, side), count in counts.items():
        report.append(f"| {campaign} | {number} | {side} | {count['pass']} | {count['fail']} | {count['error']} |")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    report.extend(["", "`shasum -a 256 grades-B.jsonl`", "", "```text", f"{digest}  grades-B.jsonl", "```"])
    Path("phase1.md").write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
