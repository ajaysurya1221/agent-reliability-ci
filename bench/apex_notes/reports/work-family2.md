# slack_plus: refit of slack_stop's stopping on the benchmark family (tuning-stream report)

Everything below is tuning-stream output on domain `apex-tuning/2/family/...`; none of it is evidence. Nothing was written inside the repository, no state-changing git command was run, and `bench/slack_scored.json.gz` was not read. The run took about 3h20m, over the 3h aim.

## 1. Bottom line

slack_plus keeps slack_stop's stakes, opening stakes, forecaster, shifts and cut tables exactly. It changes only the stopping:

- an additive integer correction on 11 of slack's 39 retirement-effect blocks;
- ten new futility looks at the rounds where slack never looks.

On the check stream (all 1,084 settings × 4,000 campaigns; slack_plus, slack_stop and K10 on the same draws):

| target | result |
|---|---|
| (1) peak mean cost ≤ 19.6 at 20,000 draws | **Met on the 30 settings redrawn.** Worst 19.48 (slack 19.37 on the same draws); none over 19.6. On the 4,000-draw check stream the worst is 19.64, with 2 settings over 19.6 and 21 over 19.3 (slack: 0 and 5). The budget margin is thinner than slack's. |
| (2) historical settings | **Met on what was measured.** Failing cell at 200,000 fresh draws: slack_plus − K10 = **−0.30 ± 0.08** (slack − K10 = −0.90 ± 0.08; slack_plus − slack = +0.60 ± 0.03), at 19.42 launches against 19.31. All 6 flagged settings redrawn at 20,000: none more than 0.2 below slack (worst −0.03 ± 0.06). No historical setting is more than 1 point below K10. Four 200:3 settings carry small significant losses of 0.15 to 0.175 points against slack. |
| (3) gap on all 432 alternatives not below slack's | **Met.** +4.07 against slack's +3.45 (slack_plus − slack = +0.62, se 0.01). |
| (4) gain on the 216 no-swap alternatives | **+0.67 (se 0.01).** The gap to K10 moves from −3.07 to −2.40. The −1.5 goal is not reached. |

Recommendation: slack_plus is a legitimate, modest improvement inside the benchmark family and the first candidate here that repairs the guard cell without harming the historical family. It is worth carrying into selection as a per-design candidate next to slack_stop. It does not close the no-swap gap, it adds co-adaptation, and it was not run outside the family (section 8).

## 2. Diagnosis of the failing cell (idea a)

`transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap`, 4,000 fit-stream draws, true loss 0 (PASS correct):

- slack PASS 73.05%, K10 73.60%, uncensored slack wealth (no retirement, 41 launches) 81.50%. Slack cost 19.46 on this sample.
- K10 right and slack not: 6.95%. Slack right and K10 not: 6.40%.
- Of the 278 K10-only wins, slack retired 196 at looks 2–7 and 35 at look 16; 31 ran to 41 launches. 170 of the 278 would have passed uncensored.
- Slack's retirement is not equalized across looks in this cell:

| retired at look | share | would PASS uncensored | extra launches needed | points per launch |
|---|---:|---:|---:|---:|
| 2–3 | 3.3% | 59–61% | 26 | 2.3 |
| 4–7 | 13.8% | 35–41% | 23–28 | 1.4 |
| 9–12 | 5.7% | 16–25% | 15–20 | 1.0–1.3 |
| 16 | 2.4% | 10% | 8 | 1.3 |

- So the cheapest repair is to retire a little more at looks 9–16 and less at looks 2–5. The panel is identifiable through slack's pass-rate bin (feature value 80, bin 5), which three of the refitted blocks use.
- Futility between looks is worth little in this cell, about 0.1 launches at 0.05 points.
- The refit delivers +0.60 points at +0.11 launches. Part of the gain is therefore bought with launches, not reallocation alone.

## 3. Design, in enough detail to re-implement

Per design (n, m), start from `bench.slack_stop.policy(n, m)` = (config, cuts, effects).

