# Low-disagreement performance limits and terminal PASS proof

The [certificate](low_limits.json) bounds **correct directional decisions** on
24 equally weighted, independent-round alternatives. An oracle may know the
alternative and only has to control error under one feasible boundary law per
cell. These are generous limits on what a blind, contract-valid policy can do.

| Alternative loss / margin | 9 paired rounds | 10 paired rounds | 20 paired rounds |
| --- | ---: | ---: | ---: |
| 0.50 | 69.8550–69.8571% | 73.8804–73.8817% | 93.0671–93.0680% |
| 0.75 | 20.5785–20.5801% | 22.6467–22.6488% | 42.0999–42.1029% |
| 1.25 | 20.6010–20.6025% | 22.4083–22.4107% | 39.2559–39.2589% |
| All | 37.0115–37.0132% | 39.6452–39.6471% | 58.1409–58.1432% |

Each interval encloses the optimal randomized fixed-sample power for these
specific pairs of simple hypotheses. Only the upper endpoints constrain ARCI.
Ten paired rounds with one discovery cost 21 launches. The ten-round column
cannot rule out a stronger adaptive procedure.

**With up to 20 rounds and at most 9.5 rounds on average, the mean correct
decision rate is at most 53.0064%.** This is a one-sided bound. It allows
unrestricted reallocation across the 24 settings, even reallocation that an
actual launch ledger would prevent. It provides no evidence of attainability,
relative K10 error, or a production improvement.

## Scope

A cell key is `population/tasks/margin-points/quarters`. For each of D and B,
use 100 or 200 tasks, margin `m` of 2 or 3 percentage points and true loss
`theta = m/100 * quarters/4` for quarters 2, 3 and 5. In D, four fifths of
baseline pass probabilities are 9969/10000 and the rest are zero. In B, four
fifths are one, one twenty-fifth are one half, and the rest are zero.
Candidate probability is baseline probability times `1 - theta/mean(baseline)`.
Under P, arms, tasks and completed rounds are independent. The labels are
loss (old succeeds and new fails), gain, both succeed and both fail.

Each recorded Q is a product across tasks with independent rounds and exact
mean old minus new of `m/100`. Within a pair Q may couple the arms. Its support
and conditional tie probabilities match P. The full label likelihood ratio
therefore depends on counts of loss, gain and tie in each homogeneous group.
For a correct declaration A, require `Q(A) <= alpha` in every cell. At 100
tasks alpha is 1/40. At 200 tasks it is 1/72 for PASS (quarters 2, 3) and
1/50 for BLOCK (quarters 5). A test controlling these directional nulls must
control each such Q. No claim requires Q to be least favorable.

The test can see the full labels, use private randomness and condition on
history or discovery with the same distribution under P and Q. The paired
rounds must remain fresh under this conditioning. The certificate does not
cover extra informative observations, a different horizon, or smaller per-round
launch costs. It does not pool alpha between campaigns.

Starting empty, the ledger allows at most 20K launches through campaign K.
With one discovery and two launches per completed pair this gives a mean of
at most 9.5 pairs over that prefix. Use the equal-weight bound on prefixes
having that composition, or in expectation under uniform sampling. An arbitrary
window beginning with credit may spend 20K + 60. The same price argument then
adds at most `30 * 0.01708379 / K` in probability to the stopping bound, capped
by the 20-round limit. A subset of a mixed stream may draw on savings from
other workloads. The 9.5 mean must be established for the population being
bounded before applying the 53.0064% number to that subset.

## Why the stopping bound holds

Write R for the one-round Q/P likelihood ratio, r for its running product and
T for the number of completed rounds. For each cell choose any nonnegative
multiplier lambda and use one common nonnegative price c per paired round.
The bounded stopping identity gives `Q(A) = E_P[r_T 1_A]`. Paying for both
constraints gives the upper bound

```
g(r)    = max(0, 1 - lambda r)
W_20(r) = g(r)
W_t(r)  = max(g(r), E_P W_(t+1)(r R) - c)
P(A)   <= lambda alpha + W_0(1) + c E_P[T].
```

Fresh rounds make future ratios independent of the full history. Backward
induction permits either declaration or retirement at any point, including
round zero. Averaging the last line gives the reported bound by replacing
`c mean E_P[T]` by `9.5 c`. There is no null cost constraint. The stored
`stopping_term_upper` omits the shared cost and is **not a per-cell ceiling**.

## Independent numerical enclosure

[low_limits.py](low_limits.py) uses the earlier tilt and an FFT-based search
only to propose feasible Q and prices. Verification reconstructs the exact P
laws and checks Q directly, then recomputes all numbers without that search.
A poor price weakens the bound without compromising its direction.

1. Enumerate loss and gain counts of each task group with exact integer
   multinomial weights. Use the lattice `(193/192)^j`. A floating logarithm
   proposes an index, and exact fractions correct it and split the true group
   ratio between adjacent points preserving its conditional mean. Independent
   splits preserve the mean of the product. Every W is convex, nonincreasing
   and in [0, 1], by induction. Conditional Jensen therefore raises the
   continuation value. The split chain stays on the lattice.
