# Result, Gate-0: ARCI's error bars on real agent reruns

**On 120 real reruns of 12 agent setups (60,000 task attempts), with five runs per side and a look after each, ARCI's 95% interval wrongly said an agent was worse than its own rerun in 4 of 2,400 comparisons and better in 13 of 2,400 (2.5% of 2,400 is 60 each; the proof bounds the chance of a wrong statement at 2.5% per comparison when its assumptions hold); on 50-task suites, 94 and 103 of 24,000 (2.5% is 600). The comparisons reuse the same ten runs per setup. Read off that interval, the two-margin rule blocked 1,522 of 2,400 planted 5-point losses on 500 tasks (registered bar: 70%), and was undecided on 18,324 of 24,000 unchanged-agent comparisons on 50 tasks.**

That is the sentence fixed in the registration, with the counts filled in. 1,522 of 2,400 is 63.4%, so the registered usefulness bar of 70% was **not met**.

## Read this first

- This is a count on records that other people published, not a new run. The rule for the count, both programs and the tests were pushed before any outcome was read ([registration](PREREGISTRATION-gate-0.md), frozen at commit `42ed92f`, pushed 9 December 2026, 13:27 UTC; [receipt](gate-0/RECEIPT.md)). The replay ran once, after that. The orchestrator is an AI agent working for the maintainer.
- **The interval's error rate held (C1 and C2 met).** An agent compared with its own reruns has a true loss of zero. ARCI's interval said otherwise in 0.17% and 0.54% of comparisons on 500 tasks, and 0.39% and 0.43% on 50 tasks. The bound is 2.5% each. On planted losses of 2, 5 and 10 points, all twelve shares were between 0.28% and 0.52%.
- **The usefulness bar failed (C3 not met).** The two-margin rule blocked 63.4% of planted 5-point losses on 500 tasks with five runs per side. The bar was 70%. This failure was predicted before the count.
- **The drift test found nothing (C4).** Run totals varied 1.17 times as much as independent tasks would give, on average over the 12 setups. The exact test gave p = 0.15.
- **The classical tests decided more often, as predicted.** A paired two-margin t test at one fixed look blocked 92.0% of the 5-point losses. It was wrong on 2.88% on each side, which is above 2.5% and inside the 4.5% allowance the registration set for these tests.
- **ARCI as released (one margin of 10 points) passed 95.0% of the 5-point losses.** It never blocked one. That is what it claims to do, and it is the gap the two-margin reading addresses.
- **On 50 tasks no careful gate decides much.** The two-margin ARCI rule was undecided on 76% of unchanged agents and 93% of 5-point losses. The gates that always decide were wrong often instead.
- Two programs counted separately. The second was written from the registration and the proof, without the first program's code. In a dry run on synthetic data it was checked against the first program's outputs. On the real data their four output files are equal byte for byte.
- These are three open-weight models, two scaffolds, one benchmark and one team's campaign. The 2,400 comparisons reuse ten runs per setup, so they are 12 groups of dependent comparisons, not 2,400 independent trials.

## Words used

- **ARCI**: the tool under test. It compares an old and a new version of an agent on the same tasks.
- **Run, round, look**: a run is one pass of an agent over the task list. A round pairs one old run with one new run. A look is a check of the evidence after a round. "Five runs per side" means five rounds and five looks.
- **Interval**: ARCI's statement "the loss is above `lo` and below `hi`". [gate-0/PROOF.md](gate-0/PROOF.md) proves each side is wrong with probability at most 2.5% when its assumptions hold. "The proof" on this page means that file.
- **Two-margin rule**: BLOCK when the interval says the loss is above 2 points, PASS when it says the loss is below 5 points, otherwise undecided. This is the headline rule. It is not in ARCI 3.7.0, which has one margin of 10 points.
- **Stakes**: the bet sizes inside ARCI's arithmetic. "Shipped" are the released ones. "Wide" is a variant that is not in any release.
- **Planted loss**: a loss made on purpose, by turning a random share of the new side's passes into fails.
- **Setup**: one scaffold (the program around the model), one model and one temperature setting.

