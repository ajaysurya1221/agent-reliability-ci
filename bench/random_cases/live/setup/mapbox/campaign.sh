#!/usr/bin/env bash
# Starts ARCI's Random Case Draw for two versions.
#   ./campaign.sh MODEL OLD NEW DIR [more options of arci check-change]
# MODEL is a name in adapter/prices.json. Both versions get it. OLD and NEW are names in
# adapter/versions.json, DIR is a new folder. ANTHROPIC_BASE_URL or OPENAI_BASE_URL says where the model
# calls go. For a real run read README.md first.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
python=${ARCI_PYTHON:-/live/../build-ch/v3.14/bin/python}
export PYTHONPATH=${ARCI_SRC:-/live/../random-cases/src}
[ $# -ge 4 ] || { echo "usage: ./campaign.sh MODEL OLD NEW DIR [more options]" >&2; exit 2; }
model=$1 old=$2 new=$3 dir=$4
shift 4
command="node $here/adapter/eval-adapter.mjs --model $model --version"
exec "$python" -m arci check-change --rule random-cases --format junit \
  --baseline "$command $old --out {out}" --candidate "$command $new --out {out}" \
  --timeout-seconds 1800 --out-dir "$dir" "$@"
