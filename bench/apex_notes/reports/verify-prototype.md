# Adversarial verification of the apex float prototype

**Verdict.** The measurements hold up. The fast path is statistically valid, the headline numbers reproduce on fresh seeds, unfavourable results were reported, and the stated commands run and reproduce stored outputs bit for bit. The "do not build the exact apex as specified" conclusion stands. Three things in the report need correcting:

1. The historical damage of R4 is larger than reported.
2. The "cost of anytime validity" at 200 tasks is really the cost of the 1/72 PASS bound.
3. Recommendation 2 (fix the variance prior inside slack) fails a direct test.

Everything below is tuning-stream only (my domains start with `apex-review/1/verify-prototype/`) and is not evidence. I wrote only under `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-prototype/`. The first agent's directory and the repository are untouched.

## What holds

**Validity of the fast path.** I wrote an exact sequential replay: a subclass of `bench.slack_stop_state.State` with my own table lookup and joint stop rule, on exact wealth arithmetic. The state machine reads one round at a time, so a bet cannot see the current round. It matches the float path's verdict and launch count in 2,500 of 2,500 R4 campaigns and 1,200 of 1,200 A_spec campaigns across 10 cells. The 200-task capitals (5/9, 4/5) are used in both the fast path and the surrogate.

**Harness.** The slack copy equals `bench.slack_stop.score` element by element on 50 cells × 10,000 fresh draws.

**R4 on all 1,084 settings**, my cell enumeration (`bench.next_eval.grid`), my seeds, 4,000 draws per setting, against the report's 2,000:

| group | settings | R4 − slack, report | R4 − slack, mine (se) | R4 − K10, mine | slack − K10, mine |
|---|---:|---:|---:|---:|---:|
| stress, no swap | 216 | +0.85 | +0.86 (0.02) | −2.17 | −3.02 |
| stress, with swap | 216 | +0.13 | +0.11 (0.02) | +10.06 | +9.94 |
| all alternatives | 432 | +0.49 | +0.49 (0.02) | +3.94 | +3.46 |
| no swap, 0.75m | 72 | +0.54 | +0.46 (0.03) | −4.56 | −5.02 |
| no swap, 100 tasks | 126 | +0.76 | +0.75 (0.03) | −1.39 | −2.15 |
| no swap, 200 tasks | 90 | +0.99 | +1.00 (0.04) | −3.25 | −4.25 |
| historical | 144 | −1.18 | −1.11 (0.02) | +2.39 | +3.50 |
| synthetic | 320 | +1.55 | +1.57 (0.02) | +41.84 | +40.26 |

**Variant A and the other 50-cell variants**, fresh seeds, 10,000 draws per cell (report values in brackets):

| variant | no-swap vs slack | swap | historical | cells over 19.75 | worst launches |
|---|---:|---:|---:|---:|---:|
| A_spec | +3.29 (+3.33) | −3.44 (−3.55) | −1.52 (−1.57) | 7 (7) | 22.41 (22.43) |
| A_open | +3.43 (+3.45) | +2.66 (+2.55) | +2.35 (+2.40) | 12 (12) | 23.00 (22.99) |
| A_vhat | +2.81 (+2.87) | −3.43 (−3.56) | −1.40 (−1.46) | 5 (5) | 21.16 (20.97) |
| A_round | +2.67 (+2.70) | −4.32 (−4.51) | −2.85 (−2.91) | 10 (9) | 22.38 (22.36) |
| A_max | +3.95 (+3.99) | −3.08 (−3.19) | −1.14 (−1.13) | 12 (14) | 22.89 (22.92) |
| H | +0.24 (+0.26) | +0.17 (0.00) | −0.55 (−0.55) | 0 (0) | 19.67 (19.71) |

**Boundary rates** (fresh, 4,000 draws per setting, taskwise and synthetic boundary settings): R4 worst false PASS / false BLOCK is 1.88 / 1.93% at 100 tasks (bounds 2.50 / 2.50) and 1.10 / 1.62% at 200 tasks (bounds 1.39 / 2.00). Shared-round layouts at 200 tasks reach 1.47 / 2.27% for R4 and 1.35 / 2.30% for slack, which is sensitivity only, as reported.

