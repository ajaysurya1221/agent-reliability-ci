# Gate-0: what the gates do when the proof's conditions hold exactly

Written before any registered outcome was read. Every number on this page comes from
hand-made pass rates and a seeded random generator. No registered data is involved.

- **Pass rates.** Out of every 20 tasks, 7 never pass, 5 always pass, and 8 pass with
  probability 0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8 or 0.9. The mean pass rate is 45% on 500
  tasks and 42% on 50 tasks.
- **Runs.** Every run is drawn fresh and independently, so the conditions in
  [PROOF.md](PROOF.md) hold exactly.
- **Planted loss.** Each pass on the new side is turned into a fail with probability
  (loss) / (mean pass rate), so the true loss is exactly 0, 2, 5 or 10 points.
- **Budget.** Five runs per side, with a look after every round.

Scripts: [boundary.py](boundary.py), [null_c1.py](null_c1.py), [synthetic.py](synthetic.py),
[study_noise.py](study_noise.py), [boundary_page.py](boundary_page.py). Outputs:
[boundary/](boundary/).

## 1. Each gate at the exact boundaries

20000 fresh comparisons per cell ([boundary/boundary.json](boundary/boundary.json)). B = BLOCK, P = PASS (or ships), U = undecided.

### 500 tasks

Mean score drop in the four cells, in points: 0.01, 2.00, 5.00, 10.00.

| Gate | No loss: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| Score dropped at all | 49.26% / 50.74% / 0.00% | 99.42% / 0.57% / 0.00% | 100.00% / 0.00% / 0.00% | 100.00% / 0.00% / 0.00% |
| Score dropped 2 points or more | 0.34% / 99.66% / 0.00% | 51.08% / 48.92% / 0.00% | 99.99% / 0.01% / 0.00% | 100.00% / 0.00% / 0.00% |
| Score dropped 5 points or more | 0.00% / 100.00% / 0.00% | 0.00% / 100.00% / 0.00% | 50.51% / 49.49% / 0.00% | 100.00% / 0.00% / 0.00% |
| Wilson 95% intervals do not overlap | 0.00% / 100.00% / 0.00% | 0.70% / 99.30% / 0.00% | 91.44% / 8.56% / 0.00% | 100.00% / 0.00% / 0.00% |
| Fisher exact test, one look | 0.01% / 100.00% / 0.00% | 15.81% / 84.19% / 0.00% | 99.64% / 0.36% / 0.00% | 100.00% / 0.00% / 0.00% |
| Exact paired sign test, one look | 2.24% / 97.76% / 0.00% | 70.41% / 29.59% / 0.00% | 100.00% / 0.00% / 0.00% | 100.00% / 0.00% / 0.00% |
| Paired sign test after every round | 6.12% / 93.88% / 0.00% | 76.39% / 23.61% / 0.00% | 100.00% / 0.00% / 0.00% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test, one look | 0.00% / 100.00% / 0.00% | 2.14% / 96.69% / 1.17% | 94.66% / 2.29% / 3.05% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test after every round, uncorrected | 0.10% / 99.91% / 0.00% | 5.93% / 93.80% / 0.27% | 92.39% / 6.67% / 0.95% | 100.00% / 0.01% / 0.00% |
| Two-margin paired test after every round, corrected for the looks | 0.01% / 100.00% / 0.00% | 1.54% / 90.81% / 7.65% | 86.29% / 1.64% / 12.07% | 100.00% / 0.00% / 0.00% |
| Two-margin t test on run scores, one look | 0.00% / 100.00% / 0.00% | 2.44% / 90.41% / 7.15% | 88.58% / 1.30% / 10.12% | 100.00% / 0.00% / 0.00% |
| ARCI as shipped (margin 10) | 0.00% / 100.00% / 0.00% | 0.00% / 100.00% / 0.00% | 0.00% / 98.88% / 1.12% | 0.37% / 0.21% / 99.42% |
| ARCI two-margin (2 and 10) | 0.00% / 100.00% / 0.00% | 0.31% / 99.69% / 0.00% | 26.47% / 73.53% / 0.00% | 99.81% / 0.19% / 0.00% |
| ARCI two-margin (2 and 5), the headline rule | 0.00% / 99.95% / 0.05% | 0.45% / 69.09% / 30.46% | 65.88% / 0.34% / 33.78% | 100.00% / 0.00% / 0.00% |
| ARCI two-margin (2 and 5), wide stakes | 0.00% / 100.00% / 0.01% | 0.36% / 77.72% / 21.92% | 72.19% / 0.32% / 27.49% | 100.00% / 0.00% / 0.00% |

