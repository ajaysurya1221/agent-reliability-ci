# Independent check of the `slack_stop` mathematics, and where its error allowance goes

## Verdict

- **The mathematics holds.** No mismatch in any exact check, no predictability violation, no false-decision rate above its bound under any law or adversary I ran.
- **At the benchmark's own margin cells the policy turns only 39–64% of each allowance into verdicts.** The rest is retirement (9–39%), overshoot (9–16%), the per-round supermartingale slack (5–14%) and round-20 leftovers (0.5–6%).
- **A committed coin or any final fair bet can add at most 0.04–1.39 points** (mean 0.70) on the 16 matching no-swap cells below the margin. K10 leads there by 5.2 points on average, so stranded wealth is not the source of the no-swap deficit.
- **Unfavourable, outside the benchmark:** on some exact-margin laws with persistent or concentrated loss the mean cost is 20.3–25.6 launches.

## Files (only these three were created; nothing else was edited)

- `/home/user/agent-reliability-ci/bench/apex_review_math.py` — module and CLI (`--out`, `--quick`, `--only`, `--join`).
- `/home/user/agent-reliability-ci/bench/apex_review_math.json` — receipt (integers, rounded decimals, labels; sha256 `dcce07c6…`).
- `/home/user/agent-reliability-ci/tests/unit/apex_review/test_math.py` — 20 tests.

## Reproduce

```
cd /home/user/agent-reliability-ci && export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
.venv/validator/bin/python -B -m bench.apex_review_math --out NEW.json          # about 30 CPU-min
# or one section at a time (265 s, 204 s, 82 s, 433 s, 807 s as run), then join:
for p in allowance exact predictability laws adversaries; do .venv/validator/bin/python -B -m bench.apex_review_math --only $p --out $p.json; done
.venv/validator/bin/python -B -m bench.apex_review_math --out NEW.json --join exact.json predictability.json laws.json adversaries.json allowance.json
.venv/validator/bin/python -B -m bench.apex_review_math --quick --out QUICK.json  # 14 s
.venv/validator/bin/python -B -m pytest tests/unit/apex_review/test_math.py -q    # 20 passed
PYTHONPATH=src:. .venv/bin/python -B -m pytest tests/unit/apex_review/test_math.py -q   # no NumPy: 12 passed, 8 skipped
```

`ruff format`, `ruff check` and `basedpyright` (strict) are clean on both `.py` files, with no `pyright: ignore`. Every seed is SHA-256 of a name under `apex-review/1/math/…`.

How the stored receipt was made: five section runs, then `--join`. After the simulations I added two summary keys (signed residuals). `--join` recomputes summaries from the stored rows. I checked on the quick plan that joining parts written before that change equals a fresh run, and three full-size rows (one law, one adversary, one allowance cell) re-ran bit-identical under the final code.

## 1. Exact check: 0 mismatches

12,000 campaigns through `bench.slack_stop.state` (4 designs × complete / partly hidden / persistent inputs × 1,000). Each round was recomputed in `Fraction` arithmetic from the formula in `NIGHT_PROTOCOL.md`, using only the bets read from `forecast` before the round.

| Check | Count |
|---|---:|
| Rounds | 59,727 |
| Wealth identities (both directions) | 119,454 |
| Zero-sum shift vectors; one integer stake in 1..63 | 119,454 each |
| Per-task floors at the worst binary outcome | 17,342,200 (least factor exactly 1/64; 28,382 task-rounds pinned there) |
| Hidden pairs completed adversely (81,040 hidden arms) | 160,214 |
| Adverse product ≤ product on the latent labels | 30,000 round-sides |
| Null-side expected round product ≤ 1 (exact rational) | 81,720 (43,986 at the exact margin with mean exactly 1; 2,044 products exactly 1; largest below one 0.999998852) |
| Verdict against an independent replay of the terminal rule | 59,727 |
| Stops at a first crossing or ERROR / at a retirement look or round 20 | 4,882 / 7,118 |
| Refusal of a round after the stop, and zero stakes | 24,000 |

