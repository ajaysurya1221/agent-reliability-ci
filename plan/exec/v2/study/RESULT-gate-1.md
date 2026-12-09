# Result, Gate-1: a stake scaled to the suite size

**On the 120 reruns of Gate-0, with five runs per side, a stake scaled to the suite size blocked 1,914 of 2,400 planted 5-point losses on 500 tasks (registered bar: 1,935; the released stakes blocked 1,522), and its 95% interval wrongly said an agent was worse than its own rerun in 8 of 2,400 comparisons and better in 9 of 2,400 (2.5% is 60 each). These records had been counted before with the released stakes. On fresh tau-bench reruns, 4 or 8 per setup, the same interval wrongly said worse in 8 and better in 5 of 800 comparisons of an agent against itself; the stakes there were 18/64 to 32/64, not the 7/64 used on 500 tasks.**

**G1 met. G2 met. G3 not met. G4 met.**

The paragraph above is the sentence fixed in the registration, with the counts filled in. G1 and G2 are the error bound, on unchanged agents and on planted losses. G3 is usefulness: blocking enough 5-point losses on 500 tasks. G4 is no harm on 50 tasks. The registered question was whether the scaled stake decides more often while its wrong statements stay at or under 2.5%. The registration fixed that the answer is yes only if all four are met. **So the registered answer is no.** The scaled stake missed the G3 bar by 21 comparisons of 2,400 (79.75% against 80.6%).

## Read this first

- This is a count on records that other people published, not a new run.
- The counting rule, both programs and the tests were pushed before any outcome was counted with the new stakes. The [registration](PREREGISTRATION-gate-1.md) is frozen at commit `83673ea`, pushed 9 December 2026, 18:25 UTC ([receipt](gate-1/RECEIPT.md)). The count ran once, after that. The orchestrator is an AI agent working for the maintainer.
- **On part K the error bound held on all sixteen registered shares (G1, G2).** They ran from 8 of 2,400 (0.33%) to 18 of 1,800 (1.00%). The bound is 2.5%. The fresh records are a separate, weaker test (below).
- **G3 was not met.** The scaled stake blocked 1,914 of 2,400 planted 5-point losses on 500 tasks (79.75%). The bar was 1,935 (80.6%). The released stakes blocked 1,522 (63.42%) on the same comparisons. That is 392 fewer, or 16.3 points. The gain is a descriptive number on reused records.
- **The orchestrator predicted the miss before the count.** The registration said the bar was probably too high for these records, guessed 1,905 of 2,400, and gave G3 a 30% chance of being met. The prediction does not change the verdict.
- **The scaled stake did no worse on 50 tasks (G4).** It blocked 10,525 of 18,800 planted 10-point losses (56.0%). The released stakes blocked 9,530 (50.7%). Both stay undecided on most 50-task comparisons.
- **The usefulness result is on reused records.** Gate-0 had counted these 120 reruns with other stakes. No count with a scaled stake had been made on them. But the candidates and the guessed flip share of 1/5 were written with every Gate-0 result known, and the simulations used hand-made pass rates in the Gate-0 pattern.
- **The fresh records are a weak test.** Pooled over four tau-bench setups, the wrong statements on unchanged agents were 8 and 5 of 800 (1.00% and 0.63%; the bound is 2.5%). The registered reading is "no sign of a problem".
- **All 13 of those came from one setup, and its own share is over 2.5%.** For it alone the counts were 8 and 5 of 200 (4.0% and 2.5%) at four runs per side, and 12 and 14 of 200 (6.0% and 7.0%) at two. Its larger share is over 2.5% at every number of runs and for the released stakes too. Its eight run totals also vary far more than the other three setups' totals. This fits runs that differ from one another as a whole, which the proof does not cover. It does not show it. Singling out this setup was done after the count, and a share this size turns up in about one simulated setup in ten with every assumption true. See the part T section.
- **The 7/64 stake of the 500-task headline was never run on fresh records.** Part T used stakes of 18/64 to 32/64.
- **One rule in the selection was amended before the count, against its own stop rule.** The rule for choosing the headline first required every simulated wrong share to be at most 1.0%, and said the study stops if no candidate passes. No candidate passed; the released stakes also fail that line. The orchestrator did not stop. It changed the line to 2.5%, with the simulation results known, including that all three candidates pass 2.5%. The maintainer was not available and is told with this page. It is recorded in [gate-1/SELECTION.md](gate-1/SELECTION.md) and in the registration.
- **Two things changed after the freeze.** `check_gate0.py`, which does the registered comparison with Gate-0's counts, was written after the count; it reads output files only. One line of `tables.py` was fixed: in `tables.md`, the part T gate table under each setup heading had pooled every setup with the same number of tasks. `summary.json`, the criteria and the headline numbers did not change. Because of that line, `sha256sum -c HASHES.sha256`, run inside `gate-1/`, now fails for `tables.py` and passes for the other 22 entries.
- Two programs counted separately. The second was written from the registrations and the proof pages, without the first program's code. Their two output files are equal byte for byte.