| Interval | True loss | Says more than the truth | Says less than the truth | Median width (points) |
|---|---|---|---|---|
| shipped stakes | 0 | 0.44% | 0.47% | 5.5 |
| shipped stakes | 2 | 0.45% | 0.34% | 5.5 |
| shipped stakes | 5 | 0.50% | 0.34% | 6.0 |
| shipped stakes | 10 | 0.37% | 0.21% | 7.0 |
| wide stakes | 0 | 0.29% | 0.38% | 5.0 |
| wide stakes | 2 | 0.36% | 0.30% | 5.5 |
| wide stakes | 5 | 0.41% | 0.32% | 5.5 |
| wide stakes | 10 | 0.30% | 0.22% | 6.0 |

### 50 tasks

Mean score drop in the four cells, in points: -0.02, 2.01, 5.00, 9.99.

| Gate | No loss: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| Score dropped at all | 46.47% / 53.53% / 0.00% | 79.00% / 21.00% / 0.00% | 97.97% / 2.02% / 0.00% | 100.00% / 0.01% / 0.00% |
| Score dropped 2 points or more | 19.45% / 80.55% / 0.00% | 53.78% / 46.22% / 0.00% | 90.94% / 9.06% / 0.00% | 99.95% / 0.04% / 0.00% |
| Score dropped 5 points or more | 0.78% / 99.22% / 0.00% | 8.72% / 91.28% / 0.00% | 49.98% / 50.02% / 0.00% | 97.37% / 2.63% / 0.00% |
| Wilson 95% intervals do not overlap | 0.00% / 100.00% / 0.00% | 0.00% / 100.00% / 0.00% | 0.14% / 99.86% / 0.00% | 23.14% / 76.86% / 0.00% |
| Fisher exact test, one look | 0.00% / 100.00% / 0.00% | 0.12% / 99.88% / 0.00% | 4.67% / 95.33% / 0.00% | 65.74% / 34.26% / 0.00% |
| Exact paired sign test, one look | 1.33% / 98.67% / 0.00% | 9.78% / 90.22% / 0.00% | 47.64% / 52.36% / 0.00% | 96.02% / 3.98% / 0.00% |
| Paired sign test after every round | 3.65% / 96.36% / 0.00% | 15.62% / 84.39% / 0.00% | 54.65% / 45.35% / 0.00% | 96.86% / 3.13% / 0.00% |
| Two-margin paired test, one look | 0.09% / 65.08% / 34.84% | 1.87% / 27.44% / 70.69% | 19.74% / 2.34% / 77.92% | 80.61% / 0.00% / 19.39% |
| Two-margin paired test after every round, uncorrected | 1.16% / 73.84% / 25.00% | 6.09% / 38.94% / 54.98% | 30.25% / 7.82% / 61.94% | 86.00% / 0.35% / 13.65% |
| Two-margin paired test after every round, corrected for the looks | 0.03% / 50.91% / 49.06% | 0.74% / 18.11% / 81.14% | 9.08% / 2.02% / 88.89% | 60.10% / 0.06% / 39.84% |
| Two-margin t test on run scores, one look | 0.21% / 54.46% / 45.33% | 2.33% / 21.73% / 75.93% | 19.46% / 2.69% / 77.85% | 77.85% / 0.01% / 22.14% |
| ARCI as shipped (margin 10) | 0.00% / 95.38% / 4.62% | 0.00% / 71.99% / 28.01% | 0.00% / 22.10% / 77.90% | 0.39% / 0.46% / 99.15% |
| ARCI two-margin (2 and 10) | 0.02% / 95.37% / 4.61% | 0.39% / 71.99% / 27.62% | 6.88% / 22.10% / 71.03% | 61.80% / 0.46% / 37.73% |
| ARCI two-margin (2 and 5), the headline rule | 0.02% / 32.41% / 67.58% | 0.39% / 7.84% / 91.78% | 6.88% / 0.43% / 92.69% | 61.82% / 0.00% / 38.18% |
| ARCI two-margin (2 and 5), wide stakes | 0.00% / 24.04% / 75.97% | 0.18% / 4.62% / 95.19% | 4.07% / 0.20% / 95.73% | 51.75% / 0.00% / 48.25% |

