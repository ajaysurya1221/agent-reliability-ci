# Low-disagreement engineering checklist

**Stop decision** • [Hybrid missed selection](README.md). The 1.25× B/200/2 loss
to ledger Apex exceeded the guard by 34 correct decisions. Do not confirm, tune
or ship this candidate. All later gates below are for a future eligible rule.

**Goal** — Beat the released rule, PR #95 and the registered equally valid methods on dedicated, single-design and embedded workloads. Improve the 0.75× decision rate by at least one percentage point without weakening directional error control or exceeding 20K + 60 launches in any K consecutive campaigns. Ship an opt-in rule only after qualification.

- [x] Branch from the frozen PR #95 head 844f5251 and isolate this work from registered inputs.
- [x] Correct the interpretation of earlier results and recover independent same-null K10 evidence.
- [x] Check adaptive ceilings against feasible policies under identical spending assumptions.
- [x] Prove and mechanically certify a class of nonlinear gain-sensitive factors.
- [x] Compare current-prefix adaptation, scaled history, hybrid routing and retirement using new development draws.
- [x] Verify exact scalar decisions, prefix invariance, accounting, error handling and independent replay.
- [x] Publish the [locked selection](SELECTION.md) on [PR #96](https://github.com/ajaysurya1221/agent-reliability-ci/pull/96) before the public seed.
- [x] Verify the beacon, run the screen, repeat the full calculation and publish the decision.

## Next research proposal

- [x] Bound what a fixed lottery over existing policies can do using [development counts only](design/README.md).
- [x] Check whether carrying evidence through a miss is feasible with exact prices. See the [analytic tests and limitations](design/RESERVE.md).
- [ ] Analyze joint PASS and BLOCK continuation on independent development laws, including vetoes, nonstationarity and retirement. Compare against within-campaign routing on sustained regime changes.
- [ ] Decide whether a materially different method merits a new proposal. Keep this screen out of the tuning and qualification data.

## Independent qualification

- [ ] Obtain independent review of the fixed rule, comparator eligibility, replay and statistical protocol.
- [ ] Register the complete confidence family before a new beacon. Require a clean selection, a held-out confirmation, fresh workload panels and the 1,084 cost checks. A failure retires the proposal.
- [x] Document the difference between a qualified advantage and any advantage over raw K10.

## Operations and release

- [x] Prepare offline fixtures, cost forecast and private shadow audit.
- [x] Bind the campaign sequence, history and prior receipts in the [offline pilot replay](pilot/README.md).
- [ ] Require a reviewed runner, private identifiers, independent per-dispatch billing and durable recovery.
- [ ] Qualify production ledger PRs #93 and #94 separately on the trusted runner.
- [ ] Cost-check available credits, run a fresh 64-campaign shadow, then a 16-campaign canary.
- [ ] Merge only the verified opt-in rule onto main after review and the release gates.

Keep any failed gate visible. Fresh randomness is mandatory for a new registration.
