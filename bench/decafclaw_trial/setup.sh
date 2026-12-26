#!/bin/sh
# setup.sh WORK: fetch both versions of decafclaw into WORK/old and WORK/new, and install the
# packages that decafclaw pins into WORK/venv. Needs git and uv. No package runs a build script, so
# this works only where all of them come ready to use: Linux with glibc, or macOS 14 on Apple silicon.
set -eu
work=$1
old=d7c317810434a81078763059a6070734b791be03
new=57728d8c9b164f4382a254a2b611f950eeaa5342 # its only parent is $old

case $PWD/$work in *\'*)
  echo "setup.sh: a path with an apostrophe does not work later: $PWD/$work" >&2
  exit 2
  ;;
esac
mkdir "$work" # if it is left from a setup that broke off, delete it first
work=$(cd "$work" && pwd)
git clone --quiet --no-checkout https://github.com/lmorchard/decafclaw.git "$work/repository"
git -C "$work/repository" worktree add --quiet --detach "$work/old" "$old"
git -C "$work/repository" worktree add --quiet --detach "$work/new" "$new"
git -C "$work/repository" diff --quiet "$old" "$new" -- uv.lock pyproject.toml evals/tool_choice/core_overlaps.yaml
UV_PROJECT_ENVIRONMENT="$work/venv" uv sync --quiet --project "$work/new" \
  --python 3.13 --frozen --no-dev --no-install-project --no-build
