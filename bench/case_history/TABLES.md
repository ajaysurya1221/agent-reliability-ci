# The case-history rule on recorded answers

`python -m bench.case_history.replay --runs 150` prints this page.

- **No waiting:** what the rule would say if a side got its verdict as soon as its wealth reaches
  40. It is read from the same campaigns. It is not an option of ARCI.
- **Row:** one of the 51 comparisons, as it was or with the two versions swapped. A **setting** is
  a row with one margin.
- **Launches:** one to find the cases, and two for each round.
- All rules see the same launches, so a difference between two of them is less noisy than each
  number.

## Table 1: how often the right verdict comes

The share of the right verdict, and in brackets the launches on average. The margin lies above or
below the real loss, and only margins from 1 to 30 points count.

| The margin is | Settings | Standard, 20 rounds | Standard, 40 rounds | Case history, 20 rounds | Case history, 40 rounds | Case history, 40 rounds, no waiting |
|---|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 86 | 25.1% (37.0) | 47.2% (62.5) | 42.4% (35.9) | 74.1% (56.6) | 76.3% (54.9) |
| 2 points above it, so PASS is right | 68 | 29.7% (36.2) | 53.2% (59.5) | 45.1% (35.5) | 76.1% (55.2) | 78.0% (53.5) |
| 2 points below it, so BLOCK is right | 18 | 7.9% (39.9) | 24.7% (73.7) | 31.9% (37.6) | 66.5% (61.7) | 69.6% (60.0) |
| 3 points away from the loss | 92 | 53.3% (31.3) | 81.7% (43.7) | 72.6% (29.6) | 94.5% (39.2) | 95.2% (37.2) |
| 3 points above it, so PASS is right | 77 | 57.6% (30.2) | 83.6% (41.3) | 74.3% (29.1) | 94.7% (38.3) | 95.3% (36.4) |
| 3 points below it, so BLOCK is right | 15 | 31.4% (37.1) | 72.0% (56.0) | 63.6% (32.3) | 93.7% (43.5) | 95.0% (41.3) |
| 4 points away from the loss | 97 | 76.9% (25.3) | 95.9% (29.8) | 89.8% (24.1) | 99.4% (28.4) | 99.4% (26.5) |
| 4 points above it, so PASS is right | 84 | 79.2% (24.2) | 95.9% (28.3) | 90.5% (23.5) | 99.4% (27.6) | 99.5% (25.7) |
| 4 points below it, so BLOCK is right | 13 | 61.6% (32.5) | 95.6% (39.3) | 85.5% (28.0) | 99.3% (33.3) | 99.3% (31.3) |
| 10 points away from the loss | 96 | 100.0% (8.3) | 100.0% (8.3) | 100.0% (13.5) | 100.0% (13.6) | 100.0% (8.9) |
| 10 points above it, so PASS is right | 95 | 100.0% (8.3) | 100.0% (8.3) | 100.0% (13.5) | 100.0% (13.6) | 100.0% (8.9) |
| 10 points below it, so BLOCK is right | 1 | 100.0% (10.8) | 100.0% (10.8) | 100.0% (14.6) | 100.0% (14.7) | 100.0% (12.2) |
| 5 points, nothing changed, so PASS is right | 102 | 95.3% (16.7) | 99.8% (17.3) | 96.3% (19.6) | 99.9% (21.7) | 100.0% (19.1) |

Each setting was played 150 times. The noise (two standard errors) is at most 0.8 points and 0.3
launches in the lines with all settings of a distance, and at most 2.0 points and 0.8 launches in
the others. The wrong verdict came in at most 0.00% of the campaigns of a line.

## Table 2: the margin is the real loss

Here both verdicts are wrong. The limit is 2.5% for each.

| Rule | Wrong PASS | Highest | Rows over 2.5% | Wrong BLOCK | Highest | Rows over 2.5% |
|---|---:|---:|---:|---:|---:|---:|
| Standard, 40 rounds | 0.38% | 4.9% (83 cases) | 2 | 0.40% | 3.6% (83 cases) | 1 |
| Case history, 40 rounds | 0.86% | 1.9% (44 cases) | 0 | 1.16% | 2.9% (44 cases) | 3 |
| Case history, 40 rounds, no waiting | 1.22% | 7.5% (83 cases) | 2 | 1.45% | 4.7% (83 cases) | 7 |

These are 34 rows with 750 campaigns each. The noise (two standard errors) is at most 0.15 points
for a mean, and about 1.1 points for a single row near 2.5%. The highest row is picked because it is
the highest, so it looks a little too high.

