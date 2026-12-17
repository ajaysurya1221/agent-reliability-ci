## Fact-check of `/home/user/agent-reliability-ci/bench/APEX_LIMITS.md`

The document was largely accurate. I found no wrong number in any table. I made 25 corrections, almost all to prose: overstated or unsourced claims, verifier findings that were missing, and one arithmetic inconsistency. Only this one file was edited; no git state changed; `FROZEN.sha256` still verifies with 0 mismatches. No simulation was run.

**What I checked**

- **Receipts, recomputed from JSON** (`bench/apex_limits.json`, `bench/apex_kernel.json`): every cell of the summary table, the 12-row design-by-loss table, the K10 exact-margin table, the variants table, the hard-spot table, and all derived differences and shares. About 330 numbers, 0 mismatches.
- **Allowance and outside-family figures**, recomputed from `bench/apex_review_math.json` and `bench/apex_review_design.json`: all match.
- **Verifier-only figures**: traced to the six `verify-*.md` reports. For three items I went further, into the checkers' stored output in `bench/apex_notes/scratch-src.tar.gz`: the fixed-sample frontier counts (39 and 21 confirmed), the threshold-rule figures, and the simulated-attainment rows.
- **Corrections by verifiers**: all are reported in the verifier's version (Gaussian idealisation, matched comparators, surrogate against z-test, historical damage, crossing rates, lighter variance prior, 2.85 to 3.15% false PASS).
- **Links, paths, commands**: all 29 relative links and both anchors resolve; nothing points to `/tmp`; the archive paths cited exist; the five receipt digests match; the CLI flags and the two `--check` messages match the modules; the three pytest paths collect (tests were not run).
- **Layout**: no prose line exceeds 90 characters after my edits.

**What I changed, by kind**

- **Overstated (5)**:
  - The kernel upper bound at the hard spot was called "recomputed independently"; it comes from the checker's code, with the receipt bracketing only 2 of those 10 cells.
  - "The one prototype that stayed under budget" was wrong, since other configurations also stayed under.
  - "Gained nothing" was too strong for table stakes and wrong for round-sum variance.
  - The stopping-refit option was labelled "Measured", but the numbers belong to R4, a different configuration.
  - "Section 4 suggests the forecaster's in-family cost is small" was an inference, now marked as one.
