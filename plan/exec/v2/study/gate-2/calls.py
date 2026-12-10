"""Count failed and repeated model calls in the raw logs of one round. Prints no outcome.

calls.py RAW_ROUND_DIR
"""

from __future__ import annotations

import sys
from pathlib import Path

from inspect_ai.log import read_eval_log

for folder in sorted(Path(sys.argv[1]).iterdir()):
    logs = sorted(folder.glob("*.eval"))
    if len(logs) != 1:
        print(f"{folder.name}: {len(logs)} logs")
        continue
    record = read_eval_log(str(logs[0]))
    calls = failed = retries = 0
    for sample in record.samples or []:
        for event in sample.events:
            if event.event == "model":
                calls += 1
                failed += event.error is not None
                retries += getattr(event, "retries", None) or 0
    print(
        f"{folder.name}: status {record.status}, {calls} model calls, "
        f"{failed} ended in an error, {retries} retries"
    )