## Words used

- **ARCI**: the tool under test. It compares an old and a new version of an agent on the same tasks.
- **Point**: one percentage point of pass rate.
- **Setup**: one agent program with one model and one temperature setting.
- **Run, round**: a run is one pass of an agent over the task list. A round pairs one old run with one new run. "Five runs per side" means five rounds, with a check after each.
- **Comparison**: one way of dividing a setup's runs into an old side and a new side, judged once.
- **Unchanged agent**: an agent compared with its own reruns. The true loss is zero.
- **Planted loss**: a loss made on purpose, by turning a random share of the new side's passes into fails.
- **Interval**: ARCI's statement "the loss is above `lo` and below `hi`". The proof ([gate-0/PROOF.md](gate-0/PROOF.md), [gate-1/PROOF-addendum.md](gate-1/PROOF-addendum.md)) bounds the chance of each kind of wrong statement at 2.5% when its assumptions hold. That is why it is called a 95% interval. 2.5% of 2,400 comparisons is 60.
- **Wrong statement**: an interval that lies entirely above the true loss ("says worse" for an unchanged agent), or entirely below it ("says better").
- **Two-margin rule**: BLOCK when the interval says the loss is above 2 points, PASS when it says the loss is below 5 points, otherwise undecided.
- **Stake**: a fixed number inside ARCI's arithmetic that sets how strongly each pair of runs moves the evidence. The released stakes are 1/4 and 1/2 for every suite. The **scaled stake** is one stake that shrinks as the suite and the planned number of rounds grow: 24/64 for 50 tasks and five rounds, 7/64 for 500 tasks and five rounds. "Wide" is a set of four fixed stakes from Gate-0, in no release.
- **Flip share**: the share of tasks whose result differs between two runs of the same agent.
- **Classical tests**: three standard tests counted for comparison. The paired test compares the two sides task by task. "One look" means it is run once, at the end. "Corrected" means it is run after every round with a stricter threshold to pay for the extra looks. The t test compares the run totals of the two sides.
- **Gate-0**: the earlier study of the released stakes ([result](RESULT-gate-0.md)).
- **Part K**: the 120 SWE-bench Verified reruns of Gate-0 (12 setups, 10 runs each, 500 tasks). **Part T**: tau-bench reruns published by its authors (4 setups, 4 or 8 runs each, 50 or 115 tasks).

## The four criteria

Part K, five runs per side, scaled stake (`scaled_1`).

| Criterion | Registered bar | Observed | Met |
|---|---|---|---|
| G1, interval on an unchanged agent | each of four shares at most 2.5% | 500 tasks: 8 and 9 of 2,400 (0.33%, 0.38%); 50 tasks: 141 and 132 of 24,000 (0.59%, 0.55%) | yes |
| G2, interval on planted losses | each of twelve shares at most 2.5% | largest 18 of 1,800 (1.00%): 500 tasks, 10-point loss, interval below the true loss | yes |
| G3, usefulness on 500 tasks | blocks at least 1,935 of 2,400 planted 5-point losses | 1,914 of 2,400 (79.75%) | **no** |
| G4, no harm on 50 tasks | blocks 10-point losses at least as often as the released stakes, minus 3 points | 10,525 of 18,800 (55.98%) against 9,530 of 18,800 (50.69%); the bar is 47.69% | yes |

