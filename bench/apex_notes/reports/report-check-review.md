## Fact-check of `/home/user/agent-reliability-ci/bench/APEX_REVIEW.md`

The document was largely accurate. I made 30 corrections and left the structure alone; no number in a results table was wrong by more than a last-digit rounding. Only this one file was edited, no git state changed, and all 99 frozen hashes still verify.

**What I checked (about 330 statements):**

- **Scored pack (`bench/slack_scored.json.gz`), recomputed:** headline counts, the swap and no-swap halves, the swap-share curve with break-even by design and layout, the 24-cell K10 false-PASS table, 52 of 376, ARCI's realized rates, all 648 stored directional limits, every whole-round and mixture50 exact-margin rate, the miss cell and the near-threshold cell.
- **Receipts, recomputed from the JSON:**
  - mathematics: exact and predictability counts, the allowance split, coin figures, retirement shares, adversary shares, residuals;
  - re-simulation: the 4.8M pool, 638 comparisons, 101 cells, which comparisons exceed 3 SE;
  - design: roster, lock integers, the seven source lines, panel naming, guard arithmetic, operating curve, sample sizes, all 28 generalization cells;
  - limits and kernel: 37.55 / 29.16 / 26.02 / 32.24, 7 of 14, 10 of 10 and 9 supported.
- **Verifier reports:** every corrected, refuted or unverified item in the three review verifications, plus the limits and prototype items the document cites.
- **Previous documents:** each claim in section 7 against `SLACK_RESULTS.md`, `SLACK_PROTOCOL.md` and `CENTERED_REVIEW.md`.
- **Files and commands:** the `ci.yml` triggers, the handoff branch name and tip, cited source lines, archive paths, module docstrings. I ran the documented test command once: 91 passed.
- **Mechanics:** every relative link resolves, nothing points under `/tmp`, tables have consistent columns, prose is within 90 characters, table arithmetic (sums, weighted means, differences) is right.

**The corrections that matter:**

1. **Shared rounds.** The pack has three direction rates above their limits in two 200:2 whole-round settings, not three settings. The brief and one verifier sentence say "three settings". Only one of the two settings was drawn again.
2. **"Level or ahead" at 200 tasks** overstated the result. ARCI is 0.41 ± 0.06 points behind at 200:2 against K10 at the nominal quantiles.
3. **Earlier-review finding F13** was matched to the frozen-file hashes with no traceable basis; I removed the row. F21 was marked "Stands" although the earlier policy's figure was never re-run; it now carries a qualification.
4. **Two corrections were merged and misattributed.** The chi-square failure (p = 0.004) concerns the mathematics agent's draws, not the re-simulation agent's.
5. **The four comparisons beyond 3 SE** were described as the miss cell plus a cluster in one cell. One of the four is a K10 BLOCK count in a third cell.

**Tuning-stream material** is confined to two bullets, both marked [T] and "Not evidence". No unfavourable finding from the three review verifications was missing in substance; I added five short ones that were absent (non-circular small-suite check impossible, scope of the allowance split, narrow independence of the K10 copy, brittle review tests, depth-1 CI checkout).

The document is now 754 lines, above the 350–550 target; I did not cut content.

## Unresolved

**Judgment calls for the lead**

1. **"Three settings" against the pack.** The brief and `verify-review-design-eng.md` (missed item 4) say three 200-task whole-round settings exceed their limits. The pack has three direction rates in two settings: oa-tool 200:2 in both directions and an-tool-from201 200:2 false PASS. I reported the pack and said so in the text. `bench/TUNED_LTM.md` and `bench/APEX_LIMITS.md` may carry the other wording; I did not read or edit them.
2. **Length.** The file is 754 lines against a 350–550 target. I added about 40 lines of corrections and cut nothing, since trimming is an editorial choice.
3. **F13 row removed.** If the lead knows that "preserve every historical hash" means the frozen-file list, the row can go back as "Stands, 99 of 99".
4. **F21 verdict.** I changed "Stands" to "Stands with a qualification" because no reviewer re-ran the earlier policy's 81-in-4,000 figure. The present policy shows the same on the same panel and design.
5. **"CI never ran."** This rests only on the setup record in `bench/TUNED_LTM.md`. I could not check GitHub (no network) and labelled it not rechecked. The memory file says the workflow "only triggers for pull requests into `main`"; the workflow file also triggers on pushes to `main` or `sprint/**` and on manual dispatch. The memory file is not mine to edit.
6. **Label [N] used loosely.** "Full local suite [N]" and "Frozen files [N]" are not stream measurements. I left them.

