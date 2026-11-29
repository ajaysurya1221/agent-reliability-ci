# Note-0 runbook

Stage this folder and a Python 3.11+ POSIX interpreter under neutral physical paths. Set absolute `NOTE0_ROOT` and `PYTHON`. Place the harness and all evidence below the root. Use a fresh output directory and a unique `NOTE0_CAMPAIGN` label per model and campaign (1–40 ASCII letters, digits, underscores or hyphens). Export `PYTHONDONTWRITEBYTECODE=1`. Only the orchestrator runs live commands. All Ollama I/O lives in `env_record.py`. Its metadata command requests only the server version and installed model tags.

## Admission

Before each model’s warm-up, record the environment. Compare its model digests and server version with the registration. Run keep once with the check-change round and side unset.

```sh
export NOTE0_CAMPAIGN PYTHONDONTWRITEBYTECODE=1
unset ARCI_CHANGE_ROUND ARCI_CHANGE_ARM
"$PYTHON" env_record.py "$WARMUP/environment.json"
"$PYTHON" note0_agent.py --model "$MODEL" --arm keep --tasks warmup \
  --out "$WARMUP/keep.jsonl" --receipts "$WARMUP/receipts"
```

Require all eight unique warm-up receipts, the complete launch manifest, matching JSONL and zero infrastructure or delivery errors. The warm-up manifest records invalid, capability_miss or admitted. An interrupted warm-up is invalid. Admit a valid model with at least five passes of eight. No retries or substitutions. Stop if neither model qualifies.

## Campaigns

Choose the largest integer cap from 5 through 25 fitting the registered 46,800-second projection. If none fits, stop. Freeze timings, arithmetic and cap before discovery. Run admitted M1 in CONTROL, NOTE order and admitted M2 in NOTE, CONTROL order. For each campaign, set its label, model tag, output directory, type and frozen cap.

```sh
./run-campaign.sh "$MODEL" "$TYPE" "$OUTDIR" "$MAXROUNDS"
"$PYTHON" recount.py "$OUTDIR/campaign" "$OUTDIR/receipts"
"$PYTHON" privacy_scan.py "$OUTDIR"
```

The wrapper records the environment before discovery. Compare it against registration and log drift, restarts, competing work and UTC start/end times. Its last line is the check-change exit status. Preserve 0/PASS, 1/BLOCK, 2/INCONCLUSIVE and 3/ERROR, then continue the registered schedule. Preserve any interruption and partial evidence. The wrapper's own nonzero status means preflight failed.

## Evidence

A launch reserves its manifest before the first request. It starts incomplete and becomes complete after all exclusive task receipts and the ordered JSONL are written. A killed process can leave a partial receipt. Keep originals. Recount compares each snapshot with the launch manifest and independently grades the response bytes by task ID. Discovery and snapshots from undecided partial rounds are audited separately from scored rounds.

Delivery records describe the API request. The harness replays earlier assistant batches against the seeded tools and checks the exact outgoing bytes. The final request inventory records key presence, locations and whether a repeated lookup returned the key before that request. All trials count. A delivery error, including discovery, voids the campaign reading. Transport faults and deadlines may leave the server’s receipt of bytes unknown. The privacy scan checks paths, file contents, ZIP entries, bytecode and decoded receipt bodies. Scan the final evidence directory, including archives and logs, before publication.
