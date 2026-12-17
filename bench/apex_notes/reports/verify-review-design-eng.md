## Verdict: the audit holds; I could not refute any key claim

Every headline number reproduced with my own code and seeds. Six statements need correction, none of which changes a conclusion. One finding is stronger than reported: the budget also breaks on laws that were not built around the swap size.

### What I re-ran
All scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-review-design-eng/`.

| Check | Result |
|---|---|
| `python -B -m bench.apex_review_design --out NEW.json` (validator) | 2m25s, byte-identical to the stored receipt (`2e15a473…`) |
| `--only lock,source,packs` in the project environment (no NumPy) | runs, sections equal the stored ones |
| `--quick` | 5.9 s |
| `tests/unit/apex_review/test_design.py` | 15 passed (validator); 10 passed, 5 skipped (project) |
| ruff format, ruff check, basedpyright | clean |
| Full suite, project environment | **2 failed, 8,847 passed, 180 skipped**, 2,747 s |
| Handoff's validator selection | 301 passed, 1 failed (`test_reconstruct_both_phases`) |
| `bench.v8_native` | exit 0, 166 passed, 181 s |
| Small-suite archive regeneration | 57 s, manifest `d43e9f34…`, directory identical to the first agent's; `--small-guard` exit 0 |
| Frozen files | 99 listed, 0 hash mismatches, diff against main empty |
| `arci check-change --rule X` for seven unreleased names | exit 3 each; `arci plan change --rule X` also exit 3 |

The suite differs from the reported 4 failed / 8,835 / 175 only by the 15 new `test_design.py` tests and two `test_resim.py` tests fixed since. The two remaining failures are the `fx3_late_signal` pair. They pass against `origin/main` sources (4 passed) and fail here because `return code` moved from `check_change` (main `change.py:1375`) into `_launch_campaign` (`:1588`). The test has no platform skip, so the reported inference that Linux CI would be red is sound.

### Generalization test, recomputed independently
`vsim.py` uses its own generator (separate round and orientation draws, per-campaign loops, float thinning) and the domain `apex-review/1/verify-design-eng`. 20,000 campaigns per setting, 56 settings.

- **Agreement.** I compared the first 24 of the 28 half-margin gaps by z-score: all within 2.3 SE of the receipt, two beyond 2 SE. The last four (an-tool 200:3) match within 0.9 points.
- **Fast path.** The scalar `State` replay matched the fast path on 8,400 of 8,400 campaigns, so the over-budget means are not a fast-path artefact.
- **K10.** The agentstats reference matched `night_k10.score` on 1,680 of 1,680.

| Setting at loss 0.5m | Receipt: gap, mean launches | Mine: gap, mean launches, share above 20 |
|---|---|---|
| an-tool 100:2, swap k/2 | +27.55, 25.34 | +27.49, 25.35, 65% |
| an-tool 100:2, flips | +15.21, 24.12 | +15.02, 24.31, 58% |
| an-tool 100:2, random tasks and flips | +15.14, 24.17 | +15.52, 24.18, 57% |
| oa-tool 200:3, swap k/2 | +11.60, 24.09 | +10.87, 24.01, 60% |
| oa-tool 200:3, flips | +15.68, 30.03 | +15.78, 30.03, 83% |
| oa-tool 200:3, random tasks and flips | +16.04, 30.10 | +16.61, 30.10, 83% |
| an-tool 200:3, swap k/2 | −9.00, 17.34 | −8.97, 17.43 |
| an-tool 200:3, flips | −21.83, 17.87 | −20.95, 17.82 |
| an-tool 200:3, random tasks and flips | −21.40, 17.84 | −21.03, 17.82 |

At loss exactly m, my largest ARCI error is 59% of its limit (receipt: 68%) and the largest outside-family mean is 19.52 launches (receipt: 19.5). No violation was observed; that is evidence of no breach at 20,000 draws, not proof.

### Stronger than reported: untargeted laws also break the budget
`extra.py` ran six laws of my own at 10,000 campaigns each, loss 0.5m, taskwise. Eight of 24 settings have a mean above 20 launches, seven by more than 3 SE.

| Law | an-tool 100:2 | oa-tool 200:3 | an-tool 200:3 |
|---|---|---|---|
| Concentrated loss (θn always-pass tasks fail, no swap) | **23.15** launches | **21.08** | 12.95 |
| k/2 never-pass tasks gain, then thinning | **21.79** | **29.48** | 17.57; ARCI 41.4% vs K10 73.0% (**−31.7**) |
| One swap pair | **25.74** | **20.82** | 17.69 |
| 3k/4 swap | 20.25 (2.8 SE) | **22.21** | 18.50 |

A handful of tasks that simply break is an ordinary regression, and it costs 23 launches on an-tool 100:2. The worst deficit is −31.7 points, not −21.8. The report's caveat that its laws "target k" therefore understates the problem.

### Co-adaptation and pack arithmetic
- **Roster.** 1,084 of 1,084 settings shared, 432 of 432 alternatives in training, 0 parameter differences.
- **Lock.** 6,224 integers per design, 24,896 in total; nonzero corrections 1,546 / 1,529 / 1,367 / 1,353; closed cutoffs 456 / 544 / 718 / 891; pass-rate blocks 232 / 232 / 224 / 222; regime blocks 515 / 485 / 438 / 424.
- **Source lines.** Every cited file:line I checked is correct, including all seven swap-size lines in `slack_stop_model.py`.
- **Panel naming.** My own code gives 78.6 / 86.3 / 95.8% at 200 tasks and 44.6 / 47.6 / 51.1% at 100 tasks (receipt: 78.4 / 86.1 / 95.7 and 44.5 / 47.5 / 51.0). With the second bin: 91.2 / 97.2 / 99.4 and 58.9 / 74.2 / 85.2.
- **Packs.** `packs.py` rebuilds all 288 stored lower bounds within 1e-12. Pooled gaps: +3.4551 development, +3.4774 scored (net 901,347); +9.9484 with swaps, −2.9936 without; −5.022 at 0.75m.
- **Missed setting.** 1,266 vs 1,372 of 20,000, then 17,770 vs 20,496 of 300,000. Half-width 0.348, clearing estimate −0.652, predicted miss 33.0% (43% at the tolerance).
- **Sample sizes and rule.** 1,307,389 / 199,345 / 577,845 / 704,183 and 2,043,475 / 5,923,474 / 7,218,569 all reproduce. So do the counts 3 / 6 / 22 below the limit and 55 / 58 within reach, with the same six settings.
- **Platform digests.** 1,349 float fields differ, largest 6.04e-14, split 830 / 346 / 173 by field; 726,784 integers are equal. I did not separately confirm the 466 / 883 split by pack.

### Corrections
1. **"These 75 never run in CI."** It is 74. `tests/unit/logs/test_oracle_scipy.py` runs in the `oracle / SciPy` job (`ci.yml:124-153`).
2. **"The scored pack shows 3.24% taskwise."** That figure is the 100:3 an-tool setting. The 100:2 setting that matches the 642 of 20,000 is 3.057% in the pack, and my fresh estimate is 3.04%. K10 above 2.5% still stands: 52 of the 376 boundary direction-rates in the scored pack exceed it, up to 3.81%.
3. **"ARCI is at most 1.6%, held to 1.39% at 200 tasks."** True for taskwise settings only (largest 1.592%). In whole-round settings, where the guarantee does not apply, three 200:2 point estimates sit above their limits: PASS 1.497% against 1.389% (z = 2.3), BLOCK 2.098% against 2.0% (z = 1.7), PASS 1.405% (z = 0.3). The 100-task maximum there is 2.17%.
4. **"Three settings have a true gap at or below −0.45."** These are estimates. The third is −0.455 with a standard error near 0.012, so it is not resolved from −0.45. The conclusion that the incumbent fails criterion 3 at 100:2 and 200:3 rests on the other two and stands.
5. **"Rules reachable only through private code."** True for running a rule. But released modules import the research code at load: `arci.outcomes` imports `arci.change_tuned`, and `arci check-change --example` loads 6 of the 11 research modules.
6. **Native receipt hash.** `35cea8af…` is not reproducible because the receipt contains a timestamp; mine is `33cdc836…`. The case digest `f47eea6e…` and every other field are identical.

### Not verified
- The 0.75m swap-free subgroup was recomputed (−5.02), but the other per-subgroup figures of the handoff were not.
- Panel-naming accuracy under whole-round bootstrap ("within 2 points").
- The count of 5 of 104 settings shifting by more than 2 SE.
- That a shallow clone actually fails to load the panels, and that CI is red; both are inferred from the files.
- I did not refit the lock or re-simulate the 99.6M draws.

## Findings

- **Claim:** The stated reproduction commands run; the full command reproduces bench/apex_review_design.json byte for byte; 15 tests pass in the validator environment, 10 pass and 5 skip in the project environment; lint and types are clean.
  **Verdict:** confirmed
  Full run took 2m25s and cmp reports identical (sha256 2e15a473...). The pack-only run works without NumPy and its three sections equal the stored ones. --quick took 5.9 s. Tests: 15 passed in 10.8 s (validator), 10 passed and 5 skipped (project). ruff format, ruff check and basedpyright report nothing. Only nit: pack-only is 2.2 s CPU here, not about 1 s.

- **Claim:** The policy was trained on exactly the 1,084 scored laws: 432 of 432 scored alternatives are in the training roster with no law-parameter differences; the refit gave 11,200 draws to 8 named 100:2 settings including the one that later missed the guard.
  **Verdict:** confirmed
  Calling bench.slack_stop_draw.plan myself gives 1,084 of 1,084 shared keys, 432 of 432 alternatives and 0 differences over swap_pairs, thinning, loss, target and expected_disagreement. Refit rows (0, 6, 24, 26, 28, 36, 29, 31) at 100:2 include transfer/oa-tool-from201/100/2/identical. Campaign totals 189,020 / 352,350 / 277,150 (fit), 195,120 (check), 350,250 and 216,650 (refit), and 14,480 / 10,720 (survey, sizes 110 and 80) all check arithmetically.

- **Claim:** Each design stores 6,224 integers (24,896 in total, 5,795 nonzero corrections); nonzero corrections 1,546 / 1,529 / 1,367 / 1,353; closed cutoffs 456 / 544 / 718 / 891; pass-rate blocks 232 / 232 / 224 / 222; swap-regime blocks 515 / 485 / 438 / 424.
  **Verdict:** confirmed
  Recounted directly from bench/slack_stop_lock.json. The pass-rate blocks are 2, 16, 21, 27, 36. The regime blocks are 0 to 12 and 17, the 14 blocks that use the cohort term.

- **Claim:** The benchmark swap size k = 2mn/100 is hard-coded in bench/slack_stop_model.py at lines 67, 72, 74, 82, 126, 128, 129, and the benchmark uses the same size at night_stress.py:69, v21_worlds.py:37, centered_worlds.py:86.
  **Verdict:** confirmed
  All lines read and match. A search of slack_stop_model, slack_stop_state, slack_stop_paths and edge_stop_features found no further k expression. Lines 81 and 86 of the model scale thresholds with m and n but not with k.

- **Claim:** The pass-rate feature bins separate the panels: feature values 78 / 84 / 77 / 80 / 77 / 84 / 78 at 100 tasks and 77 / 83 / 78 / 82 / 87 at 200; naming accuracy 78.4 / 86.1 / 95.7% at 200 tasks and 44.5 / 47.5 / 51.0% at 100 tasks; with the second bin 91.2 / 97.0 / 99.4% and 58.6 / 74.2 / 85.3%.
  **Verdict:** confirmed
  Panel rates recomputed: 78.78, 84.73, 77.28, 80.05, 77.66, 84.91, 78.00 and 77.48, 83.29, 78.34, 82.58, 87.22. My own code with 10,000 campaigns per panel and my own seeds gives 78.6 / 86.3 / 95.8 and 44.6 / 47.6 / 51.1; with the second bin 91.2 / 97.2 / 99.4 and 58.9 / 74.2 / 85.2. oa-tool at 100 tasks is below 79 in 66% of campaigns at look 16. Label nit: the second bin is the baseline-noise bin of block 27 (edge_stop_features.py:147); the feature the source calls volatile is block 16. The whole-round variant was not checked.

- **Claim:** K10 outputs enter fitting only in bench/slack_stop_calibrate.py (lines 14, 76, 109, 118, 120, 124, 146, 151, 153), for 100:2 and 200:3 and 11 blocks.
  **Verdict:** confirmed
  Lines verified. The draw, search, train and fit modules do not name K10, and slack_stop_fit.start takes no K10 input. Unstated nuance: the feature definitions and bin cuts are inherited from edge_stop_features, whose own study fitted against K10 correctness (edge_stop_fit.py:55 and :130).

- **Claim:** Outside the training family the 20-launch mean breaks in 6 of 40 settings (24.1 to 30.1 launches, 57 to 83% of campaigns above 20) and leads become deficits (an-tool 200:3: -9.0 for a half-size swap, -21.8 and -21.4 for flips).
  **Verdict:** confirmed
  Independent generator and seeds (domain apex-review/1/verify-design-eng), 20,000 per setting. Over-budget means: 25.35, 24.31, 24.18, 24.01, 30.03, 30.10 with 65, 58, 57, 60, 83, 83% above 20. Deficits: -8.97, -20.95, -21.03. The first 24 of the 28 half-margin gaps are all within 2.3 SE of the receipt; the last four match within 0.9 points. Scalar replay matched the fast path on 8,400 of 8,400 campaigns and the agentstats reference matched night_k10 on 1,680 of 1,680. My extra untargeted laws break the budget too (8 of 24 settings; worst deficit -31.7 points).

- **Claim:** Validity holds on the outside laws at loss exactly m: no ARCI directional error exceeds 68% of its allowance and the largest outside-family mean is 19.5 launches.
  **Verdict:** confirmed
  Mine: largest share of limit 0.59, largest outside-family mean 19.52. This is absence of an observed breach at 20,000 draws per setting, not a proof. The laws do satisfy the conditions: flips are independent across tasks and the mean loss is exactly m (measured 1.99 to 2.01 and 2.99 to 3.01 points).

- **Claim:** K10's false PASS at the margin reaches 3.21% (642 of 20,000; the scored pack shows 3.24% taskwise). ARCI is at most 1.6% and is held to 1.39% at 200 tasks.
  **Verdict:** corrected
  The 3.24% is the 100:3 an-tool setting. The matching 100:2 setting is 3.057% in the pack (1,834 of 60,000) and 3.04% in my fresh run. K10 above nominal stands: 52 of 376 boundary direction-rates in the scored pack exceed 2.5%, up to 3.81%. 'At most 1.6%' holds for taskwise settings only (1.592%). In whole-round settings, outside the guarantee, three 200:2 point estimates exceed their limits: PASS 1.497% vs 1.389% (z = 2.3), BLOCK 2.098% vs 2.0% (z = 1.7), PASS 1.405% (z = 0.3); the 100-task maximum is 2.17%.

- **Claim:** All 288 historical contrasts rebuild from the decision tables; pooled gaps +3.4551 (development) and +3.4774 (scored), +9.9484 with swaps, -2.9936 without; the lead vanishes at a 23.13% swap share; scored minus development has mean -0.011 and SD 0.177 against 0.182 predicted.
  **Verdict:** confirmed
  My own script reproduces every stored lower bound within 1e-12, net 901,347 of 25,920,000, the three subgroup gaps, -5.022 at 0.75m, 23.13%, and -0.011 / 0.177 / 0.182. Development SE mean 0.136 and largest 0.344; largest scored half-width 0.465. The count of 5 of 104 settings beyond 2 SE was not recomputed.

- **Claim:** The missed setting: development -0.530 +/- 0.257 (1,266 vs 1,372), scored -0.909 +/- 0.065 (17,770 vs 20,496), half-width 0.348, clearing estimate -0.652; the -0.60 tolerance sat 0.052 points (0.20 SE) above it; predicted miss 33%, 42% at the tolerance; the operating curve; no candidate was safe; the deficit recurs in all five scored packs.
  **Verdict:** confirmed
  All reproduced: 0.3478, -0.6522, 0.0522 (0.203 SE), 0.273 SE inside the tolerance, shift -1.43 SE, 33.0% and 43.0%. The six operating-curve rows match to rounding. Candidates on that setting: combined_policy -0.495 +/- 0.266, slack_predict -3.275, slack_stake -7.595. Earlier packs: -3.400, -1.102, -0.410, -0.479, -0.909 with stored lowers -4.115, -1.813, -0.780, -0.998, -1.256. The tolerance is a soft term in the fourth priority slot with exchange rate 1.3 (slack_select.py:49-50 and 63-70). The 33% rests on a normal approximation and flat prior, as the report says.

- **Claim:** Development sample needed: 1,307,389 / 199,345 / 577,845 / 704,183 for the missed setting and 2,043,475 / 5,923,474 / 7,218,569 for the most variable one; a lower-bound rule above -0.45 leaves 3, 6 or 22 settings below the limit and 55 or 58 within reach; by the scored pack three settings have a true gap at or below -0.45.
  **Verdict:** corrected
  Every count and sample size reproduces exactly, including the same six settings, the -0.360 floor of the registered bound, and 16 settings whose clearing estimate lies above -0.60 (range -0.980 to -0.533). Correction: 'true gap' should read 'scored estimate'. The third setting, transfer/oa-tool-from201/200/3/identical, is -0.455 with SE near 0.012 and is not resolved from -0.45. The first two (-0.909, -0.521) are, so the conclusion about criterion 3 at 100:2 and 200:3 stands.

- **Claim:** Full suite in the project environment: 8,835 passed, 4 failed, 175 skipped; two failures are regressions of fx3_late_signal that pass on main, caused by 'return code' moving into _launch_campaign; 75 tracked tests in 25 files skip for missing numerics.
  **Verdict:** confirmed
  My run: 2 failed, 8,847 passed, 180 skipped in 2,747 s. The difference is exactly the 15 tests of test_design.py (10 pass, 5 skip) and two test_resim tests fixed since. Both remaining failures are the fx3_late_signal pair. Against origin/main sources all 4 variants pass. Lines 1375 (main) and 1588 (branch) verified; the test file is unchanged and has no platform skip. The table of 75 tracked skips in 25 files equals the receipt exactly.

- **Claim:** CI has no validator job, so the 75 numeric tests never run there.
  **Verdict:** corrected
  74, not 75. The 'oracle / SciPy' job (ci.yml:124-153) installs constraints/oracle.txt and runs tests/unit/logs/test_oracle_scipy.py, failing if it is skipped. The other 74 never run in CI. The check job does check out at depth 1 (no fetch-depth at ci.yml:58).

- **Claim:** The handoff's validator selection gives 301 passed, 1 failed (test_reconstruct_both_phases, the zlib string).
  **Verdict:** confirmed
  Re-run: 1 failed, 301 passed in 54.6 s, same test and same error ('use the registered isolated validator').

- **Claim:** bench.v8_native on Linux: exit 0, 166 passed, 0 skipped, 179 s, receipt 35cea8af...
  **Verdict:** corrected
  Re-run: exit 0, 166 passed, 181 s, platform linux, case digest f47eea6e... identical, and every field equal except time_utc. The receipt file hash is therefore not reproducible (mine is 33cdc836...); the receipt records it as if it were an identity.

- **Claim:** The small-suite archive is absent and unhashed in the repository; the TUNED.md command regenerates it (44 scenarios, 22,000 draws, manifest d43e9f34...); --small-guard exits 0; the check on a regenerated archive is circular; suite_gate.py and suite_stats.py are byte-identical to main.
  **Verdict:** confirmed
  Regenerated in 57 s with the same manifest hash, and the directory is identical to the first agent's. The check exits 0 in 6 s. Circularity confirmed by reading registration_check.py:30-46: it re-evaluates with bench.tuned.policies.evaluate and compares with answers the same function wrote. runs/ is gitignored and the digest appears nowhere outside the review files. The two kernels show no diff against main. A non-circular check is not possible from the repository: main has no bench/tuned, and bench.tuned.policies imports arci.change_tuned.

- **Claim:** The wheel ships 11 new research modules (3,889 lines) and 5 changed released modules; the CLI and check_change refuse every unreleased rule with exit 3; the rules are reachable only through private _launch_campaign and bench.research.
  **Verdict:** corrected
  Module list, line counts (sum 3,889) and the five changed modules are right. CLI exit 3 confirmed for tuned, bellman, sparse, centered, centered-v2, slack, apex; arci plan change --rule X also exits 3; check_change refuses at change.py:1485. Correction: released code imports the research modules at load. arci.outcomes imports arci.change_tuned (which pulls bellman, centered, centered_v2, sparse), and arci check-change --example ends with 6 of the 11 research modules in sys.modules. Dispatch is closed; import-time exposure is not.

- **Claim:** No file in FROZEN.sha256 differs from main: 99 listed, 0 hash mismatches, empty git diff.
  **Verdict:** confirmed
  sha256sum -c FROZEN.sha256 reports all 99 OK. git diff --stat origin/main...HEAD over the listed files is empty, as is the two-dot diff.

- **Claim:** Report digests are platform-dependent: stock bench.slack_summary exits 1 on Linux; with zlib patched, 1,349 float fields differ (466 scored, 883 development) by at most 6.0e-14, all Clopper-Pearson quantities (830 / 346 / 173), with zero integer or paired-gap fields differing.
  **Verdict:** confirmed
  Stock exit 1 confirmed (zlib 1.4 here). My breakdown script finds 1,349 differing float fields of 147,141, largest 6.04e-14: wrong_upper 830, exact_binomial_tails 346, cost upper/lower/worst_cell_upper 173. All 726,784 integers are equal and no paired field differs. The 466 / 883 split by pack was not separately confirmed.

- **Claim:** Reproducibility gaps: fit artifacts under runs/slack_stop absent; the 100:2 stake profile is a literal with no command; panels live only on origin/study/gate-2 at commit 9b4f9a02; no pinned validator requirements; verification commands are PowerShell; user-facing strings point to bench.research, which the wheel does not ship.
  **Verdict:** confirmed
  runs/ is absent and ignored. slack_stop_train.py:151-154 holds the literal. The commit is contained only in remotes/origin/study/gate-2 and is not an ancestor of HEAD. constraints/ holds only the adapter and oracle files. SLACK_RESULTS.md uses PowerShell blocks. The wheel includes only src/arci (pyproject.toml:64-67), and plan_change.py sets prog to 'python -m bench.research plan change'. That a shallow clone actually fails to load the panels is inferred, not run.

- **Claim:** Unfavourable results were reported and nothing was tuned on evaluation draws.
  **Verdict:** confirmed
  The scratch prototype (proto_gen.py) and the earlier receipt version use the same seven laws the brief prescribed, and the earlier file holds the same results. Negative and null settings are in the table. The scored pack is only read for comparison. All seeds are under apex-review/1/design. I found no dropped law or setting.


## Other fields

```json
{
 "defects": "No defect invalidates a statistical claim. The outside-law generator implements the stated laws: my independent generator agrees on all 56 settings. No bet or feature uses current-round data in the audit code, the error levels used at 200 tasks are the right ones (1/72 and 1/50), and no seed of an earlier study is reused.\n\nMinor defects in `/home/user/agent-reliability-ci/bench/apex_review_design.py`:\n\n1. **Stale hand-copied section (lines 1225-1385).** `RECORDED` is not recomputed, and no test checks it against a log. The suite now gives 8,847 passed, 2 failed, 180 skipped, not the stored 8,835 / 4 / 175; `failed_in_other_review_files=2` is no longer true and the 55 new-file numeric skips are now 60.\n2. **Non-reproducible identity (line 1301).** `native.receipt_sha256` is the hash of a file that contains `time_utc`. Only `cases_sha256` is stable.\n3. **Sizes copied, not read (lines 880-881).** The refit sizes `(4000, 350, 600)` / `(2400, 350, 900)` and the row list `[0, 6, 24, 26, 28, 36, 29, 31]` are literals duplicated from `slack_stop_calibrate.capture`. The source section pins the row-list line, but not the sizes.\n4. **Constant presented as a result (line 579).** `exchange_rate=1.3` is hard-coded, and it is right only when a single setting is in shortfall.\n5. **Plug-in accuracy (lines 990-1004).** Naming accuracy takes the maximum over panels on the same draws it scores. The upward bias is negligible at 20,000 draws and at most 72 cells, but it is not stated.\n6. **Loose label.** The report calls the second bin \"volatility\". The code bins the baseline-noise feature (`NOISE` cuts, block 27, `edge_stop_features.py:147`); the feature the source names `volatile` is block 16 (`:136`). The computation matches block 27; only the name misleads.\n\nWording defects in the report:\n\n- \"(the scored pack shows 3.24% taskwise)\" sets a 100:3 rate beside a 100:2 count; the matching pack value is 3.057%.\n- \"three settings have a true gap at or below \u22120.45\" should say scored estimates; the third is within 0.4 SE of \u22120.45.\n- \"these 75 never run [in CI]\" should be 74.\n- \"ARCI is at most 1.6%\" holds for taskwise settings only.",
 "missed": "1. **The budget failure is not specific to laws built around k.** My six untargeted laws (`/tmp/claude-0/s/647859284058/scratchpad/apex/verify-review-design-eng/extra.py`, 10,000 campaigns per setting, loss 0.5m) put 8 of 24 settings above 20 launches, 7 by more than 3 SE:\n   - concentrated loss with no swap: 23.15 (an-tool 100:2), 21.08 (oa-tool 200:3);\n   - k/2 gains plus thinning: 21.79 and 29.48;\n   - one swap pair: 25.74 and 20.82;\n   - 3k/4 swap: 22.21 (and 20.25, marginal).\n\n   The worst deficit is an-tool 200:3 with k/2 gains: ARCI 41.4% against K10 73.0% (\u221231.7 points), worse than the reported \u221221.8.\n\n2. **Out-of-family leads are not at matched cost.** Where the mean breaks, ARCI's lead is bought with more launches: +27.6 points at 25.3 launches on an-tool 100:2, +15.7 at 30.0 on oa-tool 200:3, against K10's fixed 20. The report gives both numbers but does not say the comparison is unequal there.\n\n3. **Released code imports the research modules.** `src/arci/outcomes.py` imports `arci.change_tuned` at load, and `arci check-change --example` loads 6 of the 11 research modules. An import-time fault in research code would break released commands even though no research rule can be selected.\n\n4. **Whole-round boundary rates at 200 tasks.** In the scored pack, three 200:2 whole-round settings have ARCI point estimates above the 200-task limits (PASS 1.497% and 1.405% against 1.389%; BLOCK 2.098% against 2.0%). The guarantee does not cover shared rounds, so this is not a breach, but any \"matched error\" discussion should include it.\n\n5. **The inherited feature design.** The bin cuts and the 39-block structure come from `edge_stop_features.py`, whose own study fitted against K10 correctness (`edge_stop_fit.py:55`, `:130`). K10 information therefore reaches the policy through the feature design as well as through the calibrate step.\n\n6. **No non-circular small-suite check exists.** Beyond the circularity the report notes, main has no `bench/tuned` and `bench.tuned.policies` imports `arci.change_tuned`, so the archive cannot be generated from released code. The only protection is that the two kernels are byte-identical to main, and a new study should store a digest made from the released version.\n\n7. **The two failing tests have no platform skip.** `test_fx3_late_signal` is not skipped on any platform, so it fails on any Python where signals work.\n\n8. **Limits of the outside test.** It covers taskwise layouts only, with two panels at two designs. Whether the budget also breaks under whole-round or mixed resampling of the same laws was not measured by either of us."
}
```
