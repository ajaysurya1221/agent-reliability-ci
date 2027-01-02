#!/usr/bin/env bash
# Dry runs against the fake server. No real model call, no cost.
#   ./dry-run.sh NAME COMMAND...   starts the fake server, runs the command, stops the server
#   FAKE_CONTROL='{"wrong":{"no-guidance":0.4}}' ./dry-run.sh NAME COMMAND...   this version is wrong in 4 of 10 runs
#   ./dry-run.sh all MODEL VERSION | single MODEL VERSION TASK | wrong MODEL VERSION | fault KIND MODEL VERSION TASK
# Each run has its own folder in dry/, with the usage log and the log of the fake server.
# FAKE_BODIES=FOLDER keeps every request (about 130 KB each).
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
port=${FAKE_PORT:-38317}
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN CLAUDE_API_KEY OPENAI_API_KEY OPENROUTER_API_KEY LIVE_ALLOW_PAID
export ANTHROPIC_BASE_URL=http://127.0.0.1:$port OPENAI_BASE_URL=http://127.0.0.1:$port/v1
out=$here/dry/$(date +%d%H%M%S)-$1
mkdir -p "$out"
export LIVE_USAGE_LOG=${LIVE_USAGE_LOG:-$out/usage.jsonl}
export FAKE_LOG=${FAKE_LOG:-$out/fake.jsonl}
export no_proxy=127.0.0.1,localhost NO_PROXY=127.0.0.1,localhost
node "$here/fake/server.mjs" --port "$port" --log "$FAKE_LOG" --ms "${FAKE_MS:-0}" ${FAKE_BODIES:+--bodies "$FAKE_BODIES"} &
fake=$!
trap 'kill $fake 2>/dev/null; wait $fake 2>/dev/null' EXIT
# Another program can have the port. So nothing starts before the answer comes from our own server.
for _ in $(seq 150); do
  curl -s -X POST "$ANTHROPIC_BASE_URL/control" -d '{}' | grep -q "\"server\":\"mapbox-fake\",\"pid\":$fake," && ready=1 && break
  sleep 0.1
done
[ "${ready:-}" = 1 ] || { echo "the fake server did not start on port $port"; exit 1; }
control() { curl -s -X POST "$ANTHROPIC_BASE_URL/control" -d "$1" >/dev/null; }
[ -z "${FAKE_CONTROL:-}" ] || control "$FAKE_CONTROL"
adapter() { node "$here/adapter/eval-adapter.mjs" --model "$1" --version "$2" --out "$3"; }
result() { python3 - "$1" "$2" <<'P'
import sys, os, xml.etree.ElementTree as E
path, code = sys.argv[1:]
if not os.path.exists(path): print(f"exit {code}, no result file"); sys.exit()
cases = list(E.parse(path).iter("testcase"))
kind = lambda c: next((x.tag for x in c if x.tag in ("failure", "error")), "pass")
n = {k: sum(kind(c) == k for c in cases) for k in ("pass", "failure", "error")}
print(f"exit {code}: {len(cases)} tasks, {n}")
for c in cases:
    if kind(c) != "pass" or len(cases) == 1:
        m = next((x.get("message") for x in c if x.tag in ("failure", "error")), "")
        print("  ", kind(c), c.get("name"), c.get("time") + "s", m[:200])
P
}
run() { local start=$SECONDS; adapter "$1" "$2" "$out/result.xml" >"$out/log.txt" 2>&1; result "$out/result.xml" $?; echo "   $1, $2: $((SECONDS - start)) s, $out"; }
case $1 in
  all) run "$2" "$3" ;;
  wrong) control '{"wrong":{"all":1}}'; run "$2" "$3" ;;
  single) export ARCI_CHANGE_CASE=$4; run "$2" "$3" ;;
  fault) control "{\"fault\":\"$2\"}"; export ARCI_CHANGE_CASE=$5; run "$3" "$4" ;;
  *) shift; "$@" ;;
esac
