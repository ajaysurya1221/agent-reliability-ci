#!/bin/sh
set -eu
usage() {
    echo 'Supply absolute PYTHON and LIVE2_ROOT, a LIVE2_CAMPAIGN label, and MODEL CONTROL|MIXED|PLANTED OUTDIR MAXROUNDS ARCI TASKS [OPTIONS...].' >&2
    exit 2
}
[ "$#" -ge 6 ] || usage
case "$2" in
    CONTROL) candidate=base ;;
    PLANTED) candidate=planted ;;
    MIXED) candidate=mixed ;;
    *) usage ;;
esac
case ${PYTHON:-} in /*) ;; *) usage ;; esac
case ${LIVE2_ROOT:-} in /*) ;; *) usage ;; esac
case ${LIVE2_CAMPAIGN:-} in ''|*[!a-zA-Z0-9_-]*) usage ;; esac
[ "${#LIVE2_CAMPAIGN}" -le 40 ] && [ -x "$PYTHON" ] || usage
command -v uvx >/dev/null || usage
export LIVE2_CAMPAIGN PYTHONDONTWRITEBYTECODE=1
folder=$("$PYTHON" -c 'import sys
from pathlib import Path
print(Path(sys.argv[1]).resolve(strict=True).parent)' "$0")
out=$("$PYTHON" - "$LIVE2_ROOT" "$folder" "$3" "$PYTHON" "$4" <<'PY'
import os, sys
from pathlib import Path

root, folder, out, python = map(Path, sys.argv[1:5])
if not sys.argv[5].isascii() or not sys.argv[5].isdigit() or not 5 <= int(sys.argv[5]) <= 80:
    sys.exit("round cap must be an integer from 5 through 80")
paths = (folder, folder/"live2_agent.py", folder/"env_record.py",
         out, out/"receipts", out/"campaign", out/"environment.json", out/"command.json")
for path in (root, python, *paths):
    if {"Users", "home"}.intersection(path.parts + path.resolve().parts):
        sys.exit("neutral harness, evidence and interpreter paths are required")
expected = root / "campaigns" / os.environ["LIVE2_CAMPAIGN"]
if out != expected or out.resolve() != root.resolve(strict=True) / "campaigns" / out.name:
    sys.exit("output must be the registered campaign directory")
root = root.resolve(strict=True)
for path in paths:
    if not path.resolve().is_relative_to(root):
        sys.exit("harness and evidence must be under LIVE2_ROOT")
if any(path.resolve() != out.resolve() / path.name for path in paths if path.parent == out):
    sys.exit("campaign artifacts must stay in their registered directory")
print(out.resolve())
PY
) || usage
arm_command() {
    "$PYTHON" -c '
import shlex, sys
python, script, model, arm, receipts, campaign, tasks = sys.argv[1:]
print(shlex.join([python, script, "--model", model, "--arm", arm, "--tasks", tasks,
                  "--out", "{out}", "--receipts", receipts, "--campaign="+campaign]))
' "$PYTHON" "$folder/live2_agent.py" "$1" "$2" "$out/receipts" "$LIVE2_CAMPAIGN" "$tasks"
}
model=$1
kind=$2
cap=$4
arci=$5
tasks=$6
shift 6
spec=$("$PYTHON" "$folder/campaign_config.py" "$model" "$kind" "$cap" "$arci" "$tasks" "$@") || exit 2
if [ "$arci" = rc ]; then
    export LIVE2_RC_WHEEL="$spec"
fi
baseline=$(arm_command "$model" base)
comparison=$(arm_command "$model" "$candidate")
"$PYTHON" "$folder/env_record.py" "$out/environment.json" --arci "$arci" || exit 2
status=0
set -- check-change \
    --format jsonl --baseline "$baseline" --candidate "$comparison" \
    --max-rounds "$cap" --timeout-seconds 7200 --out-dir "$out/campaign" "$@"
"$PYTHON" -c 'import json, sys
with open(sys.argv[1], "x") as f:
    json.dump(sys.argv[2:], f)' "$out/command.json" "$@"
uvx --offline --python 3.14 --from "$spec" arci "$@" || status=$?
printf '%s\n' "$status"
exit 0
