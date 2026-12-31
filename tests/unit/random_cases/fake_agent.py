"""A made-up evaluation that runs one task if ARCI asks for it.

    python fake_agent.py VERSION FORMAT TASKS MODE OUT

The new version fails every second task. MODE changes how it behaves, see below.
"""

import json
import os
import signal
import subprocess
import sys
import time
from types import FrameType


def stop(number: int, frame: FrameType | None) -> None:
    """Like docker run, which needs a moment to stop its container."""
    time.sleep(0.3)
    open(f"{sys.argv[-1]}.stopped", "w").close()
    os._exit(1)


def main() -> int:
    version, fmt, count, mode, out = sys.argv[1:]
    asked = os.environ.get("ARCI_CHANGE_CASE")
    slot = int(os.environ.get("ARCI_CHANGE_SLOT", "0"))
    number = int(os.environ["ARCI_CHANGE_ROUND"])
    names = [f"task-{i:02d}" for i in range(int(count))]
    if asked is not None and mode != "runs-all":
        names = [name for name in names if name == asked]
    folder = os.path.dirname(out)
    if not number:  # the set-up check, and the first run
        if mode == ("slow-first" if asked is None else "slow-check"):
            time.sleep(30)
        elif mode == "links-at-once" and asked is not None:
            os.symlink(out, os.path.join(folder, f"latest-{version}.log"))
        elif mode == "bad-name" and asked is None:
            names[0] = "task-00\0x\\y"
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
            with open(os.path.join(folder, "..", "00001", f"baseline.{fmt}"), "a") as file:
                file.write("\n")
        elif mode == "edit-log" and number == 3:
            with open(os.path.join(folder, "..", "..", "pairs.jsonl"), "r+") as file:
                file.write(" ")  # over the first line
        elif mode == "deletes" and number == 2:
            for name in os.listdir(folder):
                os.remove(os.path.join(folder, name))
        elif mode == "links" and number == 2:
            os.symlink(out, os.path.join(folder, f"latest-{version}.log"))
        elif mode == "backslash" and number == 2:
            open(os.path.join(folder, "log-\\xe9.txt"), "w").close()
        elif mode == "crash-then-other" and number > 1:
            if number == 2:
                return 7
            rows = [("task-00", "pass"), ("task-01", "pass")]
        elif mode == "container" and number > 1:
            signal.signal(signal.SIGTERM, stop)
            open(f"{out}.runs", "w").close()
            time.sleep(30)
        elif mode == "stubborn" and number > 1:
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            open(f"{out}.runs", "w").close()
            time.sleep(30)
    if mode == "left-out" and asked is None:
        rows[:2] = [(name, "error") for name, _ in rows[:2]]
    arm = os.environ["ARCI_CHANGE_ARM"]
    with open(out, "w", encoding="utf-8") as file:
        if fmt == "csv":
            file.write("task_id,arm,round,outcome\n")
            file.writelines(f"{name},{arm},{number},{outcome}\n" for name, outcome in rows)
            if mode == "open-quote" and (number == 3 if number else asked is not None):
                file.write('"')  # a file that was cut off in the middle
        else:
            for name, outcome in rows:
                row = {"task_id": name, "arm": arm, "round": number, "outcome": outcome}
                file.write(json.dumps(row) + "\n")
    with open(f"{out}.times", "w", encoding="utf-8") as file:
        json.dump([started, time.monotonic()], file)
    return 0 if all(outcome == "pass" for _, outcome in rows) else 1


sys.exit(main())