**Surrogate.**
- A Bellman spot check with my own enumeration, posterior and interpolation matches the stored values to float32 precision on 120 states at 100:2, v = 0.06, with the same best stake.
- At 200:3, v = 0.025 the worst difference is 0.005, because that table uses quadrature.
- My own simulator on new seeds reproduces the surrogate table within Monte-Carlo error.

**Reproducibility.** These stated commands give bit-identical results: the `tab_base_100_2` build, `eval_R4d`, `wide_R4_200_3` on `wide2`, and the R4 closed loop for 200:3 (all three price sets). The report scripts, `t_dpcheck` and `apex_mix` at 200:3 also run and match.

**Stream hygiene.** No script uses the development or scored domains. Stored R4 wide results match the `wide2` domain and R3 the `wide` domain. `read_scored.py` only prints the scored pack.

## What does not hold as stated

**1. Historical guard: worse than "5 of 144, losing 1 to 3 points".** I re-drew 16 suspect historical settings at 20,000 fresh draws each.
- R4 is more than one point below K10 on 7 of them; slack on none (its worst is −0.84 ± 0.25).
- The worst R4 gaps to K10 are −5.04 ± 0.29 (oa-tool-from201 100:2 conc_det_2m), −2.62 ± 0.28 (oa-tool 100:2 swap50) and −1.80 ± 0.15 (oa-tool-from201 200:2 identical).
- The known failing guard cell (oa-tool-from201 100:2 identical) is not repaired: R4 −1.10 ± 0.26 against slack −0.84 ± 0.25 on the same draws.
- Against slack, 25 of 144 historical settings lose more than 3 points and 5 lose more than 5; the worst is −8.2 (clinc 100:2 conc_det_2m), while spending 1 to 2.5 fewer launches.

**2. Budget claim: true, but the margin is thin.** In my 4,000-draw run one R4 setting showed 19.91 ± 0.13 (noise60 200:2 loss1). At 20,000 fresh draws the 28 most expensive settings are all below 19.75. The worst is 19.67 ± 0.05 (oa-tool-from401 100:2 swap_zero; slack 19.22). A maximum over 1,084 noisy estimates would sit at the edge of selection criterion 1.

**3. Surrogate against the z-test.** The z-test column uses 1.96 for every design. At 200 tasks ARCI's PASS bound is 1/72 (z = 2.20). At the matched level the ideal surrogate policy is at parity:

| 200 tasks, loss 0.75m | surrogate | z-test at 1/72 | z-test at 2.5% (report) |
|---|---:|---:|---:|
| 200:3, v = 0.025 | 46.7 | 46.8 | 56.4 |
| 200:2, v = 0.025 | 22.1 | 21.6 | 29.3 |
| 200:3, v = 0.06 | 21.6 | 20.3 | 27.7 |
| 200:2, v = 0.06 | 9.8 | 9.9 | 14.8 |

So "3 to 10 points behind on the PASS side at 200 tasks" and failure mode 8 measure the 1/72 bound, not anytime validity.

**4. "Slack's formula is already close to the surrogate optimum."** This is true only under the budget. With no retirement at all (24 no-swap cells × 4,000 draws):

| stake rule | correct by round 10, vs slack | correct by round 20, vs slack |
|---|---:|---:|
| priced table | +0.1 to +0.9 | −1.7 to −1.9 |
| price-free table | −11.5 | +3.4 |

The practical conclusion (table stakes from round 3 are not the lever) stands.

**5. Recommendation 2 is not supported.** Slack's variance estimate is indeed 2.2 times too high on an-tool at the round-3 bet and 1.3 times at round 10. But slack's own stakes and retirement with a lighter prior weight lose power on 8,000 draws per cell:

| slack variance prior weight | no-swap correct (24 cells) | an-tool correct (12 cells) | an-tool mean launches |
|---|---:|---:|---:|
| as locked | 29.41 | 38.80 | 17.65 |
| 1/4 round | 28.41 | 36.76 | 16.68 |
| none | 27.40 | 34.73 | 15.88 |

Without retirement the lighter prior gains +0.7 by round 10 and loses 2.1 by round 20 on an-tool cells. The overstatement acts as useful conservatism unless stakes and retirement are refit together.

## Not verified

