# Exploratory results for 100 tasks at a two-point margin

**The selected ARCI rule cleared the one-point guard against agentstats K10
in all 40 historical settings.** Its simultaneous lower bound was positive
in 38. Both methods were perfect on unchanged AN. K10 led by 0.41 percentage
points on unchanged OA tasks 201–300. ARCI also trailed K10 near the decision
margin when there were no balanced swaps.

This follow-up reuses panels from the [earlier study](NIGHT_RESULTS.md).
Do not pool estimates across studies or revise earlier gates. No results
authorize other designs, live use or release.

## Selection and scoring

All three entries met the [development criteria](EDGE_PROTOCOL.md) for
cost and pooled power. The score weighted the worst K10 gap at 40%, the mean
of the six worst at 30% and the overall mean at 30%. [Posterior forecasting](edge_predict.py)
narrowly won with 1.709 points against 1.702 for [early retirement](edge_stop.md)
and −0.317 for the [incumbent](next_best.py). Early retirement had a better
worst gap, zero versus −0.355 points.

The winner estimates recurrence from completed rounds. [Training](edge_predict_train.py)
[fits continuation](edge_predict_fit.py), [refines integer cutoffs](edge_predict_refine.py)
and [calibrates stopping](edge_predict_calibration.py). After [fitting](edge_predict_development.json)
and [locking](edge_predict_lock.json), the development comparison used 20,000
draws per historical setting and 10,000 per other setting. [Registration](edge_eval.py)
`abd29786b39c…` pins the choice, sources and panels for a separate scoring
seed. Hashes allow replay but cannot establish timing.

Seven methods shared 300,000 draws per historical setting and 50,000 per
other setting, totaling **24.95 million campaigns per method** across 299
settings. Only the correct PASS or BLOCK earns credit. Tables show percentages.
Gaps and simultaneous one-sided lower bounds use percentage points.

| Historical group | ARCI | K10 | Gap | Lower bound | ARCI mean launches |
|---|---:|---:|---:|---:|---:|
| Primary | 80.11 | 75.33 | +4.78 | +4.66 | 16.76 |
| Transfer | 79.70 | 73.26 | +6.44 | +6.35 | 17.69 |
| Mixed and intermittent changes | 78.16 | 71.87 | +6.29 | +6.19 | 17.35 |
| Unchanged transfer subset | 87.57 | 85.93 | +1.65 | +1.53 | 16.57 |
| Intermittent subset | 76.89 | 70.81 | +6.08 | +5.96 | 17.75 |

### Six earlier misses, paired again on the new draws

All columns use fresh paired draws. Both differences compare ARCI with K10.
The guard requires a lower bound strictly above −1 point.

| Setting | ARCI | Incumbent | K10 | Gap | Lower bound |
|---|---:|---:|---:|---:|---:|
| OA, 50% flips | 52.43 | 51.07 | 51.59 | +0.84 | +0.42 |
| AN, 95% flips | 99.99 | 95.36 | 96.24 | +3.74 | +3.54 |
| CLINC, diffuse loss | 58.27 | 54.93 | 55.54 | +2.73 | +2.29 |
| CLINC, concentrated loss | 71.46 | 64.72 | 66.84 | +4.62 | +4.19 |
| OA 201–300, unchanged | 73.16 | 72.46 | 73.57 | −0.41 | −0.78 |
| OA 201–300, diffuse loss | 52.83 | 50.74 | 51.93 | +0.89 | +0.46 |

### Other losses and cost

| Comparator | Settings ahead of ARCI | ARCI guard misses | Peak mean launches | Upper cost bounds over 20 |
|---|---:|---:|---:|---:|
| K10 | 1 | 0 | 20.00 | 0 |
| Incumbent | 4 | 1 | 19.21 | 0 |
| Each Centered variant | 14 | 12 | 26.90 | 87 |
| Tango | 12 | 9 | 22.55 | 41 |
| Tango10 | 0 | 0 | 20.00 | 0 |

The first two counts cover the historical settings. The incumbent led on
AN 201–300 diffuse loss by 1.02 points (ARCI lower bound −1.27), unchanged
OA 401–500 by 0.61, unchanged AN 401–500 by 0.13 and AN 50% flips by 0.01.
Only the first missed the guard.

Registered Centered and Centered with 20 rounds had identical recorded counts.
ARCI [missed both guards](edge_results.json) on all seven diffuse losses,
unchanged OA and CLINC, both unchanged OA transfer slices, and OA mixed2.
The largest deficit was 7.58 points on AN 401–500 diffuse loss. Both variants
also led on unchanged AN transfer slices within the guard.

Across all 299 settings ARCI's worst mean was **19.471 launches**, with
upper bound **19.720** on synthetic `noise10/loss2`. K10 always uses 20.
ARCI counts discovery plus two launches per pair and can reach 41. Individual
costs exceeded 20 on 26.56% of primary and 32.40% of transfer paths.

## Stress, uncertainty and validity

Across 126 off-boundary stress settings ARCI scored 11.75% versus K10's
11.46%. These descriptive averages combine seven panels and taskwise,
mixed and shared-round resampling.

| Loss relative to margin | ARCI, no swaps | K10, no swaps | ARCI, swaps | K10, swaps |
|---|---:|---:|---:|---:|
| 0.50 | 28.31 | 33.89 | 20.55 | 11.01 |
| 0.75 | 6.86 | 11.29 | 3.86 | 2.55 |
| 1.25 | 7.29 | 7.76 | 3.62 | 2.29 |
| Mean | 14.15 | 17.64 | 9.34 | 5.28 |

The 42 stress and 11 independent cases exactly at the margin enter cost and
directional checks only. In the 80 remaining independent synthetic cases,
strong pairing gave ARCI 35.30% versus K10's 0.99%.

The joint Monte Carlo family allocates 0.015 to 2,376 power contrasts,
0.015 to 4,186 cost bounds and 0.020 to 2,464 directional limits. These
cover simulation uncertainty conditional on the specified laws. On the 147
independent or taskwise settings, ARCI's largest false PASS and false BLOCK
upper limits were 1.80% and 1.63%. Across all layouts the maxima were 2.31%
and 2.14%.

The [anytime guarantee](NIGHT_PROTOCOL.md#conditional-guarantee) remains
1/40 per direction. Predeclare the tasks, rule and horizon. Given the complete
past, tasks must be conditionally independent and the tested null must hold
every reached round. Dependence within a pair is allowed. Shared shocks can
violate the assumptions. Forecasts use exact zero-sum shifts with a 1/16
factor floor and pessimistic missing labels. Only wealth reaching 40 can
authorize a directional call.

## Offline verification

The [review tool](edge_review.py) checks both compressed receipts
([development](edge_dev.json.gz), [scored](edge_scored.json.gz)), repeats
selection and verifies the [results](edge_results.json). The [rational
oracle](edge_oracle.json) checked 3,403 updates for the winner, including
1,630 with missing grades. The [batch scorer](edge_predict_paths.py) also
made 12,520 scalar checks during scoring.

Use the [isolated validator setup](NIGHT_RESULTS.md#reproduce-from-the-checkout)
with the historical Git objects and fresh output paths. The last command
reruns both simulation streams offline.

```sh
python -m bench.edge_review
python -m bench.edge_review --oracle runs/edge-oracle-replay.json
python -m bench.edge_review --replay runs/edge-full-replay --jobs 4
```
