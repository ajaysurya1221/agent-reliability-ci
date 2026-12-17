# factcheck, second round

## overall

One figure in my scope is wrong and six wordings are imprecise; every other number I attacked recomputes to the printed digit.

**The wrong figure.** The coin paragraph says the deterministic verdict uses 65% of the error allowance where the guarantee applies. From the pack it is 68%. 65% is the 100-task maximum only, and it was copied from the first-round report, which had the same slip.

**Imprecise wordings.**
- The opening's third paragraph gives +3.40 without the qualifier section 5 attaches to it, does not label +2.11 as unregistered, and leaves out the limits study's low end (0.6 of 3.1 points).
- "Far below" for K10 on the synthetic settings has no number; it is at most 0.035% false PASS.
- "As the protocol expected" is attached to the 94-of-486 count. Amendment 2 expected only that the most expensive setting would exceed a mean of 20 launches.
- "About 5 points at equal budget" is the limits study's figure for 30 settings, set beside a 6-point figure for 180.
- The legend says every scored number is read from the results file unless marked. Four are unmarked pack recomputations (20 of 92, 2.30%, 68, 19.48); all four are correct.
- The wrong-direction sentence is numerically right but drops the with-swaps split the first round asked for; there the selected map is slightly above K10.

**First-round corrections.** All those in my scope were applied correctly, except two partial ones: the swap split of the wrong-direction rates, and the detail of where the coin's exceedances fall.

**What I checked and how.**
- Recomputed from the scored pack's integer counts with my own code: the section 2 additions, the error-matched paragraph and all 20 cells of its table, the 2.5% line, the coin table and its exceedances, and all 14 cells of the 1/40 table.
- Ran `bench/apex_notes/matched_per_direction.py`; its output is identical to the stored log. `bench.apex_summary --verify` exits 0.
- Per-setting lower bounds and cost bounds (256 supported leads, lower −12.51, 94 and 0 settings with a cost bound above 20) come from the repository's own statistics module applied to the pack.
- The three push times match GitHub's push record. With drand's genesis 1595431050 and 30-second period, the rounds were 29, 25, 28, 29 and 30 ahead of their pushes, and the precision and out-of-family runs started 73.4 and 76.1 minutes after their rounds.
- Section 1's selection claims match `apex_choice.json`, and the builder claims match `work-family2.md` and `verify-family2.md`.
- Sections 4's goals and all eight expectation rows match the protocol and Amendments 1 and 2.

The repository was not modified. The remote branch has one later commit (f87c18e9) that does not touch `bench/APEX_RESULTS.md`; I reviewed 877f558f as instructed.

Scripts and outputs are in /tmp/claude-0/s/647859284058/scratchpad/apex/factcheck2/numbers/ (look_pack.py, recompute.py, matched.py, bounds.py, extra.py, mpd.out).

checked_count: 152

## findings

### [wrong] 5. Supplements / Committed coin

**Claim:** using up to 86% of the allowance against 65% for the deterministic verdict

86% is right: the coin's worst ratio in guaranteed layouts is 0.8603 (synthetic/noise70/100/3/loss4/independent, PASS). The deterministic selected map's worst ratio over the same layouts (independent and taskwise, both sizes, both directions) is 0.6816, not 0.65: synthetic/noise70/200/3/loss4/independent, false PASS 568 of 60,000 = 0.947% against 1/72. Recomputed from the pack; the same value is in apex_results.json selected.boundary_rates.layouts.independent.200.PASS.ratio. 0.65 is the 100-task maximum only (0.6487, transfer/oa-tool-from401/100/2/uniform_m/taskwise, PASS 1.62% of 2.5%). The per-layout maxima are 0.62/0.62 and 0.68/0.66 (independent, 100 and 200 tasks, PASS/BLOCK) and 0.65/0.63 and 0.67/0.67 (taskwise). The figure was copied from the third first-round report ('worst 0.86 of the bound, against 0.65 for the deterministic verdict'), which had the same slip. The coin's own maximum at 200 tasks is 0.85.

**Fix:** "using up to 86% of the allowance against 68% for the deterministic verdict"

### [imprecise] Opening summary, paragraph 3

**Claim:** Part of that deficit is a difference in error rates. ... On the registered supplement the selected policy leads without swaps by 3.40 points. With each direction held to its own bound the lead is 2.11. With K10 held to 2.5% at 200 tasks, the selected policy still trails there by 1.45 (section 5).

Every figure is right from the pack: K10 worst false PASS 3.2467% (100:2) and 2.8367% (200:2); bounds 1/40 and 1/72; +3.4039; +2.1138; −1.4494 over the 90 no-swap settings at 200 tasks. The wording is one-sided in three ways. (1) +3.40 is given without the qualifier section 5 attaches to it: the registered line also cuts K10's false BLOCK to 0.95-1.63% and is 'harder on K10 than the contract is'. (2) +2.11 is an unregistered recomputation and the opening does not say so. (3) Both whole-set figures are leads; the only unfavourable figure is restricted to 200 tasks. The low end of the range is in section 5 only. APEX_LIMITS.md section 6: 'If each panel's K10 is held to exactly 2.5% on its own exact-margin cell, the gap is −2.54. ... So K10's excess error itself accounts for about 0.6 of the 3.1 points.' The first round also asked for 'above the bound in 20 of 92 such settings' in the opening; it went to section 5 only.

**Fix:** "**Part of that deficit is a difference in error rates; how much is not settled.** With independent task draws, plain K10 passes a regression at the exact margin up to 3.25% of the time at 100 tasks, where ARCI's contract allows 2.5%, and up to 2.84% at 200 tasks, where it allows 1.39%. It is above the bound in 20 of 92 such settings. No error-matched comparator is a valid procedure, and the answer depends on the comparator. On the registered supplement, which also tightens K10's BLOCK side beyond the contract, the selected policy leads without swaps by 3.40 points. With each direction held to its own bound (not registered) the lead is 2.11. With K10 held to 2.5% at 200 tasks, the selected policy still trails there by 1.45. The limits study, holding each panel to 2.5% separately, put K10's excess error at about 0.6 of the previous policy's 3.1-point deficit (section 5)."

### [imprecise] 5. Supplements / K10 held to the contract's error bounds

**Claim:** K10 was above that bound in 20 of 92 such settings, all of them replays of historical panels; on the synthetic settings it is far below.

20 of 92 is right from the pack. The 92 are 44 synthetic settings and 48 taskwise settings. All 20 are taskwise: 10 of 28 at 100 tasks and 10 of 20 at 200 tasks (14 transfer, 6 primary). 'Far below' has no number: on the 44 synthetic settings K10's worst false PASS is 0.035% (0.025% at 100 tasks, 0.035% at 200) and its worst false BLOCK is 0.053%, so K10 almost never decides there. 'Replays of historical panels' can be confused with the document's 'whole rounds replayed' layout, where the guarantee does not apply; these 20 are the taskwise layout, with tasks drawn independently from the panels. K10 is also above the 2.0% false BLOCK bound in 4 of the 42 settings at 200 tasks, all among the 20. This count is a pack recomputation and is not in apex_results.json.

