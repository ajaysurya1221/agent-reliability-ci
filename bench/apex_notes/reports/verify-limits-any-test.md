## Verdict

The ceilings in `/home/user/agent-reliability-ci/bench/apex_limits.json` hold. I could not refute any number in the repository files; the one error I found is in the scratch-only Gaussian exploration and its reading. Two things the report leaves out matter for how the ceilings are used.

**What holds (all recomputed with my own code or fresh seeds)**

- **Validity of the bound.** The weak-duality argument and the upward discretisation are correct. No policy is run, so no bet can use current-round data. Levels at 200 tasks are right (1/72 PASS, 1/50 BLOCK). Nothing is tuned on the scored pack.
- **Laws.** P and the thinned null match a reconstruction from the raw panels exactly (Fractions) in 72 of 72 cells. The tilted null matches my own reverse projection to 1.4e-8.
- **All 306 stored bounds** (72 cells × 3 nulls, plus 30 × 3 at 1/40) reproduce within −9.4e-7 to +1.1e-6. My code uses an FFT-power kernel and its own recursion. The negative side comes from my narrower grid top; with their grid ends the direct-correlation value is 0.172164700081 against their 0.172164700082.
- **Tightest cell, clinc/200/2/near_below.** Ceiling 0.172165 confirmed. A monotone-rounding bracket that does not use the convex-order argument gives [0.171918, 0.172378].
- **Attainment.** 240,000 fresh campaigns on `night_stress.draw` give power 0.17217 ± 0.00077 at 20.02 mean launches and level 0.013904 ± 0.000068 (allowed 0.013889).
- **Comparison columns.** Mean ceiling 0.3755, K10 0.2916, slack 0.2602, zero flagged, tilted smaller in 72 of 72, the design and shape tables, and the margin table all reproduce from the pack.
- **Commands.** Tests: 17 passed in the validator environment; 4 passed and 13 skipped in the main one. `--check` passes in 38 s. A full `--out` rerun took 6m05s CPU and produced a byte-identical file (sha256 `3dd60cea…5e85`). Lint, types and `FROZEN.sha256` are clean.

**What does not hold**

- **"The single-alternative Gaussian oracle averages 0.3690 … so the idealization is close."** Their scratch solver keeps the budgets of all three alternatives in the "single" runs. A true single-budget Gaussian oracle averages **0.3750**, against 0.3755 exact. The 0.0065 gap is a sibling-budget effect of the collinear model, not idealisation error. The joint optimum 0.3574 is therefore about 1.8 points below the single-alternative mean, not 1.2.
- **The Gaussian model is not a close estimate of exact-model joint limits.** In the tightest cell its three-budget value is 0.1549, below K10's lower limit 0.1604. An exact two-ratio recursion gives ≤ 0.171449, only about 0.0013 below the single-budget value on the same lattice. The per-round correlation between the null ratio and the half_m ratio is −0.55, not −1.

**What the report leaves out**

1. **The attaining rules break the cost requirement in sibling cells.** The rule that attains a near_below ceiling spends 25.4 to 27.7 mean launches in the half_m cell of the same panel design (6 of 7 designs simulated). An oracle can repair this cheaply, so "no cell flagged" survives in the tightest cell; the other 71 cells were not recomputed.
2. **K10 sits at or beyond the fixed-sample frontier on the PASS side.** The best 10-round one-look test at the contract level against the tilted null averages 0.2795 (9 rounds: 0.2589). K10's simultaneous lower limit exceeds it in 39 of 72 cells, and in 21 cells even at 1/40. All contract-valid headroom over K10 comes from sequential stopping.
3. **The attaining rule is not a wealth-threshold rule.** Its final declaration threshold is likelihood-ratio wealth ≥ lam (median 5.3, at most 16% of 1/alpha). The ceilings say little about what a "wealth ≥ 40" betting design can reach.

One false alarm was mine: my first kernel located the law only modulo the FFT length in eight 200-task near_above thinned cells. After the fix no discrepancy remained.

## Reproduce my checks

