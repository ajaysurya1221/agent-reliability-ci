#!/bin/sh
set -eu
export GIT_OPTIONAL_LOCKS=0 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
cd "$(dirname "$0")/.."
patch=$PWD/harness/break.patch
for rev in base cand break; do
    want=462c88ddf596cb745882702f9999c8aeb5fe467f
    [ "$rev" != base ] || want=5cea5891fa8e6b13c4299a94691e1ec64d445fcd
    repo() { git -C "rev/$rev" "$@"; }
    head=$(repo rev-parse HEAD)
    [ "$head" = "$want" ] || { echo "Unexpected $rev HEAD: $head" >&2; exit 1; }
    status=$(repo status --porcelain --untracked-files=all)
    if [ "$rev" = break ]; then
        [ -n "$status" ] || repo apply "$patch"
        [ "$(repo status --porcelain --untracked-files=all)" = " M src/agentdojo/agent_pipeline/tool_execution.py" ]
        repo diff --no-ext-diff --no-textconv --full-index --src-prefix=a/ --dst-prefix=b/ HEAD | cmp - "$patch"
    else
        [ -z "$status" ] || { echo "Dirty $rev" >&2; exit 1; }
    fi
    printf '%s %s\n' "$rev" "$head"
done
shasum -a 256 harness/break.patch
