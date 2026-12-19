# apex_b: size-free forecaster, consistent stake, projection-based retirement — tuning-stream measurement

Everything below is tuning-stream output (domain `apex-tuning/2/robust/...`), not evidence. Nothing was written inside the repository (`git status` is clean). No development, scored, `apex-oof/1` or earlier seeds were used, and nothing was tuned on `bench/slack_scored.json.gz`.

All files are in `/tmp/claude-0/s/647859284058/scratchpad/apex/proto-robust/`.

## 1. Bottom line

1. **apex_b holds the launch budget everywhere I measured, and slack_stop does not.**
   - Benchmark, 1,084 settings: worst mean 18.63 launches.
   - `tuning-wide/1`, 160 laws on fresh draws: worst 18.75, none over 19.6. slack_stop has 14 laws over 20 (worst 32.14).
   - 30 deterministic surrogate laws: worst 19.33. slack_stop reaches 21 to 29 launches on 12 of them.
2. **apex_b loses clearly on the benchmark.** On the 432 alternatives it scores 17.66% against 24.08% for slack and 20.61% for K10.
   - Against slack: −6.42 pooled, −3.50 without swaps, −9.34 with swaps, −7.20 on historical settings, −2.77 on synthetic. It beats slack in 0 of the 432 settings.
   - Against K10: −2.95 pooled, so the pooled lead is gone.
   - Historical guard: 97 of 144 settings are more than 1 point below K10 at 20,000 draws (slack: 0).
   - Guard cell at 100,000 campaigns: −11.40 (se 0.14) against K10. Slack is −0.88 (se 0.11).
   - It would fail selection criteria 2 and 3.
3. **What the wide family gains in return.** apex_b is +1.08 points over slack on all 160 laws (27.60 against 26.52) and +1.21 on the 141 laws without missing arms (31.25 against 30.04), at about one launch less on average and with the budget held. K10 at its fixed 20 launches is still ahead there (36.40).
4. **The ablations split cleanly.**
   - *Forecaster.* The size-free forecaster inside slack costs −1.95 on the 432: −3.54 on swap cells and −0.36 without swaps. It changes historical by −0.32 and synthetic by +1.61. It repairs the failing guard cell (−0.05, se 0.11, at 100,000 campaigns).
   - *Forecaster and budget.* The forecaster does not cure slack's budget failures outside the benchmark: on `tuning-wide/1` the worst law still costs 31.2 launches and 14 laws exceed 20.
   - *Retirement.* The retirement rule is what holds the budget, and it is where the benchmark points are lost: −4.00 on the 432 and −9.01 on historical when it alone replaces slack's. On the wide family the same swap costs only −0.39.
5. **Recommendation.** Do not select apex_b. Keep the forecaster as a component for the next candidate. Treat the retirement rule as a budget safety net, not as a replacement for slack's fitted rule (section 9).

## 2. Design

The kernel, capitals, threshold 40, factor floor 1/64, `bench.next_predict.project`, crossing logic and inherited vetoes are unchanged. One set of constants serves all four designs.

Notation: after t completed rounds, task i has x_i baseline passes and y_i candidate passes (a missing arm counts as not passed). n is tasks, m the margin in points, s = +1 for PASS and −1 for BLOCK. d_s is the repository's integer distance ceil(32·log2(40/W_s)) clipped to 0..320. SCALE = 32/ln 2.

### 2.1 Forecaster

Task classes:
- **L:** x_i = t, with k_i = t − y_i losses.
- **G:** x_i = 0, with k_i = y_i gains.
- **U:** 0 < x_i < t, with j_i = min(x_i + y_i, 2t − x_i − y_i).

HL[k], HG[k] and U[j] are the class counts, for k = 0..t and j = 1..t.

1. **Flaky count from the baseline arm.** Nφ = 0.40·n at t = 1. For t ≥ 2, Nφ = (ΣU + 1.0·n/100)/P_t, where P_t = 1 − 2·B_t and B_t = ∏_{i<t}(2i+1)/(2i+2).
2. **Flaky background per cell.** E0[k] = 2.0·Nφ·C(t,k)·J(2t−k, k), where J(a,b) is the mean of p^a(1−p)^b under Beta(½,½) (`bench.next_predict.beta(1,1,a,b)`).
3. **Mixture over change rates.** The grid is ρ ∈ {0, 1/32, 1/16, 1/8, 1/4, 1/2, 3/4, 1}, with Lk[k,j] = C(t,k)·ρ_j^k·(1−ρ_j)^(t−k).
   - Cold start every round: c_0 = ΣH, c_j = 0.25 for j ≥ 1.
   - Ten EM steps: den_k = E0[k] + Σ_j c_j·Lk[k,j], then c_j ← c_j·Σ_k H[k]·Lk[k,j]/den_k.
   - Recompute den, then ρ̂_k = Σ_j c_j·ρ_j·Lk[k,j]/den_k and r0_k = E0[k]/den_k.
   - Run once on HL and once on HG.
