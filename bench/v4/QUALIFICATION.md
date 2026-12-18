# ARCI 4.0 independent operational qualification

**Draft for preregistration. Enrollment and spending are closed.** The builder may
rehearse the arithmetic offline. An independent operator who did not build,
select or tune the candidate must sign the registration, control the runner and
private panels, conduct the study and publish a redacted report on every outcome.
The owner must approve the exact quote and protocol before even a paid preflight.
Neither the offline tools nor a successful pilot confer release authority.

## Admission and evidence

1. Require a frozen, deterministic build, independent proof and implementation
   review, fresh powered confirmation including all cost and error guards, and
   green full CI. A failed selection or confirmation ends that candidate.
2. Separately complete the released-rule ledger study on an independently operated
   private scheduler. Prospectively replay 1,000 consecutive public open-source
   agent revisions as uncapped reference comparisons from a precommitted start,
   including failures. Require at least 100 decisions, at least 95% retention,
   the registered confidence gates including absolute loss, zero accounting
   violations and an independently reviewed non-gating canary. Never infer an
   unobserved suffix from stopped reference runs. Keep beacon-selected planted
   controls in a separate index. Name the chess workload and deterministic nature
   explicitly. Historical comparisons provide no LLM transfer evidence.
3. Isolate workers on a persistent trusted POSIX runner. Rehearse process death,
   orphan cleanup, exclusive recovery and publication failure on its real disk.
   Archive the external scheduler head and debit journal separately. Require
   serial ownership, no restoration or resets, and no re-entry for a cancelled
   change. Keep answers, keys, real IDs and grading logic private.
4. Before any outcomes, freeze build and policy digests, both wrappers, provider
   revision and tokenizer, grading snapshots, chronological rosters, independent
   256-bit seeds, prices, budgets and evidence digests. Publish the commitments
   and failure criteria. Keep development, confirmation, preflight and
   qualification draws disjoint. No qualification data may enter tuning.

## 64 independent external campaigns

An independent team sources held-out inventory transactions, receipt extraction,
repository configuration changes and scheduling tasks with verified ground truth.
Cross the four families with 100/200 tasks and two/three percentage points.
Each of the 16 cells gets four disjoint suites in one preregistered, privately
shuffled stream. Start its ledger empty. Give workers only fresh opaque handles.

**48 known-truth controls.** Use two executable local tool agents on the real
fixtures. Before registration exhaustively check both builds on each task under
three sandbox states. In the common unsupported state both fail. On a legacy
schema edge the baseline succeeds and the changed adapter fails. On the normal
state both succeed. An independent grader checks the actual final state. Any
truth-table exception invalidates the control. Never flip a recorded label.

Draw a fresh uniform integer from 0 through 1,599 independently for every task,
arm and repetition. Values below 25 give the common failure, the next b give the
edge and all others the normal state. For the blinded A/A use identical builds
and b = 0. For the exact-margin and severe controls use b = 1,600m and 4,800m
respectively for fractional margin m. Thus the expected baseline minus candidate
success differences are 0, m and 3m exactly. Only the environment is randomized.

A/A BLOCK, either decisive exact-margin verdict and severe PASS count as errors.
Fail for three or more errors within a class, five or more overall, fewer than
eight A/A PASS or fewer than eight severe BLOCK. Fail for any missing outcome,
infrastructure fault, invalid receipt or incomplete roster. Retain all 48
results. This operational screen cannot empirically establish the directional
error limits. The mathematical proof and powered confirmation remain necessary.

**16 natural changes.** Use genuine agent version changes on independent external
suites with identical grading. Record fresh model responses per task. On every
external comparison also run raw agentstats 0.14.0 at ten fresh pairs. For each
natural change collect an additional independent fixed 20-pair reference.
Use separate seeds and scheduling for comparators and reference. They cannot
supply observations, state, credit or stopping information to the ARCI stream.

For each natural reference, bound the loss and gain event rates separately over
20n paired observations. Invert the Bernoulli Chernoff bound for each event,
retaining p where `20n * KL(observed || p) <= log(64/0.05)`. Take the lower loss
minus upper gain and upper loss minus lower gain as the interval for the mean
drop. This Bonferroni construction permits heterogeneous task probabilities
under independent draws and stable marginals. Label a change only when the
whole interval lies strictly on one side of m. Report unresolved cases. Pause
for drift or shared shocks. Report disagreement, repeated-run correlation and
costs. Do not rank policies on unknown truths or fit K10 to these observations.

