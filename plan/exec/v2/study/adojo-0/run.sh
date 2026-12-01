#!/bin/sh
# AgentDojo-0 driver: three registered campaigns, one after another, one Ollama request at a time.
ROOT=/private/var/tmp/arci-adojo0
PYTHON=/private/var/tmp/arci-proj/agentdojo/native/temp/.venv/bin/python
ADOJO_ROOT=$ROOT
export PYTHON ADOJO_ROOT PYTHONDONTWRITEBYTECODE=1
cd "$ROOT" || exit 9
sh harness/setup_revs.sh || { echo "revisions not as registered; stop"; exit 9; }
mkdir -p campaigns
for spec in "A-CONTROL cand cand 20" "A-BREAK cand break 15" "A-REAL base cand 30"; do
    set -- $spec
    date -u +"$1 start %FT%TZ"
    ADOJO_CAMPAIGN=$1 sh harness/run-campaign.sh "$2" "$3" "campaigns/$1" "$4" \
        > "campaigns/$1.wrapper.stdout" 2> "campaigns/$1.wrapper.stderr"
    echo "$1 wrapper exit $? check-change status $(tail -1 "campaigns/$1.wrapper.stdout")"
    date -u +"$1 end %FT%TZ"
done
date -u +"all done %FT%TZ"
