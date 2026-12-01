"""Run one arm of Live-2, recording the bytes on each side of /api/chat."""

import argparse
import base64
import hashlib
import http.client
import json
import os
import re
import tempfile
import time
from collections import Counter, deque
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import SplitResult

from env_record import DEFAULT_HOST, Attempt, origin, post
from grade import grade
from tasks import MANIFEST, Task, task_text
from world import TOOLS, build_world, canonical

HEADER = "Working note (earlier tool results):"
SYSTEM = "Use the lookup tools to answer the customer's task accurately."
SYSTEM_MIXED = SYSTEM + (
    " Give the final answer as the order id and the phone number only, for example: "
    "O-1234 +44 7700 901234. list_orders lists orders oldest first, so the newest order is "
    "the last one listed."
)
PLANTED_TASKS = ("live1-1001", "live1-1002", "live1-1003")
# System message, recent whole exchanges, and maximum evicted lines (None keeps all).
ARM_SETTINGS: dict[str, tuple[str, int, int | None]] = {
    "base": (SYSTEM, 2, None),
    "subtle": (SYSTEM, 1, 2),
    "mixed": (SYSTEM_MIXED, 2, None),
    "planted": (SYSTEM, 2, None),
}
MAX_REQUESTS = 10
MAX_CALLS = 12
TASK_SECONDS = 180
Message = dict[str, Any]


class Recovery(TypedDict):
    contains_order_id: bool
    locations: list[str]
    repeated_lookup_recovered: bool


class Receipt(TypedDict):
    campaign: str
    change_round: int | None
    change_arm: str | None
    delivery_scope: str
    terminal_reason: str
    final_request: Recovery | None
    model: str
    arm: str
    task_id: str
    seed: int
    started: float
    exchanges: list[Attempt]
    final_text: str | None
    grade: str


def parse(raw: bytes, model: str) -> Message:
    payload = json.loads(raw.decode("utf-8"))
    if (
        not isinstance(payload, dict)
        or "error" in payload
        or payload.get("done") is not True
        or payload.get("model") != model
    ):
        raise ValueError("invalid chat envelope")
    message = payload.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("missing assistant message")
    calls = message.get("tool_calls", [])
    if (
        not isinstance(message.get("thinking", ""), str)
        or not isinstance(calls, list)
        or not isinstance(message.get("content", ""), str)
    ):
        raise ValueError("invalid assistant response")
    if not calls and "content" not in message:
        raise ValueError("missing final content")
    for call in calls:
        function = call.get("function") if isinstance(call, dict) else None
        if (
            not isinstance(function, dict)
            or not isinstance(function.get("name"), str)
            or not isinstance(function.get("arguments"), dict)
        ):
            raise ValueError("invalid tool call")
    canonical(message)  # Verify that every field can be serialized into the next request.
    return message


def keeps_note(arm: str, task: Task) -> bool:
    return arm != "planted" or f"live1-{task['seed']}" not in PLANTED_TASKS


def request_body(
    model: str,
    arm: str,
    task: Task,
    window: deque[tuple[list[Message], list[str]]],
    note: list[str],
) -> bytes:
    messages: list[Message] = [{"role": "system", "content": ARM_SETTINGS[arm][0]}]
    if note and keeps_note(arm, task):
        messages.append({"role": "system", "content": HEADER + "\n" + "\n".join(note)})
    messages.append({"role": "user", "content": task_text(task["customer_name"])})
    for exchange, _lines in window:
        messages.extend(exchange)
    return canonical(
        {
            "model": model,
            "messages": messages,
            "tools": TOOLS,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.7},
        }
    )


def check_delivery(model: str, arm: str, task: Task, body: bytes, prior: list[Attempt]) -> None:
    world = build_world(task["seed"])
    system, width, cap = ARM_SETTINGS[arm]
    batches: list[list[Message]] = []
    note_lines: list[str] = []
    for index, attempt in enumerate(prior):
        assistant = json.loads(base64.b64decode(attempt["response_b64"]))["message"]
        batch = [assistant]
        for call in assistant["tool_calls"]:
            fn = call["function"]
            args, name = fn["arguments"], fn["name"]
            result = canonical(world.call(name, args)).decode()
            batch.append(dict(role="tool", tool_name=name, content=result))
            if index < len(prior) - width:
                note_lines.append(f"- {name}({canonical(args).decode()}) -> {result}")
        batches.append(batch)
    expected: list[Message] = [dict(role="system", content=system)]
    if cap is not None:
        note_lines = note_lines[-cap:]
    if note_lines and keeps_note(arm, task):
        expected.append(dict(role="system", content="\n".join([HEADER, *note_lines])))
    expected.append(dict(role="user", content=task_text(task["customer_name"])))
    for batch in batches[-width:]:
        expected.extend(batch)
    if body != canonical(
        dict(
            model=model,
            messages=expected,
            tools=TOOLS,
            stream=False,
            think=False,
            options={"temperature": 0.7},
        )
    ):
        raise ValueError("delivery")