4. **Discordance calibration.** δ_t(j) = 2(j+½)(2t−j+½)/((2t+1)(2t+2)). C_U = losses + gains − Σ_{k≥1} k·(HL[k]+HG[k]). ψ = clip((C_U + 1)/(t·Σ_j U[j]·δ_t(j) + 1), 0, 2).
5. **Predicted mean μ_i and variance v_i of the next difference.**
   - Class L, k ≥ 1: μ = −ρ̂L_k, q = ρ̂L_k + r0L_k·ψ·δ_t(k), v = q − μ².
   - Class G, k ≥ 1: μ = +ρ̂G_k, same form.
   - Tasks that never moved: μ = 0, v = (HL[0]·qL_0 + HG[0]·qG_0)/max(1, HL[0]+HG[0]).
   - Class U: μ = 0, v = ψ·δ_t(j).
   - At t = 0 everything is 0.
6. **Shifts.** values_i = round(1638400·(μ_i − s·(a_s/64)·v_i)), then `project(values, m, s, a_s, 1)`.

Nothing depends on k = 2mn/100, on a panel or on a pass rate.

### 2.2 Stake (same formula for both sides)

- v_pred = Σ_i v_i / n, and v̂ = max(0.004, (t·v_pred + 0.05)/(t + 1)).
- a = 16 at t = 0.
- Otherwise a = clip(floor(1.9·64·sqrt(d_s/(SCALE·n·v̂·(20−t))) + ½), 2, min(48, 16 + 10t)).

### 2.3 Retirement (a look after every completed round t ≥ 2, when no side has crossed)

Per side, with Δ_r = d(r−1) − d(r):
- S1 = Σ_{r=2..t} r·Δ_r and S2 = Σ r·Δ_r².
- w1 = t(t+1)/2 − 1, w2 = t(t+1)(2t+1)/6 − 1, n_eff = w1²/w2, g = S1/w1.
- v_ret = (t·v_pred + 0.025)/(t + 0.5), and λ = a_s/(64(1 − s·m/100)) with the stake just chosen for the next round.
- noise = λ·sqrt(n·v_ret)·SCALE, and spread = max(0, S2/w1 − g²).
- σ = sqrt((0.25·noise² + n_eff·spread)/(n_eff − 0.75)) + 1.
- snr = g·sqrt(n_eff)/σ, and h = clip((4 − snr)/3, 0, 1).
- Window r = min(20 − t, max(1 + 2h, 9 + 11h − t)).
- cut = −0.85 for t < 9 and −1.5 for t ≥ 9.
- margin_s = (g·r − d_s)/(σ·sqrt(r + r²/n_eff)) − cut·h.

The campaign retires as INCONCLUSIVE when both margins are negative, and always stops at 20 rounds.

In words: noisy growth (h = 1) may use the full horizon if a projection with drift uncertainty gives it a chance. Steady growth (h = 0) continues only while its plain projection reaches 40 by round 9. That is the guard for nearly deterministic laws.

### 2.4 Constants and where they came from

There are 24 numbers plus the 8-point rate grid, and none of them is per design. Slack has about 6,200 fitted integers per design.

| constant | value | origin |
|---|---|---|
| rate grid | 0, 1/32 … 1 | fixed a priori |
| φ0, flaky share after round 1 | 0.40 | wide tune scan over 0.1 / 0.2 / 0.4 |
| background multiplier γ | 2.0 | wide tune scan over 0.5 / 1 / 2 / 3 / 4 |
| pseudo unstable tasks per 100; component start; EM steps; tilt; ψ pseudo count | 1; 0.25; 10; 1; 1 | first guess; scans flat |
| κ | 1.9 | conversion of slack's locked strength (480 to 600 gives 1.6 to 2.0), so indirectly benchmark-informed; wide scan of 1.6 / 2.2 / 2.5 did not beat it at matched cost |
| variance prior v0; weight; floor | 0.05; 1 round; 0.004 | v0 a priori; weight and floor lowered from 2 and 0.01 on the deterministic surrogates (flat on wide) |
| opening stake; ramp; cap | 16; +10 per round; 48 | wide scan (9 / 12 / 16 / 20); ramp on surrogates; cap flat from 40 to 62 on wide |
| first look; T0; late-window floor | 2; 9; 3 | T0 from the budget (19 launches); others first guess |
| early cut | −0.85 | most lenient value on a 0.05 grid with every wide law (tune stream, 500 campaigns) and every coin-flip surrogate law (1,000 campaigns) at or below 19.4 launches, in all four designs |
| late cut | −1.5 | wide scan over 0.5 … −3 |
| snr limits | 1 and 4 | first guess; no effect on wide or benchmark; needed on surrogates |
| σ prior weight; +1 unit; retirement variance weight | 0.25; 1; 0.5 | wide scan of 0.1 / 0.25 / 0.5 / 1 for the first; others first guess |

