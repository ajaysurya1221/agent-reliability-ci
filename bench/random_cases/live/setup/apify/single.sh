#!/bin/bash
# single.sh VERSION MODEL CASE-ID...   runs single tasks the way ARCI does
W=$(cd "$(dirname "$0")" && pwd); v=$1; m=$2; shift 2; mkdir -p "$W/logs"
for id in "$@"; do rm -f "$W/logs/single.xml"; s=$(date +%s.%N); ARCI_CHANGE_CASE="apify-mcp-server.evals.pr::$id" node "$W/run.mjs" --version "$v" --model "$m" --out "$W/logs/single.xml" >"$W/logs/single.out" 2>&1; c=$?; e=$(date +%s.%N)
[ -f "$W/logs/single.xml" ] || { cat "$W/logs/single.out"; exit $c; }
printf '%-12s %-18s %-52s exit %s  %.1f s  %s\n' "$v" "$m" "$id" $c "$(echo "$e - $s" | bc)" "$(grep -c '<testcase ' "$W/logs/single.xml") testcase, $(grep -o '<failure\|<error' "$W/logs/single.xml" | tr -d '<' | head -1)"; done
