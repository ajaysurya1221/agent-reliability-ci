#!/bin/sh
# sample.sh WORK COMMIT ROUNDS OUT [VERSION]: ask both versions of one change ROUNDS times, whatever
# comes out. VERSION, old or new, asks only that one. This decides nothing. The answers show how
# large the loss is, to check the verdict of compare.sh.
#
# A launch in which a call got no answer is made again, up to three times in a row. Its output stays
# in a file with "broken" in its name. If the whole script breaks off, start it again: it goes on
# with the first missing launch.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
commit=$2
rounds=$3
out=$4
only=${5:-}
mkdir -p "$out/old-source" "$out/new-source"
git -C "$work/changes/$commit" archive HEAD~1 | tar -x -C "$out/old-source"
git -C "$work/changes/$commit" archive HEAD | tar -x -C "$out/new-source"
set --
for case in $(awk -F, -v commit="$commit" 'index($1, commit) == 1 { print $3 }' "$here/changes.csv"); do
  set -- "$@" --skip "$case"
done

keep() { # the output of a launch that broke off
  broken=$name.broken-$(date +%s)
  mv "$name.stdout" "$broken.stdout"
  mv "$name.stderr" "$broken.stderr"
  rm -f "$name.part"
}

launch() {
  "$here/clean.sh" "$work/venv/$commit/bin/python" "$here/launch.py" "$@" --complete
}

round=1
while [ "$round" -le "$rounds" ]; do
  # The version that goes first changes from round to round.
  if [ $((round % 2)) = 1 ]; then order="old new"; else order="new old"; fi
  for version in ${only:-$order}; do
    name=$out/$(printf %03d "$round")-$version
    tries=0
    if [ -e "$name.stdout" ] && [ ! -e "$name.csv" ]; then keep; fi # from an earlier start
    while [ ! -e "$name.csv" ]; do
      if launch "$@" --source "$out/$version-source" --cases "$out/new-source/evals/tool_choice" \
        --tools "$out/$version-tools.json" --calls-at-once "${CALLS_AT_ONCE:-8}" --out "$name.part" > "$name.stdout" 2> "$name.stderr"; then
        mv "$name.part" "$name.csv"
      else
        keep
        tries=$((tries + 1))
        if [ "$tries" = 3 ]; then
          echo "sample.sh: three launches in a row broke off, see $broken.stderr" >&2
          exit 1
        fi
        sleep 1
      fi
    done
  done
  round=$((round + 1))
done
