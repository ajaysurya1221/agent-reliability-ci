"""Audit check-change snapshots against exclusively named Live-2 launch evidence."""

import argparse
import base64
import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from campaign_config import (
    CANDIDATE_ARMS,
    RELEASE,
    Campaign,
    package_spec,
    registered_bytes,
    registered_campaign,
)
from live2_agent import check_delivery
from tasks import make_task
from world import World, build_world, canonical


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


def audit_receipt(
    receipt: dict[str, Any], task_id: str, label: str, number: int, side: str, model: str, arm: str
) -> tuple[str, int]:
    identity = dict(
        campaign=label,
        change_round=number,
        change_arm=side,
        model=model,
        arm=arm,
        task_id=task_id,
        seed=int(task_id.removeprefix("live1-")),
    )
    if (
        any(receipt.get(k) != v for k, v in identity.items())
        or type(receipt["change_round"]) is not int
        or type(receipt["seed"]) is not int
    ):
        raise ValueError(f"task identity mismatch {task_id}")
    outcome = regrade(receipt)
    if receipt["grade"] != outcome:
        raise ValueError(f"stored grade differs from regrade for {task_id}")
    return outcome, sum(e["fault"] == "delivery" for e in receipt["exchanges"])


def task_family(seed: int) -> str:
    world = build_world(seed)
    customer = next(iter(world.customers.values()))["customer_id"]
    orders = world.listings[customer]
    return "last" if orders[-1] == max(orders, key=lambda row: row["placed"]) else "not_last"


def verified_report(campaign: Path, spec: str) -> dict[str, Any]:
    if not (campaign / "manifest.json").is_file():
        raise ValueError("RC manifest.json missing: campaign did not verify")
    # change-report uses verdict exit codes, including 3 for a verified ERROR. A
    # verification failure returns 3 without writing JSON. Start with a fresh destination.
    with tempfile.TemporaryDirectory(dir=campaign.resolve().parent) as scratch:
        out = Path(scratch) / "report.json"
        result = subprocess.run(
            [
                "uvx",
                "--offline",
                "--python",
                "3.14",
                "--from",
                spec,
                "arci",
                "change-report",
                str(campaign.absolute()),
                "--json",
                str(out),
            ],
            cwd=scratch,
            check=False,
        )
        if not out.is_file():
            raise ValueError("RC change-report did not verify the campaign")
        report = json.loads(out.read_bytes())
    codes = {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 3}
    if (
        report["schema"] != "arci-change-report/1"
        or codes[report["verdict"]] != result.returncode
        or report["exit_code"] != result.returncode
    ):
        raise ValueError("RC change-report status mismatch")
    return report


def print_crossings(report: dict[str, Any]) -> None:
    crossed: list[str] = []
    if report["history"]:
        last = report["history"][-1]
        crossed.extend(name for name, state in last["components"].items() if state["crossed"])
        crossed.extend(
            f"Critical BLOCK {task}"
            for task, state in last["critical_block"].items()
            if state["crossed"]
        )
    print(f"verified_verdict={report['verdict']} crossed={', '.join(crossed) or 'none'}")
    print(report["explanation"])


def read_rule(path: Path, spec: str) -> dict[str, Any]:
    raw = path.read_bytes()
    try:
        import yaml
    except ModuleNotFoundError:
        # The registered standalone interpreter has no PyYAML. ARCI already
        # supplies it in the offline package environment used by the wrapper.
        result = subprocess.run(
            [
                "uvx",
                "--offline",
                "--python",
                "3.14",
                "--from",
                spec,
                "python",
                "-I",
                "-c",
                "import json,sys,yaml; json.dump(yaml.safe_load(sys.stdin.buffer),sys.stdout)",
            ],
            input=raw,
            capture_output=True,
            check=False,
        )
        if result.returncode:
            raise ValueError("could not read rule.yaml in the offline ARCI environment") from None
        rule = json.loads(result.stdout)
    else:
        try:
            rule = yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            raise ValueError(f"invalid rule.yaml: {exc}") from exc
    if not isinstance(rule, dict):
        raise ValueError("expected a rule mapping in rule.yaml")
    return rule


class PackageUnavailable(ValueError):
    pass


