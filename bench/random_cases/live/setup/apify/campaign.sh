#!/bin/bash
# campaign.sh OLD NEW MODEL OUT-DIR [more options of arci check-change]
#   versions: before-docs, docs, head, head-cut     models: see models.mjs. Both versions get the same model.
# CASES=cases-docs.txt takes the tasks of that file instead of cases.txt.
# The key, the usage log and the budget come from the environment, see README.md.
W=$(cd "$(dirname "$0")" && pwd); old=$1; new=$2; model=$3; dir=$4; shift 4
cases=$W/${CASES:-cases.txt}
# 900 seconds for one run: a run of one task can need 5 tries of 90 seconds and the waits between them, 458 seconds in all.
S=/live/..
export PYTHONPATH=${ARCI_SRC:-$S/random-cases/src}
exec "${ARCI_PYTHON:-$S/build-ch/v3.14/bin/python}" -m arci check-change \
  --baseline "node $W/run.mjs --version $old --model $model --cases $cases --out {out}" \
  --candidate "node $W/run.mjs --version $new --model $model --cases $cases --out {out}" \
  --rule random-cases --timeout-seconds 900 --out-dir "$dir" "$@"