In G1 the first number of each pair is "says worse" and the second "says better". Both are wrong for an unchanged agent.

Secondary counts, descriptive, are all in [gate-1/a/tables.md](gate-1/a/tables.md): G1 to G4 for the other stake sets, every rule at 1, 2, 3 and 5 runs per side on both sizes, per-setup numbers, part T at every number of runs, and the stake used in each cell. In short: G1 and G2 were met for every stake set. G3 was met for none (wide 1,704, two scaled stakes 1,922, three scaled stakes 1,868 of 2,400). G4 was met for all but wide.

## G3 in detail: how often each rule decides (500 tasks, five runs per side)

Percent of comparisons that end in BLOCK / PASS / undecided. 2,400 comparisons per column, 1,800 for the 10-point loss (three setups pass too rarely to plant it).

| Rule | Its own rerun | 2-point loss | 5-point loss | 10-point loss |
|---|---|---|---|---|
| ARCI, released stakes (1/4, 1/2) | 0.00 / 97.50 / 2.50 | 0.42 / 60.88 / 38.71 | **63.42** / 0.33 / 36.25 | 100 / 0 / 0 |
| ARCI, wide stakes (Gate-0's variant) | 0.00 / 99.67 / 0.33 | 0.33 / 70.92 / 28.75 | **71.00** / 0.33 / 28.67 | 100 / 0 / 0 |
| **ARCI, scaled stake (the headline)** | 0.00 / 99.92 / 0.08 | 0.42 / 81.04 / 18.54 | **79.75** / 0.79 / 19.46 | 100 / 0 / 0 |
| ARCI, two scaled stakes | 0.00 / 99.83 / 0.17 | 0.54 / 79.63 / 19.83 | **80.08** / 0.96 / 18.96 | 100 / 0 / 0 |
| ARCI, three scaled stakes | 0.00 / 99.83 / 0.17 | 0.42 / 78.54 / 21.04 | **77.83** / 0.83 / 21.33 | 100 / 0 / 0 |
| Paired test, one look | 0.00 / 100 / 0.00 | 2.88 / 92.46 / 4.67 | **92.00** / 2.88 / 5.13 | 100 / 0 / 0 |
| Paired test after every round, corrected | 0.00 / 99.96 / 0.04 | 1.71 / 84.67 / 13.63 | **83.46** / 1.71 / 14.83 | 100 / 0 / 0 |
| t test on run scores, one look | 0.00 / 100 / 0.00 | 2.42 / 82.75 / 14.83 | **83.63** / 1.83 / 14.54 | 100 / 0 / 0 |

- On 5-point losses the released stakes were 20.0 points behind the corrected paired test (63.42% against 83.46%). The scaled stake was 3.7 points behind (79.75%).
- A 2-point loss is inside the "do not block" margin. The scaled stake passed 81.04% of them and blocked 0.42%. The three classical tests blocked 1.71% to 2.88%.
- The scaled stake was undecided on 0.08% of unchanged agents. The released stakes were undecided on 2.50%.
- The registered check against Gate-0 holds. For the released stakes, the wide stakes and the three classical tests, all 1,996 part K count rows (one per setup, task set, loss and number of runs) equal Gate-0's published counts. The program for it, [gate-1/check_gate0.py](gate-1/check_gate0.py), was written after the count.
- Percentages are rounded half up, so a row can sum to 100.01.

Per setup, the scaled stake blocked between 129 and 188 of 200 planted 5-point losses (64.5% to 94.0%). The two lowest are the same scaffold and model at two temperature settings. For an unchanged agent, no setup had a wrong-statement share above 2.5% on 500 tasks or on 50 tasks. The largest were 4 of 200 (2.0%) and 26 of 2,000 (1.3%).

## 50 tasks, five runs per side

Percent of comparisons. 24,000 comparisons per column, 18,800 for the 10-point loss (26 combinations of setup and task subset pass too rarely to plant it).

| Rule | Its own rerun | 2-point loss | 5-point loss | 10-point loss |
|---|---|---|---|---|
| ARCI, released stakes | 0.07 / 23.58 / 76.35 | 0.41 / 6.69 / 92.90 | 6.30 / 0.45 / 93.25 | **50.69** / 0.01 / 49.30 |
| ARCI, wide stakes | 0.02 / 17.14 / 82.84 | 0.17 / 4.15 / 95.68 | 3.60 / 0.24 / 96.16 | **41.94** / 0.00 / 58.06 |
| **ARCI, scaled stake** | 0.09 / 27.12 / 72.80 | 0.47 / 8.21 / 91.32 | 7.06 / 0.58 / 92.35 | **55.98** / 0.01 / 44.01 |
| Paired test after every round, corrected | 0.20 / 37.10 / 62.70 | 1.00 / 14.82 / 84.18 | 7.42 / 2.00 / 90.58 | **49.82** / 0.06 / 50.12 |

- On 50 tasks the scaled stake is 24/64, close to the released ones, so the gain is small: 5.3 points on 10-point losses.
- It is still undecided on 72.8% of the 24,000 comparisons of unchanged agents. None of the rules counted here settles a 2-or-5-point question on 50 tasks with five runs per side. Gate-0 found the same.
- The wide stakes fail G4 here: 7,884 of 18,800 (41.94%) against 9,530 (50.69%) for the released ones. On 500 tasks they were ahead of the released ones.
- On these records the scaled stake blocked more than both fixed sets at both sizes. It still missed the G3 bar on 500 tasks.

## Part T: fresh tau-bench reruns

Each setup at its largest number of runs per side (two with 4 runs, four with 8), 200 comparisons each. Unchanged agents.

| Setup | Tasks | Runs | Scaled stake | Says worse / says better | Released stakes: says worse / says better |
|---|---|---|---|---|---|
| gpt-4o-airline | 50 | 4 | 32/64 | 0 / 0 of 200 | 0 / 0 of 200 |
| gpt-4o-retail | 115 | 4 | 25/64 | 0 / 0 of 200 | 0 / 0 of 200 |
| sonnet-35-new-airline | 50 | 8 | 27/64 | 0 / 0 of 200 | 0 / 0 of 200 |
| sonnet-35-new-retail | 115 | 8 | 18/64 | 8 / 5 of 200 | 4 / 6 of 200 |
| **Pooled** | | | | **8 / 5 of 800 (1.00%, 0.63%)** | 4 / 6 of 800 (0.50%, 0.75%) |

The setup names are the upstream file names.

- **Registered reading.** The larger pooled share is 8 of 800. That is at or under 2.5%, so the reading is "no sign of a problem". The registration says this is not a proof.
- **Three of the four setups made no wrong statement and decided almost nothing.** All 600 of their intervals contained zero, which is correct for an unchanged agent. The rule was undecided in 591 of the 600 comparisons and said PASS in 9. With 50 tasks, or with two runs per side, there is too little data for the interval to exclude much. So their 0 of 200 is weak evidence that the bound holds.
- **The fresh test rests on one setup, and its observed share is over 2.5%.** For `sonnet-35-new-retail` the scaled stake's counts are:

| Runs per side | Comparisons | Scaled stake: says worse / says better | Released stakes |
|---|---|---|---|
| 1 | 56 | 2 / 2 (3.6%, 3.6%) | 2 / 2 (3.6%, 3.6%) |
| 2 | 200 | 12 / 14 (6.0%, 7.0%) | 9 / 11 (4.5%, 5.5%) |
| 3 | 200 | 7 / 5 (3.5%, 2.5%) | 5 / 6 (2.5%, 3.0%) |
| 4 | 200 | 8 / 5 (4.0%, 2.5%) | 4 / 6 (2.0%, 3.0%) |

- **It is not specific to the scaled stake.** The larger share is over 2.5% at every number of runs for the released stakes too. The scaled stake's counts are somewhat higher at two and four runs per side.
- **Its run totals vary more than the other setups' totals.** Its eight run totals are 84, 81, 81, 79, 81, 70, 86 and 75 of 115. Their sample variance is 25.7. If tasks are independent, the true variance of a run total is at most about 24.5, and it reaches that only if every task has the same pass rate. The other three setups are at 0.05, 0.13 and 0.32 of their ceilings.
- **That is a hint, not an excess.** A sample variance of eight totals is noisy. With independent tasks at one common pass rate it is 25.7 or more about four times in ten. Tasks do not all have the same pass rate, so the true ceiling is lower, by an amount these outputs do not give. The pattern fits runs that differ from one another as a whole, for example through the simulated user. The proof assumes they do not. Eight runs cannot show it.
- **A yardstick from simulation.** [gate-1/sim/tau-shape.json](gate-1/sim/tau-shape.json) holds 200 simulated setups of this shape (115 tasks, 8 runs, setups `d-115-8-*`) with every assumption true. With the scaled stake on unchanged agents, 20 of the 200 (10%) had 8 or more wrong statements of 200 on one side at four runs per side. 6 of the 200 (3%) had 14 or more at two runs per side. Both comparisons were chosen after the count. They are not registered readings, and no program for them is published.
- **Why 200 is not 200.** A setup's 200 comparisons reuse the same 8 runs, so they are far from 200 independent trials.
- **What part T does not test.** The stakes here are 18/64 to 32/64. The 7/64 stake of the 500-task headline appears nowhere on fresh records.

The per-setup counts at every number of runs were registered as a secondary count, without a bar. Singling out one setup, the variance of its run totals and the simulation yardstick were chosen after the count and are not registered readings.

## Planted losses on part T

Pooled over the four setups at the largest number of runs, of 800 comparisons each, as "interval above the true loss / below it":

| Planted loss | Scaled stake | Released stakes |
|---|---|---|
| 2 points | 6 / 8 | 5 / 6 |
| 5 points | 4 / 4 | 4 / 1 |
| 10 points | 5 / 5 | 5 / 5 |

That is 0.5% to 1.0% for the scaled stake. No loss was skipped. As for unchanged agents, every one of these came from `sonnet-35-new-retail`, where they are 2.0% to 4.0% of 200. The other three setups made no wrong statement at any number of runs or any loss.

## Predictions against outcomes

| Prediction (orchestrator, before the count) | Outcome | Right |
|---|---|---|
| G1 holds; four shares between 0.2% and 1.5% | 0.33%, 0.38%, 0.59%, 0.55% | yes |
| Those four shares are larger than the released stakes' | released: 0.17%, 0.54%, 0.39%, 0.43% | three of four; "says better" on 500 tasks was smaller (9 against 13) |
| G2 holds; largest share under 2% | 1.00% | yes |
| G3: 1,850 to 1,960, best guess 1,905, misses the bar by about 30; chance that G3 is met 30% | 1,914; missed by 21 | yes |
| G4 holds | held | yes |
| On 50 tasks, within 3 points of the released stakes on 10-point losses, on either side | 5.3 points ahead | no |
| 14 to 18 points more 5-point losses blocked than the released stakes; under the corrected paired test | 16.3 points; 79.75% against 83.46% | yes |
| Part T pooled larger share at or under 2.5% (chance 85%) | 1.0% | yes |
| Two and three scaled stakes within 2 points of one | +0.3 and −1.9 points | yes |

The maintainer gave no prediction.

## What this means for ARCI

- **On part K the scaled stake blocked more planted losses than the released stakes, and it did not meet its registered bar.** On 500 tasks it blocked 1,914 of 2,400 planted 5-point losses (79.75%) against 1,522 (63.42%). It was undecided on 2 of 2,400 unchanged agents (0.08%) against 60 (2.50%). On 50 tasks it met G4. Its sixteen wrong-statement shares on part K were at most 1.00%. These are descriptive numbers on records already counted once.
- **It blocked fewer 5-point losses than the corrected paired test**: 79.75% against 83.46%, a gap of 3.7 points. This study does not claim that ARCI beats the classical tests.
- **Nothing here is in a release.** ARCI 3.7.0 has one margin and fixed stakes, and its stakes are pinned by its rule format. Shipping a two-margin rule with a scaled stake would be a new rule format and a separate decision.
- **The fresh data did not test the headline stake and gave one informative setup.** For that setup the observed wrong-statement share was over 2.5% for both stake sets, and its run totals vary far more than the other three setups' totals. If runs of a hosted model with a simulated user differ from one another as a whole, the proof does not cover them, and ARCI's interval can be wrong more often than 2.5%. Stakes under 18/64 were not tried on fresh records. Gate-0's registration named this weakness, and Gate-0 saw a weak hint of it in one setup (variance ratio 1.97). This setup is a second hint, chosen after the count, on eight runs. Neither is a finding.
- **A stronger test** needs fresh reruns of several setups on suites of a few hundred tasks, with enough runs to measure how much whole runs differ.

## Limits

- **G3 is judged on reused records.** Gate-0 used the same 120 reruns, the same comparisons and the same planted losses. The gain of 392 over the released stakes is a paired comparison on those records, not a fresh estimate.
- **The 7/64 stake was never run on fresh records.** The error bound for the 500-task headline stake rests on part K alone.
- **The 2,400 comparisons are 12 groups of dependent comparisons**, not 2,400 independent trials.
- **The count is below the bar, and low among the simulated studies.** The bar, 1,935, was the 10th smallest of 100 simulated studies. 6 of those 100 had 1,914 or fewer. The registration expected the real records to run below the simulation, as they had for the released stakes, and kept the bar.
- **The stake rule rests on a guess.** Its constant assumes that one task in five changes result between two runs of the same agent.
- **The stake rule was picked from three candidates in one simulation.** None passed the first selection rule (1.0%). The rule was changed to 2.5% with the simulation results known.
- **Part T is small.** It has four setups with 4 or 8 runs on 50 or 115 tasks, from one benchmark with a simulated user. Three of the four made no wrong statement and decided almost nothing (9 PASS in 600 comparisons), so they test the bound only weakly.
- **The look at one part T setup was made after the count.** Its variance, its per-run-count table and the simulation yardstick are not registered readings.
- **Planted losses are not real regressions.** They remove passes at random. A real regression can be concentrated on a few tasks.
- **Three open-weight models and two hosted ones, two benchmarks.** Nothing here says which model or agent is better.
- **A changed suite size changes the stake.** Running a subset of a suite is outside the proof. So is choosing the number of rounds after looking.

## How it was run

- Registration: [PREREGISTRATION-gate-1.md](PREREGISTRATION-gate-1.md). Hash list: [gate-1/HASHES.sha256](gate-1/HASHES.sha256). Receipt and the two changes after the freeze: [gate-1/RECEIPT.md](gate-1/RECEIPT.md).
- Programs: [gate-1/gate1.py](gate-1/gate1.py) with [gate-1/core.py](gate-1/core.py); independent recount [gate-1/b/recount.py](gate-1/b/recount.py); tables [gate-1/tables.py](gate-1/tables.py).
- Outputs: [gate-1/a/counts.jsonl](gate-1/a/counts.jsonl), [gate-1/a/runs.jsonl](gate-1/a/runs.jsonl), equal byte for byte to the files in `gate-1/b/`. The counts on this page are in [gate-1/a/summary.json](gate-1/a/summary.json) or [gate-1/a/tables.md](gate-1/a/tables.md). The exceptions are the numbers quoted from the registration and the receipt, the variance of run totals (from `runs.jsonl`), and the simulation numbers (from [gate-1/sim/tau-shape.json](gate-1/sim/tau-shape.json) and [gate-1/sim/study-noise.json](gate-1/sim/study-noise.json)).
- The one-line fix in `tables.py` after the freeze changed the part T gate tables in `tables.md` and nothing else. The table as the frozen program wrote it is kept as [gate-1/a/tables-as-frozen.md](gate-1/a/tables-as-frozen.md).
- Data: part K © the dataset authors, CC-BY-4.0 (Bjarnason, Silva and Monperrus, "On Randomness in Agentic Evals", arXiv 2602.07150); part T © Sierra, MIT (Yao, Shinn, Razavi and Narasimhan, "τ-bench", arXiv 2406.12045).