2. Truncate each mass **down** to units of `1/2^36`. Apply the same flooring
   to convolutions. The product of two mass arrays is evaluated by splitting
   one into its high bits and low ten bits. The convolved high part plus
   carried low part is at most `2^62`, and the low part at most `1023 * 2^36`.
   The final right shift by 26 gives exact downward rounding. Every coefficient
   is nonnegative. No FFT or floating arithmetic enters this calculation.
3. At fixed horizon, revealing the split ratio only helps a simple test. It
   preserves null probabilities for rules ignoring the split. Reduce retained
   null costs further by bounding each lattice ratio downward, starting at one
   and multiplying or dividing by the lattice base away from index zero with
   floors at scale `2^80`. Give all omitted alternative mass free power. The
   fractional knapsack in ascending cost per unit power yields an upper bound.
   For a lower bound, sum the lower-neighbor indices as a coarsened statistic,
   under both P and Q. Charge all omitted Q mass against alpha, take the
   affordable prefix and randomize the last bin. Count only retained P mass.
   This feasible simple test need not control the entire composite null.
4. For stopping, use indices from −2304 to 1920 and value units of `1/2^26`.
   Bound terminal rewards up with the lower ratios. Pad below the lattice
   with one and above it with the upper value at the last grid point by
   monotonicity of the true value. Give missing mass value one at every
   step. Integer correlations plus this allowance are at most `2^62` before
   adding at most `2^36 - 1` for the upward division. Round the price down
   and each continuation up. Take the maximum with the terminal payoff.
5. Round reported rates outward in millionths of probability. Tests compare
   the enclosures to full four-label word enumeration and a separate scalar
   Bellman recursion, and check integer arithmetic at the mass limits.

## Terminal PASS factor

This separate result applies to the taskwise contract regardless of D/B
frequencies. Condition on everything available **before** the final paired
round. Under the PASS null, mean expected old minus new is at least `m/100`.
Let `L` count old successes paired with new failures. Its independent Bernoulli
indicators have probabilities p_i satisfying

```
sum p_i >= sum E[old_i - new_i] >= mu = n m / 100.
```

The first inequality follows because old minus new is the loss indicator
minus the gain indicator. Allow arbitrary dependence of old and new within
each task. Let `L_adverse` upper-bound L pointwise by counting a loss whenever
the observed labels allow one. This remains conservative with missing labels.
Any stronger product vetoes still apply.

For the four registered designs and integer `0 <= k < mu`, the exact
supremum of `Pr(L <= k)` is `B = Pr(Binomial(n, m/100) <= k)`. The finite
proof used by [tail](low_limits.py) is as follows.

* The event is decreasing in each Bernoulli probability. Lower the total
  mean to mu. A maximum exists by compactness. Choose a maximizer with the
  fewest probabilities strictly inside (0, 1).
* Holding two interior probabilities' sum fixed, the CDF is affine in their
  product. This follows by conditioning on all other indicators. At two
  unequal interior probabilities the derivative of their product along
  this line is nonzero. An interior maximum therefore requires a zero
  coefficient. Move one to a boundary without changing the value, contradicting
  minimality. Thus all interior probabilities of this maximizer are equal.
* With d certain losses and h interior tasks the only remaining distribution
  is `d + Binomial(h, (mu-d)/h)`. For d greater than k or all deterministic
  outcomes the lower tail vanishes. The helper enumerates `0 <= d <= k`
  and `mu-d < h <= n-d` in rational arithmetic for all 15 valid cutoffs.
  Every CDF is at most B, attained by d = 0 and h = n. The tests recheck
  the inequalities via a separate integer recurrence.

For any predictable eligible k the factor

```
1/64 + 63/(64 B) * 1{L_adverse <= k}
```

has conditional expectation at most one. The largest k whose winning factor
reaches the wealth threshold may be selected from pre-round wealth. Use
exact comparisons or conservative rounding for that choice and for crossing.
Replace the final PASS factor or use a predictable convex mixture. Multiplying
by another factor computed on the same observations has no such proof.
A predictable fallback to the ordinary valid bet is safe. The result assumes
conditional task independence and makes no claim for shared shocks or
arbitrary cross-task dependence.

## Scope of the one-round bound

The fixed-mean extremal reduction is a special case of
[Hoeffding's theorem](https://doi.org/10.1214/aoms/1177728178). For the
binomial lower-tail comparison use integer cutoffs at most the mean minus
one. The four implemented designs have integral means. For nonintegral
means merely being below the mean is insufficient. With probabilities
1 and 1/2 the probability of at most one success is 1/2, exceeding 7/16
for two identical probabilities of 3/4.

The bound cannot be pooled across adaptively generated rounds. With two
tasks of mean total loss one, use independent fair loss coins initially.
After zero losses use one deterministic loss next, otherwise repeat the
fair experiment. At most one loss over both rounds has probability 3/8,
exceeding the pooled binomial probability 5/16. See the separate
[gain-sensitive certificate](frontier/PAYOFF.md).

## Reproduction

Use the existing isolated validator environment with one numerical thread.
The check requires NumPy. Only searching for new prices requires SciPy.

```text
python -B -m bench.low_limits --check bench/low_limits.json
python -B -m pytest -q -p no:cacheprovider tests/unit/low/test_limits.py
python -B -m bench.low_limits --out NEW.json
```

The last command writes a fresh file. No panel data, scored artifacts,
evaluation draws, model calls or network access enter these calculations.
