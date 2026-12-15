# Fresh paired validation

`python -m bench.tuned_live` runs offline. It records an approved study, reserves whole
rounds and exchanges labels. It never reads credentials, contacts providers or triggers
a collector. **No provider eligibility, price, available credit or spending approval has
been verified here.** The amounts below are planning figures in USD.

| Ledger | Reported balance | Hard study cap | Pilot ceiling within cap |
|---|---:|---:|---:|
| `openai` | 39.64 | 32.00 | 1.60 |
| `anthropic` | 142.42 | 114.00 | 5.70 |
| `typesafe` | 95.31 | 76.00 | 3.80 |

## Register before collecting anything

1. Get separate explicit spending approval. Verify account, model access, pricing,
   rate limits and the current available balance. In particular, confirm whether the
   Claude Code balance actually funds the proposed Anthropic requests. Stop if uncertain.
   Use one ledger per provider, shared locally by all collectors. Never reset, fork or
   top up a ledger. Isolate the provider budget from other jobs. The local tool cannot
   police other clients or authenticate an operator's attestations.
2. Archive the approval and a protocol pinning model IDs, settings, task and grader
   revisions, exact baseline and changed prompts or versions, token and tool limits,
   error classification, evidence storage, UTC windows and analysis plan. Pin this tool's
   revision too. Predeclare the primary margin, rule, cluster, cap and all comparisons.
   Use 2 and 3 percentage points as separate comparisons. Keep any family-wide error
   claim separate from the per-rule guarantees. Record the SHA-256 of each document.
3. For OpenAI and Anthropic, supply the public Gate-2 tool task IDs from the local
   repository. Use fresh executions on those tasks. No historical outcomes enter this
   study. For TypeSafe omit `--ids` and use the separately scored `banking77` and
   `clinc150` closed-set test splits, verified against the
   [dataset hashes](jev_calibration/PROTOCOL.md). Keep the two datasets separate.

```sh
git show 9b4f9a02660aadc02500aa3897efb6c45c7c1663:plan/exec/v2/study/gate-2/tool_suite_ids.txt > ids.txt
```

The template below is deliberately inactive. Replace placeholders and dates and
provide verified integer amounts in millionths of a dollar. Bound the most expensive
allowed request across all arms including input, output, tool, rounding and other charges.
Enforce this bound and the maximum requests per task per arm in the external collector.
Disable automatic retries. A multi-request task must predeclare all its allowed turns.

```json
{
  "provider": "openai",
  "authorized": false, "eligible": false, "pricing_verified": false,
  "approval_sha256": "<64 lowercase hex characters>",
  "protocol_sha256": "<64 lowercase hex characters>",
  "available_microusd": 0, "max_request_microusd": 0, "requests_per_arm": 1,
  "max_round_fees_microusd": 0,
  "windows": [
    {"start":"2027-01-01T00:00:00Z","end":"2027-01-01T06:00:00Z","rounds":4},
    {"start":"2027-01-02T00:00:00Z","end":"2027-01-02T06:00:00Z","rounds":3},
    {"start":"2027-01-03T00:00:00Z","end":"2027-01-03T06:00:00Z","rounds":3}
  ]
}
```

The effective cap is the smaller of the verified balance and study cap. The pilot
can consume at most 5% of that amount. Budget each evaluation round for
`200 × 3 × requests_per_arm × max_request_microusd + max_round_fees_microusd`
per dataset. Reserve all fees, including late assessments. Charge per-request fees to
the request and use the separate fee allowance for any remaining charges. Verify
the ceilings still hold before each collection. Stop if a fee cannot be bounded,
pricing changes or a reservation is no longer covered. Choose a schedule
that fits, including the pilot and every dataset, before signing. Time windows are
nonoverlapping and end-exclusive. The tool checks the reservation time. The collector
must finish within the window and preserve the timestamps in its evidence.

## Pilot, validate and freeze

Run from the repository root in the project environment. The following commands
are examples for the `gate2` suite. For TypeSafe repeat reserve and ingest for each
dataset on the same ledger before freezing once.

