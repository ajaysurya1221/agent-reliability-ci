#!/bin/bash
# What the maintainers' own agent code sends, seen by the fake API. Arguments: case ids.
# CAP=folder for the requests, SRC=commit (default 7b7a209), CAPTURE_MODEL=model id (default claude-haiku-5-5).
W=$(cd "$(dirname "$0")" && pwd); cd "$W/src/${SRC:-7b7a209}" || exit 9
exec "$W/with_fake.sh" oracle "$W/logs/capture.jsonl" --bodies "${CAP:-$W/cap}" --max-seconds 200 -- env \
  CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_TELEMETRY=1 DISABLE_ERROR_REPORTING=1 DISABLE_AUTOUPDATER=1 TELEMETRY_ENABLED=false \
  CAPTURE_MODEL="${CAPTURE_MODEL:-claude-haiku-5-5}" \
  node_modules/.bin/tsx "$W/capture_harness.ts" "$@"
