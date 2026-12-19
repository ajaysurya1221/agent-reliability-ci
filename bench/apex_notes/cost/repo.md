# Repo report ("repo"): what the kernel and code permit for cost control, and where cost breaks

All simulation numbers below are exploratory, from my own numpy seeds (`PCG64([20261217, j])` for the panel, `PCG64([987654321, ...])` for scalar walks). They are not evidence. No `apex/1` or `apex-oof/1` stream was drawn, and nothing in the repository was modified.

- Scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/cost/repo/`: `panel.py`, `walks.py`, `panel_5000.json`, `w1.txt`, `w2.txt`.
- `panel_5000.json` holds, per law, launch histograms by verdict and the full cap-r table for r = 1..20, for both `apex` and `slack_stop`.

## 1. Exact state machine (read from code)

Files: `bench/next_stop_model.py` (class `State`: accounting, monitors, verdict), `bench/slack_stop_state.py` (stakes, forecaster, 8 looks), `bench/apex_stop_state.py` (shifted cuts, 10 futility looks), `bench/slack_stop_model.py` (`stake`, `features`, `HORIZON=20`, `LOOKS=(2,3,4,5,7,9,12,16)`), `bench/next_predict.py::project`.

**Fixed per design before the campaign**
- n in {100, 200}, m in {2, 3}; one candidate name per design.
- Initial capital `sparse.INITIAL`: (1, 1) at 100 tasks, (5/9, 4/5) at 200 tasks. Threshold `bellman.TARGET = 40`, exact integer comparison.
- Horizon 20 rounds; cost = 1 + 2·rounds.

**Fixed before round t+1** (inside `advance()`, which runs after round t completes and reads completed rounds only)
- Two integer stakes `actions = (a_PASS, a_BLOCK)` from `slack_stop_model.stake`.
  - t = 0: opening constants. t = 1: early constants.
  - t ≥ 2: `urge = isqrt(4·scale²·z / (v·n·(HORIZON − t)))`, blended with a Kelly term `1280m/v`, then clipped to [2, cap or plateau].
  - Inputs: z = integer log-distance to 40 plus a shift; v = shrunk paired-variance estimate; observed mode/kind.
  - **Stakes are sized for the 20-round horizon** through `HORIZON − t`.
- Shifts u_i from `forecast(side)`: a per-task prediction from the table `predictions()[t][kind]`, keyed on the task's (old passes, new passes), minus a variance tilt `c.tilt·a·v` with opposite sign per side.
  - `project` then makes them exactly zero-sum and caps them, so every per-task factor is at least 1/64.

**Round update** (`step_pairs`)
- Both wealths are multiplied exactly (integer ratios). Missing arms are imputed adversely per side.
- Order of resolution:
  - both sides crossed: held, INCONCLUSIVE;
  - BLOCK crossed: BLOCK;
  - more than 5% of arm outcomes missing overall: ERROR;
  - PASS crossed: PASS, unless a flag is set, in which case held, INCONCLUSIVE;
  - otherwise `advance()`.

**Veto monitors** (they only suppress PASS, never create a verdict)
- `ERROR_FLAG`: a round with more than 5% missing outcomes.
- `BASELINE_FLAG`: for t ≥ 4 and k = t//2, `5·|t·B_k − k·B_t| ≥ n·k·(t−k)`, where B is cumulative baseline passes (drift of the old arm).

**Retirement** (`held = True`, `actions = (0,0)`, wealth frozen)
- *8 continuation looks*, after rounds 2, 3, 4, 5, 7, 9, 12, 16 (`slack_stop_state.advance`).
  - `features(...)` builds an integer snapshot from wealth distances, losses/gains, variances, counts of always-lost / always-gained tasks, joint-pass moments and roughness.
  - `edge_stop_features.single(snapshot, t)` returns (group, distance, terms). Retire iff `distance > cuts[look][group]`, with the cut adjusted by `sum(effects[terms])//16` when within `RADIUS`.
  - A cut of −1 means always retire; 320 means never.
  - Apex `shift(e,l)` / `plus(e,l)` add e to finite cuts at looks 2–5 and l at looks 7–16. `plus` also corrects 11 effect blocks.
