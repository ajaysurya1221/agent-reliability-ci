# 0031: `arci plan change --rule interval`: what a round budget can decide under the interval rule

Record of 2026-12-10. It extends 0023 (`arci plan change`) and 0030 (the interval rule). It
changes no statistic: the rule, the stake, the two wealths and the exact crossing test are
those of 0030 and `src/arci/change_interval.py`. The planner mode is **experimental and
opt-in**, like the rule it plans for.

## Why

1. **0030 left projection out.** A user of `--rule interval` learns from the plan check only
   the extremes: the earliest possible BLOCK and PASS, and the PASS round when every pair
   ties. These say nothing about a suite with some noise.
2. **The stake depends on the cap.** `--max-rounds` is part of the rule, and a larger cap
   lowers the stake. A user cannot guess how 5 rounds compare with 10 without running the
   numbers.
3. **Small suites decide little.** In the study behind 0030 the rule was undecided on 72.8%
   of comparisons of an agent with its own reruns on 50 tasks with five rounds. A user should
   see this before paying for a campaign.

## Compatibility

- The mode is selected only by `--rule interval`. Without one of the five new options
  (`--rule`, `--block-above`, `--pass-below`, `--differ`, `--loss`) the planner builds the
  parser it built before, so every existing call and abbreviation is unchanged. Its help
  text gains one closing line that points to `arci plan change --rule interval --help`.
- `arci plan change --pilot` on a campaign of the interval rule stays refused with the
  message of 0030. `--pilot` together with `--rule interval` is refused with the same message.
- The JSON output of this mode has the schema `arci.plan.change.v3`. The schemas
  `arci.plan.change.v1` and `arci.plan.change.v2` are unchanged.
- No frozen file changes. This record sets no version and authorizes no release.

## Decision

### Command

```text
arci plan change --rule interval --tasks N --max-rounds K[,K,...] --differ V
                 [--loss L]... [--block-above R] [--pass-below R]
                 [--target-probability P] [--simulations C] [--seed S]
                 [--format markdown|json]
```

- `--tasks N`, `--max-rounds` and `--differ V` are required. Up to 8 caps, as in 0023.
- `--differ V` is the share of task pairs that differ between two runs of one setup, in
  `[0, 1)`. `--loss L` is a true mean loss to project, in `[0, 1)` with `V + L <= 1`. It can
  be given up to 4 times. Both are written as a fraction or a decimal, as for `--floor`.
- `--block-above` and `--pass-below` have the meaning, the defaults (`1/50`, `1/20`) and the
  refusal messages they have in `check-change`.
- `--target-probability P` is the target of the search below, default `4/5`.
  `--target-verdict BLOCK` is accepted and changes nothing.
- `--simulations C` defaults to 20000 and `--seed S` to 25, as in 0025.

### The law of one task pair

Every pair has the same law. With the share `V` of differing pairs and a true mean loss `L`:

| Outcome | Probability |
|---|---|
| loss (`d = -1`) | `V/2 + L` |
| tie (`d = 0`) | `1 - V - L` |
| gain (`d = +1`) | `V/2` |

With `L = 0` the two setups are the same and a pair differs with probability `V`. A loss
adds to the losing pairs and leaves the gains alone, so the mean loss is exactly `L`. Pairs
are independent of one another, within a round and across rounds. There are no errored pairs.

### The law is the cautious choice for BLOCK

`V` and `L` do not fix the law of a pair. The planner's law adds `L` to the differing pairs
and removes no gain. Two other laws with the same `V` and the same mean loss `L`:

| Law | loss | gain | differing pairs |
|---|---|---|---|
| Planner | `V/2 + L` | `V/2` | `V + L` |
| Independent arms: the old setup passes a task with rate `p`, the new one with `p - L`, `V = 2p(1 - p)` | `V/2 + pL` | `V/2 - (1 - p)L` | `V + (2p - 1)L` |
| Same differing share | `(V + L)/2` | `(V - L)/2` | `V` |

With `L = 0` the three laws are the same, so the PASS share with no loss does not depend on
the choice. With a loss the planner's law has the most differing pairs of the three, so the
most noise and the lowest BLOCK share. The planner's "smallest loss blocked" is therefore an
upper estimate against these laws.

The size, from this engine with 20000 campaigns, seed 25, the default margins and 5 rounds.
Each cell gives planner / independent arms / same differing share; the smallest blocked loss
is given for the first two.