Outcomes: 2,654 PASS, 2,087 BLOCK, 107 ERROR, 34 held crossings, 7,060 retired, 58 at round 20.

## 2. Predictability: 0 mismatches

- **Exact state.** 480 campaigns, 2,430 prefixes, 9 different next rounds each (all losses, all gains, all pass, all fail, random, hidden arms, all hidden, baseline arm changed, candidate arm changed). That is 21,870 copies and 43,740 wealth identities: each copy's wealth equals the previous wealth times the multiplier computed from the bets read before the round. Both stakes and both shift vectors were identical in every copy. A fresh state fed the same rounds declared the same bets at all 2,430 prefixes and stopped identically in all 480 campaigns.
- **Released fast path** (it sees all 20 rounds at once). 69,000 rows: 600 base campaigns, each with 19 cut points × 6 replaced futures. 68,400 shared-prefix comparisons on the released scorer and 68,400 on my walker; 47,322 of them where the base had already stopped within the prefix. Stops within t rounds never depended on rounds after t.
- **The detectors work.** Tests show that a state that changes its stake after reading the round, and a scorer that reads the last round, are both caught.

## 3. Validity at a mean loss of exactly m (independent tasks, not the benchmark's laws)

**Engine.** A walker that copies `slack_stop_paths.accumulate` and keeps the wealth at the stop. Across the laws, adversaries and allowance sections it matched the released scorer on 960,000 campaigns (verdict and launches identical) and 7,680 exact replays (verdict, launches, look, both distances within 1e-9 distance units, compensator). Ten ambiguous rows were replayed exactly.

**Limits.** One-sided Clopper–Pearson at 0.025 per rate, and jointly at 0.05/192.

**Fixed laws**, 100,000 campaigns each, false PASS / false BLOCK in percent. Bounds are 2.50 / 2.50 at 100 tasks and 1.39 / 2.00 at 200 tasks.

| Law | 100:2 | 100:3 | 200:2 | 200:3 | mean launches |
|---|---|---|---|---|---|
| swap_noise (2k sure losers, k sure gainers, light noise) | 0.47 / 0.39 | 0.26 / 0.19 | 0.26 / 0.36 | 0.18 / 0.30 | 25.5, 21.3, 20.3, 16.6 |
| losers_noise (k sure losers, 6% noise) | 1.04 / 1.00 | 1.09 / 1.07 | 0.71 / 1.00 | 0.74 / 0.60 | 13.1, 19.0, 25.6, 17.6 |
| swap_heavy (swap, 30% noise) | 1.07 / 1.07 | 0.89 / 0.88 | 0.55 / 0.92 | 0.61 / 0.95 | 10.6, 9.9, 10.0, 12.5 |
| few_certain (k always-passing tasks always lose) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 15, 11, 9, 7 |
| few_half (2k tasks lose half the time) | 0.32 / 0.33 | 0.15 / 0.19 | 0.07 / 0.39 | 0.02 / 0.01 | 25.0, 14.8, 16.6, 10.8 |
| few_quarter | 0.80 / 0.33 | 0.64 / 0.22 | 0.22 / 0.17 | 0.23 / 0.05 | 15.4, 12.1, 10.8, 13.2 |
| few_tenth | 1.31 / 0.33 | 1.35 / 0.47 | 0.70 / 0.36 | 0.66 / 0.43 | 15.1, 13.7, 13.0, 13.9 |
| thin (every task loses with chance m) | 1.45 / 0.76 | 1.41 / 0.54 | 0.83 / 0.76 | 0.91 / 0.51 | 15.4, 12.3, 13.4, 14.4 |
| mid (8% discordance) | 1.47 / 1.57 | 1.41 / 1.28 | 0.80 / 1.30 | 0.83 / 0.92 | 14.4, 13.4, 14.9, 12.0 |
| wide (30%) | 1.52 / 1.51 | 1.23 / 1.32 | 0.83 / 1.20 | 0.83 / 1.28 | 11.0, 10.7, 11.1, 14.0 |
| high (60%) | 1.15 / 1.17 | 1.05 / 0.99 | 0.62 / 1.00 | 0.75 / 1.11 | 7.6, 7.8, 8.2, 11.2 |
| wild (90%) | 0.87 / 0.78 | 0.74 / 0.73 | 0.47 / 0.79 | 0.69 / 0.97 | 6.3, 6.4, 6.7, 9.5 |

