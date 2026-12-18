# Replaying the pilot from genesis

This offline companion adds a cross-campaign check to the [private shadow audit](../SHADOW.md).
It verifies the exact hybrid research policy in the [selection registration](../evidence/selection_lock.json),
including the registered parent inputs. It can replay synthetic records for engineering tests.
It has no authority to enroll campaigns, spend credits or qualify a policy.

## Commitments

Use the same trusted POSIX host, private config, ordered index, immutable campaign directories
and external pins as the shadow audit. Set `Config.policy_sha256` to the exact selection
registration ID for this reference. Always freeze a separate private pilot registration using
`shadow.quote`. Keep every task ID and campaign ID inside the trusted harness. They encode or
regenerate answers. Use fresh opaque handles for any agent-visible identifiers.

Before discovery, the scheduler must archive the state and route outside the runner.
Bind the following additional fields in each sealed `plan.json` and compare them with that
archive. The first entry uses zero launch credit and two empty histories.

| Field | Value |
| --- | --- |
| `previous_receipt_sha256` | Last settled receipt hash, starting with the ledger genesis digest |
| `opening_credit` | Integer credit at admission |
| `opening_state_sha256` | `State.digest()` over the entire opening state |
| `route` | `prior`, `local` or `direct` as determined before the campaign |

The hash uses ARCI's canonical JSON encoding. The keys are `protocol` (the string
`frontier-history/1`), `registration_sha256` (private pilot registration),
`previous_receipt_sha256`, `completed`, `credit`, `quiet` and `stable`.
The last two are Boolean arrays in chronological order, retaining respectively
16 eligibility votes and 56 eligible votes with a completely unchanged baseline.
An ineligible campaign appends false to both. All admissions count.

Use pair mode with `cluster="none"`, a 20-round horizon and JSONL snapshots of
the full task roster. Require sorted task IDs in the plan. Each launch supplies one
`pass` or `fail` per task. The verifier aligns the two snapshots by ID, excludes
discovery from evidence and rejects missing tasks, errors, interruptions, padded
or truncated traces. This strict clean-run requirement applies only to this pilot.
Preserve every failure in the independent archive, stop the pilot and reconcile
the ledger before recovery.

## Run the two checks

Run the [shadow audit](../SHADOW.md#audit) and the history replay over the same
externally archived index. Pin the scheduler's closing state digest independently at
both checkpoints. Use the shadow audit's separately reviewed 64-campaign checkpoint
digest for the final invocation. Every call starts at genesis.

```sh
python -B -m bench.frontier.pilot.replay PRIVATE_CONFIG.json INDEX64.json \
  --registration-sha256 "$REGISTRATION" --index-sha256 "$INDEX64" \
  --closing-state-sha256 "$STATE64"

python -B -m bench.frontier.pilot.replay PRIVATE_CONFIG.json INDEX80.json \
  --registration-sha256 "$REGISTRATION" --index-sha256 "$INDEX80" \
  --closing-state-sha256 "$STATE80" --shadow-checkpoint-sha256 "$CHECKPOINT64"
```

The scalar replay computes each stop from the launch ceiling available at admission.
It requires the exact paid length and verdict. It then derives both votes from the
observed prefix, checks the next opening commitment and finally the scheduler's
closing commitment. The Python function `replay(...)` returns genesis and every
verified closing state. Inspect `states[i].route()` for admission `i + 1`.
The CLI prints only counts and the final digest on success. It exits 3 on any
missing or invalid input.

## Remaining work

Production still needs a reviewed rule, sealed decision format, scheduler and
independent replay through `verified_report`. This companion authenticates no
party and cannot establish when commitments were made. The separate shadow audit
must verify per-round decision seals, stop reasons, budgets and provenance.
The operator must reconcile task-level proxy records, grading, billing, provider
limits, serialization, recovery and the external ledger head. Both checks are
necessary and neither grants permission to run or release.
