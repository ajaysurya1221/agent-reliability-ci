#!/bin/sh
# setup.sh WORK: fetch decafclaw into WORK/repository, put each change of changes.csv into
# WORK/changes/COMMIT, and install the packages that it pins into WORK/venv. Needs git and uv.
# No package runs a build script, so this works only where all of them come ready to use: Linux with
# glibc, or macOS 14 on Apple silicon.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$1
case $PWD/$work in *\'*)
  echo "setup.sh: a path with an apostrophe does not work later: $PWD/$work" >&2
  exit 2
  ;;
esac
mkdir "$work" # if it is left from a setup that broke off, delete it first
work=$(cd "$work" && pwd)
mkdir "$work/changes" "$work/venv"
git clone --quiet --no-checkout https://github.com/lmorchard/decafclaw.git "$work/repository"
sed 1d "$here/changes.csv" | while IFS=, read -r commit _; do
  change=$work/changes/$(printf %.8s "$commit")
  git -C "$work/repository" worktree add --quiet --detach "$change" "$commit"
  # Old and new pin the same packages, so one environment serves both.
  git -C "$change" diff --quiet HEAD~1 HEAD -- uv.lock pyproject.toml
  packages=$work/venv/$(cat "$change/uv.lock" "$change/pyproject.toml" | git hash-object --stdin)
  [ -d "$packages" ] || UV_PROJECT_ENVIRONMENT="$packages" uv sync --quiet --project "$change" \
    --python 3.13 --frozen --no-dev --no-install-project --no-build
  ln -s "$packages" "$work/venv/$(basename "$change")"
done
