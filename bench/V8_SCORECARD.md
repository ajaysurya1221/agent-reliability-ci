# Centered v2 benchmark scorecard

The tables use the sealed study labels **v8** for Centered v2 and **v7**
for the original Centered rule. These refer to change-evidence schema
versions. ARCI packages use a separate release sequence.

Across 3.2 million paired primary simulations, **v8 returned the correct
decision 94.18% of the time at 13.82 mean launches**. The fixed agentstats
gate with ten fresh runs per arm (K10) scored 90.63% at 20 launches.
The improvement was 3.55 percentage points at 30.9% lower mean launch
cost. Against v7, accuracy rose by 0.579 points with a simultaneous lower
bound of +0.387 points. Mean cost fell from 14.25 to 13.82 launches.
Both stretch targets, 96% correct and 13 mean launches, remain open.

**The preview scorecard passed.** This covers all four comparisons
against K10 and all 96 budget checks. The [release decision](v8_release_results.json)
keeps v8 research-only. **The overall leadership test failed.**
Raw Tango was more accurate than v8 on unchanged versions and
diffuse regressions. All nine primary settings where Tango's mean exceeded
20 involved balanced changes or concentrated losses. Its two endpoint
wins therefore cannot be attributed to those cost overruns.

## Which workloads improved

All four endpoints have 800,000 draws. Differences and one-sided lower
bounds in the second table are percentage points. The comparison against
v7 uses one pooled bound and four descriptive differences.

| Primary endpoint | v8 | v7 | K10 | K7 | Tango | Tango10 |
|---|---:|---:|---:|---:|---:|---:|
| Unchanged, PASS | 96.007% | 96.185% | 94.923% | 90.290% | 96.673% | 91.989% |
| Balanced changes, PASS | 94.461% | 93.254% | 89.481% | 80.094% | 84.459% | 55.497% |
| Diffuse loss, BLOCK | 91.427% | 90.793% | 85.625% | 74.704% | 92.375% | 82.369% |
| Concentrated loss, BLOCK | 94.819% | 94.166% | 92.486% | 86.084% | 93.711% | 84.079% |
| Pooled | 94.178% | 93.599% | 90.628% | 82.793% | 91.805% | 78.483% |

| Endpoint | Gain vs K10 | Lower | Gain vs Tango | Lower | Gain vs v7 |
|---|---:|---:|---:|---:|---:|
| Unchanged | +1.084 | +0.701 | −0.666 | −1.050 | −0.178 |
| Balanced changes | +4.980 | +4.597 | +10.002 | +9.618 | +1.207 |
| Diffuse loss | +5.802 | +5.419 | −0.948 | −1.332 | +0.634 |
| Concentrated loss | +2.332 | +1.949 | +1.108 | +0.724 | +0.653 |

By point estimate v8 beat K10 in 22 of 32 primary settings, tied in nine
and lost by 0.036 points on the unchanged AN panel at 100 tasks and a
two-point margin. These individual comparisons are descriptive.

**The OA panel at 100 tasks and two points accounts for 161,711 of
186,295 primary misses (86.8%).** Across the entire primary panel, 186,292
misses were inconclusive and three were erroneous PASS decisions. All
three occurred on this panel's diffuse regressions. These four alternatives
are far from the decision boundary, where error rates can be much higher.
Compared with v7, accuracy in that design fell 4.332 points on unchanged
versions and 3.410 points on diffuse regressions, despite gains on both
concentrated workloads. The pooled
one-point regression check against v7 can mask larger losses in one
setting. For diffuse loss in that design v8 reached 51.356%, K10 48.519%,
v7 54.766% and raw Tango 57.706%. This is the clearest target for further
development. Any retuned rule needs new confirmation streams.

## Launch cost and transfer

The largest cost upper bound was **19.760 launches**. The corresponding
mean was 19.516 for diffuse loss on the OA panel, ranks 201–400, with
200 tasks and a two-point margin. The largest single charge was 41.
The mean budget allows longer campaigns. Of 3.2 million primary v8
campaigns, 510,252 used more than 20 launches and 6,817 used all 41.
The table uses pooled percentiles. The final column counts settings
where the observed mean was above 20.

