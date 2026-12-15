# Plan the launch budget for a change

Before the first launch, use your task count and your best estimate of each arm's pass rate.
Each launch runs all tasks on one version. Budget for one unscored discovery launch and two
launches per evaluated round. Early stopping can lower the expected cost.

To plan the [tuned single-margin rule](../STATISTICS_TUNED.md), use
`--rule tuned` with `--margin`, `--tasks`, `--max-rounds` and an estimated
same-version disagreement rate `--differ`. Add `--error-rate` to see how
often infrastructure failures might prevent a decision.

With 100 or 200 independent task pairs, try
`arci plan change --rule bellman --tasks 100 --margin .02 --max-rounds 20 --differ .22 --loss .04`.
Replace the example disagreement and loss with plausible values for your suite.
The [Bellman rule](../STATISTICS_BELLMAN.md) also supports a margin of .03.
Its average launch cost depends on the suite and the true loss.

For suites with rare disagreements, use the same design with
[`--rule sparse`](../STATISTICS_SPARSE.md). For example, try
`arci plan change --rule sparse --tasks 200 --margin .03 --max-rounds 20 --differ .01 --loss .06`.
Include a projection with loss equal to the margin. A stop for futility
leaves the change unresolved.

## Planning for persistent task effects

If the same tasks tend to favor one version across rounds, model that pattern
before registering the experimental [Centered rule](../STATISTICS_CENTERED.md).

```sh
arci plan change --rule centered --tasks 100 --margin .02 --max-rounds 20 \
  --differ .02 --swaps 4 --loss .02 --loss .04 --simulations 500 --seed 25
```

`--swaps K` fixes K baseline-only successes and K candidate-only successes
on the same tasks every round. It defaults to zero and applies only to the
planner. The other tasks vary independently. With 100 tasks, four swaps
and `--differ .02`, expect five losses and five gains at zero net loss.
Adding `--loss .04` changes the expectation to nine losses and five gains.
For each scenario, `2 * K / tasks + differ + loss` must be at most one.
The model splits ties evenly in expectation between two passes and two
failures. Use `--error-rate` to mask each arm independently of its outcome.

Check the mean, median, 95th percentile and probability of exceeding 20
launches for each scenario. Costs include discovery and campaigns ending in
ERROR or INCONCLUSIVE. The 20-launch mean is a planning target. Individual
campaigns may reach 41 launches. At a margin of .03 the policy ends by
round 16 for 100 tasks and round 19 for 200 tasks, even though registration
still requires `--max-rounds 20`. Shared incidents violate the independent
task assumption and need a different design.

## Centered-v2 sensitivity

Use this offline projection to check how much a conclusion depends on
random disagreement and recurring task effects.

```sh
arci plan change --rule centered-v2 --tasks 100 --margin .02 --max-rounds 20 \
  --differ .02 --swaps 4 --loss .02 --loss .04 --sensitivity --simulations 500 --seed 25
```

The same swap model applies. For each loss, `--sensitivity` raises random
disagreement by one percentage point, or lowers it by one point if needed.
It also replaces fixed swaps with random disagreement at the same expected
loss and gain rates. If you started without swaps, it tries one fixed swap
instead. The planner skips impossible variants. In this example, compare
`--differ .03 --swaps 4` and `--differ .10 --swaps 0` with the original
assumptions. Sensitivity rows show point estimates. The Wilson intervals in
the main rows describe simulation uncertainty for each outcome separately.

Check the simulated mean independently of the verdict probability target.
The JSON field `mean_limit_met` tests whether the projected mean including
discovery is at most 20. Inspect `probability_above_20` and `max_launches`
before budgeting. All four designs register 20 rounds. At 100 tasks and .02
or 200 tasks and .03 the policy stops by round 19, for at most 39 launches.
The other two designs can reach 41 launches.
The `inconclusive_counts` fields split unresolved paths
into conflicting threshold crossings, withheld passes, early retirement of
both directions and stops at the policy limit.

