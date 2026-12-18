# Development probe for the last two pairs

This isolated analytic experiment asks how a deterministic PASS action at
200 tasks and a two-point margin can protect the easier 0.50× laws while
improving 0.75×. It reads no evaluation or qualification outcomes. The
domain is `arci-robust-lab/two-pair-mixture/1`.

## What changed in the model

Start from a hypothetical seven-pair prefix and an independently specified
remaining normalized PASS capital. Use an equal prior on the six D and B
working laws at 0.50×, 0.75× and 1.25×. Update on each earlier pair's loss
and gain counts. Repeated task probabilities come from
[`Cell.types`](../../low_limits.py). No policy can see the law label.

* The product comparator selects a stake in 0–63, including a cash hold.
* The additional menu uses three concave utility proxies to fit cone LP
  proposals to the posterior mixture of the four PASS alternatives. Each
  proposal must pass the full integer cone and shifted-binomial price checks.
  It also offers each affordable RESERVE terminal staircase.
* For a table M with exact null price C ≤ w, the purchased capital is
  t + (1−t)M where t = (w−C)/(1−C). Its null expectation is at most w. The
  integer implementation is tested against `reserve.Purchase`. The common
  product comparator uses the existing exact factors. Prices and crossings
  never depend on a floating LP objective.
* For each subsequent count pair the controller first checks for an
  immediate crossing. Otherwise it updates the posterior and selects a
  final action from the same 32 certified binary events, or retires.
  Affordability uses integer cross-products, with equality allowed.
  An observation outside the modeled support cannot induce a new bet.
* The objective pays one for crossing on the four PASS laws and zero on
  the two adverse laws. It charges the original nine-pair deadline fee of
  890/10,000 per additional pair under all six laws. Each first action is
  ranked by its own continuation. Retirement has value zero.
* The protected menu accepts a switch only if each of the four modeled
  PASS probabilities can be bounded below by the comparator's upper bound.
  A separate stricter diagnostic also requires no increase in either
  adverse law's wrong-PASS probability. This diagnostic is local. It cannot
  establish the registered whole-campaign BLOCK guard.

## Six synthetic states

The first two columns specify the same loss and gain counts repeated
seven times, and the hypothetical normalized capital. These fixed states
are probes. They carry no estimate of their prevalence or reachability
under Bellman. Entries below are changes from the best product action to
the protected action in percentage points, conditional on continuing.
The spending columns are changes in expected future pairs on 0.75×.

| Earlier (L,G) | Capital | Action | D 0.75× | B 0.75× | D 1.25× wrong PASS | B 1.25× wrong PASS | D pairs | B pairs |
|---|---|---|---:|---:|---:|---:|---:|---:|
| (3,0) | 1/4 | LP 1.0 | +3.90 | +3.91 | +2.98 | +2.27 | −0.381 | −0.488 |
| (3,0) | 1/8 | LP 0.7 | +2.44 | +1.78 | +0.73 | +0.68 | −0.182 | −0.119 |
| (3,0) | 1/16 | Product 44 | 0 | 0 | 0 | 0 | 0 | 0 |
| (5,2) | 1/4 | Product 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| (5,2) | 1/8 | LP 1.0 | +3.59 | +2.58 | +0.18 | +0.57 | +0.102 | +0.077 |
| (5,2) | 1/16 | Both retire | 0 | 0 | 0 | 0 | 0 | 0 |

All six states retained the product comparator under the stricter
diagnostic. At (5,2) and 1/16, even the best additional action has
negative value. The CLI retains its hypothetical crossing and cost if
forced to continue and marks `would_retire`. The final row here uses the
actual retirement choice.

**Implication.** Protecting easy PASS cases alone leaves a real tradeoff.
Test joint PASS and BLOCK continuation, including the campaign's existing
veto, error and conflict precedence, before evaluating a successor on fresh
development streams. This one-direction experiment has no routing,
cross-campaign ledger, empirical comparison to agentstats or release
authority. The public error thresholds apply from campaign inception.
Conditional rates at handpicked states are different quantities.

## Numerical checks and reproduction

Each law is convolved exactly before rounding every atom down in units of
1/U, with U = 2⁶⁴. The integer deficit d = U − sum(masses) is less than
20,301. Under the fixed conditional decisions derived from those weights,
one extra-pair probability is underestimated by at most d/U. The two-pair
crossing probability is underestimated by at most 2d/U by the union bound.
The CLI prints integer `score_ticks` and `mass_gap_ticks` in units of 1/U²
and `pair_ticks` for taking the last pair in units of 1/U. The guard uses
the upper bound in the adverse direction and the lower bound in the
favorable direction. This rounding guarantee applies to the modeled value
of a fixed policy. It makes no optimality claim about LP proposals,
posterior approximations or real workloads.

Use the existing isolated numerical validator with one numerical thread.
The command prints all six working laws, selected actions, fee-adjusted
values, crossing probabilities, costs and a digest of the proposed tables.

~~~sh
python -B -m bench.v4.robust_lab.mixture
python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/v4/test_robust_lab.py
~~~
