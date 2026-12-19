# How far can ARCI be pushed near the margin? Limits and attainable trade-offs

**Research only.** This report belongs to the [Apex program](APEX_PROTOCOL.md), which
continues from the [near-margin result](SLACK_RESULTS.md) at commit `72b36803`. It changes
no public command, version or default. Six work items were each done by one agent and then
attacked by a second. Their unedited reports are in
[the working notes](apex_notes/README.md). Where the second agent corrected the first,
this report gives the corrected version and says so.
The companion [independent review](APEX_REVIEW.md) covers the previous study itself.

Every statement carries one of these labels.

- **[A]** Reproduced from the previous study's [scored pack](slack_scored.json.gz) or from
  a stored receipt. Phase 0 re-analysed the pack with all integer counts equal
  ([project memory](TUNED_LTM.md)).
- **[B]** New calculation or measurement on review or limits streams, replicated by a
  second agent with separate code. **[B1]** marks a figure produced once, by the checking
  agent, and not checked a second time.
- **[C]** Tuning-stream prototype measurement. **Not evidence.**

Rates are percent of campaigns with the correct verdict. Gaps are percentage points, ARCI
minus K10 unless stated. "±" is one standard error. Section 2 defines the terms.

## 1. Summary

The table covers the 72 near-margin alternatives without swaps on independent task draws,
each with equal weight: all cells, the four designs (tasks:margin) and the three loss
levels as multiples of the margin m.

| Correct, % | Kind | All 72 | 100:2 | 100:3 | 200:2 | 200:3 | 0.5m | 0.75m | 1.25m |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ceiling for any valid test | proof, upper bound [B] | 37.55 | 25.59 | 39.11 | 36.38 | 53.29 | 65.84 | 23.81 | 23.01 |
| This kernel knowing the law | best found [B] | 32.24 | 21.05 | 33.49 | 30.84 | 47.55 | 59.70 | 19.09 | 17.92 |
| K10 | scored pack [A] | 29.16 | 17.68 | 28.35 | 30.17 | 45.35 | 55.21 | 18.81 | 13.46 |
| `slack_stop` | scored pack [A] | 26.02 | 15.62 | 26.46 | 24.54 | 41.46 | 50.63 | 13.63 | 13.81 |
| Cells | | 72 | 21 | 21 | 15 | 15 | 24 | 24 | 24 |

The ceiling has no sampling error; it is rounded up and its lattice inflates it by about
0.0004 points. An independent bracket on the kernel line's 72-cell mean is 32.04 to 32.45.
K10 and `slack_stop` use 60,000 campaigns per cell: about 0.2 points of standard error per
cell and at most 0.06 points on any mean shown.

What is and is not possible:

1. **Proof [B].** No test that keeps ARCI's error contract and a mean of 20 launches in
   the cell can beat the ceiling in any of the 72 cells. The ceiling is above K10 in every
   cell, by 8.39 points on average and by 0.70 points in the tightest. No cell and no
   program target is ruled out by a proven bound.
2. **The ceiling is not a design target [B1].** It grants one rule per cell and tells
   that rule the cell's law. The rule that attains it breaks the 20-launch mean in
   neighbouring cells and is not a wealth-threshold rule.
3. **Best found [B].** ARCI's betting kernel, told the cell's law, reaches 32.24%: 3.08
   points above K10 and 6.22 above `slack_stop`, which is below it in all 72 cells. No
   policy has this knowledge. The 6.22 points limit, as far as the search shows, what
   better control could add inside this kernel. They are not an attainable gain.
4. **Bound for one bet family, best found for the rest [B].** At 200 tasks and a loss of
   0.75m, K10 is above the kernel's upper bound in 10 of 10 cells, by 2.15 points (200:2)
   and 1.73 points (200:3) on average. K10's simultaneous lower limit is above it in 9
   of 10; in the tenth the margin is 0.012 points. Parity with K10 there is excluded for
   this kernel under the 1/72 bound with a deterministic verdict, as far as the search
   shows.
5. **K10 is not held to the contract [A][B].** By its simultaneous lower limit, its
   false-PASS rate at the exact margin is above ARCI's bound in all ten 200-task panel
   designs and in 7 of 14 at 100 tasks. Against a K10 held to 2.5% at the exact margin,
   the 72-cell gap of −3.1 points lies between −2.5 and −0.8. Against a K10 run at the
   1/72 and 1/50 normal quantiles, the 200-task gap of −4.8 becomes +0.55. None of these
   comparators is a valid procedure.
6. **Tuning-stream indication [C].** A policy that must learn the law has recovered little
   of the 6.22 points. The one configuration re-priced until all 1,084 settings were
   under budget (R4) gained 0.86 ± 0.02 points without swaps, lost 1.11 ± 0.02 on
   historical settings and put at least 7 of them more than one point below K10. Table
   stakes and a mixture kernel gained little or nothing. Round-sum variance did worse
   than the variant it replaced. A lighter variance prior lost a point.

Statement 1 is a proof, computed numerically and recomputed independently in all 72
cells. The upper bound in statement 4 is a dual bound from the checking agent's code; the
receipt holds its own bracket for 2 of the 10 cells, and it agrees. Neither calculation
encloses floating point in intervals. Statements 3 and 4 are otherwise best-found values
with independent brackets. Statement 6 is an indication only. Separately, on some laws
just outside the benchmark family `slack_stop` averages 21 to 30 launches (section 7)
[B][B1].

## 2. Scope and definitions

- **Benchmark.** The previous study scored 1,084 settings ("cells"). Of these, 432 are
  near-margin alternatives: 24 panel designs × 3 loss levels, with and without balanced
  swaps, in three layouts. A *panel design* is a panel of recorded task pairs at 100 or
  200 tasks with a margin m of 2 or 3 points: 14 at 100 tasks, 10 at 200. A *design* is
  the pair tasks:margin, for example 200:2.
- **Loss levels.** Every candidate pass is removed independently with a fixed probability
  ("thinning") so that the mean loss is 0.5m, 0.75m or 1.25m. The receipts call these
  `half_m`, `near_below` and `near_above`. PASS is correct below m and BLOCK above it.
- **No-swap cell.** A balanced swap makes k = 2mn tasks that always passed fail and k
  tasks that never passed pass (m as a fraction, n tasks). The changes cancel in the
  mean. A no-swap cell has thinning only. K10 led by 2.99 points on the 216 no-swap
  alternatives; ARCI led by 9.95 on the 216 with swaps [A].
- **Taskwise layout.** Each task draws its pair independently in every round. The other
  two layouts share one historical round across tasks, with probability 1/2 or always.
- **Exact-margin cell.** The same panel thinned to a mean loss of exactly m. Neither
  verdict is correct there, so each verdict's rate is a false-decision rate.