- *10 futility looks* (plus only), after rounds 6, 8, 10, 11, 13, 14, 15, 17, 18, 19.
  - Retire iff `min(PASS distance, BLOCK distance) > F[t][class]`, with class = 2·[mode > 0] + [BLOCK distance < PASS distance]. The value 321 disables an entry.
- *Horizon*: t ≥ 20.
- Retirement is impossible after round 1. Every retirement statistic is a fitted table on prefix features; nothing bounds cost by proof.

**What preserves the validity proof**

The proof is: predictable stake and zero-sum shifts, tasks conditionally independent given the past, AM-GM, so each directional wealth is a nonnegative supermartingale under its null; then Ville on the unstopped process.

- **Any retirement rule preserves it, for the deterministic "wealth ≥ 40" verdict.** {verdict s} ⊆ {sup_t W_s,t ≥ 40}, and Ville bounds the sup. The retirement rule does not even need to be predictable. What matters is that the bets for round t+1 are predictable and that the retirement decision does not change the law of the data.
- **An externally committed coin for stopping preserves it.** With the coin U independent of outcomes, W remains a supermartingale in the filtration F_t ∨ σ(U). Stakes may depend on U as well.
- **Hard caps, randomized horizons, budget schedules and cost-supermartingale stopping all preserve it.** So does using K10's own statistic as a stopping statistic.
- **Resuming after a pause** preserves it if the bets stay predictable.
- **The committed-coin verdict needs care** (`apex_stop.credit`: PASS iff W ≥ 40·U′).
  - It needs optional stopping at a genuine stopping time: E[min(1, W_τ/40)] ≤ W_0/40.
  - The stop τ must be independent of the threshold coin U′. If τ depends on U′ (for example "stop when W ≥ 40U′"), the bound degrades to (W_0/40)(1 + ln(40/W_0)).
  - **A stopping coin and a threshold coin must be two independent coins.**
  - With the threshold coin, non-predictable stopping is not safe.
- **These break it:**
  - any stake or shift that reads the current round (including reading the old arm of round t+1 before betting, since within-pair dependence is allowed);
  - per-task stakes without the common-stake and zero-sum structure;
  - raising capital or lowering 40;
  - verdicts not tied to a crossing;
  - cross-task dependence (the shared-round layouts), whatever the stopping rule.
- Removing the vetoes does not affect the bound; they are robustness devices.

**Consequence.** Cost control costs nothing in validity. It is purely a power-versus-cost design problem. The discovery launch counts, so a mean of ≤ 20 launches means E[rounds] ≤ 9.5.

## 2. Out-of-family cells with mean launches > 20

Source: `bench/apex_results.json`, `supplements.out_of_family.cells`, 236 cells at 20,000 campaigns each.

- `apex` exceeds 20 in 29 cells, maximum 31.01.
- `slack_stop` exceeds 20 in 22 cells, all among those 29, maximum 30.76.
- By family (apex): loss_curve 12, concentrated 7, swap_size 4, unbalanced 3, intermittent 3.
- By design: 200:2 13, 100:2 8, 100:3 6, 200:3 2.

Key format: family/population/n/m/quarters-of-margin/detail. Target +1 = PASS, −1 = BLOCK, "bd" = exact margin.

