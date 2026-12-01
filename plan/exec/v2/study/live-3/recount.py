"""Audit check-change snapshots against exclusively named Live-1 launch evidence."""

import argparse
import base64
import hashlib
import json
import re
import shlex
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from live1_agent import ARM_SETTINGS, check_delivery
from tasks import MANIFEST, make_task
from world import World, build_world


def score_answer(answer: str, world: World) -> str:
    customer = next(iter(world.customers.values()))["customer_id"]
    latest = sorted(world.listings[customer], key=lambda row: row["placed"])[-1]["order_id"]
    courier = world.warehouses[world.orders[latest]["warehouse_id"]]["courier_id"]
    line = answer.strip()
    if len(line.splitlines()) != 1:
        return "fail"
    fields = re.fullmatch(r"(\S+)\s+([+0-9 ()-]+)\.?", line)
    if fields is None:
        return "fail"
    digits = re.sub(r"[ ()-]", "", fields[2])
    return (
        "pass"
        if fields[1] == latest and digits == world.couriers[courier]["phone"].replace(" ", "")
        else "fail"
    )


def regrade(receipt: dict[str, Any]) -> str:
    world = build_world(receipt["seed"])
    exchanges = receipt["exchanges"]
    if not isinstance(exchanges, list) or not 1 <= len(exchanges) <= 10:
        raise ValueError("invalid request count")
    calls = 0
    task = make_task(receipt["seed"])
    for number, exchange in enumerate(exchanges, 1):
        body = base64.b64decode(exchange["request_b64"], validate=True)
        if hashlib.sha256(body).hexdigest() != exchange["request_sha256"]:
            raise ValueError("request SHA-256 mismatch")
        raw = base64.b64decode(exchange["response_b64"], validate=True)
        status, fault = exchange["status"], exchange["fault"]
        try:
            check_delivery(
                receipt["model"],
                receipt["arm"],
                task,
                body,
                exchanges[: number - 1],
            )
        except ValueError as exc:
            if fault != "delivery":
                raise ValueError("unreported delivery mismatch") from exc
        else:
            if fault == "delivery":
                raise ValueError("delivery fault on matching request")
        if fault not in (None, "delivery", "transport", "deadline"):
            raise ValueError("unknown request fault")
        if status is None and fault is None:
            raise ValueError("missing HTTP status without a transport or delivery fault")
        if fault is not None:
            outcome, reason = "error", fault
        elif exchange["ended"] - receipt["started"] >= 180:
            outcome, reason = "error", "deadline"
        elif status != 200:
            outcome, reason = "error", "http_status"
        else:
            try:
                envelope = json.loads(raw.decode())
                if (
                    "error" in envelope
                    or envelope["done"] is not True
                    or envelope["model"] != receipt["model"]
                ):
                    raise ValueError("invalid envelope")
                msg = envelope["message"]
                if msg["role"] != "assistant" or not isinstance(msg.get("thinking", ""), str):
                    raise ValueError("invalid assistant")
                json.dumps(msg, allow_nan=False, ensure_ascii=False).encode()
                batch = msg.get("tool_calls", [])
                if not isinstance(batch, list) or not isinstance(msg.get("content", ""), str):
                    raise ValueError("invalid message")
                for call in batch:
                    fn = call["function"]
                    if not isinstance(fn["name"], str) or not isinstance(fn["arguments"], dict):
                        raise ValueError("invalid tool call")
                calls += len(batch)
                if not batch:
                    outcome = score_answer(msg["content"], world)
                    reason = "correct" if outcome == "pass" else "wrong_text"
                    if not msg["content"].strip():
                        reason = "empty_text"
                elif calls > 12 or number == 10:
                    outcome = "fail"
                    reason = "tool_budget" if calls > 12 else "request_budget"
                else:
                    continue
            except (ValueError, LookupError, TypeError, AttributeError, RecursionError):
                outcome, reason = "error", "invalid_response"
        if reason != receipt["terminal_reason"]:
            raise ValueError(f"terminal reason disagrees with {reason}")
        if number != len(exchanges):
            raise ValueError("requests after terminal event")
        return outcome
    raise ValueError("receipt ended before a terminal response or limit")


