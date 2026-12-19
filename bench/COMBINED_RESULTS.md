# ARCI versus agentstats K10 on four designs

**ARCI met the historical study criteria. Keep it in research.**
On 35,792,000 fresh paired simulations, ARCI made the correct call
93.62% of the time on primary workloads, compared with 90.62% for
agentstats K10. ARCI averaged 13.92 launches there, including discovery.
All 12 required endpoint comparisons favored ARCI. The least favorable
historical setting cleared the one-point tolerance by just **0.00175
percentage points**. K10 still led on losses close to the decision margin.

The [protocol](COMBINED_PROTOCOL.md) and [four policy digests](combined_policy.py)
were fixed before this stream. Earlier scores informed which rule to
test. This report uses a new simulation run throughout. The historical
panels have been used repeatedly, so its bounds measure simulation error
under those particular laws. They cannot establish performance on new
tasks, agents or deployment environments.

## What to use for further research

At 100 tasks and two points use [the adaptive forecast](edge_predict.py).
It distinguishes persistent changes from occasional flips using completed
rounds and estimates when another pair is worth the cost. At 200 tasks
and two points use [the continuation controller](next_stop.py).
At both three-point designs use [the posterior forecast](next_predict.py).
The implementation selects by task count and margin before observing
outcomes. No runtime switch uses a panel name or a hypothetical effect.
The working models can choose bets or retire a campaign. Only the
registered evidence crossing can issue a directional verdict.

## Paired results

A correct call is the required PASS or BLOCK. Inconclusive outcomes
count as misses. The two methods receive identical simulated observations
up to the point where each stops. K10 uses ten runs per arm at a single
look. ARCI pays for one discovery launch and two launches per completed
pair. Tables show percentages, differences and simultaneous one-sided
lower bounds in percentage points. Values are rounded separately.

| Historical workload | ARCI | K10 | Gap | Lower bound | ARCI mean launches |
|---|---:|---:|---:|---:|---:|
| Primary | 93.62 | 90.62 | +3.00 | +2.95 | 13.92 |
| Transfer | 92.22 | 88.62 | +3.60 | +3.56 | 15.01 |
| Mixed and intermittent changes | 93.05 | 89.24 | +3.81 | +3.76 | 14.80 |
| Intermittent changes only | 92.07 | 88.49 | +3.58 | +3.52 | 15.28 |
| Primary excluding balanced swaps | 93.32 | 91.01 | +2.31 | +2.24 | 13.90 |
| Transfer excluding balanced swaps | 91.78 | 89.28 | +2.50 | +2.45 | 15.02 |

Rows overlap. Each setting contributes 150,000 paired campaigns.
Primary uses two earlier tool panels. Transfer includes CLINC and
additional task slices sharing the tool panels' observation rounds.
The primary and transfer groups each include four endpoints. For diffuse
and concentrated losses, the intervention is twice the margin.

| Design | Primary ARCI | Primary K10 | Primary lower gap | Transfer ARCI | Transfer K10 | Primary mean launches |
|---|---:|---:|---:|---:|---:|---:|
| 100 tasks, 2 points | 80.10 | 75.33 | +4.61 | 79.69 | 73.24 | 16.77 |
| 100 tasks, 3 points | 97.02 | 93.39 | +3.53 | 97.23 | 93.97 | 14.07 |
| 200 tasks, 2 points | 97.61 | 94.15 | +3.36 | 97.21 | 94.26 | 13.94 |
| 200 tasks, 3 points | 99.75 | 99.62 | +0.10 | 99.76 | 99.68 | 10.92 |

### Endpoint tests

| Group | Intervention | ARCI | K10 | Gap | Lower bound |
|---|---|---:|---:|---:|---:|
| Primary | Unchanged | 95.89 | 94.95 | +0.94 | +0.85 |
| Primary | Balanced swaps | 94.52 | 89.44 | +5.08 | +4.96 |
| Primary | Diffuse loss | 88.75 | 85.60 | +3.15 | +3.02 |
| Primary | Concentrated loss | 95.32 | 92.49 | +2.83 | +2.73 |
| Transfer | Unchanged | 95.74 | 94.93 | +0.81 | +0.75 |
| Transfer | Balanced swaps | 93.54 | 86.63 | +6.91 | +6.81 |
| Transfer | Diffuse loss | 85.09 | 81.43 | +3.67 | +3.56 |
| Transfer | Concentrated loss | 94.50 | 91.47 | +3.03 | +2.95 |
| Challenge | 50% flips | 91.23 | 88.62 | +2.61 | +2.50 |
| Challenge | 75% flips | 91.39 | 87.81 | +3.58 | +3.46 |
| Challenge | 90% flips | 92.36 | 88.58 | +3.78 | +3.66 |
| Challenge | 95% flips | 93.32 | 88.96 | +4.36 | +4.24 |
| Additional | Loss with one gain | 95.05 | 91.34 | +3.71 | +3.60 |
| Additional | Loss with two gains | 94.94 | 90.13 | +4.82 | +4.70 |

