"""A made-up evaluation that runs one task if ARCI asks for it.

    python fake_agent.py VERSION FORMAT TASKS MODE OUT

The new version fails every second task. MODE changes how it behaves, see below.
"""

import json
import os
import subprocess
import sys
import time


def main() -> int:
    version, fmt, count, mode, out = sys.argv[1:]
    asked = os.environ.get("ARCI_CHANGE_CASE")
    slot = int(os.environ.get("ARCI_CHANGE_SLOT", "0"))
    number = int(os.environ["ARCI_CHANGE_ROUND"])
    names = [f"task-{i:02d}" for i in range(int(count))]
    if asked is not None and mode != "runs-all":
        names = [name for name in names if name == asked]
    started = time.monotonic()
    if sys.stdin.read():
        return 9
    rows: list[tuple[str, str]] = []
    for name in names:
        ok = version == "old" or int(name[-2:]) % 2 > 0
        rows.append((name, "pass" if ok else "fail"))
    if number:
        if mode == "late-first":  # the first pairs of a group end last
            time.sleep(max(0.0, 0.12 - 0.04 * slot))
        elif mode == "hang" or (mode == "hang-once" and number == 2 and version == "new"):
            subprocess.Popen([sys.executable, "-ISc", f"import time  # {out}\ntime.sleep(30)"])
            time.sleep(30)
        elif mode == "crash":
            print("no key", file=sys.stderr)
            return 7
        elif mode == "crash-once" and number == 2:
            return 7
        elif mode == "empty":
            rows = []
        elif mode == "no-file":
            return 0
        elif mode == "other" and number == 3:
            rows = [("task-00", "pass"), ("task-01", "pass")]
        elif mode == "outage" and number > 4:
            rows = [(name, "fail") for name, _ in rows]
        elif mode == "overwrite" and number == 3:
            earlier = os.path.join(os.path.dirname(out), "..", "00001", f"baseline.{fmt}")
            with open(earlier, "a") as file:
                file.write("\n")
    arm = os.environ["ARCI_CHANGE_ARM"]
    with open(out, "w", encoding="utf-8") as file:
        if fmt == "csv":
            file.write("task_id,arm,round,outcome\n")
            file.writelines(f"{name},{arm},{number},{outcome}\n" for name, outcome in rows)
        else:
            for name, outcome in rows:
                row = {"task_id": name, "arm": arm, "round": number, "outcome": outcome}
                file.write(json.dumps(row) + "\n")
    with open(f"{out}.times", "w", encoding="utf-8") as file:
        json.dump([started, time.monotonic()], file)
    return 0 if all(outcome == "pass" for _, outcome in rows) else 1


sys.exit(main())
