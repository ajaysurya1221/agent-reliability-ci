"""Blind Note-0 recount. Run with python3 -I -S grade_b.py."""
import base64
import binascii
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "input"
CAMPAIGNS = ("M2-CONTROL", "M2-NOTE")
PHONE_FORMAT = str.maketrans("", "", " ()-")
MAX_REQUESTS = 10
MAX_CALLS = 12
DEADLINE = 180


def grade_text(content, key):
    text = content.strip()
    if len(text.splitlines()) != 1:
        return "fail"
    fields = text.removesuffix(".").split(maxsplit=1)
    if len(fields) != 2 or fields[0] != key["order_id"]:
        return "fail"
    phone = fields[1].translate(PHONE_FORMAT)
    return "pass" if phone == key["phone"].translate(PHONE_FORMAT) else "fail"


def decoded_json(encoded):
    return json.loads(base64.b64decode(encoded, validate=True))


def valid_call(call):
    if not isinstance(call, dict):
        return False
    function = call.get("function")
    return (isinstance(function, dict)
            and isinstance(function.get("name"), str)
            and bool(function["name"])
            and isinstance(function.get("arguments"), dict))


def grade(receipt, key):
    deadline = receipt["started"] + DEADLINE
    calls_used = 0
    for number, exchange in enumerate(receipt["exchanges"], start=1):
        if number > MAX_REQUESTS:
            return "fail"
        if (exchange["fault"] is not None or exchange["status"] != 200
                or exchange["ended"] >= deadline):
            return "error"
        requested_tag = decoded_json(exchange["request_b64"])["model"]
        try:
            body = decoded_json(exchange["response_b64"])
        except (ValueError, binascii.Error, TypeError):
            return "error"
        if (not isinstance(body, dict) or body.get("done") is not True
                or body.get("model") != requested_tag):
            return "error"
        message = body.get("message")
        if (not isinstance(message, dict) or message.get("role") != "assistant"
                or not isinstance(message.get("content"), str)):
            return "error"
        calls = message.get("tool_calls", [])
        if not isinstance(calls, list) or not all(valid_call(c) for c in calls):
            return "error"
        if not calls:
            return grade_text(message["content"], key)
        calls_used += len(calls)
        if calls_used > MAX_CALLS:
            return "fail"
    if len(receipt["exchanges"]) == MAX_REQUESTS or calls_used == MAX_CALLS:
        return "fail"
    raise ValueError("receipt ends before a final answer, fault, or budget limit")


def main():
    tasks = json.loads((INPUT / "tasks.json").read_bytes())
    keys = {task["seed"]: task["key"] for task in tasks["study"]}
    counts = {}
    lines = []
    paths = sorted((p for name in CAMPAIGNS for p in (INPUT / name).glob("*.json")),
                   key=lambda p: p.name)
    for path in paths:
        receipt = json.loads(path.read_bytes())
        campaign = receipt["campaign"]
        round_number = receipt["change_round"]
        side = receipt["change_arm"]
        try:
            outcome = grade(receipt, keys[receipt["seed"]])
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
        row = dict(receipt=path.name, campaign=campaign, round=round_number,
                   side=side, task_id=receipt["task_id"], outcome=outcome)
        lines.append(json.dumps(row, separators=(",", ":")) + "\n")
        counts.setdefault((campaign, round_number, side), Counter())[outcome] += 1
    if not lines:
        raise ValueError("no receipts found")
    data = "".join(lines).encode("utf-8")
    written = (ROOT / "grades-B.jsonl").write_bytes(data)
    if written != len(data):
        raise OSError("incomplete JSONL write")
    print("campaign round side pass fail error")
    for group, results in sorted(counts.items()):
        print(*group, *(results[k] for k in ("pass", "fail", "error")))
    print("Receipts graded:", len(lines))
    print("SHA-256:", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