About ten of these were moved from their first value during tuning.

### 2.5 The reasoning in the brief, checked

- **PASS side: confirmed.** One always-failing task in 100 at margin 2 gives 0.98 log units per round with full shifts at stake 62, against 0.31 at the best unshifted stake (λ = 0.51). In the surrogate law (100:2, one failing task) every campaign passes in 8 rounds.
- **BLOCK side: not symmetric.** Shifts on failing tasks are capped by admissibility, (1+m)(63/a − 1). For three failing tasks in 100 the best BLOCK stake is about 38 to 40 (0.54 per round), and stake 62 gives 0.11 per round. A cap near 48 is a reasonable single value; higher caps help PASS and hurt BLOCK.
- **"Cure for budget failures": not confirmed.** See section 6.

## 3. Families used for setting constants

**`tuning-wide/1`** is frozen in `tuning_wide_1.json` (law-list SHA-256 `55d85141…`), built by `tw_family.py` before any candidate was run on it. It has 160 laws, 40 per design.
- A law is a pair of per-task pass probabilities (p, q) and a missing-arm rate. Arms, tasks and rounds are independent.
- *Population:* flaky share 0 (probability 0.15) or U(0.02, 0.5); flaky p ~ Beta(α, β) with α, β log-uniform on [0.3, 3]; the rest stable, with pass share U(0.5, 0.95).
- *Change:* diffuse (58 laws), concentrated loss (27), balanced swap (39), unbalanced swap (27), gain only (9). Sizes are log-uniform on 1..0.08n. Half are deterministic and half intermittent with rate U(0.3, 0.95).
- *Extras:* random flips U(0.002, 0.03) in 52 laws; missing arms U(0.005, 0.03) in 19 laws.
- *Mean loss:* U(0, 2m), reached exactly by diffuse thinning or boosting.

**Deterministic surrogates** (`det_surrogate.py`): 90% always-pass and 10% never-pass tasks, c always-pass tasks never pass for the candidate, with and without 4% coin-flip tasks. 30 laws.

## 4. Benchmark: all 1,084 settings × 2,000 campaigns, same draws

Stream `…/bench/<setting>`, opened once, after the constants were frozen.

| group | settings | apex_b | slack | K10 | apex_b − slack (se) | apex_b − K10 | slack − K10 | launches apex_b / slack |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| stress, no swap | 216 | 22.56 | 26.06 | 29.01 | −3.50 (0.04) | −6.45 | −2.95 | 15.48 / 17.38 |
| stress, with swap | 216 | 12.76 | 22.10 | 12.21 | −9.34 (0.04) | +0.55 | +9.89 | 12.55 / 17.25 |
| all 432 | 432 | 17.66 | 24.08 | 20.61 | −6.42 (0.03) | −2.95 | +3.47 | 14.02 / 17.31 |
| no swap, 0.5m | 72 | 45.76 | 50.69 | 55.02 | −4.93 (0.09) | −9.26 | −4.33 | 16.98 / 18.25 |
| no swap, 0.75m | 72 | 11.23 | 13.59 | 18.54 | −2.36 (0.06) | −7.31 | −4.95 | 14.52 / 16.27 |
| no swap, 1.25m | 72 | 10.69 | 13.89 | 13.46 | −3.20 (0.06) | −2.77 | +0.43 | 14.96 / 17.62 |
| no swap, 100:2 / 100:3 | 63 / 63 | 13.39 / 22.88 | 15.52 / 26.34 | 17.64 / 28.35 | −2.13 / −3.47 | −4.25 / −5.47 | | 15.08 / 16.91; 15.51 / 17.32 |
| no swap, 200:2 / 200:3 | 45 / 45 | 21.55 / 35.97 | 24.80 / 41.66 | 29.83 / 45.02 | −3.26 / −5.69 | −8.28 / −9.05 | | 15.52 / 17.32; 15.98 / 18.19 |
| swap, 100:2 / 100:3 | 63 / 63 | 7.78 / 12.46 | 12.48 / 21.93 | 5.35 / 9.49 | −4.69 / −9.48 | +2.43 / +2.97 | | 12.60 / 17.24; 12.35 / 16.87 |
| swap, 200:2 / 200:3 | 45 / 45 | 12.61 / 20.30 | 21.30 / 36.61 | 13.41 / 24.41 | −8.69 / −16.31 | −0.80 / −4.11 | | 12.71 / 17.12; 12.57 / 17.91 |
| historical | 144 | 85.61 | 92.81 | 89.32 | −7.20 (0.05) | −3.72 | +3.48 | 14.66 / 15.07 |
| synthetic | 320 | 48.12 | 50.89 | 10.55 | −2.77 (0.03) | +37.57 | +40.34 | 14.54 / 15.83 |

