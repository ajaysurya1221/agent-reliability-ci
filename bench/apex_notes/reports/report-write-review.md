Wrote `/home/user/agent-reliability-ci/bench/APEX_REVIEW.md` (713 lines: 133 table rows, 111 blank, about 470 of prose; prose wrapped at 90 characters). That is over the 350–550 target; I kept it because cutting further meant dropping mandated content. No other repository file was touched, no git state changed, and all 99 frozen hashes still verify.

The document opens with a label legend: [R] reproduced from pack or receipt, [N] new and replicated, [N1] new and measured once (verifier unless stated), [T] tuning-stream, not evidence. I added [N1] because several corrected figures exist only in a verifier's run.

## Sections written and sources

| Section | Sources |
|---|---|
| How to read (labels, glossary) | `SLACK_PROTOCOL.md`, `APEX_PROTOCOL.md`, module docstrings |
| 1. Verdict | All three review work/verify pairs |
| 2. What was checked and how (table) | Work and verify reports for review-math, review-numbers, review-design-eng; `TUNED_LTM.md` top section |
| 3. Mathematics and validity | work/verify-review-math; verify-review-numbers and verify-review-design-eng for shared rounds; `slack_scored.json.gz` |
| 4. The numbers | work/verify-review-numbers; `TUNED_LTM.md` Phase 0; design receipt (digests, pack arithmetic); verify-limits-any-test (K10 margin table); verify-limits-kernel; verify-prototype ([T] surrogate) |
| 5. Experimental design | work/verify-review-design-eng; `apex_review_design.json`; `SLACK_PROTOCOL.md`; `CENTERED_REVIEW.md` |
| 6. Engineering | work/verify-review-design-eng; `TUNED_LTM.md` Phase 0; `.github/workflows/ci.yml` |
| 7. Conclusions one by one (24 rows) | `SLACK_RESULTS.md`, `CENTERED_REVIEW.md`, `SLACK_PROTOCOL.md` against the above |
| 8. Consequences | All verify reports, including limits and prototype (prototype marked [T]) |
| What was not verified | "Not verified" and "missed" fields of the verify reports |
| How to reproduce | Module docstrings |

## Checks I ran myself

- **Scored pack recount:** headline counts, the three whole-round 200:2 rates, 52 of 376 K10 rates above 2.5%, and the 24-cell K10 false-PASS table all match the verifiers.
- **Design receipt:** `bench.apex_review_design --only lock,source,packs` equals the stored sections, and `--out` refuses to overwrite.
- **Documented test command:** 91 passed in 76 s in the validator environment.
- **Links:** every relative link resolves; nothing points under `/tmp`.

## Statements I was unsure how to report

1. **Why CI never ran.** `TUNED_LTM.md` says the workflow "only triggers for pull requests into `main`". The workflow file also triggers on pushes to `main` or `sprint/**` and on manual dispatch. I reported the file's triggers and that the handoff branch `codex/near-margin-handoff` matches neither push pattern. "No CI run exists" is Phase 0's statement; I could not check GitHub.
2. **Test that writes `arci-changes/`.** No report mentions it, so I omitted it as instructed.
3. **K10 cells above 2.5%.** The verifier said "about 17 of 24" and named oa-tool and oa-tool-from401 as the panels at or below. My recount gives exactly 17, and the seventh cell at or below is an-tool-from201 100:2 (2.41%). The table is marked as recomputed for this report.
4. **Fresh shared-round rates.** The verifier gave 1.49–1.50% and 2.22–2.23% on 100,000 draws per generator without a significance figure. I added "about 2.7 and about 5 binomial standard errors above the limits", labelled as this report's arithmetic. The brief's wording was "point estimates"; the false-BLOCK excess on oa-tool 200:2 looks firmer than that.
5. **Predicted miss at the tolerance.** The first agent wrote 42%, the verifier 43% while marking the claim confirmed. I used 43%.
6. **Linux reanalysis wording.** Phase 0 says the packs "agree with a reanalysis" once the zlib string is relaxed; the design audit says the summary still fails with "report differs from reanalysis". I reconciled these as: integers and paired gaps equal, 1,349 floats differ, so the digest comparison fails.
7. **Single-source figures.** Per-panel calibration, the 400,000-draw critical values, the six untargeted laws (including −31.7 points) and the mean-matched adversaries are verifier-only, so they carry [N1]. The bracket in the verdict rests on them.
8. **Untargeted-law table.** The verifier's report tabulates four of its six laws on three of four panel-designs. I reproduced that table and its "8 of 24 above 20 launches" count and said the table is partial.
9. **First-agent figures the verifier did not test.** I kept four, each attributed or marked not independently checked: 24.8 launches under the `bait` adversary, the 0.75m split at 200 tasks, "+0.16 / +0.27 points needed" for the miss cell, and "37M extra draws". I left out the 466/883 float split, whole-round naming accuracy and "5 of 104 shifted by more than 2 SE"; they are listed under "What was not verified".
10. **Limits material.** I used only verifier-confirmed figures. I did not cite the Gaussian joint model, or the verifier-only "K10 beyond the fixed-sample frontier in 39 of 72 cells", which seemed to belong in `APEX_LIMITS.md`. That file appeared untracked in the working tree while I was writing — not mine, and I did not read it. The headline ceiling mean (37.6%) is also absent from this report.
11. **Claims not examined by any report.** The earlier 3.20-point deficit and 6.68-point change, the wrong-direction rates (0.038% / 0.084%), "253 of 432 settings led", the +40.28 synthetic gap and the previous rational audit are listed as not examined rather than given a verdict in section 7.
12. **Protocol claim in section 7.** One row comes from `SLACK_PROTOCOL.md` ("no panel identifier or K10 output is used to take an action"), not from the two documents the brief named. It is marked "P".
