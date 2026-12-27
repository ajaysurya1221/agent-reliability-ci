# Rehearsing the low-disagreement shadow

This experimental opt-in command in ARCI 3.14.0 exercises the deterministic Bellman policy from
PR 97. It is a shadow analysis. The default rule and the ordinary
[launch ledger](launch-ledger.md) are unchanged. No pilot, real-agent
cost or production decision is authorized by this document.

## Supported campaign

A trusted scheduler runs one campaign at a time on a persistent POSIX runner.
Use unclustered JSONL with exactly 100 or 200 registered tasks, a margin of
`1/50` or `3/100` and the registered 20 rounds. Each invocation of either
command writes to the supplied `{out}` path. Use fresh draws and a fixed task
inventory, scoring rule and command templates. Never infer independence from
the observations. Read the statistical conditions in the output. Keep command
templates free of secrets.

The maximum is 41 command launches including one baseline discovery. The initial
empty bank allows 19 launches. At admission the ledger fixes the number of
available pairs from the previous balance. It can be lower than 20 even when the
registered horizon is 20. Replay uses that original deadline, including for
inconclusive decisions before the deadline. Changing the deadline after inspecting
the outcomes changes the statistical test.

Each completed campaign supplies at most one quiet vote and one stable vote.
They are reconstructed from paid observations and retained in windows of 16
and 56 campaigns. Missing arms stay in the denominator. Cumulative missingness
above the registered tolerance takes priority over crossings. Missing values
cannot be supplied by drawing extra observations. The 100-task directional
limits are both 1/40. At 200 tasks they are 1/72 for PASS and 1/50 for BLOCK.

## Enroll an empty stream once

For rehearsal, use a fresh *synthetic* stream, independently of operating budgets.
Never initialize another ledger for an existing budget. The operator first records
the stream ID and genesis head outside the runner.

```sh
arci ledger init --ledger "$LEDGER"
```

The private scheduler prepares one strict JSON object with these fields. Digest
values are lowercase 64-character hex. The scheduler must independently verify
the signed registration, cost quote, build, confirmation and owner approval.
A local digest match by itself cannot verify the signers or prevent a rollback.

| Field | Value |
|---|---|
| protocol | `arci-low-shadow/1` |
| stream | ID returned at initialization |
| registration_sha256 | Private roster and runner registration |
| policy_sha256 | Powered confirmation registration, distinct from the screen |
| quote_sha256 | Reviewed complete trial quote |
| tables_sha256 | `eb59579b54debcf9381e6b360c8915f333f7d74095838456ddb87f3f31eccafb` |

For the generated pilot, the first three digest fields match the private
registration, confirmation ID and complete quote used in PR 97's pilot replay.
Use clearly separate, non-authorizing digests for offline tests. Never use
real provider wrappers for a rehearsal.

```sh
arci ledger enroll-low --ledger "$LEDGER" --registration "$PINS"
arci check-change --rule low-disagreement --ledger "$LEDGER" \
  --campaign-id "$UNIQUE_ID" --provenance --format jsonl --margin 1/50 \
  --baseline "$BASELINE" --candidate "$CANDIDATE" --out-dir "$NEW_DIRECTORY"
arci change-report "$NEW_DIRECTORY" --redact-task-ids
arci ledger receipt --ledger "$LEDGER" --campaign-id "$UNIQUE_ID"
arci ledger verify --ledger "$LEDGER"
```

The command rejects custom caps, time or dollar budgets, clustered observations,
floor or critical-task options, examples, plan-only use, unsupported margins and
missing provenance. Task count can only be checked after discovery, which remains
charged. Exit codes are 0 PASS, 1 BLOCK, 2 INCONCLUSIVE and 3 ERROR. Cancellation
can return a signal-specific exit. No CI automation should treat this preview as
a promotion decision.

## Failure and audit

Keep both SQLite files, the independently archived head, receipts, manifest
digests and scheduler records together. An enrolled stream rejects older
writers and ordinary rules. Before each dispatch a durable debit checks the
pending admission. Settlement records the decision, receipt, votes and head in
one transaction before publishing the private directory. The receipt wire
format stays identical to that of the launch ledger.

A crash or publication failure can leave sealed evidence in a private staging
directory. Inspect the receipt and supervisor journal before taking any action.
Follow the launch ledger orphan cleanup and recovery procedure. A recovered
or unobservable campaign halts further shadow admissions. Never infer a vote,
retry a campaign, restore or clone the stream. An operational qualification
fails on any interruption or discrepancy, even if accounting is conservative.
A ledger verifier can check settled accounting after a failure. Its
`halted` field must also be false before any further admission.

Independently replay every campaign and opening from genesis. Check every
receipt and reconcile actual commands with predebits. A valid local report
alone cannot detect a missing stream prefix or establish execution.

## Installed-wheel verification

Use the production wheel in a clean environment and the separately pinned PR 97
checkout with its own Python interpreter. This test requires a real POSIX host.

```sh
.venv/bin/python -IB bench/wheel_compare.py "$RESEARCH_CHECKOUT" \
  --reference-python "$RESEARCH_PYTHON" --shadow-smoke --wheel "$WHEEL"
```

The test checks installed source bytes, compares deterministic decisions and
runs synthetic commands through both replay paths. Follow it with process
termination, failed publication and filesystem recovery drills on the actual
private runner. The operator retains the signed evidence.