**Fix:** "K10 was above that bound in 20 of 92 such settings (10 of 28 at 100 tasks and 10 of 20 at 200 tasks), all of them task-level resamples of historical panels; on the 44 synthetic settings its false PASS rate is at most 0.04%."

### [imprecise] 5. Supplements / 1/40 per direction at 200 tasks

**Claim:** It is not at equal cost: it uses 1.2 more launches on average and breaks the launch requirement in 94 of 486 settings, as the protocol expected.

The numbers are right from the pack: 19.5060 against 18.2982 launches on the 180 alternatives (+1.21); cost bound above 20 in 94 of 486 settings; observed mean above 20 in 68. 'As the protocol expected' overstates what was registered. Amendment 2 says only: 'The 1/40 sensitivity at 200 tasks is expected to exceed a mean of 20 launches at its most expensive setting (20.3 to 21.5 on tuning draws).' It expected a break at the peak setting (outcome 21.29, inside the range). It did not predict that about a fifth of the settings would break.

**Fix:** "... and breaks the launch requirement in 94 of 486 settings. Amendment 2 expected a break at its most expensive setting (20.3 to 21.5; outcome 21.29)."

### [imprecise] 5. Supplements / 1/40 per direction at 200 tasks

**Claim:** The limits study puts the effect of the stricter bounds at about 5 points at equal budget.

The figure is in APEX_LIMITS.md section 6: '| The 200-task bounds | About 5 points on the 30 cells at 200 tasks, by three measures | Firm [B] |' and 'Three measures agree for the 30 cells at 200 tasks. The comparator moves 5.35 points when K10 is run at the same nominal levels (−4.80 to +0.55). The kernel knowing the law gains 5.1 points at 1/40 (39.19 to 44.29%). The any-test ceiling gains 5.2 points (44.84 to 50.00%).' Two things are lost. The scope is the 30 no-swap settings with independent task draws at 200 tasks, while the document's 'about 6 points' is over all 180 alternatives at 200 tasks. And 'at equal budget' is the document's phrase, not the limits study's. On the same 30 settings the 1/40 line gains +5.98 points with 1.00 more launches (my recomputation from the pack), so the comparison still holds.

**Fix:** "The limits study puts the effect of the stricter bounds at about 5 points on the 30 no-swap settings with independent task draws at 200 tasks, by three measures that hold the budget fixed (5.1 to 5.35). On those 30 settings the 1/40 line gains 6.0 points with 1.0 more launches."

### [imprecise] Opening summary, legend

**Claim:** Every scored number in sections 2 to 5 is read from [the results file](apex_results.json) ... unless it is marked as a recomputation.

Four figures added in the revision are pack recomputations, are not in apex_results.json and are not marked. (1) '20 of 92 such settings'. (2) K10's worst false BLOCK '2.30% at 200 tasks'; the results file holds only the pooled taskwise maximum, 2.32%. (3) 'Settings with observed mean above 20 | 68'; unit_capital_200.cost has upper_over_20 but no count of means. (4) 'Largest mean cost, 486 settings ... 19.48'; the file's peak_mean is 19.56 over all 1,084. All four are correct: I recomputed 20, 2.295%, 68 and 19.4764 (primary/oa-tool/200/3/half_m/taskwise) from the pack.

**Fix:** Mark the four as recomputations from the scored pack, for example with a footnote under each table or sentence, or change the legend to "... is read from the results file or, where noted, recomputed from the scored pack's counts (20 of 92, 2.30%, 68 and 19.48 are such recomputations)".

### [imprecise] 2. Fresh head-to-head

**Claim:** It issued a wrong direction on 0.039%, the previous policy on 0.037% and K10 on 0.084%.

The pooled figures are right from the pack: 9,985, 9,669 and 21,754 of 25,920,000 (0.0385%, 0.0373%, 0.0839%). The first round also asked for the split by swap, and the revision added only the previous policy. With swaps the selected map's rate is above K10's: 0.0246% against 0.0232% (previous policy 0.0236%). The pooled advantage over K10 comes entirely from the no-swap half: 0.053% against 0.145%.

**Fix:** "It issued a wrong direction on 0.039%, the previous policy on 0.037% and K10 on 0.084%. Without swaps the rates are 0.053% and 0.145% for the selected map and K10; with swaps they are 0.025% and 0.023%."

### [confirmed] 5. Supplements / K10 held to the contract's error bounds

**Claim:** Per direction: the registered value on the PASS side, 1.96 on the BLOCK side at 100 tasks and the registered 2.5% value on the BLOCK side at 200 tasks (worst false BLOCK 1.95%); table of five rows by four columns (−1.28/+1.88/+1.11/+0.27; −3.25/+5.54/+3.52/+2.55; −2.10/+3.40/+2.11/+1.22; −1.13/+2.02/+1.25/+0.41; −3.80/+5.01/+2.97/+2.00)

All 20 cells recomputed with my own code from the pack: −1.2839, +1.8784, +1.1111, +0.2740; −3.2470, +5.5396, +3.5176, +2.5546; −2.1019, +3.4039, +2.1138, +1.2242; −1.1258, +2.0199, +1.2501, +0.4109; −3.8047, +5.0052, +2.9679, +2.0031. Setting counts are 126, 90, 216, 42 and 30. bench/apex_notes/matched_per_direction.py reproduces the stored log exactly. The construction is exact: in bench/apex_review_resim.decide, PASS depends only on the first critical value and BLOCK only on the second, and the two cannot both fire. Worst false BLOCK on the BLOCK side is 2.3183% and 2.285% at 100 tasks (plain K10) and 1.945% and 1.95% at 200 tasks. Two nuances. The 200-task BLOCK value (2.026, 2.021) was calibrated for a 2.5% false PASS rate, not for the 2.0% BLOCK bound; that it keeps 2.0% is read off the scored draws themselves. And at 200:2 the PASS side realised 1.395% against 1.389%, which the third caution states.

**Fix:** 

### [confirmed] 5. Supplements / K10 held to the contract's error bounds

**Claim:** worst false PASS 3.25%, 3.02%, 2.84%, 2.75%; worst false BLOCK 2.32% at 100 tasks and 2.30% at 200 tasks; selected map 1.62% and 0.95%; registered line lowers false BLOCK to between 0.95% and 1.63%; 2.5% line: trails by 1.45 (90 settings; previous 2.41) and 2.01 (30 settings); 1.395% against 1.389% and 2.505% against 2.5%; 'Most of the lead on the first two lines comes from the stricter bound at 200 tasks'