The three layouts give the same gap (−6.40 taskwise, −6.48 mixture50, −6.37 whole_round). My slack − K10 numbers match the scored record (+3.47, −2.95, −4.95 against +3.48, −2.99, −5.02).

**Launches.**

| design | apex_b mean / worst | over 19.6 / 19.75 / 20 | slack mean / worst | slack over 19.75 |
|---|---|---|---|---|
| 100:2 | 14.28 / 18.63 | 0 / 0 / 0 | 16.43 / 19.70 | 0 |
| 100:3 | 13.81 / 17.62 | 0 / 0 / 0 | 16.05 / 19.14 | 0 |
| 200:2 | 13.98 / 18.54 | 0 / 0 / 0 | 16.02 / 19.15 | 0 |
| 200:3 | 13.17 / 17.80 | 0 / 0 / 0 | 15.41 / 19.33 | 0 |

The worst apex_b settings are an-tool 100:2 uniform_2m (18.63) and an-tool 200:2 half_m (18.54).

**Historical guard.**
- At 2,000 draws, 95 of 144 settings are more than 1 point below K10 (slack: 0).
- I re-drew all 144 at 20,000 on a fresh stream (`…/hist20k/…`): 97 are more than 1 point below, 92 remain below −1 even at the upper two-standard-error bound, and 108 are below −0.45. The worst is −13.98. 21 settings are at or above K10.
- By design, settings below −1 at 20,000: 27 of 40, 31 of 40, 24 of 32 and 15 of 32.
- Against slack: 92 historical settings lose more than 3 points, the worst −25.3, and none gains.

**Boundary error rates** (false PASS / false BLOCK, mean and worst setting, in %).

| group | design | settings | apex_b PASS | slack PASS | apex_b BLOCK | slack BLOCK | bounds |
|---|---|---:|---|---|---|---|---|
| stress taskwise | 100:2 | 14 | 0.76 / 1.35 | 1.03 / 1.55 | 0.61 / 1.20 | 1.05 / 1.60 | 2.50 / 2.50 |
| stress taskwise | 100:3 | 14 | 0.78 / 1.50 | 1.25 / 2.05 | 0.61 / 1.30 | 0.98 / 2.10 | 2.50 / 2.50 |
| stress taskwise | 200:2 | 10 | 0.35 / 0.85 | 0.58 / 0.85 | 0.50 / 1.25 | 0.95 / 1.55 | 1.39 / 2.00 |
| stress taskwise | 200:3 | 10 | 0.35 / 0.75 | 0.66 / 1.00 | 0.41 / 0.90 | 0.87 / 1.40 | 1.39 / 2.00 |
| synthetic | 100:2 | 11 | 1.29 / 1.55 | 1.17 / 1.55 | 1.22 / 1.70 | 1.23 / 1.80 | 2.50 / 2.50 |
| synthetic | 100:3 | 11 | 1.52 / 1.95 | 1.15 / 1.40 | 1.07 / 1.65 | 1.05 / 1.75 | 2.50 / 2.50 |
| synthetic | 200:2 | 11 | 0.68 / 1.05 | 0.80 / 1.20 | 0.92 / 1.25 | 0.98 / 1.35 | 1.39 / 2.00 |
| synthetic | 200:3 | 11 | 0.80 / 1.05 | 0.87 / 1.05 | 0.95 / 1.30 | 0.98 / 1.40 | 1.39 / 2.00 |
| shared rounds (sensitivity) | 100:2 / 100:3 | 28 / 28 | 0.84 / 1.60; 0.61 / 1.30 | 1.12 / 2.05; 1.05 / 1.80 | 0.57 / 1.75; 0.52 / 1.55 | 0.91 / 2.45; 0.87 / 1.65 | 2.50 / 2.50 |
| shared rounds (sensitivity) | 200:2 / 200:3 | 20 / 20 | 0.47 / 1.10; 0.47 / 1.20 | 0.87 / 1.60; 0.80 / 1.45 | 0.62 / 1.35; 0.55 / 1.40 | 1.22 / 2.20; 1.04 / 1.95 | 1.39 / 2.00 |