| Cell | Target | apex launches | slack launches | apex correct % | slack correct % | K10 correct % | apex P(>20) % |
|---|---|---:|---:|---:|---:|---:|---:|
| concentrated/A/200/2/6/lose6 | −1 | 31.01 | 30.76 | 38.1 | 37.9 | 31.8 | 88.5 |
| concentrated/B/100/2/6/lose3 | −1 | 28.53 | 29.20 | 70.5 | 71.2 | 37.0 | 81.4 |
| concentrated/B/100/2/2/lose1 | +1 | 26.32 | 25.55 | 68.1 | 65.6 | 53.3 | 75.2 |
| concentrated/A/200/2/2/lose2 | +1 | 24.21 | 23.31 | 32.6 | 31.5 | 36.2 | 60.5 |
| loss_curve/D/100/2/6 | −1 | 23.67 | 22.24 | 51.0 | 47.8 | 37.1 | 59.4 |
| swap_size/B/200/2/5/swap4 | −1 | 23.40 | 22.50 | 12.1 | 11.8 | 8.7 | 47.5 |
| swap_size/B/200/2/2/swap4 | +1 | 23.32 | 22.41 | 61.1 | 58.8 | 51.6 | 55.2 |
| concentrated/B/200/2/2/lose2 | +1 | 23.04 | 22.86 | 92.4 | 91.7 | 82.1 | 62.0 |
| swap_size/B/100/2/2/swap2 | +1 | 22.91 | 22.21 | 39.5 | 37.9 | 24.8 | 56.9 |
| intermittent/B/200/2/2/swap8 | +1 | 22.53 | 22.54 | 43.1 | 43.5 | 37.4 | 47.8 |
| loss_curve/B/200/2/6 | −1 | 22.37 | 21.23 | 58.5 | 55.6 | 49.9 | 55.5 |
| loss_curve/B/100/2/6 | −1 | 21.86 | 20.85 | 35.1 | 33.1 | 27.1 | 47.5 |
| unbalanced/B/100/2/4/gain2/lose4 | bd | 21.76 | 22.98 | see below | see below | see below | 48.7 |
| loss_curve/D/200/2/6 | −1 | 21.75 | 20.61 | 77.5 | 73.1 | 65.9 | 54.4 |
| unbalanced/B/200/2/4/gain4/lose8 | bd | 21.44 | 20.65 | see below | see below | see below | 34.8 |
| intermittent/B/100/2/2/swap4 | +1 | 21.37 | 21.47 | 27.1 | 26.7 | 18.4 | 47.9 |
| concentrated/B/200/2/6/lose6 | −1 | 21.35 | 21.25 | 90.8 | 90.3 | 70.6 | 51.5 |
| concentrated/A/200/3/6/lose9 | −1 | 21.30 | 22.89 | 71.7 | 75.6 | 60.8 | 48.7 |
| unbalanced/B/100/3/4/gain3/lose6 | bd | 21.14 | 20.42 | see below | see below | see below | 32.4 |
| loss_curve/D/200/2/5 | −1 | 21.04 | 19.04 | 26.1 | 23.6 | 22.4 | 44.7 |
| loss_curve/D/100/2/5 | −1 | 21.02 | 19.58 | 14.7 | 13.5 | 11.1 | 43.6 |
| loss_curve/D/100/3/6 | −1 | 20.87 | 20.83 | 65.2 | 65.2 | 56.4 | 50.5 |
| loss_curve/B/100/3/6 | −1 | 20.77 | 19.96 | 54.2 | 52.1 | 45.6 | 48.3 |
| loss_curve/A/200/3/6 | −1 | 20.72 | 20.75 | 55.8 | 55.2 | 51.0 | 46.7 |
| loss_curve/A/100/3/6 | −1 | 20.47 | 20.69 | 33.1 | 33.1 | 28.3 | 44.7 |
| swap_size/A/200/2/5/swap4 | −1 | 20.44 | 18.69 | 6.8 | 6.6 | 6.8 | 39.5 |
| loss_curve/A/200/2/6 | −1 | 20.31 | 19.67 | 29.2 | 28.3 | 28.5 | 47.6 |
| intermittent/B/100/3/2/swap6 | +1 | 20.29 | 19.27 | 38.3 | 36.5 | 31.2 | 46.5 |
| loss_curve/A/100/3/1 | +1 | 20.03 | 19.46 | 74.1 | 72.0 | 72.0 | 47.4 |

