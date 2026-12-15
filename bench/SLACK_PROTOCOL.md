# Near-margin comparison against agentstats K10

## Question

Can one precommitted ARCI policy make more correct directional decisions
on the **same 432 near-margin alternatives** while preserving the two
anytime guarantees and a mean of at most 20 launches in **every** setting?

The [previous result](COMBINED_RESULTS.md) of 17.40% against 20.60% on
these alternatives was descriptive. The new primary contrast is the
equally weighted average paired difference over all 432, including every
inconclusive as a miss. At the 144 exact-margin settings neither direction
earns credit. Both count as errors there. The full study also measures
all 144 historical settings and all 364 independent core settings. Every
setting counts towards cost. This is a research comparison on familiar
laws, with fresh simulation draws. It cannot qualify a release.

## Intervention and comparator

Use the existing [simulation grid](next_eval.py) and [stress generator](night_stress.py).
Use 100 or 200 tasks, margins of two or three percentage points, the
same empirical task pairs, and independent thinning at 0.5, 0.75, 1
and 1.25 times the margin. Each variant runs with and without balanced
swaps. Carry forward all three layouts. Taskwise resampling draws
independently across tasks. In the mixture, a round has a 50% chance of
sharing a historical draw across the tasks. The whole-round version always
shares the draw. Preserve the original weights even though the 100-task
designs have more available panel slices.

Give K10 and each policy the same latent draws up to its own stopping
time. Use the [installed comparator audit](night_k10.py) at ten launches
per arm with just one look. Verify the accelerated implementations with
exact campaign paths in every batch and an independent last-path replay.
Charge ARCI one discovery launch plus two per completed paired round.
Cap ARCI at 20 paired rounds or 41 launches. The mean limit does allow
individual campaigns above 20. Report the tail.

## Selection and replication

1. Tune on dedicated streams. The prior [four-design policy](combined_policy.py)
   is an option at each design. Compare it with [continuation](slack_stop.py),
   [prediction](slack_predict.py) and [adaptive stakes](slack_stake.py).
   None may access a panel identifier, an intervention label, K10 outputs
   or future outcomes to take an action. The number of tasks and the
   declared margin select the policy once, before observing the campaign.
2. [Register](slack_eval.py) all four choices, their digests, sources, the
   environment and this rule. Generate a new 256-bit seed after registration.
   Use 20,000 draws per historical setting, 8,000 per independent core
   setting and 8,000 per stress setting for development. Reconstruct results
   from all cell counts before [choosing](slack_select.py) among 256 maps.
3. Rank maps lexicographically by smallest excess over 19.75 peak mean,
   smallest shortfall below a 0.60 point pooled stress lead, then smallest
   shortfall below a 0.15 point lead on the weakest of the 12 historical
   endpoints. These are training preferences. For remaining ties maximize
   the stress gap plus 0.30 times the historical gap, less 0.30 times
   the sum of all individual historical deficits beyond 0.60 points and
   the largest such deficit. Use point estimates in the same units and
   settle exact ties by the first alphabetically ordered map in design order.
4. Register only that fixed dispatch against K10 for scoring. Verify
   that the choice can be reconstructed from the entire development pack
   and that the code and locks still match. Generate another fresh
   256-bit seed. Use 300,000 draws per historical setting, 60,000 per
   independent core setting and 60,000 per stress setting, totaling
   99,600,000 paired replications. Use the registered phase and setting
   specific PCG64 substreams. Resume identical checkpoints only. Do not
   inspect partial outcomes, extend a study or change a policy after
   looking at the scores. Local files record identities and counts. They
   cannot independently certify chronology, randomness or provenance.

## Inference and decision

Use the [same familywise procedure](NEXT_PROTOCOL.md#uncertainty) once
on the scored phase. Allocate 0.015 to paired contrasts, 0.015 to cost
and 0.020 to error limits. Include the 35 additional pooled stress, swap,
design, effect, layout and historical comparisons in the allocation.
Report the 288 closest alternatives at 0.75 and 1.25 times the margin
separately, together and split by swap status. All reported bounds
cover Monte Carlo uncertainty conditional on these laws only. Group
comparisons pool independent campaigns with potentially different means.

- Require a strictly positive simultaneous paired lower bound on
  `stress/all`, every simultaneous upper mean cost bound at most 20,
  every launch count at most 41, and all 648 directional upper limits
  within the original allowances over 556 independent or taskwise
  settings. Reproduce the 20/50-task archive and the registered Centered
  regression traces. The new research policy only accepts 100/200 tasks.
- Report the independent taskwise and shared-round results, all four
  designs, effects and swap splits even if the aggregate wins. Inspect
  errors at shared boundaries as sensitivity analyses. Do not claim a
  conditional guarantee when the dependence assumptions fail.
- Separately require all 144 individual historical lower gaps strictly
  above minus one point and all 12 historical endpoint lower gaps strictly
  positive for a historical pass. The endpoints are unchanged, balanced
  swaps, diffuse and concentrated loss on the primary and transfer
  panels and the four intermittent change rates. Report all misses.
  Keep the historical baseline if these criteria fail.
- No pilot, release, default change, billing or live call follows from
  this study. The [independent confirmation requirements](CENTERED_QUALIFICATION.md)
  still apply.

## Exact evidence and retirement

Use the [conditional proof](NIGHT_PROTOCOL.md#conditional-guarantee)
unchanged. Both forecasts and both stakes use only the completed past.
On every reached round require independent latent differences across
tasks conditional on the entire past and a conditional mean on the
corresponding null side. Within-pair dependence is allowed. A time
average of round means is insufficient.

In each direction the common predictable stake and exactly centered
shifts make the arithmetic mean of the conditional factor expectations
at most one under its null. Positivity, conditional independence and
the arithmetic–geometric mean inequality bound the expected product by
one. Worst compatible values for missing arms only decrease that
product for the same action. Retiring early can suppress a verdict.
Only an exact evidence crossing can earn a direction. The wealth
threshold remains 40. At 100 tasks the error bound is 1/40 per
direction. At 200 tasks the initial capitals 5/9 and 4/5 give 1/72
for false PASS and 1/50 for false BLOCK, including repeated looks.

The hedge variant uses the integer log-distance to 40, remaining rounds
and a shrunk estimate of within-task variation to choose the next stake.
It blends that estimate with a growth stake, projects shifts with a
positive 3/64 floor and evaluates integer continuation scores at rounds
3, 5, 7, 10, 14 and 17. These approximations affect power and cost only.
The proof does not require accurate prediction or a fitted outcome law.