| Plan | BLOCK share at the loss | Smallest loss blocked 4 times in 5 |
|---|---|---|
| 500 tasks, `p = 0.9472` (`V` 10%), 5-point loss | 87.7% / 88.7% / 96.7% | 5.0 / 5.0 points |
| 500 tasks, `p = 0.8873` (`V` 20%), 5-point loss | 65.8% / 68.2% / 76.5% | 5.5 / 5.5 points |
| 96 tasks, `p = 0.9472` (`V` 10%), 9-point loss | 83.2% / 85.2% / 99.2% | 9.0 / 9.0 points |
| 96 tasks, `p = 0.8873` (`V` 20%), 10.5-point loss | 78.2% / 82.6% / 95.2% | 11.0 / 10.5 points |
| 96 tasks, `p = 0.7` (`V` 42%), 10-point loss | 38.3% / 45.5% / 51.5% | 15.0 / 13.5 points |
| 96 tasks, `p = 0.5` (`V` 50%), 10-point loss | 30.3% / 40.6% / 40.6% | 16.0 / 14.0 points |
| 96 tasks, `p = 0.3` (`V` 42%), 10-point loss | 38.3% / 57.9% / 51.5% | 15.0 / 12.0 points |

Against independent arms:

- With 10% to 20% of differing pairs the planner's BLOCK share is lower by 0.9 to 4.4 points
  and its smallest blocked loss is higher by at most half a point.
- On 96 tasks with 42% to 50% of differing pairs the planner's BLOCK share at a 10-point loss
  is lower by 7 to 20 points and its smallest blocked loss is higher by 1.5 to 3 points.

Against the law with the same differing share the gap is larger at a high pass rate: up to
17 points of BLOCK share at 10% to 20% of differing pairs.

The planner keeps one law because `--differ` and `--loss` are the only rates it asks for,
and it keeps the cautious one: in every case above its BLOCK share is the lowest of the
three. The output and the recipe say that BLOCK is more likely when a real loss also removes
gains. A choice between laws is not in this record.

### Simulation

- Each cap is its own campaign: its own rule from `build_rule`, its own stake
  `stake_unit(N, K)` and its own random stream. The seed of a stream is the first 8 bytes of
  the SHA-256 of `arci plan change interval:S:N:K`. No path is reused across caps.
- A round is drawn as two counts. The gains are `Binomial(N, V/2)`. Given the gains `g`, the
  losses are `Binomial(N - g, (V/2 + L) / (1 - V/2))`. Each count is the quantile of one
  uniform number from `random.Random.random()`, read from a table of binomial weights. The
  table starts at the mode and uses only sums, products and quotients of doubles, so every
  platform builds the same table. Weights below `1e-18` of the largest are left out.
  `Random.binomialvariate` is not used: it needs Python 3.12 and the package supports 3.11.
- Each campaign uses `2 K` uniform numbers, whether it stops early or not.
- After every round the verdict comes from two calls of the kernel's `crossed` on the
  cumulative counts: BLOCK if the BLOCK-side wealth at `tau` is at least 40, otherwise PASS
  if the PASS-side wealth at `delta` is at least 40. The campaign stops at the first
  decision and is INCONCLUSIVE after round `K`. This equals the verdict of 0030 without
  errored pairs: the limits are running, each wealth is monotone in the margin, so `lo`
  reaches `tau` at the first round end where the wealth at `tau` crosses, and the same for
  `hi` and `delta`. No wealth is computed in floating point. Verdicts are kept by cumulative
  count for reuse, which changes no answer.
- For each cap and each loss the planner reports the shares of PASS, BLOCK and INCONCLUSIVE
  among `C` campaigns with 95% Wilson intervals, the mean number of rounds used, and the mean
  number of task runs `N (1 + 2 * rounds)`: one discovery launch and two launches for each
  round. The row for `L = 0` is always present.

### What each cap can catch

For each cap the planner searches the losses `j/200` for `j` from `tau_j + 1` to
`min(100, floor(200 (1 - V)))`, that is in steps of half a point up to 50 points. It reports
the smallest one whose estimated BLOCK share is at least the target. Losses at or below
`tau` are left out, because a BLOCK there is a wrong statement.

Every loss of one cap is simulated on the same uniform numbers. The gains of a round depend
on `V` alone, so they are the same for every loss. The losses of a round are a quantile of a
binomial law, which does not fall when its probability rises. So on every simulated campaign
a larger loss gives at least as many losses in every round and the same gains. The BLOCK-side
wealth can then only be higher and the PASS-side wealth only lower at every round end. A
campaign that ends in BLOCK at one loss ends in BLOCK at every larger loss, and the estimated
BLOCK share does not fall as the loss grows. The search is therefore a bisection, with at
most 8 estimates. Whatever the estimates, the reported loss reaches the target and the loss
half a point below it does not; the JSON output holds both shares.

