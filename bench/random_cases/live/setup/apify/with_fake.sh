#!/bin/bash
# with_fake.sh MODE LOG [fake_api options --] COMMAND...   starts the fake API on a free port, runs COMMAND with
# the address of both companies set to it and without any real key, and stops the fake API again.
set -u
W=$(cd "$(dirname "$0")" && pwd); mode=$1; log=$2; shift 2
extra=(); if [[ " $* " == *" -- "* ]]; then while [ "$1" != "--" ]; do extra+=("$1"); shift; done; shift; fi
mkdir -p "$W/logs"; out=$(mktemp "$W/logs/fake.XXXXXX")
env -i PATH="$PATH" node "$W/fake_api.mjs" --port 0 --mode "$mode" --log "$log" --cases "$W/src/7b7a209/evals/cases/pr" "${extra[@]}" >"$out" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null; rm -f "$out"' EXIT
for _ in $(seq 100); do url=$(grep -o 'http://127[0-9.:]*' "$out" 2>/dev/null) && [ -n "$url" ] && break; sleep 0.1; done
[ -n "${url:-}" ] || { cat "$out" >&2; exit 9; }
# An empty environment: no key, no token and nothing of the session that starts this can reach the command.
env -i PATH="$PATH" HOME="$W/home" LANG=C.UTF-8 ANTHROPIC_BASE_URL="$url" ANTHROPIC_API_KEY=not-a-key \
  OPENAI_BASE_URL="$url/v1" OPENAI_API_KEY=not-a-key-either "$@"