**Statements left in the document that rest on one source**

- **Verifier only, marked [N1]:** the 400,000-draw critical values and the per-panel calibration (the whole bracket −2.54 to −0.77), the six untargeted laws including −31.7 points, and the mean-matched adversaries. The −31.7 cannot be reconciled with its own rounded rates (41.4 − 73.0 = −31.6); it now reads "reported as".
- **Verifier only, not in a stored receipt:** the fresh whole-round rates (1.49–1.50%, 2.22–2.23%), the 11-cell check within 2.9 SE, the 400,000-draw near-threshold figures, the verifier's three miss-cell streams (hence the 9.3M pool), and the 2,747 s suite run. The scripts are in the archive; I did not re-run them.
- **First agent only, marked "not independently checked":** 24.8 launches under the `bait` adversary, the 0.75m split at 200 tasks (−2.11 and −0.27), and the screening of 8 adversaries.
- **Hand-copied into the design receipt:** "report differs from reanalysis" after relaxing the zlib string. The verifier confirmed the 1,349 differing floats and the stock exit 1, not that message.
- **Per-stream significance of the fresh shared-round excess** (about 5 and 2.7 to 3.0 SE) is my arithmetic on the verifier's rounded rates, labelled as this report's arithmetic.

**Not re-run by me**

No simulation, the full suite, `bench.v8_native`, the small-suite regeneration, and the `--check` or `--out` receipt commands. I ran only the documented pytest command and recomputations from stored JSON.

## Changes

- **Header, first paragraph**
  - was: "This is the Phase 1 report of the Apex protocol"
  - now: "This is the review report of the Apex program, run under its protocol"
  - source: bench/APEX_PROTOCOL.md and bench/TUNED_LTM.md contain no phase numbering; the label could not be traced
- **Section 1, What stands, headline bullet**
  - was: "An independent generator agrees on the 101 cells re-simulated."
  - now: Adds "apart from two cells shown to be chance draws of the pack"
  - source: verify-review-numbers.md (miss cell launches, near-threshold cell)
- **Section 1, What does not stand**
  - was: "The 20-launch mean holds on the 1,084 benchmark settings only." and "The verification commands fail off the original platform."
  - now: "...is established on the 1,084 benchmark settings only. It breaks on laws outside them." and "The summary verification command fails..."
  - source: verify-review-design-eng.md; TUNED_LTM.md (the spot-check replay did reproduce, only the summary and one test fail)
- **Section 1, finding 2**
  - was: "At 200 tasks, against K10 held to ARCI's own levels, ARCI is level or ahead [N]." and "17 of 24 taskwise exact-margin cells"
  - now: States 0.41 points behind at 200:2 and 1.52 ahead at 200:3 at the nominal quantiles, ahead at both once K10 keeps 1/72; "by point estimate, on 17 of 24 taskwise no-swap exact-margin cells"
  - source: verify-review-numbers.md (-0.41 +/- 0.06, +1.52 +/- 0.07, +1.23, +3.14); pack recount
- **Section 1, finding 3**
  - was: "certifies it under 1% of the time"
  - now: "certifies it about 0.5 to 1% of the time"
  - source: verify-review-numbers.md
- **Section 2 table, adversaries row**
  - was: "6 adversaries at 100,000 per row; 3 more by the verifier"
  - now: "6 adversaries, 24 rows of 100,000 and 24 of 5,000; 3 more runs by the verifier"
  - source: bench/apex_review_math.json (48 adversary rows, two engines)
- **Section 3, boundary table, walker row**
  - was: Largest share "at most 0.65"
  - now: "0.62"
  - source: bench/apex_review_math.json: largest walker share 0.6152 (stalk, 100:2, false PASS)