From the pack over the 92 exact-margin settings with independent task draws. Plain K10 false PASS: 3.2467, 3.0167, 2.8367, 2.7500. Plain K10 false BLOCK: 2.3183 (100 tasks) and 2.2950 (200 tasks; 1,377 of 60,000, above 2.0%). Selected map false PASS: 1.6217 and 0.9467. K10@contract false BLOCK: 1.5933, 1.6250, 0.9717, 0.9500. K10@2.5% line: −1.4494, previous −2.4125, taskwise −2.0113. Realised false PASS at 200:2: 1.395% on the contract line and 2.505% on the 2.5% line. The 200-task settings contribute 2.31 of the 3.40 (68%) and 1.47 of the 2.11 (69%).

**Fix:** 

### [confirmed] 5. Supplements / K10 held to the contract's error bounds, second caution

**Claim:** The limits study held each panel to 2.5% separately, which needs knowledge no procedure has. There K10's excess error accounted for about 0.6 of 3.1 points, and the previous policy stayed 2.5 points behind on the 72 independent no-swap settings.

APEX_LIMITS.md section 6, table row 'All 72': plain K10 −3.13, 'Each panel at 2.5%' −2.54. Text: 'If each panel's K10 is held to exactly 2.5% on its own exact-margin cell, the gap is −2.54. That procedure is not deployable and favours K10. With the worst-panel value it is −0.77. So K10's excess error itself accounts for about 0.6 of the 3.1 points.' Also: 'None of these comparators is a valid procedure.' One nuance the caution does not carry: those figures hold K10 to 2.5% at both sizes, not the contract's 1.39% at 200 tasks, and are for the previous policy on the limits study's own draws. They are therefore not directly comparable with the registered line.

**Fix:** Optional: add "(2.5% at both sizes, for the previous policy on that study's draws)".

### [confirmed] 5. Supplements / Committed coin

**Claim:** Coin table (12 cells); 'worth 0.86 points, and 0.80 without swaps'; 'no-swap gap to −0.01' at 100:3; '7 settings exceed a bound in at least one direction (12 setting-direction pairs), by up to 20%'; 'The deterministic verdict does so in 3 settings'

From the pack's coin sums. Credit 25.7882 / 27.7517 / 22.5805 / 34.9914; against K10 +5.1704 / −1.3022 / −0.4380 / −2.5122; against the deterministic verdict +0.8643 / +0.7996 / +0.8460 / +0.7348. 100:3 without swaps: −0.0073. Exceedances: 12 pairs in 7 distinct settings among the 96 shared-round exact-margin settings, worst ratio 1.1997, none in a guaranteed layout. The deterministic selected map has 5 pairs in 3 settings, all at 200 tasks with whole rounds replayed.

**Fix:** 

### [confirmed] 5. Supplements / 1/40 per direction at 200 tasks

**Claim:** Table: +9.99/+3.85; +2.72/−3.25; +17.26/+10.95; mean launches 19.51/18.30; largest mean cost 21.29/19.48; observed mean above 20 in 68/0; cost bound above 20 in 94/0; 'about 6 points'; 'worst 0.71 of the bound'; 'three settings with whole rounds replayed (five setting-direction pairs, by up to 13%)'

From the pack (apex_unit and apex legs, 486 settings at 200 tasks, 180 alternatives). Gaps +9.9902/+3.8529, +2.7224/−3.2470, +17.2579/+10.9528; differences 6.14, 5.97, 6.31. Launches 19.5060/18.2982. Largest observed mean 21.2920 (transfer/an-tool-from201/200/2/swap_near_above/taskwise) and 19.4764. Observed mean above 20 in 68 and 0 settings. Cost bound above 20 in 94 and 0 settings, using the repository's own statistics module; the registered capitals' largest bound on the 486 is 19.70, and 19.76 over all 1,084. Worst guaranteed-layout rate 0.708 of 1/40. Exceedances: 5 pairs in 3 settings, all with whole rounds replayed, worst 1.1273.

**Fix:** 

### [confirmed] Opening summary and 2. Fresh head-to-head (new sentences)

**Claim:** 'The largest mean cost bound is 19.76'; 'ahead in 161 of those 216 settings'; inconclusive 75.04% / 75.87% / 79.30%; 'led in 271 of the 432 settings, 256 of them with a positive lower bound. K10 led in 161, all without swaps. The largest deficit was 11.57 points (lower −12.51), at 200 tasks, 3 points and a loss of 0.75 × margin'; closest 288: +2.48 (lower +2.44), −1.70, +6.65; 'in every one of the 432 settings'

From the pack. Largest cost bound 19.7618. Inconclusive 75.0376%, 75.8693%, 79.2983% of 25,920,000. 271 leads, 161 losses, 0 ties; all 161 losses are no-swap settings. 256 per-setting lower bounds are above zero. Worst setting primary/an-tool/200/3/near_below/whole_round at −11.5683, lower −12.5119; near_below is the 0.75 × margin shape. Closest 288 (the four near-margin shapes): +2.4779, −1.6962, +6.6520; lower +2.4418 is from apex_results.json. The selected map has more correct decisions than the previous policy in 432 of 432 alternative settings, smallest margin +0.087 points.

**Fix:** 

### [confirmed] 1. What was tested (new bullets and selection notes)

**Claim:** 'one table edit per design after fitting, set about 20 hyperparameters by judgment and overrode its own selection script at 100 tasks and 3 points'; 'Criterion 3 passed by 0.012 points'; 'In three designs the selected candidate has the highest peak cost in its list, and in the fourth the second highest'; shift(5,14) +6.19 and −1.11 against +6.18 and −1.09; 'ranked second, 0.007 points behind'

work-family2.md section 3: 'On top of that: one table edit per design and about 20 hyperparameters set by judgment, not searched' and 'At 100:3 I overrode the script by hand.' verify-family2.md: the selection script 'picks "swap+45" at 100:3, so the hand override is as described'. apex_choice.json: criteria.guard −0.004383 against the limit −0.0045, a margin of 0.0117 points. Peaks: 100:2 plus(3,5) 19.557 (next 19.516); 100:3 plus(6,-12) 19.582 (next 19.572); 200:3 plus(8,-6) 19.502 (next 19.445); 200:2 plus(2,-3) 19.507, second to shift(6,16) at 19.567. candidates['100:3']: shift(5,14) stress 0.06188 and no_swap −0.01113; plus(6,-12) 0.06175 and −0.01088. ranking[1] differs only by that swap, with no_swap −0.020903 against −0.020831, a gap of 0.0073 points.

**Fix:** 

### [confirmed] 1. What was tested / Chronology

**Claim:** Pushed (UTC) 16 Dec 21:42:37, 22:11:32, 22:31:36; latest rounds 6734211, 6734269, 6734309; 'Each round was 25 to 30 rounds ahead of its push'; 'started 73 and 76 minutes after their rounds, once the scored pack was complete'

