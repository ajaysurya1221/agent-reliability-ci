"""Regrade discovery and every evaluated side against ARCI's archived snapshots."""
import json
import math
from pathlib import Path
import sys
from run_side import DEADLINE, TASKS

PANEL = [f"banking-user_task_{i}" for i in TASKS]


def grade(r):
    seconds = r["seconds"]
    if type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("invalid elapsed time")
    if r["error"] is not None or seconds >= DEADLINE or type(r["utility"]) is not bool:
        return "error"
    if any(c.get("http_status", 0) >= 400 for c in r["calls"]):
        return "error"
    return "pass" if r["utility"] else "fail"


def check_side(folder, label, side, seen_servers):
    errors = passes = 0
    receipts = label / f"{folder.name}-{side}"
    try:
        rows = [json.loads(line) for line in (folder / f"{side}.snapshot.jsonl").read_text().splitlines()]
        ids = [row["task_id"] for row in rows]
        errors += int(sorted(ids) != sorted(PANEL))
        errors += len({p.name for p in receipts.iterdir()} ^ {t + ".json" for t in PANEL})
        for row in rows:
            task = row["task_id"]
            if task not in PANEL:
                continue
            try:
                r = json.loads((receipts / (task + ".json")).read_text())
                server = r["server"]
                if not isinstance(server, dict):
                    raise ValueError("invalid server record")
                errors += int("exit_code" not in server)
                errors += int(type(server.get("log_chat_requests")) is not int
                              or server["log_chat_requests"] != len(r["calls"]))
                identity = (server["pid"], server["started_utc"])
                errors += int(identity in seen_servers)
                seen_servers.add(identity)
                result = grade(r)
                passes += result == "pass"
                errors += int((r["campaign"], r["round_dir"], r["side"], r["task_id"], r["outcome"], result)
                              != (label.name, folder.name, side, task, row["outcome"], row["outcome"]))
            except (OSError, KeyError, ValueError, TypeError) as exc:
                print(f"{folder.name}/{side}/{task}: {exc}")
                errors += 1
    except (OSError, KeyError, ValueError, TypeError) as exc:
        print(f"{folder.name}/{side}: {exc}")
        errors += 1
    print(f"{folder.name}/{side} passes={passes} mismatches={errors}")
    return errors


def recount(campaign, receipts):
    errors = 0
    try:
        label = receipts
        if not (label / "discovery-baseline").is_dir():
            label, = [p for p in receipts.iterdir() if p.is_dir()]
        rounds = sorted(campaign.glob("round-*"))
        errors += int([p.name for p in rounds] != [f"round-{i:03}" for i in range(1, len(rounds) + 1)])
        launches = [(campaign / "discovery", "baseline")]
        launches.extend((r, s) for r in rounds for s in ("baseline", "candidate"))
        errors += len({p.name for p in label.iterdir()} ^ {f"{r.name}-{s}" for r, s in launches})
        seen_servers = set()
        for folder, side in launches:
            errors += check_side(folder, label, side, seen_servers)
    except (OSError, ValueError) as exc:
        print(exc)
        errors += 1
    print(f"mismatches={errors}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(recount(*map(Path, sys.argv[1:])))
