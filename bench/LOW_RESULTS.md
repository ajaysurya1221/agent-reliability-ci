# A 0.357-point lead in the dedicated mixed-design simulation

**Scope correction after review.** This is an in-distribution result. The
working laws, alternative grid and volatility thresholds were designed
around the synthetic populations. Fresh random draws alone do not establish
transfer. In the broader 236-position streams the same 24 low-disagreement
settings gave 184,002 correct ARCI decisions out of 480,000 (38.334%)
against 42.438% for K10, a deficit of **4.104 points**. Prior ledger Apex
made 184,000. This post-hoc extraction has no registered subgroup interval.
The private single-design estimate from the review was unavailable for
independent replay. The [follow-up study](frontier/README.md) recreates
that experiment on fresh, separately labeled development streams.

The reported 0.75× losses combine unequal error allowances, a deadline,
uncertainty about the population and transfer of saved launches across
campaigns. See the [matched-witness study](frontier/BOUNDS.md) for both
200-task, two-point settings. The fixed ten-round impossibility result
does not apply to arbitrary policies with a variable deadline. At 200 tasks
the ARCI limits are 1/72 for PASS and 1/50 for BLOCK. At 100 they are
1/40 for both. Calibration at one null law cannot establish anytime validity.

17 December 2026 · [Protocol](LOW_PROTOCOL.md) · [Confirmation data](low_results.json.gz)
· [Selection data](low_selection.json.gz) · [Development record](LOW_DEVELOPMENT.md)

**Result.** On 25,920,000 dedicated synthetic campaigns, the routed policy
made 11,069,787 correct decisions (42.708%) against 10,977,198 (42.350%)
for unmodified agentstats 0.14.0 K10. That is 92,589 additional correct
decisions. The simultaneous interval for the difference is **+0.248 to
+0.466 percentage points**. ARCI averaged 19.108 launches including
discovery. K10 used exactly 20. All 11 registered simulation gates passed.

**Decision.** Keep this policy in research. It wins 13 of 24 individual
comparisons by observed rate. K10 wins all eight at 0.75× the decision
margin. A history switch protects the mixed benchmarks. Applying the
specialized model indiscriminately produces severe regressions. These results
justify an independent replication on fresh, prospectively ordered workloads
before any live shadow or production proposal.

## What the aggregate hides

A correct decision picks the true side of the margin. Wrong, inconclusive
and error outcomes score zero. The alternatives are equally weighted
within each row. Natural Apex has no bank. Prior is the frozen Apex policy
with the same ledger. The difference is routed ARCI minus raw K10 in points.
The last column gives the routed mean on the alternatives. Subgroups are
descriptive, including sign counts. Their sample sizes do not turn them
into separately qualified wins.

| Alternatives | Routed | K10 | Difference | Prior | Natural | Launches |
|---|---:|---:|---:|---:|---:|---:|
| Dedicated low | 42.708% | 42.350% | +0.357 | 37.551% | 38.554% | 19.108 |
| 0.50× | 79.450% | 78.233% | +1.216 | 72.415% | 73.667% | 19.638 |
| 0.75× | 26.560% | 29.993% | −3.433 | 20.756% | 21.571% | 20.245 |
| 1.25× | 22.113% | 18.824% | +3.289 | 19.482% | 20.423% | 17.441 |
| Population D | 49.930% | 48.056% | +1.874 | 42.455% | 43.464% | 20.522 |
| Population B | 35.485% | 36.645% | −1.160 | 32.646% | 33.643% | 17.694 |
| Stress | 24.285% | 20.615% | +3.670 | 24.286% | 24.923% | 17.876 |
| Stress, swaps | 22.290% | 12.187% | +10.103 | 22.290% | 22.913% | 17.879 |
| Stress, no swaps | 26.281% | 29.044% | −2.762 | 26.281% | 26.933% | 17.872 |
| Historical bootstrap | 92.915% | 89.270% | +3.646 | 92.915% | 93.149% | 15.132 |
| Outside, mixed | 44.172% | 46.283% | −2.111 | 44.172% | 44.417% | 16.123 |

ARCI made 8,091 wrong decisions on the low alternatives, K10 made 19,586
and prior ledger Apex made 4,758. The improved policy buys power at some
cost in wrong decisions versus prior Apex. Directional control still holds
under the conditional assumptions in the [proof](LOW_PROTOCOL.md).

### The switch matters

The low model starts only after 12 compatible prefixes among the previous
16 completed campaigns. It ran 24,362,375 times on low streams (93.991%),
310 times in 25.92 million stress campaigns, 160 times in 4.72 million
outside campaigns and zero times in both the historical and remaining
original benchmark cohorts. The stress advantage is inherited from Apex.
The 16-campaign boundary stream remains cold by construction, so the
always-enabled model had to pass the same boundary screen separately.