### How close the decision was

Of the 144 individual historical settings, ARCI led in 111, tied in 23
and trailed in 10. The simultaneous lower difference was positive in
98. All 144 exceeded the required −1 point. [The scorecard](combined_results.json)
lists every observed loss. The ten losses remain important even though
they cleared the tolerance.

Unchanged OA tasks 201–300 at two points were the closest. ARCI scored
73.2773% versus 73.7567% for K10. ARCI alone was correct on 9,883 draws
and K10 alone on 10,602. Both had the same correctness on 129,515.
The **−0.47933 point** estimate had a lower bound of **−0.998246
points**. Repeating the simulation could change this pass. We retained
the original sample size.

All 1,084 upper bounds on expected launch cost were below 20. The highest
was **19.96249** on the independent 100-task, two-point noise10/loss2
setting, with mean 19.5433. Costs exceeded 20 launches on 43.43% of
campaigns there, 15.25% on primary and 19.45% on transfer. The primary
and transfer 95th percentiles were 29. The largest observed cost was 41.
An individual user with a hard limit of 20 launches cannot rely on the
mean-budget result.

## Near the margin

K10 led in all six registered group averages below. A negative one-sided
lower bound on ARCI's advantage alone does not prove a K10 lead.
The 144 stress settings exactly at the boundary enter cost and error
analysis only. The other 432 have a correct direction.

| Source | Within-round sampling | ARCI | K10 | Gap | ARCI mean launches |
|---|---|---:|---:|---:|---:|
| Primary | Taskwise | 19.78 | 22.95 | −3.18 | 15.76 |
| Primary | 50% shared | 19.82 | 22.97 | −3.15 | 15.76 |
| Primary | Whole round | 19.71 | 22.82 | −3.11 | 15.74 |
| Transfer | Taskwise | 16.16 | 19.45 | −3.29 | 15.63 |
| Transfer | 50% shared | 16.26 | 19.48 | −3.23 | 15.63 |
| Transfer | Whole round | 16.23 | 19.39 | −3.15 | 15.62 |

The following pooled breakdowns are descriptive. Across all 432 stress
alternatives, ARCI scored **17.40%** and K10 **20.60%**. ARCI trailed
in 312 settings. With balanced swaps, ARCI led 13.88% to 12.18%.
Without swaps ARCI trailed in 209 of 216 settings, scoring **20.92%
versus 29.02%**. Here ARCI returned inconclusive 79.03% of the time
and made a wrong directional call 0.051% of the time. K10's corresponding
rates were 70.83% and 0.146%. The largest no-swap design deficit was
at 200 tasks and three points, 31.58% versus 44.99%.

### Can later stopping close the gap?

We [replayed](continuation_probe.py) all 864,000 draws on the 72
taskwise no-swap alternatives. We held the bets, forecasts, crossing
thresholds and vetoes fixed and removed the option to retire early for
futility. The resulting paths keep taking paired rounds until a crossing
or the 41-launch limit. The [diagnostic](continuation_probe.json) reuses
the same observations after inspecting results. It is descriptive and
ineligible for the equal-budget comparison.

| Loss relative to margin | ARCI | K10 | ARCI without early retirement | Mean launches without early retirement | Still behind K10 |
|---|---:|---:|---:|---:|---:|
| 0.50 | 43.72 | 55.17 | 59.51 | 29.94 | 3/24 |
| 0.75 | 9.27 | 18.83 | 15.67 | 38.54 | 22/24 |
| 1.25 | 9.68 | 13.47 | 16.75 | 38.85 | 4/24 |
| All three | 20.89 | 29.16 | 30.64 | 35.78 | 29/72 |

Removing retirement increased mean launches from 16.62 to 35.78 and
exceeded the mean budget on 70 of 72 settings. Every original decision
and its time were preserved. For fixed bets, a retirement rule can
discard a later crossing, but cannot create a new one. Even the full
paths fell short at 0.75 of the margin on these draws. Investigate
forecast and stake choices for small positive slack on the PASS side
before optimizing continuation again. Use new development draws and
repeat the full historical and cost checks for any new candidate.

Run `python -m bench.continuation_probe --jobs 5` for a fresh replay
of this diagnostic. The program checks the original observations,
launch histograms and correct counts, then verifies the extended
vector calculation against scalar integer arithmetic on 866 paths.

## What the guarantees cover

