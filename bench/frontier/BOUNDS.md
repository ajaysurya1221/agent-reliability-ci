# Adaptive limits and same-witness K10 checks

These are mathematical upper bounds and a development-only sensitivity
analysis of PR #95's two difficult cells. The target is a correct PASS at
1.5 points of loss, 200 tasks and a two-point margin. The PASS level is
1/72. The [alternative and original tilted witness](../LOW_LIMITS.md)
specify the **full joint pair** law in each task group. No candidate is
selected or qualified here.

## What the numbers permit

The [adaptive certificate](bounds.json) covers up to 20 paired rounds.
Each budget below is an assumed **upper bound on expected rounds under the
alternative**. The two scenarios 10.32 and 7.8 approximate the observed
spending of PR #95. They do not establish a population spending guarantee.

| Population | Mean round budget | Simple witness upper | Adaptive upper |
|---|---:|---:|---:|
| D | 9.5 | 36.8762% | 36.7946% |
| D | 10.32 | 38.5993% | 38.5019% |
| D | 20 | 46.9850% | 46.5578% |
| B | 7.8 | 22.6795% | 22.6666% |
| B | 9.5 | 24.9783% | 24.9597% |
| B | 20 | 29.6509% | 29.5834% |

One discovery and two launches per pair yield 9.5 mean rounds for a
homogeneous stream starting empty. A subset of a mixed stream may spend
more or less. Replacing two terms in the [original 24-cell
bound](../low_limits.json) at its **common** price gives a 53.0007% pooled
upper bound for a 9.5-round average across all 24 equally weighted cells.
The JSON entries labelled `common` omit the shared cost term. They must
never be quoted as individual ceilings. The pooled calculation reuses the
pinned bounds for the other 22 cells and rounds the improvement down.

None of the adaptive upper bounds falls below K10's simultaneous lower
confidence bound. The B comparison has little slack at 7.8 mean rounds. No policy attaining these ceilings is known here.
They allow knowledge of the alternative, unrestricted stopping through round
20 and a relaxation of the ledger. No inference about the corresponding
blind minimax optimum or impossibility at a different allocation follows.

## One fixed look against the actual witnesses

The [K10 diagnostic](bounds_k10.json) uses fresh PCG64 streams for six laws
of 300,000 independent campaigns each. For each population they are the
alternative, proportional thinning at the exact margin and the original
tilted product witness at the exact margin. The latter preserves coupling
within task pairs using a single integer categorical draw. Separate draws
for old and new would change that law. All methods see the same first ten
rounds. The locked agentstats 0.14.0 adapter checks against the installed
package, and the two adjusted arms reuse [previously calibrated
thresholds](../LOW_K10.md) without refitting.

| Population | K10 PASS, alternative | K10 PASS, diffuse null | K10 PASS, tilted null | Adjusted PASS, tilted null |
|---|---:|---:|---:|---:|
| D | 36.234% | 3.304% | 3.316% | 1.441% |
| B | 22.521% | 2.748% | 2.784% | 1.367% |

Simultaneous 95% Clopper–Pearson intervals for raw tilted-null PASS are
3.2127–3.4222% and 2.6892–2.8817%, respectively. The Bonferroni allocation
is 0.05/72 per tail across two populations, three laws, three methods, two
directions and both tails. These numerical intervals describe Monte Carlo
error within this diagnostic. They are separate from the integer proof.

Under **that same tilted null**, plug-in Neyman–Pearson optima at the raw
K10 PASS estimates are 36.5539–36.5562% D and 22.9688–22.9708% B. To account
for sampling error, bracket the optimal power at both ends of the size
interval by monotonicity and divide the alternative PASS interval by this
outer bracket. K10 achieves at least 96.89% D and 95.06% B of its
ten-round simple-witness optimum at its own error rate, subject to the
stated simultaneous coverage. At 1/72 the fixed ten-round upper bounds are
23.5798% and 15.1464%. These comparisons support the relevance of differing
error allowances. They do not identify a unique cause for a variable-cost
sequential gap or turn an adjusted fixed-look test into an anytime rule.

