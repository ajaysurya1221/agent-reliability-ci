# Independent check

## Overall

## Verdict

The report's measured numbers hold on fresh seeds and the validity claim holds. Two headline readings do not survive: the budget is not held outside the families the author measured, and the "+1.08 over slack" gain is specific to the author's own family. The author's recommendation (do not select apex_b) is right, for more reasons than the report gives.

Everything below is tuning-stream output on domain `apex-review/2/verify-robust`, not evidence. Nothing was written in the repository; `git status` is clean.

## What holds

- **Validity.** I wrote an independent sequential replay from the report's section 2 text, not from the author's code. The policy function receives only completed rounds; wealth is exact integers; capitals are 1/1 at 100 tasks and 5/9, 4/5 at 200.
  - 0 mismatches in 9,800 campaigns against the vectorised path or the scalar state: 3,600 benchmark, 2,400 tuning-wide, 800 missing-arm, 3,000 on my own laws including non-stationary ones.
  - The 4 numerically borderline campaigns in my benchmark run also replay identically.
  - The smallest per-task factor either outcome could produce was exactly 1/64, never below.
  - Two deliberately wrong replays (forecaster lagged one round; stake variance ×1.3) give 22 and 31 mismatches in 150, so the check has power.
- **Benchmark, 1,084 settings × 2,000 on my seeds.** Every group matches to within about 0.1 to 0.4 points (table below). Worst mean launches 18.61; none over 19.6. apex_b beats slack in 0 of 432 alternatives.
- **Historical guard.** All 144 re-drawn at 20,000: 95 are more than 1 point below K10 (slack 0), worst −13.94; 93 lose more than 3 points against slack, none gains.
- **Guard cell, 100,000 campaigns.** apex_b −11.24 (se 0.14) against K10; slack −0.68 (0.11); forecaster-only +0.08 (0.11) at 19.43 launches; retirement-only −16.60.
- **Boundary errors.** All inside bounds at 2,000 draws. The 12 highest re-drawn at 40,000: largest share of a bound 0.58 under independence, 0.79 under shared rounds.
- **tuning-wide/1 on my draws.** Worst 18.63, none over 19.6; +1.01 against slack on 160 laws; slack has 14 laws over 20 (worst 32.14); K10 ahead by 7.4.
- **Ablations and the loose cut** reproduce (forecaster-only −2.02 on the 432, retirement-only −4.10 and −9.02 on historical; loose cut −3.47 against slack with 6 settings over 20).
- **Commands.** All stated commands that I ran work. Re-running the four benchmark jobs and `bench_report.py` reproduces the stored report byte for byte. Rebuilding tuning-wide/1 from its script gives the identical file.

## What does not hold

1. **The budget is not held on ordinary laws outside the author's families.** I froze my own family (vr-own/1, 1,100 laws) before running apex_b on it.
   - On the 1,060 stationary laws at 2,000 draws: 13 over 19.6 and 3 over 20.
   - Re-drawn at 20,000: stable tasks (85% always pass, 15% never) with every candidate pass removed independently, at 100:2, cost 20.25, 20.53 and 20.17 launches at loss 1.5m, 1.6m and 1.75m (se 0.05 to 0.07).
   - Nine laws are above 19.6 beyond two standard errors.
   - A follow-up grid (192 points × 4,000) shows a ridge at 100:2 for loss 1.5m to 1.8m, whatever the pass share: 12 of 48 points over 20, worst 20.64 (20.56 ± 0.06 at 20,000).
   - Peaks elsewhere: 19.95 at 200:2, 19.78 at 100:3, 18.97 at 200:3.
   - tuning-wide/1 has no stable-population diffuse law at 100:2 in that loss range, so the cut was tuned to a sample that missed the peak. Holding 19.6 there needs an early cut near −0.70 instead of −0.85.
   - Slack is worse on the same family: 220 of 1,060 laws over 20, worst 33.4.
