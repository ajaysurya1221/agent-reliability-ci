# Prospective low-disagreement shadow and canary

**Status — offline preparation only.** Nothing here sends requests, handles credentials,
starts a runner, authorizes spending or changes a CI verdict. The audit requires the eventual
candidate's sealed campaign format and production replay implementation. Today's released
rule and the research-only simulators cannot satisfy it.

Require [cross-campaign replay](pilot/README.md) as well as the campaign
audit. The same opening credit can lead to different routes. Independently
archive the state before discovery and reconstruct it from paid observations,
including on restart. Abort on a missing receipt or interrupted admission.
Keep task IDs and campaign IDs private since they can reveal the grading
fixtures. Assign unrelated opaque identifiers to workers.

The forecast covers only the 64 + 16 pilot. A commissioned reference stream
or pricing calibration needs its own quote. Require an independent provider
journal with the exact campaign, task, launch, request ordinal, provider,
model, tokens, bill, times and graded snapshot digest. The aggregate checks
below cannot detect every substitution or overlapping launch. Enforce the
limits before dispatch and audit them before releasing the next campaign.

## Evidence order

1. Complete the independently reviewed statistical qualification on fresh draws. Independently
   complete the [released ledger study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/codex/launch-ledger-cli/docs/recipes/launch-ledger.md)
   with at least 1,000 consecutive reference campaigns, 100 decisive outcomes, at least 95%
   retention and zero accounting violations. The reference artifacts end where the released
   rule stopped. Never manufacture subsequent observations from them.
2. Provision a separate, persistent trusted POSIX runner on a local filesystem with one
   serialized scheduler. Isolate workers from the private index, answers, provider proxy,
   SQLite files and owner mutex. Rehearse a crash, orphan termination, exclusive recovery and
   failed publication on the actual disk. Verify the initial empty stream and archive its head
   outside the runner. Never reset, clone or roll back a stream.
3. Generate a new private 256-bit seed after freezing the policy. Measure charges on a
   separate disjoint pilot if needed. Have the scheduler verify current balances, token limits
   and prices including any fees and retries. Build a private `Config` from
   [shadow.py](shadow.py), run the forecast and independently pin its registration digest
   before any enrollment. A refreshed balance or price requires a new quote and review.
4. Obtain a trusted external `Review` with the registration digest and evidence digests for
   offline qualification, released-rule shadow and runner rehearsal. Reviewers must actually
   inspect the referenced artifacts. Hashes alone cannot establish approval, identity,
   independent trials or completeness of a provider bill.
5. Only after these checks, observe 64 fresh campaigns under the actual admission ledger,
   audit the complete ordered index and pause. Inspect subgroup losses, error and disagreement
   rates, A/A BLOCKs, changes in service or pricing and shared shocks. Require independent
   sign-off on the returned checkpoint before admitting 16 canary campaigns. Continue the
   same ledger and recheck all 80 campaigns and the original 64-campaign checkpoint.
6. Any failure pauses enrollment. Archive unsuccessful admissions too. A cancelled, errored,
   orphaned, unverified or overspent campaign fails this clean-run gate. Never filter, retry
   the same ID or replace an unfavorable campaign. Reconcile the ledger against the external
   head before recovery. Release requires separate review of real behavior and the evidence.

## Roster and grading

`roster(seed)` from [shadow_workload.py](shadow_workload.py) gives the full prospective
chronology, including the opaque scheduler IDs. The 64 jobs cover four workload families,
100 and 200 tasks, and two- and three-point margins. Each combination gets one blinded
A/A control and three changed-agent campaigns. Each of the 16 canary jobs uses the changed
agent on another suite. Each stage has its own SHA-256 permutation. There are 12,000 task
instances across the two stages. Private fixtures and expected answers enter the registration
hash. Use a new seed, never the test fixture.

- For inventory transfer, provide inventory reads and a bounded atomic transfer tool.
  Snapshot inventory in the trusted process.
- For structured extraction, grade the exact account and amount in cents.
- For repository edits, expose only the two text files in a fresh sandbox. Compare every
  final filename and byte with the expected fixture.
