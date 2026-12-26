#!/bin/sh
# compare.sh WORK OUT: the comparison, the same for the practice run and for a real one. It needs at
#   most 41 launches of 17 tasks: one launch to list the tasks, then 20 rounds of both versions.
# compare.sh WORK: one task only, to see that the model answers and what it costs.
#
# Set LLM_URL, LLM_MODEL and LLM_API_KEY for the model, and put arci on the PATH. TASKS_AT_ONCE is
# 4 unless you set it. The model runs shell commands on this machine, so use one that you
# can lose and that holds no other secret.
set -eu
unset CDPATH
fail() {
  echo "compare.sh: $1" >&2
  exit 3 # as ARCI does for ERROR
}
here=$(cd "$(dirname "$0")/../.." && pwd)
if [ $# != 1 ] && [ $# != 2 ]; then fail "give it WORK, or WORK and OUT"; fi
if [ ! -d "$1/new" ]; then fail "$1 is not a folder that setup.sh made"; fi
work=$(cd "$1" && pwd)
case $here$work in *\'*) fail "a path with an apostrophe does not work: $here, $work" ;; esac
if [ -z "${LLM_URL:-}" ] || [ -z "${LLM_MODEL:-}" ] || [ -z "${LLM_API_KEY:-}" ]; then
  fail "set LLM_URL, LLM_MODEL and LLM_API_KEY (any text if the model needs no key)"
fi
if [ $# = 1 ]; then
  set -- "$work/venv/bin/python" -m bench.hermes_trial.launch \
    --work "$work" --version old --only search_content
else
  case $2 in /*) out=$2 ;; *) out=$PWD/$2 ;; esac
  launch="'$work/venv/bin/python' -m bench.hermes_trial.launch --work '$work' --out {out}"
  launch="$launch --concurrency ${TASKS_AT_ONCE:-4}"
  # Two versions that both fail everything do not differ, so the old one has to get a few right. One
  # launch with fewer ends the run, so the number is low: a model that gets 60% right is safe.
  set -- arci check-change \
    --baseline "$launch --version old --at-least 4" \
    --candidate "$launch --version new" \
    --format csv --margin 1/20 --max-rounds 20 --timeout-seconds 7200 --out-dir "$out"
fi
cd "$here"
# Another project's code runs here, so it inherits no other setting from this shell. This does not
# hide anything: the agent has the rights of your account and can look up the key in /proc.
for name in $(env | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p'); do
  case $name in
    PATH | TMPDIR | LLM_URL | LLM_MODEL | LLM_API_KEY | HTTPS_PROXY | https_proxy) ;;
    NO_PROXY | no_proxy | SSL_CERT_FILE) ;;
    *) unset "$name" ;;
  esac
done
exec "$@"