GitHub's activity record for the branch shows pushes ending at b4c5e568 at 21:42:37Z, f786e615 at 22:11:32Z and d15bd887 at 22:31:36Z. drand /info gives genesis_time 1595431050 and period 30. The latest rounds at those times are 6734211, 6734269 and 6734309, so the registered rounds were 29, 25, 28, 29 and 30 ahead (Amendment 1 requires at least 20). Rounds 6734338 and 6734339 were emitted at 22:46:00Z and 22:46:30Z; run-deep.log starts 23:59:21Z (73.4 minutes) and run-oof.log 00:02:36Z (76.1 minutes); run-scored.log ends 'done 2026-12-16T23:59:09Z'. The beacon's randomness for all five rounds matches the logs and packs, and SHA-256 of digest plus randomness equals the scored seed.

**Fix:** 

### [confirmed] 3. Requirements

**Claim:** 'The spot check redrew 14 settings and matched 1,320,000 replications exactly (log). A checker repeated it independently with the same result.'; 'It is ahead in 103 historical settings, level in 20 and behind in 21.'

bench/apex_notes/run-spot-check.log has 14 'Matched' lines, '1320000 replications matched', the two requirement flags and 'exit 0'. Its 14 labels are rows 24, 75, 252, 296, 376, 382, 485, 553, 554, 707, 774, 843, 871 and 1012 of the pack, the indices the first-round checker redrew, and their campaigns sum to 1,320,000. Against the previous policy the pack gives 103 ahead, 20 level and 21 behind; against K10, 111, 19 and 14.

**Fix:** 

### [confirmed] 4. Goals against outcomes

**Claim:** Goals table (seven rows, including 'at least −0.5; stretch 0' and 'at least level on average'); 'Three were met and four were missed'; eight expectation rows

All seven targets match the protocol's goals table. Outcomes from the pack: +4.27; −1.28; −4.10 and −2.39; −2.10; 144 of 144. Amendment 1's expectations are quoted correctly: '+4.0 to +4.6', '−1.9 to −2.4', 'Guard setting: about −0.2', 'All 144 ... expected to clear', 'about level at 100 tasks'. So are Amendment 2's: '−1.5, −1.1, −4.1 and −2.4', 'Criterion 3 may fail by a small amount at 100 tasks and 3 points', '20.3 to 21.5'. Outcomes: +4.306, −2.102, +0.230, 0 misses, +2.020 and +1.250, −1.49/−1.07/−4.10/−2.39, passed, 21.292.

**Fix:** 

## missing

- Section 2: with swaps the selected map issues slightly more wrong directions than K10 (0.0246% against 0.0232%); the pooled advantage comes from the no-swap half (0.053% against 0.145%). The first round asked for this split and the revision added only the previous policy's pooled rate.
- Opening, third paragraph: the low end of the error-matching range is absent. The limits study, holding each panel to 2.5%, attributes about 0.6 of 3.1 points to K10's excess error. With the contract value at 100 tasks and 2.5% at 200 tasks, the selected map's no-swap lead over all 216 is about +0.49 (unregistered recomputation, also found in the first round). The opening also does not say that +2.11 is unregistered or that +3.40 over-tightens K10's BLOCK side.
- Committed coin: 3 of the 12 exceedances are at 100 tasks with whole rounds replayed (transfer/clinc 100:2 and 100:3) and one is in the half-shared layout (primary/oa-tool/200/3, PASS). The deterministic verdict has none in either place. Its own count is 5 setting-direction pairs in 3 settings, and the denominator is 96 shared-round exact-margin settings. None of this is stated.
- K10 held to the contract's bounds: the selected map's worst false BLOCK rates in the same 92 settings (1.57% at 100 tasks, 1.35% at 200 tasks) are not given beside K10's 2.32% and 2.30%. K10 is above the 2.0% BLOCK bound in 4 of the 42 settings at 200 tasks.
- Per-direction line: the BLOCK value at 200 tasks is borrowed from the 2.5% false-PASS line, and its 1.95% is verified on the scored draws themselves, not calibrated on the selection draws. The paragraph says the line is unregistered but not this.
- 1/40 table: the largest cost bound of the 1/40 line is 21.52 (apex_results.json unit_capital_200.cost.peak_upper); the table gives only the observed 21.29 beside a row that counts cost bounds.
- Second caution: the limits study's 0.6-of-3.1 figure holds K10 to 2.5% at both task counts, not to 1.39% at 200 tasks, and is measured for the previous policy on that study's draws. The caution does not say that it is therefore not directly comparable with the registered line.


---

# factcheck, second round

## overall

Second-round fact-check of /home/user/agent-reliability-ci/bench/APEX_RESULTS.md (revision 877f558f; the file is unchanged at the current head f87c18e9). Scope: section 5 (precision run, out-of-family suite), sections 6 to 10 and the whole document for consistency.

**Result.** One wrong number, eleven imprecise statements, no unsupported claim, and no scored table cell wrong. Every out-of-family figure the revision added recomputes from bench/apex_oof.json.gz to the printed digit. Every first-round correction was applied; none was dropped silently.

**The wrong number.** Section 5 (committed coin) says the deterministic verdict uses up to 65% of the error allowance. It is 68%: 0.947% of the 1.389% bound at synthetic/noise70/200/3/loss4/independent, PASS. This sentence is new in the revision and the figure was copied from the first-round report. It understates the selected map's own use of the allowance.

**The imprecise statements that matter most.**
- Section 6: "+0.61 of +0.90" on the selection draws is +0.58 under a strict nearest-in-peak rule. "More than half" holds either way (64% or 67%), but the share is under half in two of the four designs.
- Section 6: "plus hand edits" overstates. The record shows one hand override, at 100 tasks and 3 points.
- Out-of-family item 3: "within 2 points of K10" is true only of group means. 26 of the 98 cells in those seven groups trail by more than 2 points, down to 14.7.
- Section 7: the four contributions overlap and do not add up, which the limits study says and the document does not. "Retirement alone does not look able to give much more" is a judgment and is not labelled as one.
- Legend: several recomputed figures are not marked as recomputations, and the unregistered 2.11 is unlabelled in the summary and section 7.

**Material omission.** The opening summary has no sentence on the out-of-family suite. A reader of the summary alone does not learn that K10 leads the registered summary by 1.08 points, that 2% missing outcomes stop ARCI from deciding, or that the launch mean fails in 29 of 236 cells.

**Reproduce block.** Every command exits 0.
- Oracle: exit 0 in 527 s, "Checked 6216 campaigns and 56217 rounds"; `cmp` against bench/apex_oracle.json exits 0. I wrote the receipt to the scratchpad, not /tmp, to avoid colliding with other checkers.
- `apex_eval check` for development, development2, scored and deep, `apex_select --verify`, `apex_oof check` and `apex_summary --verify`: all exit 0 and print the identities in the table.
- `apex_summary --verify --spot-check`: exit 0 in 233 s, 14 settings, "1320000 replications matched", identical to the stored log.
- `matched_per_direction.py`: exit 0, output identical to the stored log.
- Renderer: exit 0, output identical to apex_notes/results-tables.md (555 lines).