**Adaptive adversaries.** Each round's law is chosen from the two wealths, always at mean loss exactly m.

- `switch`: 30% discordance, then exactly-margin deterministic losses once a wealth reaches 5.
- `stalk`: variance steps down as the leading wealth nears 40.
- `pounce`: loss-only, then 30% discordance once a wealth reaches 5.
- `bait`: persistent swap, then swaps moved to fresh tasks every round once a wealth is high.
- `ladder`: four variance steps from 60% down to loss-only.
- `burst`: 90% discordance while both wealths are below 0.52.

False PASS / false BLOCK in percent; 5,000 campaigns per cell through the exact state and 100,000 through the walker.

| Adversary | engine | 100:2 | 100:3 | 200:2 | 200:3 |
|---|---|---|---|---|---|
| switch | exact / walker | 0.16 / 0.16 · 0.17 / 0.21 | 0.22 / 0.24 · 0.19 / 0.19 | 0.04 / 0.02 · 0.06 / 0.08 | 0.04 / 0.08 · 0.06 / 0.06 |
| stalk | exact / walker | 1.60 / 1.72 · 1.54 / 1.26 | 0.98 / 1.14 · 0.86 / 1.06 | 0.12 / 0.40 · 0.12 / 0.38 | 0.32 / 0.68 · 0.39 / 0.46 |
| pounce | exact / walker | 0.26 / 0.46 · 0.32 / 0.54 | 0.78 / 0.56 · 0.68 / 0.50 | 0.12 / 0.36 · 0.22 / 0.38 | 0.32 / 0.34 · 0.31 / 0.38 |
| bait | exact / walker | 0 / 0 · 0 / 0 | 0 / 0 · 0 / 0 | 0 / 0 · 0.01 / 0 | 0 / 0 · 0 / 0 |
| ladder | exact / walker | 1.28 / 1.40 · 1.32 / 1.24 | 1.06 / 1.22 · 0.85 / 1.21 | 0.60 / 0.54 · 0.46 / 0.58 | 0.52 / 0.66 · 0.60 / 0.58 |
| burst | exact / walker | 1.56 / 1.38 · 1.45 / 1.38 | 1.10 / 1.52 · 1.33 / 1.41 | 0.36 / 1.02 · 0.48 / 1.03 | 0.76 / 1.08 · 0.65 / 0.95 |

What the two tables show together:

- **All 192 rates are below their bounds, and so are all 192 per-rate and all 192 joint upper limits**, including the 5,000-campaign exact-state rows.
- **Largest share of a bound:** 0.69 (stalk, exact state, 100:2 BLOCK, 86/5,000; joint upper 2.45% against 2.50%). On 100,000-campaign rows the largest is 0.65 (thin 200:3 PASS, 907 events, joint upper 1.02% against 1.39%; mid 200:2 BLOCK, 1,297 events, joint upper 1.43% against 2.00%).
- **Exact state in total:** 610 false PASS and 749 false BLOCK in 120,000 campaigns; 35,632 campaigns switched law at least once.
- **Deterministic exactly-margin losses** never crossed in 400,000 campaigns, as theory requires (the round product is then at most 1 surely).
- **Conditional expectation of the round product**, computed from the declared bets and the true law at every played round of all 7.2M walker campaigns: largest log value 0.0 (never above 1e-12). In exact rationals on the audited exact-state campaigns: 11,690 round-sides, all at most 1, mean of expected factors exactly 1 at the margin.
- **Identity E[W_stop/40] + compensator = W0/40.** Residuals lie between −2.3 and +4.9 standard errors. The values above +3.5 SE all occur under `wild` (200:2 PASS +4.9; 100:2 and 100:3 BLOCK +3.9), and all are shortfalls of sampled wealth, not excesses. The cause is a heavy tail: on an independent stream of that law (200:2) with 1,000,000 campaigns the residuals are −0.6 and +0.6 SE, and the top 20 campaigns carry 9–14% of all sampled wealth. A violation would show as a strongly negative residual; none exists.

