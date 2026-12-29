# Predictable task centering

**Research only.** These historical rules are available through the offline
[research tools](../bench/CENTERED_REVIEW.md). The public CLI and Action
accept the released default and interval rules.

`--rule centered` is an experimental option for a registered set of 100
or 200 tasks, a margin of 2 or 3 percentage points, 20 planned rounds and
`--cluster none`. It leaves the default and versions through Sparse intact.
See [the scorecard](../bench/CENTERED.md), [Sparse](STATISTICS_SPARSE.md)
and [the separate randomized runner](PAIRED_CHANGE.md).

## What a decision means

Each registered task contributes one pair per completed round. Let
Dᵢ = candidate success − baseline success, taking values −1, 0, 1. Both
binary outcomes must exist even if the grader cannot observe one of them.
Let m denote the positive margin as a fraction. PASS rejects a mean loss
of at least m. BLOCK rejects a mean loss of at most m. Equality belongs
to both nulls. The bound is per direction and campaign, including all
inspected complete rounds. Do not restart a stopped comparison or select
a winning rule, task list or margin after inspecting a prefix.

The registered application assumes fresh independent task pairs, fixed
task laws, no order effects and a stable mean. The proof needs the latent
pair differences to be conditionally independent across tasks given the
past, with the average conditional mean on the null side at **every**
reached round. Within-pair dependence and unequal task difficulty are fine.
Missing labels may depend on latent outcomes if these conditions continue
to hold. Shared incidents can violate independence even when their average
effect across many campaigns is zero. Neither monitoring nor centering
repairs that failure.

## Registered policy

The v7 rule hashes the table contents, the selection parameters and the
stopping limit. [The development lock](../bench/centered_lock.json) fixes
one policy per design. The v7 decision records exact-policy identifiers,
round digests, stakes and displayed wealth. Replay uses the original labels
in registered task order. Aggregate loss and gain counts lose the information
needed to reproduce a shift.

| Tasks | Margin | Last eligible round | Maximum launches including discovery |
|---:|---:|---:|---:|
| 100 | 2 points | 20 | 41 |
| 100 | 3 points | 16 | 33 |
| 200 | 2 points | 20 | 41 |
| 200 | 3 points | 19 | 39 |

The table horizon is always 20. No additional decision is made after
retirement. A mean launch target is an empirical design constraint. An
individual campaign may exceed 20 launches.

Let t be the number of finished rounds, N the number of tasks and Sᵢ the
sum of observed paired differences through t. An incomplete pair increments
Sᵢ by zero and still counts toward t. Define a persistent task by |Sᵢ| = t
when t > 0. If fewer than 2mN tasks are persistent, all predictions are
zero. Otherwise use Sᵢ/3 after the first round and, from the second round
onward, 3 sign(Sᵢ)/4 for persistent tasks and zero for the others.
Subtract the mean prediction from every prediction to obtain δᵢ. This
makes Σδᵢ = 0 exactly. Never clip individual shifts after centering.

The base tables and zero-stake retirement rules are those of Sparse.
When the persistent set is active after at least two rounds, subtract
t times its size from cumulative disagreements and t times its positive
count from cumulative gains **only for choosing the tables**. Select the
ordinary PASS table from 2% residual disagreement and the ordinary BLOCK
table from 1% residual gains, both over Nt. Below those thresholds use
the rare tables. Start with the ordinary tables. Keep the actual labels
in the products, raw counts, monitors and near-margin futility checks.

There is one extra futility rule. For 100 tasks at 2 points after round
three, if the persistent set is active, stop inconclusively if both wealths
are strictly below 1/2 with at least two persistent gains, or strictly
below 9/8 otherwise. Other early retirements use the Sparse bands and
distance rules. None can generate a favorable decision.

## Error bound

For sign s = +1 (PASS) or −1 (BLOCK) choose one common stake q for all
tasks in the next round. The ideal factor for task i is

```text
Fᵢ = 1 + s q (Dᵢ + m − δᵢ) / (1 − s m).
```

Take the smaller of the table action and the largest multiple of 1/64
at most (1 − s m) / [2 (1 − s m + maxᵢ s δᵢ)]. This makes every possible
factor at least 1/2, including in an adversarial completion. The cap,
predictions and table actions depend only on completed rounds.

For a missing candidate substitute 0 for PASS and 1 for BLOCK. For a
missing baseline substitute 1 for PASS and 0 for BLOCK. This gives a
pathwise lower bound on each directional factor. The observed factors
need not be independent. Bound their nonnegative product by the latent
product before using conditional independence. Given the past H, write
θ for the average of the N conditional expectations of Dᵢ. Then

```text
E[observed multiplier | H] ≤ ∏ᵢ E[Fᵢ | H]
                           ≤ [1 + s q (θ + m) / (1 − s m)]ᴺ
                           ≤ 1  whenever s (θ + m) ≤ 0.
```

