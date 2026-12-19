## Result

Wrote `/home/user/agent-reliability-ci/bench/APEX_LIMITS.md` (707 lines, about 107 of them table rows). It is the only repository file created or edited. No git state changed. `FROZEN.sha256` still verifies with 0 mismatches. No simulation was run; only means were recomputed from `bench/apex_limits.json` and `bench/apex_kernel.json`.

**Length:** 707 lines against the suggested 350 to 550. I cut it from 751 and stopped where further cuts would drop required content. Say if you want it shorter.

**Labels used throughout:** [A] scored pack or stored receipt; [B] new and independently replicated; [B1] produced once by the checking agent, not checked a second time; [C] tuning stream, not evidence.

**Checks made on the document:**
- The summary table and the 12-row design-by-loss table were compared by script against the two receipts: 0 mismatches.
- All 26 relative links resolve. Nothing links to `/tmp`.
- Prose lines are at most 90 characters.

## Sections and sources

| Section | Sources |
|---|---|
| Header and labels | `bench/APEX_PROTOCOL.md`, `bench/apex_notes/README.md`, Phase 0 text in `bench/TUNED_LTM.md` |
| 1. Summary (4-line table for 72 cells, six statements, proof / best found / indication) | `apex_limits.json`, `apex_kernel.json`, verify-limits-any-test, verify-limits-kernel, verify-review-numbers, verify-prototype |
| 2. Scope and definitions | `APEX_PROTOCOL.md`, `SLACK_PROTOCOL.md`, `NIGHT_PROTOCOL.md` (kernel factor), both limit module docstrings |
| 3. Ceiling for any valid test (method, dual bound, two nulls, upward discretisation, checks, five corrections and caveats) | `apex_limits.py` docstring, `apex_limits.json`, work- and verify-limits-any-test |
| 4. This kernel knowing the law (method, brackets, variants table, hard spot, corrections) | `apex_kernel.py` docstring, `apex_kernel.json`, work- and verify-limits-kernel |
| 5. A policy that does not know the law (surrogate at matched level, R4 on 1,084 settings, historical damage, null results, matched-cost hint) | work- and verify-prototype; tables are the verifier's |
| 6. Where the no-swap deficit comes from (four contributions, comparator bracket, allowance split and coin) | verify-review-numbers (table), work-review-numbers, work- and verify-review-math, both limit receipts |
| 7. Outside the benchmark family | verify-review-design-eng (numbers), work-review-design-eng (causes), verify-review-math (exact-margin cost) |
| 8. Verdict on targets, and Best attainable trade-offs | `APEX_PROTOCOL.md` goals table plus sections 3 to 7 |
| What was not verified | "Not verified" and "limits" parts of all six verify reports |
| How to reproduce | Docstrings of `apex_limits`, `apex_kernel`, `apex_review_resim`, `apex_review_math`, `apex_review_design` |

## Statements I was unsure how to report

1. **Discovery launch.** No work item isolated it. I sized it at about 1 point (0.5 to 1.6 by loss level) from three stored figures: the 10- versus 9-round fixed-sample optimum, the forced 10- versus 9-round kernel, and the ceiling's budget multiplier. The report says this is first-order arithmetic done for the document, not a measurement.
2. **Hard-cap argument (section 7, item 3).** This is my own reasoning, not from any report. A mean budget that holds under every law is a hard cap of 9 or 10 rounds, where the law-knowing kernel reaches 18.09% or 20.19%. It is labelled as added in this report. Remove it if you want only report-backed statements.
3. **[B1] figures.** The rule says to report the verifier's version, but these were never checked a second time, so they carry a separate label:
   - sibling-cell launch means of 25.4 to 27.7;
   - the fixed-sample frontier (39 of 72 cells, 21 at 1/40);
   - the threshold-rule comparison;
   - per-panel K10 calibration;
   - the six out-of-family laws not built around k, including the −31.7 point deficit.
4. **"Why only these cells have a contract-implied error level."** That is not strictly true. Taskwise cells with swaps also have a contract level; the limits study did not compute them. The report says so instead of repeating the premise.
5. **Scope of the verdicts.** Limits exist for the 72 taskwise cells. The targets cover 216 no-swap alternatives in three layouts. Verdicts read "not excluded by any bound" with that caveat. No target is "excluded" outright. The only "excluded for this kernel as far as the search shows" is parity at 200 tasks and 0.75m.
6. **Gaussian joint figure.** The verifier classed all joint Gaussian numbers as unverified. The overall 35.74% appears once, inside the correction (1.8 points below, not 1.2), with a note that none of these figures is checked or used as a limit.
7. **Columns I computed from `apex_kernel.json`.** "Kernel with coin" and "Kernel at 1/40" by design and loss, and the 37.0 mean launches of the no-price variant, are not printed in the reports. They agree with the reports' differences to K10.
8. **Shares of headroom.** The 26% needed to reach −1.5 on the 72 cells is my arithmetic. The other shares (29/20, 38/27, 45/32, about 90%) are the verifier's.
9. **Simulated attainment.** The verifier gives no campaign counts for the two oa-tool/100/2 rows, so only rates and standard errors appear. The an-tool/200/3 row is 1.1 standard errors above its bound; I reported the verifier's reading that this is noise.
10. **Prototype descriptions.** The surrogate's parameter v is called "a known noise level" because the reports do not define it exactly. R4's description does not claim it keeps the forecaster, because the reports do not say so explicitly.
11. **Dropped for length.** The first-order split of ceiling minus `slack_stop` (1.7 / 4.9 / 4.9, indicative), the lookup-table loss of about 0.1 points, and the shadow-price averages apart from the budget multiplier.
12. **Receipt digests.** They are computed from the files as stored now. The reports did not give one for `apex_review_resim.json`.
13. **`bench/APEX_REVIEW.md`.** It appeared untracked while I worked, from another agent. I did not read it or link to it. A cross-link from section 6 or 7 may be wanted once it is final.
14. **Archive gap.** The first agents' scratch scripts for the two limit studies are not in `bench/apex_notes/scratch-src.tar.gz`; only the verifiers' and `proto/` are. This is stated under "What was not verified".
