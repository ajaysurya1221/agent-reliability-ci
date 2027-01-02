#!/bin/bash
# dry_runs.sh [MODEL...]   full runs against the fake server, one for each kind of answer and trouble. Costs nothing.
# Prints: model, what the fake server does, passed, failed, errors, exit code of the run, and whether that is as expected.
W=$(cd "$(dirname "$0")" && pwd); D=$W/logs/dry; mkdir -p "$D"
[ $# -gt 0 ] || set -- claude-haiku-5-5 claude-sonnet-5-6 gpt-6-luna gpt-6.1-terra
for m in "$@"; do for mode in oracle wrong wrongargs text refusal badjson cut failed othermodel unknownmodel e429 e500 e529 hang flaky429 slowfirst; do
  case $mode in
    oracle|flaky429|slowfirst) want="84 0 0 exit 0";;
    wrong|wrongargs|text|refusal) want="0 84 0 exit 1";;
    badjson) case $m in gpt-*) want="0 84 0 exit 1";; *) want="84 0 0 exit 0";; esac;;
    *) want="0 0 84 exit 3";;
  esac
  f=$D/$m-$mode; rm -f "$f".*
  "$W/with_fake.sh" $mode "$f.fake.jsonl" --bodies "$f.bodies" -- env APIFY_EVAL_USAGE="$f.usage.jsonl" APIFY_EVAL_TRY_SECONDS=2 \
    node "$W/run.mjs" --version docs --model "$m" --out "$f.xml" >"$f.out" 2>&1; code=$?
  n=$(grep -c '<testcase ' "$f.xml"); bad=$(grep -c '<failure ' "$f.xml"); err=$(grep -c '<error ' "$f.xml")
  got="$((n - bad - err)) $bad $err exit $code"
  printf '%-18s %-13s %-16s %s\n' "$m" $mode "$got" "$([ "$got" = "$want" ] && echo 'as expected' || echo "NOT AS EXPECTED: $want")"
  [ $mode = oracle ] || rm -rf "$f.bodies"
done; done