Environment as in the brief; scripts are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-limits-any-test/`. Seeds use the domain `apex-review/1/verify-limits-any-test/…`.

| Script | What it checks | CPU |
|---|---|---|
| `laws_check.py` | laws from raw panels | 5 s |
| `pack_check.py` | every comparison number | 5 s |
| `all_cells2.py` | 306 bounds re-evaluated | 51 s |
| `all_cells.py` | same, plus my own re-minimisation of the tilted dual | 10 min |
| `dp_check.py clinc 200 2 near_below --fine --bracket` | nested lattices, monotone bracket | 4 min |
| `brute_check.py` | multi-task exhaustive optimum | 6 s |
| `sim_check.py SOURCE N M SHAPE NULL CAMPAIGNS` | attainment on the generator | 30 s to 1 min |
| `sim_cross.py 20000` | attaining rules in sibling cells | 3 min |
| `dp2d.py clinc 200 2 near_below half_m 100 100 search` | two-ratio ceiling | 4 min |
| `fixed10.py` | fixed-sample frontier | 3 min |
| `altnull.py` | other nulls | 1.5 min |

## Key numbers

| Quantity | Reported | Mine |
|---|---:|---:|
| clinc/200/2/near_below ceiling | 0.172165 | 0.1721647 at step 1/4000; 0.1721610 at 1/16000 |
| Mean tilted ceiling, 72 cells | 0.3755 | 0.375516 |
| Simulated power, tightest cell | 0.17201 ± 0.00077 | 0.17217 ± 0.00077 |
| an-tool/200/3/near_above, simulated | 0.47770 ± 0.00204 | 0.47581 ± 0.00125 (ceiling 0.47443) |
| oa-tool/100/2/half_m thinned, simulated | 0.79938 ± 0.00163 | 0.79910 ± 0.00127 |
| Gaussian single-budget oracle mean | 0.3690 | 0.3750 |
| Tightest cell with half_m budget charged | not computed | ≤ 0.171449 (lattice 1/400) |

## Limits of this verification

- The two-ratio ceiling was computed for one cell only. Its search used 70 Nelder–Mead evaluations and floating point is not enclosed.
- The fixed-sample and state-dependent-null numbers are lattice estimates at steps 1/1000 and 1/2000.
- I did not rerun their mixture-attainment check or their one-parameter null family.
- I did not build a ceiling for the product-form betting class.

## Findings

- **Claim:** The bound power <= lam*alpha + 9.5*cp + 9.5*cq + W_0(1) is a valid upper bound, and every numerical approximation errs upward.
  **Verdict:** confirmed
  I re-derived the weak duality (Q(A) = E_P[r_T 1_A], E_Q[T] = sum E_P[r_t 1{T>t}], equal supports) and the convex-order argument (per-task mean-preserving split, conditional Jensen on the true convex W, grid ends and tails replaced upward). Code reading of kernel/backward/certify found no indexing or padding error. Independent multi-task exhaustive check (2 tasks, 3 rounds, my own LP over all randomized history-dependent rules, 10 random cases, 4 lattice steps, 20 random multipliers each): the bound was never below the optimum; smallest margin 3.8e-6. A monotone-rounding bracket that does not use convexity gives [0.171918, 0.172378] for the tightest cell and contains 0.172165. FFT against direct correlation on the real cell: 1.3e-12 difference, inside the 20*GUARD = 2e-12 added and far inside the 1e-7 allowance.

- **Claim:** Laws are the benchmark's: P and the thinned null are the taskwise stress laws, the tilted null is a product law exactly at the margin, and alpha is 1/40, 1/72 (PASS) or 1/50 (BLOCK).
  **Verdict:** confirmed
  Rebuilt all per-task four-outcome laws from night_stress.panel (not from margin_information.json) with the registered thinning: exact Fraction equality of the (count, p, q) multisets in 72 of 72 cells. My own float reverse projection reproduces the tilted null to 1.4e-8, and its mean loss is at the margin to 1e-12. Empirical frequencies from night_stress.draw agree with the laws (max |z| 2.7 to 3.5 over 400 to 800 task-outcome cells in four runs). The harness passes only (old, new) arrays to a policy, so discovery carries no information. Level selection at apex_limits.py line 429 is correct.

- **Claim:** Tightest cell clinc/200/2/near_below: ceiling 0.172165, K10 0.165183 (lower limit 0.160368), slack 0.089517; second closest oa-tool-from201/200/2/near_below 0.141369 / 0.130550 / 0.126188 / 0.069333.
  **Verdict:** confirmed
  Independent kernel and recursion at the stored multipliers: 0.1721647 at step 1/4000 (thinned: 0.4146116 against stored 0.414612). Nested steps 1/1000, 1/2000, 1/4000, 1/8000, 1/16000 give 0.172197, 0.172175, 0.1721647, 0.1721614, 0.1721610, so the lattice inflation at 1/4000 is about 3.7e-6 (they said about 3e-6). Pack counts 9911 and 5371 of 60000 match. My Clopper-Pearson limit by bisection on the binomial tail is 0.160368. Second cell matches; my lower limit prints 0.126189 unfloored against their floored 0.126188.

- **Claim:** All stored ceilings: mean 0.3755, thinned mean 0.5794, the tilted null is smaller in 72 of 72, sensitivity at 1/40, tables by design and shape.
  **Verdict:** confirmed
  All 306 stored bounds (72 x 3 nulls + 30 x 3 at 1/40) re-evaluated with independent code at the stored multipliers: stored minus mine lies in [-9.4e-7, +1.1e-6]. The negative end is my grid top at exp(10); with their grid ends the values agree to 1e-9. Mean of my tilted values 0.375516. Every row of both report tables reproduces from the JSON, including ceiling at 1/40 (0.4168 and 0.5832 by design) and the level costs 6.2, 7.4, 2.4 and 2.9 points.

- **Claim:** No cell is flagged: K10's simultaneous lower limit is below the ceiling in all 72 cells, and K10's point estimate is above the ceiling in 0 cells.
  **Verdict:** confirmed
  Recomputed from the pack with my own limits: 0 flagged, 0 point estimates above. K10/ceiling mean 0.723, max 0.974; slack/ceiling mean 0.626, max 0.960. I also tried to overturn this by charging the 20-launch mean of the sibling half_m cell (a hard benchmark requirement the bound omits). Exact two-ratio recursion for the tightest cell: at most 0.171449 at lattice 1/400, against 0.172774 single-budget on the same lattice. Still above K10's 0.165183. Not recomputed for the other 71 cells.

- **Claim:** K10 is measurably outside the contract at the margin (margin table; 37 of 72 rows by lower limit, 42 by point estimate; slack spends about 56% of its level).
  **Verdict:** confirmed
  All four rows reproduce: 100 PASS 2.12/2.67/3.24% with 7 of 14 lower limits above 2.5%; 100 BLOCK 1.17/1.78/2.32% with 0 of 14; 200 PASS 2.20/2.62/2.97% with 10 of 10 above 1/72; 200 BLOCK 1.52/1.91/2.27% with 3 of 10 above 1/50. By row 37 and 42. Slack share 0.561. One last-digit difference: slack mean at 100 PASS is 1.42% in my rounding against their 1.41%. The 200-task rows are true by construction, since K10 is a nominal 2.5%-per-side gate.

- **Claim:** The ceilings are tight for their (P, Q) pair and the laws match the generator (attainment simulations).
  **Verdict:** confirmed
  Own recursion, own rule lookup, fresh seeds, draws from night_stress.draw. clinc/200/2/near_below tilted, 240,000 campaigns: power 0.17217 +- 0.00077, rounds 9.5115, level by weights 0.013904 +- 0.000068 and by direct null draws 0.01424 +- 0.00034 (alpha 0.013889); unbiased Lagrangian estimate 0.172002 +- 0.000384 against dual 0.172197 at step 1/1000. an-tool/200/3/near_above tilted, 160,000: 0.47581 +- 0.00125 at 9.52 rounds, Lagrangian 0.474974 +- 0.000861 against 0.474426, so their 1.6 SE excess was noise. oa-tool/100/2/half_m: thinned 0.79910 +- 0.00127 (dual 0.801235), tilted 0.30681 +- 0.00146 (dual 0.306526). Null rounds under the thinned margin 5.09 to 5.12 (they predicted 5.110).

- **Claim:** The stated commands run; two full runs give identical output; --check reproduces from recorded multipliers; lint and types are clean; only three files were touched.
  **Verdict:** confirmed
  pytest: 17 passed in 5.5 s (validator), 4 passed and 13 skipped (main venv). --check: '72 cells reproduce from their recorded multipliers' in 38 s. Full --out rerun: 6m05s user CPU on a loaded machine (they reported 5m43s), output sha256 identical to the stored file (3dd60cea...5e85). --out refuses an existing file with exit 1. ruff format, ruff check and basedpyright are clean on both files. FROZEN.sha256 verifies. git status shows the three paths untracked and nothing else of theirs changed.

- **Claim:** The search loses almost nothing: multipliers are near-optimal and each bound is one evaluation at recorded multipliers.
  **Verdict:** confirmed
  My own Nelder-Mead re-minimisation of the tilted dual from three starts at step 1/1000 improved on the stored multipliers by at most 3.3e-8 in all 72 cells. For the thinned null with its budget, at most 1e-9 in the 12 cells with a non-trivial value; the other 5 are 200:3 half_m cells with bounds of 0.9999 or more. The generic routine is less robust than this suggests: see defects. The specific claim that a feasible mixture attains the dual within 1.9e-7 in 138 of 144 problems was not rerun.

- **Claim:** Null budget binds (cq > 0) in 17 half_m cells only and moves the thinned bound by at most a few thousandths; 42 cells are 100-task and 30 are 200-task.
  **Verdict:** confirmed
  17 cells, all half_m; largest change 0.00143. 42 and 30.

- **Claim:** Shadow prices: lam*alpha averages 0.127 / 0.104 / 0.105 and cp 0.032 / 0.011 / 0.010; split of the 11.5-point gap into 1.7 (unused budget, 17.42 launches), 4.9 (unspent level) and 4.9 (rest).
  **Verdict:** confirmed
  Arithmetic reproduces: 0.127 / 0.104 / 0.105, 0.032 / 0.011 / 0.010, mean slack launches 17.418, budget term 1.71, level term 4.90, gap 11.53. Two conventions are mixed: the '7 to 9 points for halving the level' figure is first order in log-level (lam*alpha*ln 2), while the 4.9-point term is linear in level. Because power is concave in the level, the linear term understates that component. They label both as indicative.

- **Claim:** The single-alternative Gaussian oracle averages 0.3690 against the exact 0.3755, so the idealization is close; the joint optimum is only about 1.2 points below the single-alternative mean.
  **Verdict:** corrected
  In the scratch gauss_joint.py, solve() keeps E_j[T] <= 9.5 for all three alternatives even when the objective has one. A true single-budget Gaussian oracle with the same theta = sqrt(2 KL), computed with my code on all 72 cells, averages 0.3750 (difference to exact: mean -0.0005, range -0.0084 to +0.0017). Their value is lower than mine by more than 0.003 in 24 cells (17 near_below, 7 half_m; up to 0.059). The 0.0065 gap is therefore the sibling-budget effect in the collinear model. Their single solves are also not converged: for clinc/200/2 near_below the returned rule has level 0.0177 against 0.0139 allowed and rounds 11.45 and 9.72. Corrected reading: the joint Gaussian optimum 0.3574 is about 1.8 points below the single-alternative mean.

- **Claim:** Gaussian joint numbers: 0.3574 overall; by design 0.2428 / 0.3705 / 0.3448 / 0.5120; by shape 0.635 / 0.218 / 0.219; parity with K10 on 200:2 near_below (0.190 against 0.187).
  **Verdict:** unverified
  The figures match their scratch JSON files (gauss_joint.json and gauss_joint_fine.json), and the joint solves are near-feasible (level use at most 1.007, rounds at most 9.52). The model is not validated and I found evidence against using it as an estimate of exact-model joint limits. It assumes the null, near_below and half_m lie on one line. In the exact laws the per-round correlation between log(Q/P) and log(P_half/P) is -0.545 (clinc/200/2) and -0.468 (oa-tool/100/2). For the tightest cell the collinear model gives 0.1549 with three budgets; the exact two-ratio recursion gives at most 0.171449. Do not cite these as limits or as close estimates.

- **Claim:** Other product nulls never lowered the ceiling by more than 7e-6, so the KL projection is effectively least favourable.
  **Verdict:** unverified
  I did not rerun their one-parameter family. My own check on four cells: a forward exponential tilt gives a higher bound (+1.8e-4 to +1.0e-3). Letting the null choose state by state between the two tilts (an adaptive null inside the contract class; estimate only, the convexity argument does not apply) lowers it by 2.1e-5 to 8.5e-5. So nothing material, but more than 7e-6 is available to adaptive nulls. This cannot flag any cell: the smallest gap to K10's lower limit is 0.0118.

- **Claim:** Unfavourable results and limitations are reported.
  **Verdict:** confirmed
  The low first simulation, the oracle nature of the bound, the single-null scope, the generous budget form, unenclosed floating point and platform caveats are all stated. One material omission, which I measured: the rule attaining a near_below ceiling spends 25.4 to 27.7 mean launches in the half_m cell of the same design (clinc/200/2 27.01, oa-tool-from201/200/2 27.69, oa-tool/200/2 27.51, oa-tool/100/2 25.93, clinc/100/3 25.94, an-tool/100/2 25.43; an-tool/200/3 is 15.63). The half_m-tuned rule for an-tool/200/3 spends 37.0 to 37.5 launches in the other three cells. near_above-tuned rules stay under 20 everywhere.


## Other fields

```json
{
 "defects": "No defect affects the validity of any stored bound. In order of importance:\n\n1. **Scratch Gaussian solver, and the report sentence built on it** (`/tmp/claude-0/s/647859284058/scratchpad/limits/gauss_joint.py`, `solve()` default `budgets = budgets or [BUDGET] * J`, and the `single[k] = v` loop). The \"single-alternative\" runs keep all three alternatives' budgets, and L-BFGS-B returns non-converged multipliers (clinc/200/2 near_below: level 0.0177 against 0.0139 allowed; rounds 11.45 and 9.72 against 9.5). The 0.3690 figure is therefore not a single-alternative oracle. The conclusion \"idealization is close\" rests on a confounded comparison; the correct value is 0.3750.\n\n2. **Scope caveat missing** (`bench/apex_limits.py` lines 74-76 and `SCOPE`, lines 111-115). The text says no single policy attains 72 ceilings together. It does not say that the rule attaining one cell's ceiling violates the 20-launch mean in sibling benchmark cells of the same panel design (25 to 28 launches in half_m for near_below-tuned rules). The bound charges only the cell's own budget and, for the thinned null, the margin cell's. That follows the brief, but a reader will take the ceiling as attainable under the full cost requirement.\n\n3. **`descend` is fragile on non-smooth duals** (`bench/apex_limits.py` lines 297-338). L-BFGS-B stalled in my 2-task, 3-round exhaustive case with a null budget: bounds 0.7226, 0.6991, 0.7137, 0.7134 at steps 0.2, 0.05, 0.0125, 0.003125 against an optimum of 0.6921. The result is valid but 0.021 loose, and not monotone in the step. The unit test only requires `found <= best + 1e-3` on one lattice case (`tests/unit/apex_limits/test_limits.py` lines 326-329). On the 72 real cells the search is converged (my re-minimisation gains at most 3.3e-8), so no reported number is affected.\n\n4. **JSON content rule** (`bench/apex_limits.py` lines 604-613). The `method` block stores binary floats (`1e-07`, `1e-13`, `-20.0`, `12.0`). The brief asked for integers or rounded-decimal strings. They are constants, so this is harmless in practice.\n\n5. **Mixed first-order conventions in the report.** \"Halving the level costs 7 to 9 points\" is first order in log-level; the \"4.9 points from unspent level\" is linear in level and, by concavity, a lower estimate. Both are labelled indicative.\n\nChecked and found sound: no bet uses current-round data (no policy is simulated); the level per direction and size is correct (line 429); the pack is used only for registered cell definitions and comparison counts; kernel offsets, padding and tail handling in `kernel` and `backward` are correct; `lower` is a conservative Clopper-Pearson limit; `certify` rounds up after adding the allowance.",
 "missed": "1. **Sibling-cell budgets bind for the attaining rules, and a two-ratio recursion is cheap.** The mean must be at most 20 launches in every setting, including the half_m, near_below, near_above and margin cells of the same panel design. Simulated on `night_stress.draw` (20,000 campaigns per cell, 7 designs): near_below-tuned ceiling rules spend 25.4 to 27.7 mean launches in half_m in 6 designs. The proper per-cell limit adds a term `ch * l_t` with `l_t = prod P_half/P`. Its value function is jointly convex in (r, l), so the same mean-preserving split works with four-corner splits per task atom. It ran at about 4 s per evaluation at lattice 1/100 and about 80 s at 1/400, not the 10 to 60 CPU-minutes per design they estimated. Result for clinc/200/2/near_below at multipliers (6.4659, 0.0057661, 0.0012233):\n\n   | Lattice | Own budget only | With half_m budget |\n   |---|---:|---:|\n   | 1/100 | 0.176832 | 0.175240 |\n   | 1/200 | 0.174016 | 0.172599 |\n   | 1/400 | 0.172774 | 0.171449 |\n\n   The cost to an oracle is about 0.0013 to 0.0016, so the cell stays above K10 (0.165183, lower limit 0.160368). The other 71 cells were not computed. A module that charges all sibling budgets would make \"no cell flagged\" a statement under the full cost requirement.\n\n2. **Why the oracle pays so little, and what that suggests.** The null-versus-P ratio and the half_m-versus-P ratio are far from collinear: per-round correlation \u22120.545 (clinc/200/2) and \u22120.468 (oa-tool/100/2), with KL(P\u2016tilted) 0.0446 against KL(P\u2016thinned) 0.131 and KL(P\u2016half_m) 0.205. The oracle recognises half_m through which tasks lose, information the tilted-null ratio barely uses. In the collinear Gaussian model the same budget costs at least 1.8 points in this cell (0.1549, below K10's lower limit). My inference, not established: a policy that sees only an aggregate loss statistic is closer to the collinear case, so matching K10 at 200:2 near_below may hinge on task-level weighting.\n\n3. **K10 against the fixed-sample frontier.** The best 10-round one-look test against the tilted null (lattice estimate, upward) averages 0.2795 at the contract level, 0.3026 at 1/40, and 0.2589 with 9 rounds. K10 averages 0.2916 and slack 0.2602.\n   - K10's simultaneous lower limit exceeds the 10-round optimum in 39 of 72 cells at the contract level.\n   - It exceeds it in 21 cells even at 1/40 (16 of 28 PASS cells at 100 tasks, 5 of 20 at 200 tasks, 0 BLOCK cells). In those cells K10's false-PASS rate at the tilted null must exceed 1/40, a stronger statement than the thinned-margin table.\n   - On BLOCK cells K10 is conservative (100:2 near_above: 0.0776 against 0.1036).\n   - Example, clinc/200/2/near_below: 10 rounds at 1/72 gives 0.1035, at 1/40 gives 0.1538; K10 is 0.1652.\n   - Slack sits at about the 9-round fixed-sample optimum on average, and its point estimate beats the 10-round optimum in 7 of 20 PASS cells at 200 tasks. All contract-valid headroom over K10 comes from sequential stopping.\n\n4. **The attaining rule is a group-sequential likelihood-ratio rule, not a wealth-threshold rule.** Its final declaration threshold is wealth \u2265 lam: median 5.3 across cells, never above 16% of 1/alpha (6.3 against 72 in the tightest cell). Its level is controlled at one null and at its own stopping rule only. For scale, the log-optimal oracle e-process with a 1/alpha threshold and an optimal futility stop reaches the following (K10's and slack's rates are from the scored pack):\n\n   | Cell | Ceiling | Log-optimal threshold rule | K10 | slack |\n   |---|---:|---:|---:|---:|\n   | clinc/200/2/near_below | 0.172 | 0.006 | 0.165 | 0.090 |\n   | oa-tool/100/2/half_m | 0.307 | 0.081 | 0.188 | 0.185 |\n   | an-tool/200/3/near_above | 0.474 | 0.285 | 0.311 | 0.315 |\n\n   That rule is only one valid test and slack beats it by over-betting, so it is not a floor. The point is that the ceiling says little about what a \"wealth \u2265 40\" design can reach. A ceiling for the product-form class (common predictable stake, zero-sum shifts, threshold 40) is still missing and would be the decision-relevant limit.\n\n5. **Adaptive nulls.** The contract's null class lets the null law change predictably from round to round. A state-dependent choice between two boundary nulls lowers the bound by up to 8.5e-5 in four cells. This is immaterial here, but the claim that nothing lower than 7e-6 exists covers i.i.d. product nulls only."
}
```