- For planning, check the job identifier and earliest completion time after parallel work.

Send only the prompt and isolated tool access to each agent. For extraction and planning
decode one strict JSON object with duplicate keys rejected. A malformed agent answer is
a failed task. Pass the trusted final snapshot or decoded answer to `Task.grade`.
A broken grader or provider interruption is an infrastructure error. Use identical scoring
for both arms. Reset state between all calls. Preserve fresh independent draws on A/A controls.
Review each workload's independence assumptions before enrollment. Suspected common shocks
require pausing this pilot and separately evaluating the ordinary round-cluster option.

This is an operational pilot with programmatically generated tasks and fresh agent answers.
It cannot establish true low-disagreement power or replace independently authored external
panels. A/A outcomes can include errors even with correct confidence guarantees.

## Forecast

The private JSON shape is defined by `Config` and `Price`. The test module has synthetic,
non-billable examples. Use straight UTF-8 SHA-256 for the approved baseline, changed-agent
and A/A candidate wrapper command strings. The runner digest covers the pinned model versions,
wrapper implementation, independence controls, grading code and price evidence. Assign one
provider to each family, fixing that assignment for both arms and all repetitions. To simplify
auditing, every dispatch including discovery runs all tasks using the same proxy. The
one-provider-per-family forecast assumes no unmetered provider side calls.

```sh
python -B -m bench.frontier.shadow PRIVATE_CONFIG.json quote
```

All monetary values are integer **micro-US dollars**. Prices are per million input and output
tokens, plus a fixed per-request ceiling for other costs. Use hard limits for input, output
including reasoning tokens, and total requests per task including all retries and tool turns.
The proxy must enforce these limits before dispatch, meter actual provider calls and prevent
unapproved spending. Reserve the study credits exclusively. The forecast rounds each request
up, then computes the worst-case spend separately for each provider over every reachable
opening credit and legal charge. This accounts for the concentration of longer campaigns on
more expensive suites. Independent provider maxima may arise on different paths.

Exit 4 reports the exact shortfall under the supplied limits. Stop and ask for additional
credits before spending if any provider is short. Exit 0 only means the financial calculation
passed. No forecast grants dispatch permission.

## Audit

The external scheduler records the exact PR #94 printed receipt JSON, exit code and provider
proxy `Dispatch` aggregates in each `Entry`. Keep one independently archived source journal
per dispatch binding campaign ID, launch ordinal, task-level usage, provider billing records
and grading provenance. Check all digests and task-level limits externally. The offline reader
checks aggregate ceilings, order and uniqueness. Keep private campaign directories named
by `Slot.campaign_id` beside the index. Before analysis pin the review and index byte digests
independently, reconciling the last head against `arci ledger verify`.

```sh
python -B -m bench.frontier.shadow PRIVATE_CONFIG.json audit REVIEW.json INDEX64.json \
  --review-sha256 "$REVIEW" --index-sha256 "$INDEX64"

python -B -m bench.frontier.shadow PRIVATE_CONFIG.json audit REVIEW.json INDEX80.json \
  --review-sha256 "$REVIEW" --index-sha256 "$INDEX80" \
  --shadow-checkpoint-sha256 "$REVIEWED_CHECKPOINT64"
```

The candidate must use provenance, the fixed 20-pair statistical horizon and only the
ledger's outer launch limit. In addition to the normal plan fields, its sealed `plan.json`
must bind `rule="low-disagreement"`, `policy_sha256` and integer `opening_credit`.
The production `verified_report` must recompute the verdict and expose the rule name
and policy digest. The audit checks every receipt, prefix and window, command identity,
dispatch order, task roster, admission ceiling, budget, stopping history, verdict and exit
code against the registered plan and evidence. It rejects incompatible campaign formats.

Exit 3 means invalid or unavailable evidence. A clean audit emits aggregate operational
counts, billed amounts and the checkpoint digest. It does not assert statistical leadership,
authorize a release or enable the rule.
