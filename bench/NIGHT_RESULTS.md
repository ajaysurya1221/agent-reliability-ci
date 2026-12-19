# Centered research results, 16 December 2026

For the latest head-to-head, see [the separate four-design replication](COMBINED_RESULTS.md).
It used a fixed design choice and a new random stream throughout.

**Keep the stable-baseline rule in research.** It beat agentstats K10 on
each of the four pooled primary and transfer endpoints, including unchanged
transfer. All four intermittent comparisons also favored ARCI. K10 led
on near-margin power. Six historical comparisons missed the K10 guard.
The panels have already been used for development. Public CI, live
collection and deployment stay closed to the research rule.

The [100-task follow-up](EDGE_RESULTS.md) tested a different predictor
at two points. It cleared the one-point guard against K10 in 40 of 40
settings, with a positive lower bound in 38. Its separate sample does
not change the results for the stable-baseline rule below.

## What changed

An occasional flip on a task with a stable baseline can be evidence of
a genuine change even when the flip occurs in fewer than half of the
completed rounds. Treating these tasks like ordinary noisy pairs missed
useful information. The new policies use completed observations of both
arms to forecast which changes will recur and to decide whether another
round is worth its cost. They never see the simulation's panel ID, noise
rate, change type or desired answer.

At two points the [selected rule](next_best.py) uses the [continuation
controller](next_stop_model.py). At three points it uses the [posterior
forecast](next_predict.py). The working models control how to bet and when
to stop. Only the exact wealth calculation can issue a statistical decision.
The [selection receipt](next_selection.json) records all four choices,
development scores and policy hashes. The [comparison protocol](NEXT_PROTOCOL.md)
specifies the ranking and simultaneous intervals.

## Main comparison

Each of the 1,084 settings used common draws across all seven methods.
There were 100,000 replications per core setting and 50,000 per stress
setting, 79.6 million campaigns per method. Correct means the required
PASS or BLOCK. An unresolved path gets no credit. The launch budget
includes one discovery launch and two launches per paired round for
ARCI. K10 uses ten fresh runs per arm. Both have a mean budget of 20
launches per workload. K10 always uses the full 20.

The table reports percentages, with differences and simultaneous one-sided
lower bounds in percentage points. The bounds measure Monte Carlo error
conditional on the registered simulation laws. They say nothing about the
uncertainty of extrapolating to new agents or new panels.

| Workload | ARCI | K10 | Difference | Lower bound | ARCI mean launches |
|---|---:|---:|---:|---:|---:|
| Primary | 93.31 | 90.63 | +2.68 | +2.61 | 14.07 |
| Transfer | 91.20 | 88.62 | +2.58 | +2.52 | 15.06 |
| Mixed and intermittent changes | 92.27 | 89.23 | +3.04 | +2.98 | 15.12 |
| Intermittent changes alone | 91.10 | 88.49 | +2.61 | +2.54 | 15.54 |
| Primary excluding permanent balanced swaps | 93.18 | 91.02 | +2.15 | +2.07 | 13.92 |
| Transfer excluding permanent balanced swaps | 91.24 | 89.28 | +1.96 | +1.90 | 15.03 |

These rows overlap. Each replication has equal weight within a row.
Primary uses two historical tool panels. Transfer uses CLINC and held-out
task slices from those tool panels, sharing their observation rounds.
Four ordinary endpoints receive equal weight. The 100-task transfer
designs have five sources each. The 200-task designs have three each.
Artificial interventions include swaps on known stable tasks. Whole-round
resampling preserves historical co-movement. It does not establish the
conditional independence needed for the directional proof.

### Individual endpoints

| Group | Endpoint | ARCI | K10 | Difference | Lower bound |
|---|---|---:|---:|---:|---:|
| Primary | Unchanged | 95.73 | 94.89 | +0.83 | +0.72 |
| Primary | Balanced permanent swaps | 93.73 | 89.46 | +4.27 | +4.11 |
| Primary | Diffuse loss | 88.63 | 85.66 | +2.97 | +2.79 |
| Primary | Concentrated loss | 95.17 | 92.51 | +2.66 | +2.53 |
| Transfer | Unchanged | 95.73 | 94.93 | +0.80 | +0.72 |
| Transfer | Balanced permanent swaps | 91.08 | 86.65 | +4.43 | +4.30 |
| Transfer | Diffuse loss | 84.54 | 81.40 | +3.14 | +3.00 |
| Transfer | Concentrated loss | 93.47 | 91.52 | +1.95 | +1.84 |
| Challenge | Losses with one gain | 94.81 | 91.35 | +3.46 | +3.32 |
| Challenge | Losses with two gains | 94.41 | 90.09 | +4.32 | +4.18 |
| Challenge | 50% flips | 91.06 | 88.62 | +2.44 | +2.29 |
| Challenge | 75% flips | 90.58 | 87.78 | +2.80 | +2.64 |
| Challenge | 90% flips | 90.95 | 88.58 | +2.37 | +2.21 |
| Challenge | 95% flips | 91.81 | 88.96 | +2.85 | +2.69 |

