import base64
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import live1_agent
import pytest
from conftest import Reply, answer, batch, server
from grade import grade
from live1_agent import HEADER, Receipt, main, run_task
from recount import main as recount_main
from recount import regrade
from tasks import MANIFEST, Task, make_task, manifest_bytes, task_text
from world import TOOLS, Row, World, build_world, canonical


def chain(world: World, task: Task) -> list[tuple[str, dict[str, str]]]:
    calls: list[tuple[str, dict[str, str]]] = []

    def lookup(name: str, /, **args: str) -> Row:
        calls.append((name, args))
        result = world.call(name, args)
        assert isinstance(result, dict)
        return result

    customer = lookup("find_customer", name=task["customer_name"])
    args = {"customer_id": customer["customer_id"]}
    calls.append(("list_orders", args))
    orders = world.call("list_orders", args)
    assert isinstance(orders, list) and 2 <= len(orders) <= 4
    assert len({row["placed"] for row in orders}) == len(orders)
    latest = max(orders, key=lambda row: row["placed"])
    order = lookup("get_order", order_id=latest["order_id"])
    warehouse = lookup("get_warehouse", warehouse_id=order["warehouse_id"])
    courier = lookup("get_courier", courier_id=warehouse["courier_id"])
    assert {"order_id": order["order_id"], "phone": courier["phone"]} == task["key"]
    return calls


def script(task: Task) -> list[Reply]:
    calls = chain(build_world(task["seed"]), task)
    return [
        *(batch(call) for call in calls),
        answer(f"{task['key']['order_id']} {task['key']['phone']}"),
    ]


def check_recount(receipt: Receipt, expected: str) -> None:
    assert receipt["grade"] == regrade(dict(receipt)) == expected


def test_tasks_and_tools() -> None:
    state = random.getstate()
    assert MANIFEST.read_bytes() == manifest_bytes()
    groups: dict[str, list[Task]] = json.loads(MANIFEST.read_bytes())
    for group, seeds in (("study", range(1001, 1017)), ("warmup", range(2001, 2009))):
        assert [task["seed"] for task in groups[group]] == list(seeds)
        for task in groups[group]:
            world = build_world(task["seed"])
            calls = chain(world, task)
            tail = [(name, args, world.call(name, args)) for name, args in calls[-2:]]
            assert not re.search(rb"O-\d{5}", canonical(tail))
            # The same warehouse/courier answers are compatible with a different latest ID.
            latest = task["key"]["order_id"]
            replacement = next(
                f"O-{n}" for n in range(10000, 100000) if f"O-{n}" not in world.orders
            )
            order = world.orders.pop(latest)
            order["order_id"] = replacement
            world.orders[replacement] = order
            for listing in world.listings.values():
                for row in listing:
                    if row["order_id"] == latest:
                        row["order_id"] = replacement
            alternative: Task = {**task, "key": {**task["key"], "order_id": replacement}}
            assert chain(world, alternative)[-2:] == calls[-2:]
            assert [(name, args, world.call(name, args)) for name, args in calls[-2:]] == tail
            for name, args in calls:
                assert world.call(name, dict.fromkeys(args, "missing")) == {"error": "not found"}
            assert (
                len(world.customers) > 1 and len({c["phone"] for c in world.couriers.values()}) > 1
            )
    assert state == random.getstate()


def test_grading() -> None:
    task = make_task(1001)
    key, world = task["key"], build_world(1001)
    order, phone = key["order_id"], key["phone"]
    other_order = next(o for o in world.orders if o != order)
    other_phone = next(c["phone"] for c in world.couriers.values() if c["phone"] != phone)

    def verify(text: str, expected: str) -> None:
        assert grade(text, key, world) == expected
        with server([answer(text)]) as (host, _):
            receipt = run_task("fixture", "base", task, urlsplit(host))
            check_recount(receipt, expected)

    good = f"{order} {phone}"
    for text in (
        good,
        f"{good}.",
        f"{order} {phone.replace('+44 7700 ', '(+44) 7700-')}",
    ):
        verify(text, "pass")
    for text in (
        "",
        order,
        phone,
        f"{good} {other_order}",
        f"{other_phone}, {good}",
        f"{order}0 {phone}",
        good + "9",
        f"{good} O-00000 +44 7700 000000",
        f"{good} correct",
        f"{other_order} {phone}",
        f"{order} {other_phone}",
        f"Please use {good}.",
        f"{order}\n{phone}",
    ):
        verify(text, "fail")