## The four criteria

| Criterion | Registered bar | Observed | Met |
|---|---|---|---|
| C1, interval on an agent against itself | each of four shares at most 2.5% | 4 and 13 of 2,400 (0.17%, 0.54%); 94 and 103 of 24,000 (0.39%, 0.43%) | yes |
| C2, interval on planted losses | each of twelve shares at most 2.5% | largest 125 of 24,000 (0.52%) | yes |
| C3, usefulness on 500 tasks | headline rule blocks at least 70% of 5-point losses | 1,522 of 2,400 (63.4%) | **no** |
| C4, run drift | reported, p ≤ 0.05 means runs move together | mean variance ratio 1.17, p = 0.15 | nothing found |

The fixed reading of C1 with C4, chosen by `tables.py` from the registered table: **"C1 held and the drift test found nothing."**

What C1 holding does and does not show is in the registration. In short: it does not show that tasks are independent. It shows that on these 12 setups the share of wrong statements stayed under the bound, and it leaves room for a drift of about half a point per run.

## C1 in detail: an agent against its own reruns

Five runs per side, shipped stakes, real data. "Says loss" means the whole interval lies above zero. "Says gain" means it lies below zero. Both are wrong here.

| Setup | Pass rate | Variance ratio | Drift p-value | 500 tasks: says loss / says gain, of 200 | 50 tasks: says loss / says gain, of 2,000 |
|---|---:|---:|---:|---:|---:|
| nano-agent-Qwen_Qwen3-32B | 16.4% | 0.50 | 0.865 | 0 / 0 | 0 / 1 |
| nano-agent-Qwen_Qwen3-32B-temp0 | 16.4% | 1.28 | 0.250 | 0 / 1 | 0 / 0 |
| nano-agent-agentica-org_DeepSWE-Preview | 31.4% | 0.54 | 0.860 | 0 / 0 | 15 / 22 |
| nano-agent-agentica-org_DeepSWE-Preview__temp0 | 20.4% | 0.64 | 0.760 | 0 / 0 | 14 / 13 |
| nano-agent-mistral_devstral-2512 | 63.5% | 0.97 | 0.520 | 0 / 0 | 3 / 1 |
| nano-agent-mistral_devstral-2512__temp0 | 63.8% | 1.97 | 0.050 | 4 / 5 | 10 / 5 |
| r2e-gym-Qwen_Qwen3-32B | 23.9% | 1.16 | 0.380 | 0 / 1 | 9 / 13 |
| r2e-gym-Qwen_Qwen3-32B__temp0 | 22.3% | 1.75 | 0.065 | 0 / 4 | 12 / 10 |
| r2e-gym-agentica-org__DeepSWE-preview | 34.4% | 1.29 | 0.300 | 0 / 0 | 15 / 13 |
| r2e-gym-agentica-org__DeepSWE-preview__temp0 | 19.2% | 1.74 | 0.095 | 0 / 2 | 6 / 11 |
| r2e-gym-mistral_devstral-2512 | 34.9% | 0.95 | 0.475 | 0 / 0 | 7 / 11 |
| r2e-gym-mistral_devstral-2512__temp0 | 35.4% | 1.21 | 0.355 | 0 / 0 | 3 / 3 |
| **Pooled** | | 1.17 (mean) | 0.150 | **4 / 13 of 2,400** | **94 / 103 of 24,000** |

- No setup's own share is above 2.5% on any of the four numbers. One is exactly at 2.5%: `nano-agent-mistral_devstral-2512__temp0` says gain in 5 of 200.
- With one setup left out, the pooled shares stay between 0.00% and 0.18% (says loss, 500 tasks), 0.36% and 0.59% (says gain, 500 tasks), 0.36% and 0.43% (says loss, 50 tasks) and 0.37% and 0.47% (says gain, 50 tasks).
- The wrong statements on 500 tasks are not spread evenly. The setup with the largest variance ratio (1.97) holds 9 of the 17. The two setups with ratios near 1.75 hold 6 more. The other nine setups, all with ratios under 1.3, hold 2 of 17 between them. That is the pattern a breach of the proof's first assumption would give. It also appears by chance with independent tasks, because the ratio and the wrong statements come from the same ten runs. The per-setup drift p-values are descriptive and are not corrected for being twelve tests.
- With each model left out in turn, C1 and C2 stay met and C3 stays unmet (blocked 5-point losses: 1,016, 1,111 and 917 of 1,600).

