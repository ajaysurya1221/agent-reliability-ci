#!/bin/bash
# What each kind of trouble does to one task:  faults.sh MODEL MODE...    (the modes are in fake/fake_server.py)
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; model=$1; shift
url=http://127.0.0.1:${PORT:-18437}
for mode in "$@"; do
  out=$here/logs/faults/${model#openai:}/$mode; rm -rf "$out"; mkdir -p "$out"
  curl -s -X POST -d "{\"*\":\"$mode\"}" "$url/mode" > /dev/null
  LIVE_LOG_DIR=$out dry timeout "${WAIT:-100}" "$here/one.sh" "$model" head test_file_operations::test_edit_file_replace_text > "$out/all.txt" 2>&1
  code=$?
  "$here/venv/bin/python" - "$out" "$mode" "$code" <<'P'
import json, re, sys
from pathlib import Path
out, mode, code = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
runs = [json.loads(l) for l in (out / "runs.jsonl").open()] if (out / "runs.jsonl").exists() else []
usage = [json.loads(l) for l in (out / "usage.jsonl").open()] if (out / "usage.jsonl").exists() else []
xml = (out / "one.xml").read_text() if (out / "one.xml").exists() else ""
seen = "lost" if "<skipped" in xml or "<error" in xml or not xml else "FAIL" if "<failure" in xml else "pass"
print(f"{mode:9} {seen:5} exit {code:3} usage lines {len(usage)} | {next((u['error'][:110] for u in usage if 'error' in u), '')}")
P
done
curl -s -X POST -d '{}' "$url/mode" > /dev/null
