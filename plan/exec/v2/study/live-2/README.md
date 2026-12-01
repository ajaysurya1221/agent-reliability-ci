# Live-2 runbook

Stage this folder at `$LIVE2_ROOT/harness`. Export an absolute, neutral `LIVE2_ROOT`, the absolute registered Python 3.14.7 interpreter as `PYTHON`, and `PYTHONDONTWRITEBYTECODE=1`. Only the orchestrator runs live commands. Use fresh output directories.

## Campaigns

Live-2 has no admission step. The registration fixes three model tags (`gemma4:12b-mlx-ctx32k`, `qwen3.5:9b-nvfp4-ctx32k` and `qwen3.5:4b-mlx-ctx32k`) and all 15 rows in `caps.json`. Export `LIVE2_EXPECTED_SHA256` from the pushed registration and its push receipt (64 lowercase hex digits). The driver, wrapper and recount compare that digest with the staged `expected.json`. Use the staged `expected.json` and export `LIVE2_RC_WHEEL` as the absolute path to the registered wheel under `LIVE2_ROOT`.

```sh
"$PYTHON" "$LIVE2_ROOT/harness/run_study.py" campaigns "$LIVE2_ROOT"
```

Before starting the first campaign, the driver checks the staged harness hashes, the full schedule, the RC wheel digest and the destination directories. Each wrapper invocation checks the schedule digest and matches its model, kind, cap, ARCI version, task set and ordered options against the row named by `LIVE2_CAMPAIGN`. Each label writes to `campaigns/LABEL/`.

Every baseline uses `base`. CONTROL repeats base. MIXED adds the Live-1 answer example and order-position hint. PLANTED omits the working-note system message for `live1-1001`, `live1-1002` and `live1-1003`. Elsewhere it sends the full base note. All scheduled arms keep the two most recent whole exchanges. The seeded worlds, task IDs, grading and request budgets follow Live-1.

As in Live-1, the wrapper runs the environment preflight **once per campaign, before discovery**. It checks the interpreter, server version, all three model digests and the registered harness files. RC preflights also check and record the wheel digest. The wrapper invokes uvx offline and prints the check-change exit code on its last stdout line. The ten-hour campaign clock, cancellation and `study-log.jsonl` follow Live-1.

## Evidence

```sh
"$PYTHON" "$LIVE2_ROOT/harness/recount.py" "$OUTDIR/campaign" "$OUTDIR/receipts" --label "$LIVE2_CAMPAIGN"
"$PYTHON" "$LIVE2_ROOT/harness/blind_extract.py" "$OUTDIR/receipts" "$BLIND_OUT"
"$PYTHON" "$LIVE2_ROOT/harness/privacy_scan.py" "$OUTDIR"
```

Keep the registered harness, offline package environment, and wrapper's `command.json` beside the campaign for recount. Supply `OUTDIR=$LIVE2_ROOT/campaigns/$LIVE2_CAMPAIGN`. Recount compares the command, plan and complete canonical rule with the registered row. It prints the ARCI package used to reconstruct the rule. If released 3.0.0 is unavailable offline, the pinned RC supplies its v1-compatible rule builder.

Recount audits completed task receipts from every launch, including discovery and the unfinished tail. A delivery error voids the campaign. Only evaluated rounds contribute scores. For a completed RC campaign, the pinned wheel verifies the manifest and replays decisions through `change-report`. A verified discovery launch failure reports ERROR with zero evaluated rounds. On cancellation, recount verifies the cancellation manifest and replays the completed decisions against its verified bytes.

## Dependence count

From the repository root, pass `--roster plan/exec/v2/study/live-2/analysis/roster.json --dispositions FILE --out FILE` to `analysis/depcount.py`. Unpack the published Size-0 archive beside `size0-evidence/claims.zip` to reproduce the registered paths. Supply an ordered JSON array with one object such as `{"label":"G-CONTROL","disposition":"counted"}` per roster entry. The statuses are `counted`, `void`, `unstarted`, `error-prefix`, and `interrupted-prefix`. Void and unstarted entries consume no draws. Both prefix dispositions contribute their evaluated rounds. Size-0 entries follow ascending run ID.
