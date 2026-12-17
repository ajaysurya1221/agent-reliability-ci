# Low-disagreement engineering checklist

**Goal** — Beat the released rule, PR #95 and the registered equally valid methods on dedicated, single-design and embedded workloads. Improve the 0.75× decision rate by at least one percentage point without weakening directional error control or exceeding 20K + 60 launches in any K consecutive campaigns. Ship an opt-in rule only after qualification.

- [x] Branch from the frozen PR #95 head 844f5251 and isolate this work from registered inputs.
- [ ] Correct the interpretation of earlier results and recover independent same-null K10 evidence.
- [ ] Check adaptive ceilings against feasible policies under identical spending assumptions.
- [ ] Prove and mechanically certify a class of nonlinear gain-sensitive factors.
- [ ] Compare current-prefix adaptation, scaled history, hybrid routing and retirement using new development draws.
- [ ] Verify exact scalar decisions, prefix invariance, accounting, error handling and independent replay.
- [ ] Run independent selection and confirmation only after freezing eligible candidates and registrations.
- [ ] Qualify production ledger PRs #93 and #94 separately on the trusted runner.
- [ ] Cost-check available credits, run a fresh 64-campaign shadow, then a 16-campaign canary.
- [ ] Merge only the verified opt-in rule onto main after review and the release gates.

Keep any failed gate visible. Fresh randomness is mandatory for a new registration.