| Primary method | Mean | p95 | Over 20 | Largest mean | Cells over 20 |
|---|---:|---:|---:|---:|---:|
| v8 | 13.822 | 29 | 15.95% | 19.336 | 0 |
| v7 | 14.250 | 29 | 17.93% | 19.674 | 0 |
| K10 | 20.000 | 20 | 0.00% | 20.000 | 0 |
| K7 | 14.000 | 14 | 0.00% | 14.000 | 0 |
| Tango | 15.363 | 32 | 24.20% | 29.710 | 9 |
| Tango10 | 12.950 | 20 | 0.00% | 19.813 | 0 |

On the 6.4 million transfer draws, v8 used 0.960 fewer launches per
campaign than v7 and lost 0.913 points of accuracy. Eight v7 means
exceeded 20, reaching 21.917 launches. Against K10, v8 gained 2.603
points overall, winning 47 cells, tying four and losing 13 by point
estimate. Only the v8 cost bounds entered the registered decision.

| Transfer group | Cells | v8 | v7 | K10 | Tango | v8 mean | Largest upper bound |
|---|---:|---:|---:|---:|---:|---:|---:|
| CLINC150 | 16 | 88.808% | 90.406% | 87.110% | 88.165% | 14.693 | 18.321 |
| Ranks 201–400 | 32 | 93.815% | 93.425% | 90.682% | 91.019% | 14.444 | 19.760 |
| Ranks 401–500 | 16 | 88.559% | 91.393% | 86.112% | 85.902% | 16.375 | 19.344 |
| All | 64 | 91.249% | 92.163% | 88.647% | 89.026% | 14.989 | 19.760 |

## What is being estimated

This study estimates decision rates under a specified resampling experiment.
Each of the [32 primary cells](v8_confirm.json) pairs one tool panel, task
count, margin and change shape. There are two providers' archived panels,
100 or 200 tasks, margins of two or three points and four shapes. Use PASS
for unchanged versions or equal gains and losses. Use BLOCK for diffuse
or concentrated regression of twice the margin. Inconclusive outcomes
always count as misses. The primary statistic pools the same number of draws
from each cell. An endpoint pools eight cells.

Each draw samples entire historical rounds with replacement and independently
swaps the two arms per round. It retains task identity. For each deterministic
swap, the candidate loses on a fixed fraction 2m of previously stable passes
and gains on a different fixed fraction 2m of previously stable failures.
Concentrated loss uses only the first set of flips. Diffuse loss thins each
candidate success with probability 2m divided by the source pass rate.

The [64 additional cells](v8_transfer.json) use CLINC150, ranks 201–400
and ranks 401–500. The last range supports 100 tasks only. Historical
panels were available in earlier studies and for v8 cost selection.
Although confirmation streams use new seeds, these panels cannot establish
generalization to new clients. Dependence inside a resampled round also
means these simulations cannot prove the anytime error bound.

## Prespecified tests

The [comparator registration](v8_protocol.json) pins input hashes, code,
versions, rules and 104 fresh PCG64 seeds. Its canonical SHA-256 is
`f04d9433575b766cf52a2e1ab437f4473699db7056eef06e1916bb89c6e57a83`.
Separate comparator workers generated per-draw reference decisions from
this registration without access to any v8 policy. Their checkpoint files
were kept out of policy development. The [policy lock](v8_lock.json)
identifies the single permitted v8 policy per task count and margin. Its
canonical SHA-256 is
`1ed02e6c72d45d5bca74dfc933b9ee565e273a124daa95f0a164a143f06b3821`.
Scoring regenerates the same draws and requires identical SHA-256 hashes.

Each cell uses 100,000 simulations. For the two sets of four endpoint
comparisons against K10 and raw Tango and the overall comparison against
v7, the paired difference in correctness lies in [−1,1]. Simultaneous
one-sided bounds use Hoeffding's inequality. Subtract
`sqrt(2 ln(9/0.025)/n)` from each gain, with n equal to 800,000 per endpoint
and 3,200,000 overall. The penalties are 0.384 and 0.192 percentage points.
ARCI charges discovery plus two launches per complete round, from 3 to
41. For each of 96 cost checks, add `38 sqrt(ln(96/0.025)/200000)` to
the mean, approximately 0.2441 launches. Together these two families
control simulation uncertainty at 95% conditional on the specified panels.

