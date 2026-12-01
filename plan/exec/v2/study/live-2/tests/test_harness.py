import base64
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import live2_agent
import pytest
from conftest import Reply, answer, batch, fixture_command, pin_stage, register_fixture, server
from grade import grade
from live2_agent import HEADER, Receipt, main, run_task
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
                        "for example: O-1234 +44 7700 901234. list_orders lists orders oldest "
                        "first, so the newest order is the last one listed."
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
                    other = "planted" if arm == "base" else "base"
                    with pytest.raises(ValueError, match="delivery"):
                        live2_agent.check_delivery(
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
    monkeypatch.setattr("live2_agent.TASK_SECONDS", 0.1)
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
    original = live2_agent.request_body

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

    monkeypatch.setattr(live2_agent, "request_body", altered)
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
    group: str | None = None,
) -> Path:
    group = group or ("warmup" if n is None else "study")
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
        monkeypatch.delenv("LIVE2_CAMPAIGN")
    else:
        monkeypatch.setenv("LIVE2_CAMPAIGN", label)
    with pytest.raises(ValueError):
        live2_agent.identity()


def in_process_rule(_spec: str, operation: str, payload: dict[str, Any]) -> dict[str, Any]:
    from recount_package import canonical_design

    assert operation == "rule"
    return canonical_design(**payload)


def release_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    import recount

    from arci.suite_schedule import arm_order

    monkeypatch.setattr(recount, "package_check", in_process_rule)
    root = tmp_path / "campaigns" / "fixture" / "campaign"
    receipts = root.parent / "receipts"
    for n, side, arm in [
        (0, "baseline", "base"),
        (1, "baseline", "base"),
        (1, "candidate", "mixed"),
    ]:
        out = launch(root, receipts, monkeypatch, n, side, arm)
        out.with_suffix(".snapshot.jsonl").write_bytes(out.read_bytes())
    (root / "verdict.txt").write_text("VERDICT: BLOCK (exit 1)\n")
    plan: dict[str, Any] = {
        side: fixture_command(arm, "study")
        for side, arm in (("baseline", "base"), ("candidate", "mixed"))
    }
    ids = [f"live1-{t['seed']}" for t in json.loads(MANIFEST.read_bytes())["study"]]
    plan.update(format="jsonl", timeout_seconds=7200, max_rounds=25, tasks=ids, margin="1/10")
    rule = dict(
        schema_version="arci-outcomes/1", max_rounds=25, tasks=ids, margin="1/10", alpha="1/20"
    )
    rule.update(
        stakes=["1/4", "1/2"],
        suite_id="imported-outcomes",
        fixed_before_runs=True,
        max_errored_pairs=4,
    )
    digest = hashlib.sha256(canonical(rule)).hexdigest()
    plan["arm_order"] = [arm_order(digest, 0, n) for n in range(1, plan["max_rounds"] + 1)]
    plan["rule_sha256"] = digest
    (root / "rule.sha256").write_text(digest)
    (root / "round-001" / "decision.json").write_text(
        json.dumps(
            dict(
                verdict="BLOCK",
                stopped_at_round=1,
                schema_version="arci-outcomes/1",
                rule_sha256=digest,
                rule=dict(rule, score=None, pass_at_least=None),
            )
        )
    )
    (root / "rule.yaml").write_text(json.dumps(rule))
    register_fixture(tmp_path, monkeypatch, kind="MIXED", cap=25, tasks="study", options=[])
    (root / "plan.json").write_text(json.dumps(plan))
    return root