Exact-margin cells have no correct rate. Their false PASS / false BLOCK rates (%):

| Cell | apex | slack | K10 |
|---|---|---|---|
| unbalanced/B/100/2/4 | 0.45 / 0.54 | 0.45 / 0.54 | 0.11 / 0.13 |
| unbalanced/B/100/3/4 | 0.26 / 0.33 | 0.25 / 0.32 | 0.05 / 0.04 |
| unbalanced/B/200/2/4 | 0.27 / 0.41 | 0.26 / 0.41 | 0.12 / 0.14 |

**Pattern.** Every over-budget cell is one where the policy gains power from the extra launches: apex beats K10 in correct rate in 23 of the 26 non-boundary rows. The overrun cells are mostly moderate-effect laws (loss 1.5m, or 0.5m) or laws that look like a persistent concentrated change. Cost breaks where the fitted tables judge the campaign "promising" and the law makes that true only slowly.

**Reproduction** (5,000 campaigns, my seed, vectorized `apex_stop.score_many` on `apex_oof.draw` with my rng):

| Cell | apex launches (suite) | slack launches (suite) | apex correct % (suite) |
|---|---|---|---|
| concentrated/A/200/2/6/lose6 | 31.19 (31.01) | 30.82 (30.76) | 37.5 (38.1) |
| concentrated/B/100/2/6/lose3 | 28.67 (28.53) | 29.29 (29.20) | 70.7 (70.5) |

**Mechanism, worst cell: concentrated/A/200/2/6/lose6**

The law: population A at 200 tasks is 140 always-pass, 30 never-pass and 30 tasks at 2/3. The candidate never passes on 6 always-pass tasks, so the loss is 3 points against a margin of 2. Per round the excess over the margin is 2 tasks, against noise from the 30 mixed tasks with a standard deviation of about 3.65 tasks (my arithmetic, not from the code).

Launch distribution (5,000 campaigns, apex):
- 88.9% of campaigns exceed 20 launches; 19.4% reach 41, of which only 0.8 points end in a verdict there.
- Retirements by round, % of campaigns: round 2: 0.5; round 3: 0.6; round 4: 0.1; round 12: 0.1; **round 16: 42.6**; **round 20 (horizon): 18.7**.
- Looks 5, 7 and 9 retire nobody; look 12 retires 0.1%. The futility looks do nothing.
- Cumulative BLOCK verdicts by round 5 / 9 / 10 / 12 / 16 / 20: 1.1 / 9.9 / 13.3 / 20.9 / 32.7 / 37.5%.

Scalar walk (300 campaigns, exact state, mean 31.8 launches):
- 280 of 300 are still running after round 9, and 268 after round 10.
- Median PASS wealth collapses: log_40 of wealth is −3.9 at round 9 and −8.4 at round 16.
- Median BLOCK wealth hovers just below its start and drifts down: log_40 of wealth is −0.07 at rounds 5–7, −0.2 at round 10, −0.4 at round 12, −1.4 at round 16. The interquartile range at round 10 is (−1.23, +0.41).
- Only about 22% of survivors have either wealth above 40^0.5 at any round from 7 to 14.
- Median BLOCK stake rises from 18/64 at round 2 to 26/64 at round 10 and sits at the 31/64 plateau from round 12.
- So: the prefix features show six always-lost tasks, a "persistent loss" pattern that in the benchmark family predicts fast BLOCK growth. The cuts at looks 2–12 keep essentially everyone. Typical wealth does not grow, and the mass is dumped at look 16 and the horizon.
- My interpretation (not proved): the stake is too large for the noise from the 30 mixed tasks, which the forecaster's shifts do not remove, so the median path has near-zero or negative growth while the upper tail crosses.

