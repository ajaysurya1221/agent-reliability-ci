# Independent review of the near-margin study

**Research only.** This is the review report of the Apex program, run under
[its protocol](APEX_PROTOCOL.md). It reviews the [near-margin result](SLACK_RESULTS.md),
its [protocol](SLACK_PROTOCOL.md) and its [policy](slack_stop.md) as handed over at commit
`72b36803`. It changes no policy, lock, registration, public command or default.

Six work items were each done by one agent and then attacked by a second agent with its
own code and seeds. Where the second agent corrected the first, this report gives the
corrected figure and says so. The [unedited reports](apex_notes/reports/) are kept.
The companion [limits report](APEX_LIMITS.md) covers what any valid policy can reach.

## How to read this report

Every result carries one of four labels.

- **[R]** Reproduced from the previous study's scored pack or from a stored receipt.
- **[N]** New measurement on a review or limits stream (`apex-review/1`, `apex-limits/1`),
  made by one agent and replicated by the second.
- **[N1]** New measurement made once, by the verifier unless stated. Not replicated.
- **[T]** Tuning-stream prototype measurement. **Not evidence.**

"Not independently checked" marks a first-agent statement that the verifier did not test.

Terms, each used with one meaning.

- **Setting** or **cell**: one simulated law. The benchmark has 1,084. A **design** is a
  task count and a margin in points: 100:2, 100:3, 200:2 or 200:3. A **panel** is a fixed
  set of historical task pairs. Seven exist at 100 tasks and five at 200.
- **Launches**: one discovery launch plus two per paired round, at most 20 rounds. A mean
  of 20 launches is 9.5 rounds.
- **K10**: the agentstats 0.14.0 gate at ten runs per arm and one look. It always spends
  20 launches. Its interval is nominally 95% two-sided, so 2.5% per direction.
- **Alternative**: a setting whose mean loss is 0.5, 0.75 or 1.25 times the margin m, so
  that PASS or BLOCK is correct. There are 432. **Exact-margin cell**: mean loss exactly
  m. Any verdict there is a false PASS or a false BLOCK.
- **Swap cell**: the candidate fails k = 2mn tasks that always passed and passes k tasks
  that never passed (m as a fraction, n tasks), then loses passes at random. A **no-swap
  cell** has the random loss only.
- **Taskwise**: each task draws its historical round independently. **Whole-round**: all
  tasks share one draw per round. **Mixture50**: half the rounds are shared on average.
- **Kernel**: the per-round wealth multiplier. For direction s (+1 PASS, −1 BLOCK), one
  common stake a in 1..63 and shifts u that sum to zero, it is the product over tasks of
  `1 + s (a/64) (D_i + m − u_i) / (1 − s m)`, with D_i = candidate − baseline.
- **Allowance**: wealth starts at W0 and a verdict needs wealth 40. The allowance of a
  direction is W0/40: 1/40 at 100 tasks, 1/72 (PASS) and 1/50 (BLOCK) at 200 tasks.
- **Retirement**: stopping with no verdict after round 2, 3, 4, 5, 7, 9, 12 or 16.
- **Gap**: ARCI minus K10, in percentage points of correct decisions.
- **Historical guard**: each of 144 historical settings needs a simultaneous lower bound
  on its gap above −1 point. The **miss cell** is the one that failed,
  `transfer/oa-tool-from201/100/2/identical`.

## 1. Verdict

**The previous result is trustworthy as a measurement on its own benchmark. It is not
evidence that the policy closes the gap in general.**

What stands.

- The error guarantee. Exact recomputation found 0 mismatches. No false-verdict rate
  exceeded its bound under any independent-task law or adversary that two agents tried.
- The headline numbers. All integer counts reproduce on Linux. An independent generator
  agrees with the pack on the 101 cells re-simulated, apart from two cells shown to be
  chance draws of the pack. The K10 leg equals the installed package.
- The study's own caveats on the swap share, the missed guard and shared rounds.

What does not stand, or stands only with a qualification.

- The 20-launch mean is established on the 1,084 benchmark settings only. It breaks on
  laws outside them.
- The comparison with K10 is not at matched error.
- The summary verification command fails off the original platform. CI never ran on the
  handoff commit. Two tracked tests fail locally.

The three findings that matter most for what happens next.

1. **The policy is co-adapted to the benchmark.** It was fitted on exactly the 1,084
   scored laws, it hard-codes the benchmark swap size, and its features name the panel.
   On laws just outside the family the mean cost reached 30.1 launches and the gap fell
   to −21.8 points [N] and −31.7 points [N1]. The pooled lead exists only above a swap
   share of 23.13% [R].
2. **The no-swap deficit is partly a difference in error level, and the size of that
   part is a bracket.** K10's false PASS rate is above 2.5%, by point estimate, on 17 of
   24 taskwise no-swap exact-margin cells [R]. On the 72 taskwise no-swap cells the gap
   is −3.13 against plain K10 and between −2.54 and −0.77 against K10 held to 2.5% [N1].
   At 200 tasks, against K10 at the normal quantiles of ARCI's own levels, ARCI is 0.41
   points behind at 200:2 and 1.52 ahead at 200:3 [N]. It is ahead at both once K10
   actually keeps 1/72 on every exact-margin cell [N].
3. **The historical miss is structural and the selection rule had no buffer.** The true
   gap is −0.82 ± 0.012 points [N]. That is inside the −1 guard, but a 300,000-draw
   study certifies it about 0.5 to 1% of the time. The development data gave the miss a
   probability of 33% [R]. The incumbent also fails criterion 3 of the new rule.

## 2. What was checked and how

Sizes read "first agent + verifier" where both ran their own check.