**A. Effect corrections at slack's eight looks (2, 3, 4, 5, 7, 9, 12, 16).**
- `effects'[100k + j] = clip(effects[100k + j] + 16·Δ[b][j], −600, 600)` for the b-th block k in FIELDS = (2, 5, 6, 13, 22, 16, 21, 14, 25, 10, 4) and j = 0..99. These are the same 11 blocks `slack_stop_calibrate.py` refits.
- Δ are integers in distance units; fitted range −13..13; no entry hit the ±14 bound or the ±600 clip.
- The retirement rule itself is unchanged: retire iff `cut[look][group] − distance + (Σ effects' over the 39 terms)//16 < 0`, the correction applying only when `|cut − distance| ≤ 68`.
- The policy is built with `bench.slack_stop_state.build(n, m, config, cuts, effects')`, so it is a valid slack `Policy`.

**B. Futility looks at t ∈ {6, 8, 10, 11, 13, 14, 15, 17, 18, 19} completed rounds.**
- d_PASS, d_BLOCK = `bellman.distance` of each side's wealth after t completed rounds (clipped ceil(32·log2(40/wealth)), range 0..320).
- class c = 2·[obs.mode > 0] + [d_BLOCK < d_PASS], with `obs.mode` from slack's `observed()` on the completed prefix.
- Retire (inconclusive, both wealths frozen) iff `min(d_PASS, d_BLOCK) > F[t][c]`; 321 means disabled.
- Thresholds, rows t = 6, 8, 10, 11, 13, 14, 15, 17, 18, 19, columns c = 0..3:

| design | F table |
|---|---|
| 100:2 | [321,222,254,250] [263,224,246,236] [245,221,233,227] [237,219,227,224] [226,217,221,219] [222,217,218,218] [218,215,216,217] [214,214,215,215] [212,214,214,215] [213,214,214,215] |
| 100:3 | [248,235,321,321] [241,244,321,321] [230,232,293,321] [223,226,287,321] [217,222,280,321] [217,221,277,292] [214,218,277,283] [214,215,275,277] [212,214,274,275] [212,213,274,275] |
| 200:2 | [321×4] [321×4] [260,260,321,321] [245,250,321,321] [230,237,321,321] [219,226,321,321] [215,221,321,321] [212,216,321,321] [212,214,321,321] [213,214,321,321] |
| 200:3 | [255,241,321,242] [238,228,241,230] [225,217,225,224] [223,213,222,222] [215,215,217,219] [213,213,216,218] [212,215,215,217] [214,214,215,216] [213,213,214,215] [213,213,214,215] |

