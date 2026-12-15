# Offline plan for a paired A/A pilot

## V3 control study for the next pilot

Run `python -m bench.paired_pilot --v3` for blockers and costs. The
[rehearsal](paired_pilot_v3_results.json) used a synthetic clock, public
fixtures and **zero provider calls**. Reproduce it with
`python -m bench.paired_pilot_v3 --out new-result.json`. To retain
the authenticated fixture messages add `--ledger new-ledger.sqlite`.
Both paths must be fresh. The rehearsal never reads credentials.

| Phase | Design | Calls | Barriers |
| --- | --- | ---: | ---: |
| Connectivity | Four separate IDs | 4 | 4 |
| Clean probe | Both designs at concurrency eight | 800 | 100 |
| 32 comparison rounds | Blocked and paired at concurrency eight | 25,600 | 3,200 |
| Eight controls | Solo at concurrency one, co-run at eight | 6,400 | 3,600 |
| Total | | 32,804 | 6,904 |

Every fifth study round repeats the same 200 tasks on two arms in both
solo and co-run conditions. A task keeps its arm-to-slot coin over those
two conditions. Each solo request receives its own barrier. A co-run
wave contains four concurrent pairs. Balance the design order in blocks
of two within each stratum. The other rounds use the blocked and paired
layout described below. V3 has separate task IDs and a separate digest.
At the phase ceilings its schedule SHA-256 is
`799391400ea8c47381e1754dadc118288eb9f3cafb7a7e7436214316152247d6`.
The ceiling total of $19.9744 includes $2 for connectivity and $17.9744
for the 32,800 A/A requests. Reprice before every live commitment.

The v3 collector authenticates a chain of wave messages with HMAC-SHA256.
The first link covers the protocol and schedule hashes, clock, preparation
time and distinct commitments to the private assignment and fault seeds.
Each barrier target is fixed when the complete wave is reserved. A message
binds the previous tag, physical ticket order, request digests, timings,
attempt counts, final charges and binary raw grades. A missing grade,
failed connectivity probe, invalid tag or incomplete barrier stops collection.
Keep any ambiguous wave fully reserved. The checker reconciles the entire
signed stream against settled tickets and a separately retained final tag.
The public fixture key has no evidentiary value. A real collector needs
isolated key custody, independent timestamping, an external verifier and
an audited broker. A local database alone cannot rule out forgery by a key
holder or rollback by its owner.

Submit the original JSON bytes to `Collector.accept_json`. A duplicate
key anywhere in a receipt or review document makes the evidence invalid.
Replay checks each authenticated message against its reserved ticket order,
costs, target formula, washout, release, dispatch and completion times.
It also rechecks request uniqueness across waves, single attempts, complete
settlements, successful connectivity and the separately retained final tag.
A correct signature alone cannot validate a late or retried request.

### Measurements and gates

Review the 800 clean calls before conducting a live shock or control round.
The offline `clean_probe` reports passes per arm and layout, signed baseline
minus candidate differences, discordant tasks, and matched blocked-only
and paired-only passes for each arm. Investigate any miss, even if the net
difference is zero. A miss by itself does not establish interference.
Require an independent review of the raw grades, timing, throttling,
resource isolation and capacity even when all grades pass.

Replay the same unmodified grades under precommitted masks. Independently
thin 40% of exposed slot passes, then compare with a shared wave bit
targeting every exposed slot in that wave. Separate replays target only
the candidate or only the baseline. In the perfect-grade fixture, shared
slot shocks produced 40.75 and 3.125 points of mean absolute imbalance
in blocked and paired layouts. Candidate-only and baseline-only shocks
shifted paired loss by +37.5 and −37.5 points respectively. These are
synthetic perturbations. Actual resource contention requires live controls.