**Mechanism, concentrated/B/100/2/6/lose3** (5,000 campaigns; walk of 300 in `w1.txt`)
- Here wealth does grow, but slowly: median log_40 of BLOCK wealth is 0.21 at round 5, 0.53 at round 9 and 0.70 at round 14. Stakes sit at 31–33/64.
- BLOCK verdicts by round 9 / 10 / 12 / 16 / 20: 12.0 / 18.5 / 32.0 / 56.5 / 70.7%.
- Retirement before round 20 is negligible; 15.0% retire at the horizon.
- 82.5% exceed 20 launches; 17.6% reach 41.
- The overrun is the price of real power: 70.7% correct against 37% for K10.

**In-family-like contrast, loss_curve/B/100/2/5** (mean 18.9 launches)
- Retirements (% of campaigns): 23.3 at look 5; 9–10 at each of rounds 6, 7, 8, 9. Only 4.3% retire at the horizon, and 30.9% exceed 20 launches.
- This is the profile the tables were fitted to produce: about 70% retired by round 9, a few long runs.

**Structural conclusion**
- Mean ≤ 20 in-family is an average of "retire about 60–70% by round 9" and "run the rest up to 41". No law-free reason forces the first part.
- Laws exist under which more than 93% of campaigns are still alive after 9 rounds and more than 89% after 10 (measured above).
- So for this policy, sup over laws of E[min(τ, R)] is essentially the path bound 2R + 1. Early fitted retirements give no universal credit.

## 3. Three universal-cost baselines on top of the selected candidates

**Implementation**
- The policy is causal. A hard cap at r rounds is therefore exactly: verdict kept iff launches ≤ 2r + 1, else INCONCLUSIVE at 2r + 1 launches.
- This was applied to `(verdict, launches)` from the exact-audited vectorized scorer. No scorer has a horizon argument (`HORIZON = 20` is a module constant).
- Coin = 9 rounds surely, plus round 10 with probability 1/2, scored as the average of the cap-9 and cap-10 results. Its path-wise bound is ≤ 20 expected launches under every law.
- Stakes are unchanged, that is, still sized for 20 rounds via `HORIZON − t`. The caps are therefore pessimistic relative to a cap-aware stake.

**K10** is the real comparator: `bench.next_eval_paths.score(d, old, new, ("K10",), False)`, which calls `bench/night_k10.py` and the installed agentstats gate.
- Formula, from `night_k10.py`: T = Σ(new − old over 10 runs × n tasks) + m·10n.
- half = 1.96·sqrt(Σ_i c_i(20 − c_i)/19), where c_i is task i's pooled passes over the 20 runs. This is task-stratified, not a plain pooled two-proportion z-test.
- A Welch-t half-width is used when a run-to-run overdispersion chi-square (9 df, 5%) fires.
- PASS iff T ≥ half; BLOCK iff T < −half. Always 20 launches.

5,000 campaigns per law, seed `PCG64([20261217, j])`. Standard error is at most 0.7 points per cell. Columns are mean launches / correct %.