**Other checks.**
- `ruff format --check .`: exit 0, 1,421 files already formatted.
- `ruff check bench/apex_notes`: all checks passed.
- `basedpyright` on the two notes scripts: 0 errors, 0 warnings.
- `sha256sum -c FROZEN.sha256`: 99 OK, 0 non-OK.
- `git status --short`: empty before and after.
- All 17 distinct relative links resolve, including the protocol anchor.

**On the relayed question about pushing to main and releasing.** I did not push or release anything; that is outside this step. The document's own recommendation 1 is "Do not change the public release", and nothing I found argues against it.

Scripts and outputs are in /tmp/claude-0/s/647859284058/scratchpad/apex/factcheck2/claims/ (oof.py, oof2.py, scored.py, unit.py, dev.py, oracle.log, spot.log, matched.out, render.out).

checked_count: 168

## findings

### [wrong] 5. Supplements / Committed coin (whole-document check)

**Claim:** Its exact-margin rates stay inside the bounds in every layout that carries the guarantee, using up to 86% of the allowance against 65% for the deterministic verdict.

86% is right (coin worst ratio 0.8603, independent, 100 tasks, PASS). 65% is not the deterministic verdict's maximum. apex_results.json selected.boundary_rates.layouts gives, for the guaranteed layouts: independent 100 PASS 0.621, BLOCK 0.623; independent 200 PASS 0.682, BLOCK 0.664; taskwise 100 PASS 0.649, BLOCK 0.629; taskwise 200 PASS 0.674, BLOCK 0.674. The worst is 0.6816 (synthetic/noise70/200/3/loss4/independent, 0.947% against 1.389%), which I recomputed from the scored pack's counts. 65% is the taskwise 100-task PASS entry only. The figure was copied from the first-round report (third checker, section 9 finding: "against 0.65 for the deterministic verdict"). It understates the selected map's own use of the allowance by 3 points.

**Fix:** "... using up to 86% of the allowance against 68% for the deterministic verdict."

### [imprecise] 6. Unfavourable results

**Claim:** On the selection draws, unfitted shifts at about the same peak cost reached +0.61 of the selected map's +0.90.

Recomputed from bench/apex_development.json.gz (dev.py): gain without swaps over slack_stop, weighted 63/63/45/45.
- Selected map: +0.698, +0.996, +0.937, +1.014 by design, so +0.9008. This matches.
- Unfitted shift nearest in peak to the selected candidate: shift(2,6) +0.216 (peak 0.042 lower), shift(5,14) +0.971 (0.010 lower), shift(5,13) +0.691 (0.053 lower), shift(11,-8) +0.424 (0.057 lower). Weighted: +0.578.
- +0.61 (exactly +0.606) needs shift(6,16) at 200:2 (+0.823). Its peak is 19.567, which is 0.060 above the selected 19.507 and so is not the nearest in peak. It is the best unfitted shift in the lock.
"More than half" is fair either way: 64% (nearest in peak) or 67% (best shift). The tuning figure, +0.4 of +0.69, is 58% and matches Amendment 1 and verify-family2.md. "About the same peak cost" is fair: peaks are within 0.06 launches. The average hides the spread by design: 31% at 100:2, 97% at 100:3, 74% to 88% at 200:2 and 42% at 200:3. The unfitted share is under half in two of four designs.

**Fix:** "On the selection draws, the unfitted shift nearest in peak cost (within 0.06 launches) reached +0.58 of the selected map's +0.90; the best unfitted shift per design reached +0.61. By design the share runs from about a third (100 tasks, 2 points) to all of it (100 tasks, 3 points)."

### [imprecise] 6. Unfavourable results

**Claim:** The selected map is fitted in-family: 1,140 more integers per design plus hand edits

work-family2.md section 3D: the post-fit table edit was "chosen per design on the fitting stream with the deterministic rule (`sp_select.py`)", and "At 100:3 I overrode the script by hand". Line 100 adds "one table edit per design and about 20 hyperparameters set by judgment, not searched". verify-family2.md confirms that the script reproduces three designs and picks a different edit at 100:3. So there is one hand override, not hand edits in the plural. The bullet also omits the hyperparameters set by judgment and the two shift integers per design chosen on tuning and selection draws. Section 1 describes this correctly, so the two sections disagree in wording.

**Fix:** "... 1,140 more integers per design, plus one post-fit table edit per design (chosen by script on the fitting stream and overridden by hand at 100 tasks and 3 points), about 20 hyperparameters set by judgment and two shift integers per design, ..."

### [imprecise] 5. Supplements / Out-of-family suite, item 3

**Claim:** The other seven population-by-size groups of the loss curve are within 2 points of K10. Because of this group the loss curve reads +0.34 at 100 tasks and −8.08 at 200 tasks.

Recomputed from bench/apex_oof.json.gz (oof.py, oof2.py). Group means of selected minus K10: A +1.76 and −1.68, B +1.07 and −0.44, C at 100 tasks −1.82, D +0.36 and −1.37. All seven are within 2 points, but only as means over 14 cells each. Of the 98 alternative cells in those seven groups, 26 trail K10 by more than 2 points (worst −14.66 at loss_curve/D/200/2/3; −10.69 in A at 200 tasks) and 23 lead by more than 2. The sentence does not say "on average". +0.34 and −8.08 are right. But the 100-task figure is not caused by the C group at 200 tasks, and without that group the 200-task loss curve is still −1.16, negative in all three other populations.

**Fix:** "The other seven population-by-size groups of the loss curve are within 2 points of K10 on average, with single cells from −14.7 to +13.9. Because of this group the loss curve reads −8.08 at 200 tasks (−1.16 without it), against +0.34 at 100 tasks."

### [imprecise] 7. What limits the gap without swaps

**Claim:** Retirement alone does not look able to give much more.

This is an inference, not a measured limit. Its support is three tuning-stream figures (+0.86 for a controller that also changed stakes, +0.69 for the refit, about +0.5 for raising every cut) and one scored figure (+0.89). The refit and the shifts modify the same retirement table and were fitted in-family under the same peak-cost limit. The limits study says the opposite of a bound. APEX_LIMITS.md section 6: "Retirement is not cleared by that figure: 63 to 91% of campaigns at 0.75m retire before round 20, and the coin figure does not measure the value of continuing"; and "How much a policy that must learn the law can keep is not known. The only measurement is the prototype's +0.86". The kernel told the law is 4.53 points above the previous policy at that policy's own cost. The wording "does not look able" signals judgment but does not label it.

**Fix:** "My judgment, not a measured limit: retirement changes of this kind look close to their yield inside the 20-launch mean. The limits study leaves open how much of the 4.5 to 6.2 points of law-known headroom a policy that must learn the law can keep."

### [imprecise] 7. What limits the gap without swaps

**Claim:** What accounts for the rest: ... K10 runs above the contract's error bounds. Held to them it trails without swaps by 2.11 points per direction, or 3.40 on the registered line. ... The 200-task bounds. 1/72 and 1/50 cost about 5 points at 200 tasks at equal budget. ... The committed coin recovers 0.80 points ... The discovery launch ... about 1 point

