#!/bin/sh
# Run from this folder. B is the AgentDojo-2 campaigns folder (the study root's until evidence is committed).
set -eu
PY=${PYTHON:-python3}
S=..
B=${B:-$S/adojo-2/evidence/campaigns}
set -- \
 live-1/G-CONTROL=$S/live-1/evidence/campaigns/G-CONTROL/campaign \
 live-1/G-SUBTLE=$S/live-1/evidence/campaigns/G-SUBTLE/campaign \
 live-1/G-MIXED=$S/live-1/evidence/campaigns/G-MIXED/campaign \
 live-1-claude/claude=$S/live-1/evidence/claude/campaign \
 live-3/G-CONTROL=$S/live-3/evidence/campaigns/G-CONTROL/campaign \
 live-3/G-SUBTLE=$S/live-3/evidence/campaigns/G-SUBTLE/campaign \
 live-3/G-MIXED=$S/live-3/evidence/campaigns/G-MIXED/campaign \
 adojo-0/A-CONTROL=$S/adojo-0/evidence/campaigns/A-CONTROL/campaign \
 adojo-0/A-BREAK=$S/adojo-0/evidence/campaigns/A-BREAK/campaign \
 adojo-0/A-REAL=$S/adojo-0/evidence/campaigns/A-REAL/campaign \
 adojo-1/T2-REAL=$S/adojo-1/evidence/T2-REAL/campaign \
 adojo-2/B-CONTROL=$B/B-CONTROL/campaign \
 adojo-2/B-BREAK=$B/B-BREAK/campaign
if [ "${WITH_REAL:-0}" = 1 ]; then set -- "$@" adojo-2/B-REAL=$B/B-REAL/campaign; fi
PYTHONDONTWRITEBYTECODE=1 "$PY" -B sidebyside.py --out output "$@"