| Cohort | Routed correct | Always enabled correct | Always enabled highest position mean |
|---|---:|---:|---:|
| Low | 42.708% | 43.089% | 25.959 |
| Stress | 24.285% | 12.828% | 26.150 |
| Historical | 92.915% | 49.501% | 18.548 |
| Other benchmark cells | 52.698% | 45.577% | 25.836 |

Each counterfactual bank starts empty. A regime change immediately following
16 quiet campaigns is a concrete hazard. Next evaluate abrupt changes,
short histories, clustered ordering and transitions between tools and
models. Include the first campaigns following every transition. Preserve
the current registration. Use new development and new confirmation streams
for any improved controller.

## Cost and error controls

The deterministic charge bound was checked throughout the 133,440,000
campaigns. The maximum excess over 20K in a consecutive window reached
60 and the largest individual debit reached 41. No prefix exceeded 20K.
The separate statistical mean-cost requirement covers the 1,084 legacy
positions. **Ten of the 24 new low laws averaged over 20** within mixed
low streams. An isolated campaign type does not inherit a 20-launch ceiling
from the pooled result. In a stream consisting solely of one type the
pathwise prefix inequality would still apply.

| Registered check | Observed extreme or simultaneous bound | Result |
|---|---|---|
| Empty prefixes and all windows | Excess at most 0 and 60 respectively | Pass |
| Per campaign | At most 41 launches | Pass |
| Legacy mean launch cost | Highest upper bound 19.6243 | Pass |
| 712 damaging directions | Largest upper bound divided by allowance 0.8281 | Pass |
| 144 historical guards | Weakest lower difference −0.4245 points, threshold −1 | Pass |
| 12 historical endpoints | Weakest lower difference +0.7135 points | Pass |
| Stress vs K10 | Lower difference +3.5634 points | Pass |
| Stress vs natural Apex | Lower difference −0.7251 points, threshold −1 | Pass |
| Low vs natural Apex | Lower difference +4.0503 points, threshold −1 | Pass |
| Low vs prior ledger Apex | +5.1567 points, lower difference +5.0532 | Pass |
| Low vs raw K10 | +0.3572 points, lower difference +0.2480 | Superior |

The proofs require the directional null to hold conditionally before each
pair and independence across task pairs given the past. Equal-stake products,
predictable action choices, adverse missing-outcome completion and the
[certified final PASS bet](LOW_LIMITS.md) preserve the initial directional
bounds. Paired inference uses independent streams as replicates. Simulation
does not establish these assumptions for deployed agents, shared shocks
or common latent infrastructure failures.

## What happened to the report's error hypothesis

At the exact margin, either decision is an error. On eight **diffuse**
boundaries K10 false PASS ranged from 2.742% to 3.883%. Every simultaneous
lower bound exceeded 2.5%. On eight **concentrated** counterparts the range
was 0.0035% to 0.874%. The diffuse result should not be generalized to all
low-disagreement workloads. ARCI's cold policy and its enabled policy each
cleared their directional checks.

| Fixed-look diagnostic | Law-specific score | Shared score |
|---|---:|---:|
| Raw K10 | 42.350% | 42.350% |
| PASS target 2.5% | 40.108% | 39.149% |
| PASS target at ARCI's capital | 37.895% | 36.837% |
| Both directions at ARCI's capitals | 38.962% | 37.519% |

The registered law-specific PASS adjustment reduced K10's score by
4.4555 points, 92.8% of its 4.7995-point advantage over prior ledger Apex.
The lower bound on the reduction beyond half the old advantage was +1.945
points. That supports the specified sensitivity hypothesis. Targeting
2.5% at both sizes instead accounts for 46.7%. The stronger result depends
on using the stricter 1/72 PASS target at 200 tasks. Some fitted rates
landed above their targets on fresh data. These are oracle or shared
threshold substitutions, with no claim to exact size, causality or anytime
validity. [K10 implementation and calibration](LOW_K10.md)

## Every low law

Each row pools 18 fresh draws per independent stream across 60,000 streams.
D has mostly near-deterministic successes. B includes a small group of
volatile tasks. The true loss is expressed relative to the decision margin.
The 200-task, two-point subgroup is the highest-priority shortfall. Its
two 0.75× laws trail K10 by over seven points each.

