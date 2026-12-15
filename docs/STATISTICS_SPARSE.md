# Sparse decisions on low-disagreement suites

Use `--rule sparse` when independently evaluated task pairs rarely disagree
on an unchanged configuration. The [archived comparison](../bench/SPARSE.md)
covers two historical tool setups with 0.78% to 6.50% disagreement. Pick
the rule **before collecting evaluation data**. For the higher disagreement
design, see [Bellman](STATISTICS_BELLMAN.md).

**Shared incidents are a separate risk.** A single disruption affecting
many tasks can invalidate the independence required here. A campaign
can pass after very few incident-free rounds. For shared disturbances,
consider [tuned round mode](STATISTICS_TUNED.md) under its own contract.
A common outage does not become independent by recording one error per task.

## Running a check

Register exactly 100 or 200 equally weighted tasks and a loss margin of
.02 or .03. The round cap is 20. One discovery launch and two launches
per evaluated round give a maximum of **41 launches**. The average cost
depends on the workload. A smaller hard budget can end a campaign with
INCONCLUSIVE. Omit the rule for future campaigns to use the original
default. The CLI rejects unsupported designs.

```sh
arci plan change --rule sparse --tasks 100 --margin .02 --max-rounds 20 \
  --differ .06 --loss .04 --simulations 2000 --seed 25

arci check-change --rule sparse --margin .02 --max-rounds 20 --format csv \
  --baseline 'python evaluate.py old {out}' --candidate 'python evaluate.py new {out}' \
  --out-dir campaign

arci change-report campaign --redact-task-ids
```

Substitute your harness commands. For the GitHub Action pin a revision
containing the change and use `mode: check-change`, `rule: sparse`,
`margin: '0.02'`, `max-rounds: '20'`. The planner's `--differ` and
`--loss` control the projected scenario. They cannot change the registered
tables. The planner uses the [tuned scenario model](STATISTICS_TUNED.md#running-the-gate)
and its independent-error assumptions.

## Predictable choices

A loss means baseline passes and candidate fails. A gain means the
reverse. Let L and G count complete, observed losses and gains so far
and N count attempted pairs, including partial pairs. At the start of a
round the [policy](../src/arci/sparse.py) selects a separate table for
each direction using the previous complete prefix.

- At registration use both 6% tables. For later PASS bets use the 1%
  table when (L + G) / N is strictly below 2%.
- For later BLOCK bets use the 1% table when G / N is strictly below 1%.
  New regressions can increase losses even when baseline variability is low.
- Otherwise use the corresponding 6% table. A zero stake retires that
  direction permanently. Capital never transfers between directions.

For reference disagreement d = .01 or .06 the PASS working model has
probabilities d/2 each for losses and gains. BLOCK adds twice the margin
to the loss probability and subtracts that probability from ties.
The [same backward recursion as Bellman](STATISTICS_BELLMAN.md#how-the-stakes-are-computed)
uses a stake grid of 1/64 to 32/64. Only the working model and continuation
costs change. Costs below are in ten-thousandths of the value of reaching
a correct decision.

| Tasks | Margin | PASS 6% | BLOCK 6% | PASS 1% | BLOCK 1% |
|---:|---:|---:|---:|---:|---:|
| 100 | 2 pts | 585 | 440 | 100 | 50 |
| 100 | 3 pts | 5 | 500 | 50 | 10 |
| 200 | 2 pts | 20 | 290 | 10 | 10 |
| 200 | 3 pts | 1 | 10 | 10 | 10 |

When neither claim has already won, stop with INCONCLUSIVE if both
stakes retire or the only remaining direction is at the maximum distance
bin, at least 320 units of rounded distance. Also stop if the observed
net loss (L − G) / N is too close to the margin. At rounds six and seven
the band spans 85% through 115% of the margin. From round eight it spans
75% through 125%. Both endpoints are included. For a two-point margin
these bands are 1.7–2.3 points and 1.5–2.5 points. This calculation
only decides whether to stop without a claim. It cannot issue PASS or
BLOCK. The evidence update still uses conservative bounds for missing
labels.

## Why anytime validity is retained

The [complete-round assumptions and proof](STATISTICS_BELLMAN.md#statistical-contract)
apply. Fix the registration, task set, configurations, scoring, pairing,
launch order and retry policy before any evaluation. Given all prior
rounds, latent differences D = candidate − baseline must be independent
across tasks in the next round. The arms of each pair may depend on
one another. The average conditional mean must stay on the tested side
of the null at every round. Each unavailable label must have a meaningful
latent binary outcome. Use the smallest possible difference l for PASS
and largest possible difference u for BLOCK. Observed labels must be
truthful. Keep the [error, warning and veto rules](STATISTICS_TUNED.md#what-a-decision-means).

The two stakes p and b are predictable and common to every task in
their round. With margin m, multiply each directional wealth by the
product over tasks of its factors.

```text
PASS    1 + p (l + m) / (1 − m)
BLOCK   1 − b (u + m) / (1 + m)
```

All factors are at least 1/2. The conservative factors are bounded above
pointwise by their complete-data counterparts. For complete data,
conditional independence gives the product of the expected factors.
Under the corresponding null their arithmetic mean is at most one,
so their product is at most one. The wealth processes are therefore
nonnegative supermartingales at round ends, including table switches,
zero stakes and early stops.

At 100 tasks both start at one. At 200 tasks PASS starts at **5/9** and
BLOCK at **4/5**. These smaller initial values add conservatism in the
larger panel, where a development resample showed sensitivity to
within-round dependence. No unused capital returns. A decision still
requires an exact integer comparison against 40. Ville's inequality
bounds the chance of ever crossing by the starting value divided by 40,
at most **2.5% per direction**. With 200 tasks those bounds are 1/72 for
PASS and 1/50 for BLOCK. At equality either claim is incorrect. The
union bound is at most 5% in one registered campaign. This argument
requires no correct specification of either disagreement model.

This proof does not apply to arbitrary cross-task shocks, a favorable
subgroup chosen after evaluation, repeated restarts or selecting the
better of several gates after looking at the outcomes. A favorable rate
in a simulation cannot establish the assumptions on a real provider.

## Reproduction and audit

`arci-change/6` registers `sparse/1` and a [table digest](../bench/sparse_lock.json)
for each supported design. The digest binds the four betting tables,
initial wealth, cost constants, bands, resolution, cap and threshold.
`arci-change-decision/6` records both actual stakes per round.
`arci-change-report/5` distinguishes crossing, futility, monitor, budget
and cap. Planner JSON uses `arci.plan.change.v6`. As for Bellman, replay
the ordered inputs from both arms using `arci verdict`, omit discovery
and supply the previous sealed decision via `--previous` to verify the
chain. The importer validates all supplied data even after a stop.