2. **Round-structured laws break it badly.** Deterministic alternation of the loss between 0 and 2m by round, on low-noise populations, costs 23.7 to 30.8 launches (slack 13 to 18). Random candidate-arm shocks reach 21.5. These are a cost sensitivity; the shock laws violate conditional independence.
3. **The "+1.08 over slack" gain does not transfer.** On my 1,060 stationary laws apex_b scores 45.32 against 49.85 for slack and 48.94 for K10. It is behind slack in all four designs, and by 2.36 even on the 840 laws where slack stays within 20 launches.
4. **Exposure of apex-oof/1.** tuning-wide/1 itself is not a copy. But five of the deterministic surrogate laws are near-replicas of apex-oof/1 concentrated-loss cells on population B, and one of them is the binding constraint for the early cut.
5. **Two statements in the ablation section are wrong or noise.** Details in the findings.

## Key numbers, mine against theirs

| quantity | mine | theirs |
|---|---:|---:|
| 432 alternatives, apex_b − slack | −6.49 | −6.42 |
| no swap / with swap, apex_b − slack | −3.56 / −9.42 | −3.50 / −9.34 |
| 432 alternatives, apex_b − K10 | −2.89 | −2.95 |
| historical / synthetic, apex_b − slack | −7.21 / −2.84 | −7.20 / −2.77 |
| benchmark worst mean launches | 18.61 | 18.63 |
| historical more than 1 below K10, 20,000 draws | 95 | 97 |
| guard cell, apex_b − K10 | −11.24 | −11.40 |
| guard cell, slack − K10 | −0.68 | −0.88 |
| tuning-wide/1, apex_b − slack, 160 laws | +1.01 | +1.08 |
| tuning-wide/1 worst launches | 18.63 | 18.75 |
| my own family, worst stationary law at 20,000 | 20.53 | not measured |
| my own family, apex_b − slack | −4.53 | not measured |

## Reproduce

```
cd /home/user/agent-reliability-ci
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
V=/tmp/claude-0/s/647859284058/scratchpad/apex/verify-robust2
export PYTHONPATH=src:.:$V ; PY=".venv/validator/bin/python -B"
$PY $V/vr_exact.py 150 bench ; $PY $V/vr_exact.py 200 wide ; $PY $V/vr_exact.py 100 miss
$PY $V/vr_exact_own.py 100 ; $PY $V/vr_mutant.py
for d in 100:2 100:3 200:2 200:3; do $PY $V/vr_bench.py $d; done ; $PY $V/vr_report.py
$PY $V/vr_hist.py hist 20000 100:2,100:3 ; $PY $V/vr_hist.py hist 20000 200:2,200:3
$PY $V/vr_hist.py guard 100000 ; $PY $V/vr_hist.py boundary 40000 12
$PY $V/vr_wide.py 2000 300
$PY $V/vr_own.py run 2000 SCWFPN 100 ; $PY $V/vr_own.py run 2000 SCWFPN 200:2 400 ; $PY $V/vr_own.py run 2000 SCWFPN 200:3 400
python3 $V/vr_ownrep.py 30 ; $PY $V/vr_redraw.py 20000 18
$PY $V/vr_scan.py 4000 ; $PY $V/vr_peak.py 20000 ; $PY $V/vr_shock.py 4000
$PY $V/vr_loose.py ; $PY $V/vr_stake.py
```