- **Contract.** The
  [conditional guarantee](SLACK_PROTOCOL.md#exact-evidence-and-retirement) bounds each
  false-decision rate when task differences are independent across tasks given the past
  and the mean loss is on the null side in every round. The bound is 1/40 per direction
  at 100 tasks. At 200 tasks it is 1/72 for PASS and 1/50 for BLOCK (the *200-task
  bounds*), from initial capitals of 5/9 and 4/5 against a threshold of 40.
- **Why these 72 cells.** Only the taskwise layout meets the independence condition. In
  the shared-round layouts the contract implies no error level, so no ceiling can be
  stated against it. Taskwise cells with swaps do have a contract level but were outside
  the brief: the deficit under study is without swaps. That leaves 24 panel designs × 3
  loss levels: 42 cells at 100 tasks and 30 at 200.
- **Budget and cap.** One discovery launch, then two launches per paired round, at most 20
  rounds (41 launches). The mean must be at most 20 launches in every setting, which is
  9.5 rounds. Both limit studies impose a mean of at most 9.5 rounds in the cell. The
  selection rule's 19.75 is stricter, so the limits are slightly generous.
- **K10.** The agentstats 0.14.0 gate with ten runs per arm and one look. It always spends
  20 launches and uses a 95% two-sided interval, nominally 2.5% per direction at every
  task count. It is not held to ARCI's contract.
- **Kernel.** ARCI's bet. For direction s (+1 PASS, −1 BLOCK) a round multiplies wealth
  by the product over tasks of `1 + s (a/64) (D_i + m − u_i) / (1 − s m)`. D_i is the
  task's paired difference, a is one integer stake from 1 to 63 per direction, and the
  shifts u_i sum to zero. Both are fixed before the round. Each factor is at least 1/64.
  A verdict needs wealth of at least 40
  ([proof](NIGHT_PROTOCOL.md#conditional-guarantee)).
- **Forecaster; retirement; looks.** The forecaster is the part of a policy that sets
  the shifts from completed rounds. `slack_stop` may also stop without a verdict
  ("retire", a futility stop) after rounds 2, 3, 4, 5, 7, 9, 12 and 16, its *looks*.
- **Committed coin; 1/40 sensitivity.** The protocol's two labelled secondaries. With the
  coin, PASS is declared at the stop when PASS wealth is at least 40U, and BLOCK when
  BLOCK wealth is at least 40(1 − U), for one uniform U fixed before the campaign. It is
  scored as expected credit min(1, wealth/40) and keeps each bound. The 1/40 sensitivity
  sets both initial capitals to one at 200 tasks.
- **Knowing the law.** The optimiser is given the exact per-task outcome probabilities of
  one cell, and so also the loss level, and is optimised for that cell alone. A real
  policy must learn these from completed rounds and use one rule in every cell of a
  design.
- **Supported.** A count of cells where K10 is ahead is "supported" where K10's one-sided
  95% Clopper-Pearson lower limit, simultaneous over the 72 cells, is also ahead.

## 3. Ceiling for any valid test

Source: [module](apex_limits.py), [receipt](apex_limits.json),
[work](apex_notes/reports/work-limits-any-test.md) and
[check](apex_notes/reports/verify-limits-any-test.md) reports. All [B] unless marked.

**Method.** Seen only through "declares the correct direction", a policy is a stopping
time T of at most 20 rounds and an event A known at T. It may use the whole history, both
labels of every pair and private randomness. The contract requires Q(A) ≤ α under every
null law Q with independent tasks and mean loss m. The budget requires a mean of at most
9.5 rounds under the cell's law P. Let ρ be the one-round likelihood ratio of Q to P and
r_t the product of the first t of them. For any multipliers λ, c_P, c_Q ≥ 0:

    P(A) ≤ λ α + 9.5 c_P + 9.5 c_Q + W_0(1)
    W_20(r) = max(0, 1 − λ r)
    W_t(r)  = max(W_20(r), E_P[W_{t+1}(r ρ)] − c_P − c_Q r)

λ prices the error level, c_P the mean rounds under P and c_Q the mean rounds under Q.
W_0(1) is the value of an optimal stopping problem. Rounds are independent, so r_t is a
sufficient state and neither history nor randomisation can beat it. Every choice of
multipliers gives a valid bound. A poor search loses tightness and nothing else.

**Two null laws.** The *thinned* null is the benchmark's own exact-margin cell. It is a
benchmark setting, so the budget applies under it too (c_Q). The *tilted* null is the
product law with mean loss m that is closest to P in relative entropy. It is not a
benchmark setting and carries no budget. A valid test must hold its level under both, so
both bounds hold and the smaller is reported. The tilted null is smaller in 72 of 72
cells. The thinned bound averages 57.94% against 37.55%.

**Why discretisation errs upward.** Each W_t is convex and nonincreasing. Each per-task
ratio is split between its two neighbours on a lattice with its mean unchanged, which by
Jensen's inequality can only raise the value. Grid ends and tails are replaced by larger
values. Floating point is not enclosed by intervals; instead each round adds 1e-13 and
each reported value adds 1e-7 before it is rounded up at six decimals.

**Results by design and loss level.** Means over panel designs, in percent. The kernel
columns belong to section 4. "K10 above kernel" counts cells, supported count in brackets.

| Design | Loss | Cells | Ceiling | Kernel | K10 [A] | `slack_stop` [A] | K10 above kernel | Kernel with coin | Ceiling at 1/40 | Kernel at 1/40 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100:2 | 0.5m | 7 | 45.48 | 39.24 | 33.82 | 30.76 | 0 | 41.09 | – | – |
| 100:2 | 0.75m | 7 | 16.31 | 12.73 | 11.47 | 8.30 | 1 (0) | 14.68 | – | – |
| 100:2 | 1.25m | 7 | 14.98 | 11.19 | 7.76 | 7.79 | 0 | 13.21 | – | – |
| 100:3 | 0.5m | 7 | 69.37 | 62.67 | 55.28 | 51.75 | 0 | 64.08 | – | – |
| 100:3 | 0.75m | 7 | 25.20 | 20.27 | 17.72 | 14.18 | 0 | 22.47 | – | – |
| 100:3 | 1.25m | 7 | 22.75 | 17.53 | 12.04 | 13.44 | 0 | 19.85 | – | – |
| 200:2 | 0.5m | 5 | 65.59 | 58.78 | 57.98 | 49.29 | 2 (2) | 60.29 | 72.90 | 66.73 |
| 200:2 | 0.75m | 5 | 21.17 | 16.53 | 18.72 | 11.09 | 5 (5) | 18.71 | 27.37 | 22.07 |
| 200:2 | 1.25m | 5 | 22.38 | 17.21 | 13.82 | 13.24 | 0 | 19.54 | 24.78 | 19.32 |
| 200:3 | 0.5m | 5 | 89.63 | 85.14 | 82.31 | 78.22 | 0 | 85.93 | 94.45 | 90.48 |
| 200:3 | 0.75m | 5 | 35.01 | 28.93 | 30.71 | 22.84 | 5 (4) | 31.12 | 42.42 | 35.92 |
| 200:3 | 1.25m | 5 | 35.23 | 28.57 | 23.05 | 23.31 | 0 | 30.92 | 38.08 | 31.22 |

- **No cell is flagged.** A cell is flagged when K10's simultaneous lower limit exceeds
  the ceiling. K10's estimate and that limit are below the ceiling in all 72 cells. K10
  averages 72% of the ceiling (at most 97%) and `slack_stop` 63% (at most 96%).
- **Tightest cell,** clinc/200/2/0.75m: ceiling 17.22%, K10 16.52% (lower limit 16.04%),
  `slack_stop` 8.95%.
- **Price of the 200-task bounds.** At 1/40 the ceiling on the 30 cells at 200 tasks rises
  from 44.84% to 50.00%. The 1/72 PASS bound costs 6.2 points (200:2) and 7.4 points
  (200:3) at 0.75m. The 1/50 BLOCK bound costs 2.4 and 2.9 points at 1.25m.
- **K10 is outside the class the ceiling covers [A].** Rates of the same verdict in the
  thinned exact-margin cell, per panel design:

| Tasks | Verdict | Contract bound | K10 false rate, min / mean / max | K10 lower limit above bound | `slack_stop` mean |
|---|---|---:|---|---:|---:|
| 100 | PASS | 2.50% | 2.12 / 2.67 / 3.24% | 7 of 14 | 1.42% |
| 100 | BLOCK | 2.50% | 1.17 / 1.78 / 2.32% | 0 of 14 | 1.27% |
| 200 | PASS | 1.39% | 2.20 / 2.62 / 2.97% | 10 of 10 | 0.83% |
| 200 | BLOCK | 2.00% | 1.52 / 1.91 / 2.27% | 3 of 10 | 1.11% |

  Over the 72 rows K10's lower limit exceeds the bound in 37 and its estimate in 42. The
  200-task PASS row follows by construction: K10's nominal 2.5% is above 1.39%.
  `slack_stop` spends about 56% of its allowed level at the thinned margin. Its 100-task
  PASS mean is 1.415%, printed as 1.41% in the first report.

**How it was checked.**

- *Laws.* The checking agent rebuilt P and the thinned null from the raw panels: exact
  rational equality in 72 of 72 cells. Its own tilted null agrees to 1.4e-8.
- *All 306 bounds.* The 72 cells × 3 null variants, plus 30 × 3 at 1/40, were re-evaluated
  with separate code at the stored multipliers. Stored minus recomputed lies between
  −9.4e-7 and +1.1e-6; on the same grid ends the values agree to 1e-9.
- *Search and lattice.* An independent re-minimisation gained at most 3.3e-8 in any cell.
  Nested lattices put the inflation at about 3.7e-6 in the tightest cell. A bracket there
  that does not use convexity, [17.19%, 17.24%], contains 17.22%.
- *Exhaustive small cases.* A linear program over all randomised history-dependent rules
  gives the true optimum. The first agent's case (3 outcomes, 4 rounds) matched the bound
  to 4e-13. The checker's cases (2 tasks, 3 rounds, 10 random laws, 4 lattice steps, 20
  multipliers each) never put the bound below the optimum; the smallest margin was 3.8e-6.
- *Simulated attainment.* The attaining rule was run on fresh draws of the benchmark
  generator. In the tightest cell, 240,000 campaigns gave 17.22 ± 0.08% against the bound
  of 17.22%, at 20.02 mean launches. Its false rate is 1.390 ± 0.007% by likelihood
  weights and 1.42 ± 0.03% on 120,000 direct draws of the null, against the 1.389%
  allowed. Three further cell-and-null pairs gave 47.58 ± 0.13% against 47.44% (160,000
  campaigns; 1.1 standard errors above, read as noise), 30.68 ± 0.15% against 30.65% and
  79.91 ± 0.13% against 80.12% (100,000 each, counts from the checker's logs under
  `verify-limits-any-test/` in the archive). The ceilings are tight for their pair of
  laws.
- *Receipt.* A full rerun produced a byte-identical file. `--check` passes. 17 tests pass.

**Corrections and caveats added by the check.**

1. **The attaining rules break the cost requirement in sibling cells [B1].** The rule
   that attains a 0.75m ceiling spends 25.4 to 27.7 mean launches in the 0.5m cell of the
   same panel design, in 6 of 7 designs simulated (20,000 campaigns per cell). The 0.5m
   rule for an-tool/200/3 spends 37.0 to 37.5 launches in the other three cells of that
   design. Rules tuned to 1.25m stay under 20. Charging the 0.5m budget as well, by an
   exact recursion on two ratios, lowers the tightest cell's bound by about 0.13 points,
   to at most 17.15% on a coarser lattice, still above K10's 16.52%. The other 71 cells
   were not recomputed, so "no cell flagged" is proven under each cell's own budget only.
2. **The attaining rule is not a wealth-threshold rule [B1].** It declares when the
   likelihood-ratio wealth reaches λ. The median λ is 5.3, and λ is never above 16% of
   1/α (6.3 against 72 in the tightest cell). Its level is controlled at one null and at
   its own stopping rule only. A log-optimal rule that must reach 1/α, with an optimal
   futility stop, attains 0.6% in the tightest cell against the ceiling's 17.2%, and 8.1%
   against 30.7% and 28.5% against 47.4% in two others. `slack_stop` beats that rule in
   each, so it is not a floor either. The ceiling says little about what a "wealth of at
   least 40" design can reach. A ceiling for that class was not built.
3. **K10 sits at or beyond the best fixed-sample test [B1].** The best one-look test on
   10 rounds at the contract level against the tilted null averages 27.95% (25.89% on 9
   rounds, 30.26% at 1/40). K10 averages 29.16%. K10's simultaneous lower limit exceeds
   the 10-round optimum in 39 of 72 cells: 16 of 28 PASS cells at 100 tasks, all 20 PASS
   cells at 200 tasks and 3 of 10 BLOCK cells at 200 tasks. It does so in 21 cells even
   at 1/40: 16 of 28 PASS cells at 100 tasks, 5 of 20 at 200 tasks and no BLOCK cell. In
   those 21 cells K10's false-PASS rate under the tilted null must exceed 1/40. On BLOCK
   cells at 100 tasks K10 is conservative (100:2: 7.76% against an optimum of 10.36%).
   All contract-valid headroom over K10 therefore comes from sequential stopping. These
   are lattice estimates. The split of the 39 was recomputed for this report from the
   checker's stored output, `verify-limits-any-test/fixed10.json` in the archive.
4. **Gaussian idealisation, corrected.** The first report said a Gaussian model of one
   policy facing all three loss levels was close to the exact model (single-alternative
   mean 36.90% against 37.55%) and that the joint optimum was about 1.2 points lower. The
   check found that the "single" runs kept all three budgets and had not converged. A
   true single-budget Gaussian calculation averages 37.50%, so the joint value of 35.74%
   is about 1.8 points lower, not 1.2. Nor is the model a close estimate of exact joint
   limits: in the tightest cell it gives 15.49%, below K10's lower limit, where the exact
   two-ratio recursion gives at most 17.15%. None of the joint Gaussian figures is
   independently checked, and none is used here as a limit.
5. **Other nulls.** The first report's statement that no other product null lowers a
   ceiling by more than 7e-6 is not independently checked. The checker's own estimate is
   that a null that changes with the state lowers it by 2.1e-5 to 8.5e-5 in four cells
   [B1]. That is immaterial: the smallest distance to K10's lower limit is 1.18 points.

## 4. This kernel knowing the law

Source: [module](apex_kernel.py), [receipt](apex_kernel.json),
[work](apex_notes/reports/work-limits-kernel.md) and
[check](apex_notes/reports/verify-limits-kernel.md) reports. All [B] unless marked.

**Method.** Write d = 32 log2(40 / wealth). Only the correct direction is followed. With
the law known and rounds independent, (round, d) is a sufficient state, so a dynamic
program over it is optimal inside a given family of bets. A price per round is raised
until the rule's mean is 9.5 rounds. The reported "level" is the value at a mean of
exactly 9.5 rounds, reached by one coin between the two rules that meet at that price.
The opposite direction, the error and baseline monitors and the cost of learning the law
are left out; each can only lower a figure. Nothing is simulated.

**Status of the numbers.** The receipt interpolates on a grid, so its levels are
estimates. The checker built bounds with separate code: a rule that rounds wealth down,
which real wealth can follow, and a dual that rounds it up. At grid step 1/8 the stored
level lies inside the bracket in 72 of 72 cells: mean lower bound 32.04%, level 32.24%,
upper bound 32.45%, widest bracket 0.53 points. At step 1/32 on the 24 cells at 0.75m the
three means are 19.04, 19.09 and 19.15%, and the widest bracket is 0.13 points. For the
single-stake family the upper ends are bounds. For families with shifts the figures are
best-found only: the shift vector was fixed, not searched, and no upper bound exists. The
checker also tied the law to the benchmark generator (identical per-task probabilities in
72 of 72 cells) and replayed its lower-bound rule on fresh generator draws in 5 cells.
Simulated minus exact power was −1.42, −0.04, +0.22, +1.42 and −2.28 standard errors. The
last cell is the one where the first agent had seen −2.7. Pooled over 8 million campaigns
it is −1.80 standard errors, 0.027 points low. The checker reads it as chance, with any
bias below 0.06 points.

**Variants, all 72 cells.** "K10 above" counts cells where K10's estimate exceeds the
figure, with the supported count in brackets.

| Variant | Mean, % | − K10 | − `slack_stop` | K10 above |
|---|---:|---:|---:|---:|
| One common stake, zero shifts (the kernel line of sections 1 and 3) | 32.24 | +3.08 | +6.22 | 13 (11) |
| With mean shifts taken from the known law | 32.29 | +3.13 | +6.27 | 13 (11) |
| With mixtures of a bet and cash | 32.24 | +3.08 | +6.22 | 13 (11) |
| Union of all bets searched | 32.30 | +3.14 | +6.28 | 13 (11) |
| Futility stops only at `slack_stop`'s eight looks | 32.02 | +2.86 | +6.00 | 13 (12) |
| Committed coin (labelled secondary) | 34.17 | +5.01 | +8.15 | 6 (5) |
| Equal cost: `slack_stop`'s own mean of 8.21 rounds | 30.55 | +1.39 | +4.53 | 23 (18) |
| Forced horizon, 9 / 10 rounds, no futility stop | 18.09 / 20.19 | −11.07 / −8.97 | −7.93 / −5.84 | 72 (72) / 72 (71) |
| Forced horizons mixed to a mean of 9.5 rounds | 21.12 | −8.04 | −4.91 | 70 (70) |
| No price: the 20-round cap alone (mean 37.0 launches) | 37.21 | +8.05 | +11.19 | 4 (2) |
| Initial wealth one at 200 tasks (30 cells, 1/40 sensitivity) | 44.29 | +6.53 | +11.29 | 0 (0) |

On 15 cells the checker bracketed 116 stored figures of the coin, look, equal-cost,
initial-wealth, forced 9 and 10 round and no-price variants; all 116 lie inside. The
72-cell means of the variants were recomputed from the receipt only, and the mixed forced
horizon was not bracketed separately. At 100 tasks the kernel is 4.26 points above K10,
and K10 is above it in 1 of 42 cells, unsupported. At 200 tasks it is 1.43 points above,
and K10 is above it in 12 of 30 cells, 11 supported.

**The hard spot: 200 tasks, loss 0.75m.** With the checker's bounds at step 1/32:

| Design | Upper bound − K10 | Level − K10 | Lower bound − K10 | `slack_stop` − K10 | Ceiling − K10 |
|---|---:|---:|---:|---:|---:|
| 200:2 at 0.75m | −2.15 | −2.19 | −2.24 | −7.63 | +2.46 |
| 200:3 at 0.75m | −1.73 | −1.78 | −1.84 | −7.86 | +4.30 |

- K10 exceeds the single-stake upper bound in 10 of 10 cells. In oa-tool/200/3 the margin
  is 0.012 points, well inside K10's sampling error. K10's simultaneous lower limit
  exceeds the bound in 9 of 10. The upper and lower bounds are the checker's. The receipt
  has its own bracket for the two an-tool cells; it agrees with the checker's to 1e-5.
- For the families with shifts there are only interpolated figures. Their largest gain
  anywhere is 0.30 points, far short of the gap.
- The committed coin brings the two gaps to −0.01 and +0.41. Initial wealth one brings
  them to +3.35 and +5.21 and puts the kernel above K10 in all 30 cells at 200 tasks.
- The any-test ceiling is above K10 here. The exclusion is for this kernel, not for every
  valid test.

**What the variants show.**

- *The bet family is saturated in no-swap cells.* Shifts taken from the known law add
  0.05 points on average (−0.06 to +0.30), mixtures with cash 0.0002 and the union of all
  bets 0.06. The checker confirmed shifts on 3 cells by paired simulation (+0.278 ±
  0.013, +0.018 ± 0.007, +0.035 ± 0.013 against stored +0.298, +0.009, +0.032) and a
  wider mixture family on 6 cells (at most +0.016 points). The 72-cell means with shifts
  and mixtures were not recomputed independently. The checker's explanation, derived and
  not computed: the likelihood ratio against the tilted null is itself a kernel bet with
  zero-sum shifts.
- *Futility stopping is worth about 11 points.* At the same mean of 9.5 rounds the kernel
  reaches 21.12% without it and 32.24% with it.
- *The look schedule is not the bottleneck.* Restricting futility stops to `slack_stop`'s
  looks costs 0.22 points on average (at most 0.39).
- *Budget and efficiency.* `slack_stop` averages 17.42 launches in these cells. At that
  cost the kernel knowing the law is 4.53 points above it. The other 1.69 of the 6.22
  points come from budget that `slack_stop` leaves unspent here. The setting that binds
  its budget is elsewhere, so that budget is not simply free.
- *Against the ceiling.* The kernel line is below the any-test ceiling in 72 of 72 cells,
  by 5.31 points on average and by at least 0.068 points (an-tool/200/3/0.5m).

**Corrections.** The first report said crossings are spread at 2.0 to 2.5% per round over
rounds 6 to 17. That holds for rounds 7 to 16; round 6 is 1.62% and round 17 is 1.92%.
Its headline uses the coin between two rules; a strictly deterministic rule averages
32.23%, and the difference reaches 0.50 points in one cell. Its receipt brackets 12 cells
only; the 72-cell bracket above is the checker's.

## 5. A policy that does not know the law

**Everything in this section is tuning-stream output [C]. None of it is evidence.**
Sources: [work](apex_notes/reports/work-prototype.md) and
[check](apex_notes/reports/verify-prototype.md) reports. The prototype is float-only
scratch code, archived under `proto/` in `apex_notes/scratch-src.tar.gz`. The check
confirmed, by an exact sequential replay that matched the fast path in 3,700 of 3,700
campaigns, that every bet and stop uses completed rounds only.

**Surrogate program.** An idealised model of one design: a known noise level v, a grid of
loss levels from 0 to 2m, no forecaster and no swaps. One policy faces every loss level
without knowing which holds, with stakes and stopping optimised jointly under a mean of
19.3 launches. Each direction is solved as its own program; the joint two-sided program
was not solved. The first report compared it with a 10-round z-test at 2.5% in every
design and concluded that anytime validity costs 3 to 10 points on the PASS side at 200
tasks. **The check corrected this.** ARCI's 200-task PASS bound is 1/72, not 2.5%. At the
matched level the ideal policy is at parity:

| 200 tasks, loss 0.75m | Surrogate policy | z-test at 1/72 | z-test at 2.5% (first report) |
|---|---:|---:|---:|
| 200:3, v = 0.025 | 46.7% | 46.8% | 56.4% |
| 200:2, v = 0.025 | 22.1% | 21.6% | 29.3% |
| 200:3, v = 0.06 | 21.6% | 20.3% | 27.7% |
| 200:2, v = 0.06 | 9.8% | 9.9% | 14.8% |

At a loss of 0.5m the same four rows read 95.4, 73.6, 74.4 and 38.7% for the surrogate
against 97.9, 73.5, 70.5 and 35.4% for the matched z-test: 2.5 points behind in the first
row, level in the second and 3.9 and 3.3 ahead in the last two. At 100 tasks, where 2.5%
is the matched level, the first report's table puts the surrogate within 1.2 points of
the z-test at 0.75m. The 200-task deficit therefore measures the 1/72 bound, not anytime
validity.

**The prototype on all 1,084 settings.** Variant A, exactly as first specified, gained
3.29 points over `slack_stop` on 24 no-swap cells but put 7 of 50 cells above 19.75 mean
launches (worst 22.41) and lost 3.44 points on swap cells and 1.52 on historical cells. It
is not usable. Configuration R4 keeps `slack_stop`'s opening stakes, takes later stakes
from the surrogate's table, changes the variance estimate and stops by a priced joint
rule with three price sets. It was re-priced on benchmark laws until every setting was
under budget. The checker's run, with its own settings list and seeds, at 4,000 campaigns
per setting:

| Group | Settings | R4 − `slack_stop` | R4 − K10 | `slack_stop` − K10 |
|---|---:|---:|---:|---:|
| No swap | 216 | +0.86 ± 0.02 | −2.17 | −3.02 |
| With swap | 216 | +0.11 ± 0.02 | +10.06 | +9.94 |
| All alternatives | 432 | +0.49 ± 0.02 | +3.94 | +3.46 |
| No swap, loss 0.75m | 72 | +0.46 ± 0.03 | −4.56 | −5.02 |
| No swap, 100 tasks | 126 | +0.75 ± 0.03 | −1.39 | −2.15 |
| No swap, 200 tasks | 90 | +1.00 ± 0.04 | −3.25 | −4.25 |
| Historical | 144 | −1.11 ± 0.02 | +2.39 | +3.50 |
| Synthetic | 320 | +1.57 ± 0.02 | +41.84 | +40.26 |

- **Historical damage, as the check measured it.** The first report said 5 of 144
  historical settings fell more than one point below K10 and lost 1 to 3 points. On 16
  suspect settings re-drawn at 20,000 campaigns, R4 is more than one point below K10 on 7
  and `slack_stop` on none. Only screened settings were re-drawn, so 7 is a lower bound.
  The worst gaps to K10 are −5.04 ± 0.29, −2.62 ± 0.28 and −1.80 ± 0.15 points. Against
  `slack_stop`, on the checker's 4,000-campaign run, 25 of 144 settings lose more than 3
  points and 5 lose more than 5 (worst −8.2), while spending 1 to 2.5 fewer launches.
  The loss is concentrated on persistent-loss settings at 100:2.
- **The known failing guard setting is not repaired.** R4 is −1.10 ± 0.26 points against
  K10 there, and `slack_stop` −0.84 ± 0.25 on the same draws.
- **Budget.** The 28 most expensive settings, re-drawn at 20,000 campaigns, are all below
  19.75 mean launches, but the margin is thin: the worst is 19.67 ± 0.05. One setting had
  shown 19.91 ± 0.13 on 4,000 campaigns.
- **Synthetic settings.** The gain of 1.57 points there comes with 0.54 more launches
  (16.37 against 15.83).
- **Error rates.** On taskwise and synthetic exact-margin settings the worst false PASS
  and false BLOCK are 1.88% and 1.93% at 100 tasks and 1.10% and 1.62% at 200 tasks,
  inside the bounds. With shared rounds at 200 tasks, where the guarantee does not apply,
  the worst are 1.47% and 2.27% for R4 and 1.35% and 2.30% for `slack_stop`. Three of
  these four are above the nominal 1.39% and 2.00%. Each is a maximum over 40 settings
  with a standard error near 0.2 points, so no breach is shown.

**Null results.** Differences are against `slack_stop` on the prototype's 50-cell set
unless stated, with the checker's fresh-seed figures where it reran.

| Idea | Result | Reading |
|---|---|---|
| Table stakes from round 3 inside `slack_stop`'s own retirement | +0.24 no swap, +0.17 swap, −0.55 historical | Not the lever under the budget |
| Mixture kernel (bet mixed with cash) | Surrogate moves by at most 0.06 points at 100:2; 0.00 and −0.17 at 200:3. On benchmark laws at 100:2: −0.03 no swap, −0.08 historical | Null |
| Variance from round sums | +2.67 no swap against +3.29 for variant A; −4.32 swap; +0.07 on whole-round cells; 10 cells over budget | Worse |
| Lighter variance prior inside `slack_stop` | No-swap correct 29.41% as locked, 28.41% at a quarter round, 27.40% with none | Loses; the first report's recommendation is refuted |
| Uniform lower price target (100:2) | +0.84 no swap, −4.00 swap, −8.48 historical | Much worse; stored output, not rerun |
| Committed coin on real policies | +0.89 for `slack_stop`, +0.48 for R4, on 24 no-swap cells | Small; labelled secondary |

Two corrections belong here. The −0.17 for the mixture kernel is a real shift at 1.25m
caused by prices that were not re-solved, not sampling error. And "`slack_stop`'s stake
formula is close to the optimum" holds only under the budget: with no retirement, a
price-free stake table is 11.5 points behind `slack_stop` at round 10 and 3.4 ahead at
round 20.

**Matched-cost hint.** Across the 28 no-swap cells of variant A's stored output, the gain
over `slack_stop` fits +2.06 points at zero extra launches plus 1.9 points per extra
launch. After re-pricing (R4) the intercept is +1.27. The checker attributes the loss to
a price table that cannot tell workload types apart. This is one regression across cells
on tuning draws. The first report's "one launch is worth 1.5 to 3 points" is not
independently checked; the checker's regression gives 1.0 to 2.0.

## 6. Where the no-swap deficit comes from

On the 72 cells `slack_stop` is 3.14 points behind K10: −2.07, −1.89, −5.63 and −3.89
by design, and −4.58, −5.18 and +0.35 at 0.5m, 0.75m and 1.25m [A]. The deficit is on
the PASS side. Three contributions are supported by the reports. A fourth, the discovery
launch, is sized here by first-order arithmetic. They are measured in different ways,
overlap, and do not add up.

| Contribution | Size | Status |
|---|---|---|
| K10's own excess error over 2.5% at the exact margin | 0.6 of 3.1 points on 72 cells; up to 2.4 under worst-panel matching | Firm bracket [B][B1] |
| The 200-task bounds | About 5 points on the 30 cells at 200 tasks, by three measures | Firm [B] |
| The discovery launch | About 1 point | Approximate; not isolated by any work item |
| Controller: stakes, stopping, learning the law | At most 6.2 points; 4.5 at `slack_stop`'s own cost | Limit firm [B]; attainable share unknown; +0.86 measured [C] |

**Error-matched comparators.** Source: [work](apex_notes/reports/work-review-numbers.md)
and [check](apex_notes/reports/verify-review-numbers.md) reports, and the `matched`
section of [the receipt](apex_review_resim.json). K10's critical value is raised until
its false-decision rate at the exact margin meets a target. The figures are the
checker's, calibrated on 400,000 campaigns per exact-margin cell and scored on 20,000 per
alternative. Standard errors are 0.04 to 0.07 points. "Each panel at 2.5%" gives every
panel its own critical value. "Worst panel" uses one value per design, set by the panel
with the highest rate: on both sides, or on the PASS side only with BLOCK left at 1.96.
The last two columns apply 1/72 and 1/50 at 200 tasks: the normal quantiles, then a PASS
value raised until every exact-margin cell keeps 1/72. All columns, plain K10 included,
are on the checker's draws, so they differ slightly from the scored-pack gaps above.

| `slack_stop` − comparator | Plain K10 | Each panel at 2.5% [B1] | Worst panel, per side | Worst panel, both sides | K10 at 1/72, 1/50 | Calibrated to 1/72 |
|---|---:|---:|---:|---:|---:|---:|
| 100:2 | −2.07 | −1.43 | −0.13 | +0.45 | – | – |
| 100:3 | −1.80 | −1.05 | +0.42 | +1.19 | – | – |
| 200:2 | −5.65 | −5.17 | −4.40 | −3.94 | −0.41 | +1.23 |
| 200:3 | −3.95 | −3.53 | −2.70 | −2.04 | +1.52 | +3.14 |
| 100 tasks | −1.94 | −1.24 | +0.15 | +0.82 | – | – |
| 200 tasks | −4.80 | −4.35 | −3.55 | −2.99 | +0.55 | +2.19 |
| All 72 | −3.13 | −2.54 | −1.39 | −0.77 | – | – |

- **Corrected.** The first report used critical values from 60,000 campaigns that were too
  high in three designs. It gave +0.99 and +1.43 at 100 tasks and concluded that the
  deficit "is mostly an error-rate difference". That holds only when one critical value,
  fitted to the worst panel, is applied to every panel.
- **The bracket.** If each panel's K10 is held to exactly 2.5% on its own exact-margin
  cell, the gap is −2.54. That procedure is not deployable and favours K10. With the
  worst-panel value it is −0.77. So K10's excess error itself accounts for about 0.6 of
  the 3.1 points. The rest of the matched effect comes from making K10 conservative on
  panels where it was already valid.
- **At 100 tasks** the matched gap lies between −1.2 and +0.8: roughly level, not a lead.
  Under worst-panel matching the residual at 0.75m is about −1.0 points.
- **At 200 tasks** a K10 run at the nominal 1/72 and 1/50 quantiles is level with
  `slack_stop` (+0.55). It still errs at 1.66 to 1.73% false PASS on one panel. Raised
  until it keeps 1/72 everywhere, it trails by 2.19 points.
- **K10's false-PASS rate at the exact margin.** The worst panel per design gives 2.85 to
  3.15% (corrected from 2.8 to 3.3%). It is above 2.5% on about 17 of 24 taskwise
  exact-margin cells and at or below it on the rest.
- None of these comparators is a valid procedure. They are not constrained on swap or
  shared-round margins.
- **Shared rounds are outside this comparison.** In the scored pack three whole-round
  settings at 200:2 have `slack_stop` estimates above the 200-task bounds: false PASS
  1.497% (2.3 standard errors) and 1.405% (0.3) against 1.389%, and false BLOCK 2.098%
  (1.7) against 2.0% [A]. For one such setting the checker's 100,000 fresh campaigns from
  each of two generators give 1.49 to 1.50% and 2.22 to 2.23% [B]. The guarantee does not
  cover shared rounds, so this is not a breach.

**The 200-task bounds.** Three measures agree for the 30 cells at 200 tasks. The
comparator moves 5.35 points when K10 is run at the same nominal levels (−4.80 to
+0.55). The kernel knowing the law gains 5.1 points at 1/40 (39.19 to 44.29%). The
any-test ceiling gains 5.2 points (44.84 to 50.00%). The surrogate agrees in kind [C].
This contribution alone is larger than the 200-task deficit of 4.8 points.

**The discovery launch.** K10 turns 20 launches into ten paired rounds. In the benchmark
ARCI's first launch gives the policy no information, so 20 launches buy 9.5 rounds. No
work item isolated this. Stored figures size one round at 2.06 points for the best
fixed-sample test (27.95 against 25.89%) [B1], at 2.10 points for the forced-horizon
kernel (20.19 against 18.09%) and, for the sequential ceiling, at 3.2, 1.1 and 1.0 points
of mean budget at 0.5m, 0.75m and 1.25m (the multiplier c_P). Half a round is therefore
worth about 1 point, or 0.5 to 1.6 by loss level. This is first-order arithmetic done for
this report, not a measurement.

**Controller.** The kernel knowing the law is 6.22 points above `slack_stop`, and 4.53 at
`slack_stop`'s own cost. That bounds what better stakes and stopping could add in these
cells inside this kernel. How much a policy that must learn the law can keep is not
known. The only measurement is the prototype's +0.86 [C].

**Error allowance and coin [B].** Source: the `allowance` section of
[the receipt](apex_review_math.json) and its
[check](apex_notes/reports/verify-review-math.md). On the eight taskwise exact-margin
cells of the two primary panels, `slack_stop` turns 39 to 64% of each direction's
allowance into verdicts. Overshoot beyond 40 takes 9 to 16%, wealth stranded at
retirement 9 to 39%, wealth left at round 20 0.5 to 6%, and expected wealth given up by
bets that are less than fair 5 to 14%. Only 0.3 to 1.3% of the allowance is lost to
unequal task means; the rest of that last part is the price of the declared shifts under
this law, and those shifts buy growth under other laws. A committed coin or any final
fair bet recovers only the stranded parts. With the stopping rule frozen it adds at most
0.04 to 1.39 points (mean 0.70) on the 16 cells below the margin on those panels, where
K10 leads by 5.2. Randomising at the stop is therefore not the source of the deficit.
Retirement is not cleared by that figure: 63 to 91% of campaigns at 0.75m retire before
round 20, and the coin figure does not measure the value of continuing. The split has not
been translated into power at alternatives.

## 7. Outside the benchmark family

Source: [work](apex_notes/reports/work-review-design-eng.md) and
[check](apex_notes/reports/verify-review-design-eng.md) reports,
[receipt](apex_review_design.json). The 20-launch mean is required on the 1,084 benchmark
settings, so nothing below is a contract failure. It shows that `slack_stop` holds the
budget on the laws it was fitted to and not by construction.

Laws at a loss of 0.5m, taskwise layout, 20,000 campaigns per setting, from the checker's
own generator and seeds [B]. k is the benchmark's swap size. The receipt's standard
errors are at most 0.08 launches and 0.36 points; the checker's run has the same size.

| Setting | Gap to K10 | Mean launches (receipt) | Campaigns above 20 launches |
|---|---:|---:|---:|
| an-tool 100:2, swap of k/2 | +27.49 | 25.35 (25.34) | 65% |
| an-tool 100:2, swap of k, each swapped task flipping per round with probability 0.75 ("flips") | +15.02 | 24.31 (24.12) | 58% |
| oa-tool 200:3, swap of k/2 | +10.87 | 24.01 (24.09) | 60% |
| oa-tool 200:3, flips | +15.78 | 30.03 (30.03) | 83% |
| an-tool 200:3, swap of k/2 | −8.97 | 17.43 (17.34) | – |
| an-tool 200:3, flips | −20.95 | 17.82 (17.87) | – |

- **Six of 40 outside settings exceed a mean of 20 launches,** by 4 to 10 launches: the
  four above and the same flips on randomly chosen tasks (24.18 and 30.10 launches; on
  an-tool 200:3 that law gives −21.03 points). No in-family setting does. In the receipt
  ARCI is ahead of K10 in 15 of the 20 outside alternatives and behind in 3. Where the
  budget breaks, the lead is bought with launches that K10 does not get.
- **Laws not aimed at k break it too [B1].** The checker ran six laws of its own at
  10,000 campaigns each. Eight of 24 settings exceed 20, seven by more than 3 standard
  errors. A concentrated loss with no swap costs 23.15 launches (an-tool 100:2) and 21.08
  (oa-tool 200:3). One swap pair costs 25.74 and 20.82. Gains on k/2 tasks plus thinning
  cost 21.79 and 29.48. A swap of 3k/4 costs 22.21 (oa-tool 200:3). The worst deficit is
  −31.7 points (41.4% against 73.0%, an-tool 200:3, at 17.57 launches). The first
  report's caveat that its laws "target k" understates the problem.
- **Error rates hold.** At a loss of exactly m on the same laws, the largest ARCI error is
  59% of its bound (68% in the receipt) and the largest mean is 19.52 launches. This is no
  observed breach at 20,000 campaigns, not a proof.
- **Exact-margin laws with persistent or concentrated loss** cost 20.3 to 25.6 mean
  launches in [the mathematics review](apex_notes/reports/verify-review-math.md) [B].
- **Cause.** The policy's model hard-codes k in seven places. Its retirement table was
  fitted on exactly the 1,084 scored laws. Its pass-rate bins identify the panel in 95.7%
  of campaigns at 200 tasks by look 16, and in 51.0% at 100 tasks.

**What this implies for a robust design.**

1. A forecaster must not depend on k. The protocol's out-of-family goal already asks for
   a size-free variant. Its in-family cost is not measured. Section 4 gives one
   indication without swaps: with the law known, the best shifts found add 0.05 points.
   That is not a measurement for a policy that must learn the law. The 9.95-point lead
   with swaps was won with the present forecaster.
2. A fitted budget is a property of the fit. A refit will inherit the problem unless the
   stopping rule is tested on laws it was not fitted to. The frozen suite `apex-oof/1`
   exists for this and has not been run. Its family 4 has the structure of a law that
   cost 20.3 to 25.5 mean launches at the exact margin in three of four designs.
3. An argument made in this report, not taken from any work item: no rule that stops
   early in order to continue later can hold a mean budget under every law. Under a law
   with deterministic outcomes the stopping time is fixed, so a mean of 9.5 rounds under
   every law is a hard cap of 9 or 10 rounds. With that cap the kernel knowing the law
   reaches 18.09% or 20.19% (section 4), against 32.24% with futility stopping and
   29.16% for K10. The practical choice is a budget stated for a declared family and
   checked outside the fit.
4. The same weakness appears inside this study: the ceiling-attaining rules spend 25 to
   28 launches in sibling cells [B1], and one of R4's three price sets is triggered by a
   detector tuned to the 80% pass rate of the benchmark's synthetic family [C].

## 8. Verdict on the program's targets

The targets are those of the
[goals table](APEX_PROTOCOL.md#goals-stated-before-any-new-draw). The limits cover the 72
taskwise cells. The targets cover 216 no-swap alternatives in three layouts. In the
scored pack the three layouts are alike (−3.14, −3.02 and −2.82) [A], so the limits
inform the targets without bounding them.

| Target | Verdict | Reason |
|---|---|---|
| All 432 alternatives, lower gap above 0, aim +3.44 | Not excluded by any bound | No bound covers swap cells. `slack_stop` holds +3.44 [A]. R4 was +3.94 against `slack_stop`'s +3.46 on the same tuning draws [C]. The lead needs swaps in at least 23.13 ± 0.06% of the mix [A]. |
| No-swap gap at 100 tasks, −0.5 or better, stretch 0 | Not excluded by any bound | Ceiling 7.9 and 10.8 points above K10. Kernel knowing the law 3.37 and 5.14 above, with K10 ahead in 1 of 42 cells. Reaching −0.5 needs 29% and 20% of the law-known headroom (that kernel minus `slack_stop`); parity needs 38% and 27%. R4 reached −1.39 [C]. Against an error-matched K10 the gap is already −1.2 to +0.8. |
| No-swap gap at 200 tasks, halved | Not excluded by any bound for the average. **Parity at 0.75m is excluded for this kernel as far as the search shows** | Ceiling 6.2 and 7.9 points above K10. Kernel knowing the law +0.66 and +2.19: halving needs 45% and 32% of the headroom, and parity at 200:2 would need about 90%. At 0.75m K10 is above the kernel's upper bound in 10 of 10 cells. R4 moved −4.25 to −3.25 [C]. |
| No-swap gap, all 216, −1.5 or better | Not excluded by any bound | Needs +1.5 points. On the 72 cells that is about 26% of the 6.22 points of law-known headroom. R4 reached −2.17 [C]. |
| Historical guard, 144 of 144 and 12 positive endpoints | No bound computed; not excluded | The missed setting's gap is −0.82 ± 0.012 points on 9.3 million fresh campaigns, inside the −1 guard [B]. A 300,000-campaign study certifies it 0.5 to 1% of the time. R4 left this setting at −1.10 ± 0.26 and put at least 7 settings more than a point below K10 [C]. |
| Cost, cap and 648 directional limits | Not excluded | `slack_stop` passes [A]. R4's worst setting is 19.67 ± 0.05 launches, 0.08 inside the selection limit of 19.75 [C]. |
| Out-of-family, size-free variant level with `slack_stop` | No bound and no measurement | `slack_stop` breaks the 20-launch mean there (section 7). No size-free variant has been built. |

**No target is excluded by a proven bound, so none is replaced.** The protocol's
expectation that a lead in every subgroup is out of reach is confirmed for this kernel at
200 tasks and 0.75m. No measurement shows that any no-swap target is attainable by a
policy that must learn the law. The one attempt that held the budget closed 0.86 of the
1.5 points needed and, on tuning draws, put at least 7 historical settings more than one
point below K10 [C].

### Best attainable trade-offs

| Option | Size of effect | Cost or risk |
|---|---|---|
| **Stopping refit.** Keep `slack_stop`'s stakes, opening and forecaster. Add the surrogate's continuation value as one feature of the fitted retirement, with an explicit historical-guard term, compared at measured cost on all 1,084 settings | Not built or measured. Nearest measurement, R4 (table stakes and a priced joint stop): +0.86 ± 0.02 no swap, +0.49 ± 0.02 on all 432 [C]. Hint at matched cost: +2.06 before re-pricing, +1.27 after [C]. Limit: +4.53 at `slack_stop`'s cost, +6.22 at full budget, law known [B] | R4 lost 1.11 on historical settings on average and put at least 7 more than a point below K10 [C]. Its budget margin was 0.08 launches against 19.75 |
| **Committed coin,** as a labelled secondary | At `slack_stop`'s own stops: at most +0.70 on average (0.04 to 1.39) over 16 cells [B]; +0.89 on 24 tuning cells [C]. Kernel knowing the law: +1.93, and the 200-task 0.75m gaps become −0.01 and +0.41 [B] | The verdict is randomised and scored as expected credit. At exact-margin cells it would spend 69 to 86% of the allowance [B]. Owner decision: secondary only |
| **1/40 at 200 tasks,** as a labelled sensitivity | Ceiling +5.2 points on the 30 cells [B, proof]. Kernel knowing the law +5.1, above K10 in 30 of 30 cells by 6.53 on average [B, best found]. K10 at ARCI's nominal levels is level with `slack_stop`, +0.55 [B] | Raises the false-PASS bound from 1.39% to 2.5% and the false-BLOCK bound from 2.0% to 2.5%. No real policy has been measured at 1/40 |
| **Size-free forecaster and a budget rule tested outside the family** | In-family effect not measured. It addresses means of 21 to 30 launches and deficits down to −31.7 points outside the family [B][B1]. A hard cap of 9 or 10 rounds instead would cost the law-knowing kernel 12 to 14 points (section 7, an argument of this report) | The 9.95-point lead with swaps [A] was won with the forecaster keyed to k |
| **A wider class of bets** | Inside the kernel, nothing: +0.06 for every bet searched [B]. Outside it, at most the distance to the ceiling: 5.31 points on average, 4.65 and 6.08 at the 200-task 0.75m hard spot [B] | The attainable share is unknown. The ceiling's rule holds its level at one null only and is not a threshold rule [B1]. No ceiling exists for threshold-type bets |

Not on the list, because they gained little or lost on tuning draws [C]: table stakes, a
mixture kernel, round-sum variance and a lighter variance prior on its own.

## What was not verified

- **Ceilings.** The sibling-budget recursion covers one cell, with a 70-evaluation search.
  The fixed-sample frontier, the threshold-rule figures, the sibling-cell launch means and
  the state-dependent nulls are single lattice estimates or simulations by the checker
  [B1]. Floating point is not interval-enclosed. Tightness is evidenced by simulation, not
  proven. The first agent's mixture-attainment check (138 of 144 problems) and its family
  of alternative nulls were not rerun. No joint ceiling exists for one policy across loss
  levels, and none for threshold-type bets.
- **Kernel.** No upper bound exists for the families with shifts. Their 72-cell means were
  not recomputed independently; shifts were checked on 3 cells and mixtures on 6. The
  upper bounds for the single-stake family come from the checker's code alone, apart
  from the 12 cells bracketed in the receipt, and floating point is not enclosed. The
  `--out` route was not run by the checker (`--check` runs the same computation). No
  second platform was tried; the checker expects the receipt's `dropped` field, stored
  to three digits of a quantity near 1e-12, to differ first. No law-known optimum exists
  for one rule per design, for swap cells or for shared-round layouts.
- **Prototype.** Float only, tuning streams only, with choices made while looking at
  tuning results. Not rerun by the check: the price-multiplier variant, the forecaster
  cost figures, the split-price surrogate, the 212-cell budget file, the R3 wide run and
  the pricing loops of three designs. The out-of-family suite and the 1/40 sensitivity
  were not run with any real policy.
- **Comparators.** The policy leg is the previous study's own code in both reviews. The
  per-panel calibration is the checker's alone. The receipt's `matched` section was not
  re-executed; the checker used separate code. The mixture layout, the 364 synthetic
  settings and 143 of 144 historical settings were not re-simulated by either agent.
- **Outside the family.** Taskwise layout only, two panels at two designs. The checker's
  six further laws used 10,000 campaigns and were not rerun.
- **This report.** The discovery-launch figure, the hard-cap argument of section 7 and
  the 26% in section 8 are arithmetic or reasoning added here. So are three sets of
  means taken from `apex_kernel.json` that the reports do not print: the coin and 1/40
  kernel columns of the section 3 table and the 37.0 launches of the no-price variant.
  The split of the 39 cells in section 3 and three campaign counts there were read from
  the checker's archived output, not from its report.
- **Archive.** The first agents' scratch scripts for the two limit studies are not in
  `apex_notes/scratch-src.tar.gz`. The checkers' scripts are, under `verify-*/`.

## How to reproduce

Build the two environments as in [the working notes](apex_notes/README.md). Then, from
the repository root:

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
PY=".venv/validator/bin/python -B"
# Ceilings (section 3): full run about 6 CPU-minutes, check about 40 seconds
$PY -m bench.apex_limits --out NEW.json
$PY -m bench.apex_limits --check bench/apex_limits.json
$PY -m pytest tests/unit/apex_limits -q -p no:cacheprovider
# Kernel knowing the law (section 4): about 12 CPU-minutes each
$PY -m bench.apex_kernel --out NEW.json
$PY -m bench.apex_kernel --check bench/apex_kernel.json
$PY -m pytest tests/unit/apex_kernel/test_kernel.py -q -p no:cacheprovider
# Error-matched comparators (section 6), first agent's 60,000-campaign calibration:
# about 7 CPU-minutes. The corrected table needs the checker's script, named below.
$PY -m bench.apex_review_resim --only matched --out MATCHED.json
# Allowance split and coin limit (section 6): about 5 CPU-minutes
$PY -m bench.apex_review_math --only allowance --out ALLOWANCE.json
# Laws outside the family (section 7): about 3 CPU-minutes for all sections
$PY -m bench.apex_review_design --out NEW.json
$PY -m pytest tests/unit/apex_review -q -p no:cacheprovider
```

`--out` refuses to overwrite an existing file. `--check` prints
`72 cells reproduce from their recorded multipliers` for the ceilings and
`72 cells reproduce` for the kernel. Receipt digests (SHA-256) as stored:
`apex_limits.json` `3dd60cea…5e85`, `apex_kernel.json` `45557eaf…b942`,
`apex_review_resim.json` `82b58cf1…e856`, `apex_review_math.json` `dcce07c6…8ddc`,
`apex_review_design.json` `2e15a473…1655`.

The corrected comparator table of section 6 comes from
`verify-review-numbers/v5_matched.py 400000 20000 OUT.json`, and the figures marked [B1]
in section 3 from `fixed10.py`, `sim_cross.py`, `dp2d.py`, `sim_check.py` and
`altnull.py` under `verify-limits-any-test/`, all inside
`apex_notes/scratch-src.tar.gz`. The prototype commands [C] are at the end of
[its report](apex_notes/reports/work-prototype.md).
