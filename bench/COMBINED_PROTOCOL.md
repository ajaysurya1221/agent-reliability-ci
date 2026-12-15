# Four-design replication on historical panels

## Question and prior information

Can **one fixed policy**, using only the task count and predeclared
margin to choose an implementation before observations, preserve the
primary and transfer leads, improve intermittent comparisons and clear
every one-point historical guard against agentstats K10 within budget?

This is a separate exploratory study. The [stable-baseline study](NEXT_PROTOCOL.md)
and [100-task diagnostic](EDGE_PROTOCOL.md) have already been examined.
Those findings motivated this design. No score, verdict, simulated
observation or interval from those studies contributes to this estimate.
The historical sources and synthetic mechanisms remain familiar. Fresh
draws measure Monte Carlo precision conditional on them. These data do
not qualify for external confirmation, pilot, preview or deployment.

## Decision before scoring

- Use [the forecast with adaptive stakes](edge_predict.py) for 100 tasks
  and two points only. Keep [the stable-baseline choice](next_best.py)
  on the three other designs. The [dispatcher](combined_policy.py) pins
  the original four component digests and the component source closure.
  There is no new fitting or in-campaign model choice.
- Use the original conditional [directional proof](NIGHT_PROTOCOL.md#conditional-guarantee)
  and original per-design thresholds, including the positive 1/16
  factor floor for the new 100-task forecast. Conditional independence
  and a null on every reached round are essential. Treat the whole-round
  and mixture layouts as sensitivity checks.
- Compare only the dispatcher's exact stopping rule and agentstats K10
  on paired draws. Keep earlier comparisons with the other benchmarks
  separate. A correct decision requires the specified PASS or BLOCK,
  with zero credit for a non-decision. No power score at the boundary.
- Register all 1,084 settings, runtime, sources and policies before
  generating a fresh 256-bit random seed. Simulate 150,000 replications
  on each of 144 historical settings, 20,000 on each of 364 independent
  core settings and 12,000 on each of 576 stress settings. Use fresh
  PCG64 substreams specific to the replication, design and workload.
  Include one discovery and two launches per reached round for ARCI.
  K10 uses ten launches per arm. Never increase counts in response to
  results or analyze a subset as a complete study.
- Require all 1,084 simultaneous upper mean launch limits at most 20,
  maximum launches at most 41 and no failed directional upper limit
  on independent core and taskwise stress settings. Count each of the
  144 historical differences whose simultaneous lower limit is
  strictly above minus one point. Require all 144.
- Require positive paired lower bounds for each of the four pooled
  primary and four pooled transfer endpoints and each of the four
  intermittent flip rates. Also report results for all four primary
  designs, the other challenges, all six stress groups and the near-margin
  losses without swaps. A lead on historical endpoints says nothing
  about winning on every stress setting. Do not infer equality from
  an inconclusive result.
- Reuse the [one-family procedure](NEXT_PROTOCOL.md#uncertainty) on
  this complete grid. Allocate 0.015 to paired contrasts, 0.015 to
  cost and 0.020 to directional limits. Every estimate in a registered
  group weights each draw equally. Report other averages descriptively.
  Local files cannot establish external chronology or seed independence.
  Keep all earlier misses visible regardless of this replication.
