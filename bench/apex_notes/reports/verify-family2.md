# Independent check

## Overall

# Adversarial verification of slack_plus (in-family refit of slack_stop's stopping)

**Verdict.** The measurements hold. I could not refute validity, the headline tables, the guard-cell repair, the budget or the boundary rates, and the stated commands reproduce stored outputs exactly. Three things need correcting:

1. More historical settings carry small real losses against slack than reported.
2. The "launches are cheap" argument is wrong at the margin: about half of the no-swap gain is available from one unfitted integer.
3. At 100:3 the fitted policy is no better than that one integer at the same peak cost.

Everything below is tuning-stream output on domain `apex-review/2/verify-family/...`, not evidence. I wrote only under `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-family/`. The first agent's directory is unchanged (policy checksums match, no file newer than its report) and the repository is clean.

## What holds

**Validity.**
- My own exact replay (`vf_exact.py`) subclasses the repository's scalar `State` and implements the futility rule from the report's section 3B, not from `PlusState`. The driver takes both bets before it hands over the round.
- It agrees with the vectorized path on verdict and launches in **22,000 of 22,000** campaigns over 55 settings (10,688 look retirements, 2,838 futility stops, 8,028 crossings, 446 full-length runs).
- On 1,375 of those campaigns I recomputed both wealths from the background formula with my own Fractions. They match exactly, the shifts sum to zero, the smallest per-task factor seen is exactly 1/64, and every verdict has wealth ≥ 40.
- The capitals are 1, 1 at 100 tasks and 5/9, 4/5 at 200 tasks.
- Replacing every round after a campaign's stop with random outcomes changed 0 of 22,000 results on the vectorized path.
- Their `consist` check, rerun with the final table (they had used an intermediate one): 0 mismatches of 96,000.

**Headline table, fresh seeds, all 1,084 settings at 20,000 draws (historical 24,000), same draws for all three policies.**

| group | plus − slack, theirs | mine (se) | plus − K10, mine | slack − K10, mine | launches plus / slack |
|---|---:|---:|---:|---:|---|
| no swap, 216 | +0.67 | +0.69 (0.01) | −2.29 | −2.98 | 17.83 / 17.39 |
| with swap, 216 | +0.57 | +0.56 (0.01) | +10.49 | +9.93 | 17.79 / 17.25 |
| all 432 | +0.62 | +0.62 (0.00) | +4.10 | +3.48 | 17.81 / 17.32 |
| no swap 0.5m / 0.75m / 1.25m | +1.06 / +0.45 / +0.50 | +1.10 / +0.45 / +0.50 | −3.29 / −4.57 / +0.97 | −4.39 / −5.02 / +0.47 | |
| no swap 100:2 / 100:3 / 200:2 / 200:3 | +0.47 / +0.71 / +0.84 / +0.72 | +0.49 / +0.71 / +0.86 / +0.75 | −1.67 / −1.30 / −4.16 / −2.69 | | |
| no swap, 100 / 200 tasks | | +0.60 / +0.80 | −1.49 / −3.42 | −2.09 / −4.23 | |
| historical, 144 | +0.17 | +0.18 (0.01) | +3.70 | +3.52 | 15.10 / 15.07 |
| synthetic, 320 | +1.83 | +1.82 (0.01) | +42.11 | +40.29 | 16.61 / 15.82 |

The gain survives in full, including at 100:2 where their check stream had been reused. Two of 432 alternatives are below slack; the worst is −0.07.

**Cost.**
- Worst mean over all 1,084 settings is **19.49 ± 0.07** (oa-tool-from201 200:2 swap_half_m whole_round). None is over 19.6; 11 are over 19.3. Slack's worst is 19.28 with none over 19.3.
- A Bonferroni upper bound over the 1,084 settings is 19.75.
- By design the worst is 19.36 / 19.46 / 19.49 / 19.26.
- Mean launches over all settings are 16.53 against 16.00; 958 settings cost more, by up to +1.85.

**Guard cell**, 200,000 fresh draws:

| | slack_plus | slack | K10 |
|---|---:|---:|---:|
| correct | 73.49% | 72.88% | 73.62% |
| gap to K10 | −0.13 ± 0.08 | −0.74 ± 0.08 | |
| launches | 19.44 | 19.33 | 20 |