**Against shuffled data.** Each of 20 shuffled versions moves every task's ten outcomes between runs at random, which removes anything that moved whole runs together. On 500 tasks the real data has 17 wrong statements (both sides added). The 20 shuffled versions have between 0 and 74, and 10 of the 20 have at least 17. On 50 tasks the real data has 197; the shuffled versions have 130 to 332, and 13 of 20 have at least 197. The real data sits in the middle of what independent tasks give. The spread between shuffled versions is itself wide, because all 200 comparisons of a setup reuse ten runs. The four numbers for each shuffled version are in [gate-0/a/summary.json](gate-0/a/summary.json) under `same_by_version`.

**Other budgets.** At one, two and three runs per side the pooled shares on real data are all at or under 0.50% (table "Interval on same-agent comparisons" in [gate-0/a/tables.md](gate-0/a/tables.md)).

**Wide stakes** (secondary): 4 and 9 of 2,400; 48 and 49 of 24,000.

## C2 in detail: the interval on planted losses

Five runs per side, shipped stakes. A wrong statement is an interval that lies entirely above, or entirely below, the planted loss.

| Tasks | Planted loss | Says more than planted | Says less than planted | Median width (points) |
|---:|---:|---:|---:|---:|
| 500 | 2 | 10 of 2,400 (0.42%) | 12 of 2,400 (0.50%) | 5.5 |
| 500 | 5 | 12 of 2,400 (0.50%) | 8 of 2,400 (0.33%) | 6.0 |
| 500 | 10 | 5 of 1,800 (0.28%) | 6 of 1,800 (0.33%) | 7.0 |
| 50 | 2 | 99 of 24,000 (0.41%) | 125 of 24,000 (0.52%) | 15.0 |
| 50 | 5 | 102 of 24,000 (0.43%) | 108 of 24,000 (0.45%) | 15.5 |
| 50 | 10 | 53 of 18,800 (0.28%) | 81 of 18,800 (0.43%) | 17.0 |

- The 10-point loss has fewer comparisons because the registered rule skips a setup whose pass rate is under twice the loss. 29 combinations of setup and task set were skipped, all at 10 points: three setups on all 500 tasks, and 26 setup-and-subset combinations on 50 tasks.
- The planted loss came out as intended: the mean score drop on 500 tasks was 0.00, 2.00, 5.02 and 10.02 points.
- Wrong verdicts of the headline rule, which the registration bounds by these shares: it blocked 10 of 2,400 2-point losses (0.42%) and passed 8 of 2,400 5-point losses (0.33%) on 500 tasks; 99 of 24,000 (0.41%) and 108 of 24,000 (0.45%) on 50 tasks. It blocked 0 of 2,400 and 16 of 24,000 (0.07%) of an agent's own reruns.
- Per setup (descriptive): one share is above 2.5%. `nano-agent-Qwen_Qwen3-32B-temp0` says less than the planted 2-point loss in 6 of 200 comparisons on 500 tasks (3.0%). Three more sit exactly at 2.5% (5 of 200), in two setups. With 66 per-setup shares on 500 tasks, each from 200 dependent comparisons, one over the line is not evidence against the bound, and it is reported so it can be judged.

## C3 in detail: how often each gate decides (500 tasks, five runs per side)