Use `--format json` to inspect `rule.preview_enabled`. When false, the
[research gate](check-change.md#centered-v2-rollout) prevents live campaigns.
Choose the rule before evaluating the change. The projection cannot establish
independence or account for shared outages.

## Start from assumed rates

Suppose the baseline passes 90% of the time and the candidate passes 87%. With independent arms,
how often would a two- or three-round budget detect a loss beyond the default ten-point margin?

```sh
arci plan change --tasks 50 --baseline-rate .90 --candidate-rate .87 --max-rounds 2,3 --target-verdict BLOCK
```

```text
# Change plan

50 tasks, alpha 1/20, margin 1/10.

PASS under this rule supports a mean loss in pass probability strictly below 10 percentage points across the registered tasks, at the stated error rate. A loss of exactly 10 or more counts as a wrong PASS. A smaller loss can end in PASS.

Tasks and rounds are independent, each task has the same joint law in every round; no errors or hard violations. These are model projections, not measured live-agent behavior or a guarantee averaged over seeds.

Decimals are truncated to six places. Floors are round numbers.

## baseline 9/10, candidate 87/100

independent arms

| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2 | 0.088525 | 0.000003 | 0.911471 | 4.971433 | 5 | 1 | 1 | 2 | exact projection |
| 3 | 0.183000 | 0.000003 | 0.816995 | 6.794376 | 7 | 1 | 1 | 2 | exact projection |

No listed cap reaches P(BLOCK) >= 4/5 under this scenario; the largest tried needs at most 7 launches.
```

The assumed three-point loss is inside the ten-point margin. At three rounds, the projected
chance of INCONCLUSIVE is about 82%. Choose a cap you can fund and a margin that answers your
question before registering the fresh campaign. Use `--agreement` when you have an estimate
of how often a pair produces matching outcomes. Repeat `--candidate-rate` to compare scenarios.

## Start from a finished pilot

Point the planner at the original campaign directory. Its decisions include the absolute
snapshot paths. This example used a five-round JSONL test campaign with three tasks and one
errored pair. The half-probability margin makes the small fixture easy to inspect.

```sh
arci plan change --pilot pilot-campaign --margin 1/2 --max-rounds 5
```

```text
# Change plan

3 tasks, alpha 1/20, margin 1/2.

PASS under this rule supports a mean loss in pass probability strictly below 50 percentage points across the registered tasks, at the stated error rate. A loss of exactly 50 or more counts as a wrong PASS. A smaller loss can end in PASS.

Tasks and rounds are independent, each task has the same joint law in every round; no errors or hard violations. These are model projections, not measured live-agent behavior or a guarantee averaged over seeds.

Every projection assumes future pairs that are error-free, independent and drawn from the same per-task laws in every round. Add-one smoothing pulls each task toward one third each; pooling removes the differences between tasks. Neither measures the uncertainty of a small pilot, nor the selection in a pilot that stopped at a verdict. The pilot campaign cannot itself become the decision: a decision needs fresh runs under a rule fixed before them.

Pilot pairs by task (s excludes errored pairs):
- task-0: s=5, errored=0
- task-1: s=5, errored=0
- task-2: s=4, errored=1

Decimals are truncated to six places. Floors are round numbers.

## plug-in

observed per-task laws

| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 5 | 0.262042 | 0.000000 | 0.737957 | 10.735316 | 11 | 2 | n/a | 4 | exact projection |

## add-one

one observation added to each outcome per task

| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 5 | 0.359893 | 0.000000 | 0.640106 | 10.441097 | 11 | 2 | n/a | 4 | exact projection |

## pooled

observed-pair-weighted homogeneous scenario

| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 5 | 0.325119 | 0.000000 | 0.674880 | 10.572902 | 11 | 2 | n/a | 4 | exact projection |
```

`n/a` in a floor column means the crossing is unreachable within that cap. Add `--format json`
for exact fractions and the laws in (loss, tie, win) order. A homogeneous law applies to every
task. A work-limit row keeps the floors and maximum launch count. A refused cap cannot be
registered.

## Plan for the interval rule

The interval rule (`arci check-change --rule interval`) is opt-in and has its own planner mode.
Both are in `agent-reliability-ci` 3.8.0 and later.
Give it three numbers:

- `--tasks`: the number of tasks.
- `--max-rounds`: the round caps you can pay for. The cap fixes the stake, so each cap is a
  different rule.
- `--differ`: the share of task pairs that differ between two runs of the same setup. A suite
  where 10 of 100 tasks flip between two runs has `--differ 1/10`. Measured shares ranged
  widely from setup to setup. In the published reruns that Same-1 counted they were 1.5% to
  7.1% for hosted models within a round, 10.6% to 34.0% for other people's SWE-bench Verified
  and tau-bench reruns, and 0% to 46.9% for local models compared round by round
  ([Same-1 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/5c65fab/plan/exec/v2/study/same-1/RESULT.md)).
  Another setup's share is not a measurement of yours. To measure your own, run the unchanged
  agent against itself for several rounds on your tasks, or take the two sides of a pilot of
  an identical copy. Count D, the task pairs where one run passed and the other failed, and N,
  the pairs where both runs gave a pass or a fail, and pass `--differ D/N`. Two runs of 16
  tasks give 16 pairs; 10 rounds give 160. This mode takes no `--pilot`.

Add `--loss` for each true mean loss you want to see, up to 4.

```sh
arci plan change --rule interval --tasks 96 --max-rounds 5,10 --differ 1/10 --loss 1/20
```

```text
# Change plan: interval rule

96 tasks. Interval rule (arci-change/3): block above 2.0 points, pass below 5.0 points.
The stake is fixed by the tasks and the round cap, so each cap is its own rule.

Stated share of task pairs that differ between two runs of one setup: 1/10.

Planning assumptions: task pairs vary independently within a round, rounds are independent of one another, every pair has the same three rates, and the mean loss is the same in every round; no errored pairs. A loss adds to the pairs that lose: with a share v of differing pairs and a mean loss L, a pair is a loss with probability v/2 + L and a gain with probability v/2. If a real loss also removes gains, BLOCK is more likely than shown here. This is a projection from the stated rates. It is not a measurement and not a guarantee.

Estimated from 20000 campaigns for each row, seed 25. Each probability includes its 95% Wilson interval.
Decimals are truncated to six places. Floors are round numbers.
Task runs count one discovery launch and two launches for each round. Each launch runs 96 tasks.

## What each cap can catch

Target: BLOCK with probability at least 4/5. Losses are searched in steps of half a point from 2.5 to 50.0 points.

- With 96 tasks and 5 rounds this plan blocks a loss of 9.0 points or more about 4 times in 5. A smaller loss is blocked less often. With no loss it ends PASS in about 73% of the simulated campaigns.
- With 96 tasks and 10 rounds this plan blocks a loss of 6.5 points or more about 4 times in 5. A smaller loss is blocked less often. With no loss it ends PASS in about 98% of the simulated campaigns.

## No change

For each pair: loss 1/20, tie 9/10, gain 1/20.

| Cap | Stake | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Mean rounds | Mean task runs | Max task runs | Earliest PASS | Earliest BLOCK | All-ties PASS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 17/64 | 0.733200 estimated [0.727026, 0.739284] | 0.000000 estimated [0.000000, 0.000192] | 0.266800 estimated [0.260716, 0.272974] | 4.064600 | 876.403200 | 1056 | 1 | 1 | 3 |
| 10 | 12/64 | 0.980900 estimated [0.978909, 0.982707] | 0.000050 estimated [0.000009, 0.000283] | 0.019050 estimated [0.017246, 0.021039] | 5.622300 | 1175.481600 | 2016 | 1 | 1 | 4 |

## Mean loss 5.0 points

For each pair: loss 1/10, tie 17/20, gain 1/20.

| Cap | Stake | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Mean rounds | Mean task runs | Max task runs | Earliest PASS | Earliest BLOCK | All-ties PASS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 17/64 | 0.005400 estimated [0.004475, 0.006515] | 0.163650 estimated [0.158587, 0.168842] | 0.830950 estimated [0.825692, 0.836081] | 4.830600 | 1023.475200 | 1056 | 1 | 1 | 3 |
| 10 | 12/64 | 0.007100 estimated [0.006027, 0.008362] | 0.412550 estimated [0.405745, 0.419389] | 0.580350 estimated [0.573496, 0.587173] | 8.888150 | 1802.524800 | 2016 | 1 | 1 | 4 |
```

Read the two sentences under "What each cap can catch" first. With 5 rounds this suite blocks
a 9-point loss about 4 times in 5. With 10 rounds it blocks a 6.5-point loss as often. The
tables say what happens at the losses you named. A 5-point loss on 96 tasks ends INCONCLUSIVE
in about 83% of campaigns with 5 rounds and in about 58% with 10. If that is the loss you care
about, this suite needs more tasks or more rounds.

A study counted a planted 5-point loss on 96 tasks with 5 rounds, on live reruns. In Gate-2
the rule blocked it in 22.5% and 18.5% of campaigns and was undecided in 77.5% and 81.5%.
That is a different case from the projection above. In Same-1's count of the study's records,
two identical configurations in one round differed in 179 of 3,072 task pairs for one provider
and in 218 of 3,072 for the other (the projection above assumes 1 in 10). The study's loss was
planted. Do not read the study's block shares as a check of this planner. The study did not run
this planner, and its forecast check does not show that forecasts are close. More is in
[How large a suite, and why this rule](check-change.md#how-large-a-suite-and-why-this-rule),
in the [Gate-2 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md)
and in the [Same-1 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/5c65fab/plan/exec/v2/study/same-1/RESULT.md).

The smallest blocked loss is an estimate. It can move by half a point with `--seed` when the
share at that loss is within about 1 point of the target. Here the share at 6.5 points with
10 rounds is 80.4%, just above the target of 80%: of the seeds 1 to 40, 34 give 6.5 points
and 6 give 7.0 points. The share at 9.0 points with 5 rounds is 83.2%, and 9.0 points holds
for every seed tried. `--format json` gives the share at the reported loss and at the loss half
a point below it.

How the planner works:

- It simulates 20000 campaigns for each row (`--simulations`), from the seed 25 (`--seed`).
  The same inputs give the same output.
- A pair is a loss with probability `differ/2 + loss` and a gain with probability `differ/2`.
  Every pair has the same rates. So a loss adds differing pairs and removes no gain. This is
  the cautious choice for BLOCK: if a real loss also removes gains, the pairs differ less and
  BLOCK is more likely than shown. The PASS share with no loss does not depend on this choice.
  Against two setups whose results are independent, at the same mean loss and with 5 rounds,
  the planner's BLOCK share is lower by up to about 4 points and its smallest blocked loss
  is higher by at most half a point when 10% to 20% of pairs differ. On 96 tasks with 42% to
  50% of differing pairs its BLOCK share at a 10-point loss is lower by 7 to 20 points and
  its smallest blocked loss is higher by 1.5 to 3 points.
- Each simulated round end is decided by the exact integer test of `check-change`. Only the
  counts of a round are drawn with floating-point numbers.
- The search for the smallest blocked loss goes in steps of half a point, from just above
  `--block-above` to 50 points, or to `1 - differ` if that is less.
  `--target-probability` changes the target of 4 in 5.
- Mean task runs count one discovery launch and two launches for each round.
- `--simulations` times the sum of the caps can be at most 2000000. With the default 20000
  campaigns the caps can sum to 100. For more rounds, lower `--simulations` or plan the caps
  in separate calls. The limit bounds the number of campaigns, not the time. A cap of 100 on
  20 tasks took about 15 seconds when this was written. A very large suite with many more
  campaigns can take minutes.

`--block-above` and `--pass-below` take the values they take in `check-change`, with the same
defaults (`1/50` and `1/20`). A cap that `check-change` would refuse is listed as refused and
is not simulated. `--format json` gives exact fractions.

This mode cannot be combined with `--pilot`, `--margin`, `--baseline-rate`, `--candidate-rate`,
`--agreement`, `--cluster`, `--floor`, `--critical` or `--target-verdict PASS`.

What the numbers are not. They are a projection from the rates you state. They are not a
measurement of your agent and not a guarantee. The planner assumes that task pairs vary
independently within a round, that rounds are independent of one another and that the mean
loss is the same in every round. It does not
model tasks with different rates, runs that shift as a whole, or errored pairs. The 2.5%
bound of the rule does not depend on this projection: it holds under the conditions each
verdict prints. Details are in
[design record 0031](../design/0031-interval-planner.md).