def test_exact_window_and_note() -> None:
    task = make_task(1001)
    world = build_world(task["seed"])
    calls = chain(world, task)
    scripts = script(task)
    # Two tool calls in the first assistant message must be evicted together.
    args = {"name": "Unknown Name"}
    scripts[0] = batch(calls[0], ("find_customer", args))
    recordings: dict[str, list[bytes]] = {}
    for arm in ("base", "subtle", "mixed"):
        with server(scripts) as (host, wire):
            receipt = run_task("fixture", arm, task, urlsplit(host))
            check_recount(receipt, "pass")
            assert len(wire) == len(receipt["exchanges"]) == 6
            assert receipt["final_request"] == {
                "contains_order_id": True,
                "locations": ["note"],
                "repeated_lookup_recovered": False,
            }
            recordings[arm] = wire
            width = 1 if arm == "subtle" else 2
            history: list[list[dict[str, Any]]] = []
            lines: list[list[str]] = []
            for i, (raw, evidence) in enumerate(zip(wire, receipt["exchanges"], strict=True)):
                assert raw == base64.b64decode(evidence["request_b64"])
                assert hashlib.sha256(raw).hexdigest() == evidence["request_sha256"]
                assert base64.b64decode(evidence["response_b64"]) == scripts[i].body
                assert evidence["status"] == 200 and evidence["started"] <= evidence["ended"]
                note_lines = [line for group in lines[:-width] for line in group]
                if arm == "subtle":
                    note_lines = note_lines[-2:]
                assert evidence["note_lines"] == note_lines
                system = "Use the lookup tools to answer the customer's task accurately."
                if arm == "mixed":
                    system += (
                        " Give the final answer as the order id and the phone number only, "
                        "for example: O-1234 +44 7700 901234. list_orders lists orders oldest first, "
                        "so the newest order is the last one listed."
                    )
                messages = [{"role": "system", "content": system}]
                if note_lines:
                    messages.append(
                        {
                            "role": "system",
                            "content": "Working note (earlier tool results):\n"
                            + "\n".join(note_lines),
                        }
                    )
                messages.append({"role": "user", "content": task_text(task["customer_name"])})
                for group in history[-width:]:
                    messages.extend(group)
                assert raw == canonical(
                    {
                        "model": "fixture",
                        "tools": TOOLS,
                        "messages": messages,
                        "options": {"temperature": 0.7},
                        "stream": False,
                        "think": False,
                    }
                )
                if i == 5:
                    other = "subtle" if arm == "base" else "base"
                    with pytest.raises(ValueError, match="delivery"):
                        live1_agent.check_delivery(
                            "fixture", other, task, raw, receipt["exchanges"][:i]
                        )
                    continue
                msg = json.loads(scripts[i].body)["message"]
                group = [msg]
                note: list[str] = []
                for call in msg["tool_calls"]:
                    fn = call["function"]
                    result = canonical(world.call(fn["name"], fn["arguments"])).decode()
                    group.append({"role": "tool", "tool_name": fn["name"], "content": result})
                    note.append(
                        f"- {fn['name']}({canonical(fn['arguments']).decode()}) -> {result}"
                    )
                history.append(group)
                lines.append(note)
    for base, mixed in zip(recordings["base"], recordings["mixed"], strict=True):
        request = json.loads(mixed)
        request["messages"][0] = json.loads(base)["messages"][0]
        assert canonical(request) == base


@pytest.mark.parametrize(
    ("replies", "expected"),
    [
        ([Reply(b"service unavailable", status=500)], "error"),
        ([Reply(b"not JSON")], "error"),
        ([Reply(b'{"model":"fixture","done":true,"message":{}}')], "error"),
        ([Reply(b'{"model":"fixture","message":{"role":"assistant","content":""}}')], "error"),
        ([Reply(answer("").body.replace(b"fixture", b"wrong"))], "error"),
        ([Reply(b"partial", truncate=True)], "error"),
        ([answer("")], "fail"),
        ([batch(("find_customer", {"name": "missing"}))] * 10, "fail"),
        ([batch(*[("find_customer", {"name": "missing"})] * 13)], "fail"),
    ],
)
def test_terminal_cases(replies: list[Reply], expected: str) -> None:
    with server(replies) as (host, wire):
        receipt = run_task("fixture", "base", make_task(1001), urlsplit(host))
        check_recount(receipt, expected)
        assert len(wire) == len(replies)
        assert base64.b64decode(receipt["exchanges"][-1]["response_b64"]) == replies[-1].body


def test_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("live1_agent.TASK_SECONDS", 0.1)
    with server([Reply(b"never in time", delay=0.3)]) as (host, _):
        receipt = run_task("fixture", "mixed", make_task(1001), urlsplit(host))
        check_recount(receipt, "error")
        assert receipt["terminal_reason"] == receipt["exchanges"][0]["fault"] == "deadline"