The preview scorecard requires positive lower bounds against K10 on all four
endpoints and against v7 overall, with at most one point lost on any endpoint
against v7 by point estimate. All 96 mean cost upper bounds must be at most
20 and no run may exceed 41. Leadership adds four positive lower bounds
against unchanged raw Tango. Operational readiness and mathematical validity
remain separate requirements.

## Comparators and calibration

- K10 and K7 each use one fixed look at ten or seven runs per arm, paying
  20 or 14 launches. The isolated agentstats 0.14.0 curated gate is the
  comparator oracle. The accelerated evaluator is checked on five paths
  per cell and K, including one complete package call per cell and K.
- v7 uses the previously registered 20, 16, 20 and 19-round horizons.
  In the same order (100 tasks at two and three points, then 200 tasks at
  two and three points), v8 uses 19, 20, 20 and 19 rounds. These are caps.
  Every batch includes one or more exact v7 checks and two exact v8
  checks. Near numerical ties, both fast paths defer to integer replay.
- Tango retains the four v7 sequential score schedules, even when a
  setting averages over 20 launches. Both score variants pay two per round.
  A separate scalar implementation checks the first path in each batch.
- Tango10 is a secondary comparator. Enforce at most ten rounds and
  retain the original eligible looks through ten. Remove futility.
  [Calibration](v8_calibration.json) uses 100,000 independent boundary
  draws per noise level and design in a separate seed namespace. For
  each direction and noise level, sort each campaign's maximum signed
  score divided by that look's original critical value. Take the 2,201st
  largest value and choose the next larger floating-point value above the
  maximum of these four quantiles as the common threshold multiplier for
  that design. This targets at most 2.2% in each calibration tail and
  leaves room for calibration noise. Check on separate boundary streams.
  This is empirical calibration and carries no exact anytime guarantee.

All 104 draw streams matched by hash. The comparisons passed 10,400 v8
and 5,210 v7 native integer checks, 520 reference checks for each fixed
agentstats gate, and 5,200 scalar checks for each Tango schedule.

## Boundary and stress diagnostics

[Boundary diagnostics](v8_boundary.json) use eight independent-task cells
at exactly m loss with baseline pass probability 0.8 and no-change noise
d equal to 0.01 or 0.06. Loss and gain probabilities are m + d/2 and d/2.
The two arms are strongly coupled. Each method's 16 lower bounds form one
simultaneous 95% one-sided Clopper–Pearson family and its upper bounds form
another. The families do not jointly cover all methods. The boundary
experiment is outside the power and cost gates.

| Method | Largest PASS | Upper | Largest BLOCK | Upper |
|---|---:|---:|---:|---:|
| v8 | 1.717% | 1.832% | 1.565% | 1.675% |
| v7 | 1.605% | 1.717% | 1.638% | 1.751% |
| K10 | 0.011% | 0.024% | 0.010% | 0.022% |
| K7 | 0.014% | 0.028% | 0.018% | 0.033% |
| Tango | 2.338% | 2.472% | 2.722% | 2.866% |
| Tango10 | 1.569% | 1.680% | 2.201% | 2.331% |

Raw Tango blocked 2,722 times in 100,000 trials at 100 tasks, two points
and 1% noise. Its simultaneous lower bound of 2.583% exceeds 2.5%.
Both v8 maxima occurred at 100 tasks, three points and 6% noise.
The fixed-look gates see very few decisive outcomes on this strongly
coupled law. This diagnostic says little about independent-arm designs.

[Stress results](v8_stress.json) are descriptive. Each of eight designs
uses 2,000 draws per complete-label stress condition and 100 per missing
condition. Complete-label results include the prior sparse/1 policy as an
additional historical comparator. The first eleven conditions estimate the
operating curve in quarter-margin steps. Each line pools 16,000 draws.