## Generated 64 + 16 and operating limits

Use the [generated roster](../frontier/SHADOW.md) on a separate, empty-start
operational stream. Review and freeze [the Bellman history replay](pilot/README.md) before
enrollment. Verify both the paid prefixes and the production evidence for each
command. The previous hybrid replay cannot certify a successor. Require
independent sign-off and the original 64-campaign checkpoint before the 16
canaries on that same ledger. Replay the full 80 from genesis.

Use one fresh request per paid task, including discovery. The local wrapper
supplies bounded sandbox observations, executes one allowlisted action and
grades the resulting state. Use strict JSON extraction and planning answers.
Count malformed answers, refusals and output exhaustion as task failures.
Provider, proxy, grader or accounting faults halt the study. No retries, hosted
tools, shared context, task truncation or free-token assumptions. Validate every
input including overhead offline. After owner approval use at most 80 disjoint
preflight calls for billing, output limits and integration checks.

At the [OpenAI GPT-6 Luna planning rates](https://developers.openai.com/api/docs/models/gpt-6-luna)
of $0.125 per million input tokens including the cache-write allowance and $0.50
per million output tokens, the compact profile reserves the amounts below.
Caps include reasoning. Reconfirm availability, exact rates and fees before approval.

| Stage | Maximum requests | Input/output cap | Maximum USD |
| --- | ---: | ---: | ---: |
| 48 executable controls and their local comparators | 0 | — | 0 |
| Generated 64 + 16 | 320,000 | 256/48 | 17.92000 |
| External natural ARCI | 98,400 | 352/64 | 7.47840 |
| External natural K10 | 48,000 | 352/64 | 3.64800 |
| External natural reference | 96,000 | 352/64 | 7.29600 |
| Disjoint preflight | 80 | 352/64 | 0.00608 |
| **Total before fees and tax** | **562,480** | | **36.34848** |

The generated stream has at most 1,600 outer launches by its empty-start prefix
bound, each covering at most 200 tasks. Natural campaigns share credit with
controls, so reserve the full 41 launches for each of 2,400 task positions.
K10 and the reference add 20 and 40 launches per suite. Track those separately
from the ARCI launch guarantee. The standard 320/64 and 448/80 profile would
reserve $46.31808 before fees and tax. Lock one fitting profile before approval.

The all-provider cap is **$50 including prior trial spend, fees and tax**.
Only available earmarked OpenAI funds cover OpenAI calls. A funding gap, price
or version change, unsupported cap or new fee requires a stop and renewed
owner review. Deny a quote above the cap regardless of available credits.

## Independent audit and decision

Run the offline checks using private inputs described by `--help`.

```sh
python -B -m bench.v4.budget quote PRIVATE.json
python -B -m bench.v4.budget quote PRIVATE.json --expect-sha256 REVIEWED_QUOTE
python -B -m bench.v4.budget controls CONTROLS.json --expect-sha256 REVIEWED_RESULT
```

For an offline rehearsal create a [Journal](meter.py) with the private database
path, validated Config and reviewed quote digest. Call `initialize()` once.
Archive each returned checkpoint off the runner. Before each simulated request,
call `debit(previous, request)` with a consecutive one-based stage ordinal and
unique SHA-256 of the registered stage, campaign, launch, arm and task identity.
Exclude the retry count from this key. Reserve the full token ceiling even on
a timeout. Stop on a lost acknowledgement, duplicate key, stale checkpoint or
ambiguous debit. Never refund, replay a request or replace the journal.
Run `audit(expected)` at each checkpoint and before resuming after a restart.
The journal has no network or dispatch capability.

Require the independent operator's proxy to enforce the same durable predebits,
price and identity checks. Reconcile every reservation against an independent
provider journal with IDs, timestamps, model, tokens, charges and graded
snapshot hashes. Recompute every admission, route, history vote, launch,
verdict, receipt and all windows from paid prefixes. Require zero discrepancies.
Archive failures and costs without replacing campaigns or extending the study.

Only a clean audit, passing controls, verified shadow and canary, independent
sign-off and explicit owner approval can support promotion. Present the final
scoreboard and proposed public claims to the owner first. Include launches,
raw and separately error-calibrated K10 on the registered synthetic benchmarks,
unfavorable results, unresolved real cases and the limited one-action scope.
Publish the reviewed outcomes whether the candidate passes or fails.