| Area | Method | Size | Result |
|---|---|---|---|
| Linux reproduction | Reanalysis of both packs; replay of five settings | 726,784 integer and 147,141 float fields; 540,000 campaigns | Integers equal; 1,349 floats differ |
| Exact arithmetic | Each round recomputed in rationals, two implementations | 12,000 + 3,600 campaigns; 59,727 + 18,542 rounds | 0 mismatches |
| Predictability | Same past, different next round or future | 21,870 + 5,010 state copies; 68,400 + 82,080 fast-path comparisons | 0 mismatches |
| Boundary error, fixed laws | Independent-task laws at mean loss exactly m | 48 + 72 rows of 100,000 campaigns | No rate above its bound |
| Boundary error, adversaries | Nature picks each round's law from the wealth | 6 adversaries, 24 rows of 100,000 and 24 of 5,000; 3 more runs by the verifier | No rate above its bound |
| Allowance split | Wealth accounting at 8 exact-margin cells | 100,000 campaigns per cell; 2 cells redone on the exact state | Parts sum within 2.0 SE |
| Re-simulation | Own generator, the study's policy scorer | 101 of 1,084 cells; 638 comparisons | Reproduces; two chance-deviant cells |
| Miss cell | Two bootstraps on fresh streams | 9.3M campaigns | Gap −0.82 ± 0.012 |
| K10 leg | Against the installed gate | 4,768 + 648 audited; 10.0M against a copy | 0 mismatches |
| Error-matched K10 | Critical value recalibrated on exact-margin cells | 400,000 per margin cell; 72 alternatives | Bracket −2.54 to −0.77 |
| Swap-share curve | Recomputed from the pack, twice | 432 alternatives | Break-even 23.13% ± 0.06% |
| Co-adaptation | Source lines, lock integers, training roster | 1,084 settings; 24,896 integers | Roster identical; swap size hard-coded |
| Selection rule | 288 stored contrasts rebuilt; operating curve | 144 settings, two phases | Predicted miss 33% |
| Generalization | Laws outside the roster, two generators | 56 settings × 20,000, twice; 24 × 10,000 more | Budget breaks; leads flip |
| Engineering | Suite and documented commands run on Linux | About 9,000 tests, run twice | 2 failures; see section 6 |

## 3. Mathematics and validity

### What the guarantee needs

