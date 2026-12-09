# Result, Gate-1: a stake scaled to the suite size

**On the 120 reruns of Gate-0, with five runs per side, a stake scaled to the suite size blocked 1,914 of 2,400 planted 5-point losses on 500 tasks (registered bar: 1,935; the released stakes blocked 1,522), and its 95% interval wrongly said an agent was worse than its own rerun in 8 of 2,400 comparisons and better in 9 of 2,400 (2.5% is 60 each). These records had been counted before with the released stakes. On fresh tau-bench reruns, 4 or 8 per setup, the same interval wrongly said worse in 8 and better in 5 of 800 comparisons of an agent against itself; the stakes there were 18/64 to 32/64, not the 7/64 used on 500 tasks.**

That is the sentence fixed in the registration, with the counts filled in.

**G1 met. G2 met. G3 not met. G4 met.** The registered question was whether the scaled stake decides more often while every wrong-statement share stays at or under 2.5%, and the registration fixed that the answer is yes only if all four are met. **So the registered answer is no.** The scaled stake missed the usefulness bar by 21 comparisons of 2,400 (79.75% against 80.6%).

## Read this first

- This is a count on records that other people published, not a new run. The rule for the count, both programs and the tests were pushed before any outcome was counted with the new stakes ([registration](PREREGISTRATION-gate-1.md), frozen at commit `83673ea`, pushed 9 December 2026, 18:25 UTC; [receipt](gate-1/RECEIPT.md)). The count ran once, after that. The orchestrator is an AI agent working for the maintainer.
- **The error bound held on every registered number (G1, G2).** The sixteen wrong-statement shares of the scaled stake were between 0.33% and 1.00%. The bound is 2.5%.
- **The scaled stake decided much more often than the released stakes, and still missed its bar (G3).** It blocked 79.75% of planted 5-point losses on 500 tasks. The released stakes blocked 63.42% on the same comparisons. That is 392 more of 2,400, or 16.3 points. The bar was 80.6%.
- **The miss was predicted.** The registration said the bar was probably too high for these records, guessed 1,905, and gave G3 a 30% chance. The count was 1,914.
- **Small suites were not harmed (G4).** On 50 tasks the scaled stake blocked 56.0% of 10-point losses, the released stakes 50.7%.
- **The usefulness result is on reused records.** Gate-0 had counted these 120 reruns with other stakes, and the orchestrator knew those results when it designed the scaled stake. The stake rule was chosen from simulations on hand-made pass rates, not from these records.
- **The fresh records are a weak test, and one setup in them deserves a second look.** Pooled, the tau-bench shares were 1.0% and 0.6%, and the registered reading is "no sign of a problem". But all 13 wrong statements came from one of the four setups. For that setup alone the shares were 4.0% and 2.5%, and at two runs per side 6.0% and 7.0%. See the part T section.
- **One rule in the selection was amended before the count.** The rule for choosing the headline first required every simulated wrong share to be at most 1.0%. No candidate passed, and neither did the released stakes. The orchestrator changed the line to 2.5% and went on, with the simulation results known. This is recorded in [gate-1/SELECTION.md](gate-1/SELECTION.md) and in the registration.
- Two programs counted separately. The second was written from the registrations and the proof pages, without the first program's code. Their two output files are equal byte for byte.

## Words used

- **ARCI**: the tool under test. It compares an old and a new version of an agent on the same tasks.
- **Run, round**: a run is one pass of an agent over the task list. A round pairs one old run with one new run. "Five runs per side" means five rounds, with a check after each.
- **Interval**: ARCI's statement "the loss is above `lo` and below `hi`". The proof ([gate-0/PROOF.md](gate-0/PROOF.md), [gate-1/PROOF-addendum.md](gate-1/PROOF-addendum.md)) bounds the chance that either side is wrong at 2.5% when its assumptions hold.
- **Wrong statement**: an interval that lies entirely above the true loss, or entirely below it.
- **Two-margin rule**: BLOCK when the interval says the loss is above 2 points, PASS when it says the loss is below 5 points, otherwise undecided.
- **Stake**: the fraction of its running score that the test bets on each pair of runs. The released stakes are 1/4 and 1/2 for every suite. The **scaled stake** is one stake that shrinks as the suite and the planned number of rounds grow: 24/64 for 50 tasks and five rounds, 7/64 for 500 tasks and five rounds.
- **Planted loss**: a loss made on purpose, by turning a random share of the new side's passes into fails.
- **Part K**: the 120 SWE-bench Verified reruns of Gate-0 (12 setups, 10 runs each, 500 tasks). **Part T**: tau-bench reruns published by its authors (4 setups, 4 or 8 runs each, 50 or 115 tasks).