| Interval | True loss | Says more than the truth | Says less than the truth | Median width (points) |
|---|---|---|---|---|
| shipped stakes | 0 | 0.31% | 0.40% | 12.5 |
| shipped stakes | 2 | 0.39% | 0.38% | 13.5 |
| shipped stakes | 5 | 0.35% | 0.43% | 14.5 |
| shipped stakes | 10 | 0.39% | 0.46% | 15.5 |
| wide stakes | 0 | 0.14% | 0.15% | 14.0 |
| wide stakes | 2 | 0.18% | 0.14% | 14.5 |
| wide stakes | 5 | 0.12% | 0.20% | 15.5 |
| wide stakes | 10 | 0.12% | 0.18% | 17.0 |

What this shows, before the real count:

- The interval is wrong well under 2.5% of the time on each side, as the proof requires.
- On 500 tasks the headline rule blocks about two thirds of exact 5-point losses within
  five rounds. Criterion C3 asks for 70%. Section 5 shows how rarely that is reached.
- The classical tests with the same two margins decide more often. The paired test at one
  look, the paired test corrected for five looks, and the t test on run scores all block
  more 5-point losses than the headline rule, and stay near or under 2.5% wrong here.
- The paired test checked after every round without a correction blocks a 2-point loss more
  than 2.5% of the time. No other two-margin gate does.
- The shipped rule (margin 10) passes almost every 5-point loss, and cannot decide a loss
  of exactly 10 points.
- The sign test checked after every round blocks an unchanged agent more than 2.5% of the time.
- On 50 tasks the headline rule is undecided most of the time, at every loss up to 5 points.

## 2. How noisy criterion C1 is

The real count reuses each setup's ten runs in every split, so its pooled shares are
noisier than the number of comparisons suggests. To measure that noise,
[null_c1.py](null_c1.py) builds 48 synthetic studies. Each has 12 setups
of 10 independent runs on 500 tasks, and is counted exactly as class A is counted on
the real data ([boundary/null_c1.json](boundary/null_c1.json)).

| Tasks | Runs per side | Interval says loss: mean, largest study | Interval says gain: mean, largest study | Sign test after every round BLOCKs: mean, largest |
|---|---|---|---|---|
| 500 | 1 | 0.19%, 0.93% | 0.19%, 0.93% | 1.98%, 4.17% |
| 500 | 2 | 0.33%, 1.21% | 0.33%, 1.58% | 3.42%, 6.71% |
| 500 | 3 | 0.41%, 1.96% | 0.41%, 1.71% | 4.49%, 8.21% |
| 500 | 5 | 0.45%, 2.17% | 0.47%, 2.17% | 6.19%, 11.33% |
| 50 | 1 | 0.00%, 0.02% | 0.00%, 0.02% | 0.88%, 1.26% |
| 50 | 2 | 0.09%, 0.22% | 0.09%, 0.18% | 1.95%, 2.69% |
| 50 | 3 | 0.22%, 0.45% | 0.23%, 0.40% | 2.82%, 4.04% |
| 50 | 5 | 0.47%, 0.87% | 0.49%, 0.93% | 4.11%, 5.56% |

C1 (its four numbers, five runs per side) failed in 0 of 48 synthetic studies. The largest single number was 2.17%. So with independent
tasks C1 rarely fails by bad luck. 48 studies cannot rule out a chance of
a few percent.