The [conditional proof](SLACK_PROTOCOL.md#exact-evidence-and-retirement) bounds the chance
of a false verdict in each direction by W0/40. It needs six conditions.

1. Both stakes and both shift vectors are fixed before the round is seen (predictable).
2. The shifts sum to zero and every task factor is at least 1/64.
3. Missing arm outcomes are completed in the way least favourable to the bet.
4. A verdict is given only at an exact wealth crossing of 40.
5. On every reached round, the conditional mean loss given the whole past is on the null
   side. A time average of round means is not enough.
6. Given the whole past, the latent differences are independent across tasks. Dependence
   inside a task's pair is allowed.

Conditions 1 to 4 are properties of the code and were checked exactly. Conditions 5 and 6
are assumptions about the workload. No check of the code can establish them.

### Exact recomputation and predictability

| Check [N] | First agent | Verifier, own code |
|---|---:|---:|
| Campaigns through the exact state | 12,000 | 3,600 |
| Rounds, each with wealth, floor, crossing and verdict recomputed | 59,727 | 18,542 |
| Null-side expected round products, exact rationals, all ≤ 1 | 81,720 | 23,534 |
| Mismatches | 0 | 0 |

The least task factor is exactly 1/64 in all four designs. Initial wealth is (1, 1) at
100 tasks and (5/9, 4/5) at 200 tasks, so 1/40, 1/72 and 1/50 are the right bounds.

Predictability [N]. Each agent copied the state at every prefix and fed it different next
rounds. Wealth always equalled the previous wealth times the multiplier computed from the
bets read before the round (43,740 + 10,020 identities, 0 mismatches). The released fast
path sees all 20 rounds at once. Campaigns that share t rounds and differ afterwards
agreed on every stop within t rounds (68,400 + 82,080 comparisons, 0 mismatches).

### Boundary error under heterogeneous laws and adaptive adversaries

All laws have independent tasks and a mean loss of exactly m on every round. Bounds are
2.50% / 2.50% at 100 tasks and 1.39% / 2.00% at 200 tasks (false PASS / false BLOCK).

| Check | Rows × campaigns | Rates above bound | Largest share of a bound |
|---|---|---:|---|
| 12 fixed laws, first agent | 48 × 100,000 | 0 of 96 | 0.65 |
| 6 adversaries, fast walker, first agent | 24 × 100,000 | 0 of 48 | 0.62 |
| 6 adversaries, exact state, first agent | 24 × 5,000 | 0 of 48 | 0.69, corrected below |
| 18 fixed laws, verifier (12 own, 6 replicas) | 72 × 100,000 | 0 of 144 | 0.675 |
| 3 mean-matched adversaries, verifier [N1] | 3 × 4,000 to 8,000 | 0 of 6 | 0.625 |
| 7 laws of section 5 at loss m, both agents | 28 × 20,000 | 0 | 0.68 and 0.59 |

- **The largest well-estimated share of a bound is 0.65 to 0.68** [N]. The verifier's
  largest is 1.351% false BLOCK against 2.00% (8% discordance on every task, 200:2).
- **Corrected.** The first agent reported 0.69 for its strongest adversary. That figure is
  86 events in 5,000 campaigns. The same adversary gives 0.50 on 100,000 campaigns and
  in the verifier's exact-state replica of 8,000. It was a sampling fluctuation.
- Every one-sided Clopper–Pearson upper limit is inside its bound, per rate at 0.025 and
  jointly over 192 rates (first agent) and 144 rates (verifier).
- Expected wealth at the stop, as a share of 40, plus the compensator (defined in the
  next subsection) equals the allowance W0/40 within −2.3 to +4.9 standard errors. The
  three values above +3.5 are shortfalls of sampled wealth under one heavy-tailed law
  (90% discordance). On 1,000,000 campaigns of that law at 200:2, run by each agent,
  the residuals are within 0.9 standard errors.
- **Limits of this evidence.** Simulation cannot prove the bound. No optimal adversary
  was solved for. All of the first agent's laws share one baseline composition. Its
  statement that it screened 8 adversaries and kept 6 was not independently checked.

**Unfavourable, outside the benchmark [N].** On exact-margin laws with persistent or
concentrated loss the mean cost exceeds 20 launches: 25.5, 21.3 and 20.3 (persistent
losers and gainers with light noise, at 100:2, 100:3, 200:2), 25.0 (a few tasks that lose
half the time, 100:2) and 25.6 (persistent losers with noise, 200:2). The 20-launch
requirement is stated for the 1,084 benchmark settings, so this is not a contract
failure. A further 24.8 launches under one adversary was not independently checked.

### Where the error allowance goes

At an exact-margin cell the allowance is an upper limit on the false-verdict rate. The
split below [N] covers the eight taskwise no-swap exact-margin cells of the two primary
panels, 100,000 campaigns each, both directions, 16 rows.

| Part, as a share of the allowance | Range, 16 rows | Mean PASS | Mean BLOCK |
|---|---:|---:|---:|
| Crossing: the realized false-verdict rate | 39–64% | 57.4% | 50.3% |
| Overshoot: wealth above 40 at a crossing | 9–16% | 13.6% | 12.8% |
| Retired wealth: wealth left when the policy retired | 9–39% | 18.2% | 25.1% |
| Wealth left at round 20 | 0.5–6% | 1.8% | 2.9% |
| Compensator: given away by round products with mean below one | 5–14% | 8.9% | 9.0% |

- The parts sum to the allowance within 2.0 standard errors in all 16 rows.
- The verifier repeated two cells on the exact state (30,000 and 15,000 campaigns) and
  agreed on every part within sampling error. The other six were checked only by
  re-running the first agent's section (0 differences).
- The split was not made for swap cells or transfer panels, and its parts were not
  translated into power at the alternatives.
- Most retired wealth is frozen at looks 3, 4 and 5.
- Unequal task means explain only 0.3 to 1.3% of the allowance. The rest of the
  compensator is the price of the declared shifts at the boundary, which buy growth
  under other laws. This figure is a per-round counterfactual, not a re-run.
- Result: realized error rates of 0.7 to 1.5%, against bounds of 2.5%, 1.39% and 2.0%.

### What a committed coin can and cannot recover

A committed coin declares PASS when PASS wealth is at least 40U, for one uniform U fixed
before the campaign. Its expected credit is E[min(1, W/40)] at the stop. No final fair
bet can add more. On the 16 no-swap cells below the margin of the two primary panels:

- **It can recover** wealth stranded at the stop: +0.04 to +1.39 points per cell, +0.70
  on average, on an ARCI mean of 36.46% on the first agent's fresh draws [N]. The scored
  pack gives ARCI 36.39% on the same cells [R].
- **It cannot recover** K10's lead. K10 averages 41.64% [R], 5.18 points above the fresh
  ARCI mean and 5.25 above the scored one. The coin would overtake K10 in 2 of 16 cells.
  Stranded wealth is not the source of the deficit.
- **Verifier's qualification.** The coin bounds randomization at the frozen stopping rule
  only. Between 63% and 91% of campaigns at 0.75m, and 4% to 78% at 0.5m, are retired
  before round 20 with almost no PASS wealth. The value of continuing instead of
  retiring is not measured. "Retirement is not the source" does not follow.

### Shared-round sensitivity

Shared rounds break condition 6. The previous study says so and treats both shared
layouts as sensitivity analyses. Its report does not print the rates. They are:

| Whole-round exact-margin setting, 200:2 | Rate | Limit | Source |
|---|---:|---:|---|
| an-tool-from201, false PASS | 1.497% (898 of 60,000) | 1.389% | pack [R], z = 2.3 |
| oa-tool, false BLOCK | 2.098% (1,259 of 60,000) | 2.000% | pack [R], z = 1.7 |
| oa-tool, false PASS | 1.405% (843 of 60,000) | 1.389% | pack [R], z = 0.3 |
| oa-tool, false PASS, fresh | 1.52% (762 of 50,000) | 1.389% | first agent's receipt [N] |
| oa-tool, false BLOCK, fresh | 2.20% (1,100 of 50,000) | 2.000% | first agent's receipt [N] |
| oa-tool, false PASS, fresh | 1.49–1.50% | 1.389% | verifier [N], 2 × 100,000 |
| oa-tool, false BLOCK, fresh | 2.22–2.23% | 2.000% | verifier [N], 2 × 100,000 |

- **Three direction rates, in two 200:2 whole-round settings, are above their limits in
  the pack's point estimates.** The verifier's report words this as three settings. A
  recount of the pack for this report finds the three rates in two settings: both
  directions of oa-tool and the false PASS rate of an-tool-from201.
- Only the oa-tool setting was drawn again. Both of its rates stay above their limits on
  every fresh stream. By this report's arithmetic, each 100,000-draw stream of the
  verifier is alone about 5 binomial standard errors above 2.00% (false BLOCK) and 2.7
  to 3.0 above 1.389% (false PASS). The an-tool-from201 excess was not drawn again.
- These settings are outside the guarantee, so this is not a breach of it. The largest
  100-task whole-round rate in the pack is 2.17%, inside 2.5%. No mixture50 exact-margin
  rate in the pack is above its limit (recounted for this report).

## 4. The numbers

### Reproduction on Linux

Host [R]: Linux x86_64, Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1, agentstats 0.14.0.

- Stock `python -B -m bench.slack_summary` exits 1. The registration pins the zlib build
  string `1.3.2` and this host reports `1.4`.
- With that one string relaxed, a reanalysis of both packs gives **equal integers**: all
  726,784 integer fields and every paired-gap field.
- **1,349 of 147,141 float fields differ**, by at most 6.04e-14. All are SciPy
  Clopper–Pearson quantities or cost bounds derived from them (830, 346 and 173 fields).
- The summary command compares digests that include those floats, so it still fails with
  "report differs from reanalysis". **The digests are not portable.**
- The five spot-check settings, 540,000 campaigns, re-simulated to identical counts.

### The headline arithmetic

| 432 alternatives, scored pack [R] | ARCI correct | K10 correct | Net | Gap |
|---|---:|---:|---:|---:|
| All, 25,920,000 campaigns | 6,243,376 (24.09%) | 5,342,029 (20.61%) | +901,347 | +3.477 |
| 216 with swaps | 22.13% | 12.18% | +1,289,312 | +9.948 |
| 216 without swaps | 26.04% | 29.04% | −387,965 | −2.994 |

- The registered selection reproduces exactly from the development pack (256 maps).
- No selection optimism: over the 144 historical settings, scored minus development has
  mean −0.011 points and SD 0.177, against 0.182 predicted from the standard errors.
- All 288 stored historical lower bounds rebuild from the decision tables within 1e-12.
- Re-simulation [N]. The first agent compared 101 cells with the pack on 638 quantities.
  Four exceeded 3 standard errors, against 1.7 expected. One, at 3.66, is the mean
  launches of the miss cell. Two, at −3.47 and −3.15, are the gap and ARCI's PASS rate
  in the near-threshold cell. Both cells are treated below. The fourth, at 3.19, is a
  rare K10 BLOCK count in another cell (recounted from the receipt for this report).
- The verifier's own generator, a different sampling mechanism, covered 11 cells. Every
  rate, gap and launch mean was within 2.9 standard errors of the pack.
- **Corrected.** The first agent's "mean-square z of 0.974" includes degenerate
  comparisons. On informative metrics it is 0.99, 1.01 and 1.18.
- **Corrected.** The mathematics agent wrote that its own fresh draws agree with the
  pack "within Monte Carlo error". That fails on the 16 primary-panel cells below the
  margin: chi-square 34.9 on 16 degrees of freedom, p = 0.004, gaps up to 0.63 points,
  no systematic sign. The three most deviant pack rows reproduce exactly from the
  pack's seed. The cause is chance in the pack's 60,000 draws. No conclusion changes.

### The swap-share curve

The registered mix gives swap and no-swap cells equal weight. Holding the composition
inside each half fixed [R]:

| Share of swap cells | 0% | 10% | 20% | 23.13% | 30% | 50% | 100% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gap, points | −2.99 | −1.70 | −0.41 | 0.00 | +0.89 | +3.48 | +9.95 |

The break-even share is **23.13% ± 0.06%**. By design it is 23.6% (100:2), 14.1% (100:3),
38.6% (200:2) and 21.7% (200:3). By layout it is 22.2% to 23.9%. Below about one swap
cell in four the pooled gap is negative. How often real workloads swap is unknown.

### The historical miss cell

| Sample of the miss cell | Campaigns | Gap, points | Mean launches |
|---|---:|---:|---:|
| Scored pack [R] | 300,000 | −0.909 ± 0.065 | 19.286 |
| First agent, two generators pooled [N] | 4.8M | −0.807 ± 0.016 | 19.331 |
| Verifier, own bootstrap, two streams [N] | 2 × 1.5M | −0.831 and −0.864, ± 0.029 | 19.330, 19.325 |
| Verifier, the study's bootstrap, fresh stream [N] | 1.5M | −0.818 ± 0.029 | 19.313 |
| All fresh campaigns pooled | 9.3M | −0.82 ± 0.012 | about 19.33 |

- **The true gap is about −0.82 points.** The workload is inside the −1 guard.
- The scored lower bound sits 0.348 below its estimate. A 300,000-draw study must
  observe −0.652 or better. That is 2.4 to 2.6 standard errors above the truth, so
  **such a study certifies the cell about 0.5 to 1% of the time.**
- The stored row reproduces exactly from the registered seed. The scored draw is 2.4 to
  3 standard errors low in mean launches. That is chance, not a code difference.

### The near-threshold cell that flatters ARCI

Cell: oa-tool, 100:3, loss 0.75m, taskwise. **Corrected:** the first agent left this cell
open at 3.47 standard errors from the pack. The verifier settled it [N].

| Sample | Campaigns | ARCI correct | Gap, points |
|---|---:|---:|---:|
| Scored pack [R] | 60,000 | 9.93% | −1.287 |
| Verifier's generator | 400,000 | 9.648% | −1.629 ± 0.044 |
| The study's generator, fresh stream | 400,000 | 9.596% | −1.613 ± 0.045 |

The stored row reproduces exactly from the registered seed. The scored cell is a
chance-high draw of about 2.6 standard errors. It is **0.33 points too favourable to
ARCI** in that one cell, which moves the pooled gap by under 0.001 points.

### K10's false PASS rate is above nominal

K10 false PASS rate on the 24 taskwise no-swap exact-margin cells, 60,000 draws each [R].
Each entry has a standard error of 0.06 to 0.07 points. Nominal is 2.50%.

| Panel | 100:2 | 100:3 | 200:2 | 200:3 |
|---|---:|---:|---:|---:|
| an-tool | 3.06% | 3.24% | 2.86% | 2.97% |
| an-tool-from401 | 2.70% | 2.88% | – | – |
| clinc | 2.81% | 2.91% | 2.79% | 2.75% |
| oa-tool-from201 | 2.73% | 2.79% | 2.68% | 2.59% |
| an-tool-from201 | 2.41% | 2.55% | 2.53% | 2.57% |
| oa-tool-from401 | 2.45% | 2.48% | – | – |
| oa-tool | 2.12% | 2.23% | 2.20% | 2.26% |

- **Range 2.12% to 3.24%. Above 2.5% in 17 of 24 cells** by point estimate. At or below
  it on oa-tool, oa-tool-from401 and one an-tool-from201 cell. Four of the 17 (2.53% to
  2.59%) are within 1.5 standard errors of 2.5%. (Table recomputed from the pack for
  this report. The verifier counted "about 17".)
- At 100 tasks, 7 of 14 cells stay above 2.5% at a simultaneous lower limit [R].
- **The binding panel is an-tool in all four designs.** With 400,000 fresh campaigns per
  cell its rates are 3.15%, 3.15%, 2.85% and 2.86% [N1]. **Corrected:** the first agent
  gave 2.8 to 3.3% for this worst cell. Its 3.27% was a draw about 2 standard errors
  high. The range is 2.85 to 3.15%.
- Over all 188 exact-margin settings, 52 of 376 K10 direction rates in the pack exceed
  2.5%, up to 3.81% [R]. K10's false BLOCK rate on the 24 cells is 1.17% to 2.32% [R].
- ARCI's realized rates on the 24 cells are at most 1.59% / 1.44% at 100 tasks and
  0.90% / 1.30% at 200 tasks [R].
- The K10 leg itself is exact [N]: 0 mismatches against the installed gate on 4,768 +
  648 audited campaigns. A package rounding effect on arms that are constant over the
  ten runs was found and replicated. It did not occur in the first agent's 10.0M
  benchmark campaigns or in 300,000 more drawn by the verifier.

### Error-matched comparators: a bracket, not a number

How much of the no-swap deficit is K10's extra error? The answer depends on how K10 is
held to 2.5%. Scope: the 72 taskwise no-swap alternatives. Gaps are ARCI minus the
comparator in points, Monte Carlo SE 0.04 to 0.07. The figures are the verifier's [N1],
calibrated on 400,000 campaigns per exact-margin cell.

| Design | Plain K10 | Worst-panel, one critical value | Worst-panel, one per side | Per-panel |
|---|---:|---:|---:|---:|
| 100:2 | −2.07 | +0.45 | −0.13 | −1.43 |
| 100:3 | −1.80 | +1.19 | +0.42 | −1.05 |
| 200:2 | −5.65 | −3.94 | −4.40 | −5.17 |
| 200:3 | −3.95 | −2.04 | −2.70 | −3.53 |
| 100 tasks | −1.94 | +0.82 | +0.15 | −1.24 |
| 200 tasks | −4.80 | −2.99 | −3.55 | −4.35 |
| All 72 | −3.13 | −0.77 | −1.39 | −2.54 |

- **Worst-panel calibration** raises one critical value per design until every panel's
  exact-margin cell is at or below 2.5%. It makes K10 conservative on the panels where
  it was already valid. **Per-panel calibration** holds each panel's K10 to exactly 2.5%
  on its own cell. It is not deployable. It bounds the answer from K10's side.
- **The bracket.** Over all 72 cells the gap lies between −2.54 and −0.77. At 100 tasks
  it lies between −1.24 and +0.82. K10's excess error alone explains about 0.6 of the
  3.1 points.
- **Corrected.** The first agent reported +0.99, +1.43, −3.47 and −2.45 for the
  worst-panel variant and concluded that the deficit "is mostly an error-rate
  difference". Its critical values were in-sample quantiles of 60,000 draws and too high
  in three of four designs. "Removes the deficit at 100 tasks" stands for the
  worst-panel variant only. "ARCI leads by about 1 point" does not stand. The residual
  at 0.75m and 100 tasks is about −1.0, not −0.7.
- None of these comparators is a valid procedure: they are not constrained on swap,
  mixture50 or whole-round margins. None was matched to ARCI's realized error.

### The 200-task level comparators

At 200 tasks ARCI is held to 1/72 (PASS) and 1/50 (BLOCK). K10 is not. Same 30 cells [N].

| K10 variant | 200:2 | 200:3 | Pooled |
|---|---:|---:|---:|
| Plain, 2.5% nominal | −5.65 | −3.95 | −4.80 |
| At the normal quantiles for 1/72 and 1/50 | −0.41 ± 0.06 | +1.52 ± 0.07 | +0.55 |
| Raised until every exact-margin cell keeps 1/72 | +1.23 | +3.14 | +2.19 |

- The first agent's figures were −0.26 and +1.51, then +1.48 and +3.11.
- K10 at the nominal 1/72 quantile still realizes 1.66 to 1.73% false PASS on an-tool.
- **At 200 tasks the deficit against plain K10 is the price of the 1/72 and 1/50
  levels.** The first agent names 200:2 at 0.75m as the remaining weak spot (−2.11 and
  −0.27 against the two level variants). That split was not independently checked.
- [N] Limits study: with the cell law known, the best rule found for this kernel reaches
  32.24% on the 72 cells, against 29.16% for K10 and 26.02% for ARCI. At 200 tasks and
  0.75m it is below K10 in 10 of 10 cells (9 at K10's simultaneous lower limit), by
  2.19 points (200:2) and 1.78 (200:3). The verifier's upper bounds for the single-stake
  family agree. This is the best rule found, not a proof of a limit.
- [T] In the prototype's surrogate, the ideal policy at 200 tasks ties a ten-round
  z-test run at 1/72 (46.7 against 46.8, 22.1 against 21.6). Not evidence.

## 5. Experimental design

### Co-adaptation

- **Shared roster [R].** The training roster is the registered grid: 1,084 of 1,084
  settings, 432 of 432 scored alternatives, 0 differences in any law parameter. Only the
  seeds differ. A refit gave 11,200 extra draws to 8 named 100:2 settings. One is the
  miss cell.
- **Fitted integers [R].** Each design stores 6,224 integers: 20 for stakes, 2,304
  retirement cutoffs and 3,900 corrections. The total is 24,896, of which 5,795 are
  nonzero corrections. That is 30 to 57 fit campaigns per stored integer.
- **Hard-coded swap size [R].** The benchmark swap size k = 2mn appears at seven lines
  of `bench/slack_stop_model.py` (67, 72, 74, 82, 126, 128, 129). The resulting regime
  flag drives forecasts, stakes, the retirement mode and 14 of 39 correction blocks. All
  three benchmark generators use the same k.
- **Panel-naming accuracy [N].** The policy bins the observed baseline pass rate at 72,
  76, 77, 78, 79, 80, 82 and 85. The five 200-task panels fall in five different bins.
  From that bin alone the panel is named correctly 78.4% / 86.1% / 95.7% of the time at
  looks 2 / 5 / 16 (chance 20%), and 44.5% / 47.5% / 51.0% at 100 tasks (chance 14.3%).
  With the baseline-noise bin added: 91.2% / 97.0% / 99.4% and 58.6% / 74.2% / 85.3%.
  "No panel identifier is an input" is literally true. At 200 tasks it is empty in
  practice.
- **K10 information [R].** K10 outcomes enter fitting in `bench/slack_stop_calibrate.py`
  only, for 100:2 and 200:3 and 11 correction blocks. The protocol bars K10 outputs from
  actions, not from fitting. **Added by the verifier:** the bin cuts and the 39-block
  structure are inherited from `bench/edge_stop_features.py`, whose own study fitted
  against K10 correctness (`bench/edge_stop_fit.py`, lines 55 and 130). K10 information
  therefore also reaches the policy through the inherited feature design.

### The selection rule had no buffer

The scored guard needs a lower bound above −1. At 300,000 draws the half-width is 0.348,
so the scored estimate must reach −0.652. The selection rule tolerated development
estimates down to −0.60, measured with a standard error of 0.257 at 20,000 draws [R].

- The tolerance sat 0.052 points above the clearing estimate: 0.20 of a development
  standard error. It was a soft penalty in the fourth priority, not a constraint.
- The development estimate was −0.530 ± 0.257. From it, the chance of this miss was
  **33%**. An estimate exactly at the tolerance has 43% (the verifier's figure, which
  matches the receipt's formula; the first agent wrote 42%). Both figures use a normal
  approximation and a flat prior.
- In 16 of 144 settings the clearing estimate is above −0.60. There an estimate at the
  tolerance is expected to fail.
- No candidate was safe on this cell in development (−0.495 ± 0.266, −3.28 and −7.60
  for the other three). Its gap was negative in all five scored packs: −3.40, −1.10,
  −0.41, −0.48 and −0.91.

| True gap, points | −0.45 | −0.60 | −0.65 | −0.70 | −0.80 |
|---|---:|---:|---:|---:|---:|
| Development accepts (estimate at least −0.60) | 72% | 50% | 42% | 35% | 22% |
| Scored run clears −1 | 99.9% | 79% | 51% | 23% | 1% |

A screen that separates the clearing estimate from −0.45 on this cell needs 199,345
development draws for one setting and 577,845 with a correction over 144 settings (80%
power). The most variable setting needs 5.9M. The 700,000 cap of the new protocol fits
the miss cell and not the most variable settings.

Criterion 3 of the new [selection rule](APEX_PROTOCOL.md) asks for a development lower
bound above −0.45 in every historical setting. At 20,000 development draws the incumbent
has 3, 6 or 22 settings at or below it, depending on which lower bound is meant. The
protocol does not say which. **Corrected:** the first agent wrote that three settings
have a "true gap" at or below −0.45. They are scored estimates: −0.909, −0.521 and
−0.455. The third has a standard error near 0.012 and is not resolved from −0.45. The
first two are, so the incumbent fails criterion 3 at 100:2 and at 200:3.

### The generalization test

Laws outside the training roster, built from the two primary panels. Taskwise, loss 0.5m,
20,000 campaigns per setting. Each cell gives the gap in points, then ARCI's mean
launches. The table is the first agent's. The verifier's own generator reproduced it:
24 of 28 gaps within 2.3 standard errors, the last four within 0.9 points [N].

| Law | oa-tool 100:2 | an-tool 100:2 | oa-tool 200:3 | an-tool 200:3 |
|---|---:|---:|---:|---:|
| No swap (in family) | −0.2, 17.5 | −7.8, 18.6 | −3.4, 19.0 | −1.3, 16.4 |
| Swap k (in family) | +6.5, 17.9 | +31.9, 18.7 | +13.2, 18.7 | +20.5, 17.4 |
| Swap k/2 | +1.1, 15.0 | +27.6, **25.3** | +11.6, **24.1** | **−9.0**, 17.3 |
| Swap 2k | +7.3, 16.2 | +30.4, 16.2 | +27.1, 18.4 | +55.6, 17.6 |
| Swap k on random tasks | +6.8, 18.0 | +32.0, 18.6 | +12.7, 18.7 | +20.6, 17.4 |
| Swap k, each task flips with chance 0.75 | +0.3, 14.7 | +15.2, **24.1** | +15.7, **30.0** | **−21.8**, 17.9 |
| Random tasks and flips | −0.2, 14.7 | +15.1, **24.2** | +16.0, **30.1** | **−21.4**, 17.8 |

- **Cost.** 6 of 40 outside settings have a mean of 24.1 to 30.1 launches, with 57% to
  83% of campaigns above 20. No in-family setting exceeds 20.
- **Power.** ARCI is ahead in 15 of 20 outside alternatives and behind in 3. On an-tool
  200:3 a half-size swap turns +20.5 into −9.0.
- **Placement.** Moving the swap to random tasks changes nothing. The detector counts
  tasks and does not memorize positions.
- **Validity holds.** At a loss of exactly m on the same laws, no ARCI error rate
  exceeds 68% of its allowance (verifier: 59%).

**Stronger finding from the verifier [N1].** The first agent built its laws after reading
the policy, so they target k. The verifier ran six ordinary laws that do not: 10,000
campaigns per setting, loss 0.5m, taskwise. Eight of 24 settings have a mean above 20
launches, seven by more than 3 standard errors. Its report tabulates four of the six laws
on three of the four panel-designs. The other entries are not in its report.

| Untargeted law, ARCI mean launches | an-tool 100:2 | oa-tool 200:3 | an-tool 200:3 |
|---|---:|---:|---:|
| Concentrated loss, no swap: a few always-pass tasks fail | **23.15** | **21.08** | 12.95 |
| k/2 never-pass tasks gain, then random loss | **21.79** | **29.48** | 17.57 |
| One swap pair | **25.74** | **20.82** | 17.69 |
| 3k/4 swap | 20.25 (2.8 SE) | **22.21** | 18.50 |

- A handful of tasks that simply break is an ordinary regression. It costs 23 launches
  on an-tool 100:2. The 20-launch mean is a property of the policy on the benchmark.
- The worst deficit is on an-tool 200:3 with k/2 gains: ARCI 41.4% against K10 73.0%,
  reported as **−31.7 points**. That is worse than the −21.8 above.
- **Out-of-family leads are not at matched cost.** Where the mean breaks, the lead is
  bought with launches: +27.6 points at 25.3 launches (an-tool 100:2) and +15.7 at 30.0
  (oa-tool 200:3), against K10's fixed 20.
- Limits of the test: two panels at two designs, taskwise only, no simultaneous
  inference. Whether the budget also breaks under shared rounds was not measured.

### Panel reuse

- All five scored studies use the same historical panels, and the four transfer panels
  reuse the primary sources. The [earlier review](CENTERED_REVIEW.md) already said that
  new seeds measure Monte Carlo error on these panels and nothing about new clients.
- This review adds that the policy's features identify the panel, that the refit named
  individual settings, and that the miss cell has a negative gap in all five packs.
- The review's own fresh streams are conditional on the same panels. Its only evidence
  beyond them is the synthetic laws of section 3 and the generalization test.
- [R] The panel data is read from commit `9b4f9a02`, which exists only on
  `origin/study/gate-2` and is not an ancestor of the handoff. CI's `check` job checks
  out at depth 1. That a shallow clone fails to load the panels is inferred from the
  files and was not run.

## 6. Engineering

All runs: Linux x86_64, Python 3.12.16. Figures are the verifier's where the two differ.

- **CI never ran on the handoff commit.** This is the setup record in the
  [project memory](TUNED_LTM.md): no GitHub run exists for it. It was not rechecked in
  this review. The workflow file starts CI on pushes to `main` or `sprint/**`, on pull
  requests into `main` and on manual dispatch. The handoff branch
  `codex/near-margin-handoff` matches neither push pattern. (The project memory says
  only "pull requests into `main`". The file has the three triggers above.)
- **Full local suite [N].** 2 failed, 8,847 passed, 180 skipped in 2,747 s, in the
  project environment. The first agent's earlier run showed 4 failures. Two were in
  another reviewer's unfinished test file and are fixed. The handoff's own test
  selection gives 301 passed and 1 failed, on the zlib build string.
- **The two failures** are the variants `final-return` and `last-index-written` of
  `test_fx3_late_signal` in `tests/unit/planning/test_plan_change.py`. The test file is
  identical to `main` and all variants pass against `main` sources. Cause: the tests
  raise a signal at the line `return code` of `arci.change.check_change`. This branch
  moved that line into `_launch_campaign`, so the signal is never raised. The test has
  no platform skip. That Linux CI would be red is inferred, not observed.
- **Numerical tests that never run in CI.** 75 tracked tests in 25 files skip without
  NumPy, SciPy or agentstats. **Corrected:** 74 of them never run in CI, not 75. One
  runs in the `oracle / SciPy` job. CI has no validator job.
- **`bench.v8_native`:** exit 0, 166 passed, 0 skipped, about 180 s, in both runs.
  **Corrected:** the receipt file's hash is not reproducible, because the file holds a
  timestamp. The case digest `f47eea6e…` is identical in both runs.
- **Small-suite archive.** `runs/tuned-guard` is gitignored and absent, and no digest of
  it is stored. The command in `bench/TUNED.md` regenerated it in about 60 s (44
  scenarios, 22,000 paired draws, manifest `d43e9f34…`, identical for both agents). The
  registered check then passes: 20,000 decisions and stops matched. **That check is
  circular.** The same function writes the answers and re-reads them. It shows
  determinism, not absence of regression. A non-circular check cannot be made from the
  repository: `main` has no `bench/tuned`, so released code cannot write the archive.
  What does protect small suites is that `src/arci/suite_gate.py` and
  `src/arci/suite_stats.py` are byte-identical to `main`.
- **Wheel contents.** The wheel ships all of `src/arci`. This branch adds 11 research
  modules (3,889 lines) and changes 5 released modules. The command line and the public
  function refuse every unreleased rule with exit 3. The near-margin policies live only
  in `bench/`.
- **Import-time exposure. Corrected:** the first agent wrote that the research rules are
  reachable only through private code. That holds for running a rule. But
  `arci.outcomes` imports `arci.change_tuned` at load, and `arci check-change --example`
  ends with 6 of the 11 research modules loaded. A fault at import in research code
  would break released commands.
- **Float digests.** Integer counts are portable. The digests are not (section 4).
- **Other gaps [R].** The fit artifacts under `runs/slack_stop/` are not stored. The
  100:2 stake profile is a literal with no command. The validator environment has no
  hash-pinned requirements file. The documented commands are PowerShell. User-facing
  strings point to `python -m bench.research`, which the wheel does not ship.
- **Frozen files [N].** 99 listed, 0 hash mismatches, no difference from `main`.

## 7. The previous team's conclusions, one by one

Claims are from [SLACK_RESULTS.md](SLACK_RESULTS.md) unless marked CR for
[CENTERED_REVIEW.md](CENTERED_REVIEW.md) or P for [SLACK_PROTOCOL.md](SLACK_PROTOCOL.md).

| Claim | Verdict | Evidence in one line |
|---|---|---|
| ARCI 24.09% against K10 20.61%, lead 3.48 points on 432 alternatives | Stands | 6,243,376 against 5,342,029 of 25,920,000; integers equal on Linux |
| The win depends on the mix: +9.95 with swaps, −2.99 without, sign change near 23.1% | Stands | Recomputed twice; break-even 23.13% ± 0.06%, 14.1% to 38.6% by design |
| The selector chose the continuation rule at all four designs | Stands | Re-run reproduces the choice from the development pack |
| No development draw enters the scored estimates | Stands with a qualification | Seeds differ; the 1,084 training laws are the scored laws |
| P: no panel identifier or K10 output is used to take an action | Stands with a qualification | Literally true; at 200 tasks the bins name the panel 78–91% of the time at look 2 and 96–99% at look 16; K10 enters fitting |
| Both bets are fixed before the current outcomes | Stands | 0 mismatches in 53,760 wealth identities and 150,480 fast-path comparisons |
| Error bounds 1/40, and 1/72 and 1/50 at 200 tasks, given the conditions | Stands | 0 mismatches in exact recomputation; no rate above its bound in 120 law rows |
| All 648 directional limits passed on independent or taskwise settings | Stands | All 648 stored upper limits are inside their allowances (largest 81.67%); on review laws the largest well-estimated share of a bound is 0.65 to 0.68 |
| Shared layouts are sensitivity analyses only | Stands | Three 200:2 whole-round rates in two settings exceed their limits in the pack; both rates of the one setting drawn again stay above |
| CR: a whole-round replay exceeded the 200-task bound (F21) | Stands with a qualification | The earlier policy's figure was not re-run; this policy exceeds both limits on the same panel and design (fresh 1.49–1.50% and 2.22–2.23%) |
| Largest mean 19.29 launches; all 1,084 upper bounds at most 20 | Stands with a qualification | True on the benchmark (fresh mean of that cell 19.33); up to 30.1 launches outside it |
| K10 is the installed gate at ten runs and one look, on the same draws | Stands with a qualification | Leg exact; not at matched error: false PASS above 2.5% on 17 of 24 taskwise no-swap margin cells |
| The next target is PASS power on small diffuse losses without swaps | Stands with a qualification | Part of that deficit is K10's error level; bracket −2.54 to −0.77 |
| One guard failed; the study could not rule out a deficit above one point | Stands with a qualification | True gap −0.82 ± 0.012; the miss was 33% likely at selection |
| All 12 pooled historical endpoints positive; +3.54 on the 144 | Stands | 288 contrasts rebuild within 1e-12; one cell of 144 re-simulated |
| The summary command verifies the two report digests | Does not stand on another platform | Exit 1 on Linux; 1,349 float fields differ once the zlib string is relaxed |
| A serial replay of 540,000 campaigns matched | Stands | Re-simulated on Linux to identical counts |
| The small-suite archive reproduced all 20,000 decisions | Stands with a qualification | Archive not stored; a regenerated copy passes a circular check |
| The validator passed 299 focused tests | Stands with a qualification | The Windows count was not re-run; on Linux 301 pass and 1 fails, on the zlib string |
| Linux CI and native validation remain outstanding | Stands | CI never ran; 2 tracked tests fail locally; the `bench.v8_native` receipt passes on Linux, 166 cases |
| The study changes no public command, version or default | Stands with a qualification | Rules refused with exit 3; 5 released modules changed; research code imported at load |
| CR: research entry points stay offline (F2, F12) | Stands with a qualification | Dispatch closed; import-time exposure open |
| New seeds do not measure performance on new tasks or agents (also CR) | Stands | Outside the family the budget breaks and gaps reach −31.7 points |

## 8. Consequences for the program

For candidate design.

- A candidate must not depend on the benchmark swap size or on pass-rate bins that
  separate the panels. The frozen out-of-family suite would otherwise show the failure
  measured here. Its family 4 has the structure of the law that cost 20.3 to 25.5
  launches at the exact margin.
- The committed coin is worth 0.70 points on average on the 16 no-swap cells measured
  and cannot close the gap there. What it does not measure is the retirement rule.
- At 200 tasks the no-swap targets are stated against plain K10. With the cell law known,
  the best single-stake rule found is still about 2 points below K10 at 0.75m. Under the
  protocol, a target proved unreachable is replaced by the proven bound and reported.
  The kernel figure is the best rule found for one family of bets. It is not that proof.
- The incumbent fails criterion 3 at 100:2 and 200:3. Maps that contain it there will be
  ranked by the size of that violation.
- [T] The first prototype, held to the budget on all 1,084 settings, gained 0.86 points
  over the incumbent without swaps and 0.49 pooled. It lost 1.11 on historical settings.
  At least 7 of 16 re-drawn historical settings were more than one point below K10, and
  25 of 144 lost more than 3 points against the incumbent. Its proposal to lighten
  ARCI's variance prior was refuted by a direct test. Not evidence.

For how the next study is run and stored.

- Digest integer counts only. Recompute every bound at verification and compare decimals
  with a stated tolerance. Record separately the environment fields that must match.
- Commit the fit artifacts, the panel data and a small-suite digest made from released
  code. Add a hash-pinned validator requirements file.
- Add a Linux CI job that runs the numerical tests. Resolve the two failing tests.
- Size the selection buffer from the scored half-width. A second stage for about 55
  settings at the 700,000 cap costs up to 37M extra draws per candidate map (55 times
  680,000). The protocol must say which lower bound criterion 3 means.
- Report K10's exact-margin error beside every gap, the level comparators at 200 tasks,
  shared-round error rates beside the guarantee, and mean launches beside every
  out-of-family gap.

## What was not verified

- **The policy leg.** Every re-simulation uses the study's own `bench.slack_stop.score`.
  Neither agent re-implemented the policy. The checks on it are exact-state replays.
- **Coverage.** 101 of 1,084 cells were re-simulated. Not re-simulated: the mixture50
  layout, the 364 independent synthetic cells, 143 of 144 historical cells and all but
  two swap cells. The +40.28 points on synthetic alternatives rest on the pack alone.
- **Detection power.** With 60,000 scored draws per cell, a generator difference under
  about 0.6 points at a 10% rate would not have been flagged.
- **Receipt sections not re-executed by a verifier:** `exact`, `predictability`, `laws`
  and `adversaries` of the mathematics receipt; `bootstrap`, `k10` and `matched` of the
  re-simulation receipt. They were checked with independent code. Both receipts are
  joins of per-section runs, tied to the present code by a digest of quick-run counts.
- **Hand-copied results.** The `recorded` section of the design receipt is transcribed
  from logs. Its suite counts are stale. This report uses the verifier's.
- **The K10 copy.** The first agent's K10 copy follows the formulas of the study's own
  leg, so their 10.0M agreements are not independent evidence. The independent evidence
  for the K10 leg is the two audits against the installed package.
- **The review's own tests.** Some tests of the mathematics module assert realized
  outcomes (for example the largest residual). A regenerated receipt on other draws
  could fail them with correct mathematics.
- **Not done at all:** a refit of the lock, the full 99.6M re-simulation, a Windows run,
  a run of CI, a shallow-clone test of the panel loader, Python 3.11 or 3.14.
- **Single measurements [N1]:** the 400,000-draw and per-panel calibrations, the six
  untargeted laws and the mean-matched adversaries.
- **Not independently checked, and so left out or marked above:** the split of the 1,349
  float fields by pack, panel-naming accuracy under whole-round resampling, the count of
  settings that shifted by more than 2 standard errors, the 0.75m split at 200 tasks,
  the 24.8 launches under one adversary and the screening of 8 adversaries.
- **Not examined:** the earlier deficit of 3.20 points and the 6.68-point change, the
  simultaneous lower bounds as such (+3.44 and the others), the wrong-direction rates of
  0.038% and 0.084%, the count of settings led (253 of 432), the previous study's
  rational audit as such, and the findings of the earlier review other than F2, F12 and
  F21.
- **Limits and prototype.** Only the figures quoted above are used. The first limits
  agent's Gaussian joint model was found unreliable by its verifier and is not cited.

## How to reproduce

Environments: see [the working notes](apex_notes/README.md). From the repository root:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
PY=".venv/validator/bin/python -B"

# Mathematics: about 30 CPU-minutes (--quick: about 15 s)
$PY -m bench.apex_review_math --out NEW-math.json
# Numbers: about 22 CPU-minutes (--quick: about 10 s)
$PY -m bench.apex_review_resim --out NEW-resim.json
# Design and engineering: about 3 minutes, byte-identical to the stored receipt
$PY -m bench.apex_review_design --out NEW-design.json
# Pack-only part of the design audit: seconds, standard library only
$PY -m bench.apex_review_design --out NEW-packs.json --only lock,source,packs
# Limits receipts quoted in sections 4 and 8: about 40 s and 12 CPU-minutes
$PY -m bench.apex_limits --check bench/apex_limits.json
$PY -m bench.apex_kernel --check bench/apex_kernel.json
# Tests
$PY -m pytest -q -o addopts= -p no:cacheprovider tests/unit/apex_review \
  tests/unit/apex_limits tests/unit/apex_kernel
```

- The review modules refuse to overwrite an existing `--out` file. `--only` runs chosen
  sections and `--join` merges partial receipts. The test command gave 91 passed in
  about one minute when this report was checked.
- Receipts: [mathematics](apex_review_math.json), [numbers](apex_review_resim.json),
  [design](apex_review_design.json), [ceilings](apex_limits.json) and
  [kernel oracle](apex_kernel.json).
- The verifiers' scripts are in [the scratch archive](apex_notes/scratch-src.tar.gz)
  under `verify-review-math/`, `verify-review-numbers/` and `verify-review-design-eng/`.
  The per-panel calibration is `verify-review-numbers/v5_matched.py`. The untargeted
  laws are `verify-review-design-eng/extra.py`.
- The previous study's commands are in [its report](SLACK_RESULTS.md). On Linux its
  summary command exits 1, for the reasons in section 4.
