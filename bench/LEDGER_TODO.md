# ARCI launch ledger checklist

**Goal for this iteration** — Implement the opt-in budget for the released
`check-change` command, verify the failure cases on POSIX, and independently
audit the registered Apex head-to-head. Decide what is safe to promote.
Keep the production command on its released statistical rules.

**Status on 17 December 2026** — Full CI passed on both production branches.
The [offline study](LEDGER_RESULTS.md) missed its low-disagreement retention
gate. Apex remains research-only. Review and the prospective shadow gate are open.

Edit these checkboxes as evidence arrives. Keep the [project memory](TUNED_LTM.md)
and [small-suite backlog](TUNED_TODO.md) in sync. Record missed thresholds
as measured outcomes. A completed experiment can have a failed gate.

## Budget and production code

- [x] Adopt one trusted persistent runner per stream, serialized admissions,
  zero initial credit, capacity 60, limit 41, prefix at most 20K and every
  consecutive window at most 20K + 60. Correct the finite-bank argument in
  [PR 91](https://github.com/ajaysurya1221/agent-reliability-ci/pull/91).
- [x] Cover all 61 balances, interrupted pairs, arbitrary windows, failure
  accounting, duplicate IDs, concurrency, process death and journal recovery in
  [PR 93](https://github.com/ajaysurya1221/agent-reliability-ci/pull/93).
- [x] Add explicit enrollment, durable pre-dispatch debits, verified publication,
  fail-closed recovery and a private shadow reader in
  [PR 94](https://github.com/ajaysurya1221/agent-reliability-ci/pull/94).
- [x] Run live subprocess fixtures and signal/fault tests on Ubuntu.
  [120 tests passed](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49971757247).
- [x] Stress the real SQLite store locally with 1,000 synthetic admissions,
  14,266 debits and an exhaustive audit of 500,500 windows. Worst excess was
  exactly 60. This checks accounting only. It cannot qualify as real traffic.
- [x] Confirm all 21 jobs passed on each of the [core](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49971747725)
  and [integration](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49971749765)
  commits. Verify 99 unchanged frozen hashes and clean diffs against main `874b355f`.
- [ ] Obtain a separate review of storage, cancellation and deployment trust.
  Merge the core first when approved. Retarget only the CLI changes to main,
  then recheck the final combined revision.

## Research evidence

- [x] Freeze the [protocol](LEDGER_PROTOCOL.md), four Apex choices, original
  panels and 139 inputs. Publish registration before drand round 6734936.
- [x] Cross-check the public seed and independent replay of 624 smoke
  campaigns on Windows and [Ubuntu](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49971778646).
- [x] Complete all 5,648 sealed shards and 112,960,000 paired campaigns.
- [x] Summarize and redraw the required shards. Verify the complete digest,
  campaign windows, sample replays, error directions and simultaneous bounds.
  Both registered commands returned 4 solely for low retention. The separate
  numerical and chronological checks passed. [All 32 research tests and the
  aggregate audit passed on Ubuntu](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49984468061).
- [x] Publish aggregate evidence and the exact decision for each gate in
  [PR 92](https://github.com/ajaysurya1221/agent-reliability-ci/pull/92).
  Report low-disagreement retention, cold starts and sustained hard workloads.
- [ ] Arrange independent scientific review before any Apex qualification.
  Never merge the research stack as a shortcut to shipping the ledger.

## Next research questions

- [ ] Keep the 60-credit capacity. On separate development draws test stronger
  predictable PASS-side evidence near 0.75× the margin against the fixed rule.
- [ ] Isolate the effect of credit-aware early stopping, then measure its
  interaction with the evidence rule. Check the proof and error semantics.
- [ ] Only after development, preregister fresh confirmation with an explicit
  low-vs-K10 superiority test. Preserve the current study and its missed gate.

## Deployment evidence

- [ ] Prospectively register an ordered stream with an independent scheduler
  on a trusted POSIX runner. Preserve all admissions, including failures, and
  pin the complete private roster and each original manifest externally.
- [ ] Run the read-only shadow verifier on at least 1,000 consecutive campaigns
  with at least 100 reference decisions. Require at least 95% retention,
  no window violations, and review cold starts and subgroup losses.
- [ ] Rehearse a crash, termination of orphaned workers and recovery on the
  target disk. Reconcile every receipt against independently archived heads.
- [ ] After the gates and review, use a small separate non-gating canary.
  Pause on divergence. Keep enrollment opt-in and the hosted Action unchanged.
  Follow the [operator guide](https://github.com/ajaysurya1221/agent-reliability-ci/blob/codex/launch-ledger-cli/docs/recipes/launch-ledger.md).