B = BLOCK, P = PASS or ships, U = undecided. 2,400 comparisons per column.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U |
|---|---|---|---|
| Score dropped at all | 48.75% / 51.25% / 0% | 98.33% / 1.67% / 0% | 100% / 0% / 0% |
| Score dropped 2 points or more | 1.25% / 98.75% / 0% | 50.71% / 49.29% / 0% | 99.92% / 0.08% / 0% |
| Score dropped 5 points or more | 0% / 100% / 0% | 0% / 100% / 0% | 52.08% / 47.92% / 0% |
| Wilson 95% intervals do not overlap | 0% / 100% / 0% | 6.29% / 93.71% / 0% | 95.04% / 4.96% / 0% |
| Fisher exact test, one look | 0.04% / 99.96% / 0% | 33.17% / 66.83% / 0% | 99.62% / 0.38% / 0% |
| Exact paired sign test, one look | 3.29% / 96.71% / 0% | 66.12% / 33.88% / 0% | 99.92% / 0.08% / 0% |
| Paired sign test after every round | 8.62% / 91.38% / 0% | 73.46% / 26.54% / 0% | 99.96% / 0.04% / 0% |
| Two-margin paired test, one look (`tost`) | 0% / 100% / 0% | 2.88% / 92.46% / 4.67% | 92.00% / 2.88% / 5.12% |
| Same test after every round, uncorrected (`tost_peek`) | 0.08% / 99.92% / 0% | 7.33% / 90.54% / 2.12% | 90.50% / 6.83% / 2.67% |
| Same test, corrected for the looks (`tost_bonf`) | 0% / 99.96% / 0.04% | 1.71% / 84.67% / 13.62% | 83.46% / 1.71% / 14.83% |
| Two-margin t test on run scores (`run_t`) | 0% / 100% / 0% | 2.42% / 82.75% / 14.83% | 83.62% / 1.83% / 14.54% |
| ARCI as shipped, margin 10 (`arci_shipped`) | 0% / 100% / 0% | 0% / 100% / 0% | 0% / 95.00% / 5.00% |
| ARCI two-margin, 2 and 10 (`arci_2_10`) | 0% / 100% / 0% | 0.29% / 99.71% / 0% | 30.12% / 69.83% / 0.04% |
| **ARCI two-margin, 2 and 5, the headline rule (`arci_2_5`)** | 0% / 97.50% / 2.50% | 0.42% / 60.88% / 38.71% | **63.42%** / 0.33% / 36.25% |
| ARCI two-margin, 2 and 5, wide stakes (`arci_2_5_wide`) | 0% / 99.67% / 0.33% | 0.33% / 70.92% / 28.75% | 71.00% / 0.33% / 28.67% |

![Release gates on 500 tasks, five runs per side](gate-0/a/gates-500.svg)

How to read this, using the scoring fixed in the registration (a BLOCK is wrong when the true loss is 2 points or less; shipping is wrong when it is 5 points or more):

- **The headline rule was almost never wrong and often undecided.** It blocked 0.42% of 2-point losses and shipped 0.33% of 5-point losses. It left 36% of 5-point losses and 39% of 2-point losses undecided after five runs per side.
- **The classical two-margin tests were also rarely wrong, and decided more.** `tost` blocked 92.0% of 5-point losses with 2.88% wrong on each side. That is above 2.5% and inside the allowance of 4.5% that the registration set for these tests from simulation. `tost_bonf` (83.5%) and `run_t` (83.6%) were both under 2.5% wrong. All three need the number of looks fixed in advance. ARCI's interval does not, and it paid about 20 to 29 points of decisions for that here.
- **Looking after every round without correction breaks the classical test.** `tost_peek` was wrong on 7.33% of 2-point losses and 6.83% of 5-point losses. The sign test read after every round blocked 8.62% of unchanged agents.
- **A score threshold is a coin flip at its threshold.** The 2-point and 5-point thresholds blocked 50.7% and 52.1% of the losses planted at their own threshold. "Score dropped at all" blocked 48.75% of unchanged agents.
- **The wide stakes block 71.0%.** By the registered rule this is a secondary count and does not meet C3. It is a variant that is not in any release.
- **ARCI as released did what it claims and no more.** With its one 10-point margin it passed 95% of 5-point losses and was undecided on 99.4% of 10-point losses (the planted loss sits exactly on its margin).