| Law | K10 correct % | Uncapped | Cap 9 (≤19) | Cap 10 (≤21) | Coin (≤20) |
|---|---:|---:|---:|---:|---:|
| loss_curve/B/100/2 θ=0.5m | 44.4 | 19.27 / 40.7 | 15.95 / 16.1 | 16.73 / 20.5 | 16.34 / 18.3 |
| loss_curve/B/100/2 θ=0.75m | 13.7 | 16.63 / 10.0 | 14.66 / 3.3 | 15.12 / 4.2 | 14.89 / 3.8 |
| loss_curve/B/100/2 θ=1.25m | 9.1 | 18.88 / 9.8 | 15.43 / 2.9 | 16.05 / 3.5 | 15.74 / 3.2 |
| loss_curve/A/100/2 θ=0.5m | 19.9 | 18.75 / 19.1 | 15.32 / 7.7 | 16.02 / 9.3 | 15.67 / 8.5 |
| loss_curve/A/100/2 θ=0.75m | 8.0 | 17.02 / 5.9 | 14.84 / 2.7 | 15.37 / 3.0 | 15.10 / 2.8 |
| loss_curve/A/100/2 θ=1.25m | 6.3 | 16.66 / 5.6 | 14.51 / 1.8 | 15.01 / 2.1 | 14.76 / 2.0 |
| loss_curve/B/100/3 θ=0.5m | 68.6 | 19.10 / 65.0 | 15.58 / 26.3 | 16.43 / 33.8 | 16.00 / 30.0 |
| loss_curve/B/100/3 θ=0.75m | 22.2 | 16.29 / 17.2 | 13.48 / 4.3 | 14.01 / 5.9 | 13.75 / 5.1 |
| loss_curve/B/100/3 θ=1.25m | 14.6 | 17.76 / 15.8 | 14.25 / 3.4 | 14.87 / 4.9 | 14.56 / 4.2 |
| loss_curve/A/100/3 θ=0.5m | 36.8 | 18.96 / 36.4 | 14.59 / 9.3 | 15.38 / 12.4 | 14.98 / 10.8 |
| loss_curve/A/100/3 θ=0.75m | 12.1 | 16.10 / 10.0 | 13.52 / 2.5 | 14.00 / 3.5 | 13.76 / 3.0 |
| loss_curve/A/100/3 θ=1.25m | 9.8 | 17.56 / 10.1 | 14.40 / 2.6 | 15.01 / 3.4 | 14.71 / 3.0 |
| loss_curve/B/200/2 θ=0.5m | 69.2 | 19.50 / 63.4 | 16.02 / 28.1 | 16.90 / 35.6 | 16.46 / 31.9 |
| loss_curve/B/200/2 θ=0.75m | 21.5 | 16.73 / 14.1 | 14.31 / 3.6 | 14.87 / 5.0 | 14.59 / 4.3 |
| loss_curve/B/200/2 θ=1.25m | 15.9 | 19.49 / 16.9 | 15.81 / 4.7 | 16.56 / 5.7 | 16.19 / 5.2 |
| loss_curve/A/200/2 θ=0.5m | 35.2 | 16.49 / 24.5 | 13.79 / 7.7 | 14.38 / 10.3 | 14.08 / 9.0 |
| loss_curve/A/200/2 θ=0.75m | 11.6 | 14.13 / 6.4 | 12.72 / 1.7 | 13.05 / 2.2 | 12.88 / 1.9 |
| loss_curve/A/200/2 θ=1.25m | 10.3 | 16.97 / 8.3 | 14.51 / 2.6 | 15.13 / 3.2 | 14.82 / 2.9 |
| loss_curve/B/200/3 θ=0.5m | 93.4 | 18.59 / 94.0 | 16.27 / 59.6 | 16.98 / 68.6 | 16.63 / 64.1 |
| loss_curve/B/200/3 θ=0.75m | 37.7 | 19.56 / 29.4 | 15.28 / 7.4 | 16.07 / 9.9 | 15.67 / 8.6 |
| loss_curve/B/200/3 θ=1.25m | 27.5 | 18.55 / 27.4 | 14.62 / 8.3 | 15.33 / 10.9 | 14.98 / 9.6 |
| loss_curve/A/200/3 θ=0.5m | 63.3 | 19.77 / 58.4 | 15.49 / 24.8 | 16.35 / 30.3 | 15.92 / 27.6 |
| loss_curve/A/200/3 θ=0.75m | 19.6 | 17.42 / 14.5 | 14.19 / 3.9 | 14.78 / 4.8 | 14.49 / 4.4 |
| loss_curve/A/200/3 θ=1.25m | 17.1 | 18.32 / 16.5 | 14.85 / 4.8 | 15.50 / 6.4 | 15.17 / 5.6 |
| **Mean of the 24** | **28.64** | — / **25.80** | — / **10.00** | — / **12.48** | — / **11.24** |
| concentrated/A/200/2/6/lose6 | 30.9 | 31.19 / 37.5 | 18.54 / 9.9 | 20.32 / 13.3 | 19.43 / 11.6 |
| concentrated/B/100/2/6/lose3 | 36.9 | 28.67 / 70.7 | 18.61 / 12.0 | 20.26 / 18.5 | 19.44 / 15.3 |
| concentrated/B/100/2/2/lose1 | 53.8 | 26.21 / 68.6 | 18.42 / 16.5 | 19.93 / 23.6 | 19.17 / 20.0 |
| concentrated/A/200/2/2/lose2 | 36.5 | 24.26 / 32.6 | 17.02 / 7.5 | 18.24 / 10.3 | 17.63 / 8.9 |
| concentrated/B/200/2/6/lose6 | 71.3 | 21.41 / 90.4 | 17.58 / 41.3 | 18.63 / 52.9 | 18.11 / 47.1 |
| loss_curve/D/100/2 θ=1.5m | 36.4 | 23.87 / 50.7 | 17.10 / 12.5 | 18.30 / 16.9 | 17.70 / 14.7 |
| swap_size/B/200/2/2/swap4 | 50.4 | 23.31 / 61.2 | 17.75 / 14.7 | 18.85 / 20.7 | 18.30 / 17.7 |
| intermittent/B/200/2/2/swap8 | 37.6 | 22.44 / 42.3 | 17.12 / 7.6 | 18.06 / 11.4 | 17.59 / 9.5 |
| **Mean of all 20 concentrated cells** | **70.2** | — / **75.65** | — / **50.01** | — / **55.37** | — / **52.69** |

