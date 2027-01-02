#!/bin/bash
# All tasks once with each version against the fake server: the "first run" of the dry run.
#   first_runs.sh MODEL VERSION...      the logs go to logs/first/MODEL/VERSION (FOLDER=name for another one than "first")
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; model=$1; shift
for v in "$@"; do
  out=$here/logs/${FOLDER:-first}/${model#openai:}/$v; rm -rf "$out"; mkdir -p "$out"
  s=$(date +%s)
  LIVE_LOG_DIR=$out dry timeout 600 "$here/run.sh" "$model" "$v" "$out/all.xml" > "$out/all.txt" 2>&1
  echo "$model $v exit $? $(($(date +%s)-s)) s: $(cat "$out/first-run.txt" 2>/dev/null | head -1)"
done
