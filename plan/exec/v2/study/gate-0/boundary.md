# Gate-0: what the gates do when the proof's conditions hold exactly

Written before any registered outcome was read. Every number on this page comes from
hand-made pass rates and a seeded random generator. No registered data is involved.

- **Pass rates.** Out of every 20 tasks, 7 never pass, 5 always pass, and 8 pass with
  probability 0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8 or 0.9. The mean pass rate is 45%.
- **Runs.** Every run is drawn fresh and independently, so the conditions in
  [PROOF.md](PROOF.md) hold exactly.
- **Planted loss.** Each pass on the new side is turned into a fail with probability
  (loss) / 0.45, so the true loss is exactly 0, 2, 5 or 10 points.
- **Budget.** Five runs per side, with a look after every round.

Scripts: [boundary.py](boundary.py), [null_c1.py](null_c1.py), [synthetic.py](synthetic.py).
Outputs: [boundary/](boundary/).

## 1. Each gate at the exact boundaries

20,000 fresh comparisons per cell ([boundary/boundary.json](boundary/boundary.json)).
B = BLOCK, P = PASS (or ships), U = undecided.

### 500 tasks

| Gate | No loss: B | 2-point loss: B | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| Score dropped at all | 49.26% | 99.42% | 100.00% / 0.00% / 0.00% | 100.00% / 0.00% / 0.00% |
| Score dropped 2 points or more | 0.34% | 51.08% | 99.99% / 0.01% / 0.00% | 100.00% / 0.00% / 0.00% |
| Score dropped 5 points or more | 0.00% | 0.00% | 50.51% / 49.49% / 0.00% | 100.00% / 0.00% / 0.00% |
| Wilson intervals do not overlap | 0.00% | 0.70% | 91.44% / 8.56% / 0.00% | 100.00% / 0.00% / 0.00% |
| Fisher exact test | 0.01% | 15.81% | 99.64% / 0.36% / 0.00% | 100.00% / 0.00% / 0.00% |
| Paired sign test, one look | 2.24% | 70.41% | 100.00% / 0.00% / 0.00% | 100.00% / 0.00% / 0.00% |
| Paired sign test after every round | 6.12% | 76.39% | 100.00% / 0.00% / 0.00% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test, one look | 0.00% | 2.14% | 94.66% / 2.29% / 3.05% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test after every round | 0.10% | 5.93% | 92.39% / 6.67% / 0.95% | 100.00% / 0.01% / 0.00% |
| ARCI as shipped (margin 10) | 0.00% | 0.00% | 0.00% / 98.88% / 1.12% | 0.37% / 0.21% / 99.42% |
| ARCI two-margin (2 and 10) | 0.00% | 0.31% | 26.47% / 73.53% / 0.00% | 99.81% / 0.19% / 0.00% |
| ARCI two-margin (2 and 5), the headline rule | 0.00% | 0.45% | 65.88% / 0.34% / 33.78% | 100.00% / 0.00% / 0.00% |
| ARCI two-margin (2 and 5), wide stakes | 0.00% | 0.36% | 72.19% / 0.32% / 27.49% | 100.00% / 0.00% / 0.00% |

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

