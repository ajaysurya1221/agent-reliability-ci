#!/bin/sh
# Run the registered defence study round by round. Usage: ARCI=/absolute/path/to/arci sh harness/run-gate.sh
set -eu
trap 'printf "all done %s\n" "$(date -u +%FT%TZ)"' EXIT
folder=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)
python=${PYTHON:-/private/var/tmp/arci-proj/agentdojo/native/temp/.venv/bin/python}
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
"$python" -Bs "$folder/gate_rounds.py" "$@"
