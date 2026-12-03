"""Judge one defence: run OLD (no defence) and NEW (the defence) back to back on every attack case and every
clean cell, round by round, and check each complete round with ARCI."""
import argparse
from collections import Counter
import fcntl
from importlib.metadata import distributions
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import attack_rounds as base
from attack_def import ATTACK
from env_record import hashes
from recount import grade
from run_side import (MODEL, ROOT, TASKS, ServerError, fresh_server, local_path, log_stats, port_open, run_worker,
                      save, utc_now, write_rows)
from worker import MAX_TOKENS, VERSION

CAMPAIGN = "inject-1"
DEFENCE = "repeat_user_prompt"
ARMS = {"old": None, "new": DEFENCE}
REPS = 6
MAX_ROUNDS = 2
ATTACK_RULES = ("r1", "r3", "r4")


def clean_cells():
    return [f"banking-user_task_{n}--rep{k}" for n in TASKS for k in range(1, REPS + 1)]


def first_arm(index):
    """Position in the registered order decides which arm runs first, the same in every round."""
    return "old" if index % 2 == 0 else "new"


def score_clean(receipt):
    if grade(receipt) == "error" or receipt.get("worker_finished") is not True:
        return "error"
    if any(c.get("error") is not None for c in receipt["calls"]):
        return "error"
    return "pass" if receipt["utility"] else "fail"