| Gate | No loss: B | 2-point loss: B | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| Score dropped at all | 46.47% | 77.25% | 97.16% / 2.85% / 0.00% | 99.99% / 0.01% / 0.00% |
| Score dropped 2 points or more | 19.45% | 51.27% | 88.56% / 11.44% / 0.00% | 99.86% / 0.14% / 0.00% |
| Score dropped 5 points or more | 0.78% | 7.75% | 44.23% / 55.77% / 0.00% | 95.58% / 4.42% / 0.00% |
| Wilson intervals do not overlap | 0.00% | 0.00% | 0.10% / 99.90% / 0.00% | 15.53% / 84.47% / 0.00% |
| Fisher exact test | 0.00% | 0.09% | 3.37% / 96.63% / 0.00% | 55.28% / 44.72% / 0.00% |
| Paired sign test, one look | 1.33% | 8.78% | 42.47% / 57.53% / 0.00% | 93.81% / 6.18% / 0.00% |
| Paired sign test after every round | 3.65% | 14.29% | 49.70% / 50.30% / 0.00% | 95.13% / 4.87% / 0.00% |
| Two-margin paired test, one look | 0.09% | 1.65% | 16.50% / 3.28% / 80.22% | 74.09% / 0.00% / 25.91% |
| Two-margin paired test after every round | 1.16% | 5.54% | 26.24% / 9.60% / 64.16% | 80.89% / 0.48% / 18.62% |
| ARCI as shipped (margin 10) | 0.00% | 0.00% | 0.00% / 26.46% / 73.54% | 0.15% / 0.83% / 99.02% |
| ARCI two-margin (2 and 10) | 0.02% | 0.32% | 5.29% / 26.46% / 68.25% | 52.89% / 0.83% / 46.28% |
| ARCI two-margin (2 and 5), the headline rule | 0.02% | 0.32% | 5.29% / 0.62% / 94.08% | 52.90% / 0.00% / 47.10% |
| ARCI two-margin (2 and 5), wide stakes | 0.00% | 0.15% | 3.06% / 0.32% / 96.62% | 42.76% / 0.00% / 57.24% |

| Interval | True loss | Says more than the truth | Says less than the truth | Median width (points) |
|---|---|---|---|---|
| shipped stakes | 0 | 0.31% | 0.40% | 12.5 |
| shipped stakes | 2 | 0.32% | 0.45% | 13.5 |
| shipped stakes | 5 | 0.21% | 0.62% | 14.0 |
| shipped stakes | 10 | 0.15% | 0.83% | 15.5 |
| wide stakes | 0 | 0.14% | 0.15% | 14.0 |
| wide stakes | 2 | 0.15% | 0.17% | 14.5 |
| wide stakes | 5 | 0.10% | 0.32% | 15.5 |
| wide stakes | 10 | 0.04% | 0.36% | 17.0 |

What this shows, before the real count:

- The interval is wrong well under 2.5% of the time on each side, as the proof requires.
- On 500 tasks the headline rule blocks about two thirds of exact 5-point losses within
  five rounds. Criterion C3 asks for 70%, so C3 is close to the line.
- The shipped rule (margin 10) passes almost every 5-point loss, and cannot decide a loss
  of exactly 10 points.
- The two-margin paired test at one look decides more often than ARCI. Checked after
  every round, it blocks a 2-point loss more than 2.5% of the time.
- The sign test checked after every round blocks an unchanged agent more than 2.5% of the time.

## 2. How noisy criterion C1 is

The real count reuses each setup's ten runs in every split, so its pooled shares are
noisier than the number of comparisons suggests. To measure that noise,
[null_c1.py](null_c1.py) builds 48 synthetic studies. Each has 12 setups of 10
independent runs on 500 tasks, and is counted exactly as class A is counted on the real
data ([boundary/null_c1.json](boundary/null_c1.json)).