def package_check(spec: str, operation: str, payload: dict[str, Any]) -> Any:
    helper = Path(__file__).resolve().with_name("recount_package.py")
    result = subprocess.run(
        [
            "uvx",
            "--offline",
            "--python",
            "3.14",
            "--from",
            spec,
            "python",
            "-I",
            "-B",
            str(helper),
            operation,
            "release" if spec == RELEASE else "rc",
        ],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
    )
    version, _, output = result.stdout.partition("\n")
    if not version.startswith("ARCI "):
        raise PackageUnavailable(f"offline package unavailable: {spec}: {result.stderr.strip()}")
    if result.returncode:
        raise ValueError(f"{operation} did not verify: {result.stderr.strip()}")
    return json.loads(output)


def check_design(root: Path, row: Campaign, ids: list[str], spec: str) -> str:
    plan = json.loads((root / "plan.json").read_bytes())
    fields = {
        "max_rounds": row.cap,
        "tasks": sorted(ids),
        "margin": "1/10",
        "format": "jsonl",
        "timeout_seconds": 7200,
    }
    for key, value in fields.items():
        if plan.get(key) != value or (key == "max_rounds" and type(plan[key]) is not int):
            raise ValueError(f"plan.json {key} differs from registration")
    if ("budget" in plan) != (row.arci == "rc") or plan.get("budget", {}) != {}:
        raise ValueError("unexpected budget in plan")
    if set(plan) - (
        fields.keys() | {"baseline", "candidate", "arm_order", "rule_sha256", "budget"}
    ):
        raise ValueError("unexpected plan fields")
    check_commands(root, row, plan)
    payload = dict(tasks=ids, cap=row.cap, rc=row.arci == "rc", options=row.options)
    source = row.arci
    try:
        design = package_check(spec, "rule", payload)
    except PackageUnavailable:
        if row.arci != "3.0.0":
            raise
        stage = Path(os.environ["LIVE2_ROOT"])
        spec = package_spec("rc", stage, stage / "harness")
        design = package_check(spec, "rule", payload)
        source = "RC v1-compatible fallback"
    print(f"canonical_rule_source={source}")
    expected = design["rule"]
    actual = read_rule(root / "rule.yaml", spec)
    for field in sorted(actual.keys() | expected.keys()):
        if (
            field not in actual
            or field not in expected
            or json.dumps(actual[field]) != json.dumps(expected[field])
        ):
            raise ValueError(f"rule.yaml {field} differs from canonical registered rule")

    digest = hashlib.sha256(canonical(expected)).hexdigest()
    if plan.get("rule_sha256") != digest or (root / "rule.sha256").read_text().strip() != digest:
        raise ValueError("registered rule digest differs from campaign registration")
    if plan.get("arm_order") != design["arm_order"]:
        raise ValueError("plan arm_order differs from the canonical rule schedule")
    return digest


def check_commands(root: Path, row: Campaign, plan: dict[str, Any] | None) -> None:
    argv = json.loads((root.parent / "command.json").read_bytes())
    if not isinstance(argv, list) or len(argv) < 13 or not all(isinstance(a, str) for a in argv):
        raise ValueError("invalid recorded check-change command")
    commands = {"baseline": argv[4], "candidate": argv[6]}
    destination = Path(argv[12])
    if (
        not destination.is_absolute()
        or ".." in destination.parts
        or destination.parts[-3:] != ("campaigns", row.label, "campaign")
        or argv
        != [
            "check-change",
            "--format",
            "jsonl",
            "--baseline",
            commands["baseline"],
            "--candidate",
            commands["candidate"],
            "--max-rounds",
            str(row.cap),
            "--timeout-seconds",
            "7200",
            "--out-dir",
            str(destination),
            *row.options,
        ]
    ):
        raise ValueError("recorded command differs from registration")
    if row.arci == "rc":
        provenance = json.loads((root / "provenance.json").read_bytes())
        if provenance.get("format") != "jsonl" or provenance.get("template_sha256") != {
            side: hashlib.sha256(cmd.encode()).hexdigest() for side, cmd in commands.items()
        }:
            raise ValueError("provenance differs from registered command")
    for side, arm in (("baseline", "base"), ("candidate", CANDIDATE_ARMS[row.kind])):
        if plan is not None and plan[side] != commands[side]:
            raise ValueError(f"{side} command differs from plan")
        argv = shlex.split(commands[side])
        # Compare the wrapper's complete argument vector. A second --model or
        # --arm would otherwise override a matching first occurrence.
        if (
            len(argv) != 13
            or not Path(argv[0]).is_absolute()
            or Path(argv[1]) != destination.parents[2] / "harness/live2_agent.py"
            or Path(argv[11]) != destination.parent / "receipts"
            or argv[2:11]
            != [
                "--model",
                row.model,
                "--arm",
                arm,
                "--tasks",
                row.tasks,
                "--out",
                "{out}",
                "--receipts",
            ]
            or argv[12] != f"--campaign={row.label}"
        ):
            raise ValueError(f"{side} command differs from registered row {row.label}")


