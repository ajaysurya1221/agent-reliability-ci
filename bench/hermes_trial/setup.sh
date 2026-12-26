#!/bin/sh
# setup.sh WORK: fetch both versions of hermes-agent into WORK/old and WORK/new, and install the
# packages that hermes-agent pins into WORK/venv. Needs git and uv. No package runs a build script.
set -eu
unset CDPATH
work=$1
old=2b7a6ceca58d82f998fc9d2e5bcbaa7c7f5d60af
new=c432013cca2e010f1ce6c231f97e6766d9917df8 # four commits after $old

case $PWD/$work in *\'*)
  echo "setup.sh: a path with an apostrophe does not work later: $PWD/$work" >&2
  exit 2
  ;;
esac
mkdir "$work" # if it is left from a setup that broke off, delete it first
work=$(cd "$work" && pwd)
git init --quiet "$work/repository"
git -C "$work/repository" fetch --quiet --depth 1 https://github.com/NousResearch/hermes-agent.git "$old" "$new"
git -C "$work/repository" worktree add --quiet --detach "$work/old" "$old"
git -C "$work/repository" worktree add --quiet --detach "$work/new" "$new"
git -C "$work/repository" diff --quiet "$old" "$new" -- uv.lock pyproject.toml evals/core_tool_deferral
UV_PROJECT_ENVIRONMENT="$work/venv" uv sync --quiet --project "$work/new" \
  --python 3.14 --frozen --no-dev --no-install-project --no-build