## 3. How much run drift C1 can detect

The same synthetic studies, but now every run of every setup moves as a whole: all of
its flaky tasks shift by one common amount, so that the run's pass rate moves by the
standard deviation shown (`null_c1.py --drift`). 40 studies per row. With independent
tasks a run's pass rate has a standard deviation of 1.18 points on 500
tasks. The second column is the variance of run totals this drift gives, as a
multiple of that: it is what criterion C4's ratio would be on average.

| Drift of a run's pass rate (s.d., points) | Variance ratio | Studies where C1 fails | 500 tasks: says loss, says gain (mean) | 50 tasks: says loss, says gain (mean) | Two-margin paired test, one look, BLOCKs an unchanged agent (500 tasks, mean) |
|---|---|---|---|---|---|
| 0.5 | 1.2 | 0 of 40 | 0.97%, 0.97% | 0.49%, 0.49% | 0.00% |
| 0.75 | 1.4 | 8 of 40 | 1.58%, 1.52% | 0.54%, 0.51% | 0.00% |
| 1 | 1.7 | 35 of 40 | 3.27%, 3.33% | 0.64%, 0.65% | 0.01% |
| 1.5 | 2.6 | 40 of 40 | 7.91%, 7.91% | 0.86%, 0.88% | 0.14% |
| 2 | 3.9 | 40 of 40 | 14.67%, 14.86% | 1.29%, 1.28% | 0.83% |
| 3 | 7.4 | 40 of 40 | 28.31%, 28.21% | 2.66%, 2.61% | 3.95% |

- C1 failed in 0 of 40 studies when a run's pass rate drifted by half a point,
  in 8 of 40 at three quarters of a point, and in 35 of 40 at one point.
  So C1 on 500 tasks is a sharp test of run drift. It starts to fail once the
  variance of run totals is about one and a half times what independent tasks give.
- If C1 holds on the real data, drift of about half a point per run is not ruled out.
- The 50-task shares react far less: their means stay under 2.5% up to a drift of
  2 points. On a small suite, task-level noise swamps the drift.
- The paired test at one look blocks an unchanged agent only at large drift, because
  a BLOCK needs a loss above the 2-point tolerance. Drift hurts it at the 2-point and
  5-point boundaries first, which the gate tables of section 4 show.

## 4. The whole count, run on a synthetic study that drifts

[synthetic.py](synthetic.py) builds one more synthetic study in the registered file
layout. In four of its twelve setups, each run shifts all of its flaky tasks by one
common amount (standard deviation 4 points of pass probability). One setup passes so
rarely that most of its planted losses are skipped. `gate0.py` and `tables.py` were
run on it ([boundary/drift-summary.json](boundary/drift-summary.json); every table,
with all fifteen gates, is in [boundary/drift-tables.md](boundary/drift-tables.md)).

| Shipped stakes, five runs per side | Says loss | Says gain |
|---|---|---|
| 500 tasks, drifting data | 145 of 2400 (6.04%) | 128 of 2400 (5.33%) |
| 500 tasks, same data shuffled within tasks | 163 of 48000 (0.34%) | 192 of 48000 (0.40%) |
| 50 tasks, drifting data | 120 of 24000 (0.50%) | 144 of 24000 (0.60%) |
| 50 tasks, same data shuffled within tasks | 2037 of 480000 (0.42%) | 1961 of 480000 (0.41%) |

- On this study C1 fails, C2 fails and C3 fails.
- The run-drift test (C4) reports a mean variance ratio of 2.06 and p = 0.005.
- Skipped planted-loss combinations: 21.
- The fixed reading for this outcome: "C1 failed, and run totals vary more than independent tasks give. If no shuffled version reaches the real count, dependence between tasks within a run is the cause, and ARCI's claims need round clustering or a wider tolerance on data like this."
- So the registered test can fail, the drift test can see why, and the shuffled
  versions show what the same data would give without drift.

## 5. How much the pooled shares move from study to study