## The four criteria

Part K, five runs per side, scaled stake (`scaled_1`).

| Criterion | Registered bar | Observed | Met |
|---|---|---|---|
| G1, interval on an agent against itself | each of four shares at most 2.5% | 8 and 9 of 2,400 (0.33%, 0.38%); 141 and 132 of 24,000 (0.59%, 0.55%) | yes |
| G2, interval on planted losses | each of twelve shares at most 2.5% | largest 18 of 1,800 (1.00%) | yes |
| G3, usefulness on 500 tasks | blocks at least 1,935 of 2,400 planted 5-point losses | 1,914 of 2,400 (79.75%) | **no** |
| G4, no harm on 50 tasks | blocks 10-point losses at least as often as the released stakes, minus 3 points | 10,525 of 18,800 (55.98%) against 9,530 (50.69%) | yes |

In G1 the first number of each pair is "says worse" and the second "says better". Both are wrong for an agent against its own rerun.

## G3 in detail: how often each rule decides (500 tasks, five runs per side)

Share of comparisons that end in BLOCK / PASS / undecided. 2,400 comparisons per column, 1,800 for the 10-point loss (three setups pass too rarely to plant it).

| Rule | Its own rerun | 2-point loss | 5-point loss | 10-point loss |
|---|---|---|---|---|
| ARCI, released stakes (1/4, 1/2) | 0.00 / 97.50 / 2.50 | 0.42 / 60.88 / 38.71 | **63.42** / 0.33 / 36.25 | 100 / 0 / 0 |
| ARCI, wide stakes (Gate-0's variant) | 0.00 / 99.67 / 0.33 | 0.33 / 70.92 / 28.75 | **71.00** / 0.33 / 28.67 | 100 / 0 / 0 |
| **ARCI, scaled stake (the headline)** | 0.00 / 99.92 / 0.08 | 0.42 / 81.04 / 18.54 | **79.75** / 0.79 / 19.46 | 100 / 0 / 0 |
| ARCI, two scaled stakes | 0.00 / 99.83 / 0.17 | 0.54 / 79.62 / 19.83 | **80.08** / 0.96 / 18.96 | 100 / 0 / 0 |
| ARCI, three scaled stakes | 0.00 / 99.83 / 0.17 | 0.42 / 78.54 / 21.04 | **77.83** / 0.83 / 21.33 | 100 / 0 / 0 |
| Paired test, one look | 0.00 / 100 / 0.00 | 2.88 / 92.46 / 4.67 | **92.00** / 2.88 / 5.12 | 100 / 0 / 0 |
| Paired test after every round, corrected | 0.00 / 99.96 / 0.04 | 1.71 / 84.67 / 13.62 | **83.46** / 1.71 / 14.83 | 100 / 0 / 0 |
| t test on run scores, one look | 0.00 / 100 / 0.00 | 2.42 / 82.75 / 14.83 | **83.62** / 1.83 / 14.54 | 100 / 0 / 0 |

- The scaled stake closed most of the gap to the corrected paired test: 79.75% against 83.46%, where the released stakes had 63.42%.
- A 2-point loss is inside the "do not block" margin. The scaled stake passed 81.04% of them and blocked 0.42%. The paired tests blocked 1.71% to 2.88%.
- The scaled stake was undecided on 0.08% of unchanged agents. The released stakes were undecided on 2.50%.
- The registration's check holds: for the released and wide stakes and the three classical tests, all 1,996 part K rows equal Gate-0's published counts ([gate-1/check_gate0.py](gate-1/check_gate0.py)).

Per setup, the scaled stake blocked between 129 and 188 of 200 planted 5-point losses (64.5% to 94.0%). The two lowest are the same scaffold and model at two temperature settings. No setup had a class A share above 2.5% on 500 tasks or on 50 tasks.

## 50 tasks, five runs per side

| Rule | Its own rerun | 2-point loss | 5-point loss | 10-point loss |
|---|---|---|---|---|
| ARCI, released stakes | 0.07 / 23.58 / 76.35 | 0.41 / 6.69 / 92.90 | 6.30 / 0.45 / 93.25 | **50.69** / 0.01 / 49.30 |
| ARCI, wide stakes | 0.02 / 17.14 / 82.84 | 0.17 / 4.15 / 95.68 | 3.60 / 0.24 / 96.16 | **41.94** / 0.00 / 58.06 |
| **ARCI, scaled stake** | 0.09 / 27.12 / 72.80 | 0.47 / 8.21 / 91.32 | 7.06 / 0.58 / 92.35 | **55.98** / 0.01 / 44.01 |
| Paired test after every round, corrected | 0.20 / 37.10 / 62.70 | 1.00 / 14.82 / 84.18 | 7.42 / 2.00 / 90.58 | **49.82** / 0.06 / 50.12 |

- On 50 tasks the scaled stake is 24/64, close to the released ones, so the gain is small: 5.3 points on 10-point losses.
- It is still undecided on 72.8% of unchanged agents. A 50-task suite with five runs per side cannot settle a 2-or-5-point question with any careful rule. That finding of Gate-0 stands.
- The wide stakes, which looked better on 500 tasks in Gate-0, are worse than the released ones here (41.94% against 50.69%) and fail G4. One fixed set of stakes does not suit both sizes. A stake tied to the suite size does.

## Part T: fresh tau-bench reruns

Each setup at its largest budget (two runs per side with 4 trials, four with 8), 200 comparisons each. An agent against its own reruns.

| Setup | Tasks | Runs | Scaled stake | Says worse / says better | Released stakes: says worse / says better |
|---|---|---|---|---|---|
| gpt-4o-airline | 50 | 4 | 32/64 | 0 / 0 of 200 | 0 / 0 of 200 |
| gpt-4o-retail | 115 | 4 | 25/64 | 0 / 0 of 200 | 0 / 0 of 200 |
| sonnet-35-new-airline | 50 | 8 | 27/64 | 0 / 0 of 200 | 0 / 0 of 200 |
| sonnet-35-new-retail | 115 | 8 | 18/64 | 8 / 5 of 200 | 4 / 6 of 200 |
| **Pooled** | | | | **8 / 5 of 800 (1.0%, 0.6%)** | 4 / 6 of 800 (0.5%, 0.8%) |

The setup names are the upstream file names.

- **Registered reading:** the larger pooled share is 8 of 800, which is at or under 2.5%, so the reading is "no sign of a problem". The registration says this is not a proof.
- **Three of the four setups say nothing.** On them every interval at the largest budget still contained zero, and almost every gate verdict was "undecided". With 50 tasks, or with two runs per side, there is too little data for the interval to exclude anything.
- **All 13 wrong statements are in one setup.** For `sonnet-35-new-retail` alone the shares are 4.0% and 2.5% at four runs per side. At two runs per side they are 6.0% and 7.0% for the scaled stake (12 and 14 of 200) and 4.5% and 5.5% for the released stakes (9 and 11 of 200). At three: 3.5% and 2.5%.
- **How to weigh that.** The 200 comparisons of a setup reuse the same 8 runs, so they are far from 200 independent trials. In 200 simulated setups of this shape with every assumption true, 20 had a larger share of 8 or more of 200 at four runs per side, and 6 had 14 or more at two runs per side. So the registered number (four runs) is ordinary, and the two-run number is unusual but was found by looking across budgets after the count. This setup's eight run totals are 84, 81, 81, 79, 81, 70, 86 and 75 of 115.
- **What part T does not test.** The stakes here are 18/64 to 32/64. The 7/64 stake of the 500-task headline appears nowhere on fresh records.

The per-setup look is descriptive. It was registered as a secondary count, without a bar.

## Planted losses on part T

Pooled over the four setups at the largest budget, the scaled stake's wrong shares on planted losses of 2, 5 and 10 points were between 4 and 8 of 800 (0.5% to 1.0%). No loss was skipped.

## Predictions against outcomes

| Prediction (orchestrator, before the count) | Outcome | Right |
|---|---|---|
| G1 holds; four shares between 0.2% and 1.5% | 0.33%, 0.38%, 0.59%, 0.55% | yes |
| G2 holds; largest share under 2% | 1.00% | yes |
| G3: 1,850 to 1,960, best guess 1,905, misses the bar; chance met 30% | 1,914; missed | yes |
| G4 holds, within 3 points of the released stakes on either side | held; 5.3 points ahead | half: held, but further ahead than said |
| 14 to 18 points more 5-point losses blocked than the released stakes; under the corrected paired test | 16.3 points; 79.75% against 83.46% | yes |
| Part T pooled larger share at or under 2.5% (chance 85%) | 1.0% | yes |
| Two and three scaled stakes within 2 points of one | +0.3 and −1.9 points | yes |

The maintainer gave no prediction.

## What this means for ARCI

- **A stake scaled to the suite size is the better default for a two-margin rule.** On the only 500-task records available it raised the block rate on 5-point losses from 63% to 80%, cut the undecided share on unchanged agents from 2.5% to 0.1%, and did not lose on 50 tasks. The wrong-statement shares stayed under 1%.
- **It did not meet the bar that was registered for it**, and it is still below the corrected classical test by 3.7 points. A method that stays valid at any number of looks pays for that.
- **Nothing here is in a release.** ARCI 3.7.0 has one margin and fixed stakes, and its stakes are pinned by its rule format. Shipping a two-margin rule with a scaled stake would be a new rule format and a separate decision.
- **The evidence for the error bound on fresh data is thin.** One tau-bench setup produced all the wrong statements. More reruns of more setups, on suites of a few hundred tasks, are what would settle it.

## Limits

- **G3 is judged on reused records.** The same 120 reruns, the same splits and the same planted losses as Gate-0. The gain over the released stakes is a paired comparison on those records, not a fresh estimate.
- **The 2,400 comparisons are 12 groups of dependent comparisons**, not 2,400 independent trials. The miss of 21 is well inside the spread between simulated studies (1,895 to 2,050).
- **The bar came from a simulation that the real records were known to run below.** The registration says so and kept the bar.
- **The stake rule rests on a guessed flip share of 1/5** and was the best of three candidates in one simulation. The selection rule was amended once, as said above.
- **Part T is small.** Four setups, 4 or 8 runs, 50 and 115 tasks, one benchmark with a simulated user.
- **Planted losses are not real regressions.** They remove passes at random. A real regression can be concentrated on a few tasks.
- **Three open-weight models and two hosted ones, two benchmarks.** Nothing here says which model or agent is better.
- **A changed suite size changes the stake.** Running a subset of a suite, or choosing the number of rounds after looking, is outside the proof.

## How it was run

- Registration: [PREREGISTRATION-gate-1.md](PREREGISTRATION-gate-1.md). Hash list: [gate-1/HASHES.sha256](gate-1/HASHES.sha256). Receipt and the two changes after the freeze: [gate-1/RECEIPT.md](gate-1/RECEIPT.md).
- Programs: [gate-1/gate1.py](gate-1/gate1.py) with [gate-1/core.py](gate-1/core.py); independent recount [gate-1/b/recount.py](gate-1/b/recount.py); tables [gate-1/tables.py](gate-1/tables.py).
- Outputs: [gate-1/a/counts.jsonl](gate-1/a/counts.jsonl), [gate-1/a/runs.jsonl](gate-1/a/runs.jsonl), equal byte for byte to the files in `gate-1/b/`. Every number on this page is in [gate-1/a/summary.json](gate-1/a/summary.json) or [gate-1/a/tables.md](gate-1/a/tables.md), except the simulated comparison for one setup, which is computed from [gate-1/sim/tau-shape.json](gate-1/sim/tau-shape.json).
- One display error in `tables.py` was fixed after the freeze. It changed no criterion and no number on this page that comes from `summary.json`. The table as the frozen program wrote it is kept as [gate-1/a/tables-as-frozen.md](gate-1/a/tables-as-frozen.md).
- Data: part K © the dataset authors, CC-BY-4.0 (Bjarnason, Silva and Monperrus, "On Randomness in Agentic Evals", arXiv 2602.07150); part T © Sierra, MIT (Yao, Shinn, Razavi and Narasimhan, "τ-bench", arXiv 2406.12045).