## Why the adaptive calculation bounds every eligible policy

Require control under each null whose conditional distribution in each
round has independent tasks and expected total loss minus gain equal to
four. The null can depend on the observed history. The alternative P has
independent rounds. History supplied before evaluation and private randomness
have no extra information about the hypothesis. Full task labels are visible.
The proof does not apply to a weaker contract requiring control only under
stationary independent rounds.

Let A be PASS and T the number of paid pairs. Fix nonnegative multipliers
lambda and c. With h rounds remaining and a nonnegative number r, define

```
U_h(r) = sup_policy [P(A) - c E_P T - lambda r sup_Q Q(A)]
g(r)   = max(0, 1 - lambda r)
```

Here Q ranges over adaptive strategies using the finite menu of one-round
witnesses. For each fixed policy the expression inside the brackets is
affine and nonincreasing in r. Thus U is convex, nonincreasing and in
[0,1]. Every eligible policy at budget b has power at most

```
U_20(1) + lambda / 72 + c b.
```

With R_q the full-label one-round likelihood ratio q/P, backward induction
uses the inequality

```
U_0(r) = g(r)
U_h(r) <= max(g(r), min_q E_P U_(h-1)(r R_q) - c).
```

Indeed for any continuing policy, choose a first q, then maximize its null
PASS probability separately after each possible observation. The conditional
continuation policy is one of those in the supremum defining U at the new
ratio. Taking the tightest first q gives the inequality. A private randomized
choice to stop or continue gives at most the maximum of the two branch
bounds. The null needs only the policy and observed history. For the
continuing branch it can calculate conditional private-choice probabilities
without observing the private seed. This argument uses no minimax equality.

### Witnesses and numerics

Each menu includes the tilt, shifts within and across groups, and known
concentrations of loss. Additional hidden assignments put d deterministic
losses in a uniformly random subset of the 160 high-baseline tasks. The
others share the remaining loss and gain probability mass. All components
have exact total expected net loss four. The hidden mixture can induce
dependency, but can be sampled in advance by drawing a permutation for
every possible history. Every fixed tree then satisfies conditional task
independence. Control of all such trees implies control of their average.
The likelihood uses the **marginal** count law. Conditional on counts,
exchangeability and the unchanged conditional tie law give the same
distribution over full labels under P and the mixture.

Use the integer lattice, mass truncation, endpoint allowances and
arithmetic from [the original verifier](../LOW_LIMITS.md). A mean-preserving
ratio split increases the expectation of the **true convex U** by Jensen.
Upper grid values from the preceding step then dominate the split expectation
for each q, so their minimum still gives an upper bound. The computed minimum
of convex functions need not itself be convex. The proof never assumes it is.
For zero likelihood or truncated mass the verifier pays one.

Any chord through two upper values bounds U between the knots. The routine
tightens bounds at grid indices j with endpoints j−d and j+d for dyadic d.
With lattice base a the left weight is a^d/(1+a^d). Take prefix minima
by monotonicity and round the larger left value's weight up in units of
2^-30. Values use scale 2^26, keeping weighted sums within 2^56 before
upward division. The solver uses floating point only to propose multipliers.
All reported certificate endpoints are rounded up in millionths.

## Reproduction

Use the existing numerical validator with one numerical thread. The first
command verifies the inherited pooled terms. The next two verify the fresh
certificates and draws. Use `--out` with a new path for fresh artifacts.

```text
python -B -m bench.low_limits --check bench/low_limits.json
python -B -m bench.frontier.bounds --check bench/frontier/bounds.json
python -B -m bench.frontier.bounds_k10 --check bench/frontier/bounds_k10.json
python -B -m pytest -q -p no:cacheprovider tests/unit/frontier/test_bounds.py
```