slack_plus − slack is +0.61 ± 0.03. Pooled with their 200,000 the gap to K10 is about −0.22 ± 0.06, so the −0.60 target is met.

**Boundary rates**, 92 valid-layout exact-margin settings at 20,000 draws: the worst is 0.69 of its bound.
- 100 tasks: false PASS 1.74%, false BLOCK 1.59%, against 2.5%.
- 200 tasks: false PASS 0.96% against 1.39%, false BLOCK 1.36% against 2.0%.
- Shared-round layouts exceed the 200-task bounds for both policies (plus 1.44 / 2.16, slack 1.41 / 2.06). This is sensitivity only, as reported.

**Other confirmations.**
- The policy files match section 3: only the 11 named blocks change, Δ is in −13..13, no clip is hit, non-zero Δ counts are 379 / 390 / 332 / 267, and active thresholds are 39 / 33 / 16 / 39.
- Removing the futility looks breaks the budget (worst 20.97, 30 settings over 20 at 4,000 draws).
- No script uses a forbidden domain or the scored pack.

**Reproducibility.**
- `sp_fit.py 100:2` with the F bound set back to 95 reproduces `pol_v4_100_2.npz` bit for bit from the fit streams.
- `sp_select.py` reproduces three final policies and picks "swap+45" at 100:3, so the hand override is as described.
- `sp_check.py` and `sp_report.py` reproduce `off_check_final.json`, `check_final.log` and `report_final.txt` exactly.
- `sp_final.py` replay and redraw-hist reproduce their logs.
- `sp_gen.py` and `sp_gen2.py` run at smoke size.

## What does not hold as stated

**1. Historical losses against slack.** The report names four 200:3 settings.
- At 20,000 draws on all 144 settings, 13 are significantly below slack (2 se), in all four designs.
- At 100,000 draws on the worst eight, seven are real: −0.160 ± 0.013 (oa-tool 200:3 swap75), −0.149 ± 0.015 (an-tool 100:2 swap50), −0.128 ± 0.025 (oa-tool 200:3 uniform_2m), −0.123, −0.113, −0.104, −0.084.
- None is beyond −0.2, so target (2) still holds, with about 0.04 of room.

**2. "Launches are cheap, about 0.15 points per launch."** That is the average over 21 extra launches. At slack's retirement boundary a launch is worth about 1.1 points on the alternatives. Raising every finite slack cut by one integer δ, with no fitting, on the same draws (4,000 per setting):

| δ | no swap | with swap | mean launches on alternatives |
|---:|---:|---:|---:|
| +5 | +0.52 | +0.56 | 17.81 |
| +6 | +0.62 | +0.66 | 17.90 |
| slack_plus | +0.69 | +0.59 | 17.82 |

This comparator can never lose a historical campaign to slack. At matched peak cost per design:

| design | slack_plus, no swap | cuts + δ at about the same peak |
|---|---:|---:|
| 100:2 | +0.49 | about +0.1 (δ = 1) |
| 100:3 | +0.71 (peak 19.44 ± 0.08) | +0.74 (δ = 5, peak 19.37 ± 0.05); +0.88 (δ = 6, peak 19.49 ± 0.06) |
| 200:2 | +0.85 | about +0.4 (δ = 4) |
| 200:3 | +0.77 | about +0.2 (δ = 2) |

The 100:3 and 200:2 peaks were re-drawn at 20,000. The refit is a real reallocation in three designs. Weighted over the 216 settings, about +0.4 of the +0.69 comes from spending slack's unused peak headroom, and the 4,560 fitted integers buy roughly +0.3.

**3. 100:3.** This is the design with the hand override, and its 1,140 fitted integers do no better than δ = 5 or 6.

**4. Selection criterion 3.** Three more settings sit near the limit, not one:
- transfer/oa-tool-from201 200:3 identical: −0.356 ± 0.019
- primary/oa-tool 200:3 identical: −0.340 ± 0.020
- transfer/an-tool-from401 100:3 identical: −0.277 ± 0.017

All three beat slack (−0.443, −0.543, −0.377), but first-stage bounds at 20,000 draws will fall near −0.45.