def test_snapshot_recount(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import recount

    root = release_store(tmp_path, monkeypatch)
    receipts = root.parent / "receipts"
    plan = json.loads((root / "plan.json").read_bytes())
    rule = json.loads((root / "rule.yaml").read_bytes())
    ids = rule["tasks"]
    args = [str(root), str(receipts), "--label", "fixture"]
    assert recount_main(args) == 0
    report = capsys.readouterr().out
    assert "canonical_rule_source=3.0.0" in report
    with monkeypatch.context() as offline:
        wheel = tmp_path / "rc.whl"
        wheel.touch()
        pin_stage(tmp_path / "harness", offline, wheel)
        offline.setenv("LIVE2_RC_WHEEL", str(wheel))

        def rc_only(spec: str, operation: str, payload: dict[str, Any]) -> dict[str, Any]:
            if spec == recount.RELEASE:
                raise recount.PackageUnavailable("3.0.0 missing offline")
            assert spec == str(wheel) and payload["rc"] is False
            return in_process_rule(spec, operation, payload)

        offline.setattr(recount, "package_check", rc_only)
        assert recount_main(args) == 0
        assert "canonical_rule_source=RC v1-compatible fallback" in capsys.readouterr().out
    # Restore the fixture bytes paired with the release-only registration pin.
    pin_stage(tmp_path / "harness", monkeypatch)
    assert "discovery_audited=16 scored=32" in report
    for side in ("baseline", "candidate"):
        assert f"round=1 side={side} passes=14/16" in report
        assert f"side={side} family_passes last=6 not_last=8" in report
    for path, original, changes, message in (
        ("rule.yaml", rule, {"stakes": ["1/3"]}, "stakes"),
        ("rule.yaml", rule, {"max_errored_pairs": 5}, "max_errored_pairs"),
        ("rule.yaml", rule, {"fixed_before_runs": 1}, "fixed_before_runs"),
        ("rule.yaml", rule, {"extra": None}, "extra"),
        ("plan.json", plan, {"rule_sha256": "0" * 64}, "rule digest"),
        ("plan.json", plan, {"format": "csv"}, "format"),
        ("plan.json", plan, {"timeout_seconds": 7199}, "timeout_seconds"),
        ("plan.json", plan, {"budget": {"max_launches": 4}}, "budget"),
        ("plan.json", plan, {"max_rounds": 26}, "max_rounds"),
        ("rule.yaml", rule, {"max_rounds": 26}, "max_rounds"),
        ("plan.json", plan, {"tasks": ids[:-1]}, "tasks"),
        ("rule.yaml", rule, {"tasks": ids[1:]}, "tasks"),
        ("rule.yaml", rule, {"schema_version": "arci-change/2"}, "schema_version"),
        ("plan.json", plan, {"baseline": fixture_command("mixed", "study")}, "baseline command"),
        ("plan.json", plan, {"candidate": fixture_command("mixed", "warmup")}, "candidate command"),
        (
            "plan.json",
            plan,
            {"candidate": plan["candidate"] + " --model other"},
            "candidate command",
        ),
        (
            "plan.json",
            plan,
            {"candidate": plan["candidate"].replace("model fixture", "model other")},
            "candidate command",
        ),
    ):
        (root / path).write_text(json.dumps({**original, **changes}))
        assert recount_main(args) == 1
        assert message in capsys.readouterr().out
        (root / path).write_text(json.dumps(original))
    assert recount_main([str(root), str(receipts), "--label", "unknown"]) == 1
    assert recount_main([str(root.parent), str(receipts), "--label", "fixture"]) == 1
    with monkeypatch.context() as changed:
        changed.setenv("LIVE2_EXPECTED_SHA256", "0" * 64)
        assert recount_main(args) == 1
    command_path = root.parent / "command.json"
    raw_command = command_path.read_bytes()
    command_path.write_text(json.dumps([*json.loads(raw_command), "--max-minutes=1"]))
    assert recount_main(args) == 1
    command_path.write_bytes(raw_command)
    for field in ("model", "arm"):
        launch_path = receipts / "fixture-r1-candidate-launch.json"
        data = launch_path.read_bytes()
        launch_path.write_text(json.dumps({**json.loads(data), field: "other"}))
        assert recount_main(args) == 1
        assert "launch receipt differs" in capsys.readouterr().out
        launch_path.write_bytes(data)
    caps = tmp_path / "harness" / "caps.json"
    data = caps.read_bytes()
    caps.write_bytes(data + b" ")
    assert recount_main(args) == 1
    assert "caps.json SHA-256" in capsys.readouterr().out
    caps.write_bytes(data)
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
    decision_path = root / "round-001/decision.json"
    decision = json.loads(decision_path.read_bytes())
    decision_path.write_text(json.dumps({**decision, "verdict": "INCONCLUSIVE"}))
    partial.unlink()  # The agent publishes raw JSONL only after completing every task.
    partial.with_suffix(".stdout").touch()
    launch_path = receipts / "fixture-r2-baseline-launch.json"
    interrupted = json.loads(launch_path.read_bytes())
    interrupted.update(terminal_state="incomplete", jsonl_sha256=None)
    launch_path.write_text(json.dumps(interrupted))
    path = receipts / "fixture-r2-baseline-base-live1-1016.json"
    obj = json.loads(path.read_bytes())
    marker = {
        k: obj[k] for k in ("campaign", "change_round", "change_arm", "arm", "model", "task_id")
    }
    path.write_text(json.dumps(dict(marker, state="incomplete")))
    assert recount_main(args) == 0
    assert "partial fixture-r2-baseline" in capsys.readouterr().out
    obj["grade"] = "pass" if obj["grade"] == "fail" else "fail"
    path.write_text(json.dumps(obj))
    assert recount_main(args) == 1
    assert "stored grade differs" in capsys.readouterr().out
    obj.update(grade="error", terminal_reason="delivery")
    attempt = obj["exchanges"][0]
    obj["exchanges"] = [
        dict(
            attempt,
            fault="delivery",
            request_b64="e30=",
            request_sha256=hashlib.sha256(b"{}").hexdigest(),
        )
    ]
    path.write_text(json.dumps(obj))
    assert recount_main(args) == 1
    assert "scored=32 delivery_errors=1" in capsys.readouterr().out
    path.write_text(json.dumps(dict(marker, state="incomplete")))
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


@pytest.mark.parametrize("seed", [*range(1001, 1017), *range(2001, 2009)])
def test_planted_request_bytes(seed: int) -> None:
    task = make_task(seed)
    replies = script(task)
    with server(replies) as (host, base):
        check_recount(run_task("fixture", "base", task, urlsplit(host)), "pass")
    with server(replies) as (host, planted):
        receipt = run_task("fixture", "planted", task, urlsplit(host))
    check_recount(receipt, "pass")
    dropped = seed in (1001, 1002, 1003)
    for index, (original, actual) in enumerate(zip(base, planted, strict=True)):
        if not dropped or index < 3:
            assert actual == original
            continue
        expected = json.loads(original)
        note = expected["messages"].pop(1)
        assert note["role"] == "system" and note["content"].startswith(HEADER)
        assert actual == canonical(expected)
        assert receipt["exchanges"][index]["note_lines"] == []
        with pytest.raises(ValueError, match="delivery"):
            live2_agent.check_delivery(
                "fixture", "planted", task, original, receipt["exchanges"][:index]
            )


def test_study_without_identity(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(
            [
                "--model",
                "fixture",
                "--arm",
                "base",
                "--tasks",
                "study",
                "--out",
                str(tmp_path / "out"),
                "--receipts",
                str(tmp_path),
            ]
        )


def test_rc_warmup_recount(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import recount

    from arci.suite_schedule import arm_order

    monkeypatch.setattr(recount, "package_check", in_process_rule)

    campaign = tmp_path / "campaigns" / "fixture" / "campaign"
    receipts = campaign.parent / "receipts"
    for n, side, arm in (
        (0, "baseline", "base"),
        (1, "baseline", "base"),
        (1, "candidate", "planted"),
    ):
        out = launch(campaign, receipts, monkeypatch, n, side, arm, "warmup")
        out.rename(out.with_suffix(".snapshot.jsonl"))
        manifest = json.loads((receipts / f"fixture-r{n}-{side}-launch.json").read_bytes())
        assert "warmup_admission" not in manifest
    plan: dict[str, Any] = {
        side: fixture_command(arm, "warmup")
        for side, arm in (("baseline", "base"), ("candidate", "planted"))
    }
    ids = [f"live1-{t['seed']}" for t in json.loads(MANIFEST.read_bytes())["warmup"]]
    plan.update(format="jsonl", timeout_seconds=7200, max_rounds=80, tasks=ids, margin="1/10")
    (campaign / "verdict.txt").write_text("VERDICT: BLOCK (exit 1)\n")
    rule = dict(
        schema_version="arci-change/2",
        max_rounds=80,
        tasks=ids,
        floor="4/5",
        cluster="round",
        critical=["live1-2003"],
        critical_margin="1/10",
        margin="1/10",
        alpha="1/20",
    )
    rule.update(
        stakes=["1/4", "1/2"],
        suite_id="imported-outcomes",
        fixed_before_runs=True,
        max_errored_pairs=7,
    )
    digest = hashlib.sha256(canonical(rule)).hexdigest()
    plan["arm_order"] = [arm_order(digest, 0, n) for n in range(1, plan["max_rounds"] + 1)]
    plan["budget"] = {}
    plan["rule_sha256"] = digest
    (campaign / "rule.sha256").write_text(digest)
    (campaign / "plan.json").write_text(json.dumps(plan))
    (campaign / "rule.yaml").write_text(json.dumps(rule))
    (campaign / "round-001" / "decision.json").write_text(
        json.dumps(
            {"schema_version": "arci-change-decision/2", "stopped_at_round": 1, "verdict": "BLOCK"}
        )
    )
    (campaign / "manifest.json").write_text('{"schema":"arci-change-manifest/1"}')
    (campaign / "provenance.json").write_text('{"schema":"arci-provenance/1"}')
    wheel = tmp_path / "test rc.whl"
    wheel.touch()
    register_fixture(
        tmp_path,
        monkeypatch,
        kind="PLANTED",
        cap=80,
        tasks="warmup",
        wheel=wheel,
        options=["--floor=.8", "--critical=live1-2003", "--critical-margin=.1", "--cluster=round"],
    )
    monkeypatch.setenv("LIVE2_RC_WHEEL", str(wheel))

    # Stand in for the RC CLI. Exercise its nonzero verdict and failure contracts.
    def report(argv: list[str], *, cwd: str, check: bool) -> Any:
        assert not check
        assert argv[:-1] == [
            "uvx",
            "--offline",
            "--python",
            "3.14",
            "--from",
            str(wheel),
            "arci",
            "change-report",
            str(campaign),
            "--json",
        ]
        dest = Path(argv[-1])
        assert dest.parent == Path(cwd) and not dest.is_relative_to(campaign)
        if not (campaign / "manifest.json").is_file():
            return recount.subprocess.CompletedProcess(argv, 3)
        dest.write_text(
            json.dumps(
                {
                    "schema": "arci-change-report/1",
                    "verdict": "BLOCK",
                    "exit_code": 1,
                    "rounds": 1,
                    "explanation": "Fixture crossing.",
                    "history": [
                        {
                            "components": {
                                "Main PASS": {"crossed": False},
                                "Floor BLOCK": {"crossed": True},
                                "Main BLOCK": {"crossed": True},
                            },
                            "critical_block": {"live1-2003": {"crossed": True}},
                        }
                    ],
                }
            )
        )
        return recount.subprocess.CompletedProcess(argv, 1)

    monkeypatch.setattr(recount.subprocess, "run", report)
    args = [str(campaign), str(receipts), "--label", "fixture"]
    assert recount_main(args) == 0
    output = capsys.readouterr().out
    assert "discovery_audited=8 scored=16 delivery_errors=0" in output
    assert (
        "verified_verdict=BLOCK crossed=Floor BLOCK, Main BLOCK, Critical BLOCK live1-2003"
        in output
    )
    for field, value in (
        ("floor", None),
        ("cluster", "none"),
        ("critical", []),
        ("critical_margin", "0"),
        ("schema_version", "arci-outcomes/1"),
    ):
        (campaign / "rule.yaml").write_text(json.dumps({**rule, field: value}))
        assert recount_main(args) == 1
        assert f"rule.yaml {field}" in capsys.readouterr().out
    (campaign / "rule.yaml").write_text(json.dumps(rule))
    wheel.write_bytes(b"other")
    assert recount_main(args) == 1
    assert "RC wheel SHA-256" in capsys.readouterr().out
    wheel.write_bytes(b"")
    (campaign / "manifest.json").unlink()
    assert recount_main(args) == 1
    assert "did not verify" in capsys.readouterr().out


@pytest.mark.parametrize("duplicate", [False, True])
def test_release_rejects_wrong_schedule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, duplicate: bool
) -> None:
    root = release_store(tmp_path, monkeypatch)
    plan = json.loads((root / "plan.json").read_bytes())
    for arms in plan["arm_order"]:
        arms[:] = ["candidate", "candidate"] if duplicate else arms[::-1]
    (root / "plan.json").write_text(json.dumps(plan))
    assert recount_main([str(root), str(root.parent / "receipts"), "--label", "fixture"]) == 1


@pytest.mark.parametrize(
    ("cancelled", "status", "detail", "diagnostic"),
    [
        (True, "-2", "cancelled by SIGINT (exit -2)", ""),
        (False, "2", "unexpected exit 2", "discovery/baseline: exit 2"),
        (False, "0", "success (exit 0)", "missing results file: baseline.jsonl"),
    ],
)
def test_release_stop_before_plan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cancelled: bool,
    status: str,
    detail: str,
    diagnostic: str,
) -> None:
    root = tmp_path / "campaigns/fixture/campaign"
    discovery = root / "discovery"
    discovery.mkdir(parents=True)
    register_fixture(tmp_path, monkeypatch, kind="MIXED", cap=25, tasks="study", options=[])
    (discovery / "baseline.exit").write_text(status + "\n")
    conclusion = (
        "ERROR: the campaign was cancelled, so there is no verdict."
        if cancelled
        else "arci check-change verdict\n"
        "ERROR: the campaign could not be completed, so there is no verdict.\n"
        f"VERDICT: ERROR (exit 3)\n{diagnostic}"
    )
    (root / "verdict.txt").write_text(
        f"{conclusion}\nLaunch record (discovery excluded from scoring):\n"
        f"  discovery/baseline: {detail}\nConditions for the campaign bound:\n"
        f"Files in /stage/campaigns/fixture/campaign:\n  discovery/baseline.exit\n  verdict.txt\n"
    )
    args = [str(root), str(root.parent / "receipts"), "--label", "fixture"]
    assert recount_main(args) == 0
    output = capsys.readouterr().out
    assert ("verified_cancellation" if cancelled else "verified_verdict=ERROR") in output
    assert "completed_rounds=0" in output and "scored=0" in output
    (discovery / "baseline.exit").write_text("17\n")
    assert recount_main(args) == 1


@pytest.mark.parametrize("problem", ["missing", "marker", "outcome", "delivery", "publication"])
def test_unfinished_raw_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    problem: str,
) -> None:
    root = release_store(tmp_path, monkeypatch)
    receipts = root.parent / "receipts"
    decision = root / "round-001/decision.json"
    decision.unlink()
    folder = decision.parent
    (folder / "baseline.snapshot.jsonl").unlink()
    (folder / "baseline.stdout").touch()
    (root / "verdict.txt").write_text(
        "ERROR: the campaign was cancelled, so there is no verdict.\n"
    )
    raw = folder / "baseline.jsonl"
    pub = receipts / "fixture-r1-baseline-launch.json"
    manifest = json.loads(pub.read_bytes())
    if problem == "missing":
        for path in receipts.glob("fixture-r1-baseline-*.json"):
            path.unlink()
    elif problem in ("marker", "publication"):
        pub.write_text(
            json.dumps({**manifest, "terminal_state": "incomplete", "jsonl_sha256": None})
        )
        if problem == "marker":
            (receipts / manifest["receipts"][-1]).unlink()
    else:
        rows = [json.loads(line) for line in raw.read_bytes().splitlines()]
        if problem == "delivery":
            path = receipts / manifest["receipts"][0]
            receipt = json.loads(path.read_bytes())
            receipt.update(grade="error", terminal_reason="delivery")
            receipt["exchanges"][0].update(
                fault="delivery",
                request_b64="e30=",
                request_sha256=hashlib.sha256(b"{}").hexdigest(),
            )
            path.write_text(json.dumps(receipt))
        rows[0]["outcome"] = "error"
        raw.write_bytes(b"".join(canonical(row) + b"\n" for row in rows))
        pub.write_text(
            json.dumps({**manifest, "jsonl_sha256": hashlib.sha256(raw.read_bytes()).hexdigest()})
        )
    code = recount_main([str(root), str(receipts), "--label", "fixture"])
    output = capsys.readouterr().out
    if problem == "publication":
        assert code == 0 and "scored=0 delivery_errors=0" in output
    else:
        assert code == 1
        if problem == "delivery":
            assert "scored=0 delivery_errors=1" in output
