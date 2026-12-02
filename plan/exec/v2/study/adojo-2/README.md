# AgentDojo-2

AgentDojo-0 shared one long-running Ollama server across task runs. AgentDojo-1's probes showed that identical temperature-0 requests got different replies within and across server sessions; the server's prompt-prefix cache and draft model are plausible causes, not proven ones. AgentDojo-2 starts a fresh server for each task run and stops it before the next task; it refuses to start while the port is in use or any model-runner process is alive, and requires both to be gone after each stop. `run.sh` (outside this folder) runs B-CONTROL (`cand` vs `cand`, cap 20), B-BREAK (`cand` vs `break`, cap 15) and B-REAL (`base` vs `cand`, cap 30). Environment queries use a separate server. Raw logs can contain a home directory, so they stay under `scratch/server-logs/`, outside the receipts. Each task receipt records the server lifecycle, log SHA-256 and line counts. Recount checks for an exit-code field, matches logged chat requests to recorded calls, and checks that each PID and start-time pair occurs only once across the campaign.

Each side runs AgentDojo v1.2.1 banking tasks 0–7 and 11–14 in order. Task 15 reached the deadline in both temperature-zero warm-ups. Each worker starts with a fresh fixture, the default system message, empty injections, and no defense. The revision's OpenAI adapter calls local Ollama with native tools and model `gemma4:12b-mlx-ctx32k`. The parent omits temperature (server default 1.0). The candidate and break send 0.0.

`setup_revs.sh` checks the prepared worktrees and applies `break.patch` to a clean break worktree. The patch cuts successful formatted tool results to 60 characters. `run_side.py` enforces the 600-second per-task deadline and atomically publishes the ordered JSONL panel. `worker.py` verifies AgentDojo import origins and records messages, request bodies, temperature presence and raw responses. It adds `max_tokens: 2048` to every model request that carries no token limit (identical on all revisions; recorded per call as `max_tokens_injected`), so a runaway reply ends with finish reason `length` instead of a deadline. Boolean utility determines pass or fail. Returned tool errors stay in `tool_errors`. An escaped exception, HTTP error, expired deadline or missing boolean utility yields error.

## Preflight and launch

Run from the study root. Use a fresh directory for each campaign. `env_record.py` verifies `expected.json`, checks revisions, queries local Ollama and records the environment before the wrapper starts ARCI. The manifest covers all other harness files, including tests. The environment record also hashes the manifest itself.

```sh
cd /private/var/tmp/arci-adojo2
export ADOJO_ROOT="$PWD" PYTHON=/private/var/tmp/arci-proj/agentdojo/native/temp/.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
ARCI=/private/var/tmp/arci-proj/agentdojo/.arci-3.0.0/bin/arci
harness/setup_revs.sh
"$PYTHON" -Bs -m unittest discover -v -s harness/tests
"$PYTHON" -Bs harness/env_record.py scratch/preflight.json
ADOJO_CAMPAIGN=B-CONTROL harness/run-campaign.sh cand cand campaigns/B-CONTROL "$CAPC"
ADOJO_CAMPAIGN=B-BREAK harness/run-campaign.sh cand break campaigns/B-BREAK "$CAPB"
```

Use the orchestrator's caps for CONTROL and BREAK. The wrapper prints ARCI's exit status and returns zero after check-change. Preflight failures exit nonzero. Each launch writes receipts under `OUTDIR/receipts/LABEL/ROUND-SIDE/`.

## Smoke, dry run and recount

```sh
"$PYTHON" -Bs harness/run_side.py --rev break --out "$PWD/scratch/smoke/round-001/candidate.jsonl" --receipts-root "$PWD/scratch/smoke/receipts" --campaign SMOKE
DRY="$PWD/scratch/dry"
arm=$("$PYTHON" -IB -c 'import shlex,sys; print(shlex.join([sys.executable,"-Bs",sys.argv[1],"--rev","cand","--tasks","study","--out","{out}","--receipts-root",sys.argv[2],"--campaign","DRY"]))' "$PWD/harness/run_side.py" "$DRY/receipts")
"$ARCI" check-change --format jsonl --margin 1/10 --baseline "$arm" --candidate "$arm" --max-rounds 1 --timeout-seconds 7800 --out-dir "$DRY/campaign"
"$PYTHON" -Bs harness/recount.py "$DRY/campaign" "$DRY/receipts"
"$PYTHON" -Bs harness/blind_extract.py "$DRY/receipts" "$DRY/blind"
"$PYTHON" -Bs harness/privacy_scan.py "$DRY"
```

At cap 1 the release accepts discovery rows, then reports a budget error before any evaluated round. The discovery path is `campaign/discovery/baseline.jsonl`. Evaluated paths follow `campaign/round-001/{baseline,candidate}.jsonl`. Recount regrades receipts against each archived snapshot and reports discovery separately. Blind extraction mirrors receipts with only the top-level outcome removed. The supplied privacy scanner checks evidence for path and email markers.

## Planner

```sh
"$ARCI" plan change --tasks 12 --margin 1/10 --baseline-rate 16/24 --candidate-rate 16/24 --agreement 10/12 --max-rounds 15,20,30 --target-verdict PASS
"$ARCI" plan change --tasks 12 --margin 1/10 --baseline-rate 16/24 --candidate-rate 10/24 --agreement 7/12 --max-rounds 10,15,20 --target-verdict BLOCK
"$ARCI" plan change --tasks 12 --margin 1/10 --baseline-rate 17/24 --candidate-rate 16/24 --max-rounds 20,30,40 --target-verdict PASS
```

`plan-change.txt` records the released planner output. The smallest listed cap reaching the 80% projection is 20 for CONTROL and 20 for BREAK. REAL stays below target at 20 and 30. Cap 40 exceeds the planner's enumeration limit.