## Commands

```
cd /home/user/agent-reliability-ci
V=/tmp/claude-0/s/647859284058/scratchpad/apex/verify-family
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.:$V ; PY=".venv/validator/bin/python -B"
$PY $V/vf_exact.py 400 12 25
$PY $V/vf_run.py main 4000 $V/main_100.json 100:2 100:3        # likewise main_200.json 200:2 200:3
$PY $V/vf_run.py full16k 16000 $V/full16k_100_2.json 100:2 --keys $V/keys_nonhist.json --noabl   # one per design
$PY $V/vf_run.py hist20k 20000 $V/hist20k.json --keys $V/keys_hist_all.json --noabl
$PY $V/vf_run.py guard 200000 $V/guard200k.json --keys $V/keys_guard.json --noabl
$PY $V/vf_run.py histdeep 100000 $V/histdeep_worst8.json --keys $V/keys_hist_worst8.json --noabl
$PY $V/vf_report.py $V/main_100.json $V/main_200.json $V/full16k_*.json $V/hist20k.json ; $PY $V/vf_hist.py $V/hist20k.json
$PY $V/vf_uni2.py uni-all 4000 $V/uni_100.json 3,4,5,6 100:2 100:3 ; $PY $V/vf_uni_match.py
$PY $V/vf_oof.py 6000 $V/oof.json
```

Stored tables are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-family/final_tables.txt`. The reruns of their commands are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-family/copy/`.

## Findings

- **confirmed** — Validity: every stake, shift and stop decision uses completed rounds only; the 200-task capitals are right; retirement freezes both wealths.
  Own exact replay written from the report's section 3 (vf_exact.py, subclass of the repository's scalar State, bets taken before the round is revealed): 0 mismatches of 22,000 campaigns over 55 settings against the vectorized path (10,688 look retirements, 2,838 futility stops, 8,028 crossings, 446 full-length). On 1,375 campaigns both wealths were recomputed from the background formula with my own Fractions and match exactly; shifts sum to zero; the smallest per-task factor is exactly 1/64; every verdict has wealth >= 40; capitals 1,1 and 5/9, 4/5 asserted. Scrambling all rounds after the stop changed 0 of 22,000 vectorized results. Their consist check rerun with the final table: 0 of 96,000.
- **confirmed** — Headline gains on the check stream: +0.67 no-swap, +0.57 with swap, +0.62 on all 432 against slack; +4.07 against K10 on the 432 (slack +3.45); historical +0.17; synthetic +1.83.
  Fresh seeds, all 1,084 settings at 20,000 draws (historical 24,000), same draws: no-swap +0.69 (se 0.01), swap +0.56, all 432 +0.62; against K10 +4.10 (slack +3.48); no-swap against K10 -2.29 (slack -2.98); historical +0.18; synthetic +1.82. By design no-swap +0.49 / +0.71 / +0.86 / +0.75. No shrinkage, including at 100:2 where their check stream had been reused. Only 2 of 432 alternatives are below slack (worst -0.07).
- **confirmed** — Target (1): peak mean cost at most 19.6 at 20,000 draws, shown on the 30 most expensive settings; worst 19.48.
  I ran all 1,084 settings at 20,000 or more, not a selected 30. Worst 19.49 +- 0.07 (stress/transfer/oa-tool-from201/200/2/swap_half_m/whole_round); none over 19.6; 11 over 19.3 (slack none, worst 19.28). Bonferroni upper bound over all settings 19.75. Worst by design 19.36 / 19.46 / 19.49 / 19.26. Mean launches over all settings 16.53 against 16.00; 958 settings cost more.
- **confirmed** — Guard cell at 200,000 draws: slack_plus - K10 = -0.30 +- 0.08, slack - K10 = -0.90, slack_plus - slack = +0.60 +- 0.03, launches 19.42 against 19.31.
  My 200,000 fresh draws: slack_plus 73.49%, slack 72.88%, K10 73.62%; slack_plus - K10 = -0.13 +- 0.08, slack - K10 = -0.74 +- 0.08, slack_plus - slack = +0.61 +- 0.03, launches 19.44 against 19.33. Pooled with theirs the gap to K10 is about -0.22 +- 0.06. The -0.60 target is met.
