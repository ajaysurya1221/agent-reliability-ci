#!/bin/bash
# The tasks of singles.txt, one at a time, as in a pair:  singles.sh MODEL VERSION...
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; model=$1; shift
while read -r task; do
  for v in "$@"; do
    out=$here/logs/singles/${model#openai:}/$v/${task##*::}; rm -rf "$out"; mkdir -p "$out"
    s=$(date +%s.%N)
    LIVE_LOG_DIR=$out dry timeout 100 "$here/one.sh" "$model" "$v" "$task" > "$out/all.txt" 2>&1 < /dev/null
    code=$?
    echo "$model $v exit $code $(echo "$(date +%s.%N) - $s" | bc | cut -c1-5) s | $(grep -o '<testsuite [^>]*>' "$out/one.xml" 2>/dev/null | grep -o 'errors="[0-9]*" failures="[0-9]*" skipped="[0-9]*" tests="[0-9]*"') | ${task##*::}"
  done
done < "$here/singles.txt"