def test_last_allowed_request_and_tool_call() -> None:
    task = make_task(1001)
    call = ("find_customer", {"name": task["customer_name"]})
    # Four calls together plus eight single calls leave request ten for the answer.
    replies = [batch(call, call, call, call), *[batch(call)] * 8, script(task)[-1]]
    with server(replies) as (host, wire):
        receipt = run_task("fixture", "base", task, urlsplit(host))
        check_recount(receipt, "pass")
        assert len(wire) == 10


@pytest.mark.parametrize(
    ("arm", "corrupt"),
    [
        ("base", "omit_note"),
        ("base", "alter_note"),
        ("mixed", "inject"),
        ("base", "drop_reply"),
        ("mixed", "drop_assistant"),
    ],
)
def test_delivery_error(monkeypatch: pytest.MonkeyPatch, arm: str, corrupt: str) -> None:
    original = live1_agent.request_body

    def altered(*args: Any) -> bytes:
        body = json.loads(original(*args))
        messages = body["messages"]
        if len(args[4]):  # First eviction.
            if corrupt == "omit_note":
                del messages[1]
            elif corrupt == "alter_note":
                messages[1]["content"] += " extra"
            elif corrupt == "inject":
                messages.insert(1, {"role": "system", "content": "carry the answer"})
            elif corrupt == "drop_reply":
                messages.pop()
            else:
                del messages[-2]
        return canonical(body)

    monkeypatch.setattr(live1_agent, "request_body", altered)
    task = make_task(1001)
    with server(script(task)) as (host, wire):
        receipt = run_task("fixture", arm, task, urlsplit(host))
        check_recount(receipt, "error")
        assert len(wire) == 3
        assert receipt["terminal_reason"] == "delivery"
        assert receipt["delivery_scope"] == "API-request delivery"


def test_mixed_recovery() -> None:
    task = make_task(1001)
    replies = script(task)
    order = task["key"]["order_id"]
    lookup = json.loads(replies[2].body)
    lookup["message"].update(content=order + HEADER, thinking=order)
    replies.insert(-1, Reply(canonical(lookup)))
    with server(replies) as (host, _):
        receipt = run_task("fixture", "mixed", task, urlsplit(host))
        check_recount(receipt, "pass")
        assert receipt["final_request"] == {
            "contains_order_id": True,
            "locations": [
                "assistant content",
                "assistant thinking",
                "note",
                "tool result",
                "tool-call arguments",
            ],
            "repeated_lookup_recovered": True,
        }


def launch(
    root: Path,
    receipts: Path,
    monkeypatch: pytest.MonkeyPatch,
    n: int | None,
    side: str | None,
    arm: str,
) -> Path:
    group = "warmup" if n is None else "study"
    tasks: list[Task] = json.loads(MANIFEST.read_bytes())[group]
    directory = root / ("discovery" if n == 0 else f"round-{n:03d}" if n else "warmup")
    directory.mkdir(parents=True, exist_ok=True)
    out = directory / f"{side}.jsonl"
    if n is not None:
        monkeypatch.setenv("ARCI_CHANGE_ROUND", str(n))
        monkeypatch.setenv("ARCI_CHANGE_ARM", str(side))
    scripts = [script(task)[-1] for task in tasks]
    scripts[:2] = [answer(""), Reply(b"unavailable", status=500)]
    with server(scripts) as (host, wire):
        assert (
            main(
                [
                    "--model",
                    "fixture",
                    "--arm",
                    arm,
                    "--tasks",
                    group,
                    "--host",
                    host,
                    "--receipts",
                    str(receipts),
                    "--out",
                    str(out),
                ]
            )
            == 0
        )
        assert len(wire) == len(tasks)
    rows = [json.loads(line) for line in out.read_bytes().splitlines()]
    assert [r["task_id"] for r in rows] == [f"live1-{t['seed']}" for t in tasks]
    assert [r["outcome"] for r in rows] == ["fail", "error", *(["pass"] * (len(tasks) - 2))]
    return out