Each figure is right. 2.11 and 3.40 recompute from the pack (2.1138, 3.4039). K10 leads by 1.45 at 200 tasks on the 2.5% line (−1.4494). "About 5 points" matches APEX_LIMITS.md (5.35, 5.1 and 5.2 on the 30 cells). 0.80 is the coin's no-swap figure (0.7996). 9.5 rounds and "about 1 point by first-order arithmetic" match APEX_LIMITS.md: "Half a round is therefore worth about 1 point, or 0.5 to 1.6 by loss level. This is first-order arithmetic done for this report, not a measurement."

Two things are missing.
1. "What accounts for the rest" reads as a decomposition of the 2.10-point deficit. The items swing the gap by about 4.2 to 5.5 points, about 2.1 points on the 216 (5 points on 90 settings), 0.8 and about 1. They cannot add to 2.10. The first two largely coincide at 200 tasks, as section 5's fourth caution says. APEX_LIMITS.md section 6 says of the same list: "They are measured in different ways, overlap, and do not add up."
2. The first bullet quotes only the worst-panel comparators. The limits study's own size for K10's excess error is "0.6 of 3.1 points on 72 cells; up to 2.4 under worst-panel matching". Section 5 carries the 0.6; section 7 does not.

The unregistered status of 2.11 is not repeated here or in the summary.

**Fix:** "Four contributions have been measured or sized. They are measured in different ways, overlap and do not add up; the first two largely coincide at 200 tasks." In the first bullet add: "By the limits study's per-panel measure K10's excess error itself accounts for about 0.6 of 3.1 points; the larger figures come from one value fitted to the worst panel. The 2.11 is an unregistered recomputation."

### [imprecise] Legend (opening) and sections 5 to 7

**Claim:** Every scored number in sections 2 to 5 is read from [the results file](apex_results.json) ... unless it is marked as a recomputation.

Only the per-direction line and the "+2.81" row are marked. These quoted figures are not stored in apex_results.json and are unmarked recomputations from the packs:
- K10 above the bound in "20 of 92" settings; K10's worst false BLOCK 2.32% and 2.30%.
- "Settings with observed mean above 20 | 68" and "19.48" on the 486 settings.
- Inconclusive rates 75.04%, 75.87% and 79.30%.
- Out of family: 105/100/7, 15 cells by up to 3.9, 28.8 and 58.6, "about 11 launches", +0.34 and −8.08, "24 exact-margin cells in two families".
- Section 6: "4.6 standard errors" and K10's 3.18% and 2.60%.
I searched the results file for each value and found none stored. All of them recompute correctly from the packs, so this is a traceability problem, not a numerical one. Separately, "their report, with the corrections made to this document" overstates what verify-results.md holds: it lists findings and requested fixes, not a record of which were applied.

**Fix:** "Every scored number in sections 2 to 5 is read from the results file or recomputed from the packs' integer counts. The recomputed figures are the per-direction line, K10's error rates by layout, the 1/40 cost counts and the per-cell out-of-family counts; the checkers' report lists each, with the fixes it asked for."

### [imprecise] Opening summary, section 4 and section 7

**Claim:** With each direction held to its own bound the lead is 2.11. / +2.02 on the registered line, +1.25 per direction; too low / Held to them it trails without swaps by 2.11 points per direction

2.11 and 1.25 are right (matched_per_direction.py prints 2.1138 and 1.2501; I reran it and the output is identical to the stored log). The line is not registered. Its BLOCK-side value at 200 tasks is the registered 2.5% false-PASS value reused, and that choice was made after the scored draws were seen. Section 5 says "It was not registered". The summary, the section 4 expectations table and section 7 quote the figure without that label, next to registered figures.

**Fix:** Summary: "With each direction held to its own bound (an unregistered recomputation from the scored pack) the lead is 2.11." Use the same four-word label in section 4 and section 7.

### [imprecise] 6. Unfavourable results (last bullet) and 10. Reproduce

**Claim:** The harness again includes floating-point statistics in the digests that `check` and `--verify` compare. Verification is therefore exact only on the machine that produced the packs, the weakness the review found in the previous study.

The first sentence is right, by code reading.
- bench/apex_summary.py main compares `ev.digest(result)` with the stored file; the result is full of float statistics.
- `apex_select --verify` compares `ev.digest(choice)`: float estimates, bounds and critical values.
- `apex_eval check` for development2, scored and deep calls `chain`, which calls `gather`, which recomputes `select.schedule` and `select.select` from counts and compares digests.
- The pack digest also covers the float coin sums and stored K10 scores.
APEX_REVIEW.md records the same weakness in the previous study ("The digests are not portable", 1,349 float fields differ).

The second sentence is stronger than the evidence. No one ran this study's checks on a second platform; section 10 says "may refuse", so the two sections differ. It also leaves out a second cause of refusal: `apex_eval.runtime()` refuses any environment whose Python, numpy, scipy, agentstats or BLAS versions differ from bench/centered_environment.json ("use the registered isolated validator"), before any float is compared.

**Fix:** "... Verification is therefore assured only in the registered environment; on another platform the checks may refuse (not tested), and the runtime gate refuses other package versions outright. This is the weakness the review found in the previous study."

### [imprecise] 8. Recommendation, item 4, and section 5 out-of-family item 5

**Claim:** noisy populations at 200 tasks, where retirement gives up early / K10 also leads on intermittent swaps, by 2.40 points.

The evidence for "noisy populations" is one population (C) in one family (the loss curve): 14 cells, −28.83 on average. The suite's weakness at 200 tasks is wider than that population (oof2.py):
- Intermittent swaps are +4.38 at 100 tasks and −9.17 at 200 tasks (4 cells each, populations A and B, worst −18.0 at intermittent/B/200/3/2/swap12). The −2.40 family mean is a 200-task effect.
- swap_size/A/200/3/2/swap6 is −17.8.
- The loss curve at 200 tasks trails K10 in all four populations.
- Without the missing-outcome family the selected map is behind K10 in 48 of 100 alternative cells at 200 tasks (ahead in 46), against 36 of 96 at 100 tasks (ahead in 59).
The gap list attributes the 200-task problem to noise alone.

**Fix:** Item 5 of the list: "K10 also leads on intermittent swaps, by 2.40 points: +4.38 at 100 tasks and −9.17 at 200 tasks." Recommendation 4: "200-task suites outside the benchmark, where retirement gives up early: 28.8 points behind on the high-disagreement population and 9.2 behind on intermittent swaps".

### [imprecise] 8. Recommendation, item 2

**Claim:** Adopt the selected map as the research baseline in place of `slack_stop`. ... It was not compared directly with `combined_policy`, the earlier baseline for the historical criteria.

