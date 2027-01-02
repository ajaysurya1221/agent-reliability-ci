#!/bin/bash
# once.sh PROJECT VERSION MODEL DIR : all tasks of one version once, result DIR.xml, log DIR-usage (real calls)
L=/live; p=$1 v=$2 m=$3 d=$4; c=anthropic; case $m in *gpt*) c=openai;; esac; key="python3 -I $L/paid.py $c"
[ -n "$REHEARSAL" ] && key=env
case $p in
 apify) cd $L/apify; APIFY_EVAL_USAGE=$d-usage.jsonl APIFY_EVAL_MAX_USD=${CAP:-3} exec $key node run.mjs --version $v --model $m --out $d.xml --parallel ${PAR:-4};;
 mapbox) cd $L/mapbox; [ -n "$REHEARSAL" ] || export ANTHROPIC_BASE_URL=https://api.anthropic.com OPENAI_BASE_URL=https://api.openai.com/v1 LIVE_ALLOW_PAID=yes; export LIVE_MAX_USD=${CAP:-3} LIVE_USAGE_LOG=$d-usage.jsonl LIVE_CONCURRENCY=${PAR:-8}
   exec $key node adapter/eval-adapter.mjs --model $m --version $v --out $d.xml;;
 deepagents) cd $L/deepagents; export LIVE_APPROVED=yes LIVE_BUDGET_USD=${CAP:-3} LIVE_LOG_DIR=$d-log
   exec $key ./run.sh $m $v $d.xml;;
esac
