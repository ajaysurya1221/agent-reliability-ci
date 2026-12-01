"""Blind Live-2 phase 1 recount. Run with python3 -I -B -S grade_b.py."""
import base64
import binascii
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "input"
PHONE_FORMAT = str.maketrans("", "", " ()-")
REQUEST_LIMIT = 10
TOOL_LIMIT = 12
TIME_LIMIT = 180


def correct(text, key):
    line = text.strip()
    if len(line.splitlines()) != 1:
        return False
    fields = line.removesuffix(".").split(maxsplit=1)
    if len(fields) != 2:
        return False
    order_id, phone = fields
    return (order_id == key["order_id"]
            and phone.translate(PHONE_FORMAT) == key["phone"].translate(PHONE_FORMAT))


def delivery_failed(record):
    return record.get("delivery_ok") is False or bool(record.get("delivery_error"))


def grade(receipt, key):
    if delivery_failed(receipt):
        return "error", "delivery check"
    tools_used = 0
    deadline = receipt["started"] + TIME_LIMIT
    for index, exchange in enumerate(receipt["exchanges"]):
        if index >= REQUEST_LIMIT:
            return "fail", "request budget"
        if delivery_failed(exchange) or exchange["fault"] is not None:
            return "error", "recorded fault"
        if exchange["ended"] >= deadline:
            return "error", "deadline"
        if exchange["status"] != 200:
            return "error", "HTTP status"
        try:
            body = json.loads(base64.b64decode(exchange["response_b64"], validate=True))
        except (binascii.Error, ValueError, UnicodeError, TypeError):
            return "error", "unreadable response"
        if not isinstance(body, dict) or body.get("done") is not True:
            return "error", "incomplete response"
        if body.get("model") != receipt["model"]:
            return "error", "model tag"
        msg = body.get("message")
        if (not isinstance(msg, dict) or msg.get("role") != "assistant"
                or not isinstance(msg.get("content"), str)):
            return "error", "message"
        calls = msg.get("tool_calls", [])
        if not isinstance(calls, list):
            return "error", "tool calls"
        if not calls:
            return ("pass" if correct(msg["content"], key) else "fail"), "final text"
        for call in calls:
            function = call.get("function") if isinstance(call, dict) else None
            if (not isinstance(function, dict) or not isinstance(function.get("name"), str)
                    or not isinstance(function.get("arguments"), dict)):
                return "error", "malformed tool call"
            tools_used += 1
            if tools_used > TOOL_LIMIT:
                return "fail", "tool budget"
    if len(receipt["exchanges"]) == REQUEST_LIMIT:
        return "fail", "request budget"
    if tools_used >= TOOL_LIMIT:
        return "fail", "tool budget"
    raise ValueError("extract ended without a final message, recorded fault or exhausted budget")


def summarize(rows):
    counts = defaultdict(Counter)
    campaigns = Counter()
    for row in rows:
        group = row["campaign"], row["round"], row["side"]
        counts[group][row["outcome"]] += 1
        campaigns[row["campaign"]] += 1
    assert sum(sum(c.values()) for c in counts.values()) == len(rows)
    lines = ["# Live-2 blind recount B, phase 1", "",
             "Round 0 is discovery. Each receipt contributes one outcome.", "",
             "| Campaign | Round | Side | Pass | Fail | Error |",
             "|---|---:|---|---:|---:|---:|"]
    for (campaign, rnd, side), c in sorted(counts.items()):
        lines.append(f"| {campaign} | {rnd} | {side} | {c['pass']} | {c['fail']} | {c['error']} |")
    return "\n".join(lines) + "\n", campaigns


def recount(tasks, receipts):
    keys = {f"live1-{t['seed']}": t for t in tasks["study"]}
    rows = []
    reasons = Counter()
    unresolved = []
    for path, r in receipts:
        try:
            task = keys[r["task_id"]]
            if task["seed"] != r["seed"] or path.parent.name != r["campaign"]:
                raise ValueError("receipt label mismatch")
            outcome, reason = grade(r, task["key"])
            row = dict(receipt=path.name, campaign=r["campaign"], round=r["change_round"],
                       side=r["change_arm"], task_id=r["task_id"], outcome=outcome)
        except (KeyError, TypeError, ValueError) as exc:
            unresolved.append((path.name, str(exc)))
            continue
        rows.append(row)
        reasons[outcome, reason] += 1
    names = [r["receipt"] for r in rows]
    assert names == sorted(set(names))
    report, campaigns = summarize(rows)
    if unresolved:
        report += "\n## Ungraded receipts\n\n" + "".join(
            f"- {name} — {reason}\n" for name, reason in unresolved)
    payload = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows).encode()
    written = (ROOT / "grades-B.jsonl").write_bytes(payload)
    assert written == len(payload) and payload.count(b"\n") == len(rows)
    (ROOT / "phase1.md").write_text(report, encoding="utf-8")
    print("Graded", len(rows), dict(campaigns))
    print("Outcome reasons", dict(reasons))
    print("Ungraded", unresolved)
    print("SHA-256", hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    files = sorted(INPUT.glob("*/*.json"), key=lambda p: p.name)
    recount(json.loads((INPUT / "tasks.json").read_bytes()),
            ((path, json.loads(path.read_bytes())) for path in files))
