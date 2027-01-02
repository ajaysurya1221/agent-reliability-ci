#!/bin/bash
# Builds versions/, evals/ and venv/ again from the clone. Needs PyPI (wheels only, no build scripts run).
#   setup.sh CLONE        CLONE = a clone of langchain-ai/deepagents that has the commits below
set -eu
here=$(cd "$(dirname "$0")" && pwd); clone=$1; uv=${UV:-/root/.local/bin/uv}
head=86e79284bd2fe9dfa37463da2394714257206dd7
copy() {  # the SDK and the quickjs middleware that some evals import, as they were at one commit
  mkdir -p "$here/versions/$1"
  git -C "$clone" archive "$2" libs/deepagents/deepagents libs/partners/quickjs/langchain_quickjs |
    tar -x -C "$here/versions/$1" --strip-components=1
}
copy trim-old 1709dbf9b27766aacce1a5a9c17396b3654f026c      # parent of the next one
copy trim-new 761f5f0882dee186f2700f3c903829a5542626fe      # #5009
copy sentence-old 21e3f581fa0e09cf2dca0b6ca037bca7548293d7  # parent of the next one
copy sentence-new 910eca49114e66620c976e28f2a3973afd0528af  # #8082
copy head $head
copy head-short $head && patch -d "$here" -p0 < "$here/patches/head-short.patch"
mkdir -p "$here/evals"
git -C "$clone" archive $head libs/evals/tests/__init__.py libs/evals/tests/evals libs/evals/pyproject.toml libs/evals/uv.lock |
  tar -x -C "$here/evals" --strip-components=2
# env-build/locked.txt: uv export --frozen --group test --no-emit-local --no-hashes --no-annotate --no-header
"$uv" venv --python 3.14 "$here/venv"
"$uv" pip install --python "$here/venv/bin/python" --only-binary :all: -r "$here/requirements.in" \
  -c "$here/env-build/locked.txt" --override "$here/overrides.txt"
