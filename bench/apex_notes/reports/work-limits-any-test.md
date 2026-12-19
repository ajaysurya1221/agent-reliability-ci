# Apex limits: oracle ceilings for the 72 taskwise no-swap alternatives

## Outcome

- **No cell is provably unwinnable.** In all 72 cells the ceiling is above K10's simultaneous lower limit, and above K10's point estimate.
- **The ceilings are far above both methods on average.** Mean ceiling 0.3755, K10 0.2916, slack 0.2602.
- **The tightest cell is clinc/200/2/near_below.** Ceiling 0.172165, K10 0.165183 (lower limit 0.160368), slack 0.089517.
- **The tilted null gives the smaller bound in 72 of 72 cells.** The benchmark's own margin cell (thinned null) is weak: mean bound 0.5794.
- **The ceiling is an oracle bound.** It lets the test know the exact alternative and respect a single null. It shows where K10 cannot be matched; it does not show that K10 can be matched.

## Files (only these three; nothing else touched, no git state change)

- `/home/user/agent-reliability-ci/bench/apex_limits.py` (642 lines)
- `/home/user/agent-reliability-ci/bench/apex_limits.json` (sha256 `3dd60cea…f6cdf… ` → full: `3dd60cea770f52a0e5027527f17eef33e45d3c27a254c556835d8cbfeb835e85`)
- `/home/user/agent-reliability-ci/tests/unit/apex_limits/test_limits.py` (17 tests)

`ruff format`, `ruff check` and `basedpyright` (strict) are clean on both Python files. `FROZEN.sha256` verifies with no mismatch.

## Reproduce

```
cd /home/user/agent-reliability-ci
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
.venv/validator/bin/python -B -m bench.apex_limits --out NEW.json                    # 5m43s CPU, single process
.venv/validator/bin/python -B -m bench.apex_limits --check bench/apex_limits.json    # 37 s
.venv/validator/bin/python -B -m pytest tests/unit/apex_limits -q -p no:cacheprovider
```

- Test run, last line: `.................  [100%]` (17 passed, about 5 s).
- Main `.venv` without NumPy: 4 passed, 13 skipped cleanly.
- `--check` prints `72 cells reproduce from their recorded multipliers`.
- Two independent full runs gave identical bounds and multipliers in 72 of 72 rows.
- `--out` refuses to overwrite an existing file.

## What I built

For each cell, the module computes the bound you specified: `power <= lam*alpha + 9.5*cp + 9.5*cq + W_0(1)` with the backward recursion over 20 rounds, against two nulls.