For each arm, mark a matched co-run wave adverse if any task passes solo
and fails co-run. Its indicator bounds that wave's adverse net loss.
Compute a one-sided Bernoulli KL-Chernoff upper bound with 2.5% per arm,
giving simultaneous 95% coverage under independent matched wave blocks.
The 400 blocks permit dependence among the four tasks within a block.
With zero adverse blocks the upper limit is 0.918 percentage points.
One adverse block already fails the strict below-one-point gate. Dependence
across blocks, including residual whole-round shocks, invalidates this
calculation. Without a credible independence review the study remains
inconclusive. A clean A/A pilot cannot certify task independence, absence
of candidate interference in A/B campaigns or competitive power.
The offline analysis reports `operational_status` as `suspend` when either
conditional control limit fails and `hold` otherwise. All results remain
ineligible for live use, including results with no adverse control waves.

Before any provider call run
`python -m bench.paired_pilot --v3 --evidence review.json`. The
`ControlEvidence` schema extends the v2 review at the end of this document.
It requires independent offline qualification, timestamp and receipt
authentication review digests, two separate secret seed commitments,
and review of matched-wave independence. Verify the quoted price, balance,
credentials, isolation, clock and every external signature against source
records. A successful preview only enables external review. The release
and live spending gates remain separate.

## Historical v1 and v2 designs

`python -m bench.paired_pilot --v2` previews barriers, exposure positions, private
coin indices and individual call reservations. It never draws live coins,
reads credentials, launches a grader, contacts a provider or spends money.
This is a fixed-length harness experiment separate from the
[paired decision experiment](../docs/PAIRED_CHANGE.md). It cannot produce a
CI verdict or a competitive power result.

## V2 equal-concurrency schedule

The v1 fixtures remain available by omitting `--v2`. V1 used eight
blocked requests or sixteen paired requests at a time. V2 uses exactly
eight requests in either study design, covering eight single tasks or
four simultaneous pairs. Both arms have the same total request count.
Each design has 50 barriers per round. Four individual connectivity
probes plus 41 rounds of 100 barriers give **4,104 waves**. During
shocks the first design is pseudorandomly preassigned in blocks of
two rounds. Each design runs first 20 times. Assignment and corruption
bits for a live study must stay private. Commit them independently
from this public order and before any observation.

At the mathematical ceilings the v2 schedule digest is
`1eb11d5eb4cff096d7cff1e23bed51b1a6d46c56bbaa4412479bcdf785711302`.
The digest includes the prices. Use `schedule_digest(connect, aa, True)`
for a fresh review with different ceilings. Review the clock and
washout protocol separately. A fixed washout between waves can reduce
carryover. It cannot establish independent capacity.

The [offline v2 grades](paired_pilot_v2_results.json) use public fixture
coins and a perfect grader. Under independent 40% thinning of exposed
passes, the mean absolute imbalance across 40 shocked rounds was
38.6625 points blocked and 3.15 paired. Mean signed paired shift was
+0.15 points. No live model, grade noise, quota or service outage was
involved. Regenerate into a fresh file with
`python -m bench.paired_rehearsal --v2 --out new-grades.json`.

## Readiness here

The Windows checkout cannot run the POSIX group supervisor. The portable
replay and bootstrap checks leave the native barrier, timing, cancellation
and cleanup integration unverified. A Linux or supported macOS environment
must first pass the actual `test_real_paired_launch` in
`tests/unit/paired_change/test_experiment.py` and the native tests in
`tests/unit/paired_change/test_dispatch_v2.py` without skips. Exercise
timing failure, cancellation during preparation, release and cleanup,
process-group termination and the isolated broker on that host. Archive
the results with host, revision, interpreter and evaluator hashes.

There is no audited external evaluator or reservation broker attached to
this planner. The account, remaining credit and all-in price are unverified.
No current public-ID review or signed protocol is attached. A passing unit
test, a historical price, a prior balance or a spending authorization cannot
resolve these operational gaps. Do not send even connectivity calls yet.

## V2 calls and common funding constraints

| Phase | Calls | Allowed amount |
| --- | ---: | ---: |
| Connectivity, one call per separate task | 4 | $2 |
| Clean interference probe, both designs | 800 | Part of $18 |
| Shock on every study round, both designs | 32,000 | Part of $18 |
| Total | 32,804 | $20 |