**Cost outside the benchmark (unfavourable).** Mean launches exceed 20 on exact-margin laws with persistent or concentrated loss: swap_noise 25.5 (100:2), 21.3 (100:3), 20.3 (200:2); few_half 25.0 (100:2); losers_noise 25.6 (200:2); bait 24.8 (100:2) and 20.7–21.0 (100:3). The 20-launch requirement is stated for the 1,084 benchmark settings, so this is not a contract failure. The frozen out-of-family family 4 ("unbalanced swaps", 2mn losers and mn gainers, θ = m) has the same structure as swap_noise and will likely show the same cost.

## 4. Where the allowance goes

Taskwise `uniform_m` cells of the two primary panels, 100,000 fresh campaigns each. Columns from "crossing" on are shares of W0/40. The compensator is the exact expected wealth given away by the round products under the cell's task laws; in brackets, what it would be with zero shifts at the same stakes. Wealth left when only the other direction crossed is 0.000 everywhere.

| Panel | n:m | Dir | W0/40 | false rate | crossing | overshoot | retired | round 20 | compensator (zero-shift) | residual (SE) | coin E[min(1,W/40)] |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| an-tool | 100:2 | PASS | 0.0250 | 0.0133 | 0.531 | 0.144 | 0.201 | 0.005 | 0.112 (0.006) | +0.007 (+0.3) | 0.737 |
| an-tool | 100:2 | BLOCK | 0.0250 | 0.0097 | 0.387 | 0.123 | 0.327 | 0.038 | 0.140 (0.006) | −0.015 (−0.8) | 0.752 |
| an-tool | 100:3 | PASS | 0.0250 | 0.0150 | 0.602 | 0.111 | 0.231 | 0.013 | 0.075 (0.010) | −0.031 (−1.7) | 0.845 |
| an-tool | 100:3 | BLOCK | 0.0250 | 0.0097 | 0.388 | 0.088 | 0.384 | 0.046 | 0.093 (0.010) | +0.000 (+0.0) | 0.818 |
| an-tool | 200:2 | PASS | 0.0139 | 0.0077 | 0.555 | 0.140 | 0.200 | 0.005 | 0.084 (0.008) | +0.016 (+0.6) | 0.760 |
| an-tool | 200:2 | BLOCK | 0.0200 | 0.0093 | 0.465 | 0.137 | 0.284 | 0.022 | 0.093 (0.008) | −0.000 (−0.0) | 0.771 |
| an-tool | 200:3 | PASS | 0.0139 | 0.0071 | 0.513 | 0.124 | 0.279 | 0.025 | 0.056 (0.013) | +0.004 (+0.2) | 0.816 |
| an-tool | 200:3 | BLOCK | 0.0200 | 0.0086 | 0.430 | 0.108 | 0.394 | 0.038 | 0.060 (0.011) | −0.030 (−1.6) | 0.862 |
| oa-tool | 100:2 | PASS | 0.0250 | 0.0139 | 0.556 | 0.146 | 0.127 | 0.008 | 0.140 (0.003) | +0.023 (+1.2) | 0.691 |
| oa-tool | 100:2 | BLOCK | 0.0250 | 0.0138 | 0.550 | 0.138 | 0.163 | 0.010 | 0.118 (0.003) | +0.020 (+1.1) | 0.723 |
| oa-tool | 100:3 | PASS | 0.0250 | 0.0139 | 0.556 | 0.114 | 0.193 | 0.019 | 0.093 (0.006) | +0.025 (+1.3) | 0.768 |
| oa-tool | 100:3 | BLOCK | 0.0250 | 0.0152 | 0.610 | 0.137 | 0.173 | 0.028 | 0.084 (0.006) | −0.032 (−1.6) | 0.811 |
| oa-tool | 200:2 | PASS | 0.0139 | 0.0089 | 0.642 | 0.154 | 0.113 | 0.007 | 0.094 (0.005) | −0.011 (−0.4) | 0.763 |
| oa-tool | 200:2 | BLOCK | 0.0200 | 0.0123 | 0.617 | 0.158 | 0.091 | 0.009 | 0.079 (0.005) | +0.046 (+2.0) | 0.717 |
| oa-tool | 200:3 | PASS | 0.0139 | 0.0088 | 0.636 | 0.151 | 0.112 | 0.064 | 0.061 (0.010) | −0.025 (−0.9) | 0.812 |
| oa-tool | 200:3 | BLOCK | 0.0200 | 0.0116 | 0.581 | 0.140 | 0.189 | 0.045 | 0.050 (0.009) | −0.005 (−0.2) | 0.814 |