- **thinned**: the same panel thinned at the margin (the benchmark's `uniform_m` cell), with and without its own `E_Q[T] <= 9.5` budget.
- **tilted**: the product law from `bench.margin_information.witness`, with `cq = 0`.

Laws are checked exactly (in `Fraction`) against the scored pack's registered thinning, loss and target before use.

**Rigor, with one deviation from your brief.** I did not use linear interpolation in r.
- Each per-task ratio is split between its two neighbours on the lattice `exp(step*Z)` with its mean preserved.
- The one-round ratio and r then live on the same lattice, so the recursion is exact for the split chain and needs no interpolation.
- The split chain's value dominates the true one by conditional Jensen and induction, using only convexity of the true W.
- Grid ends and both tails of the one-round law are replaced upward (1 below the grid, top value above, lower tail valued at 1, upper tail moved down).
- Floating point is not interval-controlled; each round adds 1e-13 and each reported value adds 1e-7 before rounding up at six decimals.

**Search and certificate.**
- L-BFGS-B with exact subgradients from a forward pass, on lattice step 1/250, polished at 1/1000.
- Multipliers are rounded to five significant digits and recorded in the JSON.
- Each reported bound is one evaluation at those multipliers at step 1/4000, so it can be checked without trusting the search.

**JSON content.** Per cell:
- four bounds (min, thinned, thinned without null budget, tilted) with multipliers;
- the same at alpha = 1/40 for the 200-task cells;
- slack and K10 hits and rates, K10's Clopper-Pearson lower limit (family error 5% over 72), and the flag;
- a `margin` block I added: the same call's rate in the thinned margin cell.

Summaries are given for all cells and by design, shape, design×shape and source. All values are integers or six-decimal strings.

**Cell count.** 42 of the 72 cells are 100-task (14 panel designs) and 30 are 200-task (10 panel designs).

## Results

Means over panel designs; ceiling = min of the two nulls (tilted everywhere). Differences are in percentage points.

| Design | Shape | Cells | Ceiling | slack | K10 | Ceiling − K10 | Ceiling − slack | Ceiling at 1/40 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 100:2 | half_m | 7 | 0.4548 | 0.3076 | 0.3382 | +11.7 | +14.7 | n/a |
| 100:2 | near_below | 7 | 0.1631 | 0.0830 | 0.1147 | +4.8 | +8.0 | n/a |
| 100:2 | near_above | 7 | 0.1498 | 0.0779 | 0.0776 | +7.2 | +7.2 | n/a |
| 100:3 | half_m | 7 | 0.6937 | 0.5175 | 0.5528 | +14.1 | +17.6 | n/a |
| 100:3 | near_below | 7 | 0.2520 | 0.1418 | 0.1772 | +7.5 | +11.0 | n/a |
| 100:3 | near_above | 7 | 0.2275 | 0.1344 | 0.1204 | +10.7 | +9.3 | n/a |
| 200:2 | half_m | 5 | 0.6559 | 0.4929 | 0.5798 | +7.6 | +16.3 | 0.7290 |
| 200:2 | near_below | 5 | 0.2117 | 0.1109 | 0.1872 | +2.5 | +10.1 | 0.2737 |
| 200:2 | near_above | 5 | 0.2238 | 0.1324 | 0.1382 | +8.6 | +9.1 | 0.2478 |
| 200:3 | half_m | 5 | 0.8963 | 0.7823 | 0.8231 | +7.3 | +11.4 | 0.9445 |
| 200:3 | near_below | 5 | 0.3501 | 0.2284 | 0.3071 | +4.3 | +12.2 | 0.4242 |
| 200:3 | near_above | 5 | 0.3523 | 0.2331 | 0.2305 | +12.2 | +11.9 | 0.3808 |

| Group | Cells | Ceiling | slack | K10 | Flagged | Ceiling at 1/40 |
|---|---:|---:|---:|---:|---:|---:|
| All | 72 | 0.3755 | 0.2602 | 0.2916 | 0 | n/a |
| 100:2 | 21 | 0.2559 | 0.1562 | 0.1768 | 0 | n/a |
| 100:3 | 21 | 0.3911 | 0.2646 | 0.2835 | 0 | n/a |
| 200:2 | 15 | 0.3638 | 0.2454 | 0.3017 | 0 | 0.4168 |
| 200:3 | 15 | 0.5329 | 0.4146 | 0.4535 | 0 | 0.5832 |
| half_m | 24 | 0.6584 | 0.5063 | 0.5521 | 0 | n/a |
| near_below | 24 | 0.2381 | 0.1363 | 0.1881 | 0 | n/a |
| near_above | 24 | 0.2301 | 0.1381 | 0.1346 | 0 | n/a |

- **K10 against the ceiling.** K10's point estimate is above the ceiling in 0 cells. K10 averages 72% of the ceiling (max 97%); slack averages 63% (max 96%).
- **Second-closest cell.** oa-tool-from201/200/2/near_below: ceiling 0.141369, K10 0.130550 (lower limit 0.126188), slack 0.069333.
- **Null budget.** The thinned null's own budget binds (`cq > 0`) in 17 half_m cells only and moves the thinned bound by at most a few thousandths.
- **Cost of the 1/72 PASS bound at 200 tasks.** In ceiling terms it costs 6.2 points (200:2) and 7.4 points (200:3) on near_below. The 1/50 BLOCK bound costs 2.4 and 2.9 points on near_above.

**K10 is measurably outside the contract at the margin.** Rates of the same call in the thinned margin cell, per panel design:

| Tasks | Call | Contract alpha | K10 rate (min / mean / max) | K10 lower limit above alpha | slack rate (mean) |
|---|---|---:|---|---:|---:|
| 100 | PASS | 2.50% | 2.12 / 2.67 / 3.24% | 7 of 14 | 1.41% |
| 100 | BLOCK | 2.50% | 1.17 / 1.78 / 2.32% | 0 of 14 | 1.27% |
| 200 | PASS | 1.39% | 2.20 / 2.62 / 2.97% | 10 of 10 | 0.83% |
| 200 | BLOCK | 2.00% | 1.52 / 1.91 / 2.27% | 3 of 10 | 1.11% |

Counted by row, K10's lower limit exceeds alpha in 37 of 72 (point estimate in 42). slack spends about 56% of its allowed level at the thinned margin.

**Shadow prices from the recorded multipliers (tilted null).**
- `lam*alpha` averages 0.127 (half_m), 0.104 (near_below) and 0.105 (near_above). To first order, halving the level spent costs 7 to 9 points of ceiling.
- `cp` averages 0.032, 0.011 and 0.010 per round of mean budget.
- An indicative first-order split of the 11.5-point gap between ceiling and slack:
  - about 1.7 points from mean budget unused in these cells (17.42 launches against 20);
  - about 4.9 points from level unspent at the thinned margin;
  - about 4.9 points remaining.
- The level term is only indicative: slack's error is measured at the thinned margin, not at the tilted null. The budget term is not waste as such, because the binding cost setting is elsewhere.

## Validation

- **Exhaustive optimum.** On a tiny lattice case (3 outcomes, 4 rounds) a linear program over all randomized history-dependent rules gives the optimum. The dual at the program's own multipliers matches it to 4e-13, including cases where the null budget binds.
- **Off-lattice cases.** The bound stays above the exhaustive optimum and increases with nested lattice steps (8 random cases).
- **Neyman-Pearson.** With `c = 0` the bound equals the exact randomized binomial NP power to 1e-10 at the threshold multiplier, and is larger at any other `lam`.
- **Other tests.** Mean preservation of the split and of the one-round law; convex-order dominance against enumeration; monotone and convex W for every round; tails and grid ends err upward; the subgradient is a tangent from below; Clopper-Pearson against exact rational tails; the exact task law against `night_stress.draw` on a synthetic panel; receipt coherence; two rows recomputed from recorded multipliers.
- **Search quality (scratch).** A feasible mixture of lattice rules attains the dual within 1.9e-7 in 138 of 144 (cell, null) problems. The other 6 are ceilings of 0.9997 or more where my candidate set found no feasible mixture.
- **Lattice inflation.** About 3e-6 at step 1/4000, estimated by halving the step, not certified.
- **Attainment on the benchmark generator (scratch, fresh streams under `apex-limits/1/oracle-check`).** Running the oracle likelihood-ratio rule on `night_stress.draw`:

| Cell, null | Ceiling (step 1/1000) | Simulated rate | Draws |
|---|---:|---:|---:|
| clinc/200/2/near_below, tilted | 0.17220 | 0.17201 ± 0.00077 | 240,000 |
| oa-tool-from201/200/2/near_below, tilted | 0.14143 | 0.14079 ± 0.00100 | 120,000 |
| oa-tool/100/2/half_m, tilted | 0.30653 | 0.30697 ± 0.00188 | 60,000 |
| oa-tool/100/2/half_m, thinned | 0.80124 | 0.79938 ± 0.00163 | 60,000 |
| an-tool/200/3/near_above, tilted | 0.47443 | 0.47770 ± 0.00204 | 60,000 |

  - A first 60,000-draw run on clinc/200/2/near_below gave 0.16892 ± 0.00153, 2.1 standard errors low; the 240,000-draw rerun on a fresh stream is the row above.
  - Under direct draws of the oa-tool/100/2 margin cell, the thinned rule declared at 0.02533 ± 0.00064 (alpha 0.025) with mean rounds 5.107 (predicted 5.110).
  - So the ceilings are tight for their (P, Q) pair, and the laws match the generator.

## Exploration beyond the brief (scratch only, not in the repo)

- **Other product nulls.** A one-parameter family of per-task tilts never lowered the ceiling by more than 7e-6 on four cells, including the two closest. The KL projection is effectively least favourable among those tried.
- **Gaussian-shift idealization of one policy for all three alternatives.** This is an estimate, not a bound. One policy faces 0.5m, 0.75m and 1.25m with the per-round information taken from the exact tilted-null relative entropy.
  - The single-alternative Gaussian oracle averages 0.3690 against the exact 0.3755, so the idealization is close.
  - The joint optimum averages 0.3574, only about 1.2 points below the single-alternative mean.
  - By design: 0.2428 (100:2), 0.3705 (100:3), 0.3448 (200:2), 0.5120 (200:3), against K10's 0.1768, 0.2835, 0.3017, 0.4535.
  - By shape the joint rule reaches 0.635 / 0.218 / 0.219 against K10's 0.552 / 0.188 / 0.135.
  - It reaches only parity with K10 on 200:2 near_below (0.190 against 0.187).
  - A finer grid changed these by at most 1e-4.
  - Reading: not knowing which alternative holds costs little. The idealized rule knows the least-favourable direction and the variance, which a real policy must learn.

Scratch scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/limits/`:
- `/tmp/claude-0/s/647859284058/scratchpad/limits/oracle_sim.py` and `/tmp/claude-0/s/647859284058/scratchpad/limits/oracle_sim2.py`
- `/tmp/claude-0/s/647859284058/scratchpad/limits/gap.py`
- `/tmp/claude-0/s/647859284058/scratchpad/limits/nulls.py`
- `/tmp/claude-0/s/647859284058/scratchpad/limits/gauss_joint.py`, with `/tmp/claude-0/s/647859284058/scratchpad/limits/gauss_joint.json` and `/tmp/claude-0/s/647859284058/scratchpad/limits/gauss_joint_fine.json`

## Limitations and what I could not do

1. **Oracle, one alternative at a time.** I did not compute a rigorous joint ceiling for one policy across several alternatives.
   - It needs a recursion on at least two likelihood ratios.
   - I estimate 10 to 60 CPU-minutes per panel design at a lattice coarse enough to cost 0.4 to 0.8 points of tightness.
   - The Gaussian estimate above is the only substitute.
2. **Scope.** Only the 72 taskwise no-swap cells. Swap cells would need the swapped per-task laws. The mixture and whole-round layouts are outside the contract's independence assumption, so the contract gives no level constraint there.
3. **Budget constraint used.** `E[T] <= 9.5` exactly. The selection rule's 19.75 and the confidence-bound form of the cost check are stricter, so the ceilings are slightly generous.
4. **Floating point.** Not enclosed by interval arithmetic; I rely on the 1e-7 allowance against errors I measured near 1e-13.
5. **Platform stability.** A fresh search on another platform could round a multiplier differently and move a bound in the sixth decimal. `--check` is the platform-stable verification. K10's lower limits use SciPy's beta quantile, floored and re-verified with the binomial tail.
6. **Flags carry Monte Carlo error.** "Provably unwinnable" would hold only up to the 5% family error of K10's estimate. No cell was flagged, so this did not arise.
7. **Tightness is evidenced, not proven.** The simulations and the mixture check show the ceilings are attained; a rigorous lower bound on the true optimum was not built.

## Risks

- A reader may take "ceiling above K10" as attainable headroom. It is not; the module docstring and the JSON `scope` field say so.
- The Gaussian joint numbers and the first-order split are estimates and should not be cited as limits.
- The comparison columns come from `bench/slack_scored.json.gz` (hash-pinned, read only). Nothing was tuned on it.