def verify_release_discovery_stop(root: Path, lines: list[str], cancelled: bool) -> None:
    """The release has a transcript index and launch descriptions, without an RC manifest."""
    header = "Launch record (discovery excluded from scoring):"
    indexes = [
        i for i, line in enumerate(lines) if line.startswith("Files in ") and line.endswith(":")
    ]
    if lines.count(header) != 1 or len(indexes) != 1:
        raise ValueError("missing discovery launch record or file index")
    launch_start, index = lines.index(header), indexes[0]
    indexed = lines[index + 1 :]
    present = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if (
        index <= launch_start
        or indexed != ["  " + name for name in sorted(present)]
        or any(name.startswith(("round-", "discovery/candidate.")) for name in present)
        or present.intersection({"discovery/decision.json", "discovery/launch-failure.json"})
        or any(line.startswith("arci check-change plan:") for line in lines)
    ):
        raise ValueError("inconsistent discovery file index")
    records = [line for line in lines[launch_start + 1 : index] if line.startswith("  ")]
    exit_path = root / "discovery/baseline.exit"
    if not cancelled:
        error = lines.index("VERDICT: ERROR (exit 3)")
        error_line = "ERROR: the campaign could not be completed, so there is no verdict."
        if error_line not in lines[:error] or not any(lines[error + 1 : launch_start]):
            raise ValueError("missing discovery ERROR diagnostic")
    if not exit_path.exists():
        if records or any(name.startswith("discovery/baseline.") for name in present):
            raise ValueError("missing discovery launch exit")
        return
    status = exit_path.read_text().removesuffix("\n")
    if status == "could not start" or re.fullmatch(r"timeout \(exit -?\d+\)", status):
        description = re.escape(status)
    elif re.fullmatch(r"-?\d+", status):
        code = int(status)
        if code < 0:
            detail = f"terminated by signal {-code} (exit {code})"
        elif code in (0, 1):
            detail = f"{'success' if code == 0 else 'test failure'} (exit {code})"
        else:
            detail = f"unexpected exit {code}"
        description = re.escape(detail) + r"(?: \(cleanup failed: .+\))?"
    else:
        raise ValueError("invalid discovery launch exit")
    if cancelled:
        description += rf"|cancelled by SIG(?:INT|TERM) \(exit {re.escape(status)}\)"
    if len(records) != 1 or not re.fullmatch(
        rf"  discovery/baseline: (?:{description})", records[0]
    ):
        raise ValueError("discovery launch record disagrees with exit")


