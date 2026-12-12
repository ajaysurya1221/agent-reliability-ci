#!/usr/bin/env bash
# Same-1 reproduction (SPEC.md, Reproduction). Run from anywhere inside the repository checkout.
#
#   run.sh fetch DIR
#       Needs network access. Writes the Gate-0 and Gate-1 data folders under DIR with the
#       pinned fetch scripts and compares the manifests they write with the pinned ones.
#   run.sh [--gate0-data DIR] [--gate1-data DIR]
#       The first count into out/a and out/pairs.jsonl.gz, then, if b/recount.py exists, the
#       second count into out/b and the byte comparison of the two, then the tests. Leaving out
#       a data folder selects that set's offline mode; the published result uses both.
#
# PYTHON and PYTEST name the interpreter and test runner (default: the checkout's .venv).
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
python=${PYTHON:-$repo/.venv/bin/python}
pytest=${PYTEST:-$repo/.venv/bin/pytest}

if [ "${1:-}" = "fetch" ]; then
  work=${2:?usage: run.sh fetch DIR}
  for pin in \
    gate-0:2d55b8e3524bebfc4562afd003dbeda1f7aa903f \
    gate-1:c9d0135b7c3e7939c4c1f874ff2f52f9249c5313; do
    study=${pin%%:*}
    commit=${pin##*:}
    mkdir -p "$work/$study"
    git -C "$repo" show "$commit:plan/exec/v2/study/$study/fetch.py" > "$work/$study/fetch.py"
    "$python" -I "$work/$study/fetch.py" download "$work/$study/data"
    git -C "$repo" show "$commit:plan/exec/v2/study/$study/MANIFEST.sha256" \
      | cmp - "$work/$study/MANIFEST.sha256"
  done
  echo "now: run.sh --gate0-data $work/gate-0/data --gate1-data $work/gate-1/data"
  exit 0
fi

common=(--repo "$repo" --inputs "$here/inputs.json" "$@")
"$python" -I "$here/same1.py" "${common[@]}" --out "$here/out/a" --pairs "$here/out/pairs.jsonl.gz"
if [ -f "$here/b/recount.py" ]; then
  "$python" -I "$here/b/recount.py" "${common[@]}" --out "$here/out/b" \
    --pairs "$here/out/b/pairs.jsonl.gz"
  for f in setups.jsonl gaps.jsonl checks.jsonl; do cmp "$here/out/a/$f" "$here/out/b/$f"; done
  cmp <(gzip -dc "$here/out/pairs.jsonl.gz") <(gzip -dc "$here/out/b/pairs.jsonl.gz")
  echo "same1: the two counts are byte-equal"
else
  echo "same1: b/recount.py is not there yet; the second count was not run"
fi
"$pytest" "$here/tests" -q -p no:cacheprovider