- **Section 3, wealth identity bullet**
  - was: "Expected wealth at the stop plus the compensator equals W0"
  - now: Expected wealth as a share of 40 plus the compensator equals the allowance W0/40; names the heavy-tailed law (90% discordance)
  - source: work-review-math.md identity E[W_stop/40] + compensator = W0/40; receipt
- **Section 3, allowance split bullets**
  - was: "The verifier repeated two cells on the exact state and agreed on every part."
  - now: Adds the sample sizes (30,000 and 15,000) and "within sampling error"; adds a bullet that swap cells and transfer panels were not split and parts were not translated into power
  - source: verify-review-math.md (finding on the split; missed item 6)
- **Section 3, committed coin**
  - was: "on an ARCI mean of 36.46% [N]" and "K10 averages 41.64% [R], 5.18 points ahead"
  - now: 36.46% is the first agent's fresh mean; the scored pack gives 36.39% on the same cells; K10 is 5.18 above the fresh mean and 5.25 above the scored one
  - source: Recomputed from the 16-cell table in work-review-math.md and from the receipt (mean 36.455); verify-review-math.md (36.46 against 36.39)
- **Section 3, shared-round table and bullets**
  - was: "Three 200-task whole-round settings are above their limits in point estimates."; fresh excess "about 5" and "about 2.7" standard errors with no sample stated
  - now: Three direction rates in two settings (both directions of oa-tool, false PASS of an-tool-from201); two table rows added for the first agent's fresh 50,000 draws (762 and 1,100 events); z figures stated per 100,000-draw stream (about 5; 2.7 to 3.0); notes that an-tool-from201 was not drawn again and that no mixture50 exact-margin rate is above its limit
  - source: Recount of bench/slack_scored.json.gz; bench/apex_review_resim.json (oa-tool 200/2 whole_round cell); verify-review-numbers.md
- **Section 4, headline bullets on re-simulation**
  - was: "One, at 3.66, is the mean launches of the miss cell. The others cluster in the near-threshold cell."
  - now: One at 3.66 (miss cell), two at -3.47 and -3.15 (near-threshold cell), a fourth at 3.19 (rare K10 BLOCK count in another cell); adds the verifier's 11-cell check within 2.9 SE
  - source: bench/apex_review_resim.json, all 638 z values; verify-review-numbers.md
- **Section 4, "Corrected twice" bullet**
  - was: One bullet attributing both the mean-square z and the "within Monte Carlo error" claim to the same first agent
  - now: Two bullets; the second is attributed to the mathematics agent and to its 16 primary-panel cells
  - source: verify-review-numbers.md (mean-square z); verify-review-math.md correction 2 (chi-square 34.9, p = 0.004)
- **Section 4, K10 false-PASS table caption and first bullet**
  - was: "standard error of about 0.06 points"
  - now: "0.06 to 0.07 points"; adds that four of the 17 cells (2.53% to 2.59%) are within 1.5 SE of 2.5%
  - source: Binomial arithmetic on 60,000 draws; pack recount
- **Section 4, K10 leg bullet**
  - was: "It did not occur in 10.3M benchmark campaigns."
  - now: "...in the first agent's 10.0M benchmark campaigns or in 300,000 more drawn by the verifier"
  - source: work-review-numbers.md (10.0M); verify-review-numbers.md (300k)
- **Section 5, selection rule, 43% bullet**
  - was: "An estimate exactly at the tolerance has 43%."
  - now: Adds that 43% is the verifier's figure matching the receipt's formula and that the first agent wrote 42%
  - source: verify-review-design-eng.md (43.0%); bench/apex_review_design.py formula reproduces 0.3301 and gives 0.431 at the tolerance
- **Section 5, criterion 3 paragraph**
  - was: "leaves 3, 6 or 22 of the incumbent's settings at or below -0.45"
  - now: States that the counts are development lower bounds at 20,000 draws
  - source: bench/apex_review_design.json, lower_bound_rule
- **Section 5, generalization table**
  - was: oa-tool 200:3 no swap "19.1"; oa-tool 100:2 swap k/2 "15.1"
  - now: "19.0" and "15.0"
  - source: bench/apex_review_design.json: 19.049 and 15.046 mean launches
