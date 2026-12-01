# Live-3 runbook (Live-1 harness, margin 1/20)

Stage this folder as `$LIVE1_ROOT/harness` with an absolute, neutral root and an absolute `PYTHON` pointing to the registered Python 3.14.7 interpreter. Keep evidence under the root and use fresh output directories. Export `PYTHONDONTWRITEBYTECODE=1`. Only the orchestrator runs live commands.

## Admission

```sh
"$PYTHON" "$LIVE1_ROOT/harness/run_study.py" warmup "$LIVE1_ROOT"
```

The driver runs eight tasks on the base arm for G (gemma4:12b-mlx-ctx32k), then Q9 (qwen3.5:9b-nvfp4-ctx32k). Q4 (qwen3.5:4b-mlx-ctx32k) runs only if Q9 finishes without admission. An environment preflight failure stops the driver. Before each launch, `env_record.py` checks the interpreter, server version, all three model digests and registered harness files. All Ollama I/O goes through this module.

Warm-ups run with the check-change round and side unset. Six passes among eight unique tasks admits a model. Fewer passes in a valid run gives `capability_miss`. Errors or an incomplete launch give `invalid`. The driver writes each attempted slot’s counts, admission, elapsed seconds and seconds per completed task to `warmup.json`. The receipts and ordered task rows are under `warmup/SLOT/`.

## Campaigns

Register the schedule as `$LIVE1_ROOT/harness/caps.json`, a JSON list in execution order. Each entry has this shape.

```json
{"label":"G-control","model":"gemma4:12b-mlx-ctx32k","kind":"CONTROL","cap":5}
```

Use one registered model tag, an integer cap from 5 through 60 and a unique label of 1–40 ASCII letters, digits, underscores or hyphens. The label names the evidence directory and sets `LIVE1_CAMPAIGN`. Preflight includes the schedule in its environment record when present and checks its digest when listed in `expected.json`.

| Kind | Candidate arm | System message | Recent whole exchanges |
| --- | --- | --- | --- |
| CONTROL | base | Standard lookup instruction | 2 |
| SUBTLE | subtle | Standard lookup instruction | 1 |
| MIXED | mixed | Adds an answer example and a hint about order position | 2 |

Every baseline uses base. All arms send evicted calls and results in a working note as the second system message. Each task allows 180 seconds, ten model requests and twelve tool calls. Requests use temperature 0.7, thinking off and no seed.

```sh
"$PYTHON" "$LIVE1_ROOT/harness/run_study.py" campaigns "$LIVE1_ROOT"
```

The driver validates the full schedule before launching. One 36,000-second clock covers all campaigns. On expiry it interrupts the running process group with SIGINT, waits up to 300 seconds and sends SIGTERM if needed. Later campaigns stay unstarted. UTC events go to `study-log.jsonl`.

The driver calls `run-campaign.sh MODEL KIND OUTDIR MAXROUNDS`. The wrapper records the environment before discovery and invokes offline ARCI 3.0.0 with margin 1/20, the default alpha and a 7,200-second command timeout. Its last stdout line gives the check-change exit status (0 PASS, 1 BLOCK, 2 INCONCLUSIVE, 3 ERROR). A wrapper preflight failure exits nonzero.

## Evidence

```sh
"$PYTHON" "$LIVE1_ROOT/harness/recount.py" "$OUTDIR/campaign" "$OUTDIR/receipts"
"$PYTHON" "$LIVE1_ROOT/harness/blind_extract.py" "$OUTDIR/receipts" "$BLIND_OUT"
"$PYTHON" "$LIVE1_ROOT/harness/privacy_scan.py" "$OUTDIR"
```

Each launch reserves an exclusive manifest and one receipt per task ID (`live1-<seed>`). A complete manifest binds the ordered JSONL and receipt names. Preserve interrupted launches and partial evidence. Recount independently grades the stored responses and checks each outgoing request against the complete bytes rebuilt from the seeded world and prior assistant messages. A delivery error, including discovery, voids the campaign reading. Transport faults and deadlines can leave delivery unknown.

Recount reports pass counts by evaluated round and side. For MIXED it also totals passes by side across evaluated rounds, split by whether the newest order appears last in the seeded customer listing. Discovery and undecided rounds are audited separately. Blind extraction omits grades and terminal summaries. Scan the final evidence directory including archives, logs and decoded request and response bodies before publication.