- `slack_stop` uncapped on the same draws: 24.83 on the 24 near-margin laws and 75.39 on the 20 concentrated cells.
- I also ran loss_curve θ = 0 and θ = m for A and B, the remaining 12 concentrated cells, swap_size/B/200/2/5/swap4 and unbalanced/B/100/2/4. They are in `panel_5000.json`.
- Largest mean launches over the 65 laws run: uncapped 31.19, cap 9 18.61, cap 10 20.32, coin 19.44.

**Cap frontier, same candidates** (24 near-margin A/B loss-curve laws; maximum mean launches over all 65 laws run; K10 = 28.64)

| Cap, rounds | 6 | 8 | 9 | 10 | 12 | 14 | 16 | 20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Near-margin correct % | 3.0 | 7.4 | 10.0 | 12.5 | 17.0 | 20.6 | 23.2 | 25.8 |
| Max mean launches | 12.99 | 16.85 | 18.61 | 20.32 | 23.67 | 26.71 | 29.49 | 31.19 |

**Findings (measured, exploratory)**
1. A hard or coin cap near 20 launches on the current stakes forfeits 55–60% of near-margin power. The coin gives 11.2% against 25.8% uncapped and 28.6% for K10, about 17 points behind K10.
   - On concentrated laws the uncapped policy leads K10 by 5.5 points; the coin trails K10 by 17.5.
   - The competitive advantage lives entirely in rounds 10–20: only about 40–45% of eventual verdicts occur by round 10.
2. The caps waste budget in-family: coin means are 13–16.6 launches on loss-curve laws, because the fitted early retirements still fire. A universal controller should spend this slack where it is provable.
3. Part of the loss is an artefact: stakes are tuned to cross by round 20. A fair horizon-10 design needs horizon-aware stakes; none was tested here.
   - `bench/APEX_LIMITS.md` §1 gives context: the ceiling for any valid test at a mean of 20 in-cell is 37.55% on 72 no-swap cells, the law-aware kernel reaches 32.24%, and K10 29.16%.
   - That ceiling is a per-law mean constraint, not a universal one.
4. In `apex_stop.py::credit`, the committed coin is a threshold coin, measured at +0.86 points. It is not a cost device. A horizon coin is a separate, independent coin (see §1).

## 4. Hooks for a provable cost controller without touching pinned files