Each of the 40 shocked rounds has 200 tasks × two identical arms × two
designs. The clean probe adds one round per design. Count a single bounded
request per task per arm with no automatic retries, follow-ups or external
tool executions. Limits stay separate. At integer microdollar precision,
connectivity can cost at most 500,000 per call and A/A at most **548** per
call (32,800 × $0.000548 = $17.9744). These are affordability limits.
A real quote must cover input, maximum output, rounding, fees and every
other billable event. Use a single verified funding source per pilot.
If the ceiling exceeds either limit, stop and reprice the whole design.

A future external broker must reserve the complete worst-case amount for
each call **before** dispatch in an atomic, persistent ledger. Identify
each call by the pinned pilot, phase, round, design, public ID and slot.
Prevent duplicates across processes and restarts. Require sufficient
verified balance, remaining phase allowance and total allowance. Pre-fund
each entire wave before releasing any worker. Treat ambiguous, incomplete
or late-billed calls as fully charged until settled, without releasing
capacity for new tasks. Stop on an unexpected cost, stale balance, lost
reservation, assignment leak or incomplete barrier. Keep incomplete
records and costs. Never replace a failed attempt.

## Offline reservation rehearsal

The [SQLite rehearsal](paired_reservations.py) exercises the accounting
protocol independently of the external-review gates. Use a fresh local
file for a synthetic run. It contains only schedule and budget records.

```sh
python -m bench.paired_reservations rehearse rehearsal.sqlite --v2
python -m bench.paired_reservations status rehearsal.sqlite --v2
python -m bench.paired_pilot_audit clock-rehearsal.sqlite
```

The rehearsal reserves each wave, supplies synthetic receipts equal to
the per-call ceilings and audits all 32,804 records. It matches the
preview schedule digest. The expected result is 4,104 complete waves
(3,079 under v1),
$19.9744 in **simulated** charges, no pending holds and zero live spend.
Status returns 0 for COMPLETE, 2 for READY, PENDING or STOPPED and 3 on
invalid storage. Rehearsing into an existing path is refused.

For offline failure tests, `initialize(path, balanced=True)` creates an exclusive ledger.
Within `with ledger(path) as db`, `reserve(db, expected_wave)` takes a SQLite
write lock, checks the zero-based cursor and commits the entire next wave
before returning its tickets. The ledger uses WAL and full synchronization.
Call `settle(db, receipts)` with exactly one
`Receipt(call_id, cost_microusd, complete=True)` per ticket. Each wave has
its own unique call IDs bound to a random ledger nonce and the exact
scheduled requests. Lower settled costs never increase the call allowance.

Reopening checks the recorded prefix. Pending tickets cannot be reissued.
If the original ticket references are lost, preserve the outstanding
holds and stop. Duplicate, unknown, incomplete or over-ceiling receipts
stop the ledger durably and keep the entire affected wave reserved.
Reported overages appear separately. A second process using the same
file cannot reserve an in-flight wave. These checks assume an honest,
private local database and cannot prevent file copies or rollbacks by
its owner. No provider balance is checked or held. A completed rehearsal
does not certify the external broker or establish eligibility for live use.

## Local clock and broker protocol audit

The [synthetic audit](paired_pilot_audit_results.json) separately exercises
the [fixed-horizon receipt checks](paired_pilot_audit.py). Its 32,804
unique synthetic request identifiers reconciled with the same number of
reserved calls. Its toy clock offsets are deterministic fixtures. They
provide no evidence about achievable latency. Use a fresh ledger for each
offline audit. No timing evidence or spending authority survives a restart.

On a future independently audited collector, register one monotonic clock
domain and explicit washout, dispatch skew and timeout. Bind the schedule
and protocol hashes, model, decoder, prompts, local grader, concurrency,
price cap and coin commitments before collection. Predeclare wave targets
without access to grades. Refresh balance and capacity checks before each
reservation. Require the complete ledger reservation before release. The
collector must record the evaluator's entry and client request dispatch
in every lane, the provider request identifier's digest, the number of
attempts, observed completion and the final settled cost. The local checker
accepts exactly one dispatch per ticket in physical order, unique request
digests across waves, dispatch by the declared skew and completion strictly
before the common deadline. It checks the minimum washout from the latest
previous completion. Invalid evidence stops accounting with the affected
wave reserved. A missing or unreadable trace leaves a pending wave that
must never be reissued.