- **corrected** — No historical setting is more than 0.2 below slack; only four 200:3 settings carry small significant losses (0.15 to 0.175).
  The -0.2 limit holds, but the count is understated. At 20,000 draws on all 144 settings, 13 are significantly below slack at 2 se, in all four designs. At 100,000 draws on the worst eight, seven are real: -0.160 +- 0.013 (challenge/oa-tool/200/3/swap75), -0.149 +- 0.015 (challenge/an-tool/100/2/swap50), -0.128 +- 0.025 (primary/oa-tool/200/3/uniform_2m, where their redraw read -0.03), -0.123 (oa-tool 200:3 swap50), -0.113 (oa-tool-from401 100:3 identical), -0.104 (an-tool 100:2 swap75), -0.084 (clinc 200:2 identical). The margin to -0.2 is about 0.04.
- **corrected** — No historical setting is more than 1 point below K10; only primary/oa-tool/200/3/identical is borderline for selection criterion 3; criterion 4 was not computed.
  None is below -1 (144 settings at 20,000). After the guard cell, three settings are near the limit, at 100,000 draws: transfer/oa-tool-from201/200/3/identical -0.356 +- 0.019, primary/oa-tool/200/3/identical -0.340 +- 0.020, transfer/an-tool-from401/100/3/identical -0.277 +- 0.017. All three beat slack (-0.443, -0.543, -0.377), but first-stage lower bounds at 20,000 draws land near -0.45, so the second stage will be needed for three or four settings. I computed criterion 4: the weakest of the 12 endpoints is primary/identical at +0.84 +- 0.04 (slack +0.68), so it passes.
- **confirmed** — Boundary error rates on valid layouts stay inside the bounds; shared-round layouts exceed the 200-task bounds for both policies.
  92 valid-layout exact-margin settings at 20,000 draws: worst ratio to the bound 0.69. 100 tasks: false PASS 1.74%, false BLOCK 1.59% (bound 2.5%). 200 tasks: false PASS 0.96% (bound 1.389%), false BLOCK 1.36% (bound 2.0%). Shared rounds at 200:2: plus 1.44 / 2.16, slack 1.41 / 2.06, sensitivity only. Their report table printed two of the four shared-round rows; the stored table has all four and none of the omitted rows exceeds a bound.
- **confirmed** — Design as described: 11 effect blocks corrected, Delta in -13..13, no clip hit, futility tables as printed, 1,140 fitted integers per design.
  Read from pol_final_*.npz: only blocks (2,4,5,6,10,13,14,16,21,22,25) differ from slack, every difference is 16 x Delta, Delta ranges -12..13 and -13..13, no +-600 clip, non-zero Delta 379 / 390 / 332 / 267, active thresholds 39 / 33 / 16 / 39, tables equal to the report; slack's config and cuts are unchanged.
- **confirmed** — Fitting used only the fit streams; results are reported on the check stream; the 100:3 table was overridden by hand; the other designs' check streams were looked at once.
  sp_fit.py at 100:2 on fit+fit-hist (F bound set back to 95, as stated) reproduces pol_v4_100_2.npz bit for bit. sp_select.py reproduces the final policy at 100:2, 200:2 and 200:3 and picks swap+45 at 100:3. File times put the 100:3 override before the check run. sp_check.py and sp_report.py reproduce off_check_final.json and report_final.txt exactly. Whether an intermediate table was also looked at on the check stream cannot be checked from files; my fresh seeds show no shrinkage either way.
- **confirmed** — The stated commands run.
  Run from a private copy: sp_fit.py (100:2), sp_select.py, sp_check.py, sp_report.py, sp_final.py consist, replay 300 (0 of 3,600, same stop counts as their log) and redraw-hist (same numbers), sp_gen.py and sp_gen2.py at smoke size. Not rerun: sp_gen at full size, sp_fit for the other three designs, the redraw-top and guard commands (my independent seeds agree with their results). diag_guard.py fails as left on disk (AttributeError: Data has no attribute reps); with a one-line fix it reproduces the section 2 numbers.
