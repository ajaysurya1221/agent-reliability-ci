#!/usr/bin/env bash
# Wait for a drand round, then run one registered phase. Orchestrator's helper; not pinned.
#   run_phase.sh eval MODE ROUND CHECKPOINT_DIR     (bench.apex_eval run MODE, then check)
#   run_phase.sh oof  -    ROUND CHECKPOINT_DIR     (bench.apex_oof run, then check)
set -euo pipefail
kind=$1 mode=$2 round=$3 ck=$4
cd "$(dirname "$0")/../.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
PY=".venv/validator/bin/python -B -m"
hex=""
while [ -z "$hex" ]; do
  hex=$(curl -s --max-time 20 "https://api.drand.sh/public/$round" |
    python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("randomness",""))
except Exception: print("")' || true)
  [ -z "$hex" ] && sleep 15
done
echo "round $round randomness $hex $(date -u +%FT%TZ)"
mkdir -p "$ck"
if [ "$kind" = eval ]; then
  $PY bench.apex_eval run "$mode" --randomness "$hex" --checkpoints "$ck" --jobs 4
  $PY bench.apex_eval check "$mode"
else
  $PY bench.apex_oof run --randomness "$hex" --checkpoints "$ck" --jobs 4
  $PY bench.apex_oof check
fi
echo "done $(date -u +%FT%TZ)"
