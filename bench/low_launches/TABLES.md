# When the warning about low launches comes

Made by `python -m bench.low_launches.replay --runs 50`. See [record
0050](../../docs/design/0050-low-launches.md).

## Table 1: the launches in this repository

Each version alone, over all its rounds and cut into campaigns of 2, 3, 4, 6, 10 and 20
rounds. `judged` and `judged-more` are other grades of the same answers as `samples`.

| Launches of | Versions | Launches | Without any pass | Named | Shorter campaigns | Named there |
|---|---|---|---|---|---|---|
| decafclaw_history, samples | 72 | 2160 | 0 | 0 | 2952 | 0 |
| decafclaw_history, judged | 144 | 4320 | 0 | 0 | 5904 | 0 |
| decafclaw_history, judged-more | 318 | 9540 | 0 | 0 | 13038 | 0 |
| decafclaw_history, runs | 130 | 1260 | 0 | 0 | 1520 | 0 |
| case_history/miro | 8 | 320 | 0 | 0 | 440 | 0 |
| decafclaw_trial | 2 | 6 | 0 | 0 | 4 | 0 |
| hermes_trial | 4 | 36 | 0 | 0 | 42 | 0 |

## Table 2: nothing was down

Made-up launches of one version, and in how many campaigns one would be named. All tasks
of a group pass or fail together, for example because they need the same thing.

| Tasks | Passes | 2 rounds | 6 rounds | 20 rounds | 40 rounds |
|---|---|---|---|---|---|
| 10 tasks, each on its own | 30% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 10 tasks, each on its own | 70% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 10 tasks, each on its own | 95% | 0 of 1000 | 0 of 1000 | 1 of 1000 | 0 of 1000 |
| 20 tasks, each on its own | 30% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 20 tasks, each on its own | 70% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 20 tasks, each on its own | 95% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 50 tasks, each on its own | 30% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 50 tasks, each on its own | 70% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 50 tasks, each on its own | 95% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 100 tasks, each on its own | 30% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 100 tasks, each on its own | 70% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 100 tasks, each on its own | 95% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 100 tasks, 50 groups | 70% | 0 of 1000 | 0 of 1000 | 0 of 1000 | 0 of 1000 |
| 100 tasks, 20 groups | 70% | 5 of 1000 | 36 of 1000 | 107 of 1000 | 215 of 1000 |
| 100 tasks, 10 groups | 70% | 45 of 1000 | 225 of 1000 | 596 of 1000 | 821 of 1000 |
| 100 tasks, 5 groups | 70% | 181 of 1000 | 579 of 1000 | 930 of 1000 | 980 of 1000 |

## Table 3: dead launches in one campaign

How many launches without a single pass ARCI can name in one version, if all its other
launches pass every task. With one more, it names none of them.

| Tasks | 2 rounds | 4 rounds | 6 rounds | 10 rounds | 20 rounds | 40 rounds |
|---|---|---|---|---|---|---|
| 5 | 0 of 2 | 1 of 4 | 1 of 6 | 1 of 10 | 3 of 20 | 5 of 40 |
| 10 | 1 of 2 | 1 of 4 | 1 of 6 | 2 of 10 | 4 of 20 | 9 of 40 |
| 20 | 1 of 2 | 2 of 4 | 2 of 6 | 4 of 10 | 7 of 20 | 14 of 40 |
| 50 | 1 of 2 | 2 of 4 | 3 of 6 | 6 of 10 | 12 of 20 | 23 of 40 |
| 100 | 1 of 2 | 3 of 4 | 4 of 6 | 7 of 10 | 14 of 20 | 29 of 40 |

## Table 4: a service that is down

Made-up campaigns with 100 tasks, a margin of 5 points and up to 40 rounds. The new
version always loses the same tasks. If the service is down, the whole launch fails.

| Campaigns | Rule | Verdict | How often | With the warning |
|---|---|---|---|---|
| 6 tasks lost, never down | Standard | INCONCLUSIVE | 4000 | 0 |
| 6 tasks lost, never down | Case history | BLOCK | 4000 | 0 |
| 6 tasks lost, down for both in 15% of the rounds | Standard | PASS | 181 | 181 |
| 6 tasks lost, down for both in 15% of the rounds | Standard | INCONCLUSIVE | 3819 | 3814 |
| 6 tasks lost, down for both in 15% of the rounds | Case history | PASS | 1166 | 1166 |
| 6 tasks lost, down for both in 15% of the rounds | Case history | BLOCK | 1929 | 0 |
| 6 tasks lost, down for both in 15% of the rounds | Case history | INCONCLUSIVE | 905 | 905 |
| 6 tasks lost, down for the old version in 5% of the rounds | Standard | PASS | 3431 | 3431 |
| 6 tasks lost, down for the old version in 5% of the rounds | Standard | INCONCLUSIVE | 569 | 44 |
| 6 tasks lost, down for the old version in 5% of the rounds | Case history | BLOCK | 1920 | 0 |
| 6 tasks lost, down for the old version in 5% of the rounds | Case history | INCONCLUSIVE | 2080 | 2080 |
| 4 tasks lost, down for the new version in 5% of the rounds | Standard | BLOCK | 3481 | 3264 |
| 4 tasks lost, down for the new version in 5% of the rounds | Standard | INCONCLUSIVE | 519 | 0 |
| 4 tasks lost, down for the new version in 5% of the rounds | Case history | PASS | 2245 | 0 |
| 4 tasks lost, down for the new version in 5% of the rounds | Case history | BLOCK | 1 | 1 |
| 4 tasks lost, down for the new version in 5% of the rounds | Case history | INCONCLUSIVE | 1754 | 1754 |

## Table 5: one bad launch of the old version

Recorded launches of the study, up to 40 rounds, with the margin at the real loss. So
PASS is wrong. In one of the first 20 rounds, the old launch loses a part of its right
answers.

| Right answers lost | Rule | Campaigns | PASS | With the warning |
|---|---|---|---|---|
| 0% | Standard | 1700 | 5 | 0 |
| 0% | Case history | 1700 | 16 | 0 |
| 20% | Standard | 1700 | 43 | 0 |
| 20% | Case history | 1700 | 35 | 0 |
| 40% | Standard | 1700 | 263 | 1 |
| 40% | Case history | 1700 | 18 | 0 |
| 60% | Standard | 1700 | 643 | 529 |
| 60% | Case history | 1700 | 2 | 2 |
| 100% | Standard | 1700 | 1239 | 1237 |
| 100% | Case history | 1700 | 2 | 0 |

## Table 6: why a warning is no reason to repeat

A made-up new version that is as good as the old one, but breaks completely in 8% of its
launches. With 100 tasks and a margin of 5 points, PASS is wrong. The last column is for
somebody who starts again after every warning, until there is none.

| Rule | Verdict | First comparison | In the end |
|---|---|---|---|
| Standard | PASS | 409 | 450 |
| Standard | BLOCK | 91 | 50 |
| Standard | INCONCLUSIVE | 0 | 0 |
| Case history | PASS | 296 | 500 |
| Case history | BLOCK | 0 | 0 |
| Case history | INCONCLUSIVE | 204 | 0 |