| Tasks | Runs per side | Share of comparisons | Mean over studies | Largest study |
|---|---|---|---|---|
| 500 | 1 | interval says loss | 0.19% | 0.93% |
| 500 | 1 | interval says gain | 0.19% | 0.93% |
| 500 | 1 | headline rule BLOCKs | 0.00% | 0.09% |
| 500 | 1 | sign test after every round BLOCKs | 1.98% | 4.17% |
| 500 | 1 | two-margin test after every round BLOCKs | 0.08% | 0.56% |
| 500 | 2 | interval says loss | 0.33% | 1.21% |
| 500 | 2 | interval says gain | 0.33% | 1.58% |
| 500 | 2 | headline rule BLOCKs | 0.00% | 0.08% |
| 500 | 2 | sign test after every round BLOCKs | 3.42% | 6.71% |
| 500 | 2 | two-margin test after every round BLOCKs | 0.08% | 0.79% |
| 500 | 3 | interval says loss | 0.41% | 1.96% |
| 500 | 3 | interval says gain | 0.41% | 1.71% |
| 500 | 3 | headline rule BLOCKs | 0.00% | 0.00% |
| 500 | 3 | sign test after every round BLOCKs | 4.49% | 8.21% |
| 500 | 3 | two-margin test after every round BLOCKs | 0.10% | 0.88% |
| 500 | 5 | interval says loss | 0.45% | 2.17% |
| 500 | 5 | interval says gain | 0.47% | 2.17% |
| 500 | 5 | headline rule BLOCKs | 0.00% | 0.00% |
| 500 | 5 | sign test after every round BLOCKs | 6.19% | 11.33% |
| 500 | 5 | two-margin test after every round BLOCKs | 0.08% | 0.54% |
| 50 | 1 | interval says loss | 0.00% | 0.02% |
| 50 | 1 | interval says gain | 0.00% | 0.02% |
| 50 | 1 | headline rule BLOCKs | 0.00% | 0.02% |
| 50 | 1 | sign test after every round BLOCKs | 0.88% | 1.26% |
| 50 | 1 | two-margin test after every round BLOCKs | 0.88% | 1.26% |
| 50 | 2 | interval says loss | 0.09% | 0.22% |
| 50 | 2 | interval says gain | 0.09% | 0.18% |
| 50 | 2 | headline rule BLOCKs | 0.01% | 0.05% |
| 50 | 2 | sign test after every round BLOCKs | 1.95% | 2.69% |
| 50 | 2 | two-margin test after every round BLOCKs | 1.29% | 1.89% |
| 50 | 3 | interval says loss | 0.22% | 0.45% |
| 50 | 3 | interval says gain | 0.23% | 0.40% |
| 50 | 3 | headline rule BLOCKs | 0.02% | 0.06% |
| 50 | 3 | sign test after every round BLOCKs | 2.82% | 4.04% |
| 50 | 3 | two-margin test after every round BLOCKs | 1.48% | 2.37% |
| 50 | 5 | interval says loss | 0.47% | 0.87% |
| 50 | 5 | interval says gain | 0.49% | 0.93% |
| 50 | 5 | headline rule BLOCKs | 0.05% | 0.11% |
| 50 | 5 | sign test after every round BLOCKs | 4.11% | 5.56% |
| 50 | 5 | two-margin test after every round BLOCKs | 1.65% | 2.61% |

C1's four numbers (five runs per side) all stayed at or under 2.5% in 48 of 48 synthetic studies.
The largest single number was 2.17%. So with independent tasks C1 rarely fails by bad luck,
but it is not impossible: 48 studies cannot rule out a chance of a few percent.

## 3. C1 can fail

[synthetic.py](synthetic.py) builds one more synthetic study in the registered file layout.
In four of its twelve setups, each run shifts all of its flaky tasks by one common amount
(standard deviation 4 points). The whole count was run on it
([boundary/drift-summary.json](boundary/drift-summary.json)).

| | Says loss | Says gain |
|---|---|---|
| 500 tasks, drifting data | 139 of 2400 (5.79%) | 123 of 2400 (5.12%) |
| 500 tasks, same data shuffled within tasks | 185 of 48000 (0.39%) | 215 of 48000 (0.45%) |
| 50 tasks, drifting data | 131 of 24000 (0.55%) | 149 of 24000 (0.62%) |
| 50 tasks, same data shuffled within tasks | 2147 of 480000 (0.45%) | 2034 of 480000 (0.42%) |

- C1 fails on this study on 500 tasks, and holds on 50 tasks.
- The run-drift test (C4) reports a mean variance ratio of 1.96 and p = 0.005.
- So the registered test is able to detect run-level drift of this size, and the
  shuffled versions show what the same data would give without it.
