#!/bin/sh
set -eu
usage() {
    echo 'Supply absolute PYTHON and LIVE1_ROOT, a LIVE1_CAMPAIGN label, and MODEL CONTROL|SUBTLE|MIXED OUTDIR MAXROUNDS.' >&2
    exit 2
}
[ "$#" -eq 4 ] || usage
case "$2" in
    CONTROL) candidate=base ;;
    SUBTLE) candidate=subtle ;;
    MIXED) candidate=mixed ;;
    *) usage ;;
esac
case ${PYTHON:-} in /*) ;; *) usage ;; esac
case ${LIVE1_ROOT:-} in /*) ;; *) usage ;; esac
case ${LIVE1_CAMPAIGN:-} in ''|*[!a-zA-Z0-9_-]*) usage ;; esac
[ "${#LIVE1_CAMPAIGN}" -le 40 ] && [ -x "$PYTHON" ] || usage
command -v uvx >/dev/null || usage
export LIVE1_CAMPAIGN PYTHONDONTWRITEBYTECODE=1
folder=$("$PYTHON" -c 'import sys
from pathlib import Path
print(Path(sys.argv[1]).resolve(strict=True).parent)' "$0")
out=$("$PYTHON" - "$LIVE1_ROOT" "$folder" "$3" "$PYTHON" "$4" <<'PY'
import sys
from pathlib import Path

root, folder, out, python = map(Path, sys.argv[1:5])
if not sys.argv[5].isascii() or not sys.argv[5].isdigit() or not 5 <= int(sys.argv[5]) <= 60:
    sys.exit("round cap must be an integer from 5 through 60")
paths = (folder, folder/"live1_agent.py", folder/"env_record.py",
         out, out/"receipts", out/"campaign", out/"environment.json")
for path in (root, python, *paths):
    if {"Users", "home"}.intersection(path.parts + path.resolve().parts):
        sys.exit("neutral harness, evidence and interpreter paths are required")
root = root.resolve(strict=True)
for path in paths:
    if not path.resolve().is_relative_to(root):
        sys.exit("harness and evidence must be under LIVE1_ROOT")
print(out.resolve())
PY
) || usage
arm_command() {
    "$PYTHON" -c '
import shlex, sys
python, script, model, arm, receipts, campaign = sys.argv[1:]
print(shlex.join([python, script, "--model", model, "--arm", arm, "--tasks", "study",
                  "--out", "{out}", "--receipts", receipts, "--campaign="+campaign]))
' "$PYTHON" "$folder/live1_agent.py" "$1" "$2" "$out/receipts" "$LIVE1_CAMPAIGN"
}
baseline=$(arm_command "$1" base)
comparison=$(arm_command "$1" "$candidate")
"$PYTHON" "$folder/env_record.py" "$out/environment.json" || exit 2
status=0
uvx --offline --python 3.14 --from agent-reliability-ci==3.0.0 arci check-change \
    --format jsonl --margin 1/20 --baseline "$baseline" --candidate "$comparison" \
    --max-rounds "$4" --timeout-seconds 7200 --out-dir "$out/campaign" || status=$?
printf '%s\n' "$status"
exit 0