- **Section 5, verifier's untargeted laws**
  - was: "Its report tabulates these:" and "-31.7 points"
  - now: Says the table holds four of six laws on three of four panel-designs and the rest are not in the report; "reported as -31.7 points" (41.4 minus 73.0 is -31.6 from the rounded rates)
  - source: verify-review-design-eng.md
- **Section 5, panel reuse, last bullet**
  - was: No mention of the CI checkout depth
  - now: Adds "CI's check job checks out at depth 1."
  - source: verify-review-design-eng.md; .github/workflows/ci.yml
- **Section 6, CI bullet**
  - was: "CI never ran on the handoff commit [R]. Phase 0 found no GitHub run for it."
  - now: Label removed; attributed to the setup record in TUNED_LTM.md and marked not rechecked; notes that the project memory names only pull requests while the workflow file has three triggers
  - source: bench/TUNED_LTM.md; .github/workflows/ci.yml lines 3-11; origin/codex/near-margin-handoff tip is 72b36803
- **Section 6, small-suite archive**
  - was: Circularity stated, nothing on why a better check is absent
  - now: Adds that a non-circular check cannot be made from the repository because main has no bench/tuned
  - source: verify-review-design-eng.md, missed item 6
- **Section 7, row on panel identifiers**
  - was: "bins name the panel 96-99% of the time at 200 tasks"
  - now: "78-91% of the time at look 2 and 96-99% at look 16"
  - source: bench/apex_review_design.json, naming_accuracy 200/taskwise
- **Section 7, row on the 648 limits**
  - was: Evidence: only the review-law share 0.65 to 0.68
  - now: Adds that all 648 stored upper limits are inside their allowances, largest 81.67%
  - source: Recount of bench/slack_scored.json.gz (556 settings, 648 limits, 0 above)
- **Section 7, rows on shared layouts and F21**
  - was: "Three 200:2 whole-round point estimates exceed their limits; one confirmed on fresh draws"; F21 "Stands" with "Same direction for this policy: 2.22% false BLOCK"
  - now: Three rates in two settings, both rates of the one setting drawn again stay above; F21 "Stands with a qualification": the earlier policy's figure (a false PASS) was not re-run, this policy exceeds both limits on the same panel and design
  - source: Pack recount; bench/CENTERED_REVIEW.md line 147 (81 PASS in 4,000 against 1/72); verify-review-numbers.md
- **Section 7, row "CR: preserve every historical hash (F13)"**
  - was: "Stands | 99 of 99 frozen hashes match"
  - now: Row removed; F13 listed under "Not examined"
  - source: bench/CENTERED_REVIEW.md gives no basis for reading F13 as the frozen-file list; no report examined it
- **Section 7, rows on K10, the 299 tests and native validation**
  - was: "17 of 24 margin cells"; "301 pass and 1 fails on Linux"; "the native receipt passes"
  - now: "17 of 24 taskwise no-swap margin cells"; adds that the Windows count was not re-run; names the bench.v8_native receipt
  - source: Pack recount; verify-review-design-eng.md
- **Section 8, candidate design bullets**
  - was: Coin "on no-swap cells"; "a target shown to be unreachable is replaced by the bound"; prototype bullet with 7 of 16
  - now: Coin "on the 16 no-swap cells measured"; "a target proved unreachable..." plus a sentence that the kernel figure is not that proof; prototype bullet says "at least 7 of 16" and adds 25 of 144 losing more than 3 points; the 37M figure is shown as 55 times 680,000
  - source: bench/APEX_PROTOCOL.md goals section; verify-limits-kernel.md; verify-prototype.md
- **What was not verified**
  - was: No entry on the K10 copy, the review's own tests, the adversary items or the earlier review's other findings
  - now: Adds: the K10 copy follows the study's formulas; some mathematics tests assert realized outcomes; the 24.8 launches and the screening of 8 adversaries; the simultaneous lower bounds as such; earlier-review findings other than F2, F12 and F21
  - source: verify-review-numbers.md defect 5; verify-review-math.md defect 5 and "Not verified"
- **How to reproduce, first bullet**
  - was: "91 passed in 76 s when this report was written"
  - now: "91 passed in about one minute when this report was checked"
  - source: My run of the documented command: 91 passed in 56.66 s
