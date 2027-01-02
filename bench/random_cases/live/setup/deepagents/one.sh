#!/bin/bash
# One task, once, by hand:  one.sh MODEL VERSION FILE::TEST[-CASE]   for example
#   one.sh openai:gpt-6-luna head test_system_prompt::test_custom_system_prompt     (one call)
#   one.sh openai:gpt-6-luna head test_external_benchmarks::test_frames-frames_10
# It uses ARCI's own way to run one task, so it sends what a pair sends. The log goes to live/one, with the fake
# server to logs/one (or LIVE_LOG_DIR).
set -u
here=$(cd "$(dirname "$0")" && pwd)
[ $# = 3 ] || { echo "one.sh MODEL VERSION FILE::TEST[-CASE]" >&2; exit 5; }
model=$1; version=$2; test=${3%%-*}; part=${3#"$test"}
own=$here/live/one; [ -n "${LIVE_FAKE:-}" ] && own=$here/logs/one
export LIVE_LOG_DIR=${LIVE_LOG_DIR:-$own}; mkdir -p "$LIVE_LOG_DIR"
export ARCI_CHANGE_CASE="tests.evals.$test[$model$part]" PYTEST_PLUGINS=arci_change_case
export PYTHONPATH=${ARCI_SRC:-/live/../random-cases/src}/arci/pytest_plugin
"$here/run.sh" "$model" "$version" "$LIVE_LOG_DIR/one.xml"; code=$?
tail -n 1 "$LIVE_LOG_DIR/runs.jsonl"
"$here/venv/bin/python" -I "$here/cost.py" "$LIVE_LOG_DIR/usage.jsonl"
exit $code
