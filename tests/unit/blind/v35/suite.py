"""Deterministic external suite. The CLI launches this script once per arm."""

import json
import os
import sys
import time
from pathlib import Path


def main() -> None:
    config_file, output, token, home = sys.argv[1:]
    config = Path(config_file)
    settings = json.loads(config.read_text())
    arm = os.environ["ARCI_CHANGE_ARM"]
    number = int(os.environ["ARCI_CHANGE_ROUND"])
    destination = Path(output)
    provenance = destination.parent.parent / "provenance.json"
    if number == 0 and provenance.is_file():
        config.with_suffix(".discovery-provenance").write_bytes(provenance.read_bytes())
    plan = destination.parent.parent / "plan.json"
    first_plan = config.with_suffix(".first-plan")
    if number == 1 and plan.is_file() and not first_plan.exists():
        first_plan.write_bytes(plan.read_bytes())
    with config.with_suffix(".calls").open("a") as calls:
        print(json.dumps([arm, number, provenance.is_file()]), file=calls)
    print(token, home)
    print(home, token, file=sys.stderr)
    time.sleep(settings["delays"].get(str(number), 0))
    if number == settings.get("crash"):
        sys.exit(17)
    schedule = settings["rounds"]
    pattern = schedule[min(max(number - 1, 0), len(schedule) - 1)]
    labels = {
        "T": ("pass", "pass"),
        "F": ("fail", "fail"),
        "W": ("fail", "pass"),
        "L": ("pass", "fail"),
        "E": ("error", "pass"),
        "M": ("pass", None),
    }
    with destination.open("w", encoding="utf-8") as stream:
        for task, cell in zip(settings["ids"], pattern, strict=True):
            outcome = labels[cell][int(arm == "candidate")] if number else "pass"
            if outcome is not None:
                row = dict(task_id=task, outcome=outcome, round=number)
                if settings["canary_export"]:
                    row["model_text"] = token + " " + home
                print(json.dumps(row), file=stream)


if __name__ == "__main__":
    main()
