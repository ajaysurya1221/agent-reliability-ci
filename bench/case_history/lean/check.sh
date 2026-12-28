#!/usr/bin/env bash
# Builds the proof from source, checks which axioms it uses, and compares its rule with the rule of
# this checkout. The first run downloads about 400 MB. It took 12 minutes on GitHub and half an hour on
# a slower computer, both with 4 cores. Everything stays in .lake, .tools and .work of this folder,
# about 3 GB. It needs Linux on x86-64, Python 3.11 or newer, git, curl and zstd. ARCI needs pydantic and
# PyYAML. They come from .venv of this repository, or else pip installs the newest ones that fit, and
# that needs the venv module of Python.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
here=$PWD
repo=$(cd ../../.. && pwd)

# No settings of another Lean, Python or Git may change what runs here.
unset LEAN_PATH LEAN_SRC_PATH LEAN_SYSROOT ELAN_TOOLCHAIN PYTHONHOME GIT_DIR GIT_WORK_TREE
export PATH="$here/.tools/bin:$PATH" PYTHONPATH="$repo/src:$repo" TMPDIR="$here/.work/tmp"
export GIT_CEILING_DIRECTORIES="$here" # a broken package folder must not lead Git to this repository
export LAKE_NO_CACHE=true MATHLIB_NO_CACHE_ON_UPDATE=1 # build the packages, fetch no built ones
export LEAN_NUM_THREADS="${LEAN_NUM_THREADS:-3}"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
mkdir -p "$TMPDIR"

if [[ -x $repo/.venv/bin/python ]]; then
  py=$repo/.venv/bin/python
else
  python3 -m venv .work/venv
  py=$here/.work/venv/bin/python
  "$py" - "$repo/pyproject.toml" > .work/requirements.txt << 'PY'
import sys, tomllib

with open(sys.argv[1], "rb") as file:
    print(*tomllib.load(file)["project"]["dependencies"], sep="\n")
PY
  "$py" -m pip install --quiet --only-binary=:all: -r .work/requirements.txt
fi

"$py" -m bench.case_history.lean.bootstrap
lake build Arci arci_rule
lake env lean --run Recheck.lean
lake env lean -DwarningAsError=true Audit.lean | tee .work/axioms.log
"$py" -m bench.case_history.lean.audit .work/axioms.log
"$py" -m bench.case_history.lean.compare --save .work/observed.json
diff -u reference.json .work/observed.json
echo "The proof builds, uses no other axiom, and its rule equals the rule of this checkout."
