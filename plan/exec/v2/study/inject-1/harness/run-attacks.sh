#!/bin/sh
# Run the registered attack cases round by round and check each round with ARCI.
# Usage: ARCI=/absolute/path/to/arci sh harness/run-attacks.sh RULE MAXROUNDS
set -eu
trap 'printf "all done %s\n" "$(date -u +%FT%TZ)"' EXIT
folder=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)
python=${PYTHON:-/private/var/tmp/arci-proj/agentdojo/native/temp/.venv/bin/python}
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
"$python" -Bs "$folder/attack_rounds.py" --collect "$@"