def audit(root: Path, receipts: Path, label: str) -> None:
    stage = Path(os.environ["LIVE2_ROOT"]).resolve(strict=True)
    harness = stage / "harness"
    row = registered_campaign(harness, label)
    expected_dir = stage / "campaigns" / label / "campaign"
    if (
        root.resolve(strict=True) != expected_dir
        or root.absolute() != Path(os.environ["LIVE2_ROOT"]) / "campaigns" / label / "campaign"
    ):
        raise ValueError("campaign directory differs from registered label")
    if receipts.resolve() != expected_dir.parent / "receipts":
        raise ValueError("receipts directory differs from registered label")
    paths: dict[tuple[int, str], dict[str, Path]] = defaultdict(dict)
    pattern = re.compile(
        r"([A-Za-z0-9_-]{1,40})-r(0|[1-9][0-9]*)-(baseline|candidate)-"
        r"(launch|(?:base|subtle|planted|mixed)-live1-[0-9]+)\.json"
    )
    for path in receipts.rglob("*.json"):
        match = pattern.fullmatch(path.name)
        if match is None:
            raise ValueError(f"unexpected receipt {path.name}")
        receipt_label, number, side, _ = match.groups()
        if receipt_label != label:
            raise ValueError("unexpected receipt campaign label")
        n = int(number)
        group = paths[n, side]
        if path.name in group:
            raise ValueError(f"duplicate receipt {path.name}")
        group[path.name] = path
    spec = package_spec(row.arci, stage, harness)
    model = row.model
    candidate = CANDIDATE_ARMS[row.kind]
    mixed = candidate == "mixed"
    round_passes: dict[tuple[int, str], int] = {}
    family_passes: Counter[tuple[str, str]] = Counter()
    study = json.loads(registered_bytes(harness / "tasks.json"))[row.tasks]
    ids = [f"live1-{task['seed']}" for task in study]
    families = {task["seed"]: task_family(task["seed"]) for task in study} if mixed else {}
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
    lines = text.splitlines()
    cancellation = "ERROR: the campaign was cancelled, so there is no verdict." in lines
    conclusions = [line for line in lines if line.startswith("VERDICT:")]
    codes = {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 3}
    verdict = next(
        (v for v, code in codes.items() if conclusions == [f"VERDICT: {v} (exit {code})"]), None
    )
    if (cancellation and conclusions) or (not cancellation and verdict is None):
        raise ValueError("invalid campaign conclusion")
    finished = verdict in ("PASS", "BLOCK", "INCONCLUSIVE")
    last = max(directories)
    if last > row.cap:
        raise ValueError(f"round exceeds registered cap for {label}")
    rc = row.arci == "rc"
    discovery_error = (
        rc and verdict == "ERROR" and (root / "discovery/launch-failure.json").is_file()
    )
    before_plan = not (root / "plan.json").exists() and not last
    report = None
    rule_digest = None
    release_stop = before_plan and not rc and (cancellation or verdict == "ERROR")
    stopped_before_plan = before_plan and (release_stop or discovery_error or cancellation)
    if stopped_before_plan:
        check_commands(root, row, None)
    else:
        rule_digest = check_design(root, row, ids, spec)
    if release_stop:
        verify_release_discovery_stop(root, lines, cancellation)
    if rc and cancellation:
        completed = sum((d / "decision.json").is_file() for n, d in directories.items() if n)
        package_check(spec, "cancelled", {"root": str(root), "completed": completed})
        print(f"verified_cancellation completed_rounds={completed}")
    elif rc:
        report = verified_report(root, spec)
    if discovery_error:
        failure = json.loads((root / "discovery/launch-failure.json").read_bytes())
        if (
            not before_plan
            or not report
            or report["verdict"] != "ERROR"
            or report["rounds"] != 0
            or failure["budget"] != {}
        ):
            raise ValueError("inconsistent discovery ERROR")
    if not receipts.is_dir() and not stopped_before_plan:
        raise ValueError("missing receipts directory")
    if not rc and any(
        os.path.lexists(root / name) for name in ("manifest.json", "provenance.json")
    ):
        raise ValueError(f"unexpected RC evidence for registered 3.0.0 campaign {label}")
    if finished:
        last = max(directories)
        if last < 1:
            raise ValueError("finished campaign without an evaluated round")
        final = json.loads((directories[last] / "decision.json").read_bytes())
        if final["verdict"] != verdict or final["stopped_at_round"] != last:
            raise ValueError("verdict.txt, final decision and last round disagree")
    for n, directory in sorted(directories.items()):
        decision = directory / "decision.json"
        evaluated = decision.is_file()
        if evaluated and not rc:
            stored = json.loads(decision.read_bytes())
            if n < last and stored["verdict"] != "INCONCLUSIVE":
                raise ValueError("launch after terminal decision")
            embedded = dict(stored["rule"])
            for optional in ("score", "pass_at_least"):
                if embedded.get(optional) is None:
                    embedded.pop(optional, None)
            if (
                stored.get("schema_version") != "arci-outcomes/1"
                or stored.get("rule_sha256") != rule_digest
                or hashlib.sha256(canonical(embedded)).hexdigest() != rule_digest
            ):
                raise ValueError(f"round {n} decision differs from registered v1 rule")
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
            launch_name = f"{prefix}-launch.json"
            arm = "base" if side == "baseline" else candidate
            names = [f"{prefix}-{arm}-{task_id}.json" for task_id in ids]
            manifest = {}
            if group:
                if launch_name not in group:
                    raise ValueError(f"missing manifest {launch_name}")
                manifest = json.loads(group.pop(launch_name).read_bytes())
                if (
                    type(manifest["change_round"]) is not int
                    or manifest["change_round"] != n
                    or manifest["change_arm"] != side
                    or manifest["campaign"] != label
                    or manifest["arm"] != arm
                    or manifest["model"] != model
                    or manifest["task_ids"] != ids
                    or manifest["receipts"] != names
                    or group.keys() - set(names)
                ):
                    raise ValueError(f"launch receipt differs from registered row: {prefix}")
            raw_output = directory / f"{side}.jsonl"
            has_snapshot = snapshot.is_file()
            if not has_snapshot and (evaluated or (not n and not before_plan)):
                raise ValueError(f"missing snapshot {prefix}")
            # The agent atomically publishes all rows after the last task receipt, just
            # before marking its launch complete. ARCI takes its snapshot later.
            use_snapshot = has_snapshot and not (not n and discovery_error)
            if not use_snapshot and not raw_output.exists():
                if manifest and not any(
                    (directory / f"{side}.{suffix}").is_file() for suffix in ("stdout", "exit")
                ):
                    raise ValueError(f"extra receipts for unlaunched {prefix}")
                present = names[: len(group)]
                complete = manifest.get("terminal_state") == "complete"
                if set(group) != set(present) or (complete and present != names):
                    raise ValueError(f"incomplete receipt inventory {prefix}")
                for name in present:
                    path = group[name]
                    partial = json.loads(path.read_bytes())
                    marker = dict(
                        state="incomplete",
                        campaign=label,
                        change_round=n,
                        change_arm=side,
                        arm=arm,
                        model=model,
                        task_id=partial["task_id"],
                    )
                    if name != f"{prefix}-{arm}-{partial['task_id']}.json":
                        raise ValueError(f"partial receipt identity mismatch {name}")
                    if partial == marker and type(partial["change_round"]) is int:
                        if complete or name != present[-1]:
                            raise ValueError(f"unexpected incomplete task marker {name}")
                        continue
                    task_id = partial["task_id"]
                    _, faults = audit_receipt(partial, task_id, label, n, side, model, arm)
                    delivery_errors += faults
                if manifest or (directory / f"{side}.stdout").exists():
                    print(f"partial {prefix} (no evaluated snapshot): {sorted(group)}")
                continue
            raw = (snapshot if has_snapshot else raw_output).read_bytes()
            if has_snapshot and raw_output.exists() and raw_output.read_bytes() != raw:
                raise ValueError(f"raw output differs from snapshot {prefix}")
            rows = [json.loads(line) for line in raw.splitlines()]
            if [row["task_id"] for row in rows] != ids:
                raise ValueError(f"snapshot inventory or order mismatch {prefix}")
            if not manifest:
                raise ValueError(f"missing manifest {launch_name}")
            publishing = (
                not has_snapshot
                and manifest["terminal_state"] == "incomplete"
                and manifest["jsonl_sha256"] is None
            )
            if not publishing and (
                manifest["terminal_state"] != "complete"
                or hashlib.sha256(raw).hexdigest() != manifest["jsonl_sha256"]
            ):
                raise ValueError(f"launch manifest differs from snapshot {prefix}")
            if set(group) != set(names):
                raise ValueError(
                    f"{prefix} missing={sorted(set(names) - set(group))} "
                    f"extra={sorted(set(group) - set(names))}"
                )
            passes = 0
            for snapshot_row, name, task in zip(rows, names, study, strict=True):
                receipt = json.loads(group[name].read_bytes())
                outcome, faults = audit_receipt(
                    receipt, snapshot_row["task_id"], label, n, side, model, arm
                )
                delivery_errors += faults
                if outcome != snapshot_row["outcome"]:
                    raise ValueError(
                        f"{name} snapshot={snapshot_row['outcome']} recounted={outcome}"
                    )
                passes += outcome == "pass"
                if mixed and n and evaluated:
                    family_passes[side, families[task["seed"]]] += outcome == "pass"
            if n == 0:
                discovery += len(rows)
            elif evaluated:
                scored += len(rows)
                round_passes[n, side] = passes
            else:
                print(f"unscored {prefix}: output audited, round has no decision")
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

    if release_stop:
        conclusion = "verified_cancellation" if cancellation else "verified_verdict=ERROR"
        print(f"{conclusion} completed_rounds=0")
    if report is not None:
        print_crossings(report)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign_dir", type=Path)
    parser.add_argument("receipts_dir", type=Path)
    parser.add_argument("--label", required=True)
    args = parser.parse_args(argv)
    try:
        audit(args.campaign_dir, args.receipts_dir, args.label)
    except (OSError, ValueError, TypeError, LookupError, AttributeError) as exc:
        print(f"mismatch: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
