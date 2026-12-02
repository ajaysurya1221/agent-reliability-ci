# Plan the launch budget for a change

Before the first launch, use your task count and your best estimate of each arm's pass rate.
Each launch runs all tasks on one version. Budget for one unscored discovery launch and two
launches per evaluated round. Early stopping can lower the expected cost.

## Project with a different set of stakes

A stake is the fraction of accumulated evidence the test risks on each pair. We recommend
the default `1/4,1/2`. Use `--stakes 1/4,1/2,3/4` to project a different rule. Choose the
stakes before the run and pass the same list to `arci check-change`. Give one to eight
fractions in lowest terms, strictly between 0 and 1, in strictly increasing order.
Write each fraction as `n/d` with one to seven ASCII digits each for the numerator
and denominator, no leading zeros, and no spaces in the comma-separated list.

In exploratory simulations of independent pairs on 12 tasks at margin 1/10, all ties
reached PASS at round 5 with the three stakes and round 7 with the default. For a noisy
identical copy, the default passed 76.2% of streams within 30 rounds and the three stakes
passed 71.9%. The 3.5 projection options (`--cluster`, `--floor`, `--critical`,
`--simulations` and `--seed`) cannot be combined with `--stakes`.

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