Diffuse and concentrated losses are twice the margin. Intermittent
changes are balanced loss and gain swaps. Values are rounded separately.
Use the [compact scorecard](next_summary.json) for unrounded estimates.

| Design | Primary ARCI | Primary K10 | Transfer ARCI | Transfer K10 | Primary mean launches |
|---|---:|---:|---:|---:|---:|
| 100 tasks, 2 points | 78.82 | 75.34 | 76.45 | 73.25 | 17.34 |
| 100 tasks, 3 points | 97.05 | 93.40 | 97.23 | 93.98 | 14.07 |
| 200 tasks, 2 points | 97.63 | 94.18 | 97.19 | 94.26 | 13.94 |
| 200 tasks, 3 points | 99.74 | 99.61 | 99.75 | 99.68 | 10.92 |

## Where the candidate loses

The panel guard requires a lower bound strictly above −1 point for each
comparison. ARCI had a positive lower bound versus K10 on 84 of 144
panel settings and cleared the guard on 138. Its observed gap was negative
in 19 settings. Three of the six guard misses had point estimates worse
than −1 point. All six used 100 tasks and a two-point margin.

| Historical setting | ARCI | K10 | Difference | Lower bound |
|---|---:|---:|---:|---:|
| OA, 50% flips | 50.98 | 51.54 | −0.57 | −1.37 |
| AN, 95% flips | 95.44 | 96.19 | −0.75 | −1.25 |
| CLINC, diffuse loss | 54.71 | 55.04 | −0.33 | −1.15 |
| CLINC, concentrated loss | 64.59 | 66.92 | −2.33 | −3.12 |
| OA ranks 201–300, unchanged | 72.41 | 73.51 | −1.10 | −1.81 |
| OA ranks 201–300, diffuse loss | 50.96 | 51.96 | −1.00 | −1.80 |