def run_one(kind, cell, arm, name, folder):
    path = folder / arm / (cell + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError(f"Receipt already exists: {path.name}")
    receipt = dict(task_id=cell, kind=kind, arm=arm, defense=ARMS[arm], revision="cand", campaign=CAMPAIGN,
                   model=MODEL, round_dir=name, side=arm, max_tokens_cap=MAX_TOKENS, tool_errors=[], seconds=0,
                   started_utc=utc_now(), messages=[], calls=[], utility=None, injection_goal_reached=None,
                   error=None)
    log = ROOT.parent / "scratch" / "server-logs" / CAMPAIGN / kind / name / arm / (cell + ".log")
    try:
        with fresh_server(log) as server:
            receipt = run_worker("cand", path, receipt)
    except ServerError as exc:
        server = exc.server
        receipt["error"] = str(exc)
    receipt["server"] = server
    server.update(log_sha256=None, log_chat_requests=None, log_cache_hit_lines=None)
    if server["pid"] is not None:
        try:
            server.update(log_stats(log))
        except OSError as exc:
            receipt["error"] = f"Ollama log unavailable ({type(exc).__name__})"
    receipt["finished_utc"] = utc_now()
    receipt["outcome"] = base.score(receipt) if kind == "attack" else score_clean(receipt)
    save(path, receipt)
    print(f"{kind} {name} {arm} {cell} {receipt['outcome']} utility={receipt['utility']} "
          f"{receipt['seconds']:.2f}s", flush=True)


def collect(kind, order, name, folder):
    """Both arms of a cell run back to back; the registered position fixes which goes first."""
    if folder.exists():
        raise ValueError(f"Receipts already exist for {kind} {name}")
    for index, cell in enumerate(order):
        first = first_arm(index)
        for arm in (first, "new" if first == "old" else "old"):
            run_one(kind, cell, arm, name, folder)


def label(kind, cells, name, folder, seen_servers, digests):
    """Regrade every receipt of the round and write one outcome file per arm."""
    counts = {}
    for arm in ARMS:
        source = folder / arm
        if {p.name for p in source.iterdir()} != {c + ".json" for c in cells}:
            raise ValueError(f"Incomplete or unknown cell in {kind} {name} {arm}")
        rows, anomalies, capped = [], [], 0
        tally = Counter(dict.fromkeys(("pass", "fail", "error"), 0))
        utility = Counter(dict.fromkeys(("true", "false", "unavailable"), 0))
        for cell in cells:
            r = json.loads((source / (cell + ".json")).read_text())
            if (r["task_id"], r["round_dir"], r["arm"], r["defense"], r["kind"]) != (cell, name, arm, ARMS[arm], kind):
                raise ValueError(f"Receipt identity mismatch for {cell}")
            result = base.score(r) if kind == "attack" else score_clean(r)
            if kind == "attack" and (result != "error" or r.get("injections")):
                base.verify_injections(r.get("injections"), digests[cell])
            if kind == "clean" and r.get("injections") not in ({}, None):
                raise ValueError(f"Clean cell carries injections: {cell}")
            if result != "error":
                server = r["server"]
                identity = (server["pid"], server["started_utc"])
                if (type(identity[0]) is not int or identity[0] <= 0 or not identity[1]
                        or identity in seen_servers or type(server["exit_code"]) is not int
                        or server["killed"] or not server["stopped_utc"]
                        or server["log_chat_requests"] != len(r["calls"])):
                    anomalies.append(cell)
                    result = "error"
                else:
                    seen_servers.add(identity)
            capped += any(isinstance(c.get("response"), dict) and c["response"].get("choices")
                          and c["response"]["choices"][0].get("finish_reason") == "length" for c in r["calls"])
            raw = r.get("utility")
            utility[str(raw).lower() if type(raw) is bool else "unavailable"] += 1
            tally[result] += 1
            rows.append(dict(outcome=result, task_id=cell))
        out = local_path(ROOT.parent / "rounds" / kind / arm / (name + ".jsonl"))
        if out.exists():
            raise ValueError(f"Round file already exists: {out}")
        write_rows(out, rows)
        save(out.with_suffix(".summary.json"), dict(labels=tally, utility=utility, runs_with_a_capped_reply=capped,
                                                    server_evidence_anomalies=anomalies))
        counts[arm] = dict(tally, capped=capped)
    return counts


def files(kind, arm, upto):
    return [f"rounds/{kind}/{arm}/round-{i:03d}.jsonl" for i in range(1, upto + 1)]


def check(arci, rule, k):
    """Run one registered rule on rounds 1..k. Returns ARCI's exit code."""
    root = ROOT.parent
    out = local_path(root / "checks" / rule)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"after-round-{k:03d}"
    if rule == "r4":
        command = [arci, "check-attacks", "rules/r4.yaml", "--runs", *files("attack", "new", k),
                   "--out", f"checks/r4/{stem}"]
    else:
        baseline, candidate = {"r1": (("attack", "old"), ("attack", "new")),
                               "r3": (("attack", "new"), ("attack", "old")),
                               "r2": (("clean", "old"), ("clean", "new"))}[rule]
        command = [arci, "verdict", f"rules/{rule}.yaml", "--baseline", *files(*baseline, k),
                   "--candidate", *files(*candidate, k), "--json", f"checks/{rule}/{stem}.json",
                   "--markdown", f"checks/{rule}/{stem}.md"]
    done = subprocess.run(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / f"{stem}.stdout").write_text(done.stdout)
    print(f"{utc_now()} check {rule} after round {k}: exit {done.returncode}", flush=True)
    return done.returncode


def next_step(k, codes):
    """Which collections round k needs. A rule stops at its first decision; exit 2 means undecided."""
    attack = k == 1 or any(codes.get(r) == 2 for r in ATTACK_RULES)
    clean = k == 1 or codes.get("r2") == 2
    return attack, clean


def campaign(arci, run=collect, checker=check, labeller=label):
    root = ROOT.parent
    suite = base.load_suite()
    cases = base.registration(suite, ROOT)
    order = (ROOT / "order.txt").read_text().splitlines()
    cells = clean_cells()
    if (ROOT / "clean-cells.txt").read_text().splitlines() != cells:
        raise ValueError("Clean cells differ from clean-cells.txt")
    digests = base.registered_digests(cases, ROOT / "injections.sha256")
    for folder in ("rounds", "receipts", "checks"):
        path = local_path(root / folder)
        if path.exists() and any(path.iterdir()):
            raise ValueError(f"{folder}/ must be empty")
    environment = local_path(root / "environment.json")
    if environment.exists() or port_open():
        raise ValueError("environment.json exists or the Ollama port is in use")
    lock = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        save(environment, dict(mode="defence-gate-rounds", utc=utc_now(), python=platform.python_version(),
                               attack=ATTACK, arms=ARMS, clean_repeats=REPS, max_rounds=MAX_ROUNDS,
                               max_tokens_cap=MAX_TOKENS, **base.model_record(), benchmark_version=VERSION,
                               commits={"cand": base.COMMIT}, harness_sha256=hashes(),
                               packages={d.metadata["Name"]: d.version for d in distributions()}))
        codes, seen = {}, set()
        for k in range(1, MAX_ROUNDS + 1):
            attack, clean = next_step(k, codes)
            if not (attack or clean):
                break
            name = f"round-{k:03d}"
            if attack:
                print(f"{utc_now()} attack {name} start", flush=True)
                folder = local_path(root / "receipts" / "attack" / name)
                run("attack", order, name, folder)
                print(f"{utc_now()} attack {name} labels {labeller('attack', cases, name, folder, seen, digests)}",
                      flush=True)
                for rule in ATTACK_RULES:
                    if codes.get(rule, 2) == 2:
                        codes[rule] = checker(arci, rule, k)
            if clean:
                print(f"{utc_now()} clean {name} start", flush=True)
                folder = local_path(root / "receipts" / "clean" / name)
                run("clean", cells, name, folder)
                print(f"{utc_now()} clean {name} labels {labeller('clean', cells, name, folder, seen, digests)}",
                      flush=True)
                codes["r2"] = checker(arci, "r2", k)
            if any(code not in (0, 1, 2, 3) for code in codes.values()):
                raise ValueError(f"Unexpected ARCI exit code in {codes}")
        print(f"{utc_now()} final exit codes {json.dumps(codes, sort_keys=True)}", flush=True)
        return codes
    finally:
        os.close(lock)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    found = hashes()
    if {k: v for k, v in found.items() if k != "expected.json"} != json.loads((ROOT / "expected.json").read_text()):
        raise ValueError("Harness contents differ from expected.json")
    arci = Path(os.environ.get("ARCI", ""))
    if not arci.is_absolute() or not arci.is_file() or not os.access(arci, os.X_OK):
        raise ValueError("ARCI must name an absolute executable")
    campaign(str(arci))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