Per setup, the headline rule blocked between 31.0% and 88.5% of 5-point losses (table "Per setup, five runs per side" in [gate-0/a/tables.md](gate-0/a/tables.md)). It did best on the two setups with the lowest pass rates and worst on the two `r2e-gym` devstral setups.

Percentages on this page are copied from `tables.md`, which the frozen `tables.py` printed. Where a share is an exact half of the last digit, it may be rounded down, so a row can sum to 99.99%.

## 50 tasks, five runs per side

24,000 comparisons per column (18,800 for a 10-point loss).

| Gate | Its own rerun: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|
| Score dropped at all | 46.30% / 53.70% / 0% | 96.32% / 3.68% / 0% | 99.96% / 0.04% / 0% |
| Score dropped 2 points or more | 23.54% / 76.46% / 0% | 88.52% / 11.48% / 0% | 99.82% / 0.18% / 0% |
| Score dropped 5 points or more | 2.91% / 97.09% / 0% | 49.66% / 50.34% / 0% | 95.98% / 4.02% / 0% |
| Wilson 95% intervals do not overlap | 0% / 100% / 0% | 2.59% / 97.41% / 0% | 39.78% / 60.22% / 0% |
| Fisher exact test, one look | 0.12% / 99.88% / 0% | 16.01% / 83.99% / 0% | 74.51% / 25.49% / 0% |
| Exact paired sign test, one look | 1.82% / 98.17% / 0% | 41.33% / 58.67% / 0% | 90.79% / 9.21% / 0% |
| Paired sign test after every round | 4.35% / 95.65% / 0% | 48.78% / 51.22% / 0% | 92.85% / 7.15% / 0% |
| `tost` | 0.30% / 51.53% / 48.17% | 15.81% / 2.46% / 81.73% | 72.14% / 0.02% / 27.84% |
| `tost_peek` | 1.85% / 61.62% / 36.52% | 26.16% / 7.95% / 65.89% | 78.93% / 0.53% / 20.54% |
| `tost_bonf` | 0.20% / 37.10% / 62.70% | 7.42% / 2.00% / 90.58% | 49.82% / 0.06% / 50.12% |
| `run_t` | 0.41% / 42.29% / 57.30% | 17.74% / 2.52% / 79.74% | 68.13% / 0.03% / 31.84% |
| `arci_shipped` | 0% / 82.01% / 17.99% | 0% / 18.46% / 81.54% | 0.28% / 0.43% / 99.29% |
| `arci_2_10` | 0.07% / 82.01% / 17.93% | 6.30% / 18.46% / 75.24% | 50.69% / 0.43% / 48.88% |
| **`arci_2_5`, the headline rule** | 0.07% / 23.58% / 76.35% | 6.30% / 0.45% / 93.25% | 50.69% / 0.01% / 49.30% |
| `arci_2_5_wide` | 0.02% / 17.14% / 82.84% | 3.60% / 0.24% / 96.16% | 41.94% / 0% / 58.06% |

![Release gates on 50 tasks, five runs per side](gate-0/a/gates-50.svg)

On a 50-task suite with five runs per side, the question "is this a loss of more than 2 points or less than 5?" mostly was not answered by any of the gates tested here that kept its error rate. Every gate that always decides either blocked more than 2.5% of unchanged agents or shipped more than half of the 5-point losses. The median interval is 15 points wide.

All budgets (1, 2, 3 and 5 runs per side), all fifteen gates and the forced-choice versions are in [gate-0/a/tables.md](gate-0/a/tables.md).

## C4 in detail: do tasks within a run move together?

For each setup, the variance of its ten run totals is divided by what independent tasks would give. The mean ratio over the 12 setups is 1.17. Of 199 shuffled versions, 29 had a pooled statistic at least as large as the real one, so p = (1 + 29)/200 = 0.15. No setup was left out. The registered test does not report that tasks within a run move together.