| Population | Tasks | Margin, points | Loss ratio | Routed % | K10 % | Gap, points | Prior % | Launches |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D | 100 | 2 | 0.50 | 74.304 | 69.787 | +4.516 | 60.123 | 22.801 |
| D | 100 | 2 | 0.75 | 20.512 | 23.660 | -3.148 | 14.314 | 20.117 |
| D | 100 | 2 | 1.25 | 12.858 | 11.029 | +1.829 | 13.672 | 15.146 |
| B | 100 | 2 | 0.50 | 44.638 | 44.359 | +0.279 | 39.868 | 19.498 |
| B | 100 | 2 | 0.75 | 12.019 | 14.331 | -2.312 | 9.702 | 15.367 |
| B | 100 | 2 | 1.25 | 7.470 | 9.145 | -1.675 | 9.624 | 11.465 |
| D | 100 | 3 | 0.50 | 91.268 | 87.508 | +3.759 | 81.163 | 19.913 |
| D | 100 | 3 | 0.75 | 31.404 | 32.787 | -1.383 | 23.749 | 21.982 |
| D | 100 | 3 | 1.25 | 23.196 | 17.290 | +5.906 | 18.946 | 18.817 |
| B | 100 | 3 | 0.50 | 73.393 | 69.669 | +3.724 | 62.976 | 20.617 |
| B | 100 | 3 | 0.75 | 20.813 | 22.164 | -1.351 | 16.723 | 18.490 |
| B | 100 | 3 | 1.25 | 14.509 | 14.108 | +0.401 | 14.836 | 14.532 |
| D | 200 | 2 | 0.50 | 92.606 | 91.918 | +0.688 | 83.489 | 19.486 |
| D | 200 | 2 | 0.75 | 28.844 | 36.132 | -7.288 | 21.186 | 21.635 |
| D | 200 | 2 | 1.25 | 26.541 | 21.824 | +4.717 | 24.192 | 19.703 |
| B | 200 | 2 | 0.50 | 66.153 | 71.004 | -4.852 | 62.545 | 20.067 |
| B | 200 | 2 | 0.75 | 15.435 | 22.536 | -7.101 | 13.501 | 16.588 |
| B | 200 | 2 | 1.25 | 13.975 | 16.228 | -2.253 | 15.859 | 14.021 |
| D | 200 | 3 | 0.50 | 99.185 | 98.774 | +0.411 | 97.081 | 15.743 |
| D | 200 | 3 | 0.75 | 50.721 | 51.554 | -0.834 | 38.755 | 25.443 |
| D | 200 | 3 | 1.25 | 47.719 | 34.404 | +13.315 | 32.792 | 25.478 |
| B | 200 | 3 | 0.50 | 94.049 | 92.846 | +1.203 | 92.070 | 18.978 |
| B | 200 | 3 | 0.75 | 32.731 | 36.782 | -4.050 | 28.118 | 22.340 |
| B | 200 | 3 | 1.25 | 30.637 | 26.567 | +4.070 | 25.934 | 20.363 |

## Evidence trail

- [Selection registration](https://github.com/ajaysurya1221/agent-reliability-ci/commit/ba538013525512dcac0c196b70961cbfb0dd14b1)
  reached GitHub before [round 6735523](https://api.drand.sh/public/6735523).
  On 2,384,032 selection campaigns, low scores were 42.721% for steady,
  42.682% for flex and 42.666% for guard. Steady won the prespecified rule.
- [Confirmation registration](https://github.com/ajaysurya1221/agent-reliability-ci/commit/ef16853d3304528ce92f64faee6bf196e0d3b9ac)
  reached GitHub before [round 6735536](https://api.drand.sh/public/6735536).
  Two public endpoints agreed on each response. The offline check binds
  the signature digest and does not authenticate BLS independently.
- A desktop update interrupted confirmation. All 100,690,000 saved campaigns
  passed their original per-shard seed, length and integrity checks before
  resuming the same registration. The remaining 32,750,000 completed with
  no change to the policy, seed, counts or analysis.
- The registered verification scanned all shards, regenerated the preselected
  subset by cohort and family or layout, and reproduced the same summary.
  The [separate numerical audit](low_audit.py) found no gate failures.
  Follow the [reproduction commands](LOW_PROTOCOL.md) with the full history.
  Raw tapes stay in the ignored runs directory. The published gzip contains
  aggregate counts, histograms, paired moments, costs and bound calculations.
- A post-registration [scalar ledger check](../tests/unit/low/replay_ledger.py)
  then walked all 133,440,000 campaign records without the vector projection.
  It agreed on all activation totals, debit histograms, verdict counts, worst
  window excesses, paired low and stress moments and the complete tape digest.
  It checks accounting on the sealed records. It does not regenerate agent
  labels. Run `python -B tests/unit/low/replay_ledger.py` after reproduction
  with the repository root and src on PYTHONPATH.

| SHA-256 | Value |
|---|---|
| Policy | `5fb1cdd0cc4f6bac81e83acf99f986568465a6e65e7926918c3455beb3c86d67` |
| Confirmation tape | `7cd7f26faa404320d6953b79d6582a3f142d6363d5822dea7430baa6350eec51` |
| Uncompressed result | `0e8626a7e629eee445800b6de53f572719f557a49ac0ce580a5231b687acd349` |