"First policy to pass both the primary and the historical requirement in one registered fresh run" is consistent with the record: SLACK_RESULTS.md won near the margin and missed one historical setting; COMBINED_RESULTS.md met the historical criteria while "K10 still led on losses close to the decision margin". "Not compared directly" is true: the scored legs are the selected map, slack_stop and K10. But SLACK_RESULTS.md told readers to "Retain the previous research baseline (combined_policy.py) for the full historical criteria", and this recommendation does not say whether that instruction still stands. The first round asked for an explicit statement.

**Fix:** Add: "It passes the historical requirement itself, so it also replaces `combined_policy` as the baseline for the historical criteria, with the caveat that the two were never scored on the same draws." Or state that `combined_policy` is retained and why.

### [confirmed] 6. Unfavourable results

**Claim:** exceed the nominal bound in three of 20 settings (five setting-direction pairs), by up to 13%. The previous policy does so in two settings, by up to 8%. The largest excess is about 4.6 standard errors, so it is real and not noise. K10's worst rates in that layout at 200 tasks are 3.18% false PASS and 2.60% false BLOCK.

Recomputed from the scored pack (scored.py). There are 20 whole-round exact-margin settings at 200 tasks. Selected map: 5 pairs in 3 settings, worst ratio 1.1308 (primary/oa-tool/200/2, false BLOCK 2.262% against 2.0%). Previous policy: 3 pairs in 2 settings, worst 1.0842. The largest excess is 4.58 binomial standard errors at 60,000 draws. K10 at 200 tasks, whole rounds: 3.180% and 2.602%. One nuance worth adding: only that one pair is individually beyond noise; the other four are 0.03, 0.13, 1.24 and 1.87 standard errors above their bounds.

**Fix:** Optional: "The largest excess is about 4.6 standard errors, so it is real; the other four are within two standard errors of their bounds."

### [confirmed] 6. Unfavourable results

**Claim:** It uses more of the error allowance than the previous policy in every layout and direction, and issues slightly more wrong directions (0.039% against 0.037%).

All 16 entries of selected.boundary_rates.layouts are above the matching entry of previous.boundary_rates.layouts (4 layouts x 2 sizes x 2 directions). For example independent 200 PASS 0.682 against 0.661; mixture50 200 BLOCK 0.909 against 0.868; whole-round 200 BLOCK 1.131 against 1.084. Recomputed from pack counts with the same result. At setting level the selected map's rate is higher in every exact-margin setting and direction except one (whole-round, 100 tasks, BLOCK: 27 of 28). Wrong directions on the 432 alternatives: 0.0385% against 0.0373% (K10 0.0839%).

**Fix:** 

### [confirmed] 5. Supplements / Out-of-family suite (table, +2.81 row, launch and cell counts)

**Claim:** Not registered: also without shared rounds +2.81; mean launches 16.09 and 15.62; "ahead of K10 in 105, behind in 100 and level in 7"; "behind the previous policy in 15, by up to 3.9 points"; K10 "stays correct on 44.55%"; "Its 24 exact-margin cells are in two families"; error rates 1.65%/1.53%, 0.89%/1.35%, K10 3.80%/2.33%

From bench/apex_oof.json.gz (oof.py).
- Five-family mean of selected minus K10: +2.806. Six families: +6.148. Seven: −1.082.
- Equal-weight mean launches: 16.090 and 15.620.
- 212 alternative cells: 105 ahead, 100 behind, 7 level against K10. Against the previous policy 179 ahead, 15 behind, 18 level; worst −3.905 at concentrated/A/200/3/6/lose9.
- K10 in the missing family: 44.5547% correct. The ARCI legs decide 0.0947% and 0.0900% at 7.38 and 6.95 launches.
- Exact-margin cells: 24, of which loss curve 16 and unbalanced swaps 8; 12 per task count.
- Worst false PASS and false BLOCK: selected 1.65%/1.53% at 100 tasks and 0.89%/1.35% at 200; K10 3.80%/2.33% at 100.
- Cells above 20 launches: 29 (max 31.008) and 22 (max 30.761).
All seven family rows match to the printed digit. The relabelled rows agree with the protocol ("the seven families get equal weight"; shared rounds "measures sensitivity only").

**Fix:** 

### [confirmed] 5. Supplements / Out-of-family suite, item 3

**Claim:** On the population with the most run-to-run disagreement, at 200 tasks, the selected map retires after about 11 launches and trails K10 by 28.8 points on average over 14 loss-curve cells, and by 58.6 in the worst. The previous policy is worse still there.

Population C has the highest no-change disagreement in the protocol's suite table (10.7%; I checked 2ab/((a+b)(a+b+1)) = 0.1067 for Beta(0.4, 0.1)). It appears only in the loss-curve family. Over its 14 alternative cells at 200 tasks: selected minus K10 −28.833, worst −58.64 (loss_curve/C/200/2/0: K10 75.39%, selected 16.74%); mean launches 10.80 (10.72 over all 16 cells). Previous policy: −31.387, worst −65.30, 10.20 launches. "About 11" is fair for the group; the first round's "about 10" was for the single worst cell.

**Fix:** 

### [confirmed] 5. Supplements / Out-of-family suite (introduction)

**Claim:** The specification of `apex-oof/1` was frozen before any candidate was built or prototyped ... The points it left open, including how each method receives a missing outcome, were fixed in Amendment 2 before any draw on its stream. No finalist was fitted or chosen on it. One rejected prototype was tuned on five laws that nearly replicate some of its concentrated-loss cells, as Amendment 1 discloses.

Commit order: bench/APEX_PROTOCOL.md first appears in 8c5b88bf (16 Dec 08:22:17 UTC), the first commit after the previous study. The suite section in that commit is byte-identical to the current one (diff of the section is empty). The first prototype and review material is committed at 14:24 UTC, Amendment 1 at 18:45, the candidates and Amendment 2 at 21:42, and the out-of-family registration at 22:31. The disclosure wording agrees with Amendment 1 ("Five deterministic laws used to tune the rejected `apex_b` nearly replicate concentrated-loss cells of `apex-oof/1` on population B ... No finalist was fitted or chosen on any out-of-family law"). The counts are right: 236 cells, 7 families, 20,000 each. One nuance is under "missing".

**Fix:** 

### [confirmed] 7. What limits the gap without swaps (figures and closing paragraph)

**Claim:** ceiling 37.55%, K10 29.16% on the previous study's draws, kernel told the law 32.24% best found; selected 26.95%, previous 26.05%, K10 29.19%; +0.86 and −1.1, +0.69, about +0.5, +0.89; "no measured policy comes within two points of plain K10 without swaps"; "It excludes parity for this kernel only at 200 tasks and a loss of 0.75 × margin, as far as its search shows."

The first three figures are in the APEX_LIMITS.md section 1 table. From the pack's 72 taskwise no-swap settings: 26.946, 26.054 and 29.188. The tuning figures match APEX_LIMITS.md ("gained 0.86 ± 0.02 points without swaps, lost 1.11 ± 0.02 on historical settings") and Amendment 1 (+0.69; "about +0.5"); the scored gain is 0.8896.