The output says one sentence for each cap, for example:

```text
With 96 tasks and 5 rounds this plan blocks a loss of 9.0 points or more about 4 times in 5. A smaller loss is blocked less often. With no loss it ends PASS in about 73% of the simulated campaigns.
```

If no searched loss reaches the target, the sentence says so and names the largest loss
searched (JSON status `not found`).

The range can be empty: the block margin is at 50 points or above, or `V` leaves no room for
a loss above the block margin. Then no loss is simulated for the search. The sentence says
that no loss was searched and gives the reason, and the JSON status is `not searched`:

```text
With 96 tasks and 5 rounds no loss was searched: with a share 199/200 of differing pairs no loss above the block margin of 2.0 points is possible in steps of half a point. With no loss it ends PASS in about 3% of the simulated campaigns.
```

A target with numerator 1 reads "about 1 time in 3".

### Refusals

Exit 3 with a fixed message, before any simulation:

1. One of `--block-above`, `--pass-below`, `--differ`, `--loss` without `--rule interval`.
   Two names are joined as in `check-change`: `--block-above and --pass-below require --rule
   interval`. Three or four names take commas before the `and`.
2. `--rule interval` with `--pilot`, `--margin`, `--baseline-rate`, `--candidate-rate`,
   `--agreement`, `--cluster`, `--floor`, `--critical` or `--target-verdict PASS`.
3. `--rule interval` without `--tasks`, `--max-rounds` or `--differ`.
4. A margin that `build_rule` refuses, with the message of `check-change`.
5. `--differ` or `--loss` outside `[0, 1)`, with a sum above 1, or more than 4 losses.
6. More than 100000 tasks, more than 8 caps, a cap below 1, `--simulations` below 1, or a
   target of 0.
7. `--simulations` times the sum of the caps above 2000000. The message names the remedy:
   `--simulations times the sum of the caps exceeds 2000000: lower --simulations or give
   fewer or smaller caps`.

The limit of item 7 bounds the campaigns, not the time. It does not count the tasks, and a
cap needs up to 13 estimates: one for each loss and up to 8 for the search. With the default
20000 campaigns the caps can sum to 100. Measured on a 4-core machine: 20 tasks with cap 100
took 15 s, 1000 tasks with cap 100 and one loss took 13 s. A call far from the defaults can
take minutes: 100000 tasks, cap 1, 4 losses and 200000 campaigns took 53 s, and the same call
with 2000000 campaigns, the most the limit admits, took about 10 minutes in review. The limit
was not tightened, because 200000 campaigns on a common suite are a fair request for a
tighter estimate.

A cap that the kernel refuses is not an error of the whole call. It is listed as
`Refused cap K` with the kernel's message and is not simulated: a pair budget above 100000,
a cap above 100000, or a plan that fails `check_plan`, with the smallest cap that passes.

## What the planner assumes

1. Task pairs vary independently within a round (A1 of 0030).
2. The mean loss is the same in every round (A2 of 0030).
3. Rounds are independent of one another. The rule does not need this; the simulation
   draws every round afresh.
4. Every pair has the same three rates. Real suites mix steady and flaky tasks.
5. A loss adds to the losing pairs and leaves the gains at `V/2`. This is the cautious
   choice for BLOCK (see above).
6. No pair errors.

The output states these in one paragraph before any number.

## What the planner does not promise

- It is a projection from stated rates. It is not a measurement of an agent and not a
  guarantee for a campaign.
- It does not cover runs that shift as a whole, a mean loss that changes between rounds,
  tasks with different rates, or errored pairs. 0030 reports one setup whose fresh reruns
  gave more wrong statements than the bound; the planner does not model that.
- Every share has Monte Carlo error. With 20000 campaigns the 95% Wilson interval of a share
  near 80% is about 0.6 points on each side. The smallest blocked loss can move by half a
  point with the seed when a share is that close to the target. For 96 tasks, 10 rounds and
  10% of differing pairs the share at 6.5 points is 80.4% with seed 25: of the seeds 1 to
  40, 34 give 6.5 points and 6 give 7.0 points. With 5 rounds the share at 9.0 points is
  83.2% and all 40 seeds give 9.0 points. The recipe says this next to its example.