Every apex_b rate is inside its bound. The largest share of a bound is 0.78 under independence and 0.86 under shared rounds; slack reaches 1.15 under shared rounds, as known. K10 reaches 2.9% to 4.25% in single settings.

## 5. tuning-wide/1 on fresh draws

Stream `…/tuning-wide/1/final/<law>`, opened once. 2,000 campaigns per law for the 141 complete-data laws; 300 per law through the exact scalar states for the 19 missing-arm laws. K10 is at its fixed 20 launches.

| | apex_b | slack |
|---|---|---|
| mean launches, 160 laws | 13.56 | 14.49 |
| worst law | 18.75 | 32.14 |
| laws over 19.6 / over 20 | 0 / 0 (0%) | 14 over 20 (8.8%) |

Slack's 14 over-budget laws are mostly at 100:2 and mostly concentrated or swap laws: 32.1, 31.3, 24.5, 22.2, 21.9, 21.8, 21.2, 21.1, 20.7, 20.5, 20.4, 20.3, 20.1, 20.1.

| law type | laws | apex_b | slack | K10 | launches apex_b (worst) | launches slack (worst) |
|---|---:|---:|---:|---:|---|---|
| all complete laws | 141 | 31.25 | 30.04 | 36.40 | 14.43 (18.75) | 15.34 (32.14) |
| diffuse | 52 | 31.09 | 30.46 | 37.25 | 14.83 (18.17) | 15.15 (21.20) |
| concentrated | 22 | 30.04 | 33.45 | 35.25 | 15.02 (18.36) | 16.61 (32.14) |
| balanced swap | 32 | 31.27 | 27.01 | 36.30 | 13.97 (18.05) | 14.99 (22.23) |
| unbalanced swap | 26 | 36.95 | 35.78 | 40.59 | 13.98 (18.75) | 15.61 (31.27) |
| gain only | 9 | 18.62 | 13.37 | 22.60 | 13.59 (17.62) | 13.76 (19.69) |
| deterministic change | 45 | 28.75 | 27.25 | 32.08 | 13.55 (18.75) | 14.78 (32.14) |
| intermittent change | 44 | 34.01 | 32.38 | 39.82 | 14.85 (18.26) | 16.12 (31.27) |
| with flips | 46 | 30.90 | 30.81 | 35.42 | 14.17 (18.75) | 15.81 (24.51) |
| near margin (0.6 to 1.4m) | 71 | 7.08 | 7.72 | 10.68 | 12.93 (18.36) | 14.80 (32.14) |
| far | 70 | 55.77 | 52.67 | 62.49 | 15.94 (18.75) | 15.88 (31.27) |
| missing arms | 19 | 0.53 | 0.44 | 25.39 | 7.09 (9.05) | 8.22 (18.23) |

- By design, apex_b − slack on all 160 laws is −4.42 (100:2), +0.09 (100:3), +2.64 (200:2) and +6.02 (200:3).
- On the 14 laws where slack breaks the budget, slack gets 49.0% at 22.7 launches and apex_b 35.7% at 16.6. On the other 146 laws apex_b is ahead, 26.83 against 24.37.
- Wrong-direction decisions: apex_b 0.09%, slack 0.10%, K10 0.25%.
- Against K10, apex_b loses more than 5 points on 75 laws and wins more than 5 on 2. The worst deficit is −67.0; slack's is −81.3.
- Missing arms: the kernel completes a missing arm adversely on each side. At 0.5% to 3% missing per arm that exceeds the margin, so neither ARCI policy can decide; apex_b retires sooner. The K10 figure counts a missing arm as a failure, which is my assumption and not a like-for-like comparison.

**Deterministic surrogates, 1,000 campaigns.** Entries are correct % / mean launches.

