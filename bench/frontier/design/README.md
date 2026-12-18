# Where a new idea is needed

**Engineering decision** • Retire the screened proposal. Do not spend a new
evaluation on a different fixed blend of its routes. The calculation below
uses the four **development** files whose digests were committed before the
selection beacon. It reads no selection, confirmation or pilot outcomes.

## Can we just mix the existing policies?

Consider choosing a single existing policy at random before a stream starts.
Use the same distribution for every panel, independently of its hidden law
and the outcomes. Run that policy with its own honest ledger until the end.
Include every ARCI arm in the development comparison, even weaker controls,
to make the upper bound generous. K10 is a comparison target only.

| Empirical optimization on the locked development files | Upper bound |
|---|---:|
| Minimum of the two slacks defined below | +0.115121 pp |
| BLOCK slack subject to the required 0.75× improvement | +0.129764 pp |
| Embedded advantage over raw K10 subject to the BLOCK guard alone | −0.554208 pp |

The values are rounded **up**. A fixed lottery can have almost no room for
estimation uncertainty on both constraints at once. Even without the 0.75×
condition, no such lottery matches the embedded raw K10 rate in these data
while maintaining the BLOCK guard. These statements concern empirical mean
rates of lotteries over the recorded whole-stream policies. They give no
population bound, no bound on a new within-stream policy and no conclusion
about the optimal anytime-valid method.

Define gain slack as dedicated 0.75× correct rate minus PR #95 minus one
percentage point. Define BLOCK slack as dedicated B/200/2 at 1.25× correct
rate minus ledger Apex plus one percentage point. Use exact ratios of total
correct decisions to eligible exposures in each design. Every lottery over
arms yields a convex combination of the two coordinates because an entire
chronology is assigned to one arm before any outcomes.

For coordinates x and y, a mixture with mean x at least zero has mean y at
most the largest arm value of y + w x, for any w ≥ 0. To upper bound the
smaller of the two means instead, use (1−w)y + w x for 0 ≤ w ≤ 1. Minimize
the maximum over w. This convex piecewise-linear function reaches its
minimum at an endpoint or an intersection of two of the lines. An
unbounded weight domain causes no difficulty when some arm has x ≥ 0.
[The calculator](portfolio.py) uses exact fractions. Its [independent
test](../../../tests/unit/frontier/test_portfolio.py) compares the dual
calculation with intersections of every pair of primal points on 560 small
examples, with a separate infeasibility check.

~~~sh
python -B -m bench.frontier.design.portfolio
python -B -m pytest -q -p no:cacheprovider -o addopts= tests/unit/frontier/test_portfolio.py
~~~

## Proposed next experiment

The [analytical follow-up](RESERVE.md) implements the first pricing primitive
and checks it for 2 to 20 remaining pairs in a single direction. The joint
campaign experiment remains open.

Use a new research proposal and new development randomness. Exclude the
registered selection observations, hashes as seeds, and all historical
evaluation draws from fitting, model choice and cost calibration.

1. **Change the within-campaign decision.** Analyze the continuation value
   of preserving evidence for both PASS and BLOCK. Keep two separate
   capitals with their original thresholds. A jointly optimized action can
   depend on both distances, credit and observed prefixes. Each direction
   must choose a certified wager before the next pair. Never replenish a
   capital from the opposite side after an observation.
2. **Compare a wider set of affordable terminal events.** Generate monotone
   boundaries on the integer loss and gain lattice. Compute the [exact
   majorant price](../PAYOFF.md) for each. For a given capital, reject any
   event whose certified factor cannot reach the threshold. Compare a
   distributionally robust choice over a range of development laws with the
   single working-law choice. Verify each resulting table independently.
3. **Make transfer a separate objective.** Compare within-campaign routing,
   chronological evidence and a predeclared stream-specific rule on
   development streams with sustained changes in disagreement. Include the
   local-only ablation. Check score differences by transition lag, deployment
   mix and launch credit. Treat repeated observations within a stream as
   dependent.
4. **Decide feasibility before any registration.** Price the simultaneous
   confidence family from independent development streams. Require evidence
   of room for both directional guards, all original legacy limits and the
   launch constraints. If that room is absent, archive the negative result.
   Register a future screen only after an independent review of the new
   method. A successful screen would still need fresh confirmation, a
   trusted shadow and a controlled canary.

The independent release comparison should report the valid-method ranking
and raw agentstats separately. Neither a calibrated fixed look nor a raw
K10 win establishes validity under adaptive stopping.