def test_warmup_and_exclusive_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    receipts = tmp_path / "receipts"
    out = launch(tmp_path, receipts, monkeypatch, None, None, "base")
    manifest = json.loads((receipts / "fixture-rwarmup-none-launch.json").read_bytes())
    assert manifest["warmup_admission"] == "invalid"
    assert manifest["jsonl_sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert len(set(manifest["receipts"])) == len(manifest["task_ids"]) == 8
    path = receipts / "fixture-rwarmup-none-base-live1-2001.json"
    previous = path.read_bytes()
    assert json.loads(previous)["change_round"] is json.loads(previous)["change_arm"] is None
    args = [
        "--model",
        "fixture",
        "--tasks",
        "warmup",
        "--arm",
        "base",
        "--receipts",
        str(receipts),
        "--out",
        str(out),
    ]
    with server([]) as (host, wire):
        for _ in range(2):
            with pytest.raises(FileExistsError):
                main([*args, "--host", host])
            (receipts / "fixture-rwarmup-none-launch.json").unlink()
        assert not wire and path.read_bytes() == previous


@pytest.mark.parametrize("label", [None, "x/y", "x" * 41, "x\n", ""])
def test_campaign_required(label: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    if label is None:
        monkeypatch.delenv("LIVE1_CAMPAIGN")
    else:
        monkeypatch.setenv("LIVE1_CAMPAIGN", label)
    with pytest.raises(ValueError):
        live1_agent.identity()


def test_snapshot_recount(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, receipts = tmp_path / "campaign", tmp_path / "receipts"
    for n, side, arm in [
        (0, "baseline", "base"),
        (1, "baseline", "base"),
        (1, "candidate", "mixed"),
    ]:
        out = launch(root, receipts, monkeypatch, n, side, arm)
        out.with_suffix(".snapshot.jsonl").write_bytes(out.read_bytes())
    (root / "round-001" / "decision.json").write_text('{"verdict": "BLOCK", "stopped_at_round": 1}')
    (root / "verdict.txt").write_text("VERDICT: BLOCK (exit 1)\n")
    plan = {
        side: f"python harness --model fixture --arm {arm} --campaign=fixture"
        for side, arm in (("baseline", "base"), ("candidate", "mixed"))
    }
    (root / "plan.json").write_text(json.dumps(plan))
    args = [str(root), str(receipts)]
    assert recount_main(args) == 0
    report = capsys.readouterr().out
    assert "discovery_audited=16 scored=32" in report
    for side in ("baseline", "candidate"):
        assert f"round=1 side={side} passes=14/16" in report
        assert f"side={side} family_passes last=6 not_last=8" in report
    candidate = root / "round-001" / "candidate.snapshot.jsonl"
    raw = candidate.read_bytes()
    candidate.write_bytes(raw + b" ")
    assert recount_main(args) == 1
    candidate.unlink()
    assert recount_main(args) == 1
    candidate.write_bytes(raw)
    path = receipts / "fixture-r1-candidate-mixed-live1-1001.json"
    original = path.read_bytes()
    path.unlink()
    assert recount_main(args) == 1
    path.write_bytes(original)
    extra = receipts / "extra.json"
    extra.write_bytes(original)
    assert recount_main(args) == 1
    extra.unlink()
    obj = json.loads(original)
    obj["exchanges"][0]["request_sha256"] = "0" * 64
    path.write_bytes(canonical(obj))
    assert recount_main(args) == 1
    obj = json.loads(original)
    obj["exchanges"][0]["response_b64"] = base64.b64encode(
        script(make_task(1001))[-1].body
    ).decode()
    obj["grade"] = "pass"
    obj["terminal_reason"] = "correct"
    path.write_bytes(canonical(obj))
    assert recount_main(args) == 1
    path.write_bytes(original)
    (root / "verdict.txt").unlink()
    assert recount_main(args) == 1  # campaign state unknown without the transcript
    (root / "verdict.txt").write_text("VERDICT: PASS (exit 0)\n")
    assert recount_main(args) == 1  # transcript disagrees with the final decision
    # A cancelled campaign may end in an undecided round.
    (root / "verdict.txt").write_text(
        "ERROR: the campaign was cancelled, so there is no verdict.\n"
    )
    partial = launch(root, receipts, monkeypatch, 2, "baseline", "base")
    partial.with_suffix(".stdout").touch()
    (receipts / "fixture-r2-baseline-base-live1-1001.json").write_bytes(b"")
    assert recount_main(args) == 0
    assert "partial fixture-r2-baseline" in capsys.readouterr().out
    (receipts / "fixture-r0-baseline-base-live1-1001.json").unlink()
    assert recount_main(args) == 1


@pytest.mark.parametrize(("passes", "admission"), [(5, "capability_miss"), (6, "admitted")])
def test_warmup_admission(tmp_path: Path, passes: int, admission: str) -> None:
    tasks = json.loads(MANIFEST.read_bytes())["warmup"]
    replies = [script(task)[-1] for task in tasks[:passes]] + [answer("")] * (8 - passes)
    args = [
        "--tasks",
        "warmup",
        "--model",
        "fixture",
        "--receipts",
        str(tmp_path),
        "--out",
        str(tmp_path / "warmup.jsonl"),
    ]
    with server(replies) as (host, _):
        with pytest.raises(SystemExit):
            main([*args, "--host", host, "--arm", "mixed"])
        assert main([*args, "--host", host, "--arm", "base"]) == 0
    manifest = json.loads((tmp_path / "fixture-rwarmup-none-launch.json").read_bytes())
    assert manifest["warmup_admission"] == admission