## Table 3: made-up answers with good and bad moments

The loss is 5 points and so is the margin, so both verdicts are wrong: wrong PASS / wrong BLOCK. An
open case passes about half of the time, the others always. In each launch, the pass chances of all
open cases are higher together or lower together. The number is the correlation between two of them
that this gives. Each version has its own moments. They are fresh for every launch, but a lasting
one stays for the next launch of that version with a chance of 90%. The promise of the rule does not
cover any of this.

| Cases | Shared moments, correlation | Standard, 40 rounds | Case history, 40 rounds | Case history, 40 rounds, no waiting |
|---|---|---:|---:|---:|
| 40 cases, all open | both versions, 0.03 | 11.3% / 11.0% | 2.2% / 1.6% | 15.1% / 14.3% |
| 40 cases, all open | both versions, 0.1 | 33.3% / 33.9% | 1.1% / 0.6% | 39.6% / 41.6% |
| 40 cases, all open | only the new version, 0.1 | 18.4% / 20.0% | 1.6% / 1.8% | 23.9% / 25.5% |
| 40 cases, all open | only the new version, 0.2 | 35.1% / 35.7% | 2.6% / 2.3% | 40.9% / 40.9% |
| 40 cases, all open | both versions, 0.03, lasting | 34.2% / 33.8% | 25.9% / 23.7% | 36.9% / 35.1% |
| 40 cases, 14 open | both versions, 0.03 | 4.5% / 4.5% | 3.1% / 2.2% | 5.5% / 4.8% |
| 40 cases, 14 open | both versions, 0.1 | 13.9% / 13.0% | 1.7% / 1.5% | 17.1% / 15.8% |
| 40 cases, 14 open | only the new version, 0.1 | 5.5% / 6.5% | 2.7% / 2.7% | 7.3% / 8.2% |
| 40 cases, 14 open | only the new version, 0.2 | 13.5% / 13.3% | 2.1% / 1.9% | 15.7% / 15.7% |
| 40 cases, 14 open | both versions, 0.03, lasting | 17.9% / 21.7% | 15.4% / 18.5% | 18.8% / 22.5% |
| 80 cases, all open | both versions, 0.03 | 17.7% / 20.6% | 0.9% / 0.9% | 27.6% / 29.0% |
| 80 cases, all open | both versions, 0.1 | 42.9% / 44.9% | 1.5% / 1.3% | 48.6% / 49.9% |
| 80 cases, all open | only the new version, 0.1 | 30.8% / 30.1% | 2.3% / 1.5% | 41.1% / 40.9% |
| 80 cases, all open | only the new version, 0.2 | 44.7% / 47.5% | 3.7% / 3.0% | 49.2% / 50.8% |
| 80 cases, all open | both versions, 0.03, lasting | 37.3% / 40.6% | 28.1% / 27.9% | 44.3% / 44.1% |

Each line has 1500 campaigns. The noise (two standard errors) is about 0.8 points near 2.5% and up
to 2.6 points near 50%.

## Table 4: one launch failed completely

The answers are the recorded ones, but in one of the rounds 1 to 20, all cases of one version were
graded as fails.

The margin is the real loss, so both verdicts are wrong:

| One launch failed | This helps | Standard, 40 rounds | Case history, 40 rounds | Case history, 40 rounds, no waiting |
|---|---|---:|---:|---:|
| of the old version | PASS | 73.22% | 0.00% | 95.14% |
| of the new version | BLOCK | 73.25% | 0.08% | 92.86% |

Nothing changed and the margin is 5 points, so PASS is right:

| One launch failed | Verdict | Standard, 40 rounds | Case history, 40 rounds | Case history, 40 rounds, no waiting |
|---|---|---:|---:|---:|
| of the old version | PASS | 100.00% | 90.51% | 100.00% |
| of the old version | BLOCK | 0.00% | 0.00% | 0.00% |
| of the old version | none | 0.00% | 9.49% | 0.00% |
| of the new version | PASS | 72.37% | 49.86% | 71.80% |
| of the new version | BLOCK | 20.60% | 0.00% | 26.26% |
| of the new version | none | 7.03% | 50.14% | 1.93% |

The first table comes from 34 rows and the second one from 102, with 75 campaigns for each row and
each version that can fail. The noise (two standard errors) is at most 1.5 points.

## Table 5: rare outages, a slow drift and a launch that failed in part

The recorded launches of the old version play both versions, so nothing has changed. Then the new
version is made worse:

**Rare outages.** Each launch of the new version has a chance of 1 in 10 to be a bad one. In a bad
launch, each right answer turns into a fail with a chance of 40%.

**Slow drift.** Each right answer of the new version turns into a fail with a chance that rises
evenly, from 0 in round 1 to 10% in round 40.

The margin is the exact mean loss over all 40 rounds, so both verdicts are wrong.

The last lines are like the first part of table 4, and the margin is the real loss without the bad
launch. But in the bad launch, only about a fifth of the cases, picked at random, were graded as
fails. The others kept their results. The promise of the rule does not cover any of this.

| What happens | Rows | Rule | Wrong PASS | Highest | Wrong BLOCK | Highest |
|---|---:|---|---:|---:|---:|---:|
| rare outages | 102 | Standard, 40 rounds | 31.11% | 59.0% | 25.92% | 40.7% |
| rare outages | 102 | Case history, 40 rounds | 20.86% | 44.3% | 0.01% | 0.3% |
| rare outages | 102 | Case history, 40 rounds, no waiting | 34.07% | 58.7% | 33.24% | 51.3% |
| slow drift | 102 | Standard, 40 rounds | 44.39% | 93.7% | 0.19% | 1.0% |
| slow drift | 102 | Case history, 40 rounds | 34.34% | 82.3% | 0.11% | 1.0% |
| slow drift | 102 | Case history, 40 rounds, no waiting | 36.20% | 84.3% | 0.18% | 1.0% |
| a fifth of one launch failed, old version | 34 | Standard, 40 rounds | 2.96% | 30.0% | 0.09% | 1.0% |
| a fifth of one launch failed, old version | 34 | Case history, 40 rounds | 2.14% | 4.0% | 0.10% | 0.7% |
| a fifth of one launch failed, old version | 34 | Case history, 40 rounds, no waiting | 7.24% | 38.0% | 0.16% | 1.7% |
| a fifth of one launch failed, new version | 34 | Standard, 40 rounds | 0.09% | 1.3% | 3.23% | 32.0% |
| a fifth of one launch failed, new version | 34 | Case history, 40 rounds | 0.10% | 1.0% | 2.21% | 6.3% |
| a fifth of one launch failed, new version | 34 | Case history, 40 rounds, no waiting | 0.30% | 1.3% | 7.20% | 36.7% |

Each row was played 300 times. The noise (two standard errors) is at most 0.52 points for a mean.
For a single row it is about 1.8 points near 2.5% and up to 5.8 points near 50%. The highest row is
picked because it is the highest, so it looks a little too high.

## Table 6: answers that were not used to choose the rule

The study has two sets of answers. The rule was found and tuned with the samples, and tables 1, 2, 4
and 5 use them too. The runs of ARCI in the study had other answers, to the same cases and about the
same changes. They were not used for the rule.

First, each run is played once, in its real order, with the margin and the rounds that it had: 5
points and at most 20 rounds. These runs used all of them, so they show what the case-history rule
would have said there. The real loss comes from the samples, with its 95% interval in brackets:

| Version | What changed | Cases | Loss in the samples, points | Standard | Case history |
|---|---|---:|---:|---|---|
| b29df38f | the model | 12 | 10.6 (8.6 to 12.5) | INCONCLUSIVE | BLOCK after round 19 |
| a0170aa4 | the model | 39 | 9.1 (7.3 to 10.8) | INCONCLUSIVE | BLOCK after round 19 |
| d119b5a1 | the model | 40 | 7.2 (6.1 to 8.4) | BLOCK | BLOCK after round 15 |
| cb0e7dce | the model | 33 | 7.0 (5.3 to 8.6) | INCONCLUSIVE | BLOCK after round 20 |
| 8bbf34cc | the model | 48 | 6.7 (5.3 to 8.1) | INCONCLUSIVE | INCONCLUSIVE |
| 38a7a7e8 | the model | 44 | 6.6 (5.2 to 7.9) | INCONCLUSIVE | INCONCLUSIVE |
| e4b1b788 | the model | 42 | 6.5 (5.0 to 8.0) | INCONCLUSIVE | INCONCLUSIVE |
| 999a09cd | the model | 83 | 4.9 (4.2 to 5.5) | INCONCLUSIVE | INCONCLUSIVE |
| d119b5a1 | the prompt | 40 | 3.6 (2.5 to 4.7) | INCONCLUSIVE | INCONCLUSIVE |
| 7d80f074 | the prompt | 33 | 3.5 (1.5 to 5.5) | INCONCLUSIVE | INCONCLUSIVE |
| 4ec7f96c | the prompt | 33 | 3.5 (1.5 to 5.6) | INCONCLUSIVE | INCONCLUSIVE |
| 9072e8e8 | the model | 61 | 2.9 (1.5 to 4.3) | INCONCLUSIVE | INCONCLUSIVE |
| 8bbf34cc | the prompt | 48 | 2.4 (1.0 to 3.8) | INCONCLUSIVE | INCONCLUSIVE |
| b29df38f | the prompt | 12 | 1.1 (-0.8 to 3.1) | PASS | PASS after round 16 |