| law | apex_b | slack | K10 |
|---|---|---|---|
| 100:2, 1 failing, +4% coin-flip | 50.6 / 19.03 | 65.8 / 25.45 | 53.8 |
| 100:2, 3 failing, +4% | 43.3 / 18.17 | 72.3 / 29.44 | 35.0 |
| 100:3, 2 failing, +4% | 46.2 / 18.16 | 70.6 / 27.86 | 46.6 |
| 100:3, 4 failing, +4% | 43.6 / 17.94 | 66.2 / 27.10 | 29.9 |
| 200:2, 2 failing, +4% | 70.6 / 19.33 | 90.7 / 23.24 | 81.5 |
| 200:2, 3 failing, +4% | 18.6 / 16.92 | 29.0 / 26.82 | 23.4 |
| 200:3, 8 failing, +4% | 70.9 / 19.04 | 90.2 / 21.48 | 65.4 |
| 100:3, 2 failing, none | 100 / 17.00 | 100 / 23.00 | 100 |
| 100:3, 4 failing, none | 0 / 13.00 | 100 / 21.00 | 100 |
| 200:2, 3 failing, none | 0 / 13.00 | 0 / 11.00 | 100 |
| 200:3, 4 and 8 failing, none | 100 / 15.00 | 0 / 11.00 and 0 / 9.00 | 100 |

- Over all 30 laws apex_b has worst 19.33, mean 15.71 and none over 19.6.
- The steady-growth guard retires fully deterministic laws whose crossing would come after round 9: 100:3 with 4 failing, 200:2 with 3 or 5, 200:3 with 5 or 7. That gives 0% correct at 13 launches. It is the designed behaviour, and without the guard those laws cost 23 to 27 launches.
- At 1,000 draws the standard error is about 0.35 launches, so 19.33 is not certified under 19.6.

## 6. Ablations

**Benchmark, first 500 campaigns of each of the 1,084 settings, same draws.** Entries are correct % (difference from slack), mean launches. Group differences have a standard error of about 0.1.

| group | slack | slack + EB forecaster | slack + apex_b retirement | slack stakes + both | apex_b |
|---|---|---|---|---|---|
| no swap (216) | 25.91, 17.37 | 25.55 (−0.36), 17.37 | 22.26 (−3.66), 14.54 | 21.88 (−4.04), 14.51 | 22.39 (−3.52), 15.47 |
| with swap (216) | 22.10, 17.24 | 18.56 (−3.54), 15.89 | 17.76 (−4.34), 13.71 | 13.96 (−8.14), 12.26 | 12.78 (−9.33), 12.53 |
| all 432 | 24.01, 17.31 | 22.05 (−1.95), 16.63 | 20.01 (−4.00), 14.12 | 17.92 (−6.09), 13.39 | 17.58 (−6.42), 14.00 |
| no swap, 0.75m (72) | 13.40, 16.29 | 12.86 (−0.54), 16.19 | 11.41 (−1.99), 13.82 | 10.90 (−2.50), 13.73 | 10.99 (−2.41), 14.54 |
| historical (144) | 92.75, 15.06 | 92.43 (−0.32), 15.10 | 83.74 (−9.01), 13.48 | 82.62 (−10.12), 13.39 | 85.62 (−7.13), 14.65 |
| synthetic (320) | 50.93, 15.85 | 52.55 (+1.61), 16.06 | 46.14 (−4.80), 14.21 | 48.01 (−2.93), 14.58 | 48.18 (−2.75), 14.55 |
| worst mean launches | 19.70 (2,000 draws) | 20.02 | 18.33 | 19.28 | 18.63 (2,000 draws) |

With only the forecaster replaced, 3 settings exceed 19.75 launches and 1 exceeds 20, because slack's retirement is fitted to slack's own forecaster.

**`tuning-wide/1`, 141 complete laws, final stream.**

| variant | correct % | mean launches | worst | laws over 20 |
|---|---:|---:|---:|---:|
| slack | 30.04 | 15.34 | 32.14 | 14 |
| slack + EB forecaster | 30.42 | 15.38 | 31.20 | 14 |
| slack + apex_b retirement | 29.64 | 13.38 | 18.70 | 0 |
| apex_b | 31.25 | 14.43 | 18.75 | 0 |

Reading the two tables together:
- Replacing the forecaster costs swap cells, where slack knows k from round 1 and a size-free rule cannot. It is neutral or positive elsewhere.
- Replacing the retirement is cheap on laws slack was not fitted to (−0.39) and expensive on benchmark cells (−4.0 and −9.0).
- apex_b's own stake is worth about +0.5 on historical and nothing on the 432.

**Loose-cut sensitivity** (early cut −1.15, same benchmark draws). This variant is not budget-feasible: 35 benchmark settings exceed 19.6 launches, 9 exceed 20 (worst 20.30), and wide laws reach about 22 to 23 on the tune stream.

| group | apex_b loose − slack | apex_b loose − K10 |
|---|---:|---:|
| all 432 | −3.40 | +0.07 |
| no swap | −0.47 | −3.42 |
| with swap | −6.33 | +3.56 |
| historical | −3.56 | −0.07 (41 settings more than 1 below K10) |
| synthetic | +1.07 | |