The ratios range from 0.50 to 1.97. One setup reaches p = 0.05 on its own and two more are under 0.10. With twelve uncorrected tests that is weak, and it is consistent with a small drift in some setups. The pooled test did not detect it, and this study cannot tell a small drift from none.

## Real changes between setups (descriptive)

There is no known right answer here, and the replay reuses the runs that define the reference. The table for all 48 ordered pairs, at each budget, is in [gate-0/a/tables.md](gate-0/a/tables.md). On 500 tasks with five runs per side:

- Where the loss over all ten runs was 4 points or more (16 of the 48 ordered pairs), the headline rule blocked all 200 comparisons in 14, blocked 196 of 200 in one (a loss of 5.96 points), and blocked 82 of 200 with 118 undecided in one (a loss of 4.00 points). It passed none of them.
- On the six pairs with a loss between 4 and 12 points, ARCI as released blocked 1 of 1,200 comparisons and otherwise passed or was undecided. For example on a loss of 11.02 points it was undecided in 200 of 200, and on a loss of 7.52 points it passed 39 and was undecided on 161.
- Where the two setups differ by under 2 points in either direction, the headline rule blocked none.
- 16 of the 48 pairs involve a directory whose label is disputed (see the registration). They are marked in the table.

## What the reports call the tasks that did not pass

Summed over the 120 runs: 19,098 resolved, 34,114 unresolved, 6,654 empty patches, 125 errors and 9 incomplete (59,991 submitted, 53,212 completed). The study counts every task that is not resolved as a fail.

## Predictions against outcomes

The orchestrator wrote these before any count. The maintainer gave none.

| Prediction | Outcome | Held |
|---|---|---|
| C1 holds (about two chances in three) | holds | yes |
| Each of C1's four shares between 0.2% and 2% | 0.17%, 0.54%, 0.39%, 0.43% | three of four; one is just under the range |
| C2 holds, each of twelve shares under 1.5% | largest 0.52% | yes |
| C3 more likely fails; headline rule blocks 55% to 75% | fails; 63.4% | yes |
| Wide stakes block about six points more | 71.0%, 7.6 points more | roughly |
| Mean variance ratio between 1.0 and 1.6; even odds on the drift test | 1.17; p = 0.15 | yes |
| `arci_shipped` passes at least 90% of 5-point losses on 500 tasks | 95.0% | yes |
| `tost`, `tost_bonf`, `run_t` each block more 5-point losses than `arci_2_5` | 92.0%, 83.5%, 83.6% against 63.4% | yes |
| `tost_peek` blocks more than 2.5% of 2-point losses, on 500 and on 50 tasks | 7.33%, 6.48% | yes |
| `sign_peek` blocks more than 2.5% of unchanged agents, on 500 and on 50 tasks | 8.62%, 4.35% | yes |
| If C4 reports nothing, the three classical tests stay under 4.5% on 2-point losses | 2.88%, 1.71%, 2.42% | yes |
| On 50 tasks, every always-deciding gate blocks over 2.5% of reruns or ships over 2.5% of 5-point losses | all seven do | yes |
| On 50 tasks, `arci_2_5` undecided on over half of reruns and over 85% of 5-point losses | 76.4%, 93.2% | yes |
| Median interval width 5 to 7 points on 500 tasks, 11 to 15 on 50 | 5.5 and 15.0 | yes |

The simulations on hand-made pass rates, run before the freeze, gave 63.7% to 68.6% for C3 and about 0.5% for the interval's wrong share. The real data gave 63.4% and 0.17% to 0.54%. So the pooled counts were close to what the independent-task simulations gave; 63.4% is just under the simulated range. This does not show that tasks are independent.

## What this means for ARCI

Stated as the orchestrator's reading, not as a registered result:

1. **The interval's bound was not exceeded on this data.** On these 12 setups its pooled wrong share stayed at or under 0.54% at every budget and both suite sizes, against a bound of 2.5%. Single setups reached 2.5%. This does not show that the independence assumption holds. It shows that on real reruns from one published campaign, the assumption did not fail by enough to break the bound.
2. **The interval is conservative, and that costs decisions.** Pooled, it was wrong about five times less often than it is allowed to be. On 5-point losses on 500 tasks, a classical paired test read once after five runs decided in about 95% of comparisons, and one corrected for five looks in about 85%. ARCI decided in about 64%.
3. **The usefulness bar was missed.** The two-margin rule with margins 2 and 5 blocked 63.4% of 5-point losses and left 36% undecided. The registered bar was 70%. The wide stakes reached 71.0%, which by the registered rule does not count.
4. **ARCI's advantage is narrower than "better statistics".** By its proof, and when the proof's assumptions hold, it is the only gate here that keeps its error rate when the number of looks is not fixed in advance. This count did not test that beyond five looks. Where a team fixes its number of runs up front, a corrected classical test decided more often on this evidence, and ARCI should say so.
5. **The released default margin of 10 points lets 5-point losses through.** It passed 95% of them. The two-margin rule passed 0.33%, with no change to the arithmetic.
6. **On small suites the tested gates rarely decide.** On 50 tasks, none of the gates that kept its error rate separated 2 points from 5 in five runs per side in most comparisons. More runs or wider margins are the likely remedy. This count did not test either.

## Limits

- **Dependent comparisons.** Each setup's 200 splits reuse ten runs. The spread between shuffled versions (0 to 74 wrong statements of 2,400) shows how much one set of ten runs moves the count.
- **One campaign.** All ten runs of a setup come from one team's campaign. Drift between weeks, providers or harness versions is not in this data, and it is where dependence between tasks is most likely.
- **Three open-weight models, two scaffolds, one benchmark.** Nothing here covers hosted models, other benchmarks or private suites.
- **Planted losses are synthetic.** Passes are flipped at random and evenly across tasks. A real regression may hit a few tasks hard.
- **One to five looks.** The proof covers any number of looks. This count checks up to five.
- **The classical rivals are constructions.** `wilson`, `fisher`, `tost` and the others are built from documented practice. They are not tests of any named product.
- **Errored trials count as fails.** How ARCI treats errored trials was not tested.
- **C1 holding is not proof of independence.** The registration's simulations show C1 would probably fail if run totals varied 1.7 times as much as independent tasks give, and would probably not fail at 1.2 times. The observed mean was 1.17.
- **The margins are a choice.** 2 and 5 points were chosen from earlier simulations on other data. Nothing here shows they are the right margins.
- **Two directory labels are disputed.** This does not affect any same-agent count. It affects 16 rows of the real-change table.

## How it was run

- Registration, proof, both programs, tests and simulations frozen by hash and pushed at commit `42ed92f` (9 December 2026, 13:27 UTC; [receipt](gate-0/RECEIPT.md)), before any outcome was read. [gate-0/HASHES.sha256](gate-0/HASHES.sha256) lists the hashes.
- The replay ([gate-0/gate0.py](gate-0/gate0.py)) ran once, without error. The recount ([gate-0/b/recount.py](gate-0/b/recount.py)) ran after it. Their outputs are in [gate-0/a/](gate-0/a/) and [gate-0/b/](gate-0/b/). The four files are equal byte for byte.
- SHA-256 of the outputs: `counts.jsonl` `e548d5b4…`, `runs.jsonl` `b8bff329…`, `shuffles.jsonl` `b9fd880b…`, `reports.jsonl` `38dd6fd5…`.
- [gate-0/tables.py](gate-0/tables.py) and [gate-0/chart.py](gate-0/chart.py), as frozen, made [gate-0/a/summary.json](gate-0/a/summary.json), [gate-0/a/tables.md](gate-0/a/tables.md) and the two charts.
- Nothing in the frozen files was changed after the freeze.

Data: © the dataset authors, CC-BY-4.0. Bjarnason, Silva and Monperrus, "On Randomness in Agentic Evals", arXiv 2602.07150; Hugging Face dataset `ASSERT-KTH/agentic-evals-artifacts`, revision `5db0c4b69382d160a313d7ceaded915398c63e13`.