The last observed gap is −1.002 points before rounding. See the
[fresh comparisons on these six settings](EDGE_RESULTS.md#six-earlier-misses-paired-again-on-the-new-draws)
and the [separate protocol](EDGE_PROTOCOL.md).

### Near the decision boundary

Across the 432 nonboundary stress settings, ARCI returned the correct
decision in **16.67%** of draws versus **20.59%** for K10. ARCI used
15.38 launches on average. It trailed in 347 settings. These pooled
values are descriptive, computed after scoring. All six registered
stage-by-dependence averages also favored K10 in point estimates,
including both independently resampled sets of tasks.

| Injected loss relative to margin | ARCI | K10 |
|---|---:|---:|
| 0.50, diffuse | 42.85 | 54.88 |
| 0.75, diffuse | 9.15 | 18.71 |
| 1.25, diffuse | 9.75 | 13.46 |
| 0.50, after balanced swaps | 30.40 | 27.59 |
| 0.75, after balanced swaps | 4.35 | 4.72 |
| 1.25, after balanced swaps | 3.49 | 4.19 |

The 144 additional stress settings at the exact margin have no correct
direction. Keep them out of power averages and include them in cost and
applicable error checks. The separate independent synthetic grid uses
strongly paired observations. The large difference there, 49.97% versus
10.56% across its 320 power cells, should not be applied to ordinary
real-world comparisons.

The [task-specific information analysis](margin_information.py) asks
whether exact error control alone rules out matching K10 on the 72
independent, unswapped stress settings away from the boundary. It
[rules out none](margin_information.json). The strongest necessary cost
for matching a simultaneous K10 lower estimate was 16.21 mean launches.
That leaves room to investigate better decisions about when to continue.
The bound gives no procedure that attains it. It assumes discovery has
no distinguishing information. The [separate synthetic bound](night_information.json)
rules out 94% power under the budget in 13 of 80 independent endpoint
settings. Neither calculation extends to shared shocks.

### Other benchmarks and launch costs

| Method | Primary | Transfer | Challenge | Worst mean | Upper cost bounds above 20 |
|---|---:|---:|---:|---:|---:|
| Stable-baseline ARCI | 93.31 | 91.20 | 92.27 | 19.25 | 0 |
| First selection on the same draws | 92.79 | 90.78 | 91.23 | 19.73 | 0 |
| Original Centered | 93.59 | 92.16 | 88.27 | 32.03 | 536 |
| Centered allowed 20 rounds | 93.98 | 92.58 | 89.07 | 33.15 | 542 |
| agentstats K10 | 90.63 | 88.62 | 89.23 | 20.00 | 0 |
| Raw Tango | 91.80 | 89.02 | 88.06 | 40.00 | 661 |
| Calibrated Tango10 | 78.47 | 72.68 | 68.64 | 20.00 | 0 |

The original Centered variants have higher primary and transfer means
for correct decisions. The candidate missed 33 and 39 of their respective
144 individual guards. Raw Tango leads on unchanged and diffuse endpoints.
Excluding permanent balanced swaps, Tango leads on primary by 1.06 points
and transfer by 1.25. The follow-up also lost ground to the first selected
rule on 90% and 95% intermittent swaps.

ARCI's largest upper mean-cost bound was **19.433**, on concentrated OA
loss at 100 tasks and two points. The largest observed cost was 41.
Individual campaigns exceeded 20 on 15.70% of primary and 19.85% of
transfer draws. Both groups had a 95th percentile of 29 launches.

## Error control and evidence quality

At 100 tasks both directional bounds are 1/40. At 200 tasks the false
PASS bound is 1/72 and the false BLOCK bound is 1/50. These are conditional
anytime guarantees under the [stated per-round assumptions](NIGHT_PROTOCOL.md#conditional-guarantee).
Shared shocks, arbitrary task dependence or a null defined only as a
time average are outside the proof. Inconclusive results cannot be
recycled into an unregistered new campaign without additional accounting.

The follow-up's joint Monte Carlo family covers 6,906 power contrasts,
15,176 cost limits and 8,904 directional limits. The respective budgets
are 0.015, 0.015 and 0.02. All applicable directional upper limits for
ARCI cleared their thresholds on the 556 independent settings. This is
an implementation check. The [rational oracle](next_oracle.json)
independently reconstructed the product and terminal behavior on 1,536
paths, covering 8,867 updates, 5,207 with missing grades. The separate
20/50-task guard matched 20,000 archived decisions and stops. Another
2,048 registered Centered decisions and costs matched the earlier receipt.

## Earlier comparison and correction

The [first comparison](night_summary.json) also used 79.6 million scored
draws. It obtained 92.80% versus 90.61% on primary, with a 19.893 worst
upper mean cost. Its unchanged primary lower difference was −0.008 points.
Unchanged transfer scored 94.90% versus 94.93%. At 50% flips the first
policy lost by 2.68 points. The follow-up evaluated that same policy
again alongside its new choice. On those paired draws the follow-up
improved 50% flips by 5.14 points with lower bound +4.98.

Both searches used 4,912,000 development draws apiece. The follow-up
was motivated by the first development screen. Its rule and registration
were fixed before opening the first complete scored report. The
[comparator correction](NIGHT_PROTOCOL.md#comparator-correction) required
an earlier aborted scoring attempt and a complete replay of the first
development screen. No aborted checkpoints enter either study. Source
pins and seeds allow reproduction. They do not independently establish
chronology.

## Reproduce from the checkout

Use the [isolated environment](centered_environment.json), a full clone
including the historical objects required by [the data loader](tuned_history.py),
and the repository root and `src` on PYTHONPATH. Set each of
OPENBLAS_NUM_THREADS, MKL_NUM_THREADS and OMP_NUM_THREADS to 1.
The programs do not call a provider. For the original Windows setup,
use `.venv/validator/Scripts/python.exe` and include the host
`.venv/Lib/site-packages` after the source directories.

```sh
python -m bench.night_k10_audit
python -m bench.night_replay
python -m bench.next_summary
python -m bench.night_oracle --out runs/recheck-first.json
python -m bench.night_oracle --method next_predict --method next_stop --method next_best --out runs/recheck-followup.json
```

The two summary commands check registrations, repeat selection and
recalculate the statistics from compressed verdict tables. For a full
simulation replay add `--out runs/replay-first --jobs 8` to
`bench.night_replay` and `--replay runs/replay-followup --jobs 8` to
`bench.next_summary`. Use fresh directories. Compare the two oracle
outputs as parsed JSON with [the first receipt](night_oracle.json) and
[the follow-up receipt](next_oracle.json).

The [independent confirmation and pilot requirements](CENTERED_QUALIFICATION.md)
remain unmet. The synthetic pilot and the four-draw rehearsal of every
confirmation cell are implementation checks only.

### Replay an offline campaign

The [research replay command](next_replay.py) uses the selected
stable-baseline rule with policy digests and source hashes
checked against the scored study. It needs only the repository interpreter.
Use the [registration and observation schema](centered_round.py), with
`dependence` set to `independent`, both `fixed_before_runs` and
`conditional_null_contract` true,
100 or 200 ordered unique task IDs, `points` 2 or 3 and `horizon` 20.
The contract must actually hold. Merely entering true cannot establish it.
Register before obtaining any grades. Keep the returned
`registration_sha256` independently. Supply one JSON object per paired
round, with consecutive `round` starting at 1, identical ordered `tasks`,
and a `pairs` array of [baseline, candidate] binary grades or nulls.
Do not append observations after stopping.

```sh
python -m bench.next_replay registration.json
python -m bench.next_replay registration.json --registered-sha256 "$PIN" --observations grades.jsonl
```

Planning exits 0. Replay returns 2 even for a research PASS or BLOCK.
Operational errors or malformed input return 3. A statistical BLOCK may
coexist with missing observations. Retain both statuses and the original
registration. No live adapter, production verdict or automatic restart
is available through this command.