- The runtime price-multiplier numbers (no saved outputs).
- The forecaster-tax numbers in failure mode 3.
- The split-price surrogate (52.42 vs 52.33).
- The 212-cell budget file and the R3 wide run (stored JSON matches the report; not rerun).
- Loops for the three other designs.
- A fully integer lookup. My replay used float lookups feeding exact wealth.

## Reproduce my checks

```
cd /home/user/agent-reliability-ci && export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
V=/tmp/claude-0/s/647859284058/scratchpad/apex/verify-prototype; PY=".venv/validator/bin/python -B"
for d in 100:2 100:3 200:2 200:3; do $PY $V/v_wide.py $d 4000 $V/out/vwide_${d/:/_}.json; done; $PY $V/v_wide_report.py $V/out/vwide
$PY $V/v_wide.py 200:2 20000 $V/out/vbudget_200_2.json tag=/budget keys=$V/out/budget_keys_200_2.txt   # likewise the other designs, and tag=/hist with hist_keys_*
$PY $V/v_exact.py 250 R4; $PY $V/v_exact.py 120 A_spec
$PY $V/v_eval.py 10000; $PY $V/v_eval2.py 10000; $PY $V/v_stake.py 4000
$PY $V/v_bellman.py 100 2 0.06 60; $PY $V/v_surrogate.py 200 3 0.025 20000
$PY $V/v_coin.py 10000; $PY $V/v_slackvar.py 8000
```

