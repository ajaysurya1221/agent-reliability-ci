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