- A loss that also removes gains is blocked more often than the planner says, by the sizes
  given under "The law is the cautious choice for BLOCK".
- The 2.5% bound of the rule does not rest on the planner. It holds under the conditions of
  0030, whatever the planner projected.

## How it was checked

Tests in `tests/unit/change/test_interval_plan.py`:

1. On 400 random paths with at least 15 different stakes, random margins and all three
   verdicts, the
   planner's round-end decision gives the same verdict and the same stopping round as
   feeding the same rounds through `IntervalState.advance`.
2. With all ties, all gains and all losses the simulated campaigns stop exactly at the rounds
   the plan check prints, for four plans.
3. The table of binomial weights equals the binomial law to `1e-12` for seven cases, and it
   leaves out less than `1e-14` of the mass. The quantile does not fall when the uniform
   number or the probability rises.
4. With one seed the BLOCK count does not fall and the PASS count does not rise over 21
   losses, for three plans. The BLOCK count does not rise as `--block-above` rises. The
   smallest blocked loss does not fall as the target rises.
5. Over 4000 drawn rounds the mean and the variance of the losses and of the gains match
   the law of a pair, for three laws. A draw that forgets to condition the losses on the
   gains fails this test.
6. On 96 tasks with a 10-point loss the planner's law gives a lower BLOCK count than
   independent arms, by more than 10 points at the pass rate 0.3 and by more than 3 points
   at 0.7, and a lower count than the law with the same differing share. With no loss the
   three laws are equal.
7. The same inputs give the same bytes, in both formats. Another seed gives other bytes.
8. Every refusal above exits 3 with its message. A refused cap carries the message of
   `check_plan`.
9. An empty search range gives the status `not searched` and its own sentence, for both
   causes. A one-task plan and a target of 1 in 2 read in the singular.
10. The first output in the recipe is the output of its command. The recipe names every
    option this mode refuses, and the check-change recipe points to this mode.

Checked once by hand, outside the test suite: the simulation gave the same counts on Python
3.11, 3.12, 3.13 and 3.14 for four plans with 3000 campaigns each.

Comparison with a separate simulation in floating point, written without this code, for
identical tasks and the default margins. The planner used 20000 campaigns and seed 25. Each
cell gives the result for 10% and for 20% of differing pairs.

| Quantity | Plan | Separate simulation | Planner |
|---|---|---|---|
| PASS share with no loss | 96 tasks, 5 rounds | 74% / 43% | 73.3% / 44.1% |
| PASS share with no loss | 500 tasks, 5 rounds | 100% / 99.7% | 100% / 99.8% |
| BLOCK share at a 5-point loss | 96 tasks, 5 rounds | 17% / 11% | 16.4% / 11.0% |
| BLOCK share at a 5-point loss | 500 tasks, 5 rounds | 89% / 68% | 87.7% / 65.8% |
| Smallest loss blocked 4 times in 5 | 96 tasks, 5 rounds | 9.0 / 10.5 points | 9.0 / 11.0 points |
| Smallest loss blocked 4 times in 5 | 500 tasks, 5 rounds | 5.0 / 5.5 points | 5.0 / 5.5 points |

The largest gap is 2.2 points (500 tasks, 20% of differing pairs, 5-point loss). One smallest
loss differs by half a point: at 10.5 points the planner's BLOCK share is 78.2%, below the
target of 80%. Both gaps come from the law of a loss, not from noise and not from the
decision code. The law of the other simulation was not available, but independent arms fit
it: run through this engine, independent arms give 68.2% and 88.7% for the two 500-task
cells and 82.6% at 10.5 points on 96 tasks, so 10.5 points is the smallest blocked loss.
These match the separate simulation. The planner's law is the cautious one, by the sizes
given under "The law is the cautious choice for BLOCK". Nothing was tuned to close the gaps.

## Not in this record

- A projection from a finished pilot campaign of the interval rule.
- Tasks with different rates, errored pairs, or runs that shift as a whole.
- A default cap. `--max-rounds` is required, as in `check-change --rule interval`.
- The estimated planner of 0025 (`--cluster`, `--floor`). It is unchanged. Its default of
  20000 simulations is above the 10000 trials that `arci.stats.wilson` accepts, so that mode
  stops with `n must be between 1 and 10000` unless `--simulations` is 10000 or less. This
  mode computes its Wilson intervals itself, with the same formula and the same pinned
  quantile, and is tested against `arci.stats.wilson` at 250 campaigns.
- A version number, a release, or any change to `FROZEN.sha256`.
