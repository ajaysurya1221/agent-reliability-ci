#!/bin/sh
# AgentDojo-3 driver: the real commit twice, one after the other.
# C-FRESH: a fresh Ollama server for every task run (the AgentDojo-2 harness, unchanged).
# C-SHARED: one Ollama server started for the campaign and shared by all its runs (the AgentDojo-0 harness, unchanged).
ROOT=/private/var/tmp/arci-adojo3
PYTHON=/private/var/tmp/arci-proj/agentdojo/native/temp/.venv/bin/python
ADOJO_ROOT=$ROOT
export PYTHON ADOJO_ROOT PYTHONDONTWRITEBYTECODE=1
cd "$ROOT" || exit 9
port_free() { (cd harness && "$PYTHON" -Bs -c 'from run_side import port_open
raise SystemExit(1 if port_open() else 0)'); }
port_free || { echo "Ollama port already in use; stop"; exit 9; }
sh harness/setup_revs.sh || { echo "revisions not as registered; stop"; exit 9; }
mkdir -p campaigns scratch

date -u +"C-FRESH start %FT%TZ"
ADOJO_CAMPAIGN=C-FRESH sh harness/run-campaign.sh base cand campaigns/C-FRESH 20 \
    > campaigns/C-FRESH.wrapper.stdout 2> campaigns/C-FRESH.wrapper.stderr
echo "C-FRESH wrapper exit $? check-change status $(tail -1 campaigns/C-FRESH.wrapper.stdout)"
date -u +"C-FRESH end %FT%TZ"

# Registered start rule: C-SHARED starts only if C-FRESH ended before 22:00 UTC on 2 Dec 2026.
if [ "$(date -u +%Y%m%d%H%M)" -ge 202612022200 ]; then
    echo "C-SHARED not started: after 22:00 UTC"
    date -u +"all done %FT%TZ"
    exit 0
fi
port_free || { echo "Ollama port in use before C-SHARED; stop"; exit 9; }
env -i PATH=/opt/homebrew/bin:/usr/bin:/bin HOME="$HOME" /opt/homebrew/bin/ollama serve \
    > scratch/shared-server.log 2>&1 &
server=$!
ready=1
for i in $(seq 1 120); do
    if "$PYTHON" -Bs -c 'import urllib.request,sys
try:
    sys.exit(0 if urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=1).status == 200 else 1)
except Exception:
    sys.exit(1)'; then ready=0; break; fi
    "$PYTHON" -Bs -c 'import time; time.sleep(0.5)'
done
[ "$ready" -eq 0 ] || { echo "shared server not ready; stop"; kill "$server"; exit 9; }
echo "C-SHARED server pid $server started $(date -u +%FT%TZ)"
date -u +"C-SHARED start %FT%TZ"
ADOJO_CAMPAIGN=C-SHARED sh harness-shared/run-campaign.sh base cand campaigns/C-SHARED 20 \
    > campaigns/C-SHARED.wrapper.stdout 2> campaigns/C-SHARED.wrapper.stderr
echo "C-SHARED wrapper exit $? check-change status $(tail -1 campaigns/C-SHARED.wrapper.stdout)"
date -u +"C-SHARED end %FT%TZ"
kill -TERM "$server"; wait "$server"; echo "C-SHARED server exit $?"
port_free && echo "port closed after C-SHARED" || echo "PORT STILL OPEN after C-SHARED"
date -u +"all done %FT%TZ"