```sh
python -m bench.tuned_live init study.db --plan plan.json --ids ids.txt
python -m bench.tuned_live status study.db
python -m bench.tuned_live reserve study.db --suite gate2 --round 0
python -m bench.tuned_live ingest study.db --receipt pilot.json
python -m bench.tuned_live freeze study.db --validation-sha256 "$VALIDATION_SHA256"
```

IDs are ranked by SHA-256 of compact JSON `["tuned-live/1",task_id]`. The first five
are pilot-only. The next 200 form the evaluation panel. Its first 100 form a nested
subset. Each reservation returns tasks, arm order, cost ceiling and reservation ID
after the transaction commits. Only use it once. Collect each task in that arm order
with fresh state. `baseline` and `control` are independent executions of the same
configuration. `candidate` is the registered real change. Preserve all request IDs,
timestamps, raw results, charges, grading and failure records privately. Keep
credentials and raw prompts out of the ledger.

Supply one JSON receipt per reservation. This abbreviated example records an
incomplete collection and **stops** the study. For a complete receipt set
`complete` to true and include exactly one record for each task and arm.

```json
{
  "reservation": "<reservation ID>", "complete": false,
  "charges_final": false, "round_fees_microusd": null,
  "labels": [{
    "task_id":"<reserved task>","arm":"baseline","outcome":"error",
    "requests":1,"cost_microusd":null,"evidence_sha256":"<evidence digest>"
  }]
}
```

Use `pass`, `fail` or `error`. Record an observed infrastructure failure as `error`,
including a known zero-request failure if applicable. Preserve absent evidence as
absent. Record unknown costs as null. Leave unsettled reservations in flight until
final provider reconciliation. Only then set `charges_final` to true and report
`round_fees_microusd` including any late fees. A provisional, incomplete, duplicate, over-budget or
unpriced receipt commits with exit 3, retains at least the entire reservation and
blocks further reservations. A malformed submission fails with exit 2 and leaves the
reservation outstanding. Preserve the original file. Never rerun a task to repair it.
Settle outstanding work even after a stop.

An independent validator should check pilot evidence, graders, timeliness, costs,
request bounds and feasibility of the fixed schedule. Only after a successful check
use the validation report's SHA-256 to freeze the manifest before the first window.
Archive the registration and frozen digests outside the writable ledger. Hashes help
detect changes but do not authenticate the collector.

## Collect and export

```sh
python -m bench.tuned_live reserve study.db --suite gate2 --round 1
python -m bench.tuned_live ingest study.db --receipt round-1.json
python -m bench.tuned_live export study.db --suite gate2 --tasks 100 --scenario control --out control100
```

Repeat reserve and ingest in numerical order through the committed schedule. Stop
if the next round cannot be fully reserved after all charged and in-flight costs.
Do not skip a window, replace a failed round or extend the cap. Archive the ledger,
all receipts and the status even if no usable observations remain.

Export writes ARCI-compatible `baseline.jsonl`, `candidate.jsonl` and a hashed
`manifest.json` into a new directory. It includes only the contiguous complete
evaluation rounds. The index records pilot and failed or pending reservations,
planned and observed counts and completion. Report incomplete studies explicitly.
Run both panel sizes and the following paired comparisons offline.

* `control` compares identical configurations. `change` uses the real candidate.
* `loss-2`, `loss-3`, `loss-4` and `loss-6` flip that many control passes to failures
  per 100-task block per round. An insufficient number of passes stops that export.
* `incident-old` and `incident-new` mark 20 tasks per block as errors on one side of
  the identical comparison in the first round of the second window. The other arm
  is untouched. Incident targets may already have errors, so the number of newly
  errored arms can be smaller than 20. All perturbations rank tasks by SHA-256 of compact JSON
  `[reservation_id,task_id]`.

Replay each prespecified method on the same complete prefixes. Report decisions,
rounds and cost at first stop, unresolved and held outcomes, and window-level
diagnostics. Do not count nested panels or perturbations as independent studies.
Planted losses are exact relative to the realized control. They do not establish
true population effects. Treat common shocks, drift and one-sided incidents as
stress tests. Only claim anytime validity under the rule's stated assumptions.