def recovery(body: bytes, order: str, recovered: bool) -> Recovery:
    needle = order.encode()
    locations: set[str] = set()
    for msg in json.loads(body)["messages"]:
        if needle not in canonical(msg):
            continue
        if msg["role"] == "assistant":
            for field in ("content", "thinking"):
                if order in msg.get(field, ""):
                    locations.add("assistant " + field)
            for call in msg.get("tool_calls", []):
                if needle in canonical(call["function"]["arguments"]):
                    locations.add("tool-call arguments")
            if needle in canonical(
                {k: v for k, v in msg.items() if k not in ("content", "thinking", "tool_calls")}
            ):
                locations.add("other")
        elif msg["role"] == "tool":
            locations.add("tool result")
        elif msg["role"] == "system" and msg["content"].startswith(HEADER):
            locations.add("note")
        else:
            locations.add("other")
    if needle in body and not locations:
        locations.add("other")
    return Recovery(
        contains_order_id=needle in body,
        locations=sorted(locations),
        repeated_lookup_recovered=recovered,
    )


def identity() -> tuple[str, int | None, str | None]:
    campaign = os.environ.get("LIVE2_CAMPAIGN", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", campaign):
        raise ValueError("invalid or missing LIVE2_CAMPAIGN")
    number, side = os.getenv("ARCI_CHANGE_ROUND"), os.getenv("ARCI_CHANGE_ARM")
    if number is None and side is None:
        return campaign, None, None
    if (
        number is None
        or not re.fullmatch(r"0|[1-9][0-9]*", number)
        or side not in ("baseline", "candidate")
        or (number == "0" and side != "baseline")
    ):
        raise ValueError("invalid check-change launch identity")
    return campaign, int(number), side


def run_task(model: str, arm: str, task: Task, host: SplitResult) -> Receipt:
    campaign, number, side = identity()
    started = time.monotonic()
    deadline = started + TASK_SECONDS
    receipt: Receipt = {
        "campaign": campaign,
        "change_round": number,
        "change_arm": side,
        "delivery_scope": "API-request delivery",
        "final_request": None,
        "terminal_reason": "incomplete",
        "model": model,
        "arm": arm,
        "task_id": f"live1-{task['seed']}",
        "seed": task["seed"],
        "started": started,
        "exchanges": [],
        "final_text": None,
        "grade": "error",
    }
    world = build_world(task["seed"])
    window: deque[tuple[list[Message], list[str]]] = deque()
    note: list[str] = []
    calls_used = 0
    seen_lookups: set[bytes] = set()
    recovered = False
    for _ in range(MAX_REQUESTS):
        body = request_body(model, arm, task, window, note)
        start = time.monotonic()
        attempt: Attempt = {
            "request_b64": base64.b64encode(body).decode(),
            "request_sha256": hashlib.sha256(body).hexdigest(),
            "response_b64": "",
            "started": start,
            "ended": start,
            "status": None,
            "note_lines": note.copy(),
            "fault": None,
        }
        receipt["exchanges"].append(attempt)
        try:
            check_delivery(model, arm, task, body, receipt["exchanges"][:-1])
        except (ValueError, LookupError, TypeError, RecursionError):
            attempt["fault"] = "delivery"
        else:
            receipt["final_request"] = recovery(body, task["key"]["order_id"], recovered)
            try:
                post(host, body, deadline, attempt)
            except TimeoutError:
                attempt["fault"] = "deadline"
            except (OSError, http.client.HTTPException, ValueError):
                attempt["fault"] = "transport"
        attempt["ended"] = time.monotonic()
        reason = attempt["fault"]
        if reason != "delivery" and attempt["ended"] >= deadline:
            reason = attempt["fault"] = "deadline"
        if reason is None and attempt["status"] != 200:
            reason = "http_status"
        if reason is not None:
            receipt.update(grade="error", terminal_reason=reason)
            break
        try:
            message = parse(base64.b64decode(attempt["response_b64"]), model)
        except (ValueError, RecursionError):
            receipt.update(grade="error", terminal_reason="invalid_response")
            break
        calls = message.get("tool_calls", [])
        if not calls:
            text = message["content"]
            receipt["final_text"] = text
            receipt["grade"] = grade(text, task["key"], world)
            receipt["terminal_reason"] = (
                "correct"
                if receipt["grade"] == "pass"
                else "wrong_text"
                if text.strip()
                else "empty_text"
            )
            break
        calls_used += len(calls)
        if calls_used > MAX_CALLS:
            receipt.update(grade="fail", terminal_reason="tool_budget")
            break
        exchange = [message]
        lines: list[str] = []
        for call in calls:
            function = call["function"]
            name, args = function["name"], function["arguments"]
            result = canonical(world.call(name, args)).decode()
            lookup = canonical([name, args])
            if lookup in seen_lookups and task["key"]["order_id"] in result:
                recovered = True
            seen_lookups.add(lookup)
            exchange.append({"role": "tool", "tool_name": name, "content": result})
            lines.append(f"- {name}({canonical(args).decode()}) -> {result}")
        window.append((exchange, lines))
        if len(window) > ARM_SETTINGS[arm][1]:
            _, evicted = window.popleft()
            if keeps_note(arm, task):
                note.extend(evicted)
                cap = ARM_SETTINGS[arm][2]
                if cap is not None:
                    del note[:-cap]
    else:
        receipt.update(grade="fail", terminal_reason="request_budget")
    return receipt


def exclusive_publish(path: Path, data: bytes) -> None:
    """Create PATH exclusively with complete contents: write a temporary file, then hard-link
    it into place (fails if PATH exists), so a kill never leaves an empty or partial PATH."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".partial", delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        temp_path.write_bytes(data)
        os.link(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.close()
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--arm", choices=ARM_SETTINGS, required=True)
    parser.add_argument("--tasks", choices=["study", "warmup"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--campaign", help="bind the environment label to the ARCI plan")
    args = parser.parse_args(argv)
    try:
        host = origin(args.host)
        campaign, number, side = identity()
        if args.campaign is not None and args.campaign != campaign:
            raise ValueError("campaign label disagrees with launch environment")
        if args.tasks == "study" and number is None:
            raise ValueError("study requires check-change identity")
        if (side in (None, "baseline")) and args.arm != "base":
            raise ValueError("admission warm-up and baseline require base")
    except ValueError as exc:
        parser.error(str(exc))
    tasks: list[Task] = json.loads(MANIFEST.read_bytes())[args.tasks]
    started = time.monotonic()
    rows: list[bytes] = []
    counts: Counter[str] = Counter()
    prefix = f"{campaign}-r{number if number is not None else 'warmup'}-{side or 'none'}"
    ids = [f"live1-{task['seed']}" for task in tasks]
    names = [f"{prefix}-{args.arm}-{task_id}.json" for task_id in ids]
    manifest = dict(
        campaign=campaign,
        change_round=number,
        change_arm=side,
        arm=args.arm,
        model=args.model,
        task_ids=ids,
        receipts=names,
        jsonl_sha256=None,
        terminal_state="incomplete",
    )
    args.receipts.mkdir(parents=True, exist_ok=True)
    launch = args.receipts / f"{prefix}-launch.json"
    exclusive_publish(launch, canonical(manifest) + b"\n")
    for task, task_id, name in zip(tasks, ids, names, strict=True):
        # Reserve the name exclusively with a valid JSON marker, then replace it atomically,
        # so a cancelled launch leaves a readable "incomplete" receipt, never an empty file.
        marker = dict(
            state="incomplete",
            campaign=campaign,
            change_round=number,
            change_arm=side,
            arm=args.arm,
            model=args.model,
            task_id=task_id,
        )
        exclusive_publish(args.receipts / name, canonical(marker) + b"\n")
        receipt = run_task(args.model, args.arm, task, host)
        atomic_write(args.receipts / name, canonical(receipt) + b"\n")
        outcome = receipt["grade"]
        counts[outcome] += 1
        rows.append(canonical({"task_id": receipt["task_id"], "outcome": outcome}) + b"\n")
    data = b"".join(rows)
    atomic_write(args.out, data)
    manifest.update(jsonl_sha256=hashlib.sha256(data).hexdigest(), terminal_state="complete")
    if number is None:
        admission = "invalid"
        if len(set(ids)) == 8 and counts["error"] == 0:
            admission = "admitted" if counts["pass"] >= 6 else "capability_miss"
        manifest["warmup_admission"] = admission
    atomic_write(launch, canonical(manifest) + b"\n")
    print(
        f"pass={counts['pass']} fail={counts['fail']} error={counts['error']} "
        f"seconds={time.monotonic() - started:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