- **Unfavourable findings missing (5)**:
  - `slack_stop` point estimates above the 200-task bounds in shared-round settings (scored pack and checker's redraw).
  - K10 exceeding the fixed-sample optimum in 3 BLOCK cells at 200 tasks, which contradicted "on BLOCK cells K10 is conservative".
  - The −2.28 standard-error replay before pooling.
  - Shared-round error maxima above nominal on tuning draws.
  - The concentration of R4's historical loss, and the extra launches behind its synthetic gain.
- **Internal inconsistency (1)**: a hard cap was said to cost the kernel "11 points"; the document's own figures give 12 to 14.
- **Attribution and precision (14)**: the remaining entries in the change list, such as which draws the plain-K10 column uses, the 5.35-point movement, and the 100-task figure for panel identification.

Final length is 756 lines.

## Unresolved

**Judgment calls for the lead**

1. **Length.** The file is 756 lines against the suggested 350 to 550. The writer delivered 707; my corrections added 49. I did not cut content, since that is an editorial decision.
2. **Discovery launch (section 6).** The "about 1 point" is the writer's first-order arithmetic from three stored figures. No work item measured it. It is labelled as such in the text, the contributions table and "What was not verified". Remove it if you want only report-backed contributions.
3. **Hard-cap argument (section 7, item 3, and one cell of the trade-offs table).** This is the writer's own reasoning. I checked the logic and the figures and kept it with a clear label. It is not from any report.
4. **The 26% in section 8.** Writer's arithmetic, (3.14 − 1.5) / 6.22 on the 72 taskwise cells; the target itself covers 216 cells in three layouts. Labelled.
5. **[B1] figures.** These were produced once by a checking agent and never checked a second time: sibling-cell launch means, the fixed-sample frontier, threshold-rule figures, state-dependent nulls, per-panel K10 calibration, and the six extra out-of-family laws including the −31.7 point deficit. I confirmed the frontier counts and the threshold-rule figures against the checker's stored output, but that is the same computation, not a replication.
6. **Kernel upper bounds at the hard spot.** The statement "K10 above the kernel's upper bound in 10 of 10 cells" rests on the checker's code alone for 8 of the 10 cells. Floating point is not enclosed. The text now says so; consider whether "excluded for this kernel as far as the search shows" should carry a [B1] mark.
7. **Surrogate at 100 tasks.** "Within 1.2 points of the z-test at 0.75m" is read from the first report's table. The check reproduced the surrogate table by simulation for one configuration only. It is attributed to the first report in the text.
8. **`bench/APEX_REVIEW.md`.** It exists untracked, from another agent. I did not read it or cross-link it. Sections 6 and 7 overlap with it and may need a link and a consistency pass once it is final.

**Not traceable to a report, left with a label**

- The split of the 39 fixed-sample cells and the three campaign counts in section 3 come from the checker's archived output, not from its written report.
- The coin and 1/40 kernel columns of the section 3 table and the 37.0 mean launches of the no-price variant are means I recomputed from `apex_kernel.json`; the reports print only differences to K10.

**Not done**

- I did not run the unit tests or any receipt command; I only checked that the test paths collect and that the flags and printed messages match the code.
- I did not open the prototype's scratch outputs; section 5 was checked against the two prototype reports only.

## Changes

- **Section 1, statement 4**
  - was: K10 above the kernel's upper bound in 10 of 10 cells, by 2.15 and 1.73 points; no mention of how many are supported
  - now: Adds: these are averages; K10's simultaneous lower limit is above the bound in 9 of 10; the tenth margin is 0.012 points
  - source: verify-limits-kernel.md, hard-spot section
- **Section 1, statement 5**
  - was: "Against a K10 held to the same error"; no caveat on the comparators
  - now: "held to 2.5% at the exact margin"; counts are by K10's simultaneous lower limit over panel designs; adds "None of these comparators is a valid procedure"
  - source: verify-review-numbers.md; apex_limits.json margin block (10 of 10, 7 of 14 recomputed)
- **Section 1, statement 6**
  - was: "The one prototype that stayed under budget"; four ideas "gained nothing"
  - now: "The one configuration re-priced until all 1,084 settings were under budget (R4)"; adds at least 7 historical settings more than one point below K10; table stakes and mixture gained little or nothing, round-sum variance did worse, lighter prior lost a point
  - source: verify-prototype.md (H and R3 also had 0 cells over budget; H +0.24/+0.17/−0.55; A_round +2.67 against +3.29; prior 29.41 to 28.41)
- **Section 1, paragraph after the six statements**
  - was: "Statement 1 and the upper bound in statement 4 are proofs, computed numerically and recomputed independently"
  - now: Statement 1 is recomputed independently in all 72 cells. The statement-4 upper bound is from the checker's code; the receipt brackets 2 of the 10 cells and agrees. Neither encloses floating point
  - source: apex_kernel.json (12 bracketed cells, all an-tool; 2 are 200-task 0.75m); verify-limits-kernel.md
- **Section 3, K10 exact-margin table and note**
  - was: slack_stop 100-task PASS mean 1.41%; "The 200-task rows follow by construction"
  - now: 1.42%, with a note that the exact value is 1.415%; only the 200-task PASS row follows by construction
  - source: apex_limits.json (11,886 of 840,000); verify-limits-any-test.md; BLOCK row is 3 of 10, so not by construction
- **Section 3, simulated attainment**
  - was: No campaign counts for three rows; only the likelihood-weight false rate
  - now: Adds 160,000 and 100,000 campaign counts, and the direct null-draw false rate 1.42 ± 0.03% on 120,000 draws
  - source: verify-limits-any-test.md; sim_clinc.log, sim_antool.log, sim_oatool_*.log in scratch-src.tar.gz
- **Section 3, caveat 3 (fixed-sample frontier)**
  - was: 39 of 72 with no split; "On BLOCK cells K10 is conservative"
  - now: 39 = 16 of 28 PASS cells at 100 tasks, all 20 PASS cells at 200 tasks, 3 of 10 BLOCK cells at 200 tasks; conservative on BLOCK cells at 100 tasks only; states the split was recomputed for this report
  - source: verify-limits-any-test/fixed10.json in the archive, combined with k10_lower from apex_limits.json (39 and 21 confirmed)
- **Section 4, status of the numbers**
  - was: "The largest deviation, pooled over 8 million campaigns in one cell, is −1.80 standard errors"
  - now: Lists all five z-scores (−1.42, −0.04, +0.22, +1.42, −2.28), says the −2.28 cell is where the first agent saw −2.7, then the pooled −1.80 (0.027 points low)
  - source: verify-limits-kernel.md
- **Section 4, paragraph after the variants table**
  - was: "On 15 cells, 116 of these figures lie inside the checker's brackets"
  - now: Names the variants bracketed (coin, looks, equal cost, initial wealth, forced 9 and 10, no price) and says all 116 lie inside
  - source: verify-limits-kernel.md
- **Section 4, hard-spot bullets**
  - was: No statement of who computed the bounds
  - now: Bounds are the checker's; the receipt has its own bracket for the two an-tool cells, agreeing to 1e-5
  - source: apex_kernel.json brackets against verify-limits-kernel/bracket_32_nb200.json in the archive
- **Section 5, surrogate program**
  - was: "stakes and stopping optimised jointly" with no qualifier
  - now: Adds: each direction is solved as its own program; the joint two-sided program was not solved
  - source: work-prototype.md section 10; verify-prototype.md
- **Section 5, historical damage**
  - was: 25 of 144 and 5 of 144 with no sample size
  - now: Adds "on the checker's 4,000-campaign run" and that the loss is concentrated on persistent-loss settings at 100:2
  - source: verify-prototype.md
- **Section 5, budget bullet**
  - was: "No setting exceeds 19.75 mean launches"
  - now: The 28 most expensive settings re-drawn at 20,000 campaigns are all below 19.75; one had shown 19.91 ± 0.13 on 4,000
  - source: verify-prototype.md
- **Section 5, new bullet and error-rate bullet**
  - was: Synthetic gain shown without cost; shared-round maxima given without comparison to the bounds
  - now: Synthetic +1.57 comes with 0.54 more launches (16.37 against 15.83); three of the four shared-round maxima are above the nominal 1.39% and 2.00%, each a maximum over 40 settings, no breach shown
  - source: verify-prototype.md
- **Section 6, opening and contributions table**
  - was: "Four contributions are supported"; "K10's own excess error at the exact margin"
  - now: Three are supported by the reports; the discovery launch is sized by first-order arithmetic. Row reads "excess error over 2.5%"
  - source: No report isolates the discovery launch; verify-review-numbers.md matches to 2.5%
- **Section 6, comparator table introduction**
  - was: No note on which draws the plain-K10 column uses
  - now: All columns are on the checker's draws, so they differ slightly from the scored-pack gaps (−1.80 against −1.89, and so on)
  - source: verify-review-numbers.md
- **Section 6, new bullet after the comparator bullets**
  - was: Absent
  - now: Shared rounds: three whole-round 200:2 settings in the scored pack have slack_stop estimates above the 200-task bounds (1.497%, 1.405%, 2.098%); the checker's redraw gives 1.49 to 1.50% and 2.22 to 2.23%; not a breach
  - source: verify-review-design-eng.md correction 3; verify-review-numbers.md
- **Section 6, the 200-task bounds**
  - was: "The comparator moves about 5.3 points"
  - now: "moves 5.35 points"
  - source: Arithmetic on −4.80 and +0.55 from verify-review-numbers.md
- **Section 7, intro and first two bullets**
  - was: Standard errors unattributed; no count of outside alternatives where ARCI leads; "Laws not built around k"
  - now: Standard errors are the receipt's; ARCI ahead in 15 of 20 outside alternatives, behind in 3; heading "Laws not aimed at k"; adds 3k/4 swap at 22.21 launches and that the −31.7 deficit occurs at 17.57 launches
  - source: apex_review_design.json; verify-review-design-eng.md (two of the six laws use k/2 and 3k/4)
- **Section 7, cause bullet**
  - was: Panel identified in 95.7% of campaigns at 200 tasks
  - now: Adds 51.0% at 100 tasks
  - source: work-review-design-eng.md; confirmed by its check
- **Section 7, implication 1**
  - was: "Without swaps section 4 suggests it is small"; the lead with swaps "rests on" the forecaster
  - now: Section 4 gives one indication with the law known; that is not a measurement for a policy that must learn the law; the lead "was won with" the present forecaster
  - source: No report measures a size-free forecaster
- **Section 7, implication 3**
  - was: Hard-cap argument, with its label at the end
  - now: Opens by saying the argument is made in this report; wording tightened; points to section 4 for 18.09% and 20.19%
  - source: Writer's own reasoning; figures from apex_kernel.json
- **Section 8, closing paragraph and trade-offs**
  - was: "failed the historical guard"; stopping refit "Measured: +0.86"; a hard cap "would cost the law-knowing kernel 11 points"; ideas "gained nothing"
  - now: "on tuning draws, put at least 7 historical settings more than one point below K10"; refit "Not built or measured. Nearest measurement, R4"; hard cap costs 12 to 14 points; ideas "gained little or lost"
  - source: verify-prototype.md; 32.24 − 20.19 and 32.24 − 18.09 from apex_kernel.json
- **What was not verified**
  - was: No mention that kernel upper bounds are single-source, that the receipt's matched section was not re-executed, or of figures taken from the JSON and archive
  - now: Adds all three, including the coin and 1/40 kernel columns, the 37.0 launches, the split of the 39 cells and the three campaign counts
  - source: verify-limits-kernel.md; verify-review-numbers.md residual caveats
- **How to reproduce**
  - was: The `--only matched` command was presented as the source of section 6; three checker scripts named for section 3
  - now: Comment says the command reproduces the first agent's 60,000-campaign calibration and the corrected table needs the checker's script; adds `sim_check.py` and `altnull.py`
  - source: verify-review-numbers.md; archive listing