- **confirmed** — Corrections and futility looks are complementary: removing the futility looks breaks the budget (worst 20.7 / 20.8 / 20.6 / 21.2).
  Effects-only arm scored with the repository's own score_with on all 1,084 settings at 4,000 fresh draws: no-swap +0.90 at 18.54 launches, worst 20.52 / 20.68 / 20.83 / 20.97 by design, 30 settings over 20.
- **corrected** — Launches are cheap in power terms, about 0.15 points per launch; the gain is mainly a reallocation that stopping alone could not otherwise deliver.
  0.15 is the average over 21 extra launches. At slack's retirement boundary a launch is worth about 1.1 points on the alternatives. Raising every finite slack cut by delta (no fitting, same draws, 4,000 per setting) gives no-swap +0.52 and swap +0.56 at delta 5, +0.62 and +0.66 at delta 6, against slack_plus +0.69 and +0.59 at the same mean launches, and it cannot lose a historical campaign to slack. At matched peak per design: 100:2 slack_plus +0.49 against about +0.1; 200:2 +0.85 against about +0.4; 200:3 +0.77 against about +0.2; 100:3 +0.71 against +0.74 (delta 5, peak 19.37 +- 0.05) or +0.88 (delta 6, peak 19.49 +- 0.06, slack_plus peak 19.44 +- 0.08). The refit is a real reallocation in three designs and adds nothing at 100:3. About +0.4 of the +0.69 comes from spending slack's unused peak headroom.
- **confirmed** — Outside the family was not measured; overruns are expected to get somewhat worse.
  My own 96 panel-based laws (8 laws, 6 designs, taskwise and whole-round, 6,000 draws): slack_plus has a mean over 20 launches in 44 cells, slack in 40; worst 29.73 against 29.52; mean 19.55 against 19.37. Cells that slack held under 20 go over at 200:2 (one swap pair 19.53 to 21.68, k/3 gains 18.98 to 21.23). At 200:3 the futility looks cut cost (28.33 to 25.31) but cost 2 to 4 points of correctness (k/3 swap -3.9). Worst deficit to K10 is -31.5 (slack -32.1). Wrong-direction verdicts are at most 0.13%.
- **unverified** — For a robust candidate: no constant depends on the swap size, a panel identity or a benchmark pass rate; the tuning-wide family was frozen and does not copy apex-oof/1.
  Not applicable to this work item. slack_plus is the in-family candidate and its report says the opposite: the guard cell has its own fitting target reached through pass-rate bins, and the hard-coded swap size in slack's forecaster is untouched. It must not be presented as the size-free variant.
- **unverified** — Section 7 history (versions v1 to v6, the effects-only fit at 100:2) and the fits of the other three designs.
  I did not rerun the abandoned versions or refit 100:3, 200:2 and 200:3. The stored v4 logs and my selection rerun are consistent with the account.

## Defects

1. **No matched-peak baseline.** The report compares slack_plus only with slack, which leaves 0.3 to 0.5 launches of peak headroom unused. A one-integer shift of slack's cuts recovers about +0.4 of the +0.69 no-swap gain. The "0.15 points per launch" argument is an average and is wrong at the margin by about a factor of eight.
2. **100:3.** The 1,140 fitted integers plus a hand-picked table edit do no better than raising slack's cuts by 5 or 6 at the same peak, and they add small historical regressions that the shift cannot have.
3. **Historical regressions understated.** At least seven settings in all four designs lose 0.08 to 0.16 points against slack, not four at 200:3. The worst is −0.160 ± 0.013, about 0.04 from the −0.2 limit. Their 20,000-draw redraw of primary/oa-tool/200/3/uniform_2m (−0.03) was a lucky draw; mine reads −0.24 ± 0.06 at 20,000 and −0.128 ± 0.025 at 100,000.
4. **Budget shown only on a selected 30.** The claim was correct, but it took my full 20,000-draw run to establish it. The margin is thin: worst 19.49, Bonferroni bound 19.75.
5. **Criterion 3.** One borderline setting is named; there are three more near the limit besides the guard cell. Criterion 4 was not computed (it passes).
6. **Fast-path consistency check used an intermediate table.** With the final table it also passes, 0 of 96,000.
7. **`diag_guard.py` does not run as left on disk.** It needs `D.reps`, which `sp_off.Data` no longer has.
8. **Shared-round table incomplete.** The report prints two of four rows. Nothing unfavourable was hidden.
9. **No integer artefact.** No lock file, digest or `Policy` extension exists for the futility table. This was disclosed.
10. **Outside the family, slack_plus is slightly worse than slack on budget.** 44 against 40 of my 96 cells exceed 20 launches. Disclosed as expected, but not measured.

