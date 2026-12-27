#!/bin/sh
# switch.sh WORK COMMIT OLD_MODEL NEW_MODEL OUT: the new version of a change with two models. The
# prompt, the tools and the cases are the same on both sides, and only the model changes. The cases
# are the ones that compare.sh and sample.sh use. If NEW_MODEL is at another provider, its address
# and key go into OTHER_LLM_URL and OTHER_LLM_API_KEY.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
command="'$work/venv/$2/bin/python' '$here/launch.py' --source '$work/changes/$2' --out {out} --calls-at-once ${CALLS_AT_ONCE:-8}"
for case in $(awk -F, -v commit="$2" 'index($1, commit) == 1 { print $3 }' "$here/changes.csv"); do
  command="$command --skip $case"
done
other=
if [ -n "${OTHER_LLM_URL:-}" ]; then
  : "${OTHER_LLM_API_KEY:?is missing}"
  other=" --other"
fi
exec "$here/clean.sh" arci check-change \
  --baseline "$command --model $3" --candidate "$command --model $4$other" \
  --format csv --margin 1/20 --max-rounds 20 --timeout-seconds 3600 --out-dir "$5"