The exact integers (effects', table, Δ, hyperparameters) are in `pol_final_<n>_<m>.npz` in the scratch directory.

**C. Fit (`sp_fit.py`), per design, on streams `fit` (every setting × 4,000) plus `fit-hist` (historical settings × 16,000 more; the guard cell × 64,000 more).**

Smooth survival model as in `slack_stop_calibrate.refit`, over 18 stages t = 2..19:
- h = σ((margin + 0.5)/τ), τ = 2.0 at slack looks and τ_F annealed 40 → 16 → 6 at futility looks;
- L-BFGS-B, 35 + 35 + 120 iterations; |Δ| ≤ 14; F ∈ [15, 310], start 215;
- only campaigns with |cut − distance| ≤ 68 and |slack margin| ≤ 52 receive Δ.

Objective (minimized), with c indexing settings:

`−Σ_c w_c·rate_c + ½·3.0·Σ_c max(0, cost_c − target_c)² + ½·3000·Σ_c max(0, ref_c − rate_c)² + ½·3e−5·|Δ|² + ½·2e−5·|F − 215|²`

| term | value |
|---|---|
| w | 1.5 no-swap alternatives, 0.4 swap alternatives, 0.6 historical, 0.1 synthetic, 0 boundary |
| target_c | smooth-model cost of slack + max(0, 18.9 − slack cost on the same draws). No setting is asked to get cheaper; cheap settings may rise to 18.9; expensive ones are held at slack's cost. |
| ref_c | smooth-model rate of slack + offset: +0.05 points historical, +0.2 historical `identical`, +0.6 guard cell, 0 no-swap, −0.2 swap, −1.0 synthetic |

Setting labels and the guard-cell identity enter the fitting weights only; the runtime sees completed prefixes only.

**D. Post-fit table edit, chosen per design on the fitting stream with the deterministic rule (`sp_select.py`).**

The smooth fit alone left the futility looks harming historical settings (section 7). I therefore evaluated fixed edits of the fitted table and chose, per design, among those with worst fit-stream cost ≤ 19.5, the one with fewest historical settings more than 0.2 below slack, then the smallest shortfall, then the largest no-swap gain.

| design | chosen edit | fit stream: historical < −0.2, min, worst cost |
|---|---|---|
| 100:2 | entries ≥ 270 disabled | 0, −0.14, 19.49 |
| 100:3 | classes 2–3 raised by 60, then ≥ 300 disabled | 0, −0.10, 19.54 |
| 200:2 | classes 2–3 disabled, entries ≥ 270 disabled | 0, −0.08, 19.40 |
| 200:3 | entries ≥ 270 disabled | 0, −0.15, 19.37 |

At 100:3 I overrode the script by hand. Its 19.5 limit picked "+45" (cost 19.29, 4 historical settings below −0.2); I took "+60" (no setting below −0.2, cost 19.54 on the fit stream, still under 19.6).

**Fitted parameters added:** 1,100 integers Δ plus 40 thresholds per design = 1,140 per design, 4,560 in total. Non-zero Δ: 379 / 390 / 332 / 267. Active thresholds: 39 / 33 / 16 / 39. On top of that: one table edit per design and about 20 hyperparameters set by judgment, not searched.

**How the constants were chosen:**
- FIELDS, the radius 68, the window 52 and the ±14 bound are copied from `slack_stop_calibrate.py`.
- Weights, fee 3, risk 3000 and floor 18.9 were set by judgment; one revision after the first out-of-sample look at 100:2 (section 7).
- F start 215 is arbitrary. Most late-round entries (t ≥ 15) stayed within 3 of it, so they are effectively that constant, not optimized values.

## 4. Validity

- Stakes, shifts and wealth are slack's, untouched. A stop at round t reads only slack's completed-prefix features (at slack looks) or the two wealths and `obs.mode` after t completed rounds (at futility looks). Retirement freezes both wealths, so the Ville bounds are unchanged.
- **Exact sequential replay:** `PlusState` subclasses the repository's exact scalar `State` and adds only the futility test after `advance()`. On 12 settings × 300 campaigns (domain `.../replay`) the fast path and the round-by-round exact replay agree on verdict and launches in **3,600 of 3,600** campaigns. The sample exercised 1,507 look retirements, 446 futility stops, 1,595 crossings and 52 full-length runs.
- The fast path reproduces the offline rule on stored check draws in 96,000 of 96,000 campaigns. That check was run with an intermediate table (`v5`); the code path is the same.
- My offline evaluation of slack reproduces `bench.slack_stop.score` on all 1,196,000 fit campaigns at 100:2 with 0 mismatches.
- Harness check: slack − K10 on my check stream is +3.45 pooled, −3.07 no-swap and −5.07 at 0.75m, against the scored +3.48, −2.99 and −5.02.

## 5. Measurement 1: all 1,084 settings × 4,000 campaigns, check stream

| group | settings | plus | slack | K10 | plus − slack (se) | plus − K10 | slack − K10 | launches plus / slack |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| stress, no swap | 216 | 26.72 | 26.05 | 29.12 | +0.67 (0.01) | −2.40 | −3.07 | 17.84 / 17.40 |
| stress, with swap | 216 | 22.72 | 22.16 | 12.17 | +0.57 (0.01) | +10.55 | +9.98 | 17.79 / 17.25 |
| all stress alternatives | 432 | 24.72 | 24.10 | 20.65 | +0.62 (0.01) | +4.07 | +3.45 | 17.81 / 17.33 |
| no swap, 0.5m | 72 | 51.58 | 50.52 | 55.04 | +1.06 (0.03) | −3.46 | −4.52 | 18.64 / 18.23 |
| no swap, 0.75m | 72 | 14.19 | 13.73 | 18.80 | +0.45 (0.02) | −4.62 | −5.07 | 16.75 / 16.33 |
| no swap, 1.25m | 72 | 14.40 | 13.90 | 13.54 | +0.50 (0.02) | +0.86 | +0.36 | 18.12 / 17.65 |
| with swap, 0.5m / 0.75m / 1.25m | 72 each | 46.12 / 10.98 / 11.07 | 45.21 / 10.59 / 10.67 | 27.53 / 4.79 / 4.20 | +0.91 / +0.39 / +0.40 | | | |
| no swap, 100:2 | 63 | 15.96 | 15.49 | 17.76 | +0.47 (0.02) | −1.80 | −2.27 | 17.39 / 16.92 |
| no swap, 100:3 | 63 | 26.96 | 26.24 | 28.44 | +0.71 (0.03) | −1.48 | −2.19 | 17.70 / 17.33 |
| no swap, 200:2 | 45 | 25.78 | 24.94 | 30.06 | +0.84 (0.03) | −4.28 | −5.13 | 18.08 / 17.36 |
| no swap, 200:3 | 45 | 42.40 | 41.68 | 45.07 | +0.72 (0.03) | −2.67 | −3.38 | 18.40 / 18.24 |
| with swap, 100:2 / 100:3 / 200:2 / 200:3 | | | | | +0.33 / +0.72 / +0.65 / +0.61 | | | |
| historical, 100:2 | 40 | 79.62 | 79.36 | 73.23 | +0.26 (0.04) | +6.40 | +6.14 | 17.69 / 17.64 |
| historical, 100:3 | 40 | 97.17 | 96.96 | 93.28 | +0.21 (0.02) | +3.89 | +3.69 | 15.59 / 15.55 |
| historical, 200:2 | 32 | 97.59 | 97.40 | 94.00 | +0.19 (0.02) | +3.59 | +3.39 | 15.33 / 15.30 |
| historical, 200:3 | 32 | 99.80 | 99.82 | 99.67 | −0.02 (0.01) | +0.13 | +0.15 | 11.04 / 11.05 |
| historical, all | 144 | 92.97 | 92.81 | 89.29 | +0.17 (0.01) | +3.68 | +3.52 | 15.11 / 15.07 |
| synthetic, all | 320 | 52.62 | 50.79 | 10.54 | +1.83 (0.01) | +42.08 | +40.24 | 16.60 / 15.81 |

- The no-swap gain is the same in the three layouts (+0.68 taskwise, +0.68 mixture50, +0.65 whole_round).
- By task count, no-swap against K10: −1.64 at 100 tasks (slack −2.23), −3.47 at 200 tasks (slack −4.25).
- 6 of 216 no-swap settings and 5 of 216 swap settings are below slack on this stream; no alternative setting is more than 1 point below slack.

Cost:

| design | settings | plus over 19.75 / 19.6 / 19.3 | slack over 19.75 / 19.6 / 19.3 | worst plus | worst slack |
|---|---:|---|---|---:|---:|
| 100:2 | 299 | 0 / 0 / 3 | 0 / 0 / 3 | 19.47 | 19.44 |
| 100:3 | 299 | 0 / 1 / 7 | 0 / 0 / 1 | 19.64 | 19.36 |
| 200:2 | 243 | 0 / 1 / 10 | 0 / 0 / 1 | 19.61 | 19.38 |
| 200:3 | 243 | 0 / 0 / 1 | 0 / 0 / 0 | 19.43 | 19.28 |

The 30 most expensive settings, redrawn at 20,000 on domain `.../redraw-top` (se at most 0.08 launches): worst slack_plus 19.48 (the guard cell; slack 19.37), then 19.46, 19.42, 19.42, 19.34. None over 19.6. The two settings above 19.6 at 4,000 draws came back at 18.99 and 19.27. Slack_plus raises many cheap stress settings by about one launch (for example 200:2 `swap_half_m` 18.1 → 19.2).

Boundary error rates on exact-margin settings, false PASS / false BLOCK in %, mean / worst:

| group | design | plus false PASS | slack | plus false BLOCK | slack | bounds |
|---|---|---|---|---|---|---|
| stress taskwise | 100:2 | 1.11 / 1.57 | 1.07 / 1.52 | 1.08 / 1.75 | 1.02 / 1.65 | 2.50 / 2.50 |
| stress taskwise | 100:3 | 1.26 / 1.80 | 1.19 / 1.68 | 1.05 / 1.62 | 1.01 / 1.60 | 2.50 / 2.50 |
| stress taskwise | 200:2 | 0.70 / 0.97 | 0.68 / 0.95 | 1.04 / 1.68 | 1.00 / 1.55 | 1.39 / 2.00 |
| stress taskwise | 200:3 | 0.73 / 1.10 | 0.71 / 1.10 | 0.92 / 1.45 | 0.89 / 1.38 | 1.39 / 2.00 |
| synthetic | 100:2 | 1.23 / 1.57 | 1.14 / 1.47 | 1.17 / 1.47 | 1.10 / 1.40 | 2.50 / 2.50 |
| synthetic | 100:3 | 1.35 / 1.65 | 1.24 / 1.57 | 1.34 / 1.85 | 1.27 / 1.75 | 2.50 / 2.50 |
| synthetic | 200:2 | 0.74 / 1.00 | 0.71 / 0.97 | 1.07 / 1.55 | 1.03 / 1.52 | 1.39 / 2.00 |
| synthetic | 200:3 | 0.78 / 1.18 | 0.77 / 1.15 | 0.99 / 1.35 | 0.93 / 1.30 | 1.39 / 2.00 |
| shared rounds (sensitivity) | 100:3 | 1.16 / 2.25 | 1.12 / 2.10 | 0.97 / 2.50 | 0.94 / 2.40 | 2.50 / 2.50 |
| shared rounds (sensitivity) | 200:2 | 0.87 / 1.52 | 0.83 / 1.45 | 1.25 / 2.23 | 1.17 / 2.12 | 1.39 / 2.00 |

- All valid-layout rates are inside the bounds. They are slightly higher than slack's because slack_plus continues more.
- On shared-round layouts, which violate conditional independence, both policies exceed the 200-task bounds in the worst setting (plus 1.52 / 2.23, slack 1.45 / 2.12).

## 6. Measurement 2: historical settings

Check stream, 144 settings × 4,000:
- slack_plus − slack: mean +0.17, minimum −0.37, maximum +2.40; 67 settings better, 32 worse, 45 equal.
- No setting is more than 1 point below K10 for either policy. Settings below K10 at all: 11 (slack 14); the worst is −0.52.

Six settings were within 0.6 of the −1 guard or more than 0.2 below slack. Redrawn at 20,000 on domain `.../redraw-hist`:

| setting | plus − slack | plus − K10 | slack − K10 | launches plus / slack |
|---|---:|---:|---:|---|
| primary/oa-tool/200/3/identical | +0.29 ± 0.04 | −0.36 ± 0.05 | −0.65 ± 0.06 | 10.65 / 10.62 |
| transfer/oa-tool-from201/200/3/identical | +0.06 ± 0.04 | −0.28 ± 0.04 | −0.34 ± 0.04 | 11.09 / 11.08 |
| primary/oa-tool/200/3/uniform_2m | −0.03 ± 0.06 | +1.14 ± 0.11 | +1.17 ± 0.11 | 13.16 / 13.17 |
| transfer/an-tool-from401/100/2/uniform_2m | +0.06 ± 0.15 | +7.03 ± 0.28 | +6.97 ± 0.28 | 18.99 / 18.97 |
| challenge/oa-tool/100/3/swap90 | +0.32 ± 0.09 | +9.63 ± 0.25 | +9.31 ± 0.26 | 19.01 / 18.94 |
| transfer/oa-tool-from401/100/2/swap_zero | +0.00 ± 0.13 | +18.65 ± 0.33 | +18.65 ± 0.33 | 19.18 / 19.15 |

- None is more than 0.2 below slack. The four "below −0.2" readings at 4,000 draws were noise.
- Four 200:3 settings were not redrawn because they sat just inside the trigger, and they carry small but significant losses against slack on the check stream: `primary/oa-tool/conc_det_2m` −0.175 (se 0.07), `challenge/oa-tool/swap50` −0.175 (0.08), `swap75` −0.15 (0.06), `swap90` −0.175 (0.07). They are 1.1 to 15 points above K10, so no guard is at risk.
- The fit stream (20,000 draws per historical setting, in sample) shows minima of −0.14, −0.10, −0.08 and −0.15 per design.

**Failing cell at 200,000 draws** (domain `.../guard`): slack_plus 73.33%, slack 72.73%, K10 73.63%.
- slack_plus − K10 = **−0.30 ± 0.08**; slack − K10 = −0.90 ± 0.08 (scored pack: −0.909); slack_plus − slack = +0.60 ± 0.03.
- Launches 19.42 against 19.31.
- The scored clearing estimate for this setting is about −0.65, so the measured margin is 0.35 points.

Other historical criteria:
- Criterion 3 of the selection rule (development lower bound above −0.45): `primary/oa-tool/200/3/identical` at −0.36 ± 0.05 has a one-sided 95% bound of about −0.45. It is borderline and will need the second-stage draws. Slack fails there outright.
- Criterion 4 (the 12 historical endpoints) was not computed.

## 7. What was tried, failures included

1. **Late futility is nearly worthless.** At 100:2 slack leaves only 2.4% of campaigns inconclusive at 41 launches and 3% alive after look 16. Stops at rounds 17–19 save about 0.02–0.03 launches. The savings sit at rounds 6–15.
2. **Launches are cheap in power terms.** Uncensored slack wealth (38 launches) reaches 18.61% on the 100:2 no-swap alternatives against 15.38% at 16.9 launches and K10's 17.56%. That is about 0.15 points per launch on average, far below the "1.5 to 3 points" assumed in the first prototype report. A large no-swap gain from stopping alone is not available.
3. **v1 and v2 (4,000 draws per setting, target cost = slack − 0.05).** At 100:2 they gave +0.33 no-swap out of sample. The guard cell overfit: +0.5 in sample, −0.25 on check, because the fit lowered its cost and bought the power back from 4,000 draws of noise. Fix: 16,000 more fit draws per historical setting (64,000 for the guard cell) and no cost reduction.
4. **v3 and v4 (joint smooth fit, table unedited).** Budget held, but the futility looks hurt historical swap-like settings that dip to distance above 300 and then recover. Fit-stream historical settings more than 0.2 below slack: 1 / 5 / 10 / 3 by design, worst −1.36 at 200:2 (`conc_det_2m`, `mixed1`, `mixed2`).
   - The smooth shortage penalty did not prevent this.
   - Letting thresholds disable themselves (v6: F up to 325) did not prevent it either: 5 settings at 100:3, 6 at 200:2.
   - I did not find the cause; a mismatch between the soft and the deterministic futility stop is the likely one.
5. **Removing the futility looks from the jointly fitted policy breaks the budget** (worst 20.7 / 20.8 / 20.6 / 21.2). The corrections and the looks are complementary.
6. **Effects-only fit, 100:2, fit stream (v3 settings).** No-swap +0.45, swap +0.26, historical +0.31, against +0.67 / +0.47 / +0.36 with futility looks. The futility looks are worth about +0.2 at equal budget there. This ablation was not repeated for the other designs or on the check stream.
7. **Not done:** the surrogate continuation value G_PASS + G_BLOCK − price as an input (idea b; the between-look minimum distance stands in for it); refitting all 39 blocks; any change to slack's cut tables.

## 8. Limitations and risks

- **Check stream partly used at 100:2.** I looked at 100:2 check results for v1–v3 and changed the fit in response (more historical data, floor, self-referenced baseline). The other three designs' check streams were evaluated once, for the final policy. The redraw and guard domains were used once.
- **Budget margin.** 21 settings above 19.3 on the check stream against slack's 5; peak 19.48 against 19.37 at 20,000 draws. Only the 30 most expensive check-stream settings were redrawn; the others were at or below about 19.4 on 4,000 draws (se 0.2). A simultaneous bound under 19.75 for all 1,084 settings is not established.
- **More co-adaptation.** 4,560 further integers fitted on the benchmark family; the guard cell got its own fitting target, reached through the pass-rate bins that name that panel; the table edits were chosen on the fitting stream. The hard-coded swap size in slack's forecaster is untouched.
- **Outside the family: not measured.** Slack_plus continues more (+0.45 launches on stress settings, +0.8 on synthetic). I expect slack's launch-budget overruns on ordinary out-of-family laws to get somewhat worse, and the futility looks only partly offset that.
- **Goals not met.** No-swap all 216: −2.40 (goal −1.5). 100 tasks: −1.64 (goal −0.5). 200 tasks: −3.47 from −4.25 (goal halved). The 0.75m weakness barely moves (−4.62 from −5.07).
- **Float effects not resolved here.** Borderline comparisons are settled by exact replay in `score_plus`, as in slack. No integer lock file, digest or `Policy` extension for the futility table was built.

**Expected survival on fresh draws.**
- Fit to check shrinkage on the no-swap gain is small: +0.56 → +0.47, +0.81 → +0.71, +0.90 → +0.84, +0.86 → +0.72 by design. The check stream is fresh for three designs, so I expect about **+0.6 (range +0.5 to +0.7) no-swap** and about **+0.5 to +0.6 on the 432** to survive.
- The guard-cell estimate comes from 200,000 fresh draws. If the true gap is near −0.30, a 300,000-draw scored estimate (se 0.065) clears −0.65 with high probability; I would still treat −0.45 as a plausible true value.
- The historical mean gain (+0.17) should survive at about +0.1 to +0.2, with the four small 200:3 regressions real.

## 9. Reproduction

Scratch directory: `/tmp/claude-0/s/647859284058/scratchpad/apex/proto-family/` (5.5 GB with data).

Files:
- `sp_paths.py`: fast-path copy with trace and futility looks, `PlusState`, `replay`, `score_plus`
- `sp_common.py`: settings and seeds
- `sp_gen.py`, `sp_gen2.py`: stored uncensored paths
- `sp_off.py`: offline rule evaluation
- `sp_fit.py`, `sp_select.py`: fit and table choice
- `sp_check.py`, `sp_report.py`, `sp_final.py`: measurement
- `diag1.py`, `diag_guard.py`, `diag2.py`: diagnostics
- `pol_final_*.npz`: the policy
- `off_check_final.json`, `report_final.txt`, `redraw_*.log`, `replay_final.log`: results

Every seed is SHA-256 of `apex-tuning/2/family/<stream>/<setting key>`, with streams `fit`, `fit-hist`, `check`, `replay`, `redraw-top`, `redraw-hist`, `guard` (and `test` for a smoke run).

```
cd /home/user/agent-reliability-ci
P=/tmp/claude-0/s/647859284058/scratchpad/apex/proto-family
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.:$P ; PY=".venv/validator/bin/python -B"
for d in 100:2 100:3 200:2 200:3; do
  $PY $P/sp_gen.py fit $d 4000; $PY $P/sp_gen.py check $d 4000; $PY $P/sp_gen2.py fit-hist $d 16000 64000
  $PY $P/sp_fit.py $d v4          # defaults are the final hyperparameters, except the F upper bound: v4 used +95, the file now has +110 (v6)
done
$PY $P/sp_select.py final v4      # then 100:3 overridden by hand to "swap+60" (inline snippet; see section 3D)
$PY $P/sp_check.py check final ; $PY $P/sp_report.py check final
$PY $P/sp_final.py final replay 300
$PY $P/sp_final.py final redraw 20000 redraw-top $P/keys_top30_final.json
$PY $P/sp_final.py final redraw 20000 redraw-hist $P/keys_hist_final.json
$PY $P/sp_final.py final redraw 200000 guard $P/keys_guard.json
```

Two reproduction caveats:
- To re-run v4 exactly, set the F bound in `sp_fit.py` back to `(-200.0, 95.0)`.
- `sp_select.py` as left on disk has more variants than when the tables were first scanned; its automatic choice equals the final policy for three designs and differs at 100:3 as described.

Process note: I kept to two processes except for one accidental overlap of under a minute, and I stopped one of my own background fits (`sp_fit.py 200:3 v6`) once it was no longer needed.