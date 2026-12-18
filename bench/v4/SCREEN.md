# Proposed one-shot Bellman selection

**The first published lock binds this protocol.** A registration requires a new public lock, a verified pre-round publication and a distinct subsequent beacon. The trial, development evidence, cost follow-up, historical study, forecast and #96 screen can never supply selection outcomes. This screen cannot qualify, authorize a live call or change a default.

## Prior to registration

1. Freeze Bellman with the five-vote threshold. Compare just this one deterministic candidate to retaining the released rule. Use the original two-arm sampling contract, direction-specific capital splits, exact terminal cone prices, per-law mean limits, guard definitions, 20-pair horizon and empty-start 20K + 60 ledger. No randomized verdict, LP or RESERVE overlay enters this screen.
2. Audit the source pins, validator, full Git history including Gate 2, precomputed bets, scalar/accelerated equivalence, planning receipts and all known limitations independently. Resolve software defects before registration. Preserve the failed #96 screen. Review late-confirmation risk even after a successful point forecast.
3. Require every measurable point check to forecast at least 90% pass, with 95% for the B/200/2 BLOCK guard. The same-size prediction adds independent future and current stream variances, using the paired standard errors of the fixed 78004 rehearsal. The guarantee on launches is a pathwise inequality. Statistical pass probabilities are model-dependent planning estimates. The untouched transport family has **no empirical forecast**. Keep its original point gate in full. Do not describe the 17-check projection as assurance for the entire screen.
4. Record the development inventory and the projections before locking. Keep the planning report under version control. Full statistical confirmation remains separately registered. Its multiplicity budgets and true natural Apex comparator do not change. Never merge development counts into it.

## Selection design

Use the full [original screening roster and point checks](../frontier/SELECTION.md) for a fresh 1,002,496 campaigns. The candidate column called `hybrid` in the inherited arithmetic tables denotes Bellman with gate 5 in this new domain only. Each arm has its own bank in each stream. Preserve exact integer comparisons, inconclusive outcomes, eligible exposures and chronological launch costs.

| Panel | Streams per bank | Banks | Admissions per stream |
|---|---:|---:|---:|
| Dedicated | 800 | 1 | 432 |
| Single design | 64 | 8 | 432 |
| Embedded | 256 | 1 | 236 |
| Homogeneous | 32 | 24 | 64 |
| Transfer | 256 | 1 | 320 |
| Alternating | 384 | 1 | 96 |
| Transport holdout | 320 | 1 | 288 |
| Stress | 160 | 1 | 432 |
| Historical | 320 | 1 | 144 |

- Require strictly positive differences in correct decisions against both PR #95 and released pair-mode v2 with the ledger in each primary panel. Count all 236 embedded admissions and score only the 24 eligible positions. Equal weight per single design.
- On the dedicated panel require at least +1 percentage point versus PR #95 at 0.75×, strictly positive differences separately at D/200/2 and B/200/2 at 0.75× and at least −1 point at 0.50× and 1.25× separately.
- Require at least −1 point versus ledger Apex on dedicated B/200/2 at 1.25×. Against PR #95 require at least −1 point on each of homogeneous, transfer, alternating, transport, stress and historical.
- Each individual debit must be at most 41. Each empty-start prefix must satisfy 20K, and every consecutive window 20K + 60. One missed check ends the proposal. Preserve the failed evidence. A valid miss returns 4, invalid evidence returns 3. Exit 0 from the screen only allows a proposal for independent confirmation.

## Execution by a reviewer

Use the existing pinned numerical validator and one BLAS thread. Prepare the separate verifier per the [beacon instructions](../frontier/beacon/README.md). Independently pin Node and the packages themselves. Verify all source identities and hash records. The following commands are offline. Registration cannot establish its own prior publication.

```sh
python -B -m bench.v4.planning --check bench/v4/planning.json
python -B -m bench.v4.screen register --round "$FUTURE_ROUND"
```

Publish the immutable registration at `bench/v4/evidence/registration.json` with the locked code on `codex/v4-research` before the selected round. Use a standalone, single-parent push that adds only the new lock. Require the full history with no earlier version of that path. Record the actual GitHub push activity ID, event type, ref, before and after commit SHAs and UTC timestamp under `activity.json`. Check that event directly against GitHub and an independent time witness. The local verifier checks the fields and Git object. A supplied JSON event cannot authenticate itself. The [hosted validator](../../.github/workflows/low-research.yml) logs its own observation of the published identity and reruns the complete screen on an isolated runner after result publication. Preserve the run IDs. A technical replay supplies no human or operational sign-off. Never substitute the local commit time. Preserve the publication history and record interrupted attempts. Reject an alternate registration or replacement seed. After interruption only the identical lock and seed may resume. Use default drand chain `8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce`, Unix time 1595431050 + 30 × (round − 1). Late publication invalidates the attempt.

After the round, independently retain the unmodified v1 JSON from api.drand.sh and api2.drand.sh as `api.drand.sh.json` and `api2.drand.sh.json` next to the lock. Verify endpoint provenance externally. Both replies must match and independently pass the pinned BLS verifier including two negative controls. Derive a 256-bit index by SHA-256 of canonical ASCII JSON of the ordered array containing the domain `arci-v4-screen/1`, registration digest and authenticated randomness. Position and order keys use the locked stream derivation. No alternative seeds or retries after a miss.

```sh
python -B -m bench.v4.screen run --validator "$BLS_VALIDATOR" --workers 5
python -B -m bench.v4.screen audit --validator "$BLS_VALIDATOR"
```

The audit command independently regenerates every stream from the authenticated seed before checking the decision. It rejects a substituted tape hash even with consistent arithmetic. Archive the canonical compact JSON digest printed by the tool. A separate investigator should rerun in a new empty directory with copies of the lock, event and captures using `--root` and a different worker count. Compare the whole result including all tape digests. Audit the decision and publish all outcomes. A fresh later registration is mandatory for the 133,440,000-campaign full confirmation. Report raw and separately error-fitted K10 side by side, launches including discovery and all losses. Keep private agent evidence outside this repository.