For [the conditional proof](NIGHT_PROTOCOL.md#conditional-guarantee),
fix the ordered tasks, margin, pairing and rule in advance. Task pairs
must be independent conditional on all information before each reached
round, and the directional null must hold at every such round. Dependence
within a pair is allowed. Shifts sum exactly to zero, the stake in each
direction is common across tasks, and missing grades receive the least
favorable completion. These properties control each wealth process.
Changing the forecast based on completed observations or stopping
early preserves the directional bounds under that contract.

| Tasks | False PASS limit | False BLOCK limit | Largest simulated upper PASS | Largest simulated upper BLOCK |
|---|---:|---:|---:|---:|
| 100 | 1/40 | 1/40 | 1.844% | 1.814% |
| 200 | 1/72 | 1/50 | 1.109% | 1.595% |

All 648 applicable directional upper limits passed across 556 independent
and taskwise settings. This checks the implementation. Dependence across
tasks can break the proof. In the whole-round stress cases, five of
240 upper limits exceeded the corresponding independent-case thresholds.
Their observed frequencies were below those thresholds. Neither result
establishes an error guarantee for shared shocks. For that deployment
scenario, use the separately justified [round model](centered_round.py)
when its contract holds, or withhold inference.

## Reproduce the run

Use [the isolated validator](NIGHT_RESULTS.md#reproduce-from-the-checkout)
and the historical Git objects. One joint family allocates 0.015 across
1,151 paired power comparisons, 0.015 across 4,336 cost limits and 0.020
across 2,544 directional limits. The [interval calculation](NEXT_PROTOCOL.md#uncertainty)
uses common outcomes within a draw. Each historical setting has 150,000
draws, each independent core setting 20,000 and each stress setting 12,000.
The engine performed 17,927 ARCI scalar checks and 17,896 checks against
agentstats 0.14.0, including four full bootstrap audits.

The [scored pack](combined_scored.json.gz) contains the complete input
registration, seed, vote tables, paired outcomes, launch histograms and
summary statistics. The registration starts with `294dd1db12f6` and the
report with `dbc1ea8a1031`. Local hashes allow replay. An independent
custodian would still need to establish provenance and chronology.

```sh
python -m bench.combined_summary
python -m bench.combined_eval --register --out runs/recheck.json
SEED=$(python -c "from bench.combined_summary import INPUT, unpack; print(unpack(INPUT)['seed'])")
python -m bench.combined_eval --registration runs/recheck.json --seed "$SEED" --jobs 8 --checkpoints runs/recheck-cells --out runs/recheck.json.gz
python -m bench.combined_eval --check runs/recheck.json.gz
```

The first command verifies the complete registered analysis from counts.
Add `--spot-check` to repeat the weakest historical setting and the
highest upper cost in each other layout for each design, in one process.
All 824,000 campaigns across those 20 settings reproduced the original
draw hashes, verdict tables and launch histograms.
The remaining commands repeat the draws. Use fresh output paths and
compare the final report digest with the original. To replay one
offline campaign, use the [registration and grade schema](NIGHT_RESULTS.md#replay-an-offline-campaign)
and pass `--study combined` on both commands. A registration from the
stable-baseline study cannot be substituted.

```sh
python -m bench.next_replay --study combined registration.json
python -m bench.next_replay --study combined registration.json --registered-sha256 "$PIN" --observations grades.jsonl
```

## Release decision

Keep the existing public behavior and version. This replication tested
K10 only. The [earlier broader comparisons](NIGHT_RESULTS.md) and
[100-task study](EDGE_RESULTS.md) showed material losses to the original
Centered rules and raw Tango on some workloads, often at different costs.
They remain separate studies. Require [independent confirmation](CENTERED_QUALIFICATION.md),
native evidence, an operational pilot and shadow review before opt-in.
No current research output authorizes CI, billing or deployment.

## Local verification

The [review ledger](CENTERED_REVIEW.md#review-findings) maps the original
findings to the engineering changes. The [confirmation runner](combined_qualification.py)
completed a rehearsal using three artificial panels, four draws per
setting and two workers. All 484 settings ran, eight serial samples agreed
and the expected outcome was a hold. No live requests were issued.

Use the isolated environment described above for the following PowerShell
test selection. The base environment omits some numerical dependencies.

```powershell
$tests = @(
  'tests/unit/combined', 'tests/unit/centered_review', 'tests/unit/v21',
  'tests/unit/change/test_research_isolation.py', 'tests/unit/v8_validation',
  'tests/unit/paired_change/test_pilot_v3.py'
) + @((Get-ChildItem -Directory tests/unit/night_*,tests/unit/next_*,tests/unit/edge_*,tests/unit/margin_information).FullName)
.venv/validator/Scripts/python.exe -B -m pytest -q -o addopts= --tb=short -p no:cacheprovider @tests
```

The validator reported **236 passed** and the base interpreter reported
**206 passed, 30 skipped**. A separate Windows-compatible selection of
regression, integration and acceptance tests reported **1,457 passed,
59 skipped**. Some tests appear in both selections. The 20/50-task
regression guard reproduced 20,000 archived decisions and stops.
The registered Centered replay reproduced another 2,048 traces.
Ruff formatting and lint passed, basedpyright reported zero errors,
warnings or notes and all 99 frozen files matched their LF-normalized
hashes.

Full test collection on this Windows machine stops in
`tests/unit/init/test_publish.py` at the POSIX-only `os.geteuid`.
Linux 3.11 and 3.14 CI and native verification remain outstanding.
The panel registration, operational controls, funding checks and
independent field review remain outstanding as well.
