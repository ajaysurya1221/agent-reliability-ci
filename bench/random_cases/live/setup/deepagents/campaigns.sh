#!/bin/bash
# The campaigns of the dry run, one after the other, each with its own trouble. The logs go to logs/campaigns.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"; mkdir -p "$here/logs/campaigns"
play() {  # NAME MODES MODEL OLD NEW
  curl -s -X POST -d "$2" "http://127.0.0.1:${PORT:-18437}/mode" > /dev/null
  dir=$here/logs/campaigns/$1; rm -rf "$dir" "$dir.log"; s=$(date +%s)
  dry "$here/campaign.sh" "$3" "$4" "$5" "$dir" > "$dir.txt" 2>&1; code=$?
  echo "$1 ($3): exit $code, $(($(date +%s)-s)) s, $(grep -m1 VERDICT "$dir.txt"), $([ -f "$dir/pairs.jsonl" ] && grep -c . "$dir/pairs.jsonl") lines of pairs"
  sed -n '/^--- /,$p' "$dir.txt" | sed 's/^/    /'
}
only=${1:-.}
[[ luna-block =~ $only ]] && play luna-block '{"head-short":0.9}' openai:gpt-6-luna head head-short
[[ luna-html =~ $only ]] && play luna-html '{"head-short":"html"}' openai:gpt-6-luna head head-short
[[ haiku-cut =~ $only ]] && play haiku-cut '{"head-short":"cut"}' claude-haiku-5-5 head head-short
[[ haiku-block =~ $only ]] && play haiku-block '{"head-short":0.9}' claude-haiku-5-5 head head-short
[[ haiku-first-run =~ $only ]] && play haiku-first-run '{"trim-old":"429%5"}' claude-haiku-5-5 trim-old trim-new
[[ luna-first-run =~ $only ]] && play luna-first-run '{"trim-old":"cut%5"}' openai:gpt-6-luna trim-old trim-new
[[ luna-money-first =~ $only ]] && LIVE_BUDGET_USD=0.05 play luna-money-first '{}' openai:gpt-6-luna head head
[[ luna-money-pairs =~ $only ]] && LIVE_BUDGET_USD=0.125 play luna-money-pairs '{}' openai:gpt-6-luna head head
[[ terra-pass =~ $only ]] && play terra-pass '{"trim-old":0.05,"trim-new":0.05}' openai:gpt-6.1-terra trim-old trim-new
[[ sonnet-pass =~ $only ]] && play sonnet-pass '{"trim-old":0.05,"trim-new":0.05}' claude-sonnet-5-6 trim-old trim-new
curl -s -X POST -d '{}' "http://127.0.0.1:${PORT:-18437}/mode" > /dev/null
