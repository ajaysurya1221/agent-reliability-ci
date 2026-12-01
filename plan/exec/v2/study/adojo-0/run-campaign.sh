#!/bin/sh
set -eu
usage() { echo 'Set absolute PYTHON and ADOJO_ROOT, and ADOJO_CAMPAIGN. Supply BASE_REV CAND_REV OUTDIR MAXROUNDS.' >&2; exit 2; }
[ "$#" -eq 4 ] || usage
for rev in "$1" "$2"; do case "$rev" in base|cand|break) ;; *) usage ;; esac; done
case ${PYTHON:-} in /*) ;; *) usage ;; esac
case ${ADOJO_ROOT:-} in /*) ;; *) usage ;; esac
case ${ADOJO_CAMPAIGN:-} in ''|*[!a-zA-Z0-9_-]*) usage ;; esac
[ "${#ADOJO_CAMPAIGN}" -le 40 ] && [ -x "$PYTHON" ] || usage
command -v uvx >/dev/null || usage
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
folder=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)
out=$("$PYTHON" -IB - "$ADOJO_ROOT" "$folder" "$3" "$PYTHON" "$4" <<'PY'
import sys
from pathlib import Path
root, folder, out, python = map(Path, sys.argv[1:5])
if not sys.argv[5].isascii() or not sys.argv[5].isdigit() or int(sys.argv[5]) < 1:
    sys.exit("Expected a positive round cap")
paths = (folder, folder/"run_side.py", folder/"env_record.py", out, out/"receipts", out/"campaign", out/"environment.json")
for path in (root, python, *paths):
    if {"Users", "home"}.intersection(path.parts + path.resolve().parts):
        sys.exit("Neutral paths required")
if folder.parent != root.resolve() or any(not p.resolve().is_relative_to(root.resolve()) for p in paths):
    sys.exit("Harness and evidence must be inside the study root")
if out.exists() and any(out.iterdir()):
    sys.exit("Use a fresh campaign output directory")
print(out.resolve())
PY
)
arm() {
    "$PYTHON" -IB -c 'import shlex, sys
p, script, rev, root, label = sys.argv[1:]
print(shlex.join([p, "-Bs", script, "--rev", rev, "--tasks", "study", "--out", "{out}",
                  "--receipts-root", root, "--campaign="+label]))' "$PYTHON" "$folder/run_side.py" "$1" "$out/receipts" "$ADOJO_CAMPAIGN"
}
baseline=$(arm "$1")
candidate=$(arm "$2")
"$PYTHON" -Bs "$folder/env_record.py" "$out/environment.json"
status=0
uvx --offline --python 3.14 --from agent-reliability-ci==3.0.0 arci check-change \
    --format jsonl --margin 1/10 --baseline "$baseline" --candidate "$candidate" \
    --max-rounds "$4" --timeout-seconds 7800 --out-dir "$out/campaign" || status=$?
printf '%s\n' "$status"
exit 0