External review must independently establish the identity of the broker
and isolated evaluator, absolute clock alignment, no hidden retries, the
validity of each request mapping and the absence of cross-lane quota
or cache effects. Retain raw and injected grades separately with private
billing and audit records. The checkout has no live collector, verified
price feed or provider credentials in this offline path.

## What the v2 schedule tests

The 204 public synthetic tool-selection items are defined by
`public_item(rank, balanced=True)` in [paired_pilot.py](paired_pilot.py). Ranks 0–3 are
connectivity-only and ranks 4–203 form the shared panel. This namespace
avoids the historical Banking77, CLINC and Gate 2 panels. Check all 204
against prior public identifiers before first use. Only the public
question may go to the model. Keep the expected tool label local.
Pin one model, settings, grader and identical prompts for both arms.

1. Check connectivity using the four dedicated IDs. Verify exact grades,
   request IDs, isolated credentials, lane timing, cost evidence and
   one-to-one reservations before continuing.
2. Run clean round 0. Compare separate arm blocks (eight tasks per wave)
   with four simultaneous pairs per wave. Compare paired task changes in
   pass rate, missing labels, deadlines, latency, throttling and cache hits.
   Trace any cross-slot effect. Stop for unisolated quotas, mutable shared
   state, failed timing or broken accounting. This small probe can expose
   interference but cannot rule it out.
3. Run both designs for rounds 1–40. Use the registered block order.
   Blocked mode uses one private bit for the order of the two whole arms.
   Paired mode uses a distinct independent bit for every task. The public
   schedule contains coin **indices** only. Commit fresh private OS coins
   before collecting and reveal them only on completion. Use a separate
   fixed-horizon collector, since the experimental CLI stops on evidence
   and has a 20-round horizon.
4. Before assignment, target slot 1 in every shocked round. That is the
   second whole arm block or the second physical slot in each task pair.
   Precommit independent corruption coins for a silent local removal of
   40% of exposed passes. Inject at the isolated harness boundary. Preserve
   raw grades alongside the injected grades. This tests assignment and
   scoring under a known fault. It cannot reproduce provider outages,
   service-side interference or candidate-specific degradation.

Report every round and design separately. Predeclare baseline minus candidate
pass rate, the paired minus blocked change in absolute arm imbalance, and
the residual signed shift under pairing. Report clean and shocked summaries
with whole rounds as units. Include order effects, missingness, call costs,
timing skew and all aborted waves. Do not infer natural incident frequency,
no interference or future reliability from this pilot.

## V2 offline review interface

`python -m bench.paired_pilot --v2 --evidence review.json` accepts a strict local
JSON object whose fields are defined by `BalancedEvidence`. Use actual independent
review records with SHA-256 digests and explicit true attestations for
POSIX integration, isolation, broker audit, public identifiers, current
funding and maximum prices. Supply `prior_id_hashes` as a nonempty unique
list of SHA-256 hex digests of exact earlier IDs in UTF-8. Give
`checked_utc` as a UTC instant with whole seconds and trailing Z, less than
24 hours old. Use positive integer `available_microusd`,
`connect_max_microusd` and `aa_max_microusd`.
V2 also requires the exact `schedule_sha256`, positive integer
`washout_ms`, `max_skew_ms` and `timeout_ms`, current
`clock_and_capacity_review_sha256` and `collector_review_sha256` digests,
and true `independent_capacity_verified` and `single_attempt_verified`
attestations. V1 evidence cannot open a v2 review.

The preview returns 2 when blocked, 3 on invalid evidence and 0 only for
readiness for external review. It cannot authenticate attestations, prices
or manifests. When blocked it shows the mathematical limits, without
making reservations. Review actual funding and prices again before each
external reservation. No option enables live execution.