| Diffuse loss divided by margin | v8 PASS | v8 BLOCK | Mean launches |
|---:|---:|---:|---:|
| 0.00 | 96.12% | 0.00% | 12.10 |
| 0.25 | 88.37% | 0.00% | 16.42 |
| 0.50 | 59.56% | 0.00% | 22.35 |
| 0.75 | 13.23% | 0.08% | 24.43 |
| 1.00 | 1.26% | 1.34% | 25.29 |
| 1.25 | 0.125% | 16.26% | 27.68 |
| 1.50 | 0.01% | 56.26% | 24.54 |
| 1.75 | 0.00% | 80.96% | 19.30 |
| 2.00 | 0.00% | 91.49% | 15.00 |
| 2.25 | 0.00% | 95.78% | 12.22 |
| 2.50 | 0.00% | 97.74% | 10.32 |

**Near the margin, mean launches can exceed 20.** At 1.25 times the margin,
v8 averaged 27.68 launches and blocked 16.26%, compared with v7's 19.97
launches and 13.76% BLOCK. Three additional boundary laws share the two
arms' uniform random draw with probability zero, one half or one. At full
coupling v8 averaged 31.34 launches. The 96 registered checks give no
budget guarantee in these other settings.

Partial swaps independently enact each stable flip with 75% probability
per round. Here v8 passed 81.76% and K10 passed 87.29%. When regression
was concentrated on a flaky half of the tasks with baseline pass rate 0.8
and the other half always passed, v8 blocked 45.53% and K10 blocked 56.10%.
The full receipt includes mixed changes, small gains, outages and
deterministic boundary changes.

**The independent-task guarantee does not cover shared incidents.**
In one in five rounds the simulation suppressed 40% of successes on one
arm, independently per affected task. With the arm chosen at random,
both versions had the same mean success rate, yet v8 blocked 3,862 of
16,000 campaigns (24.14%). With the candidate always affected, the net
loss exceeded six points and v8 passed 5,478 of 16,000 (34.24%). These
are direct task-level kernel results. They exclude the separate paired
runner's deployment controls.

At a diffuse boundary, the missing-label tests hide each arm independently
at 1% or 6%, or hide 90% of candidate-only failures. Both ARCI kernels
consume partial pairs directly. No missing outcome is discarded or
replaced by the simulator.

| Missing labels | v8 PASS | v8 BLOCK | Inconclusive | ERROR |
|---|---:|---:|---:|---:|
| Independent 1% | 0 | 0 | 800 | 0 |
| Independent 6% | 0 | 0 | 47 | 753 |
| Selective | 7 | 0 | 788 | 5 |

## Reproduce locally

Run from the repository root using its existing isolated validator environment.
The scripts verify the pinned comparator sources, versions and calibration,
the policy lock and the generated runtime module. Use new output paths to
preserve the original files. Keep the batch size fixed because it affects
the order in which the random stream is consumed.

```powershell
$env:PYTHONPATH = 'src;.;.venv/Lib/site-packages'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$py = '.venv/validator/Scripts/python.exe'
$sha = '1ed02e6c72d45d5bca74dfc933b9ee565e273a124daa95f0a164a143f06b3821'
& $py -B -m bench.v8_comparators --folder runs/v8-blind-new --jobs 6
& $py -B -m bench.v8_compare --folder runs/v8-blind-new --out runs/v8-scored-new --lock bench/v8_lock.json --lock-sha256 $sha --jobs 6 --prefix runs/v8-new
& $py -B -m bench.v8_stress --lock bench/v8_lock.json --lock-sha256 $sha --jobs 2 --out runs/v8-new_stress.json
& $py -B -m pytest -q -o addopts= --tb=short -p no:cacheprovider tests/unit/v8_bench
```

The four comparable JSON documents appear under `runs/v8-new_*`. Compare
parsed JSON to ignore line endings. Temporary NPZ files contain only decisions
and launch counts, with draw hashes in adjacent receipts. The published
results use aggregate counts, histograms and matched win/loss totals.