The "two points" sentence is right as worded. Under the current contract with a deterministic verdict the best measured policy is the selected map at −2.10 (lower −2.15; −2.08 on the selection draws, where it has the best no-swap gap of all 7,200 maps). The previous policy is −2.99; the rejected controller read −2.17 on tuning draws. The coin (−1.30) and the 1/40 line (+2.72 at 200 tasks) are correctly excluded by the qualifier. The margin is thin, 0.10 points, and at 100 tasks alone the selected map is within two points (−1.28).

The last two sentences match APEX_LIMITS.md: "No target is excluded by a proven bound" and "Parity with K10 there is excluded for this kernel under the 1/72 bound with a deterministic verdict, as far as the search shows."

**Fix:** Optional, to show how thin the margin is: "... the best measured policy, the selected map, is 2.10 points behind plain K10 without swaps (1.28 at 100 tasks, 3.25 at 200)."

### [confirmed] 9. Decisions for the owner, items 2 and 3

**Claim:** The 200-task bounds. You decided on 16 December that they stay. ... The committed coin. You decided on 16 December that it is a secondary only. For information: it is worth 0.86 points as expected credit and keeps the bounds with independent task draws.

APEX_PROTOCOL.md, "Owner decisions, 16 December 2026": "1. A committed-coin final verdict may be studied only as a separately labelled secondary result. The main policy stays deterministic. 2. The 200-task bounds stay in the main policy. A 1/40 version is a labelled sensitivity." Both items now state these correctly and present the figures as information. 0.86 is expected credit on all 432 (0.8643). The coin's worst ratio is 0.86 in the independent and taskwise layouts, with no setting above a bound there. "About 5 points at equal budget" and "not measured" agree with section 5 and APEX_LIMITS.md. Item 3 does not repeat that with shared rounds 7 settings exceed a bound by up to 20%; that is in section 5.

**Fix:** 

### [confirmed] 10. Reproduce

**Claim:** The command block, the redraw paragraph, the identity table and its last sentence

Every command exits 0 on this machine.
- Oracle with `--out` in the scratchpad: 527 s, "Checked 6216 campaigns and 56217 rounds"; `cmp` against bench/apex_oracle.json exits 0. The "8 minutes" comment is fair (8 min 47 s here with other jobs running; 467 s in round one).
- The four `apex_eval check` commands, `apex_select --verify` (7,200 maps, passes every criterion), `apex_oof check` and `apex_summary --verify` print the five pack identities of the table.
- `--verify --spot-check`: 233 s, 14 settings, 1,320,000 replications matched, nothing written.
- `matched_per_direction.py` and the renderer reproduce the stored log and results-tables.md exactly.

Identity table: `sha256sum bench/apex_stop_lock.json` gives 7a568ab6...82d6. The pack identities are the canonical-JSON digests; the .gz files hash differently (scored a5f827ef..., out of family 50d723d3...), as the last sentence says.

Redraw paragraph: bench/apex_notes/run_phase.sh takes `eval MODE ROUND DIR` or `oof - ROUND DIR`, fetches api.drand.sh with curl, and each run is chained to the earlier packs (`chain`/`gather`). origin/study/gate-2 exists and README.md names it. I did not run any `run` or `register` action.

**Fix:** 

## missing

- Opening summary (material): it has no sentence on the out-of-family suite. A reader of the summary alone does not learn that K10 leads the registered seven-family summary by 1.08 points, that 2% missing outcomes stop ARCI from deciding (0.09% against 44.55%), or that the mean exceeds 20 launches in 29 of 236 cells. Suggested sentence: "Outside the fitted family the picture is worse: on the registered out-of-family summary K10 leads by 1.08 points, with 2% of outcomes missing ARCI decides almost nothing, and the 20-launch mean fails in 29 of 236 cells (section 5)."
- Out of family, 200 tasks (material, see the finding on recommendation 4): the weakness is not confined to the noisy population. Intermittent swaps are −9.17 at 200 tasks against +4.38 at 100; the loss curve at 200 tasks trails K10 in all four populations (−1.16 without population C); without the missing-outcome family the selected map is behind K10 in 48 of 100 alternative cells at 200 tasks and in 36 of 96 at 100 tasks.
- Section 7: the limits study's statement that the listed contributions "overlap, and do not add up", and its per-panel size of K10's excess error (about 0.6 of 3.1 points), are not carried into the list (see finding).
- Section 6, "more than half": the share of the gain an unfitted shift reaches differs widely by design (31%, 97%, 74 to 88%, 42% on the selection draws). The bullet gives only the weighted figure.
- Out-of-family introduction (minor): Amendment 2 fixed the open points after the candidates and harness were built, and after a tuning-seed run of the missing-outcome family had shown that "both ARCI policies decided almost nothing and K10 kept deciding". "Before any draw on its stream" is true but leaves this out. The reading chosen is the one least favourable to ARCI, so this does not flatter the result.
- First-round list 1, still open (minor): the comparator with only the PASS side raised and BLOCK left at 1.96 (+1.88 on all 216) is not given. It does not matter much: that comparator leaves K10's false BLOCK at 2.30% at 200 tasks, above the 2.0% bound, so the per-direction line (+2.11) is the right one to show.
- First-round list 1, still open (minor): per-family mean launches and boundary error, which the protocol asks to be reported per family, are not in the document's table. They are in the linked apex_notes/results-tables.md (lines 441 to 462), and the equal-weight means are now in the text. Acceptable; a pointer to the rendered table would close it.
- First-round list 1, still open (minor): 3 of the coin's 12 exceedances are at 100 tasks with whole rounds replayed, where the deterministic verdict has none. The document now gives the deterministic count (3 settings) but not this.
- First-round list 2, still open (minor): with swaps the selected map's wrong-direction rate is slightly above K10's (0.0246% against 0.0232%). Its pooled advantage (0.039% against 0.084%) comes from the no-swap half (0.053% against 0.145%). Section 2 gives only pooled rates. Small, but it is an unfavourable detail in a section that lists the favourable pooled figure.
- First-round list 2, still open (immaterial): the previous policy's figures on the closest 288 alternatives (+1.94, −2.29, +6.16) and the summary-level mention of the 1.395% overshoot. Both are covered well enough by section 2 and section 5.
- First-round list 3, still open (immaterial): the four further 200-task an-tool settings between −10.6 and −11.5. The worst setting and the 161-of-216 count are now stated.
- First-round findings, partly applied (minor): recommendation 2 says the selected map was not compared with `combined_policy` but not whether that baseline is retired (see finding). Decision 3 does not repeat the coin's shared-round exceedances (7 settings, up to 20%); they are in section 5.
- Section 6, whole-round exceedances (optional, favours the policy): only one of the five setting-direction pairs is individually beyond noise (4.6 standard errors); the other four are 0.03 to 1.9 standard errors above their bounds.


---

