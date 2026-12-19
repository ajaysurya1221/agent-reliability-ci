## Verdict: the kernel-oracle work holds. I could not refute any key number.

I rebuilt the oracle with my own code, tied its law to the real benchmark generator, and replayed rules on fresh generator draws. Everything I checked agrees with the stored file. One wording slip in the report and one minor stability risk in the code are listed under defects.

### What I ran
All scripts are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-limits-kernel/`. Seeds use the domain `apex-limits/1/verify-kernel/...`. Nothing in the repository was edited.

| Check | Result |
|---|---|
| First agent's `--check bench/apex_kernel.json` | "72 cells reproduce", 11m34s user CPU |
| Its tests, `ruff format --check`, `ruff check`, `basedpyright` | 20 passed in 21 s; all clean |
| Tests without NumPy; bare `.venv/bin/pytest` | 1 passed, 19 skipped; import failure exactly as it stated |
| Slack and K10 rates re-read from the scored pack | 0 mismatches in 72 cells |
| Per-task loss and gain probabilities rebuilt from the panel arrays (`v1_law.py`) | identical to the oracle's in all 72 cells; (L, G) law differs by at most 3.4e-13 |
| 400,000 rounds from `bench.night_stress.draw` in 3 cells | chi-square z of −0.91, +1.24, −0.58 against the exact law |

### Independent bounds on variant (a)
My DP (`vdp.py`, `vdp2.py`) rounds wealth down for a lower bound that a real rule attains, and up for a dual upper bound. It shares no code with `apex_kernel`.

| Scope | Step | Stored level inside | Mean lower / level / upper (%) | Widest bracket |
|---|---|---|---|---|
| All 72 cells | 1/8 | 72 of 72 | 32.04 / 32.24 / 32.45 | 0.53 points |
| 24 near_below cells | 1/32 | 24 of 24 | 19.04 / 19.09 / 19.15 | 0.13 points |

- **Headline confirmed:** a = 32.24%, K10 = 29.16%, slack = 26.02%. The receipt itself certified only 12 cells; my bounds cover all 72.
- **Same bracket twice:** on an-tool/200/2/near_below my step-1/32 bracket is [0.266735, 0.267896]; the receipt has [0.266733, 0.267895].
- **Slack never beats it:** slack is below my attainable lower bound in all 72 cells, by 6.01 points on average.

### The hard spot at 200 tasks, 0.75m
| Design | Upper − K10 | Level − K10 | Lower − K10 |
|---|---:|---:|---:|
| 200:2 near_below | −2.15 | −2.19 | −2.24 |
| 200:3 near_below | −1.73 | −1.78 | −1.84 |

- K10 exceeds my upper bound for family (a) in 10 of 10 cells; in oa-tool/200/3 the margin is only 0.012 points.
- K10's simultaneous lower limit exceeds it in 9 of 10, matching "9 supported".
- The coin and initial-wealth-1 figures for these 10 cells also sit inside my brackets.

### Other variants
- **Coin, looks, equal_cost, initial_one, forced 9 and 10, free:** 116 figures on 15 cells, all inside my step-1/8 brackets (`v5_variants.py`).
- **Mixtures:** a wider family than the agent's (cash mixes at 6 weights × 8 stakes, plus 63 two-stake mixes) moves the bounds by at most +0.016 points on 6 cells.
- **Shifts:** a paired simulation on fresh generator draws gives first-order gains that match the stored figures.

| Cell | My gain (se) | Stored b − a | Stored all − a |
|---|---:|---:|---:|
| an-tool/200/3/near_above | +0.278 (0.013) | +0.298 | +0.301 |
| clinc/200/2/near_below | +0.018 (0.007) | +0.009 | +0.012 |
| an-tool/100/2/half_m | +0.035 (0.013) | +0.032 | +0.039 |

Shift scales 0.8, 4/3, 2 and 3 were no better than scale 1. The 72-cell means for b, c and all were not recomputed independently.

### Rules replayed on the real generator
- **My lower-bound rule, 5 cells:** simulated power against the exact figure gives z of −1.42, −0.04, +0.22, +1.42 and −2.28.
- **The −2.28 cell** is oa-tool/100/2/half_m, the same cell where the first agent saw −2.7. I added 7M more campaigns: z of −1.74 on 3M and +0.08 on 4M. Pooled over 8M it is −1.80, a shortfall of 0.027 points. Sampling from the exact law instead (8M) gives −0.96. I read this as chance; any real bias is below about 0.06 points.
- **The agent's own step-0.5 tables with nearest lookup:** −0.135 (se 0.07) and −0.099 (se 0.05) points against its level, consistent with its "about 0.1".

### Statistical validity
- **Bets:** the oracle uses no current-round data; its rule depends only on (round, distance).
- **Error levels:** start distances are 32·log2(72) for PASS and 32·log2(50) for BLOCK at 200 tasks, and 32·log2(40) at 100 tasks.
- **Kernel:** factors equal `arci.centered.factor`, including with projected shifts (12 spot checks per shift run, plus its tests).
- **Tuning:** nothing is tuned on the scored pack. It supplies the cell definitions, the comparison rates and the equal_cost budget only.
- **Unfavourable results** are reported: the 200-task hard spot, forced-horizon figures 8 to 11 points below K10, equal_cost below K10 at 200:2, and b below a in some cells.

### Corrections
- **Crossing rate:** "2.0–2.5% per round over rounds 6–17" holds for rounds 7–16 only. Round 6 is 1.62% and round 17 is 1.92%.
- **Deterministic rule:** the headline uses `level`, a coin between two rules. The deterministic rule's mean is 32.23%; the gap is at most 0.50 points in one cell, as disclosed.

### Not verified
- The `--out NEW.json` command literally; `--check` runs the same `report()`.
- A second platform.
- A rigorous upper bound for the shifted families.
- The other agent's ceiling file itself.

## Findings

- **Claim:** The oracle's cell law (independent tasks, per-task loss and gain probabilities from margin_information.task_law) is the law the benchmark simulates in the 72 taskwise no-swap cells.
  **Verdict:** confirmed
  I rebuilt per-task (loss, gain) probabilities from the panel arrays (bench.night_stress.panel) and each cell's registered thinning, without the profiles file. They equal apex_kernel.laws exactly in all 72 cells. My (L, G) law differs from count_law by at most 3.4e-13. 400,000 rounds from bench.night_stress.draw on fresh seeds in 3 cells gave chi-square z of -0.91, +1.24 and -0.58, with lag-1 autocovariance near zero. Script: v1_law.py.

- **Claim:** Headline: with the law known the kernel reaches 32.24% (variant a) at a mean of 20 launches, against 29.16% for K10 and 26.02% for slack; slack exceeds the oracle in 0 of 72 cells.
  **Verdict:** confirmed
  Slack and K10 rates and launches re-read from the scored pack: 0 mismatches. My own rounded-grid DP at step 1/8 brackets every one of the 72 stored levels: mean lower 32.04, level 32.24, upper 32.45, widest bracket 0.53 points. At step 1/32 on the 24 near_below cells all are inside with brackets at most 0.13 points wide. Slack is below my attainable lower bound in all 72 cells (mean 6.01 points). Scripts: v3_bracket_all.py, vdp.py.

- **Claim:** At 200 tasks and 0.75m the law-knowing oracle is below K10 in 10 of 10 cells (9 supported), by -2.19 at 200:2 and -1.78 at 200:3.
  **Verdict:** confirmed
  With my step-1/32 upper bounds for family (a): upper - K10 is -2.15 at 200:2 and -1.73 at 200:3; lower - K10 is -2.24 and -1.84. K10 exceeds the upper bound in 10 of 10 cells, but in oa-tool/200/3 by only 0.012 points, well inside K10's Monte Carlo error. K10's simultaneous lower limit exceeds it in 9 of 10. For the shifted families I have only the agent's interpolated figures (largest gain +0.30 points) plus my 3-cell shift check.

- **Claim:** Coin, initial wealth 1, forced 9 and 10 rounds, free, looks and equal_cost figures are as stored.
  **Verdict:** confirmed
  On 15 cells (the ten 200-task near_below cells plus five others covering both directions and sizes), 116 stored figures all lie inside my independent step-1/8 brackets. Example, an-tool/200/2/near_below: coin [0.2864, 0.2915] against 0.2889; initial_one [0.3346, 0.3399] against 0.3372; forced_10 [0.1295, 0.1326] against 0.1306. The 72-cell means of these variants were recomputed from the JSON only. The forced mean-9.5 mixture was not bracketed separately. Script: v5_variants.py.

- **Claim:** Mixtures with cash add about +0.0002 points; two-stake mixtures add nothing.
  **Verdict:** confirmed
  Checked on 6 cells with a wider family than the agent's: cash mixtures at weights 0.05, 0.1, 0.25, 0.5, 0.75, 0.9 on 8 stakes, plus 63 two-stake mixtures. Lower and upper bounds moved by +0.0004 to +0.016 points; the largest is at an-tool/100/2/near_below, the cell where the agent also found its largest gain. The other 66 cells were not checked.

- **Claim:** Oracle mean shifts add +0.05 points on average (range -0.06 to +0.30); other shift scales do not help.
  **Verdict:** confirmed
  Checked on 3 cells by a paired simulation on fresh generator draws (same staking rule, zero shifts against projected mean shifts, product checked against arci.centered.factor). First-order gains: +0.278 (se 0.013), +0.018 (0.007), +0.035 (0.013) points, against stored b - a of +0.298, +0.009, +0.032. Scales 0.8, 4/3, 2 and 3 gave +0.277, +0.007, -0.16 to -0.02 and -0.167. The agent's lattice law for b matches exact moments (mean to 6e-10, variance to 2.7e-6 relative, expected factor to 6.9e-5 relative). The 72-cell mean and range were not recomputed independently. Scripts: v6_shift_mc.py, v7_bmoments.py.

- **Claim:** The stated commands run: --check reproduces the file, 20 tests pass, lint and types are clean, and the no-NumPy and bare-pytest behaviours are as described.
  **Verdict:** confirmed
  --check printed '72 cells reproduce' in 11m34s user CPU. pytest: 20 passed in 21 s. ruff format --check, ruff check and basedpyright: clean. Without NumPy: 1 passed, 19 skipped. Bare .venv/bin/pytest on the directory fails on 'import bench' as stated and works in a suite run. I did not run --out NEW.json literally; --check runs the same report().

- **Claim:** Error levels and kernel are the contract's: 1/40 at 100 tasks, 1/72 PASS and 1/50 BLOCK at 200 tasks, factor floor 1/64, stakes 1..63.
  **Verdict:** confirmed
  Stored start distances are 170.3017 at 100 tasks, 197.4376 for 200-task PASS and 180.6034 for 200-task BLOCK, equal to 32*log2 of 40, 72 and 50. Direction is taken from the registered target. Factors equal arci.centered.factor in the agent's tests and in my spot checks with shifts. The oracle's rule depends only on (round, distance), so no bet uses current-round data.

- **Claim:** A real rule attains the stated figures: the levels are not artefacts of interpolation.
  **Verdict:** confirmed
  My lower-bound rule replayed on fresh generator draws in 5 cells gave power z-scores of -1.42, -0.04, +0.22, +1.42 and -2.28. The -2.28 cell is oa-tool/100/2/half_m, where the agent had seen -2.7. Follow-up there: -1.74 on 3M and +0.08 on 4M campaigns; pooled over 8M it is -1.80 (0.027 points low); sampling from the exact law (8M) gives -0.96. I read it as chance, with any real bias below about 0.06 points. Real-wealth declaration under the same bets was never below the book figure. Scripts: v4_mc.py, v4b_mc.py, v4c_exact.py.

- **Claim:** A step-0.5 table applied by nearest lookup loses about 0.1 points; rounding down costs about 0.9, 0.24 and 0.06 points at steps 0.5, 1/8 and 1/32.
  **Verdict:** confirmed
  The agent's own step-0.5 tables with nearest lookup on 400,000 fresh generator campaigns: -0.135 points (se 0.07) at an-tool-from201/100/3/near_below and -0.099 (se 0.05) at clinc/200/2/near_below, after adjusting for unused budget. Rounding-down cost on an-tool/200/2/near_below with my DP: 0.89, 0.23 and 0.06 points. Two cells and one cell respectively. Script: v8_nearest.py.

- **Claim:** level - power is at most 0.50 points and above 0.1 in 2 cells; lowest rounds 9.40; all comparisons use level.
  **Verdict:** confirmed
  From the JSON: maximum 0.501 points, 2 cells above 0.1, mean 0.0125, minimum rounds 9.4028. The deterministic rule's 72-cell mean is 32.23% against 32.24% for level. The level relies on a coin between two rules; this is disclosed and immaterial.

- **Claim:** Its crossings are spread at 2.0-2.5% per round over rounds 6-17; retirement runs 0.3% after round 1, then 4.9, 8.1, 7.7, 6.5, 5.4%, with 3.3% unresolved at round 20.
  **Verdict:** corrected
  Retirement rates and the 3.3% reproduce from the JSON. The crossing rate is 1.62% in round 6 and 1.92% in round 17; the 2.0-2.5% band holds for rounds 7 to 16 (1.97 to 2.48%). Cosmetic.

- **Claim:** Variants a and coin are below the other agent's any-valid-test ceiling in all 72 cells; smallest gap 0.03 points; a reaches 75-95% of the ceiling.
  **Verdict:** confirmed
  Arithmetic on bench/apex_limits.json as it stands now: a, coin and all are below the bound in 72 of 72. Smallest gap is 0.030 points for coin and 0.068 for a, both at an-tool/200/3/half_m. The ratio by design and shape runs from 0.743 to 0.946. I did not verify the ceiling file itself.

- **Claim:** Goal arithmetic: -0.5 at 100 tasks needs about 28% and 20% of the headroom; halving the 200-task gaps needs about 45% and 32%; parity at 200:2 needs about 89%.
  **Verdict:** confirmed
  Recomputed from the JSON: 28.8% and 19.7%; parity 38.0% and 26.9%; halving 44.7% and 32.0%; parity at 200:2 89.5%. Summary tables by design, shape and task count also reproduce (for example 200:2 near_below a - K10 = -2.19, with K10 above in 5 cells, all supported).

- **Claim:** Unfavourable results are reported and nothing was tuned on the scored pack.
  **Verdict:** confirmed
  The report states the 200-task hard spot, the forced-horizon figures 8 to 11 points below K10, equal_cost below K10 at 200:2, b below a in some cells, the lookup losses and its own -2.7 z-score. The pack supplies cell definitions, comparison rates and the equal_cost budget (slack's measured mean rounds); no rule parameter depends on scored outcomes. The module opens no random stream.

- **Claim:** Output is stable across platforms (six decimals).
  **Verdict:** unverified
  Reproduced bit-for-bit here in a fresh process. No second platform was available. The 'dropped' field is stored to three significant digits of a 1e-12 quantity and is the field most likely to differ elsewhere.


## Other fields

```json
{
 "defects": "No defect changes a conclusion. In order of importance:\n\n1. **`bench/apex_kernel.py:739`** stores `dropped=float(f\"{dropped:.2e}\")`: three significant digits of a quantity near 1e-12 that comes from an fsum over a tail chosen by an argsort of near-equal masses. The six-decimal rounding rule does not protect it. This is the one field likely to differ across platforms and make `--check` fail elsewhere. Rounding it to one significant digit, or storing only an upper bound, would fix it.\n\n2. **`bench/apex_kernel.py:864`** (`wide = first[...] == key[0]`): the stored receipt carries an interpolation-free bracket for only 12 of 72 cells. The other 60 rest on step sensitivity, as the report says. My step-1/8 brackets now cover all 72 and found nothing wrong, but the receipt itself does not certify them.\n\n3. **`tests/unit/apex_kernel/test_kernel.py:356-389`**, and the scratch `sim2.py` and `sim3.py`: every simulation samples (L, G) from the module's own computed law with `rng.choice`. No test ties the law to `bench.night_stress.draw`. `laws()` checks thinning, loss and target against the registered cell, but the link from profiles to panels rests on the old profile hash alone. My panel-level check and generator replays closed this gap; a small test would make it permanent.\n\n4. **Report wording:** \"crossings are spread at 2.0\u20132.5% per round over rounds 6\u201317\" is true for rounds 7\u201316 only (round 6 is 1.62%, round 17 is 1.92%).\n\n5. **Headline figure:** `level` is a coin between two rules, where the brief asked for the power of the rule at the smallest feasible price. The difference is 0.0125 points on average and at most 0.50 in one cell, and is disclosed. For a strictly deterministic policy the figure is 32.23%.\n\n6. **Variants b and all** carry the small downward bias of the lattice convolution (mean \u22120.003 points, largest \u22120.008, as disclosed). Their lattice law's expected factor is off by up to 6.9e-5 relative at large stakes. Not material.\n\nI found no invalid reasoning: no bet uses current-round data, the 200-task error levels are right, the dual bound is a valid upper bound on its grid, and the round-up bracket argument is sound.",
 "missed": "1. **No check against the benchmark generator.** The agent validated its DP only against its own sampler. I confirmed the law from the panel arrays in all 72 cells and replayed rules on `bench.night_stress.draw`.\n\n2. **Upper bounds for every cell.** The receipt has them for 12 cells. Mine cover all 72 at step 1/8 and the 24 near_below cells at step 1/32. The 200-task shortfall against K10 is therefore a bound for family (a), not only an interpolated estimate.\n\n3. **Why shifts are saturated.** This is my derivation from `margin_information.witness`, not a computation. The per-round likelihood ratio against the tilted boundary null is `prod_i (1 + b(x_i \u2212 q_i))`, with q_i the null loss rate of task i and the q_i summing to n\u00b7m. That is exactly a kernel bet: stake equal to the tilt, shifts u_i = m \u2212 q_i, which sum to zero. So the kernel already contains the growth-optimal bet for each cell, up to the 1/64 stake grid and the floor. This suggests the remaining gap to the any-valid-test ceiling comes from that ceiling being a necessary condition and from the 20-round horizon, rather than from a restriction of the kernel. Worth confirming before anyone spends effort on new round factors.\n\n4. **The yardstick is per cell.** Each figure is for one alternative with its law known. The number the controller work needs is a law-agnostic bound per design (one rule, the per-cell budget in every cell). The agent lists this as not done; it remains the main open item, and the 6-point \"headroom\" should not be read as attainable.\n\n5. **K10 runs at its own error level.** The 200-task hard spot compares a 1/72 anytime-valid test with a fixed-sample gate whose false-PASS rate at the boundary was not examined here. The initial-wealth-1 sensitivity (+3.35 and +5.21 points over K10) shows the shortfall is largely a level effect. A K10 boundary error rate beside these numbers would make that explicit.\n\n6. **Not done by me either:** an independent recomputation of b, c and all on all 72 cells; a rigorous upper bound over all predictable shifts; a second-platform run; swap cells and dependent layouts."
}
```