def task_family(seed: int) -> str:
    world = build_world(seed)
    customer = next(iter(world.customers.values()))["customer_id"]
    orders = world.listings[customer]
    return "last" if orders[-1] == max(orders, key=lambda row: row["placed"]) else "not_last"


def audit(root: Path, receipts: Path) -> None:
    if not root.is_dir() or not receipts.is_dir():
        raise ValueError("missing campaign or receipts directory")
    study = json.loads(MANIFEST.read_bytes())["study"]
    ids = [f"live1-{task['seed']}" for task in study]
    paths: dict[tuple[int, str], dict[str, Path]] = defaultdict(dict)
    labels: set[str] = set()
    models: set[str] = set()
    arms: dict[str, str] = {}
    pattern = re.compile(
        r"([A-Za-z0-9_-]{1,40})-r(0|[1-9][0-9]*)-(baseline|candidate)-"
        r"(launch|(?:base|subtle|mixed)-live1-[0-9]+)\.json"
    )
    for path in receipts.rglob("*.json"):
        match = pattern.fullmatch(path.name)
        if match is None:
            raise ValueError(f"unexpected receipt {path.name}")
        label, number, side, suffix = match.groups()
        n = int(number)
        labels.add(label)
        group = paths[n, side]
        if path.name in group:
            raise ValueError(f"duplicate receipt {path.name}")
        group[path.name] = path
        # The task file is reserved before the first request. It may be empty
        # or truncated on cancellation. Parse it only once a snapshot exists.
        if suffix != "launch":
            continue
        obj = json.loads(path.read_bytes())
        if (
            type(obj["change_round"]) is not int
            or obj["change_round"] != n
            or obj["change_arm"] != side
            or obj["campaign"] != label
        ):
            raise ValueError(f"invalid launch identity {path.name}")
        models.add(obj["model"])
        if obj["arm"] not in ARM_SETTINGS or (side == "baseline" and obj["arm"] != "base"):
            raise ValueError(f"invalid intervention in {path.name}")
        if arms.setdefault(side, obj["arm"]) != obj["arm"]:
            raise ValueError("intervention changed within campaign")
    if len(labels) != 1 or len(models) != 1:
        raise ValueError("expected receipts from exactly one campaign label and model")
    label = labels.pop()
    model = models.pop()
    mixed = arms.get("candidate") == "mixed"
    families = {task["seed"]: task_family(task["seed"]) for task in study} if mixed else {}
    round_passes: dict[tuple[int, str], int] = {}
    family_passes: Counter[tuple[str, str]] = Counter()
    plan = root / "plan.json"
    if plan.exists():
        registered = json.loads(plan.read_bytes())
        for side, arm in arms.items():
            argv = shlex.split(registered[side])
            if f"--campaign={label}" not in argv:
                raise ValueError(f"{side} campaign label disagrees with plan")
            for flag, expected in (("--model", model), ("--arm", arm)):
                if argv[argv.index(flag) + 1] != expected:
                    raise ValueError(f"{side} {flag} disagrees with plan")
    directories = {0: root / "discovery"}
    for directory in root.glob("round-*"):
        n = int(directory.name.removeprefix("round-"))
        if n < 1 or directory.name != f"round-{n:03d}" or not directory.is_dir():
            raise ValueError("unexpected round directory")
        directories[n] = directory
    if len(directories) != max(directories) + 1:
        raise ValueError("missing round directory")
    scored = discovery = delivery_errors = 0
    transcript = root / "verdict.txt"
    if not transcript.is_file():
        raise ValueError("missing verdict.txt: campaign state unknown")
    text = transcript.read_text(encoding="utf-8")
    verdict = re.search(r"^VERDICT: (PASS|BLOCK|INCONCLUSIVE) ", text, re.MULTILINE)
    finished = verdict is not None
    stopped = "the campaign was cancelled" in text or "VERDICT: ERROR" in text
    if not finished and not stopped:
        raise ValueError("verdict.txt shows neither a verdict nor cancellation or ERROR")
    if finished:
        last = max(directories)
        if last < 1:
            raise ValueError("finished campaign without an evaluated round")
        final = json.loads((directories[last] / "decision.json").read_bytes())
        if final["verdict"] != verdict.group(1) or final["stopped_at_round"] != last:
            raise ValueError("verdict.txt, final decision and last round disagree")
    for n, directory in sorted(directories.items()):
        evaluated = (directory / "decision.json").is_file()
        if 0 < n < max(directories) and not evaluated:
            raise ValueError(f"missing decision in round {n}")
        if finished and n == max(directories) and n > 0 and not evaluated:
            # A finished campaign's last round must hold its decision; only an
            # interrupted or ERROR campaign may end in an undecided round.
            raise ValueError(f"finished campaign lacks the decision of round {n}")
        for side in ("baseline", "candidate") if n else ("baseline",):
            group = paths.pop((n, side), {})
            snapshot = directory / f"{side}.snapshot.jsonl"
            prefix = f"{label}-r{n}-{side}"
            if not snapshot.exists():
                if evaluated or (not n and (len(directories) > 1 or plan.exists())):
                    raise ValueError(f"missing snapshot {prefix}")
                if group and not (directory / f"{side}.stdout").exists():
                    raise ValueError(f"extra receipts for unlaunched {prefix}")
                if group or (directory / f"{side}.stdout").exists():
                    print(f"partial {prefix} (no snapshot): {sorted(group)}")
                continue
            raw = snapshot.read_bytes()
            rows = [json.loads(line) for line in raw.splitlines()]
            if [row["task_id"] for row in rows] != ids:
                raise ValueError(f"snapshot inventory or order mismatch {prefix}")
            launch_name = f"{prefix}-launch.json"
            if launch_name not in group:
                raise ValueError(f"missing manifest {launch_name}")
            manifest = json.loads(group.pop(launch_name).read_bytes())
            names = [f"{prefix}-{manifest['arm']}-{task_id}.json" for task_id in ids]
            if (
                manifest["terminal_state"] != "complete"
                or manifest["task_ids"] != ids
                or manifest["receipts"] != names
                or hashlib.sha256(raw).hexdigest() != manifest["jsonl_sha256"]
            ):
                raise ValueError(f"launch manifest differs from snapshot {prefix}")
            if set(group) != set(names):
                raise ValueError(
                    f"{prefix} missing={sorted(set(names) - set(group))} "
                    f"extra={sorted(set(group) - set(names))}"
                )
            passes = 0
            for row, name, task in zip(rows, names, study, strict=True):
                receipt = json.loads(group[name].read_bytes())
                if (
                    receipt["seed"] != task["seed"]
                    or receipt["task_id"] != row["task_id"]
                    or type(receipt["change_round"]) is not int
                    or receipt["change_round"] != n
                    or receipt["campaign"] != label
                    or receipt["change_arm"] != side
                    or receipt["model"] != model
                    or receipt["arm"] != manifest["arm"]
                ):
                    raise ValueError(f"task identity mismatch {name}")
                outcome = regrade(receipt)
                delivery_errors += int(any(e["fault"] == "delivery" for e in receipt["exchanges"]))
                if outcome != row["outcome"] or outcome != receipt["grade"]:
                    raise ValueError(f"{name} snapshot={row['outcome']} recounted={outcome}")
                passes += outcome == "pass"
                if mixed and n and evaluated:
                    family_passes[side, families[task["seed"]]] += outcome == "pass"
            if n == 0:
                discovery += len(rows)
            elif evaluated:
                scored += len(rows)
                round_passes[n, side] = passes
            else:
                print(f"unscored {prefix}: snapshot audited, round has no decision")
    if paths:
        raise ValueError(f"extra receipt groups {sorted(paths)}")
    print(f"discovery_audited={discovery} scored={scored} delivery_errors={delivery_errors}")
    if delivery_errors:
        raise ValueError(f"{delivery_errors} delivery error(s), discovery included: reading void")
    for (n, side), passes in round_passes.items():
        print(f"campaign={label} round={n} side={side} passes={passes}/{len(study)}")
    if mixed:
        for side in ("baseline", "candidate"):
            print(
                f"campaign={label} side={side} family_passes "
                f"last={family_passes[side, 'last']} not_last={family_passes[side, 'not_last']}"
            )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign_dir", type=Path)
    parser.add_argument("receipts_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        audit(args.campaign_dir, args.receipts_dir)
    except (OSError, ValueError, TypeError, LookupError, AttributeError) as exc:
        print(f"mismatch: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
