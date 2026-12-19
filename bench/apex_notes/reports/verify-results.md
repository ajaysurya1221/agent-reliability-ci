# factcheck

## overall

Sections 3 to 5 are numerically sound: every table cell I recomputed (about 250 claims, most from the packs' integer counts rather than from apex_results.json) matches to the printed digit, and `bench.apex_summary --verify` exits 0. The problems are in wording, units and omissions, not in arithmetic.

The most material problem is the error-matched K10 comparison. The registered line raises one critical value for both directions, so K10's false BLOCK rate is pushed to 0.95-1.63%, well below the contract's 2.0-2.5%. Matching K10 per direction instead, the no-swap lead is +2.11, not +3.40 (my computation from the scored pack, unregistered). The document's caution "only false PASS is matched" reads as the opposite of what the code does.

Other real errors:
- "12 settings" (coin) is 12 setting-direction pairs in 7 settings.
- "five shared-round settings" (1/40 line) is 5 pairs in 3 settings.
- "19.56 over all settings" is not like-for-like; on the same 486 settings the figure is 19.48.
- The "without missing outcomes" row is not a registered summary, and the registered seven-family summary (K10 ahead by 1.08) is not listed among the unfavourable results.
- "Frozen before any candidate was built" omits Amendment 2's later readings and Amendment 1's disclosed exposure.
- The missed "about -0.2" expectation is not called missed.

The spot-check sentence has no stored record anywhere in the repository. I redrew the same 14 settings in memory (no file written) and all 1,320,000 replications matched by digest, so the statement is true but unrecorded.

My scripts and outputs are in /tmp/claude-0/s/647859284058/scratchpad/apex/factcheck/requirements/ (pack1.py, supp.py, matched2.py, oof.py, spot.py, redraw.py, redraw.out, verify.out). Nothing in the repository was modified.

checked_count: 250

## findings

### [imprecise] 5. Supplements / K10 at the contract's error level

**Claim:** "And only false PASS is matched." together with the column "Selected vs K10 at the contract's bound" (+1.88, +5.54, +3.40, +2.02, +5.01) and "the outcome is +2.02" in section 4

The figures are correct for the registered line (apex_results.json supplements.error_matched_K10.lines.K10@contract; recomputed from the scored pack: +1.8784, +5.5396, +3.4039, +2.0199, +5.0052; previous +1.04, +4.58, +2.51, +1.18, +4.04). But the description misleads. bench/apex_supplements.py decide() calls resim.decide(..., (critical, critical)), so the raised value is applied to BLOCK as well as PASS. On the scored exact-margin settings with independent task draws, matched K10's worst false BLOCK rate falls to 1.59% (100:2), 1.63% (100:3), 0.97% (200:2) and 0.95% (200:3) (boundary_rates.*.false_block). The contract allows 2.5% at 100 tasks and 2.0% (1/50) at 200 tasks. Plain K10's worst false BLOCK there is 2.32%, 2.29%, 2.30%, 2.26% (pack), so at 100 tasks it was already inside the bound. "Only false PASS is matched" reads as if BLOCK were left alone; in fact K10's BLOCK side is tightened beyond the contract. One third of the no-swap alternatives (72 of 216) are BLOCK-correct, and there the selected-minus-K10 gap moves from +1.01 (plain) to +5.59 (matched). Because the gate's PASS and BLOCK decisions are separate one-sided events, a per-direction K10 can be computed exactly from the pack: PASS at the registered contract value; BLOCK at 1.96 for 100 tasks; BLOCK at the registered 2.026/2.021 for 200 tasks (realised false BLOCK 1.945%/1.95%, inside 2.0%). Against that K10 the selected map leads without swaps by +1.11 at 100 tasks, +3.52 at 200 tasks, +2.11 on all 216, +1.25 on taskwise 100 and +2.97 on taskwise 200 (previous policy: +0.27, +2.55, +1.22, +0.41, +2.00). The sign of the conclusion holds; the size is overstated by about 1.3 points. This per-direction line is my own unregistered computation (script matched2.py).

**Fix:** Replace the third caution with: "The registered line uses one critical value for both directions, so it also lowers K10's false BLOCK rate to 0.95-1.63%, below the contract's 2.5% (100 tasks) and 2.0% (200 tasks). With K10 held to the bound in each direction separately (unregistered recomputation from the scored pack) the selected map leads without swaps by 2.11 points: 1.11 at 100 tasks and 3.52 at 200 tasks; on independent task draws 1.25 and 2.97." In section 4 say the 'about level' expectation was too low under the registered line (+2.02) and that the per-direction figure is +1.25. Soften "Held to the contract's bound, K10 trails ... by 3.40 points" wherever it appears to "by 3.40 points on the registered line (2.11 when each direction is matched separately)".

### [wrong] 5. Supplements / Committed coin

**Claim:** "In layouts with shared rounds 12 settings exceed their bound, by up to 20%."

supplements.coin.boundary_settings_above_bound has 12 entries, but each is a setting-direction pair. They cover 7 distinct settings: 1 with half the rounds shared (primary/oa-tool/200/3/uniform_m/mixture50, PASS) and 6 with whole rounds replayed (clinc 100:2, clinc 100:3, oa-tool 200:2, an-tool-from201 200:2, oa-tool 200:3, an-tool-from201 200:3). Recomputed from the pack's coin sums: 12 pairs, 7 settings, worst ratio 1.1997. All 12 are in layouts without the guarantee (bound_guaranteed false), so that part is right, and "up to 20%" is right. Three of the 12 are at 100 tasks with whole rounds replayed, where the deterministic verdict has no exceedance.

**Fix:** "In layouts with shared rounds 7 of 96 exact-margin settings exceed a bound in at least one direction (12 setting-direction pairs), by up to 20%; the deterministic verdict does so in 3 settings (5 pairs)."

### [wrong] 5. Supplements / 1/40 per direction at 200 tasks

**Claim:** "... and exceed it in five shared-round settings."

supplements.unit_capital_200.boundary_settings_above_bound has 5 setting-direction pairs in 3 distinct settings, all with whole rounds replayed: primary/oa-tool/200/2 (PASS 1.04, BLOCK 1.10 of the bound), transfer/an-tool-from201/200/2 (PASS 1.13, BLOCK 1.04) and primary/oa-tool/200/3 (PASS 1.005). Recomputed from the apex_unit counts in the pack: same 5 pairs, 3 settings, worst 12.7% above 1/40. None is in the half-shared layout (worst there 0.91). The same pair-versus-setting slip is in section 6 ("five settings ... previous policy: three settings": the deterministic selected map has 5 pairs in 3 settings, the previous policy 3 pairs in 2 settings).

**Fix:** "... and exceed it in three settings with whole rounds replayed (five setting-direction pairs, by up to 13%)."

### [imprecise] 5. Supplements / 1/40 per direction at 200 tasks

**Claim:** Table row "Largest mean cost | 21.29 | 19.56 over all settings"

21.29 is right (supplements.unit_capital_200.cost.peak_mean = 21.2920, transfer/an-tool-from201/200/2/swap_near_above/taskwise; recomputed from launch_hist). The comparison figure is not like-for-like. The 1/40 line covers only the 486 200-task settings. On those the registered capitals' largest mean cost is 19.48 (19.4764 at primary/oa-tool/200/3/half_m/taskwise, from the pack). 19.56 is a 100-task setting (transfer/oa-tool-from201/100/2/identical).

**Fix:** "Largest mean cost | 21.29 | 19.48 on the same 486 settings (19.56 over all 1,084)"

### [imprecise] 5. Supplements / 1/40 per direction at 200 tasks

**Claim:** "with unit capital it breaks the launch budget in 94 settings" and table row "Cost bounds above 20 | 94 settings | 0"

94 is the number of settings whose cost upper bound is above 20 (cost.upper_over_20), out of 486. The observed mean is above 20 in 68 of the 486 (pack). The denominator is not given. The table also omits that the 1/40 line spends more: mean launches on the 180 alternatives are 19.51 against 18.30 with the registered capitals (no swaps 19.31 against 18.33; with swaps 19.70 against 18.27), from unit_capital_200.alternatives.*.mean. Part of the "about 6 points" is bought with 1.2 extra launches. Amendment 2 registered the overrun as expected (20.3 to 21.5 at the most expensive setting); the outcome 21.29 is inside that range and the document does not say so. All other cells are confirmed: +9.99/+3.85, +2.72/-3.25, +17.26/+10.95; differences 6.14, 5.97, 6.31, so "about 6" holds; worst observed rate 0.708 of 1/40 in guaranteed layouts (the worst upper bound of the 304 directional checks is 0.81, 0 misses).

**Fix:** "... its cost bound is above 20 in 94 of the 486 settings (observed mean above 20 in 68), as Amendment 2 expected (20.3 to 21.5). It also uses 19.51 launches on average on the alternatives against 18.30."

### [imprecise] 5. Supplements / Out-of-family suite

**Claim:** Row "Same, without missing outcomes | 44.20% | 50.35% | 49.39% | +6.15 | +0.96" and "Three results here are unfavourable."

The arithmetic is right (mean over the other six families: K10 44.203, selected 50.351, previous 49.393, +6.148, +0.958; recomputed from the out-of-family pack). But APEX_PROTOCOL.md says: "There is no pooled headline across families. Where a summary is needed, the seven families get equal weight." The six-family row is not registered and turns the registered summary (-1.08, K10 ahead) into +6.15. It also leans on the shared-rounds family (+22.85), which the protocol labels "sensitivity only"; without that family and missing outcomes the five-family mean is +2.81. The list of unfavourable results omits two: the registered seven-family summary has K10 ahead by 1.08 points, and K10 leads on intermittent swaps by 2.40 (both in the table but not in the list or in section 6).

**Fix:** Label the row "Same, without missing outcomes (not a registered summary)". Add to the list: "4. On the registered summary (seven families, equal weight) K10 leads by 1.08 points. 5. K10 also leads on intermittent swaps, by 2.40." Optionally: "Without missing outcomes and the shared-rounds sensitivity family the mean is +2.81."

### [imprecise] 5. Supplements / Out-of-family suite

**Claim:** "The suite `apex-oof/1` was frozen before any candidate was built: 236 cells ... No finalist was fitted on it."

The counts are right (236 cells; 128/20/32/16/8/16/16; 4,720,000 campaigns). The specification was frozen first, but Amendment 2 says the points it left open were fixed later in the header of bench/apex_oof.py, after candidates and harness were built, and that "one of them changes a result materially": the handling of missing outcomes. That reading was written after a tuning-draw run in which "both ARCI policies decided almost nothing and K10 kept deciding". Amendment 1 also discloses an exposure the document omits: "Five deterministic laws used to tune the rejected `apex_b` nearly replicate concentrated-loss cells of `apex-oof/1` on population B." "No finalist was fitted on it" agrees with the protocol ("No finalist was fitted or chosen on any out-of-family law"); I found no contrary evidence in bench/apex_notes/reports (the family verifier used its own 96 panel-based laws).

**Fix:** "The specification of `apex-oof/1` was frozen before any candidate was built or prototyped; the points it left open, including how each method receives a missing outcome, were fixed in Amendment 2 before any draw on its stream. ... No finalist was fitted or chosen on it. One rejected prototype (`apex_b`) was tuned on five laws that nearly replicate its concentrated-loss cells on population B, as Amendment 1 discloses."

### [imprecise] 4. Goals against outcomes

**Claim:** "The expectations registered with the candidates were +4.0 to +4.6 on the 432 (outcome +4.31), -1.9 to -2.4 without swaps (-2.10), about -0.2 at the old miss (+0.23) and 144 of 144 (met)."

All numbers match Amendment 1 and the pack (+4.306, -2.102, +0.2297, 0 historical misses). The third expectation was missed and the sentence does not say so: the outcome is 0.43 points above "about -0.2", about 6.6 standard errors (wins 19,099, losses 18,410 of 300,000, se 0.065 points). The document does say the error-matched expectation "was too low". Amendment 2's three expectations are not reported at all: (a) best locked candidate per design without swaps -1.5, -1.1, -4.1, -2.4 (outcomes -1.49, -1.07, -4.10, -2.39); (b) criterion 3 may fail by a small amount at 100:3 (it passed, -0.438 against -0.45); (c) the 1/40 line expected to exceed a mean of 20 launches, 20.3 to 21.5 (outcome 21.29).

**Fix:** "... about -0.2 at the old miss (outcome +0.23, so that expectation was too low) and 144 of 144 (met). Amendment 2 expected -1.5, -1.1, -4.1 and -2.4 per design without swaps (outcomes -1.49, -1.07, -4.10, -2.39), a possible small failure of criterion 3 at 100:3 (it passed), and a 1/40 mean above 20 launches at 20.3 to 21.5 (21.29)."

### [imprecise] 4. Goals against outcomes

**Claim:** Goals table: targets, outcomes and "Three were met and four were missed."

Six of seven target cells agree with the protocol's goals table, and all outcomes agree with the pack (+4.27; -1.28; -4.10 and -2.39; -2.10; 144 of 144 with all 12 endpoints positive; cost, cap and 648 limits pass). The count of 3 met and 4 missed is right. One target is shortened: the protocol's 100-task row reads "at least -0.5; stretch 0" and the document drops the stretch target, which was also missed. The protocol's last row says "on average", also dropped (harmless).

**Fix:** "Gap without swaps, 100 tasks | at least -0.5; stretch 0 | -1.28 | missed"

### [imprecise] 5. Supplements / K10 at the contract's error level

**Claim:** "A second line holds K10 at 2.5% at 200 tasks ... Against it the selected map trails by 1.45 without swaps (previous: 2.41), and by 2.01 on independent task draws." and "the realized worst rate at 200:2 was 1.395% against 1.389%"

The numbers are right (lines.K10@2.5%: -1.4494, -2.4125, -2.0113; critical 2.026 and 2.021; false_pass 0.01395 against 1/72). Two omissions. The -1.45 is over the 90 no-swap settings at 200 tasks only (30 for the -2.01), which the sentence does not say. And the 2.5% line also overshot its bound on the scored draws: realised worst false PASS at 200:2 was 2.505% against 2.5% (boundary_rates.200:2.false_pass = 0.02505). Only the contract line's overshoot is mentioned.

**Fix:** "Against it the selected map trails at 200 tasks by 1.45 without swaps (90 settings; previous: 2.41), and by 2.01 on independent task draws (30 settings)." and "... the realized worst rate at 200:2 was 1.395% against 1.389% on the contract line and 2.505% against 2.5% on the second line."

### [confirmed] 3. Requirements

**Claim:** "The spot check redrew 14 settings and matched 1,320,000 replications exactly."

No stored record supports this. scalar_checks in apex_results.json (K10 49,800, apex 49,959, slack_stop 49,958, apex_unit 22,321) are per-batch scalar audits, not the spot check. bench/apex_notes/run-*.log and README.md list the spot check only as a step to run. The statement is nonetheless true. The registered rule (protocol.spot_check, sample 8) selects exactly 14 settings totalling 1,320,000 campaigns: rows 24, 75, 252, 296, 376, 382, 485, 553, 554, 707, 774, 843, 871, 1012. I redrew those 14 with bench.apex_eval_paths.cell in memory, wrote nothing to the repository, and every digest matched (redraw.out: "total matched 1320000"). `bench.apex_summary --verify` also exits 0 (17 s).

**Fix:** Keep the sentence and add where the record is, e.g. "(output not stored; `--spot-check` reproduces it in about three minutes)", or commit the spot-check output to bench/apex_notes/.

### [confirmed] 3. Requirements

**Claim:** Requirements table, both legs (all cells)

Selected: lower +4.2715; largest cost bound 19.7618; largest observed mean 19.5635 (transfer/oa-tool-from201/100/2/identical, recomputed from launch_hist); cap 41; 648 directional checks, 0 misses, worst ratio 0.8128; 0 historical misses; weakest endpoint +0.9217 (lower +0.8648). Previous: +3.4411; 19.3993; 19.3175; cap 41; worst ratio 0.7906; 1 miss; weakest endpoint +0.6985. "largest 19.76" is the bound and "19.56" the observed mean, so the two rows are consistent.

**Fix:** 

### [confirmed] 3. Requirements / Historical settings

**Claim:** 93.15% vs 89.28% (+3.88, lower +3.86); "ahead in 111 settings, level in 19 and behind in 14"; four-row table; "most expensive setting, at 19.56 launches"; "ahead in 103 historical settings and behind in 21"; losses -0.142, -0.122, -0.114

From pack counts: 93.1540% and 89.2758%, +3.878, lower +3.859; 111/19/14 against K10; 103 ahead, 20 level, 21 behind against the previous policy. The three weakest are 'identical' settings with selected accuracy 99.645%, 99.735%, 99.750%; gaps -0.2907, -0.2637, -0.2407; lowers -0.3662, -0.3305, -0.3062; previous -0.5257, -0.3640, -0.4287. Old miss: 73.989% vs 73.759%, +0.2297, lower -0.1149, previous -0.860 (lower -1.2089). Largest losses against the previous policy: -0.1420 (challenge/oa-tool/200/3/swap75), -0.1217 (challenge/an-tool/100/2/swap50), -0.1137 (challenge/oa-tool/200/3/swap50); their gaps against K10 are +0.91, +7.46, +0.98. One nit: K10 printed as "100.00%" in row 2 is 299,996 of 300,000 (99.9987%).

**Fix:** 

### [confirmed] 5. Supplements / K10 at the contract's error level

**Claim:** Plain K10 worst false PASS 3.25%, 3.02%, 2.84%, 2.75%; selected map "1.62% and 0.95%"; critical values 2.103, 2.088, 2.287, 2.295; plain-K10 column of the table

From the pack, over the exact-margin settings in the independent and taskwise layouts (25, 25, 21, 21 settings): plain K10 3.2467%, 3.0167%, 2.8367%, 2.7500%. The selected map's 1.62% is the taskwise maximum at 100 tasks (independent 1.55%); 0.95% is the independent maximum at 200 tasks (taskwise 0.94%). So the figures are the maximum over both guaranteed layouts, which is what "there" should mean. Critical values match protocol.critical and apex_choice.json calibration (set on first-stage selection draws; no floor at 1.96 was needed). Plain column: -1.2839, -3.2470, -2.1019, -1.1258, -3.8047.

**Fix:** 

### [confirmed] 5. Supplements / Committed coin

**Claim:** Coin table (12 cells), "worth 0.86 points", "At 100 tasks and 3 points ... -0.01", "worst 0.86 of the bound"

From the pack's coin sums: credit 25.7882 / 27.7517 / 22.5805 / 34.9914; against K10 +5.1704 / -1.3022 / -0.4380 / -2.5122; against the deterministic verdict +0.8643 / +0.7996 / +0.8460 / +0.7348. 100:3 without swaps: -0.0073. Worst ratio in guaranteed layouts 0.8603 (synthetic/noise70/100/3/loss4/independent, PASS).

**Fix:** 

### [confirmed] 5. Supplements / Precision run

**Claim:** Three rows, standard errors, "about -0.25 to -0.30, well inside the one-point guard"

Recomputed from bench/apex_deep.json.gz (3,000,000 each): selected -0.2741 (se 0.0030), -0.2963 (0.0036), -0.2467 (0.0029); previous -0.3779, -0.5284, -0.4266. The summary has clears_guard true for all three (selected lower bounds -0.291, -0.316, -0.263). apex_choice.json deep lists exactly these three, with pooled selection estimates -0.273, -0.297, -0.266, all below -0.15.

**Fix:** 

### [confirmed] 5. Supplements / Out-of-family suite

**Claim:** Seven family rows, the seven-family equal-weight row, "29 of 236 cells, up to 31.0", "22, up to 30.8", "decide 0.09% ... about 7 launches", exact-margin rates 1.65%/1.53%, 0.89%/1.35%, K10 3.80%/2.33%

Every cell recomputed from bench/apex_oof.json.gz agrees with supplements.out_of_family and with apex_oof_results.json (the two are identical). For example loss curve 54.815/50.946/49.725, -3.869, +1.221, peak 23.675; missing outcomes 44.555/0.095/0.090, -44.460, peak 8.894; equal weight 44.254/43.172/42.349. Mean above 20 launches: selected 29 cells (max 31.008), previous 22 (max 30.761). Missing family: selected decides 0.0947% at 7.38 mean launches, previous 0.0900% at 6.95; K10 decides 44.58%. Exact-margin cells (target null; 12 at 100 tasks, 12 at 200): selected worst false PASS/BLOCK 1.65%/1.53% and 0.89%/1.35%; K10 3.80%/2.33% at 100 tasks (3.23%/2.34% at 200, not quoted). No 200-task exact-margin cell of the selected map or the previous policy exceeds 1/72 for PASS or 1/50 for BLOCK; none exceeds 1/40 at 100 tasks.

**Fix:** 

## missing

- No record of the spot-check run is stored (no log, nothing in apex_results.json). The claim is reproducible (I matched all 14 settings, 1,320,000 campaigns), but the repository holds no evidence that it was run.
- Error-matched K10: the registered line tightens K10's BLOCK side beyond the contract. Matched K10's worst false BLOCK is 1.59%, 1.63%, 0.97%, 0.95% against bounds of 2.5%, 2.5%, 2.0%, 2.0%. With each direction held to its own bound (unregistered computation from the scored pack) the no-swap lead is +2.11, not +3.40 (100 tasks +1.11, 200 tasks +3.52; taskwise +1.25 and +2.97). With only the PASS side raised and BLOCK left at 1.96 it is +1.88.
- Plain K10's worst false BLOCK rate at 200 tasks with independent task draws is 2.30% (200:2) and 2.26% (200:3), above the contract's 2.0% BLOCK bound. The document discusses only false PASS.
- The 2.5% line overshot its own bound on the scored draws: 2.505% at 200:2 (2.418% at 200:3).
- 1/40 line: mean launches on the alternatives are 19.51 against 18.30 with the registered capitals; the observed mean exceeds 20 in 68 of 486 settings (the cost bound in 94); the like-for-like largest mean for the registered capitals is 19.48. Amendment 2 registered the overrun as expected (20.3 to 21.5).
- Out of family: on the registered summary (seven families, equal weight) K10 leads the selected map by 1.08 points. This is in the table but not stated as an unfavourable result in section 5 or section 6.
- Out of family: the six-family mean of +6.15 depends on the shared-rounds family (+22.85, K10 decides 6.68%), which the protocol labels sensitivity-only. Without it and without missing outcomes the five-family mean is +2.81.
- Out of family: the loss-curve deficit is entirely at 200 tasks. Selected minus K10 is -8.08 over the 56 alternatives at 200 tasks and +0.34 over the 56 at 100 tasks. K10 is ahead in 100 of the 212 alternative cells.
- Out of family: the selected map is behind the previous policy in 15 of 212 alternative cells, by up to 3.9 points (concentrated/A/200/3/6/lose9). The table shows only family means, all at or above zero.
- Out of family: "Error rates held" rests on 24 exact-margin cells of 20,000 campaigns in two families (loss curve 16, unbalanced swaps 8). The shared-rounds, missing-outcome, intermittent, swap-size and concentrated families have no exact-margin cell.
- Out of family: the protocol asks for mean launches and boundary error per family. The table gives only the largest mean cost of the selected map. Equal-weight mean launches are 16.09 (selected) against 15.62 (previous); in the unbalanced family the previous policy's peak (22.98) is higher than the selected map's (21.76).
- Amendment 1's disclosure that the rejected prototype `apex_b` was tuned on five laws nearly replicating concentrated-loss cells of the suite, and Amendment 2's statement that the suite's open points (including missing-outcome handling) were fixed after the candidates were built, are not repeated.
- Amendment 2's registered expectations and their outcomes are not reported: per-design no-swap readings -1.5, -1.1, -4.1, -2.4 (outcomes -1.49, -1.07, -4.10, -2.39); a possible small failure of criterion 3 at 100:3 (passed); 1/40 mean above 20 launches (21.29).
- Committed coin: 3 of the 12 exceedances are at 100 tasks with whole rounds replayed, where the deterministic verdict has none. The deterministic verdict's own count (5 setting-direction pairs in 3 settings) is not given beside the coin's for comparison.
- The stretch target (0) for the 100-task no-swap goal was missed and is not shown.


---

# factcheck

## overall

The numbers in the title, opening summary, section 1 and section 2 of /home/user/agent-reliability-ci/bench/APEX_RESULTS.md hold up: I found no wrong figure. Every table cell in scope matches a recomputation from the integer counts in the packs to the printed digit. The problems are wording, labelling and omissions; the most material are below.

- **Chronology table:** the "Pushed (UTC)" column prints commit times, not push times. GitHub's push record is 1 to 3 seconds later, and the second-stage row's "latest round" (6734269) only fits the real push time, not the printed one. The substance holds: every registration was pushed 25 to 30 rounds before its round.
- **Opening sentence:** it attaches the 24.92% rate to 99,600,000 campaigns; the rate is over the 25,920,000 campaigns on the 432 alternatives.
- **K10 error sentence in the summary:** it can be read as K10 running at 1.39% at 200 tasks (its worst there is 2.84%). It also omits that the same supplement, at a 2.5% bound for 200 tasks, still shows the selected map trailing by 1.45.
- **Section 2 omissions:** K10 is ahead in 161 of the 216 no-swap settings, by up to 11.57 points; the previous scorecard reported the equivalent line. The selected map also issues slightly more wrong directions than the previous policy.
- **Section 1 omissions:** the `plus` family carries a hand override at 100:3, and the selection draws do not separate it from an unfitted shift there.

How I checked:
- **Recomputed from the scored pack:** the headline rates and gaps, the correct-decision counts, all 36 cells of the by-loss/design/size table, the against-previous table, the swap-share table and both break-even shares. The pooled lower bounds come from the pack's joint tables with my own Bernstein formula, and the 144 historical guards from my own per-setting bound. The 19.76 cost bound was checked only against `apex_results.json`.
- **Recomputed from the development pack:** every cell of the selection table and the pooled criteria.
- **Repository's own read-only checks:** `bench.apex_summary --verify`, `bench.apex_select --verify` and `bench.apex_eval check` for development, development2, scored and deep all pass. `git status` stayed clean.
- **External:** drand randomness for all five rounds matches the packs, and all five seeds equal SHA-256 of digest plus randomness.

Scripts are in /tmp/claude-0/s/647859284058/scratchpad/apex/factcheck/head/ (recompute.py, more.py, dev.py, lower.py, hist.py, edge.py).

checked_count: 178

## findings

### [imprecise] 1. What was tested / Chronology

**Claim:** | Selection | `a70a04dddd6a` | 6734240 | 16 Dec 21:42:35 | 6734211 | ... | Second stage | `09fa6af75743` | 6734294 | 16 Dec 22:11:29 | 6734269 | ... | Scored / Precision / Out of family | ... | 16 Dec 22:31:35 | 6734309 | (column headed "Pushed (UTC)"; "The pull request's push record is the external reference for these times.")

The printed times are the committer dates of commits b4c5e568, f786e615 and d15bd887 (gh api repos/.../commits), not push times. GitHub's push record (gh api repos/.../activity?ref=claude/sleepy-pascal-eef9zg) shows the pushes at 21:42:37Z, 22:11:32Z and 22:31:36Z. The second-stage row is also internally inconsistent: drand (genesis 1595431050, period 30 s) emitted round 6734269 at 22:11:30, so at the printed 22:11:29 the latest round was 6734268; 6734269 is right only for the real push at 22:11:32. The other two rounds (6734211, 6734309) are right for both commit and push time. The substance holds: registered rounds were 29, 25, 28, 29 and 30 rounds ahead of the push (at least 20 required) and were emitted at 21:57:00, 22:24:00, 22:45:30, 22:46:00 and 22:46:30.

**Fix:** Use the push-record times: Selection 16 Dec 21:42:37 (latest round 6734211); Second stage 16 Dec 22:11:32 (6734269); Scored, Precision, Out of family 16 Dec 22:31:36 (6734309). Or rename the column "Committed (UTC)", give 6734268 for the second stage, and add that the pushes followed 1 to 3 seconds later.

### [imprecise] Opening summary, paragraph 1

**Claim:** On 99,600,000 fresh paired campaigns it made the correct decision on **24.92%** of the 432 near-margin alternatives against **20.62%** for agentstats K10.

The rates are over the 25,920,000 campaigns on the 432 alternatives (432 settings x 60,000; pack counts 6,460,262 and 5,344,136 correct). 99,600,000 is the whole scored run over 1,084 settings; the other 73,680,000 campaigns do not enter 24.92% or 20.62%. Section 2 states the 25,920,000 correctly.

**Fix:** "The scored run drew 99,600,000 fresh paired campaigns. On the 25,920,000 that fall on the 432 near-margin alternatives the selected policy made the correct decision 24.92% of the time against 20.62% for agentstats K10."

### [imprecise] Opening summary, paragraph 1

**Claim:** Every mean cost bound is at most 19.76 launches

apex_results.json selected.cost.peak_upper = 19.761843 (setting transfer/an-tool-from401/100/3/swap_near_above/whole_round). Rounded to nearest it is 19.76, but as an "at most" statement it is false by 0.002: the largest bound is above 19.76.

**Fix:** "The largest mean cost bound is 19.76 launches (limit 20)" or "Every mean cost bound is below 19.77 launches".

### [imprecise] Opening summary, paragraph 2

**Claim:** plain K10 passes a regression at the exact margin up to 3.25% of the time where ARCI's contract allows 2.5%, or 1.39% at 200 tasks.

The figures are right (pack: K10 worst false PASS 3.2467% at 100:2, primary/an-tool/100/2/uniform_m/taskwise; contract 1/40 and 1/72). But the sentence can be read as K10 running at 1.39% at 200 tasks; its worst rates there are 2.84% (200:2) and 2.75% (200:3). It also drops two qualifiers. First, 3.25% is the maximum over settings with independent task draws only; over all layouts K10 reaches 3.72%. Second, K10 is above the contract bound in 20 of the 92 exact-margin settings with independent task draws (10 of 50 at 100 tasks, 10 of 42 at 200 tasks), all taskwise replays of historical panels. In the 44 synthetic independent settings its worst false PASS is 0.035%.

**Fix:** "With independent task draws, plain K10 passes a regression at the exact margin up to 3.25% of the time at 100 tasks (ARCI's contract allows 2.5%) and up to 2.84% at 200 tasks (contract: 1.39%). It is above the contract's bound in 20 of 92 such settings."

### [imprecise] Opening summary, paragraph 2

**Claim:** Held to the contract's bound, K10 trails the selected policy without swaps by 3.40 points.

3.40 is right (pack: +3.4039 over 216 no-swap settings against K10@contract; previous policy +2.51). "Held to the bound" overstates it in three ways. (1) The critical values were set on selection draws; on the scored draws the matched K10's worst false PASS at 200:2 was 1.395%, above the 1.389% bound (apex_results.json supplements.error_matched_K10.lines.K10@contract.boundary_rates). (2) Only false PASS is matched, and the values are calibrated on this benchmark's own settings. (3) The lead comes mostly from the stricter 1/72 bound at 200 tasks: +5.54 there against +1.88 at 100 tasks. With K10 held to 2.5% at 200 tasks, the same supplement shows the selected map trailing by 1.45 without swaps (previous: 2.41). My own composite from the pack, with 2.5% at both sizes, is +0.49 over the 216. The summary quotes only the favourable line.

**Fix:** "With K10's critical value raised, on the selection draws, to meet the contract's false PASS bound, K10 trails the selected policy without swaps by 3.40 points (+1.88 at 100 tasks, +5.54 at 200 tasks). Held to 2.5% at 200 tasks instead of the contract's 1.39%, K10 still leads there by 1.45. This is a supplement calibrated on the benchmark's own settings."

### [imprecise] Legend and 2. Against the previous policy

**Claim:** "Lower" is the simultaneous one-sided lower bound of the protocol. ... | All 432 | 24.92% | 24.09% | +0.83 | +0.82 | ... | Without swaps | ... | +0.89 | +0.87 | ... | With swaps | ... | +0.77 | +0.75 |

The values are right (pack joint tables: +0.8183, +0.8717, +0.7548). But these bounds are not part of the registered simultaneous family. bench/apex_summary.py marks every selected-minus-previous contrast as descriptive: "their bounds use the registered per-test level and lie outside the registered family". The legend's definition therefore does not cover this column.

**Fix:** Add under the table: "The lower bounds in this table use the registered per-test level but lie outside the registered family. They are descriptive."

### [imprecise] Legend

**Claim:** Every number below is read from [the results file](apex_results.json), which [the summary](apex_summary.py) rebuilds from [the scored pack](apex_scored.json.gz).

Section 1's numbers are not in apex_results.json. The selection table and criteria come from apex_choice.json (built from the two selection packs); the audit counts from apex_oracle.json and apex_notes/reports/verify-build-policy.md; the chronology from the registrations and the push record; the prototype figures from tuning-stream reports. The summary also reads the precision and out-of-family packs. All of these check out; the sentence is just too broad.

**Fix:** "Every scored number in sections 2 to 5 is read from the results file, which the summary rebuilds from the scored, precision and out-of-family packs. Section 1 reads the choice file, the audit receipt and the registrations."

### [imprecise] 1. What was tested

**Claim:** A second, independently written replay agreed on 26,640 more.

The count is right: verify-build-policy.md reports 26,640 candidate campaigns with 0 mismatches, and the archived log (bench/apex_notes/scratch-src-3.tar.gz, verify-policy/check1_all.log) gives 5,760 + 7,200 + 7,200 + 6,480 = 26,640 exact campaigns. But the replay is not fully independent. The same report says it "reuses only the previous policy's pure functions (`observed`, `stake`, `features`, `predictions`, `first_adjustment`, `project`, `single`)", so the stake and forecaster code is shared. Unlike the 6,216, this figure has no JSON receipt, only the report and the archived log.

**Fix:** "A second replay, written separately by the checker and sharing only the previous policy's pure stake and forecast functions, agreed on 26,640 more ([report](apex_notes/reports/verify-build-policy.md))."

### [imprecise] 1. What was tested

**Claim:** a size-free redesign that lost 6.4 points and still broke the launch budget

APEX_PROTOCOL.md Amendment 1: `apex_b` read "−6.4 on the 432 alternatives against the previous policy" on tuning streams, with "mean above 20 launches on laws its tuning family lacked". The sentence gives neither the comparator (the previous policy, not K10) nor that the figure is a tuning-stream reading and not evidence.

**Fix:** "a size-free redesign that read 6.4 points below the previous policy on the 432 alternatives on tuning draws and still exceeded a mean of 20 launches on laws outside its tuning family"

### [confirmed] Opening summary and 2. Fresh head-to-head, first table

**Claim:** 24.92% / 20.62% / +4.31 / lower +4.27 / previous +3.48; without swaps 26.95% / 29.05% / −2.10 / −2.15 / previous −2.99; with swaps 22.90% / 12.18% / +10.71 / +10.66 / previous +9.94; mean launches 18.00; 6,460,262 and 5,344,136 correct of 25,920,000; wrong direction 0.039% and 0.084%; K10 always 20 launches

Recomputed from integer counts in bench/apex_scored.json.gz: 24.9239, 20.6178, +4.3060; no swap 26.9521, 29.0539, −2.1019; with swap 22.8956, 12.1817, +10.7139; previous +3.4756, −2.9915, +9.9427. Launches 17.9992, 17.9952, 18.0032. Wrong direction 9,985 (0.03852%) and 21,754 (0.08393%). Lower bounds from the joint tables with my own pooled Bernstein formula: +4.2715, −2.1489, +10.6632.

**Fix:** 

### [confirmed] Opening summary

**Claim:** All 144 of 144 historical settings cleared the one-point guard; the previous policy missed one again. ... the 41-launch cap held and all 648 directional checks passed. (largest mean cost 19.56)

Independent per-setting bound from the pack's joint tables: 0 of 144 below −1 point for the selected map (worst: primary/oa-tool/200/3/identical, gap −0.291, lower −0.366). The previous policy has 1 miss (transfer/oa-tool-from201/100/2/identical, −0.860, lower −1.209). Largest mean 19.5635 at that same setting; maximum launches 41. requirements.checks: 648 directional checks, 0 misses.

**Fix:** 

### [confirmed] 1. Selection table and criteria

**Claim:** 100:2 plus(3,5) 19.557 / +3.09 / −1.44; 100:3 plus(6,-12) 19.582 / +6.18 / −1.09; 200:2 plus(2,-3) 19.507 / +2.30 / −4.08; 200:3 plus(8,-6) 19.502 / +5.45 / −2.37; peak 19.582, +4.32, −0.438, +0.95, −2.08; previous failed criterion 3 by 0.58 and ranked last of 7,200; 21,680,000 and 12,920,000 campaigns on 19 settings

All 12 cells match apex_choice.json candidates.<design>.<name> and my recomputation from bench/apex_development.json.gz (19.5572 / +3.0938 / −1.4401; 19.5819 / +6.1751 / −1.0883; 19.5067 / +2.2975 / −4.0841; 19.5020 / +5.4488 / −2.3748; pooled +4.3172 and −2.0831). criteria.guard −0.004383, weakest_endpoint 0.00954, previous.violations[2] 0.005802, previous.rank 7200, maps 7200 (8 x 10 x 10 x 9). The second-stage pack has 19 rows of 680,000. `bench.apex_select --verify` passes.

**Fix:** 

### [confirmed] 1. Chronology (digests, rounds, campaigns, seeds)

**Claim:** Registrations a70a04dddd6a, 09fa6af75743, 37176f1fe73d, e933838c134d, d5281a02d388 on rounds 6734240, 6734294, 6734337, 6734338, 6734339; "Each registration was committed and pushed before its randomness existed. The seed is SHA-256 of the registration digest followed by the drand round's randomness."; one scored run

Digests, rounds and campaign counts match the registration files and packs. drand api.drand.sh/public/<round> returns the randomness stored in each pack, and SHA-256(digest + randomness) equals the stored seed for all five. Each registration file has a single commit and was pushed 13 to 15 minutes before its round. run-scored.log shows "Restored 0/1084" and one pack. `bench.apex_eval check` passes for development, development2, scored and deep. Draft PR #90 was opened at 08:22:32Z, before any registration.

**Fix:** 

### [confirmed] 1. Exact audit

**Claim:** The exact audit replayed 6,216 campaigns in rational arithmetic over all candidates with 0 mismatches.

apex_oracle.json: runs 6216, mismatches 0, candidates 37 (14 settings x 12 exact campaigns x 37). Its inputs_sha256 match the current files, and lock_sha256 7a568ab6... equals sha256 of bench/apex_stop_lock.json.

**Fix:** 

### [confirmed] 2. Replication sentence

**Claim:** The previous policy's figures on these draws (+3.48, −2.99, +9.94, one historical miss) match its own study (+3.48, −2.99, +9.95, one miss), so that result replicates.

bench/SLACK_RESULTS.md: +3.48 (lower +3.44), +9.95 with swaps, −2.99 without, one historical miss at the same setting (−0.909, lower −1.256 then; −0.860, lower −1.209 now).

**Fix:** 

### [confirmed] 2. By loss, design and size; layouts; against the previous policy; swap share

**Claim:** All 36 cells of the group table; "+4.27 taskwise, +4.31 with half the rounds shared and +4.35 with whole rounds replayed"; "The gain costs 0.67 launches"; "by +0.48 to +1.49 points"; swap-share rows; break-even 16.4% and 23.1%

Every cell recomputed from the pack and matches to the printed digit (for example 200 tasks without swaps −3.2470, 100:3 previous without swaps −2.0548). Layouts: +4.2659, +4.3051, +4.3472; mixture50 is a fair per-round coin for a shared draw and whole_round always shares (bench/night_stress.py, SLACK_PROTOCOL.md), so they are named correctly. Launches 17.9992 − 17.3285 = 0.6707. All 21 loss and design entries of selected_minus_previous across the three splits are positive, from +0.4840 to +1.4908; the selected map is also ahead in all 432 individual settings. Swap curve −0.82, +0.46, +1.74 and −1.70, −0.40, +0.89; break-even 0.16400 and 0.23128.

**Fix:** 

## missing

- Section 2 does not say how many of the 432 settings K10 wins. From the pack and apex_results.json requirements.stress: the selected map leads in 271 settings (256 with a positive lower bound) and K10 leads in 161, all of them no-swap settings (161 of 216). The largest deficit is −11.57 points (lower −12.51) at primary/an-tool/200/3/near_below/whole_round. The previous scorecard reported the equivalent line (253 of 432, largest deficit 12.52). Suggested sentence: "The selected map led in 271 of the 432 settings and K10 in 161, all without swaps; the largest deficit was 11.57 points (200 tasks, 3 points, loss at 0.75 × margin)."
- The closest-288 row of the previous scorecard is dropped. apex_results.json selected.closest: all +2.48 (lower +2.44), without swaps −1.70 (lower −1.75), with swaps +6.65; previous policy +1.94, −2.29, +6.16.
- The selected map issues more wrong directions than the previous policy on the alternatives: 9,985 campaigns (0.0385%) against 9,669 (0.0373%). With swaps its rate is slightly above K10's (0.0246% against 0.0232%); the overall advantage over K10 (0.039% against 0.084%) comes from the no-swap half (0.053% against 0.145%). Section 2 gives only the pooled comparison with K10.
- The inconclusive rate is not given. The selected map is inconclusive on 75.04% of the alternative campaigns (previous policy 75.87%, K10 79.30%); the previous scorecard stated this figure.
- Section 1 describes `plus(e,l)` as adding "1,140 fitted integers per design" and omits what the build reports add. work-family2.md records one post-fit table edit per design chosen on the fitting stream, about 20 hyperparameters set by judgment, and a hand override of the selection script at 100:3. verify-family2.md finds that at 100:3 "the 1,140 fitted integers plus a hand-picked table edit do no better than raising slack's cuts by 5 or 6 at the same peak".
- The selection draws do not separate the fitted refit from an unfitted shift at 100:3. In apex_choice.json candidates["100:3"], `shift(5,14)` (no fitted number) reads +6.19 on the alternatives against +6.18 for the selected `plus(6,-12)`, and −1.11 against −1.09 without swaps. The rank-2 map, which differs only by that swap, is 0.007 points behind on the deciding criterion (−2.090 against −2.083). The section says the map passed and the previous policy ranked last, but not how thin the margin was at the top.
- In three of four designs the selected candidate is the one with the highest peak cost in its list (19.557, 19.582, 19.502); at 200:2 it is second (19.507 against 19.567 for `shift(6,16)`). Section 6 says about half the gain comes from spending unused launches; the selection section would be the natural place to show that the rule picked the most expensive candidates.
- The summary's matched-error sentence omits the unfavourable companion line from the same supplement: with K10 held to 2.5% at 200 tasks, the selected map still trails by 1.45 without swaps (2.01 on independent task draws). It also omits that the matched K10's realized false PASS at 200:2 was 1.395% against the 1.389% bound. Both are in section 5, not in the summary that quotes +3.40.
- The chronology table does not show that the precision and out-of-family runs started 73 and 76 minutes after their randomness existed (rounds emitted 22:46:00 and 22:46:30; run-deep.log starts 23:59:21Z, run-oof.log 00:02:36Z), after the scored pack was complete. The registrations were pushed before the rounds, so the seeds were fixed; a reader checking chronology would still want the run start times.


---

# factcheck

## overall

The headline survives recomputation from the scored pack's integer counts, and every reproduce command but one runs clean. The document's problems are in its interpretation (sections 6 to 9), in one broken command, and in several unfavourable results it omits or softens.

**What holds.** Recomputed from `bench/apex_scored.json.gz` (script: /tmp/claude-0/s/647859284058/scratchpad/apex/factcheck/claims/recompute.py):
- 432 alternatives: 6,460,262 and 5,344,136 correct of 25,920,000, so 24.92% against 20.62%, gap +4.306.
- Without swaps −2.102, with swaps +10.714, previous policy +3.476.
- Worst historical setting `primary/oa-tool/200/3/identical` at −0.291; largest mean cost 19.563 at the old miss.
- Historical counts 111/19/14 against K10 and 103/20/21 against the previous policy.
- Out-of-family figures (29 against 22 cells above 20 launches, peaks 31.01 and 30.76, family table) also recompute from `apex_oof.json.gz`.

**Reproduce block.**
- `bench.apex_oracle --exact 12 --batch 2000` exits 2 as written: `--out` is required. With `--out` pointed at the scratchpad it exits 0 in 467 s and the receipt is byte-identical to `bench/apex_oracle.json`.
- `apex_eval check` for development, development2, scored and deep, `apex_select --verify`, `apex_oof check` and `apex_summary --verify` all exit 0, each in under 15 s.
- The renderer exits 0 and its output equals `apex_notes/results-tables.md` (555 lines, empty diff).
- The worktree was clean afterwards. I did not run `--spot-check`, `register` or `run`.

**Other checks.** `ruff format --check .` exits 0 (1,419 files already formatted). `ruff check bench/apex_notes` passes. `sha256sum -c FROZEN.sha256` gives 99 OK and 0 non-OK. All 13 relative links resolve and the protocol anchor exists.

**Main problems.**
1. Section 7's closing claims go beyond the evidence. "Parity ... is not in reach of this kernel" contradicts the limits study and Amendment 1. "At the same error level ARCI already leads" rests on a comparator tightened in both directions; with only the PASS side raised the no-swap lead is +1.88, not +3.40 (my computation from pack counts).
2. "Three independent attempts ... +0.7 to +0.9" is not what the record shows: +0.86, +0.69 and about +0.5, and they are not independent.
3. "About half of the gain" is an unlabelled tuning-stream figure (+0.4 of +0.69) for the unshifted prototype. On the selection pack, unfitted shifts at a comparable peak recover about two thirds.
4. Section 6 miscounts the whole-round exceedances (three settings, not five; previous two, not three) and quotes K10's 100-task rates in a sentence about 200 tasks.
5. Material unfavourable results are missing; see the list.

checked_count: 118

## findings

### [wrong] 10. Reproduce

**Claim:** $PY bench.apex_oracle --exact 12 --batch 2000      # exact audit of the 37 candidates

Exits 2 as written: `apex_oracle.py: error: the following arguments are required: --out` (bench/apex_oracle.py line 543). The file is written create-only, so `--out` cannot point at the existing receipt either. With `--out` in the scratchpad the run exits 0 in 467 s, prints `Checked 6216 campaigns and 56217 rounds`, and the new receipt has the same SHA-256 as bench/apex_oracle.json (aceb871e…bfcb).

**Fix:** `$PY bench.apex_oracle --exact 12 --batch 2000 --out /tmp/apex_oracle_check.json   # about 8 minutes; then cmp /tmp/apex_oracle_check.json bench/apex_oracle.json`

### [confirmed] 10. Reproduce

**Claim:** The other eight commands of the reproduce block

Exit 0 for `apex_eval check development|development2|scored|deep` (each prints `Verified` with the pack identity in the table), `apex_select --verify` (`Selected … from 7200 maps`, `Passes every criterion`), `apex_oof check`, and `apex_summary --verify` (`Primary requirement: True Historical requirement: True`). The renderer exits 0 and its stdout is identical to bench/apex_notes/results-tables.md. `git status --short` was empty afterwards.

**Fix:** 

### [imprecise] 10. Reproduce

**Claim:** `$PY bench.apex_summary --spot-check` redraws 14 scored settings; it writes the results file, so move the existing one aside first.

By code reading only; I did not run it. Without `--verify`, `main` calls `write(out, result)` before the spot check, and `bench.tuned.archive.write` opens with mode "x". With the results file in place the command prints `Failed. … File exists` and exits 3 before redrawing anything. Moving the file aside works but is unnecessary: with `--verify` the code compares instead of writing and then runs the spot check. The count of 14 settings and 1,320,000 campaigns is consistent with the registered rule (I computed the chosen indices without redrawing).

**Fix:** "`$PY bench.apex_summary --verify --spot-check` redraws 14 scored settings (1,320,000 campaigns) and writes nothing. Without `--verify` the command refuses while `apex_results.json` exists."

### [imprecise] 10. Reproduce

**Claim:** To redraw a pack, move it aside and run `bench/apex_notes/run_phase.sh eval MODE ROUND DIR` with the round from the chronology table. The seed follows from the registration and the round, so the pack is identical.

Correct for the four `apex_eval` packs: `run` refuses when the pack exists. Four things are missing. (1) The out-of-family pack needs the other form, `run_phase.sh oof - 6734339 DIR`. (2) The script fetches the randomness from api.drand.sh with curl, so it needs network. (3) Later phases are checked against earlier packs (`chain`/`gather`), so while a development pack is moved aside every later check and run refuses. (4) "Identical" holds for the canonical-JSON digest on the registered container only: rows carry float coin fields, the runtime gate pins the environment, and Amendment 2 says float digests differ between machines.

**Fix:** Add: "For the out-of-family pack use `run_phase.sh oof - 6734339 DIR`. The script needs network access to api.drand.sh and the panels (`git fetch origin study/gate-2`). Keep the earlier packs and `apex_choice.json` in place. The pack digest is identical on the registered container; elsewhere the integer counts should agree but digests may not."

### [imprecise] 10. Reproduce

**Claim:** Record / Identity table (six identities)

All six values are right. The lock is the file's SHA-256 (`sha256sum bench/apex_stop_lock.json` = 7a568ab6…82d6). The five pack identities are `pack_sha256`, a digest of the canonical JSON, and match what the check commands print and what apex_results.json and apex_choice.json record. They are not the SHA-256 of the .gz files: `sha256sum bench/apex_scored.json.gz` gives a5f827ef…f067, and likewise different values for the others. The table does not say so.

**Fix:** Head the column "Identity (lock: SHA-256 of the file; packs: digest of the canonical JSON, as printed by the check command, not of the .gz file)".

### [imprecise] 10. Reproduce

**Claim:** Run on one machine: float digests differ between machines in the last digit.

The limitation is wider than the sentence suggests. `apex_summary --verify` compares `ev.digest(result)` with the stored file, a digest over float statistics, and pack digests cover float coin fields. APEX_REVIEW.md records that the previous study's verification command failed off the original platform, and TUNED_LTM.md records the lesson "Never hash floating-point statistics into a digest again". This study repeats it, which matters for recommendation 5. Not tested on a second platform.

**Fix:** "Run every command on the registered container. On another platform the integer counts should agree, but `check` and `--verify` compare digests that include floats and may refuse. A third-party rerun should compare integer counts."

### [wrong] 6. Unfavourable results

**Claim:** observed exact-margin rates exceed the nominal bound in five settings, by up to 13% (previous policy: three settings, up to 8%)

apex_results.json `selected.boundary_rates.above_bound` has five entries, but they are setting-direction pairs in three distinct settings: `primary/oa-tool/200/2/uniform_m/whole_round` (PASS 1.448%, BLOCK 2.262%), `transfer/an-tool-from201/200/2/uniform_m/whole_round` (PASS 1.478%, BLOCK 2.002%) and `primary/oa-tool/200/3/uniform_m/whole_round` (PASS 1.395%). The previous policy has three pairs in two settings. Recomputed from pack counts. The ratios are right: 1.131 and 1.084.

**Fix:** "…exceed the nominal bound in three of 20 settings (five setting-direction pairs), by up to 13% (previous policy: two settings, three pairs, up to 8%)."

### [wrong] 6. Unfavourable results

**Claim:** K10's worst rates in that layout are 3.72% and 3.28%.

The sentence is about whole rounds at 200 tasks. 3.72% and 3.28% are `requirements.boundary_maximum_observed_rates.whole_round`, which pools both task counts; both come from `transfer/clinc/100/2/uniform_m/whole_round`, a 100-task setting. At 200 tasks K10's worst whole-round rates in the pack are 3.18% false PASS and 2.60% false BLOCK (`transfer/clinc/200/2/uniform_m/whole_round`), against bounds of 1.39% and 2.0%.

**Fix:** "K10's worst whole-round rates at 200 tasks are 3.18% false PASS and 2.60% false BLOCK (3.72% and 3.28% at 100 tasks)."

### [imprecise] 6. Unfavourable results

**Claim:** About half of the gain over the previous policy comes from spending launches the previous policy left unused: 18.00 against 17.33 on the alternatives, and a peak of 19.56 against 19.32.

The launch figures are right (17.999, 17.329, 19.563, 19.317 from the pack). "About half" has no scored-run evidence. Its source is a tuning-stream estimate for the unshifted prototype: verify-family2.md line 97 and Amendment 1 say "about +0.4 of its +0.69" without swaps, which is 58%. The selected map is not that prototype; it adds shifts that raise the peak further. On the selection pack (my computation, 20,000 draws per setting) the unfitted `shift` candidates nearest in peak gain +0.22, +0.97, +0.82 and +0.42 without swaps by design, against +0.70, +1.00, +0.94 and +1.01 for the selected `plus` candidates. Weighted over the 216 that is +0.61 of +0.90, about two thirds. At 100:3 the unfitted monotone `shift(5,14)` equals the selected `plus(6,-12)` (432 gap +6.19 against +6.18, peak 19.572 against 19.582). Peaks are matched only to within 0.06 launches.

**Fix:** "More than half of the gain is what any rule gets by spending launches the previous policy left unused. On tuning draws about +0.4 of the unshifted refit's +0.69 without swaps came from that. On the selection draws, unfitted shifts of the previous policy at about the same peak cost reached +0.61 of the selected map's +0.90, and at 100 tasks and 3 points the fitted integers added nothing over an unfitted shift. Neither figure is from the scored run."

### [confirmed] 6. Unfavourable results

**Claim:** by 4.40 at a loss of 0.75 × margin; 29 against 22 cells; 1,140 more integers per design; 21 of 144 historical settings, by up to 0.14 points

From the pack: −4.398 on the 72 no-swap settings at 0.75 × margin; 21 behind, 103 ahead, 20 level against the previous policy, worst −0.142. From apex_oof.json.gz: 29 and 22 cells above 20 launches; every cell where the previous policy exceeds 20 the selected map does too, plus seven more. The lock holds 1,100 delta integers and 40 futility thresholds per design. work-family2.md line 100 adds "one table edit per design and about 20 hyperparameters", and the selected candidates add two shift integers per design chosen on tuning and selection draws; the bullet omits these.

**Fix:** 

### [wrong] 7. What limits the gap

**Claim:** Three independent attempts at better retirement gained +0.7 to +0.9 points. This study's +0.89 is at the top of that range.

The record shows three tuning-stream figures without swaps: +0.86 for the joint stake-and-stopping controller R4 (Amendment 1; APEX_LIMITS.md), +0.69 for `slack_plus` (+0.67 in the author's own run), and "about +0.5" for raising every cut (Amendment 1; verify-family2.md gives +0.52 to +0.62). The third is below the stated range. They are not independent attempts at retirement: R4 also changed stakes and was rejected for losing 1.11 points on historical settings; the other two modify the same retirement table. This study's +0.89 is `slack_plus` plus shifts, not a further attempt. The sentence comes from TUNED_LTM.md line 76, which is not evidence. +0.89 itself is right (0.8896).

**Fix:** "On tuning streams a joint stake-and-stopping controller gained +0.86 without swaps (rejected: it lost 1.1 points on historical settings), the refit +0.69, and raising every cut with no fitting about +0.5. The selected map, the refit plus shifts, gained +0.89 on the scored draws."

### [unsupported] 7. What limits the gap

**Claim:** Under the current contract with a deterministic verdict, parity with plain K10 without swaps is not in reach of this kernel.

APEX_LIMITS.md says the opposite for the average. "No cell and no program target is ruled out by a proven bound." The kernel told the law is 3.08 points above K10 on the 72 settings (best found) and above K10 on average in all four designs. Section 8 there: "No target is excluded by a proven bound, so none is replaced." Amendment 1: "The limits study did not prove it unreachable, so it stays as stated." What the limits study does exclude is narrower: parity at 200 tasks and 0.75 × margin for this kernel, "as far as the search shows" (a bound for one bet family, best found for the rest). What the evidence supports is that no policy that must learn the law has been measured within about 2 points.

**Fix:** "Under the current contract with a deterministic verdict, no measured policy comes within two points of plain K10 without swaps. The limits study does not prove parity out of reach: the kernel told the law is 3.08 points above K10 on average (best found). It excludes parity for this kernel only at 200 tasks and a loss of 0.75 × margin, as far as its search shows."

### [imprecise] 7. What limits the gap

**Claim:** K10 runs above the error bound. Held to the contract's bound it trails by 3.40 points without swaps (section 5). … At the same error level ARCI already leads.

+3.40 is right (3.404 from pack counts), but "the same error level" is not what the comparator is. The critical value is calibrated on false PASS only and then applied to both directions (`apex_supplements.decide` passes `(critical, critical)`). That cuts the comparator's worst false BLOCK to 1.59%, 1.63%, 0.97% and 0.95% by design, against bounds of 2.5% and 2.0%. Plain K10 already meets the BLOCK bound at 100 tasks (2.32% and 2.29%). My computation from pack counts, with the raised value on the PASS side only: +1.88 on all 216 (+1.11 at 100 tasks, +2.95 at 200); on independent draws +1.25 at 100 tasks and +2.40 at 200, against the reported +2.02 and +5.01. At 1.25 × margin the reported comparator moves the gap from +1.01 to +5.59 purely through the BLOCK side. The document's own second line (K10 at 2.5% at 200 tasks) has the selected map trailing by 1.45. APEX_LIMITS.md also says "None of these comparators is a valid procedure" and that with per-panel matching the previous policy stayed 2.5 points behind on the 72 settings.

**Fix:** "Against a K10 whose critical value is raised per design until its worst false-PASS rate meets the contract's bound, the selected map leads by 3.40 points without swaps. That value is applied to both directions; with only the PASS side raised the lead is about 1.9 points. With K10 held to 2.5% at 200 tasks the selected map trails there by 1.45. None of these comparators is a valid procedure." Delete "At the same error level ARCI already leads." Apply the same qualification to the last sentence of the second opening paragraph.

### [imprecise] 7. What limits the gap

**Claim:** A fixed threshold. The committed coin recovers 0.86 points.

The section is about the gap without swaps. 0.86 is the figure for all 432 alternatives. Without swaps the coin is worth +0.80 (+0.85 at 100 tasks, +0.73 at 200), per `supplements.coin.alternatives.no_swap` and the document's own section 5 table. It is expected credit, not a sampled verdict.

**Fix:** "The committed coin recovers 0.80 points without swaps (0.86 on all 432), as expected credit."

### [imprecise] 7 and 9

**Claim:** The 200-task bounds. 1/72 and 1/50 cost about 6 points at 200 tasks. / Moving to 1/40 is worth about 6 points at 200 tasks and would turn the no-swap deficit there into a lead

The differences are right: +9.99 against +3.85, +2.72 against −3.25, +17.26 against +10.95, so 6.0 to 6.3 points. They are not at equal cost. From pack counts the unit-capital line averages 19.51 launches on the 200-task alternatives against 18.30, its observed mean is above 20 in 68 of 486 settings (cost bound above 20 in 94), and its peak is 21.29. The limits study's equal-budget measures are 5.1 to 5.35 points. Section 5 concedes a refit "would give back part of the gain"; sections 7 and 9 drop that. "Would turn the deficit into a lead" is not shown for any policy that meets the launch requirement. Owner decision 2 of 16 December already says the 200-task bounds stay.

**Fix:** "With 1/40 the selected map scores about 6 points more at 200 tasks, while using 1.2 more launches on average and breaking the cost bound in 94 of 486 settings. The limits study puts the effect at about 5 points at equal budget. Whether a 1/40 policy that keeps the launch requirement would lead K10 without swaps is not measured. The owner decided on 16 December that these bounds stay; this is raised again for information."

### [confirmed] 7. What limits the gap

**Claim:** the ceiling for any valid test is 37.55% against 29.16% for K10 … This betting kernel told the law reaches 32.24%. The selected map reaches 26.95% on those settings, the previous policy 26.05% and K10 29.19%. … ARCI affords 9.5 paired rounds on average where K10 uses 10.

37.55, 29.16 and 32.24 are in the APEX_LIMITS.md section 1 table. 26.95, 26.05 and 29.19 recompute from the pack's 72 taskwise no-swap settings (26.946, 26.054, 29.188). 9.5 rounds is APEX_LIMITS.md section 6. Two notes: the paragraph gives K10 two values for the same settings (29.16 is the previous study's draws, 29.19 this study's), and 32.24 is "best found" with a bracket of 32.04 to 32.45, not a proven figure. The limits study sizes the discovery launch at "about 1 point … not isolated by any work item"; the bullet gives no size.

**Fix:** Add "(29.16% on the previous study's draws)" and "best found" after 32.24%; add "worth about 1 point by first-order arithmetic, not measured" to the discovery-launch bullet.

### [imprecise] 8. Recommendation

**Claim:** it is ahead of the previous policy in every design and at every loss.

True on the 432 alternatives: +0.48 to +1.49 in every design-by-loss-by-swap group, and ahead in all 432 individual settings. Without that qualifier it conflicts with section 6: behind in 21 of 144 historical settings (to −0.142), 0.67 more launches on the alternatives, 29 against 22 out-of-family cells above 20 launches, and higher exact-margin rates in every layout.

**Fix:** "…and on the 432 alternatives it is ahead of the previous policy in every design and at every loss, at 0.67 more launches on average. It is behind in 21 of 144 historical settings by up to 0.14 points and exceeds 20 launches in more out-of-family cells."

### [confirmed] 8. Recommendation

**Claim:** It is the first policy to pass both the primary and the historical requirement, on a registered fresh run

SLACK_RESULTS.md: the previous policy won the near-margin comparison and missed one historical setting. COMBINED_RESULTS.md: the earlier baseline met the historical criteria while K10 led near the margin (the 3.20-point deficit). No earlier study records both. One gap: SLACK_RESULTS.md told readers to "retain the previous research baseline (combined_policy.py) for the full historical criteria", and the recommendation names only `slack_stop` as replaced.

**Fix:** Add: "It also replaces `combined_policy` as the baseline for the historical criteria; the two were not compared directly."

### [imprecise] 8. Recommendation

**Claim:** Before any qualification for production, close three gaps the out-of-family suite exposed … a policy that is not fitted to the benchmark's own swap sizes and panels.

The suite did not expose a correctness gap on other swap sizes: that family is +7.16 against K10. It exposed cost there (4 cells above 20 launches). The list omits the largest correctness gap outside missing outcomes. On population C (Beta task probabilities, 10.7% no-change disagreement) at 200 tasks the selected map averages 28.8 points below K10 over 14 loss-curve alternatives, down to −58.6: K10 passes an unchanged candidate 75.4% of the time and the selected map 16.7%, retiring after about 10 launches (`loss_curve/C/200/2/0`).

**Fix:** Add a fourth item: "heterogeneous populations at 200 tasks, where the selected map retires early and trails K10 by 29 points on average (population C)". Reword the third as a consequence of the in-family fit, not a suite finding.

### [imprecise] 9. Decisions for the owner

**Claim:** The committed coin. It is worth 0.86 points with the same per-direction bounds.

0.86 is expected credit on all 432; no coin was drawn. "Same per-direction bounds" holds where the guarantee applies (worst 0.86 of the bound, against 0.65 for the deterministic verdict). In shared-round layouts 12 setting-direction pairs in 7 settings exceed their bound by up to 20%, including 100-task settings where the deterministic verdict has none. Owner decision 1 of 16 December already limits the coin to a labelled secondary.

**Fix:** "As expected credit it is worth 0.86 points (0.80 without swaps). The bounds hold with independent task draws, using up to 86% of the allowance; with shared rounds seven settings exceed a bound by up to 20%. The owner decided on 16 December that it is a secondary only."

### [imprecise] Title and opening

**Claim:** Apex results: a wider lead, the historical guard cleared, and a measured limit without swaps / On 99,600,000 fresh paired campaigns it made the correct decision on 24.92% of the 432 near-margin alternatives / The supplements show why

(1) "A measured limit" overstates: the run measured a 2.10-point deficit, and the limits study found no proven bound against the targets. (2) The 24.92% is over the 25,920,000 campaigns on the 432 alternatives, not over 99.6 million. (3) "Fresh" means new random draws from the same simulated laws and replayed historical panels the policy was fitted on. That is said in paragraph three but not where the headline number is. (4) "The supplements show why" attributes the no-swap deficit to K10's error excess. APEX_LIMITS.md section 6 says that excess accounts for about 0.6 of 3.1 points and that the stronger reading "holds only when one critical value, fitted to the worst panel, is applied to every panel". The supplement uses exactly that form, in both directions.

**Fix:** Title: "…and a remaining deficit without swaps". First paragraph: "On fresh draws from the laws it was fitted on (99,600,000 simulated campaigns, 25,920,000 of them on the 432 near-margin alternatives) it made the correct decision on 24.92%…". Replace "The supplements show why:" with "Part of the deficit is an error-rate difference:" and add the PASS-side-only figure.

### [imprecise] Opening

**Claim:** Every number below is read from [the results file](apex_results.json)

Many numbers come from elsewhere: the selection table and criteria (apex_choice.json), the audit counts (apex_oracle.json; 26,640 is in verify-build-policy.md), the chronology (commit times and run logs), the spot check (no stored record), the limits figures (APEX_LIMITS.md), and the prototype and attempt figures (protocol, reports, TUNED_LTM.md).

**Fix:** "Every scored number below is read from the results file…; selection numbers come from apex_choice.json, and the limits and prototype figures from the documents linked beside them."

### [confirmed] Headline (sections 2 and 3), recomputed from the pack

**Claim:** 24.92% against 20.62%, +4.31; without swaps −2.10; with swaps +10.71; 6,460,262 and 5,344,136 correct of 25,920,000; wrong direction 0.039% and 0.084%; worst historical −0.291; largest mean cost 19.56

From integer counts in apex_scored.json.gz: 24.9239%, 20.6178%, +4.3060; −2.1019; +10.7139; counts exact; 0.0385% and 0.0839%; worst historical `primary/oa-tool/200/3/identical/whole_round_bootstrap` at 99.645% against 99.935%; peak mean 19.5635 at `transfer/oa-tool-from201/100/2/identical`; maximum 41 launches; K10 always 20. Every row of the loss, design, size, layout and previous-policy tables also recomputes to the printed digit. Lower bounds were not recomputed independently; `apex_summary --verify` reproduces them.

**Fix:** 

### [imprecise] 5. Supplements (whole-document check)

**Claim:** On a plain loss curve K10 leads by 3.87 points, as it does without swaps in the benchmark.

The −3.87 average is right but hides its make-up. By population and task count (my computation from the 112 loss-curve alternatives): A +1.76 and −1.68, B +1.07 and −0.44, D +0.36 and −1.37, C at 100 tasks −1.82, C at 200 tasks −28.83, with single cells to −58.6. This is not the benchmark's 2-point no-swap pattern. Over the whole suite the selected map is ahead of K10 in 105 of 212 alternative cells, behind in 100 and level in 7.

**Fix:** "On a plain loss curve K10 leads by 3.87 points on average. Seven of the eight population-by-size groups are within 2 points; on the high-disagreement population C at 200 tasks the selected map retires after about 10 launches and trails by 28.8 points on average, by up to 58.6."

### [wrong] 5. Supplements (whole-document check)

**Claim:** In layouts with shared rounds 12 settings exceed their bound, by up to 20%. / exceed it in five shared-round settings

Same counting error as in section 6. The coin's 12 entries are setting-direction pairs in 7 distinct settings (one mixture50, six whole-round, two of them at 100 tasks). The 1/40 line's five entries are pairs in 3 distinct settings. Source: `supplements.coin.boundary_settings_above_bound` and `supplements.unit_capital_200.boundary_settings_above_bound`.

**Fix:** "…7 settings (12 setting-direction pairs) exceed their bound, by up to 20%." and "…exceed it in three shared-round settings (five pairs)."

### [unsupported] 3. Requirements (whole-document check)

**Claim:** The spot check redrew 14 settings and matched 1,320,000 replications exactly.

No stored record of this run exists. bench/apex_notes/run-scored.log has no `Matched` line, and the only spot-check record in the repository is the harness trial (11 settings, 220,000 replications, work-build-harness.md). The numbers are consistent with the registered rule: I computed the selected indices without redrawing and got 14 settings and 1,320,000 campaigns.

**Fix:** Commit the spot-check output to bench/apex_notes and cite it, or write "The spot check (14 settings, 1,320,000 campaigns) was run by the author; its output is not stored."

### [imprecise] 1. Chronology (whole-document check)

**Claim:** Pushed (UTC) 16 Dec 21:42:35 / 22:11:29 / 22:31:35; Latest round at push 6734269 for the second stage

The three times equal the committer timestamps of b4c5e568, f786e615 and d15bd887 to the second, so the column records commit times; a push comes after its commit. They are consistent with the drand rounds and run logs: with 30-second rounds, each round was fetched about 12.5 to 14.5 minutes after its commit. The second stage's "latest round at push" (6734269) is not recorded in the working notes, which give only 6734211 and 6734309.

**Fix:** Head the column "Registration committed (UTC); pushed directly after" and note that the push record on the pull request is the reference for the actual push times.

## missing

- Per-setting spread on the 432 alternatives. The selected map is behind K10 in 161 of 432 settings (ahead in 271; 256 leads supported by their lower bound). The worst is −11.57 points at `primary/an-tool/200/3/near_below/whole_round` (lower −12.5), with four more 200-task `an-tool` settings between −10.6 and −11.5. Source: `requirements.stress` in apex_results.json, confirmed from pack counts. The document gives pooled gaps only.
- Out-of-family, population C at 200 tasks. The selected map averages 28.8 points below K10 over 14 loss-curve alternatives, down to −58.6 (`loss_curve/C/200/2/0`: K10 75.4%, selected 16.7%, mean 10.3 launches). Over the suite it is ahead of K10 in 105 of 212 alternative cells and behind in 100. Section 6 and recommendation 4 do not mention it.
- The error-matched comparator is tightened in both directions with a value calibrated on false PASS only. Its worst false BLOCK falls to 0.95% to 1.63% against bounds of 2.0% and 2.5%. With only the PASS side raised, the no-swap lead is +1.88 instead of +3.40 (+1.11 instead of +1.88 at 100 tasks, +2.95 instead of +5.54 at 200); my computation from pack counts. The cautions paragraph says only "only false PASS is matched", which reads as a caveat against ARCI when the effect favours it.
- The limits study's own qualifications of matched comparators are not carried over: "None of these comparators is a valid procedure"; K10's excess error accounts for about 0.6 of 3.1 points; with each panel held to 2.5% the previous policy stayed 2.5 points behind on the 72 settings.
- At 100 tasks and 3 points the selected fitted candidate `plus(6,-12)` is indistinguishable on the selection draws from the unfitted monotone `shift(5,14)`: 432 gap +6.18 against +6.19, no-swap −1.09 against −1.11, peak 19.582 against 19.572. Criterion 5 picked the fitted one by 0.02 points at 20,000 draws per setting. work-build-policy.md already said the fitted integers "buy nothing there" and carry historical losses that non-negative shifts cannot have.
- The selection passed criterion 3 by 0.012 points (worst development bound −0.438 against the −0.45 limit). The numbers are printed in section 1, but the thinness of the pass is not stated in section 6.
- The selected map spends more of the error allowance than the previous policy. Its worst exact-margin rate is higher in every layout and direction (for example taskwise 100-task false PASS 1.62% against 1.55%; whole-round 200-task false BLOCK 2.26% against 2.17%), the worst directional check is at 0.81 of its limit against 0.79, and the wrong-direction rate on the alternatives is 0.039% against 0.037%.
- The whole-round false BLOCK exceedance at `primary/oa-tool/200/2/uniform_m/whole_round` (2.262% against 2.0% on 60,000 draws) is about 4.6 standard errors above the bound, so it is a real exceedance under shared rounds and not sampling noise. The guarantee does not cover that layout, but the document describes the rates only as "observed".
- The 1/40 sensitivity is not at equal cost: 19.51 mean launches against 18.30 on the 200-task alternatives, observed mean above 20 in 68 of 486 settings. Sections 7 and 9 quote "about 6 points" without this; the limits study's equal-budget figure is about 5.
- The second matched line also overshoots its bound on the scored draws: K10 at 2.5% at 200:2 realised 2.505% false PASS. The document reports only the 1.395% against 1.389% case.
- Sections 9.2 and 9.3 reopen two matters the owner decided on 16 December (the coin is a secondary only; the 200-task bounds stay) without saying those decisions are on record.
- Portability. Pack and summary digests cover floats, so the checks are expected to pass only on the registered container. This repeats the weakness APEX_REVIEW.md found in the previous study and bears directly on recommendation 5 (independent qualification).


---

