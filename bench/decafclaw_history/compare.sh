#!/bin/sh
# compare.sh WORK COMMIT OUT [MARGIN ROUNDS]: one change, with `arci check-change --against`. WORK
# comes from setup.sh, and COMMIT is one of the names in WORK/changes. Without the last two, the
# margin is 5 points and it takes at most 41 launches: one to list the cases, then 20 rounds of both
# versions.
#
# Set LLM_URL, LLM_MODEL and LLM_API_KEY, and put arci on the PATH.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
commit=$2
margin=${4:-1/20}
rounds=${5:-20}
case $3 in /*) out=$3 ;; *) out=$PWD/$3 ;; esac
command="'$work/venv/$commit/bin/python' '$here/launch.py' --out {out} --calls-at-once ${CALLS_AT_ONCE:-8}"
field() { awk -F, -v commit="$commit" -v field="$1" 'index($1, commit) == 1 { print $field }' "$here/changes.csv"; }
# The cases for a new tool: the old version cannot pick what it does not have.
for case in $(field 3); do
  command="$command --skip $case"
done
cd "$work/changes/$commit"
exec "$here/clean.sh" arci check-change --against HEAD~1 --tests "$(field 5)" \
  --command "$command" --format csv --margin "$margin" --max-rounds "$rounds" \
  --timeout-seconds 3600 --out-dir "$out"