Notes on my own runs:
- `vr_own.py build` refuses to overwrite the frozen `vr_own_1.json` (law-list SHA-256 `1d231655…`).
- The first 200-task run of my family hit the background time limit and was lost; K10 is slow on these laws. I re-ran it with K10 on the first 400 campaigns only.
- I stopped my first 20,000 re-draw after 8 laws and finished the rest without K10.
- Files are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-robust2/`; `copy/` is an unmodified copy of the author's code.

## Findings

- **confirmed** — Validity: every stake, shift and stop for round t depends on completed rounds only; 200-task capitals are 5/9 and 4/5; exact replay agrees with the vectorised path
  My replay (vr_replay.py) was written from the report's section 2 text. Its decide() receives only the list of completed rounds and is called before the next round is read; wealth is exact integers with my own evaluation of the product. 0 mismatches in 9,800 campaigns: 3,600 benchmark (24 randomly chosen settings, all four designs), 2,400 tuning-wide, 800 missing-arm (against the author's scalar state), 3,000 on my own laws including alternating ones. The 4 edge-flagged campaigns of my benchmark run replay identically. Smallest possible per-task factor seen is exactly 1/64. Two mutated replays give 22 and 31 mismatches in 150, so the check can detect errors. Structure check: the base class computes both bets before reading the round.
- **confirmed** — The design description is detailed enough to re-implement exactly
  The replay coded only from the formulas and constants of section 2 reproduces verdict and launch count on every campaign tested. Small omissions from the stated count of 24 constants: the stake floor of 2, the upper clamp of 2 on the calibration factor, and the Beta(1/2,1/2) background prior.
- **confirmed** — Benchmark, 1,084 settings x 2,000: apex_b 17.66% against slack 24.08% and K10 20.61% on the 432; -6.42 pooled, -3.50 without swaps, -9.34 with swaps, -7.20 historical, -2.77 synthetic; beats slack in 0 of 432
  On my seeds: 17.65 / 24.15 / 20.54; -6.49 pooled (se 0.03), -3.56 without swaps, -9.42 with swaps, -7.21 historical, -2.84 synthetic; against K10 -2.89. Per-design and per-loss rows agree within about 0.4 points. apex_b beats slack in 0 of 432 and in 0 of 144 historical settings.
- **confirmed** — Benchmark budget: worst mean 18.63 launches, no setting over 19.6
  Mine: worst 18.61 (an-tool 100:2 uniform_2m, se 0.14); 0 settings over 19.6, 19.75 or 20. Design means 14.25 / 13.83 / 13.99 / 13.13. Slack worst 19.61.
- **confirmed** — Historical guard: 97 of 144 settings more than 1 point below K10 at 20,000 draws (slack 0), worst -13.98; 92 lose more than 3 points against slack, none gains
  Mine, all 144 at 20,000: 95 more than 1 below K10 (26/31/23/15 by design), 94 still below -1 at the upper two-se bound, 107 below -0.45, worst -13.94, 21 at or above K10. Against slack: 93 lose more than 3 points, worst -23.9, none gains. Slack has 0 below -1; its worst is the known guard cell at -0.80 (se 0.25).
- **confirmed** — Guard cell at 100,000 campaigns: apex_b -11.40 (se 0.14) against K10; slack -0.88; forecaster-only -0.05; retirement-only -16.68
  Mine: apex_b -11.24 (0.14) at 17.77 launches; slack -0.68 (0.11) at 19.36; forecaster-only +0.08 (0.11) at 19.43; retirement-only -16.60 (0.14) at 15.36. apex_b fails this cell by 11 points; the forecaster alone brings slack to parity.
- **confirmed** — Boundary error rates on exact-margin settings stay inside the bounds
  At 2,000 draws every apex_b rate is inside its bound; largest share of a bound 0.80 under independence and 0.90 under shared rounds, both noise-dominated maxima. I re-drew the 12 highest at 40,000: largest share 0.58 under independence (synthetic noise35 200:3) and 0.79 under shared rounds (an-tool-from201 200:2 whole_round, 1.09% PASS against 1.39%). Slack exceeds its 200-task bounds on that shared-round cell (1.43% PASS), as already known.
- **confirmed** — tuning-wide/1 on fresh draws: worst 18.75, none over 19.6; slack has 14 laws over 20 (worst 32.14); apex_b +1.08 over slack on 160 laws and +1.21 on the 141 complete laws; K10 ahead
  On my own draws of the same frozen laws: worst 18.63, none over 19.6; slack 14 over 20, worst 32.14; apex_b - slack +1.01 (se 0.05) on 160 and +1.14 on 141; by design -4.45 / -0.08 / +2.59 / +5.98; apex_b - K10 -7.41 on 160. Law-type rows agree within about 0.5. On the 14 laws where slack breaks the budget slack scores 48.8 against 35.4.
- **corrected** — What the wide family gains in return: apex_b is ahead of slack outside the benchmark
  True on the author's family only, which was also apex_b's tuning set. On my own frozen family (1,060 stationary laws: synthetic populations, concentrated losses of every size, swaps of sizes other than k, flips, historical panels with non-benchmark changes) apex_b scores 45.32 against 49.85 for slack and 48.94 for K10. It is behind slack in all four designs (-5.45, -3.74, -5.33, -3.71), behind by 2.36 on the 840 laws where slack is within 20 launches, and by 7.26 on the 314 historical-panel laws. It beats slack on 142 laws and loses more than 5 points on 424. Its one winning subgroup is concentrated loss on a noise-free population (+4.43).
- **refuted** — apex_b holds the launch budget everywhere measured; the budget is held by design at 19.6 on a wide family
  True for the three families the author measured, false as a property of the rule. On my frozen family at 2,000 draws: 13 of 1,060 stationary laws over 19.6, 3 over 20. At 20,000 draws: stable population with diffuse thinning at 100:2 costs 20.25 (se 0.07), 20.53 (0.06), 20.17 (0.05) at 1.5m, 1.6m, 1.75m; nine laws exceed 19.6 beyond two se. A follow-up grid finds a ridge at 100:2 for loss 1.5m to 1.8m at every pass share (12 of 48 points over 20, peak 20.56 +/- 0.06 at 20,000); peaks 19.95 at 200:2, 19.78 at 100:3, 18.97 at 200:3. tuning-wide/1 contains no such law at 100:2. An early cut near -0.70 would be needed. Slack is worse on the same laws (220 of 1,060 over 20).
- **corrected** — The rule recognises growth patterns well enough to bound cost (steady-growth guard, projection with drift uncertainty)
  The guard works on fully deterministic laws (my noise-free concentrated laws cost 7 to 19 launches). It fails when round-to-round variation is structured. Loss alternating 0 / 2m by round on low-noise populations costs 23.7, 27.6, 30.8 and 27.7 launches in the four designs at 20,000 draws, where slack costs 13 to 18. One bad round in three costs up to 28.2. Random candidate-arm shocks cost up to 21.5. Over 108 such laws apex_b has 18 over 20 and slack none. Large observed spread drives the margin toward zero, so the campaign is never retired. The shock laws break conditional independence, so this is a cost sensitivity only.
- **confirmed** — No constant depends on the swap size, a panel identity or a benchmark pass rate; one set of constants serves all four designs
  for_design ignores n and m and returns the same Params. In the apex_b path none of slack's observation code, tables, cuts or effects is evaluated; only the kernel floor is read from slack's config. Caveats the author disclosed: the stake strength 1.9 is converted from slack's locked value, and the steady horizon 9 comes from the budget. The flaky prior 0.40 is tuned to the author's hyper-prior.
- **corrected** — tuning-wide/1 was frozen before use and is not copied from the benchmark or from apex-oof/1
  The family file rebuilds byte-identically from its script; its timestamp (16:17) precedes the first wide result (16:20); it uses synthetic populations only. Local timestamps cannot certify chronology. Two caveats. It uses the same generative grammar as apex-oof/1 (thinning, concentrated loss, balanced and unbalanced swaps, intermittent changes, missing arms), as the brief prescribed. More important: the deterministic surrogates (86% always pass, 10% never, 4% coin-flip, c tasks failing) are near-replicas of apex-oof/1 concentrated-loss cells on population B at five points (100:2 c=1 and 3; 200:2 c=2 and 6; 200:3 c=3). The 200:2 c=2 law is the binding constraint for the early cut: tuning-wide alone would have allowed -0.90 (worst 19.37 at 500 draws), the surrogates do not (19.70). I did not run any apex-oof/1 cell.
- **confirmed** — Deterministic surrogates: worst 19.33 at 1,000 draws, not certified under 19.6
  The author's command reproduces 19.33. At 20,000 draws on my seeds the four highest are 19.13 (se 0.05), 19.00, 18.84 and 18.78, so they are under 19.6. Slack costs 21.3 to 25.7 on the same laws.
- **confirmed** — Ablations: forecaster-only -1.95 on the 432 (-3.54 swap, -0.36 no swap), +1.61 synthetic, -0.32 historical; retirement-only -4.00 and -9.01 historical; on tuning-wide the forecaster does not cure slack's budget failures
  Mine on the first 1,000 campaigns of each setting: forecaster-only -2.02 (-3.67 swap, -0.38 no swap), +1.56 synthetic, -0.27 historical; retirement-only -4.10 and -9.02. On tuning-wide: forecaster-only 30.42% with 14 laws over 20 (worst 31.21); retirement-only 29.62% with worst 18.82.
- **corrected** — With only the forecaster replaced, 3 benchmark settings exceed 19.75 launches and 1 exceeds 20
  That count comes from 500 draws per setting (se about 0.6). At 1,000 draws on my seeds the worst forecaster-only setting is 19.68 and none exceeds 19.75. The margin is thin but the stated excess is noise.
- **corrected** — apex_b's own stake is worth about +0.5 on historical and nothing on the 432
  The author's own table gives 85.62 against 82.62 on historical, which is +3.0. Mine, 500 draws per setting: +2.97 historical, +0.54 without swaps, -1.23 with swaps (net -0.35 on the 432), +0.22 synthetic. The comparison is also not at matched cost: 14.64 against 13.40 launches on historical.
- **confirmed** — Loose-cut sensitivity (early cut -1.15): -3.40 against slack and +0.07 against K10 on the 432; not budget-feasible
  Mine on the same fresh draws as the main run: -3.47 against slack, +0.13 against K10, -0.52 without swaps, -6.42 with swaps, -3.51 historical, +1.08 synthetic; 28 settings over 19.6, 6 over 20, worst 20.47; 44 historical settings more than 1 below K10.
- **confirmed** — Section 2.5 reasoning: one always-failing task in 100 at margin 2 gives 0.98 log units per round with full shifts at stake 62 against 0.31 at the best unshifted stake; BLOCK shifts are capped by (1+m)(63/a - 1)
  Recomputed by hand. Unshifted optimum is lambda = 1/1.96 = 0.510 with growth 99 ln(1.0102) + ln(0.5) = 0.312. With full shifts at stake 62 the growth is ln(1.0198) + 99 ln(1.0098) = 0.984, and the worst-outcome factor 0.0213 stays above 1/64. The BLOCK cap follows from the 1/64 floor at the least favourable outcome.
- **confirmed** — The stated commands run and the stored results come from the current code
  In an unmodified copy: t_harness 0 mismatches of 52,000; tw_family build refuses to overwrite; run_exact 0 of 6,000; det_surrogate worst 19.33; the four run_bench jobs plus bench_report reproduce the stored bench_final_report.txt with an empty diff; tune.py runs. I did not re-run run_hist, run_guard, run_wide or the loose-cut jobs from the author's scripts; I measured those quantities with my own scripts and seeds.
- **confirmed** — Integrity: no development, scored, apex-oof/1 or earlier seeds; nothing tuned on slack_scored.json.gz; nothing written in the repository
  No script in the author's directory names a forbidden domain or the scored file; every seed derives from apex-tuning/2/robust. git status is clean.
- **confirmed** — Unfavourable results were reported plainly
  The benchmark losses, the 97 failed guards, the guard cell and the failed budget-cure hypothesis lead the report. Not disclosed: the overlap of the surrogates with apex-oof/1 cells; that the cut was tuned to a sample without the peak law type; the size of the stake effect on historical cells.
- **unverified** — Constants were frozen before the bench and final streams were opened, each stream was opened once, about ten constants were moved, the benchmark probe set no constant, and earlier replay mismatches came from a since-fixed bug in the scalar class
  File times are consistent (final model saved 16:54:05, first benchmark output 16:55:36; a gate experiment ran afterwards and was reverted, leaving the model file byte-identical to the saved final). Process claims of this kind cannot be checked after the fact. The rejected stop-rule shapes, the phi0 = 0.1 probe result and the per-design cut scan were not re-run.
- **corrected** — Recommendation: do not select apex_b; carry the forecaster forward; use the projection rule as a safety net
  Not selecting apex_b is right: it fails selection criteria 2 and 3 by wide margins on fresh seeds. The forecaster's case is as stated but incomplete: it costs about 2 points on the 432 inside slack, does not fix slack's budget outside the benchmark, and needs slack's retirement refitted. The safety-net idea is unmeasured and, as tuned, does not hold 20 launches on stable-population diffuse laws at 100:2 or on round-structured laws.

## Defects

1. **Budget cut tuned to a sample maximum.** The early cut −0.85 was set so the worst of 141 sampled laws and 16 surrogates stayed under 19.4. The family has no stable-population diffuse law at 100:2 with loss 1.4m to 1.8m, which is where apex_b peaks (20.2 to 20.6 launches). The "held by design" requirement is therefore met only on the sample.

2. **No protection against structured round-to-round variation.** Large observed spread pushes the continuation margin toward zero, so a campaign is never retired. Alternating losses cost 24 to 31 launches and candidate-arm shocks up to 21.5; slack stays under 20 on all 108 such laws.

3. **Exposure of the frozen out-of-family suite.** Five deterministic surrogate laws are near-replicas of apex-oof/1 concentrated-loss cells on population B, and one is the binding constraint for the early cut. That family of apex-oof/1 is no longer out-of-sample for apex_b. The report does not say so.

4. **The cross-family gain is in-sample.** tuning-wide/1 is both the tuning set and the place where the "+1.08 over slack" is reported. On an independent family the sign reverses (−4.53).

5. **Misstated stake effect.** "About +0.5 on historical" contradicts the report's own table (+3.0), and the comparison is not at matched cost.

6. **Noise reported as a finding.** "3 settings over 19.75, 1 over 20" for the forecaster-only variant rests on 500 draws per setting and disappears at 1,000.

7. **Float prototype.** The mixture fit and the scores use floating point. The author states this. I saw no fast-path against exact disagreement in 9,800 campaigns, but cross-platform identity is not established.

8. **K10 on missing arms.** The K10 figure there counts a missing arm as a failure, which is the author's assumption and is disclosed.

## Missed

- **Where the launch cost peaks.** apex_b's cost peaks on the simplest law there is: stable tasks with independent diffuse loss at about 1.5m to 1.8m. That sits between the benchmark's 1.25m and 2m levels and outside the 100:2 coverage of tuning-wide/1.

- **Round-structured laws.** Alternation, a periodic bad round and arm-level shocks were not tried. apex_b is far worse than slack on them. On these laws the long-run mean loss equals the margin and apex_b decides often (for example 14% PASS and 10% BLOCK under alternation at 100:3, against 8% and 3% for slack). This is not a breach of the theorem, because the per-round conditional null is false there, but apex_b's longer runs amplify it.

- **Historical panels with non-benchmark changes.** The author's family has no historical panel. On my 314 such laws apex_b is 7.3 points behind slack and 4.2 behind K10.

- **Which family binds the cut.** Tuning-wide alone would have allowed −0.90; the surrogates forced −0.85.

- **Price of a real budget fix.** Holding 19.6 on the ridge needs a cut near −0.70. On the ridge laws each 0.1 of cut costs about 3 points of correct decisions; the benchmark cost of that tightening was not measured by either of us.

- **The surrogate worst case** could have been certified cheaply: it is 19.13 ± 0.05 at 20,000 draws.

- **The borderline campaigns** were left unreplayed; my 4 replay identically.

## Recommendation

**No. Do not build an exact integer implementation of apex_b as a candidate.**

- It fails selection criterion 2 (−2.9 against K10 on the 432, where +0.60 is required).
- It fails criterion 3 on about 95 of 144 historical settings.
- Its one selling point, a budget held outside the benchmark, does not survive laws the author did not use.
- Its out-of-family gain over slack reverses on an independent family.

**If the forecaster is carried forward as a component, these must change first:**

1. **Budget rule.** Tune it on a dense, pre-frozen grid, not a random sample. The grid must include stable-population diffuse loss at 1.3m to 1.9m in all four designs, with the worst case certified at 20,000 or more draws. On my laws that means an early cut near −0.70, or a different shape; measure its benchmark cost at the same time.
2. **Structured variation.** Add an explicit bound for it, for example retire when both sides' cumulative growth is non-positive after a fixed number of rounds whatever the spread. Test it on alternating and arm-shock laws.
3. **Retirement refit.** Refit slack's retirement to the new forecaster and re-measure all 1,084 settings: the 3.5-point loss on swap cells, the guard cell at 19.4 launches, and the worst-case cost (19.68 at 1,000 draws).
4. **apex-oof/1 exposure.** Declare its concentrated-loss family on population B as exposed for any descendant of this work, and keep later tuning sets disjoint from its cells.
5. **Out-of-family claims.** Report them only on a family that set no constant. Mine is available at `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-robust2/vr_own_1.json`.
6. **Arithmetic.** Move the mixture fit and the scores to fixed-point or rational arithmetic before any exact build.

Validity is not the obstacle: the kernel use is correct and predictable.