## Missed

1. **The trivial comparator.** Slack with every finite cut raised by one integer per design is monotone (it can never lose a campaign slack wins), has zero fitted parameters and reaches +0.5 to +0.6 on the alternatives at slack_plus's mean launches. It should be a registered candidate. The selection rule's criterion 5 otherwise rewards whichever candidate spends more of the headroom between slack's 19.3 peak and the 19.75 limit.
   - At 200:2, δ = 10 reads +0.94 no-swap at a peak of 19.71 ± 0.05.
   - At 100:3, δ = 6 reads +0.88 at 19.49 ± 0.06.
   - These are 4,000-draw paired estimates with peaks re-drawn at 20,000 on 16 settings, so they need their own check.
2. **Where the fitted gain is real.** The reallocation beats the comparator at 100:2 (+0.49 against about +0.1), 200:2 (+0.85 against about +0.4) and 200:3 (+0.77 against about +0.2). In all three, slack_plus's peak rises by only 0.08 to 0.3 launches.
3. **Selection criteria on fresh draws.** Criterion 4 passes: the weakest of the 12 endpoints is primary/identical at +0.84 ± 0.04 (slack +0.68). Criterion 3 will need second-stage draws for the guard cell and three "identical" settings (two oa-tool 200:3, one an-tool-from401 100:3). slack_plus is better than slack on each of them.
4. **Outside-family behaviour.** The 200:3 futility table trades correctness for launches (−2 to −4 points on concentrated-loss and swap laws while saving 1 to 3 launches). The 200:2 and 100:3 policies push laws that slack held under 20 launches over the budget.
5. **Simultaneous budget statement.** With all 1,084 settings at 20,000 draws, every Bonferroni upper bound is at or below 19.75. The 0.75m weakness is essentially unchanged (−4.57 against K10, from −5.02), so the protocol's no-swap goals remain unmet by a wide margin: −2.29 against −1.5 overall, −1.49 against −0.5 at 100 tasks.

## Recommendation

Build an exact integer implementation only for 100:2, 200:2 and 200:3, as per-design candidates next to slack_stop. Do not build 100:3 as fitted.

**Why the three designs are worth building.** In each of them slack_plus:
- is valid;
- reproduces on fresh seeds (+0.49 / +0.86 / +0.75 no-swap);
- beats an unfitted shift of slack's cuts at the same peak;
- repairs the guard cell (about −0.2 against K10, from about −0.8);
- stays under 19.5 launches on every setting;
- keeps every historical setting within 0.16 of slack.

**What must change first.**
1. **Register "slack with all finite cuts + δ" as a candidate in every design.** Compare candidates at matched peak cost. At 100:3, use that comparator (δ = 5 or 6) in place of the fitted policy unless a refit beats it at the same peak.
2. **Add the missing artefact.** The futility table needs an integer lock file, a digest and a `Policy` extension, with float-edge campaigns settled by exact replay.
3. **Plan second-stage draws for criterion 3.** Four settings will need them: the guard cell and three "identical" settings whose gaps to K10 are −0.28 to −0.36.
4. **Record the regressions and the margin.** Seven or more historical settings lose 0.08 to 0.16 against slack. The peak is 19.49, against slack's 19.28.
5. **Label the policy in-family only.** It adds 4,560 fitted integers and a target specific to the guard cell, and on my outside-family laws it exceeds 20 launches slightly more often than slack (44 against 40 of 96 cells, worst 29.7). It cannot serve as the size-free variant.

**Expectation.** The gap to K10 on the no-swap alternatives moves from about −3.0 to about −2.3, and the 0.75m gap from −5.0 to −4.6. The protocol's −1.5 goal is not reachable this way.