Reading the table:

- **Means over the 8 cells (PASS / BLOCK):** crossing 0.574 / 0.503, overshoot 0.136 / 0.128, retired 0.182 / 0.251, round 20 0.018 / 0.029, compensator 0.089 / 0.090.
- **The parts plus the compensator close on W0/40** within 2.0 SE in all 16 rows.
- **Retirement by look.** Most stranded wealth is frozen at looks 3, 4 and 5 (PASS 3.4%, 5.2%, 4.3% of the allowance; BLOCK 3.6%, 6.7%, 6.1%). Per-look values are in the receipt.
- **Almost none of the compensator comes from the cell's unequal task means** (0.3–1.3% of the allowance). The rest is the price, under this boundary law, of the declared shifts (variance tilt and persistence forecasts). It is not simply recoverable, because those shifts buy growth under other laws.
- **A committed coin at these cells would err at 0.69–0.86 of the allowance**, so it keeps the bound, as it must.

Cells below the margin (PASS correct), in percent. "Most added" is E[min(1, W/40)] minus the PASS crossing rate. The two "scored pack" columns were read from `bench/slack_scored.json.gz` for comparison only; nothing was tuned on it and the module does not read it.

| Panel | n:m | loss | ARCI correct | scored pack | E[min(1,W/40)] | most added | of which at retirement | at round 20 | K10 (scored pack) | launches |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| an-tool | 100:2 | 0.75m | 12.59 | 12.82 | 13.37 | +0.78 | 0.70 | 0.08 | 19.29 | 16.12 |
| an-tool | 100:2 | 0.5m | 53.37 | 53.24 | 54.08 | +0.71 | 0.57 | 0.14 | 60.88 | 18.70 |
| an-tool | 100:3 | 0.75m | 21.83 | 21.96 | 22.76 | +0.93 | 0.62 | 0.32 | 28.26 | 16.84 |
| an-tool | 100:3 | 0.5m | 76.70 | 76.42 | 77.06 | +0.36 | 0.26 | 0.10 | 82.59 | 18.55 |
| an-tool | 200:2 | 0.75m | 17.68 | 17.41 | 18.20 | +0.52 | 0.37 | 0.15 | 29.23 | 16.29 |
| an-tool | 200:2 | 0.5m | 74.84 | 74.31 | 75.11 | +0.27 | 0.18 | 0.09 | 85.30 | 18.16 |
| an-tool | 200:3 | 0.75m | 34.13 | 33.78 | 35.28 | +1.15 | 0.47 | 0.68 | 45.38 | 18.56 |
| an-tool | 200:3 | 0.5m | 96.17 | 96.00 | 96.21 | +0.04 | 0.03 | 0.01 | 97.42 | 16.47 |
| oa-tool | 100:2 | 0.75m | 6.06 | 6.06 | 6.51 | +0.45 | 0.34 | 0.10 | 7.08 | 15.78 |
| oa-tool | 100:2 | 0.5m | 18.41 | 18.51 | 19.04 | +0.63 | 0.35 | 0.27 | 18.79 | 17.42 |
| oa-tool | 100:3 | 0.75m | 9.49 | 9.93 | 10.46 | +0.97 | 0.63 | 0.33 | 11.21 | 14.99 |
| oa-tool | 100:3 | 0.5m | 35.33 | 35.56 | 36.73 | +1.39 | 0.61 | 0.78 | 35.84 | 17.79 |
| oa-tool | 200:2 | 0.75m | 7.76 | 7.78 | 8.08 | +0.32 | 0.25 | 0.08 | 12.31 | 15.58 |
| oa-tool | 200:2 | 0.5m | 34.90 | 34.27 | 35.40 | +0.50 | 0.26 | 0.24 | 40.27 | 18.62 |
| oa-tool | 200:3 | 0.75m | 16.91 | 16.75 | 18.29 | +1.38 | 0.20 | 1.18 | 21.48 | 18.13 |
| oa-tool | 200:3 | 0.5m | 67.09 | 67.41 | 67.93 | +0.84 | 0.13 | 0.71 | 70.83 | 19.16 |