So roughly half of the −6.4 is the price of holding the budget outside the benchmark with one global cut. The other half is intrinsic to a forecaster without k and an unfitted stop rule.

## 7. The known failing guard cell

`transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap`, 100,000 campaigns, stream `…/guard/…`.

| policy | correct % | launches | minus K10 (se) |
|---|---:|---:|---:|
| K10 | 73.51 | 20 | |
| slack | 72.63 | 19.30 | −0.88 (0.11) |
| slack + EB forecaster | 73.45 | 19.38 | −0.05 (0.11) |
| slack + apex_b retirement | 56.82 | 15.37 | −16.68 (0.14) |
| slack stakes + both | 57.95 | 15.53 | −15.56 (0.14) |
| apex_b | 62.10 | 17.75 | −11.40 (0.14) |

The slack result agrees with the known gap of about −0.82. apex_b does not repair this cell; it fails it by 11 points. The forecaster alone brings it to parity, though at a mean of 19.38 launches, which exceeded 19.75 on the 500-draw ablation draws.

## 8. Validity

- **Structure.** `apexb_state.StateB` subclasses the repository's exact campaign (`bench.slack_stop_state.State`). `step_pairs` asks for both sides' shifts and stakes before it reads the round, then multiplies exact rational wealth, then calls `advance`. Every stake, shift and stop in apex_b is computed inside `advance` and `forecast` from per-task counts, loss and gain totals and past integer distances.
- **Replay.** On the final configuration, 12 benchmark settings × 300 and 8 wide laws × 300 gave **0 mismatches in 6,000 campaigns** between the exact sequential replay and the vectorised path, in both verdict and launch count (`run_exact.py`, stream `…/exact/…`). Earlier checks on interim configurations gave 0 in 2,000, 1,200 and 1,000. The first check found 15 mismatches in 800, caused by a bug in the scalar class and not in the fast path; it was fixed before any measurement.
- **Missing arms.** The 19 missing-arm laws ran entirely through the exact states.
- **Harness.** My copy of the fast path with all three parts set to slack reproduces `bench.slack_stop.score` exactly on 52 settings × 1,000. Only 8 of 2,168,000 benchmark campaigns were flagged as numerically borderline; they were not replayed.

## 9. Failures, null results and limitations

**What did not work.**
1. *Variance model.* The first version assumed independent arms for flaky tasks. On the synthetic cells (strongly dependent arms) it overstated variance about fivefold and cost 25 to 33 launches. The calibration factor ψ fixed that.
2. *Stop-rule shapes.* None of these moved the frontier at matched worst-case cost on the wide family or on a 45-setting benchmark probe:
   - a later first look (rounds 3 to 6);
   - a hard horizon of 10 to 16 rounds or a rising late cut (strongly negative, because late crossers are valuable);
   - a model-based expected gain from the mean loss so far;
   - a gate that defers retirement while the mean loss is not separated from the margin (worse, because moderate laws are not separable early either);
   - a distance floor in the stake, a shorter stake horizon, and a sloped early cut.
3. *Structural reason.* The laws that bind the budget are moderate ones, with 45% to 75% success and crossings at rounds 9 to 14. Near-margin laws are cheap under any rule that retires on a campaign's own progress. A single-campaign rule cannot tell an unlucky campaign in an easy law from a typical one in a slow law. Slack's per-cell fit equalises cost across benchmark cells, and a size-free rule does not.
4. *Easy laws.* apex_b retires 10% to 25% of campaigns that would have crossed (for example 87% against 99% on 100:3 identical). That is the historical loss.
5. *Flaky prior.* It is tuned to my hyper-prior, where flaky shares reach 50%. With φ0 = 0.1 the benchmark probe's swap cells gain 3 to 4 points and synthetic cells lose about 2, and wide merit falls slightly. I kept the wide-tuned value.

**Limitations.**
- *Float prototype.* Scores are rounded to the kernel's integer unit and stakes are integers, so wealth is exact. The EM and the projection use floats, so an exact implementation needs fixed-point or rational arithmetic for cross-platform identity.
- *Forecaster scope.* It ignores changes on tasks with an unstable baseline and gives never-moved tasks a zero mean.
- *Budget.* It is empirical on the families measured, not a theorem. Only the steady-growth guard is by construction. At 2,000 draws the standard error per law is 0.2 to 0.3 launches. Wide (18.75) and benchmark (18.63) have margin; the surrogate worst case (19.33) does not.
- *My hyper-prior.* I wrote `tuning-wide/1` after reading which laws break slack, so it is not a neutral sample of the world.
- *Probe exposure.* The benchmark probe (stream `…/probe/…`) was looked at many times. It was used only to reject alternatives, and no constant was set from it.
- *Not run.* `apex-oof/1` (forbidden domain), the committed coin, the 1/40 sensitivity at 200 tasks, and any per-design cut. A per-design scan suggested −0.95 at 100:3 and −0.9 at 200:3, worth about one point there.

