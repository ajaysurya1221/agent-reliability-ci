#!/bin/sh
# compare.sh WORK OUT: the comparison, the same for the practice run and for a real one. It needs
#   at most 13 launches of 72 answers: one launch to list the cases, then 6 rounds of both versions.
# compare.sh WORK: two calls only, to see that the model answers and what a call costs.
#
# Set LLM_URL, LLM_MODEL and LLM_API_KEY for the model, and put arci on the PATH. CALLS_AT_ONCE is
# 4 unless you set it.
set -eu
fail() {
  echo "compare.sh: $1" >&2
  exit 3 # as ARCI does for ERROR
}
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
case $here$work in *\'*) fail "a path with an apostrophe does not work: $here, $work" ;; esac
if [ -z "${LLM_URL:-}" ] || [ -z "${LLM_MODEL:-}" ] || [ -z "${LLM_API_KEY:-}" ]; then
  fail "set LLM_URL, LLM_MODEL and LLM_API_KEY (any text if the model needs no key)"
fi
if [ $# = 1 ]; then
  set -- "$work/venv/bin/python" "$here/grade.py" --source "$work/old" \
    --cases "$work/new/evals/tool_choice" --only workspace-edit-multiline-block --only no-tool-greeting
else
  grade="'$work/venv/bin/python' '$here/grade.py' --cases '$work/new/evals/tool_choice' --out {out}"
  grade="$grade --concurrency ${CALLS_AT_ONCE:-4}"
  # Two versions that both fail everything do not differ, so the old one has to get half right.
  set -- arci check-change \
    --baseline "$grade --source '$work/old' --at-least 36" \
    --candidate "$grade --source '$work/new'" \
    --format csv --margin 1/10 --max-rounds 6 --timeout-seconds 7200 --out-dir "$2"
fi
# Another project's code runs here, so it gets no other secret or setting from this shell.
for name in $(env | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p'); do
  case $name in
    PATH | TMPDIR | LLM_URL | LLM_MODEL | LLM_API_KEY | HTTPS_PROXY | NO_PROXY | SSL_CERT_FILE) ;;
    *) unset "$name" ;;
  esac
done
# decafclaw loads its Tabstack tools only with a key, and two cases want them. No tool is ever run,
# so this one is not used.
export TABSTACK_API_KEY=unused
exec "$@"