`bench/*` is not in `FROZEN.sha256`. The apex and slack modules and locks are pinned by registration hashes (`apex_stop.INPUTS`, `LOCK_SHA256`), so the route is new modules that import them.

1. **State subclass** — the pattern Apex itself used for futility.
   - Write `class CostState(bench.apex_stop_state.State)` and override `advance()`: call `super().advance()`, then, if not `self.held`, consult the controller and set `self.held = True; self.actions = (0, 0); self.reason = "budget"`.
   - Available at that point, all functions of completed rounds: `self.round`, `self.wealth_ratios()` / `tuple_distance(...)`, `self.observation` (mode/kind/raw variance), `self.losses`, `self.gains`, `self.flags`, per-task `_old/_new/_joint`, and `self._snapshot` at looks.
   - A committed coin or budget schedule goes in as a constructor argument.
   - Retirement is then possible at every round 1..19, not only at the 18 look rounds.
2. **Horizon-aware stakes in the same subclass.**
   - After `super().advance()`, overwrite `self.actions` with a predictable integer pair in 2..63. `forecast(side)` reads `self.actions[side]` and re-projects the shifts, so validity is kept by construction.
   - This is how to replace the `HORIZON − t` term by remaining budgeted rounds without editing `slack_stop_model.stake`.
3. **Zero-code post-processing for any controller that depends only on (design, coin, round).**
   - Hard caps, randomized horizons and predictable schedules: truncate `Result(verdict, launches)` as in `panel.py`. This is exact by causality.
   - Expected-credit scoring of a horizon coin is the mixture of truncations.
4. **Expressible in existing table formats, but needing a new lock** (the current lock is hash-pinned).
   - A cut row of −1 at look 9 is "always retire", that is, a hard cap at 9 rounds.
   - A futility row of (0, 0, 0, 0) at round 10 retires everything not crossed, that is, a cap at 10.
   - `apex_stop_state.build(previous, name, tables)` accepts arbitrary `Tables`; `slack_build(n, m, config, cuts, effects)` accepts arbitrary cuts.
5. **Vectorized scoring of data-dependent controllers.**
   - `apex_stop_paths.accumulate` exposes per-round float distances internally but has no per-round callback, and `wealth=True` records wealth only at the stop.
   - A new module must copy `accumulate` with an extra retirement mask, as `apex_stop_paths` copied `slack_stop_paths.accumulate`, and reuse `audit` / `replay` for exact scalar checks.
   - Alternatively use the scalar state: about 0.05 s per campaign at n = 100 and 0.17 s at n = 200.
6. **Wealth-based controllers.**
   - `apex_stop.stop()` returns exact capped wealth shares and the veto at the stop; `apex_supplements.coin_update` holds the expected-credit accounting. A two-coin design (horizon coin and threshold coin) can be scored from these plus hook 3.
   - Structural fact for any provable data-dependent rule (not tested): under every law at most one directional null is false, so at least one wealth is a supermartingale and Ville bounds its excursions. That gives a law-free bound on the probability of "continue because the true-null side looks promising", but none on the false-null side.
7. **Evaluation harness.**
   - `bench/apex_oof.py::cells()` and `draw(spec, rng, size)` take any caller-supplied rng, and `population()` gives the suite populations.
   - This is enough for a new registered suite on a fresh domain without touching `apex-oof/1`.

## Risks and things not done
- All panel numbers come from one seed per law and 5,000 campaigns (300 for the walks). No familywise treatment.
- No cap-aware stake was tested, so the cap and coin rows understate what a properly designed short-horizon policy could reach.
- The "over-betting" explanation of the worst cell is an interpretation of the trajectories. I did not measure per-round growth rates against stake size.
- I did not read `edge_stop_features.single` / `features` in detail (group definitions), nor sections 2–8 of `APEX_LIMITS.md` beyond the summary.
- I did not investigate why `plus` versus `slack_stop` differ by cell at the level of individual cut tables.