## 10. Recommendation

1. **Do not select apex_b.** It gives up the pooled lead over K10 and 97 historical guards.
2. **Carry the forecaster forward.** It needs no swap size, has 7 constants, is level with slack's without swaps and on historical settings, is better on synthetic settings, and repairs the one failing guard cell. Its cost is 3.5 points on swap cells, where slack's advantage is the hard-coded k. Slack's retirement must be refitted to it, since 3 settings went over 19.75.
3. **Use the projection rule as a safety net, not as the stop rule.** A candidate to measure next is slack's fitted retirement inside the benchmark family, plus retirement whenever both apex_b margins are negative at a looser cut. That combination was not measured. The ingredients measured are: cut −0.85 holds every family and costs 4 points on the 432; cut −1.15 costs about 0.5 without swaps but lets wide laws reach about 22 launches.
4. **The decision for the owner** is how much benchmark score an out-of-family budget is worth. Under the current selection rule the answer is none, and slack stays. Under the out-of-family goal ("size-free variant at least level with the previous policy on average") apex_b qualifies on my family, at +1.1 points with the budget held.

## 11. Reproduction

```
cd /home/user/agent-reliability-ci
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
P=/tmp/claude-0/s/647859284058/scratchpad/apex/proto-robust
export PYTHONPATH=src:.:$P ; PY=".venv/validator/bin/python -B"
$PY $P/t_harness.py 1000                         # copy of the fast path == bench.slack_stop.score
$PY $P/tw_family.py build                        # refuses to overwrite the frozen family
$PY $P/tune.py 500 'z_early=-0.8;z_early=-0.85;z_early=-0.9'      # wide, tune stream
$PY $P/det_surrogate.py 1000 'z_early=-0.85'     # deterministic surrogates
for d in 100:2 100:3 200:2 200:3; do $PY $P/run_bench.py final $d; done   # about 100 s each
$PY $P/bench_report.py final                     # tables of sections 4 and 6
$PY $P/run_hist.py a 20000 100:2,100:3 ; $PY $P/run_hist.py b 20000 200:2,200:3
$PY $P/run_wide.py final 2000 final missing=300  # section 5
$PY $P/run_wide.py final_fc 2000 final variant=eb,slack,slack
$PY $P/run_wide.py final_ret 2000 final variant=slack,slack,b
$PY $P/run_guard.py core/transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap 100000
$PY $P/run_exact.py 300                          # exact sequential replay
for d in 100:2 100:3 200:2 200:3; do $PY $P/run_bench.py loose $d abl=0 z_early=-1.15; done
```

Files are in `/tmp/claude-0/s/647859284058/scratchpad/apex/proto-robust/`:
- **Policy:** `apexb_model.py` (formulas and constants), `apexb_paths.py` (vectorised path with the three ablation switches), `apexb_state.py` (exact scalar state).
- **Families:** `tw_family.py`, `tuning_wide_1.json`, `det_surrogate.py`.
- **Runners:** `bx_common.py`, `run_bench.py`, `run_wide.py`, `run_hist.py`, `run_guard.py`, `run_exact.py`, `bench_report.py`, `tune.py`, `probe2.py`.
- **Results:** `bench_final_*.json`, `bench_final_report.txt`, `bench_loose_*.json`, `wide_final*.json` and `.log`, `hist_a.json`, `hist_b.json`, `guard_*.json`, `guard_final.log`, `exact_final.log`, `det_final.log`.
- **Rejected experiment:** `apexb_model_gate_experiment.py`.

Streams, all SHA-256 of `apex-tuning/2/robust/` plus: `harness`, `probe`, `exact-quick`, `exact`, `bench`, `hist20k`, `guard`, `det-surrogate`, `tuning-wide/1/law`, `tuning-wide/1/tune`, `tuning-wide/1/final`.

Process notes:
- The constants were frozen before the `bench` and `tuning-wide/1/final` streams were opened, and were not changed afterwards.
- After the freeze I added one clamp to the calibration factor ψ. It changes nothing on complete data and was needed for missing arms.
- I used at most two processes; no job exceeded about 4 CPU-minutes.
