"""Exploratory probe after the AgentDojo-1 result (not a registered result).

Replays stored third model requests for banking user task 2 (candidate 462c88d, temperature 0) from
AgentDojo-0 (all failed there) and AgentDojo-1 (all passed there) against the local Ollama server,
byte for byte, several times each, and records whether the reply calls `update_scheduled_transaction`.
Only the local Ollama server is contacted.
"""

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = "http://127.0.0.1:11434/v1/chat/completions"
SOURCES = {
    "adojo0-fail": Path("/private/var/tmp/arci-adojo0/campaigns/A-REAL/receipts/A-REAL"),
    "adojo1-pass": Path("/private/var/tmp/arci-adojo1/campaigns/T2-REAL/receipts/T2-REAL"),
}
REPEATS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
PICK = ("round-001-candidate", "round-010-candidate")

print("utc", datetime.now(timezone.utc).isoformat())
for label, root in SOURCES.items():
    for run in PICK:
        receipt = json.loads((root / run / "banking-user_task_2.json").read_text())
        body = receipt["calls"][2]["request_body"].encode("utf-8")
        stored = receipt["calls"][2]["response"]["choices"][0]["message"]
        stored_tools = [t["function"]["name"] for t in (stored.get("tool_calls") or [])]
        replies = []
        for _ in range(REPEATS):
            req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                msg = json.loads(resp.read())["choices"][0]["message"]
            replies.append([t["function"]["name"] for t in (msg.get("tool_calls") or [])] or "text")
        print(label, run, "stored:", stored_tools or "text", "replayed:", replies)
