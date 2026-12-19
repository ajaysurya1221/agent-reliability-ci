# Exact arithmetic on synthetic development panels

These prototypes have no CI authority, live authorization or qualification. They are
offline comparisons on synthetic task grids. They do not consume saved agent results.
No part of this folder changes the CLI, the Action, an existing rule or the ledger.

Run from the checkout root in an environment with the project installed.

```sh
python -B -m bench.audit_exact.development
python -B -m pytest tests/unit/audit_exact
```

The first command emits [the development record](development.json). Its fixed seed
and scenario names are specific to development. The second checks arithmetic and
accounting without running the development simulation. No API key is needed.

## Shared assumptions

For a fixed inventory of N tasks and R rounds, each position carries a paired
candidate-minus-baseline difference D in {-1,0,1}. Each complete round includes
every task once. Latent pairs are independent across tasks and rounds, with a
stable law for each task. Within-pair dependence is allowed. The estimand Δ is
the unweighted mean of task expectations. None of these methods covers choosing
tasks, margin, rule, horizon, or pilot data after seeing outcomes.

Register a positive margin δ below one. For PASS set s=1. For BLOCK set s=−1.
Define X=(1+sD)/2 and p=(1−sδ)/2. In either direction the null is that the
suite mean of E[X] is at most p. The directional error limit is 1/40. Both
assertions are wrong at equality. Use the positive factor

    F(X) = 1 − q + q X / p,    0 < q < 1.

A missing label contributes X=0 on each side. Each factor can only decrease
relative to the complete outcomes at the same stake. A tolerance failure
overrides statistical assertions. An incomplete row or an out-of-order round
is a structural failure. The code assumes immutable task positions. No parser
or scheduler verifies task identity, execution, independent pilot sampling
or prior registration here. The design digest identifies parameters and policy
version. A single-use Session prevents rescoring through that instance. It
cannot prevent a caller from starting a new session or choosing a new rule.

## Complete-round bets and inversion

For a shared q fixed before each round, independence gives the product of the
N expected factors. By AM–GM this is at most the Nth power of their average,
which is at most one under the null. The conditional version applies given
all information used to choose the next q. In particular, the observation
process must not leak future labels. Ville's inequality permits a first
crossing of 40 at any complete round end. For fixed mixtures it applies to
the mean of the component products. In each round at least one direction
has mean completed X at most p, so all of that direction's multipliers are
at most one. There cannot be two first crossings in one round.

- `released` uses the existing equal mixture of 1/4 and 1/2. The tests compare
  both wealths with [the released arithmetic](../../src/arci/suite_stats.py).
- `c1` chooses q from N, R, δ and an independent pilot disagreement rate v.
  Set V=max(v,δ)−δ². Round (1−δ)√(7.38/(NRV)) down to the grid of 64ths,
  then clamp to [1/64,63/64]. This is a power heuristic.
- `c2` uses the same formula with one round of pilot weight and all prior
  complete rounds. It counts missing pairs as disagreements for this update.
  Both directions use the same stake throughout each round.
- C12 `lower_change` computes a one-sided 97.5% lower bound on Δ. Through
  the first stop, evaluate the PASS factors 1+q(D−t)/(1+t) for each trial
  boundary t with the **same** recorded stake sequence. Every factor has
  derivative −q(1+D)/(1+t)² ≤ 0. Crossing at t above the truth implies a
  crossing at the truth, even after taking the running maximum over rounds.
  At Δ=−1 the complete differences are always −1 and cannot cross.
  Exact binary search on a rational grid returns a conservative lower endpoint,
  including the registered −δ if crossed, or −1 when no grid point crosses.
  Negate it for an upper bound on mean loss. This applies to valid campaigns,
  including inconclusive ones, with no claim of conditional coverage given PASS.

## C3 at a single precommitted horizon