In 37 other runs, the standard rule had its verdict earlier and the run ended there. 37 of these
verdicts were right. The case-history rule had 15 verdicts up to the same round, and 15 of them were
right.

Next, table 1 again. All launches of one version with one model are put together, and a comparison
needs at least 10 of both. There are 30, each in both directions:

| The margin is | Settings | Standard, 20 rounds | Standard, 40 rounds | Case history, 20 rounds | Case history, 40 rounds | Case history, 40 rounds, no waiting |
|---|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 48 | 11.4% (39.5) | 31.0% (71.3) | 34.6% (37.1) | 68.2% (60.3) | 71.5% (58.7) |
| 2 points above it, so PASS is right | 34 | 14.0% (39.2) | 35.4% (69.5) | 35.5% (37.0) | 68.1% (60.1) | 71.1% (58.7) |
| 2 points below it, so BLOCK is right | 14 | 5.0% (40.4) | 20.3% (75.7) | 32.6% (37.4) | 68.3% (60.8) | 72.5% (58.7) |
| 3 points away from the loss | 51 | 35.2% (35.8) | 71.0% (53.8) | 64.0% (32.3) | 91.1% (44.7) | 93.0% (42.6) |
| 3 points above it, so PASS is right | 39 | 38.9% (35.1) | 72.8% (51.9) | 65.3% (31.9) | 90.6% (44.3) | 92.6% (42.4) |
| 3 points below it, so BLOCK is right | 12 | 23.1% (38.1) | 65.2% (60.3) | 59.5% (33.6) | 92.7% (46.0) | 94.3% (43.1) |
| 4 points away from the loss | 58 | 66.6% (29.5) | 93.8% (36.2) | 84.6% (26.4) | 98.4% (32.0) | 99.2% (30.0) |
| 4 points above it, so PASS is right | 46 | 69.2% (28.6) | 93.7% (34.9) | 85.1% (25.9) | 98.2% (31.6) | 99.0% (29.7) |
| 4 points below it, so BLOCK is right | 12 | 56.7% (33.0) | 94.2% (41.4) | 82.7% (28.3) | 99.2% (33.5) | 99.6% (31.2) |
| 10 points away from the loss | 56 | 100.0% (9.5) | 100.0% (9.5) | 100.0% (13.9) | 100.0% (14.1) | 100.0% (10.0) |
| 10 points above it, so PASS is right | 56 | 100.0% (9.5) | 100.0% (9.5) | 100.0% (13.9) | 100.0% (14.1) | 100.0% (10.0) |
| 5 points, nothing changed, so PASS is right | 60 | 93.3% (18.8) | 99.5% (19.7) | 93.4% (21.3) | 99.2% (24.4) | 99.8% (21.3) |

Each setting was played 150 times. The noise (two standard errors) is at most 1.0 points and 0.4
launches in the lines with all settings of a distance, and at most 2.1 points and 0.9 launches in
the others. The wrong verdict came in at most 0.02% of the campaigns of a line.

And table 2 again, with the margin at the real loss:

| Rule | Wrong PASS | Highest | Rows over 2.5% | Wrong BLOCK | Highest | Rows over 2.5% |
|---|---:|---:|---:|---:|---:|---:|
| Standard, 40 rounds | 0.32% | 2.5% (18 cases) | 1 | 0.27% | 2.1% (33 cases) | 0 |
| Case history, 40 rounds | 1.34% | 3.1% (18 cases) | 3 | 1.07% | 2.9% (33 cases) | 1 |
| Case history, 40 rounds, no waiting | 1.53% | 3.3% (18 cases) | 5 | 1.26% | 3.7% (33 cases) | 4 |

These are 26 rows with 750 campaigns each. The noise (two standard errors) is at most 0.18 points
for a mean, and about 1.1 points for a single row near 2.5%. The highest row is picked because it is
the highest, so it looks a little too high.
