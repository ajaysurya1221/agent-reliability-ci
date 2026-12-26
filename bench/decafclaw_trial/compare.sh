#!/bin/sh
# compare.sh WORK OUT: the comparison itself, the same for the practice run and for a real one.
# Set LLM_URL, LLM_MODEL and LLM_API_KEY for the model, and put arci on the PATH.
# At most 13 launches of 72 calls each, so 936 calls: 1 launch to list the cases, then 6 rounds.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
# decafclaw loads its Tabstack tools only with a key, and two cases want them. No tool is ever run,
# so this one is not used.
export TABSTACK_API_KEY=unused
grade="'$work/venv/bin/python' '$here/grade.py' --cases '$work/new/evals/tool_choice' --out {out}"
exec arci check-change \
  --baseline "$grade --source '$work/old'" \
  --candidate "$grade --source '$work/new'" \
  --format csv --margin 1/10 --max-rounds 6 --timeout-seconds 1800 --out-dir "$2"