Outputs are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-prototype/out/`. `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-prototype/copy/` holds byte copies of the first agent's scripts, used for the apex leg.

**Limits of this verification.**
- Aggregate runs use the first agent's `apex_paths.accumulate`, validated by my replay on 3,700 campaigns rather than reimplemented at scale.
- The Bellman check covers 200 states in two (design, v) pairs.
- Guard and budget counts were firmed up at 20,000 draws only for settings screened from noisy runs, so the count of 7 is a lower bound.
- One heavy job at a time; the longest was about 10 CPU-minutes.

## Findings

- **Claim:** Every bet and every stop in the fast path uses completed rounds only, and the 200-task error levels are implemented correctly.
  **Verdict:** confirmed
  My exact sequential replay (v_exact.py: subclass of bench.slack_stop_state.State, own trilinear lookup and joint stop rule, exact wealth arithmetic, one round read at a time) gives the same verdict and launch count as apex_paths.accumulate in 2,500/2,500 R4 campaigns and 1,200/1,200 A_spec campaigns over 10 cells (taskwise, whole_round, swap, historical, synthetic incl. the flaky regime, heterogeneous boundary). Initial capitals 5/9 and 4/5 at 200 tasks come from arci.sparse.INITIAL in the fast path and are hard-coded identically in the surrogate. Fresh boundary rates (4,000 draws per setting, taskwise and synthetic): R4 worst false PASS / false BLOCK 1.88 / 1.93% at 100 tasks (bounds 2.50 / 2.50) and 1.10 / 1.62% at 200 tasks (bounds 1.39 / 2.00).

- **Claim:** The copied fast path with slack's stake and slack's retirement reproduces bench.slack_stop.score exactly.
  **Verdict:** confirmed
  Element-by-element equality of verdicts and launches on all 50 cells x 10,000 fresh draws (domain apex-review/1/verify-prototype/eval), in two separate runs.

- **Claim:** Variant A as specified: +3.33 no-swap over slack, -3.55 swap, -1.57 historical, 7 of 50 cells over 19.75 launches (worst 22.43); 26 of 212 wider cells over (worst 24.75).
  **Verdict:** confirmed
  Fresh seeds, 10,000 draws per cell: +3.29 / -3.44 / -1.52, 7 cells over 19.75, worst 22.41 (an-tool 100:2 half_m). The 212-cell figures (26 over, worst 24.746) match the stored budget JSON; I did not rerun that file.

- **Claim:** The stake table is not the lever: table stakes (rounds 3-20) inside slack's retirement give +0.26 / 0.00 / -0.55; slack's formula is already close to the surrogate optimum.
  **Verdict:** corrected
  The H numbers reproduce on fresh seeds (+0.24 / +0.17 / -0.55, worst 19.67 launches). My stake-only test with no retirement at all (24 no-swap cells x 4,000 draws) agrees that the priced table is no better than slack: +0.1 to +0.9 points by round 10, -1.7 to -1.9 by round 20. But 'close to the surrogate optimum' is wrong for the uncapped horizon: the price-free table beats slack by +3.4 points at round 20 (and is -11.5 at round 10). The practical conclusion holds under the launch budget only.

- **Claim:** R4 on all 1,084 settings against slack: +0.85 no swap, +0.13 swap, +0.49 pooled, +0.54 at 0.75m, -1.18 historical, +1.55 synthetic; no-swap gap to K10 moves from -2.96 to -2.10.
  **Verdict:** confirmed
  Own cell enumeration, own seeds, 4,000 draws per setting: +0.86 (se 0.02), +0.11 (0.02), +0.49 (0.02), +0.46 (0.03), -1.11 (0.02), +1.57 (0.02). No-swap gap to K10: slack -3.02, R4 -2.17. By task count: 100 tasks -1.39 (slack -2.15), 200 tasks -3.25 (slack -4.25). The report's own tables also recompute exactly from its stored JSON.

- **Claim:** On the wide tuning draws slack - K10 is +3.51 pooled, -2.96 no-swap, -4.96 at 0.75m (scored: +3.48, -2.99, -5.02).
  **Verdict:** confirmed
  My fresh draws give +3.46, -3.02 and -5.02.

- **Claim:** No setting exceeds 19.75 mean launches for either policy (worst R4 19.63, worst slack 19.61).
  **Verdict:** confirmed
  Holds, with a thin margin. On my 4,000-draw run one R4 setting showed 19.91 +/- 0.13 (core/synthetic/noise60/200/2/loss1). At 20,000 fresh draws the 28 most expensive settings from both runs are all below 19.75; the worst is 19.67 +/- 0.05 (core/transfer/oa-tool-from401/100/2/swap_zero; slack 19.22), only 1.5 se under 19.75. R4 runs about 1.5 launches above slack on several synthetic settings (19.5 against 18.0).

- **Claim:** The historical family gets worse under R4: -1.18 on average, and 5 of 144 settings more than one point below K10 (slack 0); those cells lose 1 to 3 points.
  **Verdict:** corrected
  Direction confirmed, size understated. 16 suspect settings re-drawn at 20,000 fresh draws: R4 is more than one point below K10 on 7 (three with the 97.5% upper bound below -1), slack on none. Worst R4 - K10: -5.04 +/- 0.29 (oa-tool-from201 100:2 conc_det_2m), -2.62 +/- 0.28 (oa-tool 100:2 swap50), -1.80 +/- 0.15 (oa-tool-from201 200:2 identical). Against slack, 25 of 144 settings lose more than 3 points and 5 lose more than 5 (worst -8.2, clinc 100:2 conc_det_2m) on my 4,000-draw run, and the first agent's own wide JSON shows the same settings.

- **Claim:** Taskwise and synthetic boundary rates stay inside the bounds; shared-round layouts exceed the nominal 200-task bounds for both policies (sensitivity only).
  **Verdict:** confirmed
  Fresh draws: see the first finding for the taskwise and synthetic rates. Shared-round at 200 tasks: R4 1.47 / 2.27%, slack 1.35 / 2.30%, a maximum over 40 settings with about 0.2 se each, so not a demonstrated violation. K10 on the same taskwise boundary settings averages 1.50% false PASS and reaches 3.72 +/- 0.30% on an-tool 100:3.

- **Claim:** Part 1 surrogate tables are computed correctly (root value matches a Monte-Carlo run of its own table: 0.3728 vs 0.3648, 0.5154 vs 0.5108).
  **Verdict:** confirmed
  t_dpcheck reproduces those four numbers. My Bellman spot check (own Poisson enumeration, posterior and interpolation) matches stored gross values to float32 precision on 120 states at 100:2, v = 0.06, with the same best stake; at 200:3, v = 0.025 the worst difference is 0.005 because of the quadrature. My own simulator on new seeds reproduces the surrogate table (for example 47.8 against 46.7 at 0.75m, 19.36 against 19.35 launches). Rebuilding tab_base_100_2 with the stated command is bit-identical.

- **Claim:** The ideal surrogate policy is 3 to 10 points behind the z-test on the PASS side at 200 tasks; this is the cost of anytime validity and no control policy closes it (failure mode 8).
  **Verdict:** corrected
  apex_surrogate_report.py uses 1.96 for every design. At ARCI's own 200-task PASS level of 1/72 the 10-round z-test gives 46.8 / 21.6 / 20.3 / 9.9 at 0.75m (200:3 v=0.025, 200:2 v=0.025, 200:3 v=0.06, 200:2 v=0.06) against the surrogate's 46.7 / 22.1 / 21.6 / 9.8. At 0.5m it is 97.9 / 73.5 / 70.5 / 35.4 against 95.4 / 73.6 / 74.4 / 38.7. The gap is the 1/72 bound, not anytime validity. The v = 0.015 rows are not comparable because the surrogate raises the discordance when the loss exceeds v, as the report says.

- **Claim:** Variant (i): variance from round sums does not help, including on the whole_round cell; taking the maximum gains a little but pushes more cells over budget.
  **Verdict:** confirmed
  Fresh seeds, 10,000 per cell. A_round: +2.67 no-swap, -4.32 swap, +0.07 whole_round, -2.85 historical, 10 cells over 19.75. A_max: +3.95 / -3.08 / +0.91 / -1.14, 12 cells over 19.75. Both are in line with the report.

- **Claim:** Variant (ii): a uniform 17.3 target is much worse; R3 looked better only because it was priced on 53 cells and had 37 settings over 19.75 and 23 over 20 on the full benchmark (worst 20.86).
  **Verdict:** confirmed
  Checked against stored outputs only, not rerun. eval_A_t17_100_2*.json give +1.67 with worst 20.16, and +0.84 / -4.00 / -8.48 with worst 18.75. wide_R3_*.json give 37 over 19.75, 23 over 20, worst 20.862. The slack leg of a stored R3 wide cell reproduces exactly under domain apex-tuning/1/wide. The R4 closed loop for 200:3 rerun from the stated command gives bit-identical tables for all three price sets.

- **Claim:** Variant (ii): runtime price multipliers give +1.65 / -3.49 / -3.79 and +1.11 / -3.14 / -4.66.
  **Verdict:** unverified
  No saved output carries these numbers and I did not rerun apex_calib.py.

- **Claim:** Variant (iii): the mixture kernel is a null result.
  **Verdict:** confirmed
  Rerunning apex_mix.py for 200:3 gives a mean change of 0.00 (v = 0.025) and -0.17 (v = 0.06); the 100:2 log shows at most 0.06. On benchmark laws at 100:2 the stored outputs show -0.03 no-swap and -0.08 historical. One wording fix: the -0.17 is not Monte-Carlo error, because both runs use the same draws. At 1.25m correct falls from 28.9 to 27.6 while launches rise from 19.09 to 19.40, since prices were not re-solved. The test covers the per-side Bayes program only.

- **Claim:** Variant (iv): the committed coin adds about +0.5 to R4 and +0.9 to slack; coin boundary rates stay inside the bounds.
  **Verdict:** confirmed
  Recomputed from stored outputs: no-swap 29.51 to 30.40 for slack and 30.73 to 31.21 for R4; worst coin false PASS / BLOCK for slack at 200 tasks 1.10 / 1.70. The coin code ignores the baseline veto at a retirement, but on 7 cells x 10,000 fresh draws the flag was never raised, so the credit is unchanged.

- **Claim:** Failure mode 2: slack's variance prior overstates an-tool's variance 2.2 times at round 3 and 1.3 times at round 10.
  **Verdict:** confirmed
  an-tool 100:2 half_m taskwise: true within-task variance 17.6 per thousand; the mean estimate used for the round-3 bet is 39.1 (2.21 times) and at round 10 it is 23.0 (1.30 times). At 200:3 the factors are 1.83 and 1.28. On oa-tool the estimate is within 13% throughout.

- **Claim:** Recommendation 2: fix the variance prior inside slack, because low-noise panels are where slack trails K10 most.
  **Verdict:** refuted
  Direct test, slack's own stakes and retirement on 50 cells x 8,000 draws. Prior weight cut to 1/4 round: no-swap correct 29.41 to 28.41, and on the 12 an-tool cells 38.80 to 36.76 with launches 17.65 to 16.68. Prior removed: 27.40 and 34.73. Without any retirement, the lighter prior gains +0.7 by round 10 and loses 2.1 by round 20 on an-tool cells (100:2 half_m: 66.1 to 55.1). The overstatement works as conservatism; a fix would need stakes and retirement refit together.

- **Claim:** Extra decomposition runs at 100:2: table stakes in all rounds with slack retirement give +2.11 no-swap PASS, -4.52 swap, -12.52 historical; slack stakes with the base apex stop give +2.45 no-swap at 19.3 launches against 16.9, worst 22.60.
  **Verdict:** confirmed
  Rerun with apex_eval.py from a copy: +2.11 / -4.52 / -12.52 (worst 20.32), and +2.45 with 19.34 against 16.91 launches, worst 22.60. Per cell, the +2.11 comes from an-tool cells that spend more launches (half_m 20.32 against 18.74) while oa-tool cells lose, so it is launch reallocation.

- **Claim:** All results are tuning-stream only; wide2 was used once per design after R4 was fixed; no development, scored or earlier seeds; nothing tuned on the scored pack.
  **Verdict:** confirmed
  As far as files can show. No script references apex/1/development, apex/1/scored or earlier study seeds; the domains in code are all apex-tuning/1/*. Stored R4 wide results match the wide2 domain and R3 the wide domain (slack leg recomputed). File times put each wide_R4 file one to two minutes after its tables. read_scored.py only prints the scored pack for primary stress cells. Interactive use cannot be excluded.

- **Claim:** The stated reproduction commands run.
  **Verdict:** confirmed
  Run from a byte copy of the scripts: apex_tables.py 100:2 (bit-identical table), apex_surrogate_report.py, t_dpcheck.py, apex_eval.py (R4 at 200:3 bit-identical to eval_R4d.json including the slack and K10 legs, plus two decomposition variants), apex_mix.py 200:3, apex_loop.py 200:3 R4 (bit-identical), apex_wide.py 200:3 on wide2 (bit-identical), apex_wide_report.py, apex_report.py, apex_cells.py. Not run: apex_budget.py, apex_merge.py, the t17 build, loops for the other three designs.

- **Claim:** Table sizes, and that an exact integer implementation looks feasible.
  **Verdict:** unverified
  The size arithmetic is right (2 x 8 x 20 x 81 x 65 = 1,684,800 values, 10,400 prices, about 6 MB per set on disk). Feasibility is supported but not shown: my replay fed float lookups into exact wealth arithmetic and matched the float path in 3,700 campaigns; nobody has built an integer lookup or frozen table artifacts.

- **Claim:** Failure mode 3 (forecaster cost and return in distance units), the split-price surrogate (52.42 vs 52.33), and 'one launch is worth roughly 1.5 to 3 points'.
  **Verdict:** unverified
  Not rerun. An across-cell regression on the stored 50-cell outputs gives 1.0 to 2.0 points per launch, the same order as the exchange-rate claim.


## Other fields

```json
{
 "defects": "All paths are under /tmp/claude-0/s/647859284058/scratchpad/apex/proto/. None of these invalidates a statistical guarantee; the first two change conclusions.\n\n1. apex_surrogate_report.py line 22: `z = [phi(abs(1 - th) * m / 100 / se - 1.96) ...]` uses the 2.5% critical value for every design. At 200 tasks the policy is held to 1/72 (PASS, z = 2.20) and 1/50 (BLOCK, z = 2.05). The z-test column, the \"3 to 10 points behind at 200 tasks\" bullet and failure mode 8 therefore compare tests at different error levels. At matched levels the surrogate is at parity.\n\n2. apex_wide_report.py line 37: the count of historical settings \"more than 1 point below K10\" is taken on 2,000-draw point estimates (about 1 point se per setting). It reported 5; at 20,000 draws I find at least 7, with gaps to K10 as large as -5.0.\n\n3. apex_eval.py lines 193-196 with apex_paths.py line 349: the committed-coin credit zeroes PASS only when a PASS crossing was vetoed. A coin PASS at a retirement with the baseline flag raised keeps its credit. There is no numeric effect on the benchmark (the flag was never raised in 7 cells x 10,000 draws), so this is latent.\n\n4. apex_paths.py line 320: `pi = look.side(tab.mix[i, :, t], key, ix[i])` always reads the mixture weight from the plain table, even when the swap or flaky table supplies the stake. Harmless for R3 and R4 (mix is 1 everywhere, checked), wrong if mixture tables are ever combined with regimes.\n\n5. apex_paths.py line 185: the flaky-regime test `unstable >= 0.4 * n * (1 - 0.8**t - 0.2**t)` is keyed to the 80% baseline pass rate of the benchmark's synthetic family (bench/v21_worlds.py: `x < 1600` of 2000). It is predictable and valid, but benchmark-specific. R4's +1.57 synthetic gain also comes with 0.54 more launches (16.37 against 15.83).\n\n6. apex_loop.py lines 160-167: each calibration cell is mapped to one (theta, v) price entry by nearest theta and its round-6 mean variance, and the worst cell sets the price. Cells sharing an entry are over-priced while under budget, which is the mechanism behind the historical losses. The loop has no historical-guard term. Both are acknowledged in the report.\n\n7. apex_tables.py lines 398-399: the kept dual-ascent iterate is chosen by score on the same surrogate draws used to set prices (mild in-sample optimism; my fresh-seed simulation agrees within Monte-Carlo error). Line 172 clips distances above 320 to 320, which is slightly optimistic for hopeless states and immaterial.\n\n8. Report wording, section 5 (iii): the -0.17 change at 200:3, v = 0.06 is called \"inside Monte-Carlo error\", but both runs use the same draws. It is a real shift at 1.25m (28.9 to 27.6, launches 19.09 to 19.40) caused by not re-solving prices.\n\nMy own verification scripts had one bug, found and fixed before any result was used: in v_exact.py an attribute named `variant` was overwritten by the base class, which produced false mismatches on the first smoke run.",
 "missed": "1. **The 200-task deficit is mostly the error bound.** In the surrogate, the ideal policy ties a 10-round z-test run at 1/72. The 7 to 10 point gap to the 2.5% z-test, and by extension much of the 200-task no-swap gap to K10 (slack -4.25, R4 -3.25 against -2.15 and -1.39 at 100 tasks), comes from the owner's 1/72 PASS bound. K10 itself reaches 3.72 +/- 0.30% false PASS on an-tool 100:3 at the exact margin. This belongs in the limits discussion and in the labelled 1/40 sensitivity.\n\n2. **R4 does not repair the known failing guard cell.** On oa-tool-from201 100:2 identical it is -1.10 +/- 0.26 against K10 where slack is -0.84 +/- 0.25 (same 20,000 draws). The report's own 50-cell table shows 72.17 against 72.69 and 73.45 without comment.\n\n3. **The historical loss has a heavy tail.** It is concentrated on persistent-loss settings at 100:2: conc_det_2m averages -1.68 over 24 settings with a minimum of -8.2, and mixed1 and mixed2 reach -5.7 and -5.3, all while R4 spends fewer launches than slack. The report's \"lose 1 to 3 points\" hides this.\n\n4. **Recommendation 2 was never tested.** A direct test is negative (finding above). Slack's inflated variance estimate is doing useful work; lightening it costs 1.0 point on no-swap cells and 2.0 on an-tool cells.\n\n5. **The price-free stake table shows what slack's stakes leave on the table at a full horizon.** It gains +3.4 points at round 20 and loses 11.5 at round 10. Any gain from stakes therefore needs a mechanism that buys late rounds cheaply; it cannot come from the round-3-onward table under the present budget.\n\n6. **Variant A hints at a matched-cost gain that calibration did not keep.** Across the 28 no-swap cells of the stored A_spec output, correct-rate gain against launch difference fits +2.06 points at zero extra launches plus 1.9 points per launch. After closed-loop pricing (R4) the intercept is +1.27. The loss between the two is the (theta, v) price table failing to tell workload types apart, which supports recommendation 3 (use the value as one feature in a fitted rule) more strongly than the report argues.\n\n7. **Thin budget margin under the selection rule.** R4's true worst setting is about 19.67. Criterion 1 takes a maximum over 1,084 development estimates, so R4 would pass or fail on noise.\n\n8. **Not flagged as a generalisation risk:** the third price set is triggered by a detector tuned to the synthetic family's 80% pass rate. The frozen out-of-family suite uses different populations."
}
```