Reading the table:

- **My fresh draws agree with the scored pack** on these 24 cells (correct rates and mean launches within Monte Carlo error).
- **The coin closes the K10 gap in only 2 of 16 cells** (oa-tool 100:2 and 100:3 at 0.5m). Means: ARCI 36.46%, coin at most +0.70, K10 41.64%.
- **K10 spends more error at the margin.** In the scored pack K10's false PASS rate at these eight margin cells is 2.1–3.2% and its false BLOCK rate 1.2–1.9%. ARCI's realized rates are 0.7–1.5%, against bounds of 2.5% and 1.39% / 2.0%. At 200 tasks K10's false PASS is 1.6–2.1 times ARCI's bound and 2.5–4 times ARCI's realized rate. Part of the no-swap gap is therefore a difference in test size, not sequential inefficiency.
- **The coin's false-BLOCK credit on these cells** is 0.01–0.6%, well under the BLOCK allowance.

## Limitations and what I could not do

- **Simulation cannot prove the bound.** The strongest adversary I built reached 0.69 of a bound. I screened 8 candidate adversaries on separate scratch seeds and kept 6; none of the screened ones did better than about 0.7. I did not solve for an optimal adversary (a control problem against the retirement rule), so I cannot say how tight the bound is.
- **Independence only.** Every law in sections 3 and 4 has independent tasks. Shared rounds and other dependence, where the guarantee does not apply, were not examined.
- **The terminal-rule replica** (5% hidden-arm flag, 20-point baseline flag, order of BLOCK / ERROR / PASS) was written from the code's constants; the protocol text does not state them numerically.
- **The walker is a copy of the released fast-path logic**, not an independent derivation, and its compensator is in floating point. Its support is the 960,000-campaign agreement and 7,680 exact replays above.
- **The zero-shift compensator is a per-round counterfactual** at the realized stakes and wealth, not a re-run of the policy without shifts.
- **The wealth identity is a weak check under very heavy tails** (`wild`); its standard errors are themselves underestimated there.
- **The exact-state adversary samples** are 5,000 per adversary and design (30,000 per design); the tight limits come from the 100,000-campaign walker rows.
- **Only the two primary panels and taskwise layout** were used for the allowance split, as asked. Swap cells and transfer panels were not split.
- **K10 was not run here.** Its numbers are read from the scored pack.
- **Test invocation.** `.venv/bin/pytest tests/unit/apex_review` on its own cannot import `bench` without `PYTHONPATH=src:.`. This is the same for sibling bench test directories that lack an `__init__.py`, and I do not own that file.
- **Receipt provenance.** The stored receipt carries `quick_integers_sha256`, a digest of the quick run's integer counts that a test recomputes. Decimals may differ in the last rounded digit across platforms.
- No frozen file looked wrong.