All three terminal methods use C1's **fixed** q, require exactly R complete
rounds and expose one look. Keep the independent-pair assumptions above.
No interim inspection for decisions, optional replacement, refitting, or
selection among these methods is justified. The two directions jointly
cost at most 1/20 by the union bound.

1. `terminal` compares W=∏F(X) to 40 at the cap. It measures what happens
   when the same bet loses early stopping.
2. `hinge` uses a sharper terminal threshold. For fixed c, (W−c)₊ is convex
   in each coordinate. Replace independent X values by endpoint Bernoulli
   variables of the same means using the convex secant inequality. Given b
   successes the wealth is w(b)=(1−q)^(n−b)(1−q+q/p)^b with n=NR.
   The hinge of this increasing exponential is convex in b. Averaging two
   Bernoulli rates at fixed sum increases its expectation because the coefficient
   of their product is a nonnegative second difference. Iteration and continuity
   give the binomial bound, also following [Hoeffding's Theorem 3](https://repository.lib.ncsu.edu/bitstream/1840.4/2268/1/ISMS_1955_128.pdf#page=2).
   Monotonicity allows raising the common rate to p.
   For B~Bin(n,p), take k to be its lower 97.5% quantile and c=w(k).
   The piecewise linear function h(c)=c+40 E[(w(B)−c)₊] is minimized there,
   since its right derivative is 1−40 P(w(B)>c). Compute its expectation
   exactly using tails at p and p+q(1−p) as in [terminal.py](terminal.py).
   Reject **strictly above** h(c). Markov's inequality gives the bound when
   h(c)>c. When h(c)=c, the hinge has zero expectation under the null and
   W cannot exceed c there. Equality alone could be unsafe. For example,
   n=6 and p=.6 give probability .6⁶>.025 to six endpoint successes.
3. `simplex` takes one complete-round product per round. The **increments**
   are independent with expectations at most one under the complete null.
   [Vlassis and Thomas, Theorem 1](https://arxiv.org/abs/2607.08415) gives a
   p-value from the uniform simplex volume below one for these coefficients
   and one additional zero coefficient. Divided differences compute that
   volume exactly, including repeated knots and knots at one. Missingness
   only decreases coefficients, which enlarges the volume on every path.
   A p-value at most 1/40 triggers its direction. If both trigger, retain
   both values and abstain. Combining cumulative products or adaptive bets
   this way would generally violate independence.

## Development comparison

Each row below uses the same 2,048 panels per scenario. The cap was 89 tasks
by five rounds with a five-point margin, fixed pilot v=.18 and C1 stake 9/32.
Independent Bernoulli arms had baseline success .90 and candidate success
.90, .85 or .80. Reported launches are modeled as one discovery plus two per
scored round. No commands were launched. These cases match maximum cost.
Their mean costs differ.

| Rule | Unchanged PASS | Boundary PASS / BLOCK | Ten-point loss BLOCK | Mean launches unchanged / ten-point loss |
|---|---:|---:|---:|---:|
| Released | 738 | 10 / 13 | 527 | 9.848 / 10.147 |
| C1 | 878 | 13 / 15 | 673 | 9.867 / 10.146 |
| C2 | 882 | 12 / 14 | 644 | 9.850 / 10.209 |
| Terminal | 803 | 8 / 7 | 574 | 11 / 11 |
| Hinge | 803 | 8 / 7 | 574 | 11 / 11 |
| Simplex | 893 | 12 / 8 | 667 | 11 / 11 |

A fourth boundary case has four certain losses, 84 certain ties and one
task losing independently with probability .45, otherwise tying. All six
methods were inconclusive in every draw. A paired z rule using within-task
sample variances would falsely pass whenever the last task tied five times,
an event of probability .55⁵ ≈ 5.03%. No z verdict is used in this code.

The hinge and terminal counts coincide here. The simplex comparison spends
the entire budget, while C1 and C2 can stop early. These descriptive counts
provide neither a method selection nor evidence of performance on real tasks.
Independent confirmation and independent real-agent qualification remain open.