[study_noise.py](study_noise.py) builds 100 synthetic studies of the
registered size (12 setups of 10 independent runs on 500 tasks) and counts each one at
five runs per side on the registered splits, with 2-point and 5-point losses planted
as registered ([boundary/study-noise.json](boundary/study-noise.json)). Every
assumption holds, so all the movement below is chance. Each study has 2,400
comparisons per loss.

| Share, 500 tasks | Mean | S.d. across studies (points) | Largest study | Studies over 2.5% |
|---|---|---|---|---|
| Interval says loss, own rerun | 0.46% | 0.36 | 1.92% | 0 of 100 |
| Interval says gain, own rerun | 0.46% | 0.35 | 1.71% | 0 of 100 |
| Interval says more than a planted 2 points | 0.41% | 0.28 | 1.46% | 0 of 100 |
| Interval says less than a planted 2 points | 0.40% | 0.29 | 1.29% | 0 of 100 |
| Interval says more than a planted 5 points | 0.40% | 0.23 | 1.04% | 0 of 100 |
| Interval says less than a planted 5 points | 0.33% | 0.21 | 0.88% | 0 of 100 |
| ARCI two-margin (2 and 5), the headline rule: BLOCKs a 2-point loss | 0.41% | 0.28 | 1.46% | 0 of 100 |
| ARCI two-margin (2 and 5), the headline rule: PASSes a 5-point loss | 0.33% | 0.21 | 0.88% | 0 of 100 |
| Two-margin paired test, one look: BLOCKs a 2-point loss | 2.41% | 0.70 | 4.21% | 40 of 100 |
| Two-margin paired test, one look: PASSes a 5-point loss | 2.27% | 0.56 | 3.92% | 33 of 100 |
| Two-margin paired test after every round, corrected for the looks: BLOCKs a 2-point loss | 1.56% | 0.69 | 3.79% | 9 of 100 |
| Two-margin paired test after every round, corrected for the looks: PASSes a 5-point loss | 1.59% | 0.59 | 3.04% | 10 of 100 |
| Two-margin t test on run scores, one look: BLOCKs a 2-point loss | 2.51% | 0.36 | 3.50% | 47 of 100 |
| Two-margin t test on run scores, one look: PASSes a 5-point loss | 1.32% | 0.31 | 2.12% | 0 of 100 |
| Two-margin paired test after every round, uncorrected: BLOCKs a 2-point loss | 6.14% | 1.45 | 10.12% | 98 of 100 |
| Two-margin paired test after every round, uncorrected: PASSes a 5-point loss | 6.43% | 1.31 | 10.25% | 100 of 100 |

| Blocks a 5-point loss, 500 tasks | Mean | Smallest study | Largest study | Studies at 70% or more |
|---|---|---|---|---|
| ARCI two-margin (2 and 5), the headline rule | 66.1% | 63.7% | 68.6% | 0 of 100 |
| ARCI two-margin (2 and 5), wide stakes | 72.5% | 69.7% | 74.9% | 97 of 100 |
| Two-margin paired test, one look | 94.9% | 91.2% | 97.8% | 100 of 100 |
| Two-margin paired test after every round, corrected for the looks | 86.4% | 83.4% | 90.2% | 100 of 100 |
| Two-margin t test on run scores, one look | 88.8% | 80.2% | 96.2% | 100 of 100 |

- The headline rule blocked 63.7% to 68.6% of
  5-point losses and reached 70% in 0 of 100 studies. So
  criterion C3 is expected to fail on data as noisy as these hand-made rates. It can
  hold only if real runs have fewer tasks that flip between runs.
- The paired test at one look, the paired test corrected for the looks and the t test
  on run scores are 2.5% tests, and the losses are planted exactly on their margins.
  So they sit near 2.5% wrong by design. With every assumption true they went over
  2.5% in 40 and 33, 9 and 10, and 47 and 0 of 100
  studies (BLOCK of a 2-point loss, PASS of a 5-point loss). The largest single
  share was 4.21%. A rival a little over 2.5% on the real data is chance.
- The interval's own shares never passed 2.5% here. Its largest was 1.92%.
