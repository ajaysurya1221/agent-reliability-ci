# Centered-v2 statistical contract

The research rule uses one of four [locked policies](../bench/v8_lock.json).
The schema is `arci-change/8` and the betting version is `centered/2`.
The [v7 contract](STATISTICS_CENTERED.md) continues to govern older evidence.
See [the new scorecard](../bench/V8_SCORECARD.md) and
[release status](../bench/V8_VALIDATION.md) before using any results.

## What the bound covers

Fix the tasks, their order, the margin m, the experiment and the rule before
observing outcomes. At each complete round, let Dᵢ equal candidate success
minus baseline success for task i. Both binary labels must exist even when
unobserved. Conditional on the entire past, assume the **latent pairs are
independent across tasks** and have stable task laws. Dependence between the
two arms of one pair is allowed. For the proof it suffices that the conditional
mean of the task average stays on the relevant null side at every reached
round. A time average that crosses the margin during a campaign does not suffice.

PASS tests average loss ≥ m. BLOCK tests average loss ≤ m. Both nulls
hold at equality. The past includes all earlier outcomes, missingness,
assignment randomness, ordering and all other information available at
the pre-round decision. In particular, it excludes current labels.

| Tasks | False PASS | False BLOCK | Either at equality, union bound |
|---:|---:|---:|---:|
| 100 | 1/40 | 1/40 | 1/20 |
| 200 | 1/72 | 1/50 | 61/1800 |

The bounds apply to one preregistered campaign with arbitrary inspection
at completed rounds. A simultaneous crossing triggers a defensive hold.
A sole BLOCK crossing takes precedence over the missing-arm ERROR check.
Operational failures remain visible independently of the statistical result.
This guarantee does not cover screening across several rules, restarting a
stopped run, changing tasks during the run, or correlated outages. The
[paired runner](PAIRED_CHANGE.md) has additional assumptions. Grouping
requests into waves alone does not establish the required independence.

| Tasks | Margin | Last round | Maximum launches | Initial PASS | Initial BLOCK |
|---:|---:|---:|---:|---:|---:|
| 100 | 2 points | 19 | 39 | 1 | 1 |
| 100 | 3 points | 20 | 41 | 1 | 1 |
| 200 | 2 points | 20 | 41 | 5/9 | 4/5 |
| 200 | 3 points | 19 | 39 | 5/9 | 4/5 |

All plans use 20 scheduled rounds and independent tasks. Earlier stops are
part of the registration. Cost includes one discovery launch and two per
observed round. A 20-launch **mean** is an empirical target for named
workloads. Individual runs can cost more.

## The update and proof

Use sign s = +1 for PASS or −1 for BLOCK. Set a common stake q = a/64
for all N tasks, where a lies in 1 through 32. Each side chooses both
its stake and a vector of shifts δ before the next round. A retired side
has q = 0 and contributes the constant one. For the other sides use

    Fᵢ = 1 + s q (Dᵢ + m − δᵢ) / (1 − s m).

For a vector of raw predictions h, work in signed coordinates yᵢ = s hᵢ.
Set U = (1 − s m)(32/a − 1). Choose the projection

    xᵢ = min(U, yᵢ − λ),    Σ xᵢ = 0,    δᵢ = s xᵢ.

The implementation sorts distinct scores, pins the largest violating
groups at U and solves again for a common λ on the remaining coordinates.
When a = 32 the unique feasible vector is zero. Otherwise U > 0 and the
sum decreases continuously from NU to below zero, with strictly negative
slope around the root. The linear equation on the last free set gives an
exact rational solution. Each free coordinate has the same adjustment,
and the adjustment on each pinned coordinate is at least as large. These
are the optimality conditions for least squared change subject to the two
constraints. Separately clipping a centered vector could break the zero sum.

The worst possible observation has s Dᵢ = −1. Thus

    Fᵢ ≥ 1 − q [1 + U/(1 − s m)] = 1/2.

Under the relevant null, s times the conditional average of Dᵢ + m is
nonpositive. Since the shifts sum to zero and q is common to all tasks,
the average of the conditional factor expectations is at most one.
Conditional independence gives the product of those expectations for
the expected round product. The arithmetic–geometric mean inequality
bounds this product by one. Multiplying successive round products
therefore gives a nonnegative supermartingale. By Ville's inequality
the probability of ever reaching 40 is at most initial wealth divided
by 40. This argument holds for each predictable table, including poorly
estimated tables. Its inputs exclude the current round.

If labels are missing, use the smallest possible difference for PASS
and the largest possible difference for BLOCK, respecting any known arm.
By monotonicity and positivity each observed product is bounded by the
latent product for the **same past and same action**. This argument permits
selective hiding under the stated latent assumptions. It does not compare
entire trajectories whose later actions would diverge after imputation.
The missing pair increments its task history by zero. The attempt still
counts, and the existing error, baseline, simultaneous-crossing and
retirement checks can suppress decisions. A monitor cannot certify these
assumptions or turn an inconclusive result into a claim.

## Predictable state

After t rounds let Sᵢ be the sum of observed paired differences on a task.
For t > 0 a persistent sign satisfies |Sᵢ| = t. The table chooses zero
prediction, persistent signs scaled by 1/3 after one observation and 3/4
later, or full persistent signs. A research ablation also evaluates
Sᵢ/(t+2). Every nonzero forecast is projected separately for its side.

