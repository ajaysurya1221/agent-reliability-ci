# Preregistered descriptive breakdown for Bellman with gate 5

Freeze this analysis with the independent observer's addendum before the
confirmation beacon. Publish the tables for a completed hit or miss.
The analysis cannot change the registered tests, rescue a miss or qualify
a release. Expect losses at 0.75×, especially at 200 tasks and two points.

## What the evidence supports

The [confirmation protocol](../CONFIRMATION.md) can establish superiority
or parity only for the **pooled dedicated panel** versus raw K10. Superiority
requires a strictly positive registered lower bound. Otherwise parity requires
both endpoints strictly within ±1 percentage point. Equality fails that test.
Show which outcome applied and report an unresolved result as unresolved.
The comparison gives no blanket claim about individual margins, embedded
workloads, homogeneous traffic, transfer or real-agent behavior.

## Observer command

Use the same independently witnessed inputs as the [exactness audit](EXACT.md).
A successful invocation emits compact JSON on stdout. Archive the canonical
bytes, their digest and the signed observer decision separately. Exit 3
invalidates this report. Retain failed evidence and investigate it under
the same registration.

```sh
python -B -m bench.v4.assurance97.breakdown \
  --snapshot "$SNAPSHOT" --lock "$LOCK" --registration "$REGISTRATION" \
  --round "$ROUND" --randomness "$RANDOMNESS" --tape-sha256 "$TAPE_SHA256"
```

The observer verifies all files in the full schedule and reconstructs all
chronological permutations. Match the resulting `tape_sha256` and
`orders_sha256` to `replay.tapes` and `replay.orders` from the independent
full regeneration. This reporting step itself regenerates no task outcomes.

## Family and estimands

The low cohort contains 60,000 independent streams of 432 chronological
campaigns each. Start each policy's ledger empty and retain all 18 instances
of each law within the stream. The permutations control prior history and
admission. Group only after replaying the whole stream.

For each group, record candidate correct decisions minus raw K10 correct
decisions on the same draws. The denominator includes errors and inconclusive
outcomes. Compute two-sided intervals for 45 groups.

- 24 individual laws, including both D and B populations.
- Three relative losses at 0.50×, 0.75× and 1.25×.
- Two nominal margins at two and three points.
- Four task-count and margin designs.
- Twelve design and relative-loss combinations.

In addition, compute one upper bound per individual law on mean Bellman
launches including discovery. Use a separate simultaneous 95% family with
`δ = 0.05 / (2 × 45 + 24)` per tail. The 24 subgroup costs describe the
dedicated traffic mix. They are separate from the 1,084 registered mean
cost gates. Retain and label every observed subgroup mean above 20.

For each stream, sum the paired differences or charges across that group's
positions. Store the integer sum and sum of squares of those stream totals.
Use the [empirical Bernstein implementation](../../night_eval_stats.py)
with unbiased sample variance across streams. The support width per position
is 2 for differences in [−1, 1] and 38 for launch costs in [3, 41]. Multiply
the width by the group size before computing the radius, then divide the
mean and radius by that size. Intersect bounds with the support. All reported
difference estimates are fractions. Multiply by 100 for percentage points.

## Comparator interpretation

Report raw `K10` beside `both_law`, with all six frozen [diagnostics](../../LOW_K10.md)
available. All use 20 launches at a single look. The law-aware diagnostic
knows whether the population is D or B and targets both ARCI directional
error limits using a previously frozen calibration. It does not ensure equal
achieved error or anytime validity. Never refit on the observer's draws.
The independent digest check pins the same eight diffuse-law fits as the
scorer. Keep the separate [tilted-witness study](../k10-dev.json) labeled
as development. Its 11/24 PASS and 12/24 BLOCK overshoots refer to validation
point estimates only. In both directions none of the 24 simultaneous lower
bounds exceeded its target. This does not establish compliance either.

Show actual false PASS and false BLOCK fractions on the 200,000 independent
boundary streams alongside their registered intervals from the main report.
The diffuse boundaries support all six diagnostics. The eight concentrated
boundaries contain repeated raw columns only, so the analysis excludes those
columns. Other policy and diagnostic counts, rates and mean launches are
point estimates outside the 114-tail family.
