# Cost-aware decisions for small paired suites

The opt-in `bellman` rule uses early stopping to spend more rounds where an
additional round has a better chance of settling the decision. It can also
end early with INCONCLUSIVE. Its power depends on the task distribution.
The [head-to-head study](../bench/BELLMAN.md) gives estimates for four
synthetic settings.

If your unchanged versions rarely disagree on a task, see the separate
[sparse rule](STATISTICS_SPARSE.md) and its [comparison](../bench/SPARSE.md).

## When to use it

Use **100 or 200 registered tasks**, a mean pass-rate loss margin of **2 or
3 percentage points**, and a cap of **20 evaluated rounds**. Use independent
task pairs and fresh rounds. The arms within one pair may be coupled. For a
shared disruption across tasks, consider the [round rule](STATISTICS_TUNED.md).
Other sizes and margins retain their existing options. Selecting Bellman on
an unsupported design produces an error. An unknown task count is checked
after the single unscored discovery launch.

A campaign can use up to **41 launches** including discovery. The comparison
target of 20 launches is an average over repeated campaigns. A hard limit
such as `--max-launches 19` can truncate a campaign before a decision and
will change the power estimates. Always count INCONCLUSIVE as unresolved.
Do not restart until the answer changes.

```sh
arci plan change --rule bellman --tasks 100 --margin .02 --max-rounds 20 \
  --differ .22 --loss .04 --simulations 2000 --seed 25

arci check-change --rule bellman --margin .02 --max-rounds 20 --format csv \
  --baseline 'python evaluate.py old {out}' --candidate 'python evaluate.py new {out}' \
  --out-dir campaign

arci change-report campaign --redact-task-ids
```

Replace the example commands with your own harness. The Action accepts
`mode: check-change`, `rule: bellman`, `margin: '0.02'` and
`max-rounds: '20'`. Pin a checkout that contains this implementation.
Floor, critical-task, interval, example and round-cluster options cannot
be combined with this rule. The planner uses the [tuned scenario
model](STATISTICS_TUNED.md#running-the-gate), including its assumptions
about errors. Its `--differ` only changes the projection. It cannot refit
the registered betting tables.

## Statistical contract

Fix the suite, equal weights, margin m, horizon, policy, both configurations,
grading, arm order and retry policy before seeing evaluated outcomes. For
each attempted task define the latent binary difference D = candidate −
baseline. Its range is [−1, 1]. Each missing arm requires a meaningful latent
label. Keep truthful observations. Use the lower possible difference l for
PASS and upper possible difference u for BLOCK. The [partial observation,
error and monitor rules](STATISTICS_TUNED.md#what-a-decision-means) apply.

Let the history contain the registration, all previous rounds, their missing
labels and flags. Conditional on this history, the latent differences must be
independent across tasks within the next round. Task laws may be heterogeneous.
The average conditional mean must remain on the tested side of the null at
every round. A final average after a trend or an order effect is insufficient.

Each direction starts at wealth one. Before the next round the two tables
select rational stakes p and b between 0 and 1/2. They are constant across
all tasks for that round. For each task multiply the respective products by

```text
PASS     1 + p (l + m) / (1 − m)
BLOCK    1 − b (u + m) / (1 + m)
```

PASS asserts mean loss strictly below m. Its null requires the average
conditional mean of D to be at most −m. BLOCK asserts strictly above m,
with the reverse null. Every factor is at least 1/2. Completing missing
observations conservatively decreases each direction's product pointwise.
For complete observations, conditional independence makes the expectation
of the round product equal the product of the expected factors. Under
the corresponding null their arithmetic mean is at most one. The
arithmetic–geometric mean inequality bounds that product by one.

Each wealth process is therefore a nonnegative supermartingale at complete
round ends. A zero stake freezes that direction forever. It never transfers
capital to the other direction. Neither this retirement nor futility stopping
can increase the chance of ever crossing. Ville's inequality bounds that
probability at **1/40 per direction**. Equality at the margin makes either
claim wrong, so the union bound is 1/20. The guarantee covers one registered
campaign, including the data-dependent choice to stop at a complete round.

Separate stakes do not require a shared-stake log identity. If both products
begin a round below 40, a PASS crossing requires a round multiplier greater
than one. By the arithmetic–geometric mean inequality this requires the
average of l + m to be positive. A BLOCK crossing needs the average of
u + m to be negative. Both cannot occur because l ≤ u. An unexpected conflict
is treated as unresolved. A veto by a monitor can only withhold a claim.

## How the stakes are computed

The four designs and [policy hashes](../bench/bellman_lock.json) were fixed
before confirmation. The [solver](../src/arci/bellman.py) works backward
from 20 rounds, separately for the two directions. Let x be the current
distance to crossing, clipped at 320 bins. Compute it by the exact ceiling
of 32 log₂(40 / wealth) with integer comparisons. A crossing uses the actual
integer products, independent of clipping or the displayed wealth.

At zero distance the value is one. With no rounds left and positive distance
the value is zero. Otherwise, for each candidate stake a/64 with a from
1 through 32, compute the expected next value under the working model.
Subtract the direction's per-round penalty. Choose the highest positive
value, breaking ties toward the smaller stake. When none is positive,
retire that direction. Stop for futility when both retire, even if some
budget remains.

| Tasks | Margin | PASS penalty | BLOCK penalty |
|---:|---:|---:|---:|
| 100 | 2 pts | 0.0205 | 0.0185 |
| 100 | 3 pts | 0.0430 | 0.0390 |
| 200 | 2 pts | 0.0395 | 0.0360 |
| 200 | 3 pts | 0.0510 | 0.0650 |

The penalties are fractions of the reward for a correct crossing. The
working PASS distribution has loss and gain probabilities 0.11 each.
The BLOCK model adds 1.6m to the loss probability and subtracts 0.4m
from the gain probability. The rest are ties. Reference count weights
below or equal to 10⁻¹⁴ are omitted and the others renormalized. The solver
interpolates log-wealth shifts between bins, scales transition probabilities
and values to integers in billionths and uses exact discrete convolution.
These approximations affect the selected stakes and power only. The
validity argument does not require the reference distribution to be true.

## Audit and rollback

The `arci-change/5` rule stores `bellman/1` and a digest committing to the
two tables and design. Decision schema `arci-change-decision/5` records
the two actual stakes per completed round. `arci-change-report/4`
distinguishes a futility stop, monitor hold, budget stop and cap. Use
`arci verdict` on both arms' ordered snapshots, skipping discovery. Supply
the prior sealed decision with `--previous` to reproduce a chain link.
All supplied inputs are structurally validated, even after an early stop.
Older campaigns retain their original readers and semantics. Omit the
option for future campaigns to use the previous default.
