#!/usr/bin/env bash
# Rebuild the Gate-2 collection environment on a fresh machine. Versions are the registered ones.
set -euo pipefail
WORK="${GATE2_WORK:-/home/user/gate2}"
mkdir -p "$WORK/logs" "$WORK/raw"
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ ! -x "$WORK/env/bin/inspect" ]; then
  uv venv --python 3.13 "$WORK/env"
  uv pip install --python "$WORK/env/bin/python" -r "$HERE/environment.txt"
fi
# Loading the tool suite once downloads the pinned BFCL data.
(cd "$WORK" && "$WORK/env/bin/python" -c "import sys; sys.path.insert(0, '$HERE'); import tasks; print(len(tasks.agent_suite().dataset), len(tasks.tool_suite().dataset))")
