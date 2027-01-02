#!/bin/bash
# campaign.sh MODEL OLD NEW DIR [more options of arci check-change]
# The log of the calls goes to DIR.log (or LIVE_LOG_DIR), so each campaign has its own money limit.
set -u
here=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 4 ] || { echo "campaign.sh MODEL OLD NEW DIR" >&2; exit 5; }
model=$1; old=$2; new=$3; dir=$(realpath -m "$4"); shift 4
arci=${ARCI_SRC:-/live/../random-cases/src}
py=${ARCI_PYTHON:-/live/../build-ch/v3.14/bin/python}
own=$here/venv/bin/python
"$own" -I "$here/cost.py" --company "$model" > /dev/null || exit 5
export LIVE_LOG_DIR=${LIVE_LOG_DIR:-$dir.log} LIVE_CASES=${LIVE_CASES:-$here/cases.txt}
mkdir -p "$LIVE_LOG_DIR" "$(dirname "$dir")"; rm -f "$LIVE_LOG_DIR/first-run.txt"
PYTHONPATH=$arci "$py" -B -m arci check-change --rule random-cases --format junit \
  --baseline "$here/run.sh $model $old {out}" --candidate "$here/run.sh $model $new {out}" \
  --timeout-seconds "${LIVE_TIMEOUT:-300}" --out-dir "$dir" "$@"
code=$?
echo "--- $model, $old against $new"
cat "$LIVE_LOG_DIR/first-run.txt" 2>/dev/null || echo "the first run did not end"
"$own" -I "$here/first_run.py" "$dir/plan.json" "$LIVE_CASES"
"$own" -I "$here/cost.py" "$LIVE_LOG_DIR/usage.jsonl" 2>&1
exit $code