The table indexes time, side, a past-disagreement category, and the clipped
ceiling of 32 log₂(40/wealth) in 0 through 320. Distinguish persistent
sets of at least 2mN tasks, splitting those with at least mN/2 positive
tasks. Once active after two or more rounds, subtract t times the persistent
count from observed disagreements for this category only. Otherwise use
all disagreements for PASS and twice the count of gains for BLOCK. The
rate denominator is Nt. Breakpoints are 1.25%, 3.5%, and, after the second
round, 5.5%. The first action uses a fixed starting category. A zero
action permanently retires a side. If the other side has reached the last
distance bin, retire both. The four locked policies use no extra gap band.

The training process uses approximate values for choosing actions.
Runtime products, shifts, distance tests and crossings use integer or
rational arithmetic. Use the original ordered pairs to replay a decision.
The displayed wealth and aggregate counts cannot reproduce the action.
A policy mismatch must fail closed. An exploratory equal mixture averages
two next-round products with weights fixed in advance, which preserves
the conditional expectation bound by linearity. Choosing whichever product
is larger after seeing the labels would invalidate that argument.

## Where the ideas come from

Most parts of this rule are known. This list names published work in which they appear. The code was
not always written from these papers. Numbers of equations and theorems belong to the named arXiv
version.

- **Bets that multiply:** Waudby-Smith and Ramdas (2024), "Estimating means of bounded random
  variables by betting", [arXiv 2010.09686v7](https://arxiv.org/abs/2010.09686v7), equation 23 and
  proposition 2. The step from there to the error limit is their theorem 1. They have one stream of
  results and no shifts. The exploratory mixture of two next-round products has the form of equation
  48 in their appendix B.8.
- **A prediction for each task, subtracted and added back on average:** Waudby-Smith, Wu, Ramdas,
  Karampatziakis and Mineiro (2024), "Anytime-valid off-policy inference for contextual bandits",
  [arXiv 2210.10768v3](https://arxiv.org/abs/2210.10768v3), equation 10 and theorem 1. Their average
  is over the actions of a policy, not over tasks. That any prediction from the past keeps the error
  limit, if it stays in the range of the results, is also in Howard, Ramdas, McAuliffe and Sekhon
  (2021), "Time-uniform, nonparametric, nonasymptotic confidence sequences", [arXiv
  1810.08240v10](https://arxiv.org/abs/1810.08240v10), theorem 4 and equation 25.
- **The projection of the shifts:** With zᵢ = U − xᵢ this is the projection onto the simplex zᵢ ≥ 0,
  Σ zᵢ = NU. Duchi, Shalev-Shwartz, Singer and Chandra (2008), ["Efficient projections onto the
  ℓ1-ball for learning in high dimensions"](https://doi.org/10.1145/1390156.1390191), figure 1, have
  the method that sorts. The optimality conditions, there for a sum of one, are equations 2a to 2e
  in Wang and Carreira-Perpiñán (2013), "Projection onto the probability simplex: An efficient
  algorithm with a simple proof, and an application", [arXiv
  1309.1541v1](https://arxiv.org/abs/1309.1541v1).
- **One common stake for tasks with different means, and the step from the geometric to the
  arithmetic mean:** Hoeffding (1963), "Probability inequalities for sums of bounded random
  variables", [Journal of the American Statistical Association
  58](https://doi.org/10.1080/01621459.1963.10500830), equation 4.5. The common number there is the
  exponent h, not a stake.
- **The same setting:** Gao and others (2026), "Anytime-valid LLM leaderboards via
  benchmark-weighted and block-factorized e-processes", [arXiv
  2609.32248v2](https://arxiv.org/abs/2609.32248v2). They also repeat a fixed set of tasks, test
  only the average, allow a margin, use one common stake for tasks of equal weight and predict each
  block of tasks from its earlier rounds. Their factor is an exponential with a penalty for the
  squared error of the prediction, and their stakes come from a fixed grid.
- **The limit over all looks:** Ville (1939), ["Étude critique de la notion de
  collectif"](https://www.numdam.org/item/?id=THESE_1939__218__1_0), chapter V, theorem 1, for a
  martingale that starts at one. The form used here, for a supermartingale with any start, is lemma
  1 in Howard, Ramdas, McAuliffe and Sekhon (2020), "Time-uniform Chernoff bounds via nonnegative
  supermartingales", [arXiv 1808.03204v9](https://arxiv.org/abs/1808.03204v9).
- **A stake from the wealth and the rounds that are left, by working backward from the last round:**
  Baas, ter Schure and van Rosmalen (2026), "Adaptive clinical trials based on design-optimal
  e-values with automatic curtailment: An application to single-arm trials with binary data", [arXiv
  2605.28653v1](https://arxiv.org/abs/2605.28653v1), equations 6 to 8. Their appendix A.2 also
  weighs the length of the trial against its power. Taga, Oymak and Shekhar (2026), "Learning to Bet
  for Horizon-Aware Anytime-Valid Testing", [arXiv
  2603.19551v2](https://arxiv.org/abs/2603.19551v2), equation 2. Both have one stream of results.
  The proof above holds for any tables that are fixed before the campaign, good or bad.
- **Stopping early without a verdict:** Section 3.2 of arXiv 2605.28653v1 puts the choice to stop
  without a result into the same backward calculation. Section 3.4 says that the limit on wrong
  results holds whether or not such a stop is obeyed.
- **The worst possible value for a missing label:** Horowitz and Manski (2000), "Nonparametric
  analysis of randomized experiments with missing covariate and outcome data", [Journal of the
  American Statistical Association 95](https://doi.org/10.1080/01621459.2000.10473902). They bound
  success rates, without bets.

We found no source for the past-disagreement categories of the table, which pick the stake and the
prediction together. The closest is the learned rule in section 4.3 and appendix E.3 of arXiv
2603.19551v2. Its stake also depends on the mean and the spread of the past results. We have not
found this exact combination in print either. Our search was not complete, and we do not claim that
the rule is new.