The middle step is arithmetic–geometric mean and uses the exact zero sum.
The product over completed rounds is a nonnegative supermartingale under
its directional null. At N = 100 start both products at one. At N = 200
start PASS at 5/9 and BLOCK at 4/5, discarding the remainder. By Ville's
inequality a crossing of 40 has probability at most 1/40 per direction,
sharpening to 1/72 and 1/50 respectively at N = 200. Table approximation
affects efficiency. The runtime uses integer products and threshold
comparisons. Display rounding never decides a crossing.

Conflicting crossings withhold a verdict. Otherwise BLOCK takes precedence
over the cumulative missing-arm check. More than 5% cumulative missing arms
gives ERROR. A single round over 5% or a baseline shift of at least 20
points between halves from look four onward can withhold PASS. Such
vetoes only remove claims. A stopped experiment cannot supply a new look.

## Research alternative for a changing mean

[The offline prototype](../bench/average_loss.py) asks about the equally
weighted **running average of conditional means through the current look**.
It has no CI output. Fix N and m. Each sign has a uniform mixture of seven
products with q in {4, 8, 12, 16, 20, 24, 28}/64. Keep each q constant.
Divide the centered historical scores by a common predictable denominator
at least t + 4, increasing it as needed to maintain the same half-factor
floor at the largest stake for both signs. Each component starts at one.

Let θᵣ be the mean conditional difference after conditioning on the past
and any pre-assignment environment in round r. Assume conditional task
independence given that information. From the preceding bound and
1 + x ≤ exp(x), the conditional expected multiplier is at most
exp[N s q (θᵣ + m)/(1 − s m)]. Thus each raw wealth divided by

```text
exp[N s q Σᵣ (θᵣ + m) / (1 − s m)]
```

is a nonnegative supermartingale when the environments are included in
the filtration. Taking the conditional expectation over the next
environment preserves this inequality. A fixed convex combination of
these compensated products is also a nonnegative supermartingale.
Whenever the running average is on the wrong side for a claim, every
displayed compensator is at most one. A raw mixture crossing at such a
time therefore implies a compensated crossing. This gives the same 1/40
directional bound across looks. The compensators are proof devices and
need no estimation.

Changing the stake inside a component would generally weight rounds
unequally and break this argument. This result concerns the observed
prefix of environments. It cannot infer incident-free performance or
future reliability. A later shift may reverse the running mean. Do not
carry a previous claim forward to that later prefix.

## Where the ideas come from

Most parts of this rule are known. This list names published work in which they appear. The code was
not always written from these papers. Numbers of equations and theorems belong to the named arXiv
version.

- **Bets that multiply:** Waudby-Smith and Ramdas (2024), "Estimating means of bounded random
  variables by betting", [arXiv 2010.09686v7](https://arxiv.org/abs/2010.09686v7), equation 23 and
  proposition 2. The step from there to the error limit is their theorem 1. They have one stream of
  results and no shifts.
- **A prediction for each task, subtracted and added back on average:** Waudby-Smith, Wu, Ramdas,
  Karampatziakis and Mineiro (2024), "Anytime-valid off-policy inference for contextual bandits",
  [arXiv 2210.10768v3](https://arxiv.org/abs/2210.10768v3), equation 10 and theorem 1. Their average
  is over the actions of a policy, not over tasks. That any prediction from the past keeps the error
  limit, if it stays in the range of the results, is also in Howard, Ramdas, McAuliffe and Sekhon
  (2021), "Time-uniform, nonparametric, nonasymptotic confidence sequences", [arXiv
  1810.08240v10](https://arxiv.org/abs/1810.08240v10), theorem 4 and equation 25.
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
  The error bound above holds for any tables that are fixed before the campaign, good or bad.
- **Stopping early without a verdict:** Section 3.2 of arXiv 2605.28653v1 puts the choice to stop
  without a result into the same backward calculation. Section 3.4 says that the limit on wrong
  results holds whether or not such a stop is obeyed.
- **The worst possible value for a missing label:** Horowitz and Manski (2000), "Nonparametric
  analysis of randomized experiments with missing covariate and outcome data", [Journal of the
  American Statistical Association 95](https://doi.org/10.1080/01621459.2000.10473902). They bound
  success rates, without bets.
- **The alternative for a changing mean:** An average of products with constant stakes is called
  "Grid Kelly betting" in appendix B.6 of arXiv 2010.09686v7. A limit for the running average of
  conditional means is theorem 4 of arXiv 1810.08240v10. Mineiro (2022), "A lower confidence
  sequence for the changing mean of non-negative right heavy-tailed observations with bounded mean",
  [arXiv 2210.11133v1](https://arxiv.org/abs/2210.11133v1), equation 1, has a product of bets with
  one constant stake, times an exponential with the conditional means in it, like the compensator
  above. The step from a raw to a compensated crossing is in the proof of theorem 3 of Choe and
  Ramdas (2024), "Comparing Sequential Forecasters", [arXiv
  2110.00115v6](https://arxiv.org/abs/2110.00115v6). Their wealth is an exponential, not a product
  of bets.

We found no source for the choice between tables by past disagreement. The closest is the learned
rule in section 4.3 and appendix E.3 of arXiv 2603.19551v2. Its stake also depends on the mean and
the spread of the past results. We have not found this exact combination in print either. Our search
was not complete, and we do not claim that the rule is new.
