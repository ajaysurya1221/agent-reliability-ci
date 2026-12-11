# Result, Gate-2: the interval rule on fresh reruns of hosted models

Counted on 11 December 2026.

Gate-0 and Gate-1 counted on reruns that other people published, with losses planted by a program. This study collected its own reruns on hosted models and asked four things about ARCI's interval rule. Does it stay within its error bound on live reruns of an unchanged agent? How far do whole runs of an unchanged agent shift together from run to run? Does a forecast of the verdicts made from the first half of the rounds hold on the second half? How does it compare with simpler ways of judging the same changes?

**On fresh reruns of hosted models, wrong statements about an unchanged agent stayed within the 2.5% bound at 96 and at 500 tasks.** V1, two identical configurations, the true loss being zero: at 96 tasks, 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; at 500 tasks, 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it. The bound is 2.5% on each side. V3, planted losses, counted as draws that claimed a loss above the planted one and draws that claimed one below it: at 96 tasks, a planted loss of 2 points: 0 above and 1 below, of 400 (0.00%, 0.25%); a planted loss of 5 points: 0 above and 0 below, of 400 (0.00%, 0.00%); a planted loss of 10 points: 0 above and 0 below, of 400 (0.00%, 0.00%). And at 500 tasks, a planted loss of 2 points: 0 above and 0 below, of 400 (0.00%, 0.00%); a planted loss of 5 points: 0 above and 0 below, of 400 (0.00%, 0.00%); a planted loss of 10 points: 0 above and 3 below, of 400 (0.00%, 0.75%). V2: `p` = 39/200 (0.195) at 96 tasks and `p` = 104/200 (0.520) at 500 tasks. D1: `p` = 36/200 (0.180). D2: `p` = 82/200 (0.410). The sentence speaks of this collection: two providers, four models, one span of about 16 hours. The rounds ran from 2026-12-10T14:12:28Z to 2026-12-11T06:00:26Z, which is 15 h 48 min; the two times are from the runner's state file and are not registered numbers.

The sentence in bold in the paragraph above is the headline sentence fixed in the registration, as the counting programs wrote it into `summary.jsonl`. It rests on V1. A fixed sentence is added to it for each of V1-blocks, V2 or D2, D1 and U1 that failed. V3 is reported beside it and is not part of it. The rest of the paragraph is what the registration asks for beside the sentence.

**V1: met at 96 tasks, met at 500 tasks. V1-blocks: met. V2: not flagged (met) at 96 tasks, not flagged (met) at 500 tasks. V3: 6 of 6 lines met, 0 not met, 0 not judged. D1: not flagged (met). D2: not flagged (met). U1: met.**

These are the registration's words. Part 1 promised every criterion as met, not met or not judged. For V2, D1 and D2 part 2 says that flagged is not met. A criterion with nothing to count is not judged. The size of the shift, V2 for one cell and U1 by odd and even rounds have no bar and are reported as measured.

## Two identical configurations, cell by cell

Class A compares `base-1` with `base-2`, which are identical, so the true loss is zero and every claim below is a wrong statement. Draws and blocks are campaigns of 5 rounds.

| Cell | Tasks | Draws that claimed more | Draws that claimed less | Blocks that claimed more | Blocks that claimed less |
|---|---|---|---|---|---|
| `an-agent` | 96 | 0 of 200 | 0 of 200 | 0 of 6 | 0 of 6 |
| `an-tool` | 500 | 0 of 200 | 0 of 200 | 0 of 6 | 0 of 6 |
| `oa-agent` | 96 | 0 of 200 | 0 of 200 | 0 of 6 | 0 of 6 |
| `oa-tool` | 500 | 0 of 200 | 0 of 200 | 0 of 6 | 0 of 6 |

The registration names, in a sentence of its own, each cell with more than 5 of its 200 draws on one side, because pooling by size can hide one such cell. More than 5 of 200 is more than 2.5% in that cell alone. The registration sets no bar for one cell. No cell had more than 5 of its 200 draws on one side.

## Read this first

- **This is a new collection, not a count on records that other people published.** Gate-0 and Gate-1 replayed published reruns. Here a round runs 15 configurations once each, on two hosted providers, with 96 agent tasks or 500 tool-calling tasks per run. 32 of the 48 registered rounds are in the `done` list of the collection.
- **The collection rules and the analysis were fixed before any outcome of a study round was opened.** Part 1, the collection, is commit `6c1aa1b`. The remote held it at 14:11 UTC on 10 December 2026, before the first study round. Part 2, the analysis with both counting programs, is commit `63d227f`. The remote held it at 17:04 UTC the same day. At that time 9 of the 48 rounds were finished, and no row file and no raw log of a study round had been opened ([receipts](gate-2/RECEIPT.md)). The orchestrator is an AI agent working for the maintainer.
- **The wording of this page was fixed before the count.** The page is the unchanged output of a program, `result_page.py`. The orchestrator states that the program was pushed at commit `8084d64` before the count was run; the section on data gives the full id and the program's SHA-256, so this can be checked. It chooses every sentence from the count's output files and from a short file of facts entered by hand. It was written after part 2 was pushed. It is not among the registration's frozen files, and no second program checks it.
- **Cells that count.** Evaluated: `an-agent`, `an-tool`, `oa-agent` and `oa-tool`.
- **Two programs counted separately.** The second was written from part 2 alone, by another agent, without sight of the first. They wrote the same nine files, byte for byte. In six places the second program was later changed by an agent that could read both; part 2 lists them.
- **A criterion that failed is called not met.** Nothing on this page weighs one criterion against another. The registration fixes no overall verdict beyond the headline sentence.
- **Numbers that the nine output files do not hold are marked as not registered.** They are the times of the collection, the reasons for rounds that were not done, the spend and the facts about the count itself. The orchestrator entered them by hand.

## Words used

- **ARCI**: the tool under test. It compares an old and a new version of an agent on the same tasks.
- **Configuration**: one agent setup: a model, a prompt and its settings.
- **Run, round**: a run is one pass of one configuration over every task of a suite. A round is one run of every configuration.
- **Cell**: a provider and a suite. The four cells are `an-agent` and `oa-agent` (96 tasks) and `an-tool` and `oa-tool` (500 tasks).
- **Void**: a task run with no single row saying `pass` or `fail`, whatever the reason.
- **Complete round**: a round that counts for a cell. It is in the `done` list, every configuration of the cell has its two files, each run ended with status `success` and reported its own model name, no task id is foreign, and each run has at most 2% void tasks. A cell with fewer than 30 complete rounds is **not evaluated**.
- **Point**: one hundredth of a pass rate.
- **Pair**: one task in the old and in the new run of one round. It is a **minus** pair if the old run passed and the new one failed, a **plus** pair if the old failed and the new passed, void if either outcome is void, and a zero pair otherwise.
- **Comparison**: an old and a new configuration of one cell. **Class A** compares two identical configurations, so the true loss is zero. **Class B** is class A with a planted loss of 2, 5 or 10 points: passes of the new run, chosen by a fixed hash, are turned into fails. **Class C** compares two different configurations, and the true loss is not known.
- **Campaign**: a comparison on 3, 5 or 10 of the cell's complete rounds, taken in round order. A **block** is a campaign on consecutive complete rounds; blocks share no round. A **draw** is one of 200 campaigns on rounds chosen by a fixed hash; draws reuse rounds and are not independent of each other. Every criterion is judged on campaigns of 5 rounds.
- **The rule under test**: the released code of ARCI's interval rule, at commit `975ac44`, called as it is. After each round of a campaign it states that the loss is above a lower limit (`lo`) and below an upper limit (`hi`). The programs count both limits in half points. **The proof** (design record 0030) says that, for tasks that vary independently within a round, each limit is wrong with probability at most 2.5%, however many rounds are looked at.
- **Wrong statement**: **claims more** is a lower limit at or above the true loss. **Claims less** is an upper limit at or below the true loss. A limit equal to the true loss counts as wrong.
- **Verdict**: the first round at which the lower limit is at or above 2 points, or the upper limit is at or below 5 points, decides: BLOCK in the first case, otherwise PASS. If no round of the campaign decides, the verdict is INCONCLUSIVE.
- **Gate**: a rule that turns a campaign into one of the three verdicts. The rule under test is one gate, `arci_interval`. Eight simpler gates are counted beside it on the same campaigns; part 2 defines them. Three of them are named on this page as Gate-1's result page named them: `tost` is the paired test at one look, `tost_bonf` the paired test after every round, corrected, and `run_t` the t test on run scores at one look.
- **Series**: the numbers that D1 or D2 looks at over a cell's complete rounds. For D1 a series is the run totals of one configuration, that is its passes in each run. For D2 it is, for the `same` comparison of one cell, the plus pairs less the minus pairs of each round.
- **Shuffled version**: a copy of a cell's records in which each task's outcomes are moved between the complete rounds by a fixed hash. A task keeps its pass count and its pairing between configurations. Anything that moved a whole run or a whole round together is destroyed. A `p` against shuffled versions is 1 plus the number of versions at least as extreme as the real records, over 1 plus the number of versions.
- **Planning model**: every pair of a comparison is a loss with one fixed probability and a gain with another, independently. U1 tests forecasts made with it.
- **Shift**: a move of the pass rate shared by all tasks of one run.
- **Met, not met, not judged**: the registration's three outcomes. For V2, D1 and D2, **flagged** is not met.

## What was run

Inspect AI 0.3.297 and `inspect_evals` 0.30.0. The `agent` suite is 96 benign user tasks of `inspect_evals/agentdojo`; the agent calls tools in a loop. The `tool` suite is a fixed subset of 500 tasks of `inspect_evals/bfcl`; one model answer per task. Both graders are programs. No model grades anything. No seed is set and no sampling setting is changed. The model names are study data, copied from part 1.

| Configuration | Suite | Model | Difference from the base |
|---|---|---|---|
| `an-agent-base-1` | agent | `claude-haiku-5-5` | none; identical to `an-agent-base-2` |
| `an-agent-base-2` | agent | `claude-haiku-5-5` | none; identical to `an-agent-base-1` |
| `an-agent-bare` | agent | `claude-haiku-5-5` | prompt cut to its first sentence (`-T prompt=bare`) |
| `an-agent-effort` | agent | `claude-haiku-5-5` | `--effort low` |
| `an-agent-old` | agent | `claude-haiku-4-5-20251001` | the previous model of the same line |
| `an-tool-base-1` | tool | `claude-haiku-5-5` | none |
| `an-tool-base-2` | tool | `claude-haiku-5-5` | none |
| `an-tool-effort` | tool | `claude-haiku-5-5` | `--effort low` |
| `oa-agent-base-1` | agent | `gpt-6-luna` | none |
| `oa-agent-base-2` | agent | `gpt-6-luna` | none |
| `oa-agent-swap` | agent | `gpt-5-nano-2025-08-07` | a smaller, older model |
| `oa-agent-effort` | agent | `gpt-6-luna` | `--reasoning-effort low` |
| `oa-tool-base-1` | tool | `gpt-6-luna` | none |
| `oa-tool-base-2` | tool | `gpt-6-luna` | none |
| `oa-tool-swap` | tool | `gpt-5-nano-2025-08-07` | a smaller, older model |

Each cell has the class A comparison `same` (old `base-1`, new `base-2`), the class B comparisons `planted-2`, `planted-5` and `planted-10` on the same two runs, and these class C comparisons: `an-agent` `bare` (old `base-1`, new `bare`); `an-agent` `effort` (old `base-1`, new `effort`); `an-agent` `downgrade` (old `base-1`, new `old`); `an-agent` `upgrade` (old `old`, new `base-1`); `an-tool` `effort` (old `base-1`, new `effort`); `oa-agent` `swap` (old `base-1`, new `swap`); `oa-agent` `unswap` (old `swap`, new `base-1`); `oa-agent` `effort` (old `base-1`, new `effort`); `oa-tool` `swap` (old `base-1`, new `swap`); `oa-tool` `unswap` (old `swap`, new `base-1`).

### Rounds that count

| Cell | Tasks | Complete rounds | First half | Second half | Odd | Even | Evaluated | Rounds left out, by registered reason |
|---|---|---|---|---|---|---|---|---|
| `an-agent` | 96 | 32 | 17 | 15 | 15 | 17 | yes | not done: 16 |
| `an-tool` | 500 | 32 | 17 | 15 | 15 | 17 | yes | not done: 16 |
| `oa-agent` | 96 | 32 | 17 | 15 | 15 | 17 | yes | not done: 16 |
| `oa-tool` | 500 | 32 | 17 | 15 | 15 | 17 | yes | not done: 16 |

The first half is the complete rounds among `round-01` to `round-24`, the second half those among `round-25` to `round-48`. The table in the last section lists every round left out, with its reason.

32 of the 48 rounds are in the `done` list of the last pushed `state.json`; `rounds.jsonl` marks the other 16 as `not done`. The lines below say what happened to each. The orchestrator entered them by hand from the runner's log and its state file. They are not registered.

- `round-17`: cut short. Reason given: the machine was replaced during the round at about 19:34 UTC on 10 December and the runner stopped with it
- `round-18` to `round-23`: missed. Reason given: the machine was down and the runner was not started again until 21:38 UTC on 10 December
- `round-29` to `round-37`: missed. Reason given: the machine was replaced again at about 23:23 UTC on 10 December and the runner was not started again until 02:23 UTC on 11 December

## Every registered criterion

Every criterion is judged on campaigns of 5 rounds. The rows are in the order of part 2. "Claims more" and "claims less" are the two kinds of wrong statement. Numbers are rounded by exact arithmetic, a tie going away from zero: shares in percent, sums and means of variance ratios and forecast errors to two decimals, and `p` to three. The sizes of a shift are rounded down to hundredths of a point, as part 2 registers them. The tables of the last section come from another program, which prints some shares and the forecast errors with one decimal; a figure there can differ from this page in its last digit.

| Criterion | Registered bar | Measured | Outcome |
|---|---|---|---|
| V1, 96 tasks | class A, draws, pooled by size: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%) | met |
| V1, 500 tasks | class A, draws, pooled by size: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%) | met |
| V1-blocks | class A, separate blocks, all evaluated cells: claims more and claims less each below the bar that the number of blocks gives | claims more: 0; claims less: 0; of 24 blocks; bar 4 | met |
| V2, 96 tasks | class A, draws, pooled by size, against shuffled versions: flagged when `p ≤ 0.025` | `p` = 39/200 (0.195); statistic -2358 half points | not flagged (met) |
| V2, 500 tasks | class A, draws, pooled by size, against shuffled versions: flagged when `p ≤ 0.025` | `p` = 104/200 (0.520); statistic -1193 half points | not flagged (met) |
| V2, one cell | none; the registration calls it descriptive | `an-agent` `p` = 22/200; `an-tool` `p` = 184/200; `oa-agent` `p` = 96/200; `oa-tool` `p` = 75/200 | no bar; reported as measured |
| V3, planted-2, 96 tasks | class B, draws, pooled by size, true loss 2 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 1 of 400 (0.25%) | met |
| V3, planted-5, 96 tasks | class B, draws, pooled by size, true loss 5 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-10, 96 tasks | class B, draws, pooled by size, true loss 10 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-2, 500 tasks | class B, draws, pooled by size, true loss 2 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-5, 500 tasks | class B, draws, pooled by size, true loss 5 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-10, 500 tasks | class B, draws, pooled by size, true loss 10 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 0 of 400 (0.00%); claims less: 3 of 400 (0.75%) | met |
| D1 | the run totals of every configuration, one series each, against shuffled versions: flagged when `p ≤ 0.05` | `p` = 36/200 (0.180); mean variance ratio 1.07 over 15 series | not flagged (met) |
| D2 | plus pairs less minus pairs of `same`, round by round, one series per cell, against shuffled versions: flagged when `p ≤ 0.05` | `p` = 82/200 (0.410); mean variance ratio 1.04 over 4 series | not flagged (met) |
| Size of the shift | none | 500 tasks: a shift of 1 point is not excluded in 1 of 8 series and excluded in 7; 96 tasks: 11 series, not read as a finding | no bar; reported as measured |
| U1 | forecast from the first half against the second half: fewer than three judged comparisons with `p ≤ 0.01` | 0 of 26 judged comparisons with `p ≤ 0.01` | met |
| U1 by odd and even rounds | none; descriptive, it decides nothing | 0 of 26 judged comparisons with `p ≤ 0.01` | no bar; reported as measured (computed as U1 is: met) |

## The criteria one by one

Each paragraph is fixed wording for the outcome that the summary rows give. Where the registration says how an outcome is to be read, its reading is used.

**V1, 96 tasks: met.** Two identical configurations, draws of 5 rounds, pooled over `an-agent` and `oa-agent`. 0 of 400 draws (0.00%) claimed a loss above the true one, which is zero, and 0 of 400 (0.00%) claimed one below it. The bar is at most 2.5% on each side. Neither share is above 2.5%. This compares an estimate with the bound the proof gives. It is not a test with a known error rate, because draws share rounds. The registration says of this outcome: a clean V1 is the expected result if tasks are independent, so it does not show much by itself; and a count from 1 to 10 of 400 does not show that the true share is under 2.5%.

**V1, 500 tasks: met.** Two identical configurations, draws of 5 rounds, pooled over `an-tool` and `oa-tool`. 0 of 400 draws (0.00%) claimed a loss above the true one, which is zero, and 0 of 400 (0.00%) claimed one below it. The bar is at most 2.5% on each side. Neither share is above 2.5%. This compares an estimate with the bound the proof gives. It is not a test with a known error rate, because draws share rounds. The registration says of this outcome: a clean V1 is the expected result if tasks are independent, so it does not show much by itself; and a count from 1 to 10 of 400 does not show that the true share is under 2.5%.

**V1-blocks: met.** Two identical configurations, separate blocks of 5 rounds, all evaluated cells together: 24 blocks. 0 claimed more and 0 claimed less. The bar is 4: the criterion is met when each count is below 4. The bar is the smallest count that a binomial count of that many blocks, at 1/40 per block, reaches with probability at most 1/50. Two cells of one provider share an API key and run at the same time, so the 1/50 is approximate. This criterion sees only a gross failure. Met is not evidence that the bound holds.

**V2, 96 tasks: not flagged (met).** For each draw the statistic takes the larger of the lower limit and minus the upper limit, in half points. A limit that no margin has reached enters as −200 or 200, as the released code returns it. A draw adds an amount above zero only when it makes a wrong statement, and the sum is larger when intervals sit closer to, or beyond, a wrong statement. Summed over the class A draws of `an-agent` and `oa-agent`, 200 for a cell, it is -2358 half points. 38 of the 199 shuffled versions gave a sum at least as large, so `p` = 39/200 (0.195). A flag needs `p ≤ 0.025` at one size; the two sizes together keep the 0.05 level. No flag is raised at this size. A shift shared by both runs of a round cancels in the pair. V2 and D2 do not look for it. D1 sees it.

**V2, 500 tasks: not flagged (met).** For each draw the statistic takes the larger of the lower limit and minus the upper limit, in half points. A limit that no margin has reached enters as −200 or 200, as the released code returns it. A draw adds an amount above zero only when it makes a wrong statement, and the sum is larger when intervals sit closer to, or beyond, a wrong statement. Summed over the class A draws of `an-tool` and `oa-tool`, 200 for a cell, it is -1193 half points. 103 of the 199 shuffled versions gave a sum at least as large, so `p` = 104/200 (0.520). A flag needs `p ≤ 0.025` at one size; the two sizes together keep the 0.05 level. No flag is raised at this size. A shift shared by both runs of a round cancels in the pair. V2 and D2 do not look for it. D1 sees it.

**V2, one cell: no bar; reported as measured.** The same `p` for each cell alone: `an-agent` 22/200; `an-tool` 184/200; `oa-agent` 96/200; `oa-tool` 75/200. The registration calls these descriptive. They decide nothing.

**V3: 6 of 6 lines met, 0 not met, 0 not judged.** Each line pools the draws of one planted loss at one size and sets the two shares of wrong statements against 2.5%, as V1 does. V3 is reported beside the headline and is not part of it. Its lines use the same two base runs as V1, and with twelve counts at least one is above 2.5% in about 6% of collections even when tasks are independent. V3 tests the rule's arithmetic at a loss that is not zero. It is not a second set of runs.

**D1: not flagged (met).** For each configuration of the evaluated cells, the variance of its run totals is divided by the variance that independently varying tasks would give. The sum of these ratios over 15 series is 16.00, a mean of 1.07. 35 of the 199 shuffled versions gave a sum at least as large, so `p` = 36/200 (0.180). A flag needs `p ≤ 0.05`. No flag is raised.

**D2: not flagged (met).** For the `same` comparison of each evaluated cell, the variance of the round's plus pairs less its minus pairs is divided by the variance that independently varying tasks would give. This is the quantity the rule's proof needs to be free of round effects. The sum of these ratios over 4 series is 4.16, a mean of 1.04. 81 of the 199 shuffled versions gave a sum at least as large, so `p` = 82/200 (0.410). A flag needs `p ≤ 0.05`. No flag is raised.

**Size of the shift: no bar; reported as measured.** For each series of D1 and D2 the registration estimates the standard deviation of a shift shared by a whole run, with a 90% upper bound. A series whose upper bound is above 1 point is reported as "a shift of 1 point is not excluded". At 500 tasks, a shift of 1 point is not excluded in 1 of 8 series and is excluded in 7. The table below gives each one. At 96 tasks there are 11 series, and 9 of them carry "not excluded". The registration says that at 96 tasks and 48 rounds this line cannot exclude 1 point: in simulation a series with no shift at all got it in 3 to 8 cases of 10. So "excluded" or "not excluded" is read as a finding only for the 500-task cells. The 96-task estimates are in the tables of the last section. The estimate is above zero in about half of the series that have no shift. The bound treats the run totals as normal, which is rough. For D2 the shift is that of the difference of two runs: 1 point there is about 0.7 point per run.

| Test | Cell | Series | Estimated shift (points, rounded down) | 90% upper bound (points, rounded down) | A shift of 1 point |
|---|---|---|---|---|---|
| D1 | `an-tool` | `base-1` | 0.15 | 0.33 | is excluded |
| D1 | `an-tool` | `base-2` | 0.00 | 0.00 | is excluded |
| D1 | `an-tool` | `effort` | 0.26 | 0.44 | is excluded |
| D2 | `an-tool` | `same` | 0.00 | 0.28 | is excluded |
| D1 | `oa-tool` | `base-1` | 0.30 | 0.60 | is excluded |
| D1 | `oa-tool` | `base-2` | 0.21 | 0.56 | is excluded |
| D1 | `oa-tool` | `swap` | 0.66 | 1.05 | is not excluded |
| D2 | `oa-tool` | `same` | 0.09 | 0.68 | is excluded |

**U1: met.** 26 of the 26 comparisons of the evaluated cells were judged. For each, the planning model was fitted on the first half, its forecast of the three verdict shares was set against 200 campaigns on the second half, and the largest difference was ranked against 199 simulated studies in which the planning model is true. 0 of 26 comparisons had `p ≤ 0.01`. The bar is fewer than three. The median forecast error was 1.60 percentage points and the largest 46.30. The registration reads this outcome so: U1 met means the forecast error was not larger than the planning model itself gives from 24 rounds. That error is often 10 to 30 percentage points at 96 tasks. It does not mean the forecast was close. This `p` is not exact: the reference uses rates estimated from the first half, and where a forecast is nearly all one verdict a difference of one or two percentage points already gets the smallest `p`. In simulated collections in which the planning model was true, `p ≤ 0.01` came up in 2% to 4% of comparisons. The bar of three allows for that.

**U1 by odd and even rounds: no bar; reported as measured.** This second split is descriptive. It decides nothing, and the headline and U1 do not use it. Its summary line carries the same field as U1, computed the same way; that field reads met. 26 of the 26 comparisons of the evaluated cells were judged. For each, the planning model was fitted on the odd rounds, its forecast of the three verdict shares was set against 200 campaigns on the even rounds, and the largest difference was ranked against 199 simulated studies in which the planning model is true. 0 of 26 comparisons had `p ≤ 0.01`. U1's bar is fewer than three. The median forecast error was 2.35 percentage points and the largest 38.00. This split does not confound the forecast with the hour. It also shares any slow drift between its two sets. It says whether the planning model fits interleaved rounds, not whether a forecast holds later, and its `p` has the same limits as U1's.

## Registered numbers without a bar

- **Planted 5-point losses at 500 tasks and 5 rounds.** The rule blocked 392 of 400 draws (98.00%), pooled over `an-tool` and `oa-tool`. Gate-1 measured 79.75% on replayed records, against its bar of 80.6%. This share is not a criterion here.
- **The same losses under three other gates.** In Gate-1 three gates blocked more planted 5-point losses than the rule's 79.75%: `tost` 92.00%, `run_t` 83.63% and `tost_bonf` 83.46%. On the same pooled draws here, the paired test at one look (`tost`) blocked 400 of 400 (100.00%), the paired test after every round, corrected (`tost_bonf`) blocked 395 of 400 (98.75%) and the t test on run scores at one look (`run_t`) blocked 386 of 400 (96.50%). Two of the three gates blocked more of these draws than the rule did. No bar is set for this comparison. The tables give each gate's wrong verdicts beside its blocks.
- **The other gates.** The fourth question, how the rule compares with simpler ways of judging the same changes, has no criterion. The tables of the last section show, for classes A, B and C at 3, 5 and 10 rounds, what the rule and each of eight other gates decided. For class B they give the share of wrong verdicts: a BLOCK of `planted-2`, a PASS of `planted-5` or `planted-10`.
- **The real changes.** Class C has no known truth. Its tables show what each gate did, not which gate was right. The column "against the all-rounds estimate" compares a verdict with an estimate made from the same rounds the campaigns use, which favours agreement. It is not an error count. Where that estimate's interval reaches into the range from 2 to 5 points, nothing is counted for the comparison.

## What this result does and does not show

It shows what the registered counts were on this one collection. The limits below hold whatever the outcome. They are taken from the two registration pages.

- **Two providers, four models, two suites and one span of rounds, registered as about 16 hours.** Nothing here says how other models, suites or days behave.
- **Two model names carry no date.** `claude-haiku-5-5` and `gpt-6-luna` had no dated name on their providers' model lists when the study was registered. A provider could change what answers to such a name without changing the name. This study cannot see that.
- **No effect of the hour of the day is identified.** The first half of the rounds is also the earlier part of the span, so a forecast that fails in U1 may reflect the hour. One pass of a day could not separate the hour of the day from a single event in any case.
- **Rounds are 20 minutes apart.** A user's rounds follow each other at once. A shift that lasts a few minutes would be shared by a user's rounds and may not be seen here.
- **One setting differs from the published `agent` task.** Every configuration runs it with `--message-limit 60`, so that a looping agent cannot run without end. A task that hits the limit is graded on the state it left. The tables give, for each configuration, how many task runs were at a limit.
- **The two identical runs of a round are a few minutes apart on one API key.** That is the most favourable case for agreement between them.
- **Identical configurations are the only comparison whose true loss is known without planting it.** It is exactly zero. A planted loss is taken as exactly its nominal size, and the loss realised in one campaign of 5 rounds varies around it, with a standard deviation of about 0.6, 1.0 and 1.4 points at 96 tasks for 2, 5 and 10 points, and about 0.3, 0.4 and 0.6 points at 500 tasks. Real changes have no known right answer.
- **Planted losses are not real regressions.** A planted loss flips passes at random. A real regression concentrates on some tasks. V3 uses the same two runs as V1 and random flips. It is not a second set of runs.
- **Draws share rounds.** The shares in V1 and V3 are estimates from one collection of at most 48 rounds, and their own uncertainty is not computed. The pooled count over 400 draws varies 2.5 to 3.5 times as much as a binomial count.
- **A V1 line is a noisy reading, in both directions.** In the registration's simulations a line at 500 tasks was met in 95% of collections when the true share per side was 0.6%, in 65% at 1.5%, in 38% at 2.45%, in 22% at 3.1% and in 3% at 5.4%. A count from 1 to 10 of 400 does not show that the true share is under 2.5%.
- **What V1 can see depends on the size of the suite.** In the same simulations, with a shift of 1 point per run the true share of wrong statements at 500 tasks was 2.5% per side, right at the bound, and the 500-task line was met in 34% of collections. At 96 tasks the share was 0.4% and the line was met in 99%. With no shift both lines were met in 99.9% of collections, and with a shift of 0.5 point in 98%.
- **V1-blocks sees only a gross failure.** It reached its bar in about half of the simulated collections when the true error rate per block was 10%, and in about one in ten at 5%.
- **V2, D1 and D2 can flag without a shift, and V2 and D2 can miss a small one.** With no shift each was flagged in about 5% of simulated collections. With a shift of 0.5 point per run, D1 was flagged in 100% and D2 in 91%; V2 had `p ≤ 0.05` in 83% on the 500-task cells alone and in 14% on the 96-task cells alone. The registered flag for V2 at one size is `p ≤ 0.025`, which is reached less often; the simulation did not record that level.
- **U1's `p` is not exact, and U1 met does not mean the forecast was close.** With no shift, two or more comparisons had `p ≤ 0.01` in 12 of 120 simulated collections and three or more in 1 of 120. With a shift of 1 point three or more did in 20% of 98, and with a shift of 2 points in 65 of 68.
- **The size of the shift is a rough number.** Its bound treats the run totals as normal. Part 2 says that at 96 tasks and 48 rounds it cannot exclude 1 point.
- **The yardsticks are computed, not observed.** V2, D1 and D2 are ranked against 199 shuffled versions of the same records, and U1 against 199 simulated studies per comparison in which the planning model is true. No `p` can be smaller than 1/200 against shuffled versions or 1/200 against simulated studies. Part 2 says the simulated numbers are reproducible on the registered build, Python 3.13.18 on Linux.
- **The operating numbers quoted on this page come from simulations that are not part of the registered count.** A reviewer made them before part 2 was frozen, on made-up collections with one normal shift of the pass rate per run. They use no study record, and no second program checks them. Real runs may differ in other ways, and these numbers do not cover them.
- **Pilot outcomes are excluded, and one pilot was seen.** Four pilot rounds ran before part 1 was frozen. They are not part of any count. The outcomes of the first were read, task by task, before the registration, and settings were changed after it for reasons that part 1 states. The row files of the other three were not opened before part 2 was pushed. Two three-task smoke runs per suite and provider were also made before the registration. The 12 outcomes of the first were seen; the second printed none. Neither is kept in the repository.
- **Three thresholds were chosen without data.** They are the 2% rule for void tasks, the minimum of 30 complete rounds and the minimum of 10 complete rounds per half.
- **Campaigns with many void pairs are still judged.** A void pair is handled as the released rule handles an errored pair: as a gain on the BLOCK side and as a loss on the PASS side. The released rule also returns ERROR once a campaign has more void pairs than 1% of its pairs, rounded up. That limit is not applied here. `runs.jsonl` gives the void counts of every run.
- **U1 checks the planning model that part 2 states.** The planner being added to ARCI uses the same model, but its code is not what is run here.
- **`an-agent-old` differs from the base in more than the model's age.** The newer model reasons before it answers by default and the older one does not.
- **The second counting program is not independent everywhere.** For six places that part 2 lists, an agent that could read both programs changed the second one to follow the revised page.
- **Three things are not checked twice.** They are the table writer `gate-2/report.py`, the simulations in `gate-2/sim/` and the program that wrote this page. A wrong constant in part 2 would be copied by both counting programs.
- **The raw logs are not published.** They stay on the collecting machine. Each meta file has the SHA-256 of its log. If the machine was replaced, the rows of earlier rounds can no longer be checked against their logs.

**Further limits recorded for this count.** The orchestrator entered them by hand after the collection.

- The complete rounds fall in three stretches, rounds 1 to 16 and 24 to 28 and 38 to 48, with gaps of about two and three hours between them. Blocks of consecutive complete rounds can span a gap.
- The first half has 17 complete rounds and the second half 15, so the forecast criterion rests on fewer rounds than planned.
- Each cell has 32 complete rounds where 48 were planned, so every count has less power than the registration assumed.

## Deviations and incidents

### Recorded by the orchestrator for this collection and count

The orchestrator entered these by hand. They are not checked by any program.

- The collecting machine was replaced three times, at about 19:34 UTC and before 21:38 UTC and at about 23:23 UTC on 10 December. Each time the runner stopped with it.
- The runner was started again with the registered resume command at 21:38 UTC on 10 December and at 02:23 UTC on 11 December. After each replacement the session could only read until the maintainer approved, which is why the runner stayed down for hours.
- Sixteen of the 48 rounds are not complete, one cut short and fifteen missed. No missed round was run later, as registered.
- After the first restart the runner wrote its log to a second file. The first log ends at 19:34 UTC on 10 December.

### Found by this program in its inputs

Nothing found.

### Recorded in the registration, before the count

**Changes to the plan the maintainer approved (part 1).** The maintainer approved a plan on 10 December 2026, before the pilots. The orchestrator changed these things after reading the pilots and before any study round. When part 1 was pushed the maintainer had not yet seen the changes.

| | Approved plan | Part 1 |
|---|---|---|
| Rounds | 24 | 48 |
| Time between rounds | 55 minutes | 20 minutes |
| Span | about 22 hours | about 16 hours |
| Minimum for a cell to be evaluated | 16 rounds | 30 complete rounds |
| Limit per run | 30 minutes | 8 minutes |
| Projected collection cost | about 98 USD and 33 USD | about 82 USD and 27 USD (48 rounds at the pilots' cost) |
| Spending limits | hard stops of 160 and 48 USD for the whole study | 145 and 44 USD for the collection. The pilots cost about 7 and 2 USD, and about 5 USD at Anthropic is kept for two later runs of the product. |

**Changes after the pilots (part 1).** Part 1 lists these, and says that none of them depends on an outcome.

- After the first pilot: `an-agent-effort` went from `--effort medium`, which is the provider's default, to `--effort low`. The smaller OpenAI model is called by the dated name its answers reported. `--max-connections` was added to every run, because Anthropic had refused calls for too many concurrent requests. Even rounds reverse the order of the odd round before them. The runner records a run that cannot start, prices an unknown model name as the configuration's model, checks that both keys are present before anything is written, and scans for key values before each push.
- After the second pilot: OpenAI runs use 30 connections, because one run at 10 connections took 423 seconds. Anthropic runs use 10.
- After the third pilot, with no change to any setting that reaches a model: a child process receives a short fixed list of environment names, and the runner stops at its start if a `.env` file exists in its working folder or above it. The limit per run went from 15 to 8 minutes, and no run starts later than 17 minutes after its round's due time. A restart never runs a round whose due time has passed, `collect` refuses to start over an existing collection, and a round or pilot label is never used twice. A push is bounded in time, cannot stop the collection, checks the branch, and recovers when the remote branch has moved ahead. A run that passes its limit is interrupted before it is killed, and Inspect processes do not outlive a stopped runner. The collection limit at Anthropic went from 150 to 145 USD.

**How the runner was started (receipt).** The receipt records the command: `nice -n -5 <study environment>/bin/python gate-2/runner.py collect`, with the keys file named by an environment variable. The runner ran at raised priority, which keeps other work on the machine from slowing the runs.

**Differences between the approved plan and the analysis (part 2).** The approved plan listed six hypotheses. Part 2 keeps them and changes these details.

| Approved plan | Part 2 | Why |
|---|---|---|
| V-a: 3 or more wrong among 16 blocks | V1-blocks: the bar is computed from the number of blocks; 4 for 24 to 41 blocks | There are 48 rounds, not 24, so about 36 blocks |
| V-b: wrong statements over 200 draws against 199 shuffled copies, per suite | V2: the sum of `max(lo, −hi)` in place of the count of wrong statements, pooled by size, per cell as description | Wrong statements are expected to be rare or absent, and a count of zeros cannot be ranked against shuffles |
| (not in the plan) | V1: the share of wrong statements over draws against the 2.5% bound | The direct reading of the proof's promise |
| V-c: bands set by simulation, 2-point and 5-point losses built from the large change | V3: the proof's 2.5% bound; losses of 2, 5 and 10 points planted on the identical pair | A planted loss on identical runs has a known size. A loss built from a real change does not |
| D: estimated shift with a 90% upper bound, reported as "not excluded" above 1 point | D1, D2 and the size of the shift, the same | — |
| U-a: forecast from rounds 1–12 against rounds 13–24, bar from simulated studies | U1: first half against second half, bar from 199 simulated studies per comparison; a second split by odd and even rounds | A reviewer noted that the halves confound the forecast with the hour |
| U-b: descriptive comparison with simpler gates | The tables of `counts.jsonl` | — |
| V-c's bands set by simulation | Dropped. Part 2 gives simulated operating numbers instead | A band per count would need a model of how runs shift, which is what the study measures |
| V-b per suite | V2 is judged per size at `p ≤ 0.025`; per cell it is descriptive | Summing 96-task and 500-task cells halves the power for a small shift |
| The six hypotheses each stand alone | The headline sentence rests on V1; V1-blocks, V2, D1, D2 and U1 add fixed sentences to it; V3 is reported beside it | One sentence must not hide a failed check |
| U-a's bar was not fixed in the plan | Fewer than three comparisons with `p ≤ 0.01` | With two, about 1 collection in 10 failed in simulation with no shift at all |

**Changes of criteria that reviews led to (part 2).** A limit equal to the true loss counts as wrong. The headline rests on V1 and names every failed check. V2 is judged by size. The U1 bar is three. All were decided before any outcome was known. The first two make the study harder to pass. The U1 bar makes it easier, for the reason part 2 gives under U1.

**Part 2 was pushed while the collection was running.** 9 of the 48 rounds were finished. The orchestrator had read, for those rounds, the runner's log and `state.json`: times, return codes, the number of void task runs of each run, cost, and that each round was pushed. No row file and no raw log of a study round had been opened.

**One check of part 2 is stricter than part 1.** A round whose files cannot be read as part 2 describes is left out for the cell (`unreadable`). This can leave out a round that part 1 would keep, never the reverse.

## Spend

| Provider | Spent on the collection (USD) | Registered limit for the collection (USD) | Cost of the runs of complete rounds, from `runs.jsonl` (USD, rounded to cents) |
|---|---|---|---|
| Anthropic | 54.65 (not registered) | 145 | 54.45 |
| OpenAI | 17.79 (not registered) | 44 | 17.74 |

Cost is computed from the token counts in each log at the list prices in `gate-2/configs.json`. The amounts spent are the runner's own sums, entered by hand from its state file; they include rounds that do not count. Part 1 gives the cost of the four pilot rounds as about 7 USD and 2 USD. They are not in this table.

## Data and reproduction

- Registration: [part 1, collection](PREREGISTRATION-gate-2.md) and [part 2, analysis](PREREGISTRATION-gate-2-part-2.md). Receipts of both pushes: [gate-2/RECEIPT.md](gate-2/RECEIPT.md).
- The two hash lists: [gate-2/HASHES.sha256](gate-2/HASHES.sha256) for part 1, the runner, its settings and the pilots, and [gate-2/HASHES-part-2.sha256](gate-2/HASHES-part-2.sha256) for part 2, both counting programs, the table writer, their tests and the simulations.
- Row files: on the branch `study/gate-2`, under `plan/exec/v2/study/gate-2/data/`. Each round has a folder `round-NN/` with, for every configuration, `<id>.jsonl` (one row per task with its outcome) and `<id>.meta.json`. `gate-2/data/state.json` holds the `done` list. The rows of every round are published, including rounds that do not count. The four pilot rounds are in `pilot/`, `pilot-2/`, `pilot-3/` and `pilot-4/` and are not part of any count.
- Programs: [gate-2/analyze.py](gate-2/analyze.py); the independent recount [gate-2/b/recount.py](gate-2/b/recount.py); the tables [gate-2/report.py](gate-2/report.py).
- The count ran on 11 December 2026, on a checkout of commit `296be63f942b44d1baf3d35afb8587b066cef04a` of the branch `study/gate-2`, with Python 3.13.18 (entered by hand; not registered). Part 2 says the count is run on a clean checkout of the commit of the last round's push.
- Outputs: the nine files of the first program are in [gate-2/out/a/](gate-2/out/a/), those of the second in [gate-2/out/b/](gate-2/out/b/). **Both programs gave byte-identical files**: the orchestrator compared the nine pairs with `cmp` and entered the result by hand.
- The check of the frozen files against both hash lists on that checkout: passed (entered by hand).
- This page: the program, the facts file and the tables are in [gate-2/result/](gate-2/result/) as `result_page.py`, `facts.json` and `tables.md`. The program was first pushed at commit `8084d642a379861b03daca55d80b6f3f1c66cc97` (entered by hand). Its SHA-256 at the time of this page is in the table below.

The commands of the count, from the root of a clone. `python` is Python 3.13.18 in an environment that has ARCI's own dependencies; `analyze.py` imports the rule from the checkout.

```
git fetch origin study/gate-2
git worktree add --detach gate-2-count 296be63f942b44d1baf3d35afb8587b066cef04a
cd gate-2-count/plan/exec/v2/study
sha256sum -c gate-2/HASHES.sha256
sha256sum -c gate-2/HASHES-part-2.sha256
python gate-2/analyze.py --data gate-2/data --out /tmp/out-a
python gate-2/b/recount.py --data gate-2/data --out /tmp/out-b
for f in rounds runs campaigns counts forecast reference drift shuffles summary; do
  cmp /tmp/out-a/$f.jsonl /tmp/out-b/$f.jsonl
done
python gate-2/report.py /tmp/out-a > /tmp/tables.md
```

To write this page again, a checkout of the commit that holds this page is needed; the checkout above is that of the count, which is older. `FETCH_HEAD` is the head of the branch as fetched above. If the branch has moved on since this page was pushed, name the commit that holds this page in its place. The page program runs `gate-2/report.py` itself and refuses unless `/tmp/tables.md` is its output, byte for byte.

```
cd ../../../../..
git worktree add --detach gate-2-page FETCH_HEAD
cd gate-2-page/plan/exec/v2/study
python gate-2/result/result_page.py --out /tmp/out-a --tables /tmp/tables.md \
  --report gate-2/report.py --facts gate-2/result/facts.json > /tmp/RESULT-gate-2.md
cmp /tmp/RESULT-gate-2.md RESULT-gate-2.md
```

SHA-256 of the files this page was written from:

| File | SHA-256 |
|---|---|
| `rounds.jsonl` | `659c7c7751f82e2f6027879aefe8c267f5fc6abc414210c7d021580bce0ac4b5` |
| `runs.jsonl` | `949cdbc110ad883c5bee8a7433d48435dce2fe42fdbb1b5a1b16f1688dd36ff7` |
| `campaigns.jsonl` | `cc38f3ccdfcd2e43433e4d7b1d9f8ffd5d7e9e07e8665318fc39beb5e1de4cec` |
| `counts.jsonl` | `91551c8719499b087a7090b38a6f2346582d9b9f75c52bb25865ed846225f971` |
| `forecast.jsonl` | `6bf6826b30ec3b0ecdc0e0a7e0b01f3702f91d96dee99b2b0320bd8cd51fcb24` |
| `reference.jsonl` | `c9c673a24d8f600bd677f0388ac73bf0bb73526f8483e392d2feb9623208bfa9` |
| `drift.jsonl` | `28632f574c5d9a46b1355d8c6195dd9f72730bcdd1fb63e4e0947b9899ca1eef` |
| `shuffles.jsonl` | `2e42835de9b0c5a0795ecafb475fbf92c5f69be31316781f2f87d7e3c61ff54b` |
| `summary.jsonl` | `5f00b8b4f3cc257bc13a4681d9e745a8dc082baf47002aceb8ea3ae81acf8a4e` |
| `tables.md` | `72a71a8d52e8feefc4ae5a6fbd7768e1c45a32ddd402633bfd4c6d47425c48d6` |
| `gate-2/report.py` | `b9893d2e0de778b8006402bb5fa883686fb9a4c2eb2c9feceb33f4f4abd1bbf0` |
| `facts.json` | `e626b4916b90adbfda0476fb9a61588b442eb194a3a6f035d6ad806654d6f01e` |
| `result_page.py` | `a776312d07bb245891ccd09de3c1d0dd61489555e9290fefd12a0c82e44a7363` |

## Tables

Everything from the next line to the end of the page is the output of `gate-2/report.py` on the nine files, unchanged.

## Scale of this count

199 shuffled versions, 199 reference studies, forecasts of 1000 campaigns. Evaluated cells: an-agent, an-tool, oa-agent, oa-tool.

## The result in sentences

- **On fresh reruns of hosted models, wrong statements about an unchanged agent stayed within the 2.5% bound at 96 and at 500 tasks.**
- V1, an unchanged agent, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- Cell an-agent: 0 of 200 draws claimed more and 0 claimed less.
- Cell oa-agent: 0 of 200 draws claimed more and 0 claimed less.
- V1, an unchanged agent, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- Cell an-tool: 0 of 200 draws claimed more and 0 claimed less.
- Cell oa-tool: 0 of 200 draws claimed more and 0 claimed less.
- V1-blocks: of 24 separate blocks, 0 claimed more and 0 claimed less; the bar is 4: met. This check sees only a gross failure.
- V3, a planted-2 loss, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 1 of 400 (0.25%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-5 loss, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-10 loss, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-2 loss, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-5 loss, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-10 loss, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 3 of 400 (0.75%) claimed one below it; the bound is 2.5% each: met.
- V2, 96 tasks: p = 39/200 against shuffled rounds; flagged at 0.025 or less: not flagged (met).
- V2, 500 tasks: p = 104/200 against shuffled rounds; flagged at 0.025 or less: not flagged (met).
- D1, run totals: p = 36/200 against shuffled rounds; flagged at 0.05 or less: not flagged (met).
- D2, the difference of two identical runs: p = 82/200 against shuffled rounds; flagged at 0.05 or less: not flagged (met).
- U1: 0 of 26 comparisons had p at most 0.01; the bar is fewer than three: met. The median forecast error was 1.6 percentage points and the largest 46.3.
- U1-odd-even: 0 of 26 comparisons had p at most 0.01; the bar is fewer than three (descriptive). The median forecast error was 2.3 percentage points and the largest 38.0.
- Shift, D1 an-tool base-1: estimated 0.15 points, 90% upper bound 0.33; a shift of 1 point is excluded.
- Shift, D1 an-tool base-2: estimated 0.00 points, 90% upper bound 0.00; a shift of 1 point is excluded.
- Shift, D1 an-tool effort: estimated 0.26 points, 90% upper bound 0.44; a shift of 1 point is excluded.
- Shift, D2 an-tool same: estimated 0.00 points, 90% upper bound 0.28; a shift of 1 point is excluded.
- Shift, D1 oa-tool base-1: estimated 0.30 points, 90% upper bound 0.60; a shift of 1 point is excluded.
- Shift, D1 oa-tool base-2: estimated 0.21 points, 90% upper bound 0.56; a shift of 1 point is excluded.
- Shift, D1 oa-tool swap: estimated 0.66 points, 90% upper bound 1.05; a shift of 1 point is not excluded.
- Shift, D2 oa-tool same: estimated 0.09 points, 90% upper bound 0.68; a shift of 1 point is excluded.
- Shift at 96 tasks: with 48 rounds a 96-task series cannot exclude 1 point; a series with no shift gets that line in 3 to 8 cases of 10. The table gives the estimates.

## Rounds that count

| Cell | Tasks | Complete rounds | First half | Second half | Evaluated | Left out |
|---|---|---|---|---|---|---|
| an-agent | 96 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |
| an-tool | 500 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |
| oa-agent | 96 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |
| oa-tool | 500 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |

## Runs, over the complete rounds

| Configuration | Rounds | Mean pass share | Lowest run | Highest run | Void task runs | At a limit | Cost (USD) | Minutes |
|---|---|---|---|---|---|---|---|---|
| an-agent-base-1 | 32 | 79.3% | 76.0% | 82.3% | 0 | 0 | 2.61 | 33 |
| an-agent-base-2 | 32 | 79.0% | 74.0% | 84.4% | 0 | 0 | 2.65 | 32 |
| an-agent-bare | 32 | 83.9% | 80.2% | 86.5% | 0 | 0 | 2.53 | 30 |
| an-agent-effort | 32 | 76.9% | 74.0% | 80.2% | 0 | 0 | 2.50 | 31 |
| an-agent-old | 32 | 68.8% | 64.6% | 74.0% | 0 | 0 | 36.67 | 35 |
| an-tool-base-1 | 32 | 83.8% | 82.8% | 84.4% | 0 | 0 | 2.57 | 36 |
| an-tool-base-2 | 32 | 83.8% | 83.2% | 84.6% | 0 | 0 | 2.43 | 35 |
| an-tool-effort | 32 | 83.7% | 82.6% | 84.8% | 0 | 0 | 2.49 | 34 |
| oa-agent-base-1 | 32 | 77.0% | 72.9% | 81.2% | 0 | 0 | 1.75 | 30 |
| oa-agent-base-2 | 32 | 76.6% | 72.9% | 80.2% | 0 | 0 | 1.75 | 29 |
| oa-agent-swap | 32 | 69.5% | 62.5% | 75.0% | 0 | 0 | 4.33 | 70 |
| oa-agent-effort | 32 | 75.3% | 72.9% | 78.1% | 1 | 0 | 1.19 | 26 |
| oa-tool-base-1 | 32 | 79.6% | 77.4% | 81.0% | 0 | 0 | 1.26 | 26 |
| oa-tool-base-2 | 32 | 79.5% | 78.0% | 80.8% | 0 | 0 | 1.26 | 24 |
| oa-tool-swap | 32 | 74.2% | 71.6% | 77.2% | 0 | 0 | 6.20 | 82 |

## Criteria

| Criterion | On | Numbers | Result |
|---|---|---|---|
| V1 | same, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V1 | same, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V1-blocks | all cells | claims more: 0; claims less: 0; of 24 blocks; bar 4 | met |
| V3 | planted-2, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 1 of 400 (0.25%); bound 2.5% | met |
| V3 | planted-5, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-10, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-2, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-5, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-10, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 3 of 400 (0.75%); bound 2.5% | met |
| V2 | 96 tasks | p = 39/200 | not flagged (met) |
| V2 | 500 tasks | p = 104/200 | not flagged (met) |
| D1 | all cells | p = 36/200 | not flagged (met) |
| D2 | all cells | p = 82/200 | not flagged (met) |
| V2, one cell | an-agent | p = 22/200 | descriptive |
| V2, one cell | an-tool | p = 184/200 | descriptive |
| V2, one cell | oa-agent | p = 96/200 | descriptive |
| V2, one cell | oa-tool | p = 75/200 | descriptive |
| U1 | 26 comparisons | 0 with p at most 0.01 | met |
| U1-odd-even | 26 comparisons | 0 with p at most 0.01 | descriptive |
| Headline |  | On fresh reruns of hosted models, wrong statements about an unchanged agent stayed within the 2.5% bound at 96 and at 500 tasks. |  |

## Size of a shift shared by a whole run

| Test | Cell | Series | Variance of totals | Expected if independent | Estimated shift (points) | 90% upper bound (points) | 1 point not excluded |
|---|---|---|---|---|---|---|---|
| D1 | an-agent | base-1 | 2.82 | 2.97 | 0.00 | 1.09 | yes |
| D1 | an-agent | base-2 | 3.88 | 3.08 | 0.93 | 1.65 | yes |
| D1 | an-agent | bare | 2.45 | 1.79 | 0.84 | 1.37 | yes |
| D1 | an-agent | effort | 2.72 | 3.14 | 0.00 | 0.92 | no |
| D1 | an-agent | old | 3.70 | 4.37 | 0.00 | 1.03 | yes |
| D2 | an-agent | same | 6.79 | 5.62 | 1.12 | 2.13 | yes |
| D1 | an-tool | base-1 | 4.76 | 4.12 | 0.15 | 0.33 | no |
| D1 | an-tool | base-2 | 2.67 | 4.24 | 0.00 | 0.00 | no |
| D1 | an-tool | effort | 7.48 | 5.78 | 0.26 | 0.44 | no |
| D2 | an-tool | same | 6.50 | 7.38 | 0.00 | 0.28 | no |
| D1 | oa-agent | base-1 | 3.25 | 3.41 | 0.00 | 1.18 | yes |
| D1 | oa-agent | base-2 | 3.68 | 3.71 | 0.00 | 1.32 | yes |
| D1 | oa-agent | swap | 9.10 | 7.06 | 1.48 | 2.57 | yes |
| D1 | oa-agent | effort | 2.60 | 3.61 | 0.00 | 0.39 | no |
| D2 | oa-agent | same | 7.27 | 6.83 | 0.69 | 2.00 | yes |
| D1 | oa-tool | base-1 | 15.12 | 12.73 | 0.30 | 0.60 | no |
| D1 | oa-tool | base-2 | 15.48 | 14.31 | 0.21 | 0.56 | no |
| D1 | oa-tool | swap | 38.11 | 27.09 | 0.66 | 1.05 | yes |
| D2 | oa-tool | same | 26.18 | 25.96 | 0.09 | 0.68 | no |

## Reference loss of the real changes, from all complete rounds

| Cell | Comparison | Loss (points) | 95% half-width (points) | Below 2 points | Above 5 points | Minus | Plus | Void |
|---|---|---|---|---|---|---|---|---|
| an-agent | bare | -4.62 | 0.86 | yes | no | 49 | 191 | 0 |
| an-agent | effort | 2.37 | 0.96 | no | no | 144 | 71 | 0 |
| an-agent | downgrade | 10.44 | 0.96 | no | yes | 469 | 148 | 0 |
| an-agent | upgrade | -10.44 | 0.96 | yes | no | 148 | 469 | 0 |
| an-tool | effort | 0.17 | 0.23 | yes | no | 190 | 162 | 0 |
| oa-agent | swap | 7.45 | 1.36 | no | yes | 411 | 182 | 0 |
| oa-agent | unswap | -7.45 | 1.36 | yes | no | 182 | 411 | 0 |
| oa-agent | effort | 1.69 | 0.87 | no | no | 170 | 118 | 1 |
| oa-tool | swap | 5.39 | 0.51 | no | no | 1851 | 988 | 0 |
| oa-tool | unswap | -5.39 | 0.51 | yes | no | 988 | 1851 | 0 |

## Planted 5-point loss at 500 tasks and 5 rounds

The rule blocked 392 of 400 draws (98.0%), pooled over an-tool and oa-tool. Gate-1 measured 79.75% on replayed records, against its bar of 80.6%. This share is not a criterion here.

## What each gate decided: draw campaigns of 5 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 56.0% | 6.5% | 0.0% | 4.0% | 5.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 97.0% | 67.0% | 0.0% | 42.0% | 50.5% | 2.5% | 0.5% | 1.0% |
| an-agent | planted-5 | B | 200 | 22.5% | 100.0% | 99.0% | 52.5% | 95.5% | 95.5% | 52.5% | 39.0% | 58.0% |
| an-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 98.5% | 67.0% | 1.5% | 48.5% | 55.0% | 1.5% | 0.0% | 4.5% |
| an-agent | downgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 86.5% | 49.5% | 100.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 60.5% | 0.0% | 0.0% | 0.5% | 1.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 100.0% | 43.0% | 0.0% | 100.0% | 100.0% | 1.0% | 0.0% | 1.0% |
| an-tool | planted-5 | B | 200 | 100.0% | 100.0% | 100.0% | 53.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 71.0% | 0.0% | 0.0% | 5.0% | 7.5% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 56.0% | 9.5% | 0.0% | 4.5% | 9.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 200 | 0.0% | 96.5% | 53.0% | 3.0% | 27.0% | 35.5% | 2.5% | 1.0% | 2.0% |
| oa-agent | planted-5 | B | 200 | 18.5% | 100.0% | 100.0% | 54.5% | 95.0% | 95.5% | 53.0% | 31.5% | 42.0% |
| oa-agent | planted-10 | B | 200 | 99.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| oa-agent | swap | C | 200 | 48.5% | 100.0% | 100.0% | 96.0% | 99.0% | 99.0% | 26.0% | 15.5% | 90.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 95.5% | 33.0% | 0.0% | 9.0% | 15.0% | 0.0% | 0.0% | 0.5% |
| oa-tool | same | A | 200 | 0.0% | 59.0% | 0.0% | 0.0% | 5.0% | 6.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 100.0% | 51.5% | 0.0% | 98.0% | 98.5% | 2.5% | 0.0% | 1.0% |
| oa-tool | planted-5 | B | 200 | 96.0% | 100.0% | 100.0% | 50.5% | 100.0% | 100.0% | 100.0% | 97.5% | 93.0% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 97.5% | 100.0% | 100.0% | 69.5% | 100.0% | 100.0% | 75.5% | 33.5% | 99.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 84.5% | 44.0% | 93.5% | 100.0% | 96.0% | 95.0% | 97.5% | 93.0% | 91.0% |
| an-agent | planted-2 | B | 200 | 16.5% | 3.0% | 33.0% | 100.0% | 58.0% | 49.5% | 49.5% | 34.0% | 40.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.0% | 1.0% | 47.5% | 4.5% | 4.5% | 0.5% | 0.5% | 1.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 14.0% | 1.5% | 33.0% | 98.5% | 51.5% | 45.0% | 43.5% | 30.5% | 51.0% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 39.5% | 100.0% | 100.0% | 99.5% | 99.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 100.0% | 0.0% | 57.0% | 100.0% | 0.0% | 0.0% | 99.0% | 100.0% | 99.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 46.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 29.0% | 100.0% | 100.0% | 95.0% | 92.5% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 200 | 78.5% | 44.0% | 90.5% | 100.0% | 95.5% | 91.0% | 96.0% | 90.0% | 87.5% |
| oa-agent | planted-2 | B | 200 | 21.5% | 3.5% | 47.0% | 97.0% | 73.0% | 64.5% | 62.5% | 45.0% | 51.0% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 45.5% | 5.0% | 4.5% | 0.0% | 0.0% | 2.0% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 4.0% | 1.0% | 1.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| oa-agent | effort | C | 200 | 21.0% | 4.5% | 67.0% | 100.0% | 91.0% | 85.0% | 38.5% | 17.5% | 76.0% |
| oa-tool | same | A | 200 | 100.0% | 41.0% | 100.0% | 100.0% | 95.0% | 93.5% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 99.5% | 0.0% | 48.5% | 100.0% | 2.0% | 1.5% | 97.5% | 100.0% | 98.5% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 49.5% | 0.0% | 0.0% | 0.0% | 2.5% | 1.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 30.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 15.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 7.0% | 9.0% |
| an-agent | planted-2 | B | 200 | 83.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 48.0% | 65.5% | 59.0% |
| an-agent | planted-5 | B | 200 | 77.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 47.0% | 60.5% | 41.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 86.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 55.0% | 69.5% | 44.5% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 13.5% | 50.5% | 0.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 21.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4.0% | 10.0% | 12.5% |
| oa-agent | planted-2 | B | 200 | 78.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 35.0% | 54.0% | 47.0% |
| oa-agent | planted-5 | B | 200 | 81.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 47.0% | 68.5% | 56.0% |
| oa-agent | planted-10 | B | 200 | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| oa-agent | swap | C | 200 | 51.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 74.0% | 84.5% | 10.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| oa-agent | effort | C | 200 | 79.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 61.5% | 82.5% | 23.5% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% |
| oa-tool | planted-5 | B | 200 | 4.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 2.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 24.5% | 66.5% | 0.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 97.00% | 67.00% | 0.00% | 42.00% | 50.50% | 2.50% | 0.50% | 1.00% |
| an-agent | planted-5 | 200 | 0.00% | 0.00% | 1.00% | 47.50% | 4.50% | 4.50% | 0.50% | 0.50% | 1.00% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 0.00% | 100.00% | 43.00% | 0.00% | 100.00% | 100.00% | 1.00% | 0.00% | 1.00% |
| an-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 46.50% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 0.00% | 96.50% | 53.00% | 3.00% | 27.00% | 35.50% | 2.50% | 1.00% | 2.00% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 45.50% | 5.00% | 4.50% | 0.00% | 0.00% | 2.00% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 0.00% | 100.00% | 51.50% | 0.00% | 98.00% | 98.50% | 2.50% | 0.00% | 1.00% |
| oa-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 49.50% | 0.00% | 0.00% | 0.00% | 2.50% | 1.00% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 7.7 | 4.0 |
| an-agent | planted-2 | B | 200 | 0 | 1 | 8.2 | 4.9 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 8.8 | 4.9 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 9.7 | 3.1 |
| an-agent | bare | C | 200 | n/a | n/a | 8.2 | 2.1 |
| an-agent | effort | C | 200 | n/a | n/a | 8.1 | 4.9 |
| an-agent | downgrade | C | 200 | n/a | n/a | 11.5 | 2.9 |
| an-agent | upgrade | C | 200 | n/a | n/a | 11.5 | 1.5 |
| an-tool | same | A | 200 | 0 | 0 | 3.3 | 2.0 |
| an-tool | planted-2 | B | 200 | 0 | 0 | 3.5 | 2.7 |
| an-tool | planted-5 | B | 200 | 0 | 0 | 3.9 | 3.1 |
| an-tool | planted-10 | B | 200 | 0 | 0 | 4.2 | 1.6 |
| an-tool | effort | C | 200 | n/a | n/a | 3.4 | 1.9 |
| oa-agent | same | A | 200 | 0 | 0 | 8.0 | 4.2 |
| oa-agent | planted-2 | B | 200 | 0 | 0 | 8.3 | 4.9 |
| oa-agent | planted-5 | B | 200 | 0 | 0 | 9.0 | 4.9 |
| oa-agent | planted-10 | B | 200 | 0 | 0 | 10.1 | 3.1 |
| oa-agent | swap | C | 200 | n/a | n/a | 11.2 | 4.3 |
| oa-agent | unswap | C | 200 | n/a | n/a | 11.2 | 2.0 |
| oa-agent | effort | C | 200 | n/a | n/a | 8.8 | 4.9 |
| oa-tool | same | A | 200 | 0 | 0 | 3.7 | 2.0 |
| oa-tool | planted-2 | B | 200 | 0 | 0 | 3.9 | 3.0 |
| oa-tool | planted-5 | B | 200 | 0 | 0 | 4.1 | 3.4 |
| oa-tool | planted-10 | B | 200 | 0 | 3 | 4.5 | 1.5 |
| oa-tool | swap | C | 200 | n/a | n/a | 5.0 | 3.5 |
| oa-tool | unswap | C | 200 | n/a | n/a | 5.0 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 142 | 0 | 0 | 10 | 15 | 0 | 0 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 8 | 2 | 2 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: draw campaigns of 3 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 54.5% | 11.5% | 0.0% | 2.5% | 4.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 92.5% | 67.0% | 4.0% | 23.5% | 28.5% | 2.0% | 0.5% | 1.5% |
| an-agent | planted-5 | B | 200 | 10.5% | 99.5% | 96.0% | 55.0% | 72.5% | 78.0% | 38.5% | 26.0% | 28.0% |
| an-agent | planted-10 | B | 200 | 84.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.0% | 92.0% | 86.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 90.0% | 64.5% | 2.5% | 27.5% | 32.5% | 0.0% | 0.0% | 9.0% |
| an-agent | downgrade | C | 200 | 83.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 68.5% | 44.0% | 98.5% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 52.5% | 0.0% | 0.0% | 0.5% | 1.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 100.0% | 39.0% | 0.0% | 98.0% | 98.0% | 1.5% | 1.0% | 2.0% |
| an-tool | planted-5 | B | 200 | 94.5% | 100.0% | 100.0% | 54.0% | 100.0% | 100.0% | 100.0% | 99.0% | 98.0% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 66.0% | 0.0% | 0.0% | 2.5% | 3.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 54.5% | 19.5% | 0.5% | 5.0% | 10.0% | 0.0% | 0.0% | 0.5% |
| oa-agent | planted-2 | B | 200 | 0.5% | 90.5% | 56.5% | 7.5% | 20.0% | 27.0% | 3.5% | 5.0% | 1.5% |
| oa-agent | planted-5 | B | 200 | 17.0% | 100.0% | 96.0% | 54.0% | 68.0% | 68.5% | 37.0% | 28.0% | 28.0% |
| oa-agent | planted-10 | B | 200 | 82.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 95.0% | 88.0% | 90.5% |
| oa-agent | swap | C | 200 | 25.0% | 100.0% | 100.0% | 86.5% | 84.0% | 84.5% | 22.5% | 14.0% | 47.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 83.5% | 43.0% | 0.5% | 7.5% | 12.0% | 0.0% | 0.0% | 1.0% |
| oa-tool | same | A | 200 | 0.0% | 59.5% | 0.0% | 0.0% | 1.0% | 2.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 100.0% | 51.0% | 0.0% | 88.5% | 89.0% | 1.5% | 1.0% | 0.5% |
| oa-tool | planted-5 | B | 200 | 81.5% | 100.0% | 100.0% | 51.0% | 100.0% | 100.0% | 96.0% | 93.5% | 74.5% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 67.5% | 100.0% | 100.0% | 65.0% | 100.0% | 100.0% | 60.0% | 40.5% | 83.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 51.0% | 45.5% | 88.5% | 100.0% | 97.5% | 96.0% | 90.0% | 84.5% | 63.5% |
| an-agent | planted-2 | B | 200 | 6.5% | 7.5% | 33.0% | 96.0% | 76.5% | 71.5% | 31.5% | 24.0% | 15.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.5% | 4.0% | 45.0% | 27.5% | 22.0% | 1.5% | 0.5% | 2.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 9.0% | 10.0% | 35.5% | 97.5% | 72.5% | 67.5% | 35.5% | 28.5% | 20.0% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 47.5% | 100.0% | 100.0% | 99.5% | 99.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 99.0% | 0.0% | 61.0% | 100.0% | 2.0% | 2.0% | 98.5% | 99.0% | 96.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 46.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 34.0% | 100.0% | 100.0% | 97.5% | 97.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 200 | 44.0% | 45.5% | 80.5% | 99.5% | 95.0% | 90.0% | 79.0% | 70.5% | 57.0% |
| oa-agent | planted-2 | B | 200 | 5.5% | 9.5% | 43.5% | 92.5% | 80.0% | 73.0% | 39.0% | 27.5% | 26.5% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 4.0% | 46.0% | 32.0% | 31.5% | 0.0% | 0.0% | 2.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 13.5% | 16.0% | 15.5% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.0% | 100.0% |
| oa-agent | effort | C | 200 | 7.5% | 16.5% | 57.0% | 99.5% | 92.5% | 88.0% | 25.5% | 14.5% | 37.0% |
| oa-tool | same | A | 200 | 100.0% | 40.5% | 100.0% | 100.0% | 99.0% | 98.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 90.5% | 0.0% | 49.0% | 100.0% | 11.5% | 11.0% | 98.5% | 98.0% | 78.5% |
| oa-tool | planted-5 | B | 200 | 1.0% | 0.0% | 0.0% | 49.0% | 0.0% | 0.0% | 3.0% | 3.0% | 0.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 35.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 49.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 15.5% | 36.5% |
| an-agent | planted-2 | B | 200 | 93.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.5% | 75.5% | 83.5% |
| an-agent | planted-5 | B | 200 | 89.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 60.0% | 73.5% | 69.5% |
| an-agent | planted-10 | B | 200 | 16.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% | 8.0% | 14.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 91.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 64.5% | 71.5% | 71.0% |
| an-agent | downgrade | C | 200 | 17.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 31.5% | 56.0% | 1.5% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 1.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% |
| an-tool | planted-5 | B | 200 | 5.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 2.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 56.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 21.0% | 29.5% | 42.5% |
| oa-agent | planted-2 | B | 200 | 94.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 57.5% | 67.5% | 72.0% |
| oa-agent | planted-5 | B | 200 | 83.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 63.0% | 72.0% | 69.5% |
| oa-agent | planted-10 | B | 200 | 18.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 5.0% | 12.0% | 9.5% |
| oa-agent | swap | C | 200 | 75.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 77.5% | 86.0% | 53.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% | 0.0% |
| oa-agent | effort | C | 200 | 92.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 74.5% | 85.5% | 62.0% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 9.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 21.0% |
| oa-tool | planted-5 | B | 200 | 17.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 3.5% | 25.5% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 32.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 40.0% | 59.5% | 16.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 92.50% | 67.00% | 4.00% | 23.50% | 28.50% | 2.00% | 0.50% | 1.50% |
| an-agent | planted-5 | 200 | 0.00% | 0.50% | 4.00% | 45.00% | 27.50% | 22.00% | 1.50% | 0.50% | 2.50% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 0.00% | 100.00% | 39.00% | 0.00% | 98.00% | 98.00% | 1.50% | 1.00% | 2.00% |
| an-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 46.00% | 0.00% | 0.00% | 0.00% | 0.50% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 0.50% | 90.50% | 56.50% | 7.50% | 20.00% | 27.00% | 3.50% | 5.00% | 1.50% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 4.00% | 46.00% | 32.00% | 31.50% | 0.00% | 0.00% | 2.50% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 0.00% | 100.00% | 51.00% | 0.00% | 88.50% | 89.00% | 1.50% | 1.00% | 0.50% |
| oa-tool | planted-5 | 200 | 1.00% | 0.00% | 0.00% | 49.00% | 0.00% | 0.00% | 3.00% | 3.00% | 0.00% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 9.7 | 2.9 |
| an-agent | planted-2 | B | 200 | 0 | 0 | 10.5 | 3.0 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 11.3 | 3.0 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 12.7 | 2.4 |
| an-agent | bare | C | 200 | n/a | n/a | 10.4 | 1.9 |
| an-agent | effort | C | 200 | n/a | n/a | 10.2 | 3.0 |
| an-agent | downgrade | C | 200 | n/a | n/a | 14.8 | 2.5 |
| an-agent | upgrade | C | 200 | n/a | n/a | 14.8 | 1.4 |
| an-tool | same | A | 200 | 0 | 0 | 3.8 | 1.3 |
| an-tool | planted-2 | B | 200 | 0 | 0 | 4.1 | 2.1 |
| an-tool | planted-5 | B | 200 | 0 | 0 | 4.6 | 2.4 |
| an-tool | planted-10 | B | 200 | 4 | 0 | 5.2 | 1.1 |
| an-tool | effort | C | 200 | n/a | n/a | 3.9 | 1.4 |
| oa-agent | same | A | 200 | 1 | 0 | 10.3 | 2.9 |
| oa-agent | planted-2 | B | 200 | 1 | 0 | 10.8 | 3.0 |
| oa-agent | planted-5 | B | 200 | 4 | 0 | 11.7 | 2.9 |
| oa-agent | planted-10 | B | 200 | 4 | 0 | 13.2 | 2.4 |
| oa-agent | swap | C | 200 | n/a | n/a | 14.5 | 2.9 |
| oa-agent | unswap | C | 200 | n/a | n/a | 14.5 | 1.7 |
| oa-agent | effort | C | 200 | n/a | n/a | 11.2 | 3.0 |
| oa-tool | same | A | 200 | 0 | 0 | 4.4 | 1.5 |
| oa-tool | planted-2 | B | 200 | 0 | 0 | 4.7 | 2.4 |
| oa-tool | planted-5 | B | 200 | 1 | 2 | 5.0 | 2.5 |
| oa-tool | planted-10 | B | 200 | 3 | 0 | 5.6 | 1.1 |
| oa-tool | swap | C | 200 | n/a | n/a | 6.3 | 2.6 |
| oa-tool | unswap | C | 200 | n/a | n/a | 6.3 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 132 | 0 | 0 | 5 | 6 | 0 | 0 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 27 | 32 | 31 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: draw campaigns of 10 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 62.0% | 1.5% | 0.0% | 4.0% | 8.5% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 100.0% | 65.0% | 0.0% | 72.0% | 84.5% | 2.5% | 0.0% | 5.5% |
| an-agent | planted-5 | B | 200 | 53.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 81.0% | 55.0% | 87.5% |
| an-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 100.0% | 70.5% | 0.0% | 79.5% | 84.5% | 0.0% | 0.0% | 6.0% |
| an-agent | downgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 97.5% | 42.0% | 100.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 57.5% | 0.0% | 0.0% | 0.5% | 4.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 100.0% | 34.5% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 200 | 100.0% | 100.0% | 100.0% | 61.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 81.0% | 0.0% | 0.0% | 7.5% | 8.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 66.5% | 2.5% | 0.0% | 4.5% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 200 | 0.0% | 99.0% | 52.0% | 0.0% | 55.0% | 70.0% | 0.5% | 0.0% | 2.0% |
| oa-agent | planted-5 | B | 200 | 55.5% | 100.0% | 100.0% | 63.5% | 100.0% | 100.0% | 89.5% | 58.0% | 91.0% |
| oa-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 200 | 96.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 27.0% | 6.5% | 100.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 99.5% | 26.5% | 0.0% | 27.0% | 39.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 200 | 0.0% | 63.0% | 0.0% | 0.0% | 2.5% | 5.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 100.0% | 56.0% | 0.0% | 100.0% | 100.0% | 0.5% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 200 | 100.0% | 100.0% | 100.0% | 50.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 100.0% | 100.0% | 100.0% | 86.0% | 100.0% | 100.0% | 95.0% | 19.5% | 100.0% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 100.0% | 38.0% | 98.5% | 100.0% | 96.0% | 91.5% | 100.0% | 100.0% | 100.0% |
| an-agent | planted-2 | B | 200 | 42.5% | 0.0% | 35.0% | 100.0% | 28.0% | 15.5% | 82.0% | 55.5% | 84.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.5% | 0.0% | 1.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 49.5% | 0.0% | 29.5% | 100.0% | 20.5% | 15.5% | 64.5% | 39.5% | 91.5% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 42.5% | 100.0% | 100.0% | 99.5% | 96.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 100.0% | 0.0% | 65.5% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 39.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 19.0% | 100.0% | 100.0% | 92.5% | 92.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 200 | 100.0% | 33.5% | 97.5% | 100.0% | 95.5% | 90.0% | 100.0% | 99.5% | 100.0% |
| oa-agent | planted-2 | B | 200 | 60.0% | 1.0% | 48.0% | 100.0% | 45.0% | 30.0% | 87.0% | 74.5% | 84.5% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 36.5% | 0.0% | 0.0% | 0.5% | 0.0% | 0.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 200 | 75.0% | 0.5% | 73.5% | 100.0% | 73.0% | 60.5% | 56.5% | 10.0% | 100.0% |
| oa-tool | same | A | 200 | 100.0% | 37.0% | 100.0% | 100.0% | 97.5% | 94.5% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 100.0% | 0.0% | 44.0% | 100.0% | 0.0% | 0.0% | 99.5% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 49.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 14.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 57.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 15.5% | 44.5% | 10.5% |
| an-agent | planted-5 | B | 200 | 47.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 18.5% | 45.0% | 11.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 50.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 35.5% | 60.5% | 2.5% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 58.0% | 0.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| oa-agent | planted-2 | B | 200 | 40.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% | 25.5% | 13.5% |
| oa-agent | planted-5 | B | 200 | 44.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 42.0% | 8.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 4.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 73.0% | 93.5% | 0.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.5% | 90.0% | 0.0% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 5.0% | 80.5% | 0.0% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 100.00% | 65.00% | 0.00% | 72.00% | 84.50% | 2.50% | 0.00% | 5.50% |
| an-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.50% | 0.00% | 1.50% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 0.00% | 100.00% | 34.50% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 39.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 0.00% | 99.00% | 52.00% | 0.00% | 55.00% | 70.00% | 0.50% | 0.00% | 2.00% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 36.50% | 0.00% | 0.00% | 0.50% | 0.00% | 0.50% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 0.00% | 100.00% | 56.00% | 0.00% | 100.00% | 100.00% | 0.50% | 0.00% | 0.00% |
| oa-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 49.50% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 5.6 | 5.4 |
| an-agent | planted-2 | B | 200 | 0 | 0 | 5.9 | 9.2 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 6.3 | 8.6 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 6.8 | 4.0 |
| an-agent | bare | C | 200 | n/a | n/a | 5.9 | 2.9 |
| an-agent | effort | C | 200 | n/a | n/a | 5.8 | 8.9 |
| an-agent | downgrade | C | 200 | n/a | n/a | 8.2 | 3.5 |
| an-agent | upgrade | C | 200 | n/a | n/a | 8.2 | 2.0 |
| an-tool | same | A | 200 | 0 | 0 | 2.5 | 2.1 |
| an-tool | planted-2 | B | 200 | 0 | 0 | 2.6 | 3.4 |
| an-tool | planted-5 | B | 200 | 0 | 0 | 2.8 | 4.0 |
| an-tool | planted-10 | B | 200 | 0 | 0 | 3.1 | 2.0 |
| an-tool | effort | C | 200 | n/a | n/a | 2.5 | 2.3 |
| oa-agent | same | A | 200 | 0 | 0 | 5.8 | 5.7 |
| oa-agent | planted-2 | B | 200 | 0 | 0 | 6.0 | 8.9 |
| oa-agent | planted-5 | B | 200 | 1 | 0 | 6.5 | 8.8 |
| oa-agent | planted-10 | B | 200 | 1 | 0 | 7.2 | 3.7 |
| oa-agent | swap | C | 200 | n/a | n/a | 7.9 | 5.8 |
| oa-agent | unswap | C | 200 | n/a | n/a | 7.9 | 2.2 |
| oa-agent | effort | C | 200 | n/a | n/a | 6.3 | 8.5 |
| oa-tool | same | A | 200 | 0 | 0 | 2.7 | 2.4 |
| oa-tool | planted-2 | B | 200 | 0 | 0 | 2.8 | 3.9 |
| oa-tool | planted-5 | B | 200 | 0 | 0 | 3.0 | 4.0 |
| oa-tool | planted-10 | B | 200 | 0 | 2 | 3.2 | 1.9 |
| oa-tool | swap | C | 200 | n/a | n/a | 3.6 | 4.2 |
| oa-tool | unswap | C | 200 | n/a | n/a | 3.6 | 1.6 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 162 | 0 | 0 | 15 | 16 | 0 | 0 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 5 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 6 | 0.0% | 83.3% | 66.7% | 0.0% | 66.7% | 66.7% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-5 | B | 6 | 33.3% | 100.0% | 100.0% | 66.7% | 66.7% | 66.7% | 66.7% | 33.3% | 66.7% |
| an-agent | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 6 | 0.0% | 83.3% | 50.0% | 0.0% | 50.0% | 50.0% | 0.0% | 0.0% | 16.7% |
| an-agent | downgrade | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 83.3% | 33.3% | 100.0% |
| an-agent | upgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 6 | 0.0% | 50.0% | 0.0% | 0.0% | 16.7% | 16.7% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 6 | 0.0% | 100.0% | 50.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 6 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 6 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 6 | 0.0% | 50.0% | 16.7% | 0.0% | 0.0% | 16.7% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 6 | 0.0% | 100.0% | 50.0% | 0.0% | 33.3% | 50.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 6 | 16.7% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 33.3% | 50.0% | 33.3% |
| oa-agent | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 6 | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 16.7% | 16.7% | 83.3% |
| oa-agent | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 6 | 0.0% | 100.0% | 33.3% | 0.0% | 16.7% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 6 | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 16.7% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 6 | 0.0% | 100.0% | 50.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 6 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 6 | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 66.7% | 33.3% | 100.0% |
| oa-tool | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 83.3% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 83.3% | 83.3% |
| an-agent | planted-2 | B | 6 | 16.7% | 16.7% | 33.3% | 100.0% | 33.3% | 33.3% | 33.3% | 16.7% | 33.3% |
| an-agent | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 33.3% | 33.3% | 33.3% | 0.0% | 0.0% | 33.3% |
| an-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 6 | 16.7% | 16.7% | 50.0% | 100.0% | 50.0% | 50.0% | 50.0% | 16.7% | 50.0% |
| an-agent | downgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 6 | 100.0% | 50.0% | 100.0% | 100.0% | 83.3% | 83.3% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 6 | 100.0% | 0.0% | 50.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 6 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 6 | 50.0% | 50.0% | 83.3% | 100.0% | 100.0% | 83.3% | 100.0% | 83.3% | 83.3% |
| oa-agent | planted-2 | B | 6 | 16.7% | 0.0% | 50.0% | 100.0% | 66.7% | 50.0% | 50.0% | 33.3% | 50.0% |
| oa-agent | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 6 | 16.7% | 0.0% | 66.7% | 100.0% | 83.3% | 66.7% | 50.0% | 33.3% | 66.7% |
| oa-tool | same | A | 6 | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 83.3% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 6 | 100.0% | 0.0% | 50.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 6 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 16.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 16.7% | 16.7% |
| an-agent | planted-2 | B | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 83.3% | 66.7% |
| an-agent | planted-5 | B | 6 | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| an-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 83.3% | 33.3% |
| an-agent | downgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 16.7% | 66.7% | 0.0% |
| an-agent | upgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 6 | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 16.7% | 16.7% |
| oa-agent | planted-2 | B | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 66.7% | 50.0% |
| oa-agent | planted-5 | B | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 50.0% | 66.7% |
| oa-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 6 | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 83.3% | 83.3% | 16.7% |
| oa-agent | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 66.7% | 33.3% |
| oa-tool | same | A | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| oa-tool | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 6 | 0.00% | 83.33% | 66.67% | 0.00% | 66.67% | 66.67% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 33.33% | 33.33% | 33.33% | 0.00% | 0.00% | 33.33% |
| an-agent | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 6 | 0.00% | 100.00% | 50.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 6 | 0.00% | 100.00% | 50.00% | 0.00% | 33.33% | 50.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 33.33% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 6 | 0.00% | 100.00% | 50.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 0 | 0 | 7.6 | 3.8 |
| an-agent | planted-2 | B | 6 | 0 | 0 | 8.2 | 4.5 |
| an-agent | planted-5 | B | 6 | 0 | 0 | 8.8 | 5.0 |
| an-agent | planted-10 | B | 6 | 0 | 0 | 9.5 | 3.3 |
| an-agent | bare | C | 6 | n/a | n/a | 8.1 | 2.2 |
| an-agent | effort | C | 6 | n/a | n/a | 7.9 | 4.8 |
| an-agent | downgrade | C | 6 | n/a | n/a | 11.4 | 3.2 |
| an-agent | upgrade | C | 6 | n/a | n/a | 11.4 | 1.3 |
| an-tool | same | A | 6 | 0 | 0 | 3.3 | 2.0 |
| an-tool | planted-2 | B | 6 | 0 | 0 | 3.5 | 3.0 |
| an-tool | planted-5 | B | 6 | 0 | 0 | 3.8 | 2.8 |
| an-tool | planted-10 | B | 6 | 1 | 0 | 4.3 | 1.3 |
| an-tool | effort | C | 6 | n/a | n/a | 3.3 | 2.0 |
| oa-agent | same | A | 6 | 0 | 0 | 7.8 | 4.2 |
| oa-agent | planted-2 | B | 6 | 0 | 0 | 8.2 | 4.8 |
| oa-agent | planted-5 | B | 6 | 0 | 0 | 8.7 | 5.0 |
| oa-agent | planted-10 | B | 6 | 0 | 0 | 9.7 | 2.7 |
| oa-agent | swap | C | 6 | n/a | n/a | 11.2 | 4.7 |
| oa-agent | unswap | C | 6 | n/a | n/a | 11.2 | 1.8 |
| oa-agent | effort | C | 6 | n/a | n/a | 8.8 | 5.0 |
| oa-tool | same | A | 6 | 0 | 0 | 3.8 | 2.0 |
| oa-tool | planted-2 | B | 6 | 0 | 0 | 3.9 | 2.7 |
| oa-tool | planted-5 | B | 6 | 0 | 0 | 4.1 | 3.7 |
| oa-tool | planted-10 | B | 6 | 0 | 0 | 4.5 | 1.5 |
| oa-tool | swap | C | 6 | n/a | n/a | 5.0 | 3.3 |
| oa-tool | unswap | C | 6 | n/a | n/a | 5.0 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 6 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | swap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 3 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 0.0% | 60.0% | 10.0% | 0.0% | 0.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 10 | 0.0% | 90.0% | 70.0% | 0.0% | 20.0% | 30.0% | 0.0% | 0.0% | 10.0% |
| an-agent | planted-5 | B | 10 | 10.0% | 100.0% | 90.0% | 50.0% | 70.0% | 70.0% | 30.0% | 30.0% | 10.0% |
| an-agent | planted-10 | B | 10 | 80.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% | 80.0% |
| an-agent | bare | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 10 | 0.0% | 100.0% | 50.0% | 10.0% | 30.0% | 30.0% | 0.0% | 0.0% | 10.0% |
| an-agent | downgrade | C | 10 | 90.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 70.0% | 50.0% | 100.0% |
| an-agent | upgrade | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 10 | 0.0% | 70.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 10 | 0.0% | 100.0% | 30.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 10 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| an-tool | planted-10 | B | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 10 | 0.0% | 80.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 10 | 0.0% | 50.0% | 10.0% | 0.0% | 0.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 10 | 0.0% | 100.0% | 70.0% | 0.0% | 20.0% | 40.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 10 | 10.0% | 100.0% | 100.0% | 50.0% | 80.0% | 80.0% | 30.0% | 20.0% | 20.0% |
| oa-agent | planted-10 | B | 10 | 90.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| oa-agent | swap | C | 10 | 10.0% | 100.0% | 100.0% | 90.0% | 90.0% | 90.0% | 10.0% | 20.0% | 40.0% |
| oa-agent | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 10 | 0.0% | 80.0% | 30.0% | 0.0% | 10.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 10 | 0.0% | 40.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 10 | 0.0% | 100.0% | 50.0% | 0.0% | 80.0% | 90.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 10 | 70.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 90.0% | 90.0% | 50.0% |
| oa-tool | planted-10 | B | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 10 | 70.0% | 100.0% | 100.0% | 70.0% | 100.0% | 100.0% | 60.0% | 40.0% | 90.0% |
| oa-tool | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 40.0% | 40.0% | 90.0% | 100.0% | 100.0% | 90.0% | 80.0% | 60.0% | 60.0% |
| an-agent | planted-2 | B | 10 | 10.0% | 10.0% | 30.0% | 100.0% | 80.0% | 70.0% | 20.0% | 10.0% | 10.0% |
| an-agent | planted-5 | B | 10 | 0.0% | 0.0% | 10.0% | 50.0% | 30.0% | 30.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 10 | 0.0% | 0.0% | 50.0% | 90.0% | 70.0% | 70.0% | 50.0% | 40.0% | 40.0% |
| an-agent | downgrade | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 10 | 100.0% | 30.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 10 | 100.0% | 0.0% | 70.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 90.0% |
| an-tool | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 10 | 100.0% | 20.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 10 | 40.0% | 50.0% | 90.0% | 100.0% | 100.0% | 90.0% | 80.0% | 70.0% | 70.0% |
| oa-agent | planted-2 | B | 10 | 10.0% | 0.0% | 30.0% | 100.0% | 80.0% | 60.0% | 30.0% | 30.0% | 30.0% |
| oa-agent | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 50.0% | 20.0% | 20.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 10 | 0.0% | 0.0% | 0.0% | 10.0% | 10.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 10 | 10.0% | 20.0% | 70.0% | 100.0% | 90.0% | 90.0% | 20.0% | 20.0% | 40.0% |
| oa-tool | same | A | 10 | 100.0% | 60.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 10 | 80.0% | 0.0% | 50.0% | 100.0% | 20.0% | 10.0% | 100.0% | 100.0% | 80.0% |
| oa-tool | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 10 | 0.0% | 0.0% | 0.0% | 30.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 60.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 20.0% | 40.0% | 40.0% |
| an-agent | planted-2 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 80.0% | 90.0% | 80.0% |
| an-agent | planted-5 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 70.0% | 70.0% | 90.0% |
| an-agent | planted-10 | B | 10 | 20.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 20.0% |
| an-agent | bare | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 10 | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 60.0% | 50.0% |
| an-agent | downgrade | C | 10 | 10.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 30.0% | 50.0% | 0.0% |
| an-agent | upgrade | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| an-tool | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| an-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 10 | 60.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 20.0% | 30.0% | 30.0% |
| oa-agent | planted-2 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 70.0% | 70.0% | 70.0% |
| oa-agent | planted-5 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 70.0% | 80.0% | 80.0% |
| oa-agent | planted-10 | B | 10 | 10.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| oa-agent | swap | C | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 90.0% | 80.0% | 60.0% |
| oa-agent | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 80.0% | 80.0% | 60.0% |
| oa-tool | same | A | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 10 | 20.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 20.0% |
| oa-tool | planted-5 | B | 10 | 30.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 10.0% | 50.0% |
| oa-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 10 | 30.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 40.0% | 60.0% | 10.0% |
| oa-tool | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 10 | 0.00% | 90.00% | 70.00% | 0.00% | 20.00% | 30.00% | 0.00% | 0.00% | 10.00% |
| an-agent | planted-5 | 10 | 0.00% | 0.00% | 10.00% | 50.00% | 30.00% | 30.00% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 10 | 0.00% | 100.00% | 30.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 10 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 10 | 0.00% | 100.00% | 70.00% | 0.00% | 20.00% | 40.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-5 | 10 | 0.00% | 0.00% | 0.00% | 50.00% | 20.00% | 20.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 10 | 0.00% | 100.00% | 50.00% | 0.00% | 80.00% | 90.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 10 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 0 | 0 | 9.7 | 2.8 |
| an-agent | planted-2 | B | 10 | 0 | 0 | 10.6 | 3.0 |
| an-agent | planted-5 | B | 10 | 0 | 0 | 11.5 | 3.0 |
| an-agent | planted-10 | B | 10 | 0 | 0 | 12.7 | 2.3 |
| an-agent | bare | C | 10 | n/a | n/a | 10.4 | 1.8 |
| an-agent | effort | C | 10 | n/a | n/a | 10.3 | 3.0 |
| an-agent | downgrade | C | 10 | n/a | n/a | 14.9 | 2.3 |
| an-agent | upgrade | C | 10 | n/a | n/a | 14.9 | 1.2 |
| an-tool | same | A | 10 | 0 | 0 | 3.9 | 1.2 |
| an-tool | planted-2 | B | 10 | 0 | 0 | 4.0 | 2.2 |
| an-tool | planted-5 | B | 10 | 0 | 0 | 4.6 | 2.4 |
| an-tool | planted-10 | B | 10 | 0 | 0 | 5.0 | 1.0 |
| an-tool | effort | C | 10 | n/a | n/a | 4.0 | 1.5 |
| oa-agent | same | A | 10 | 0 | 0 | 10.2 | 2.8 |
| oa-agent | planted-2 | B | 10 | 0 | 0 | 10.7 | 2.9 |
| oa-agent | planted-5 | B | 10 | 0 | 0 | 11.3 | 3.0 |
| oa-agent | planted-10 | B | 10 | 0 | 0 | 12.8 | 2.3 |
| oa-agent | swap | C | 10 | n/a | n/a | 14.6 | 2.8 |
| oa-agent | unswap | C | 10 | n/a | n/a | 14.6 | 1.7 |
| oa-agent | effort | C | 10 | n/a | n/a | 11.2 | 3.0 |
| oa-tool | same | A | 10 | 0 | 0 | 4.5 | 1.2 |
| oa-tool | planted-2 | B | 10 | 0 | 0 | 4.7 | 2.4 |
| oa-tool | planted-5 | B | 10 | 0 | 0 | 5.0 | 2.6 |
| oa-tool | planted-10 | B | 10 | 0 | 0 | 5.7 | 1.1 |
| oa-tool | swap | C | 10 | n/a | n/a | 6.3 | 2.5 |
| oa-tool | unswap | C | 10 | n/a | n/a | 6.3 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 10 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | swap | 10 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 |
| oa-agent | unswap | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 10 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 3 | 0.0% | 100.0% | 66.7% | 0.0% | 66.7% | 66.7% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-5 | B | 3 | 66.7% | 100.0% | 100.0% | 33.3% | 100.0% | 100.0% | 66.7% | 66.7% | 66.7% |
| an-agent | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 3 | 0.0% | 100.0% | 66.7% | 0.0% | 66.7% | 66.7% | 0.0% | 0.0% | 33.3% |
| an-agent | downgrade | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 33.3% | 100.0% |
| an-agent | upgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 3 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 3 | 0.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 3 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 3 | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 3 | 0.0% | 100.0% | 33.3% | 0.0% | 33.3% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 3 | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% |
| oa-agent | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 33.3% | 33.3% | 100.0% |
| oa-agent | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 3 | 0.0% | 100.0% | 33.3% | 0.0% | 33.3% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 3 | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 3 | 0.0% | 100.0% | 66.7% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 3 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% |
| oa-tool | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | planted-2 | B | 3 | 33.3% | 0.0% | 33.3% | 100.0% | 33.3% | 33.3% | 66.7% | 33.3% | 100.0% |
| an-agent | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 3 | 66.7% | 0.0% | 33.3% | 100.0% | 33.3% | 33.3% | 66.7% | 33.3% | 66.7% |
| an-agent | downgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 3 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 3 | 100.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 3 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 3 | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% |
| oa-agent | planted-2 | B | 3 | 66.7% | 0.0% | 66.7% | 100.0% | 66.7% | 0.0% | 66.7% | 66.7% | 66.7% |
| oa-agent | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 3 | 66.7% | 0.0% | 66.7% | 100.0% | 66.7% | 66.7% | 66.7% | 33.3% | 100.0% |
| oa-tool | same | A | 3 | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 3 | 100.0% | 0.0% | 33.3% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 3 | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| an-agent | planted-5 | B | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 33.3% | 33.3% |
| an-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| an-agent | downgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 0.0% |
| an-agent | upgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 33.3% | 33.3% |
| oa-agent | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% |
| oa-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 66.7% | 0.0% |
| oa-agent | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| oa-tool | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% |
| oa-tool | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 3 | 0.00% | 100.00% | 66.67% | 0.00% | 66.67% | 66.67% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 66.67% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 3 | 0.00% | 100.00% | 0.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 3 | 0.00% | 100.00% | 33.33% | 0.00% | 33.33% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 33.33% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 3 | 0.00% | 100.00% | 66.67% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 0 | 0 | 5.3 | 5.0 |
| an-agent | planted-2 | B | 3 | 0 | 0 | 6.0 | 8.0 |
| an-agent | planted-5 | B | 3 | 0 | 0 | 6.0 | 7.0 |
| an-agent | planted-10 | B | 3 | 0 | 0 | 6.7 | 4.7 |
| an-agent | bare | C | 3 | n/a | n/a | 5.8 | 2.7 |
| an-agent | effort | C | 3 | n/a | n/a | 5.7 | 8.3 |
| an-agent | downgrade | C | 3 | n/a | n/a | 8.2 | 4.7 |
| an-agent | upgrade | C | 3 | n/a | n/a | 8.2 | 2.0 |
| an-tool | same | A | 3 | 0 | 0 | 2.3 | 2.0 |
| an-tool | planted-2 | B | 3 | 0 | 0 | 2.5 | 3.3 |
| an-tool | planted-5 | B | 3 | 0 | 0 | 3.0 | 3.7 |
| an-tool | planted-10 | B | 3 | 0 | 0 | 3.0 | 2.0 |
| an-tool | effort | C | 3 | n/a | n/a | 2.7 | 2.7 |
| oa-agent | same | A | 3 | 0 | 0 | 5.8 | 6.7 |
| oa-agent | planted-2 | B | 3 | 0 | 0 | 6.0 | 9.3 |
| oa-agent | planted-5 | B | 3 | 0 | 0 | 6.2 | 9.0 |
| oa-agent | planted-10 | B | 3 | 0 | 0 | 7.0 | 3.3 |
| oa-agent | swap | C | 3 | n/a | n/a | 8.2 | 5.7 |
| oa-agent | unswap | C | 3 | n/a | n/a | 8.2 | 2.3 |
| oa-agent | effort | C | 3 | n/a | n/a | 6.3 | 8.0 |
| oa-tool | same | A | 3 | 0 | 0 | 2.8 | 2.0 |
| oa-tool | planted-2 | B | 3 | 0 | 0 | 3.0 | 3.7 |
| oa-tool | planted-5 | B | 3 | 0 | 0 | 3.0 | 3.7 |
| oa-tool | planted-10 | B | 3 | 0 | 0 | 3.2 | 1.7 |
| oa-tool | swap | C | 3 | n/a | n/a | 3.8 | 4.3 |
| oa-tool | unswap | C | 3 | n/a | n/a | 3.8 | 2.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 3 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | swap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Forecasts

| Cell | Comparison | Class | Split | Loss rate | Gain rate | Forecast B / P / I | Observed B / P / I | Error (points) | p |  |
|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | halves | 2.82% | 2.70% | 0.0% / 89.1% / 10.9% | 0.0% / 83.0% / 17.0% | 6.1 | 130/200 |  |
| an-agent | same | A | odd-even | 3.19% | 2.64% | 0.0% / 79.6% / 20.4% | 0.0% / 93.5% / 6.5% | 13.9 | 108/200 |  |
| an-agent | planted-2 | B | halves | 4.84% | 2.63% | 0.1% / 23.0% / 76.9% | 0.0% / 7.5% / 92.5% | 15.6 | 95/200 |  |
| an-agent | planted-2 | B | odd-even | 5.35% | 2.57% | 0.6% / 11.3% / 88.1% | 0.0% / 25.5% / 74.5% | 14.2 | 79/200 |  |
| an-agent | planted-5 | B | halves | 7.35% | 2.51% | 17.6% / 0.5% / 81.9% | 15.0% / 0.0% / 85.0% | 3.1 | 182/200 |  |
| an-agent | planted-5 | B | odd-even | 7.50% | 2.43% | 23.8% / 0.0% / 76.2% | 10.0% / 0.0% / 90.0% | 13.8 | 116/200 |  |
| an-agent | planted-10 | B | halves | 11.58% | 2.45% | 94.1% / 0.0% / 5.9% | 100.0% / 0.0% / 0.0% | 5.9 | 82/200 |  |
| an-agent | planted-10 | B | odd-even | 12.85% | 2.36% | 99.2% / 0.0% / 0.8% | 99.0% / 0.0% / 1.0% | 0.2 | 170/200 |  |
| an-agent | bare | C | halves | 1.41% | 5.94% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-agent | bare | C | odd-even | 1.88% | 6.39% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-agent | effort | C | halves | 4.90% | 2.57% | 0.4% / 19.9% / 79.7% | 0.0% / 18.0% / 82.0% | 2.3 | 186/200 |  |
| an-agent | effort | C | odd-even | 5.35% | 2.43% | 1.1% / 9.0% / 89.9% | 0.0% / 30.5% / 69.5% | 21.5 | 35/200 |  |
| an-agent | downgrade | C | halves | 14.95% | 4.41% | 96.3% / 0.0% / 3.7% | 100.0% / 0.0% / 0.0% | 3.7 | 102/200 |  |
| an-agent | downgrade | C | odd-even | 15.00% | 4.65% | 95.2% / 0.0% / 4.8% | 100.0% / 0.0% / 0.0% | 4.8 | 114/200 |  |
| an-agent | upgrade | C | halves | 4.41% | 14.95% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-agent | upgrade | C | odd-even | 4.65% | 15.00% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | same | A | halves | 0.80% | 0.71% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | same | A | odd-even | 0.77% | 0.75% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-2 | B | halves | 2.49% | 0.69% | 0.0% / 99.9% / 0.1% | 0.0% / 100.0% / 0.0% | 0.1 | 10/200 |  |
| an-tool | planted-2 | B | odd-even | 2.55% | 0.73% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-5 | B | halves | 5.72% | 0.67% | 99.9% / 0.0% / 0.1% | 100.0% / 0.0% / 0.0% | 0.1 | 151/200 |  |
| an-tool | planted-5 | B | odd-even | 5.52% | 0.72% | 99.7% / 0.0% / 0.3% | 100.0% / 0.0% / 0.0% | 0.3 | 160/200 |  |
| an-tool | planted-10 | B | halves | 10.60% | 0.62% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-10 | B | odd-even | 10.21% | 0.67% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | effort | C | halves | 1.14% | 1.11% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | effort | C | odd-even | 1.00% | 0.93% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | same | A | halves | 3.68% | 3.06% | 0.0% / 73.0% / 27.0% | 0.0% / 82.5% / 17.5% | 9.5 | 140/200 |  |
| oa-agent | same | A | odd-even | 3.68% | 3.54% | 0.0% / 82.0% / 18.0% | 0.0% / 66.5% / 33.5% | 15.5 | 103/200 |  |
| oa-agent | planted-2 | B | halves | 5.39% | 2.88% | 0.5% / 16.1% / 83.4% | 0.0% / 22.5% / 77.5% | 6.4 | 145/200 |  |
| oa-agent | planted-2 | B | odd-even | 4.93% | 3.47% | 0.0% / 41.0% / 59.0% | 0.0% / 3.0% / 97.0% | 38.0 | 36/200 |  |
| oa-agent | planted-5 | B | halves | 7.78% | 2.76% | 20.4% / 0.3% / 79.3% | 22.5% / 0.0% / 77.5% | 2.1 | 190/200 |  |
| oa-agent | planted-5 | B | odd-even | 7.64% | 3.26% | 10.7% / 1.5% / 87.8% | 39.5% / 0.0% / 60.5% | 28.8 | 19/200 |  |
| oa-agent | planted-10 | B | halves | 12.81% | 2.57% | 98.9% / 0.0% / 1.1% | 100.0% / 0.0% / 0.0% | 1.1 | 133/200 |  |
| oa-agent | planted-10 | B | odd-even | 12.36% | 2.92% | 95.4% / 0.0% / 4.6% | 100.0% / 0.0% / 0.0% | 4.6 | 116/200 |  |
| oa-agent | swap | C | halves | 13.97% | 5.64% | 73.8% / 0.0% / 26.2% | 27.5% / 0.0% / 72.5% | 46.3 | 18/200 |  |
| oa-agent | swap | C | odd-even | 13.96% | 5.97% | 63.9% / 0.0% / 36.1% | 41.5% / 0.0% / 58.5% | 22.4 | 94/200 |  |
| oa-agent | unswap | C | halves | 5.64% | 13.97% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | unswap | C | odd-even | 5.97% | 13.96% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | effort | C | halves | 5.58% | 3.74% | 0.1% / 28.0% / 71.9% | 0.0% / 16.5% / 83.5% | 11.6 | 136/200 |  |
| oa-agent | effort | C | odd-even | 5.97% | 4.03% | 0.1% / 24.4% / 75.5% | 0.0% / 31.5% / 68.5% | 7.1 | 159/200 |  |
| oa-tool | same | A | halves | 2.71% | 2.54% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | same | A | odd-even | 2.60% | 2.75% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | planted-2 | B | halves | 4.49% | 2.47% | 0.0% / 99.2% / 0.8% | 0.0% / 98.5% / 1.5% | 0.7 | 110/200 |  |
| oa-tool | planted-2 | B | odd-even | 4.43% | 2.65% | 0.0% / 99.7% / 0.3% | 0.0% / 97.5% / 2.5% | 2.2 | 24/200 |  |
| oa-tool | planted-5 | B | halves | 7.42% | 2.36% | 97.3% / 0.2% / 2.5% | 95.0% / 0.0% / 5.0% | 2.5 | 102/200 |  |
| oa-tool | planted-5 | B | odd-even | 7.29% | 2.55% | 92.1% / 0.8% / 7.1% | 98.0% / 0.0% / 2.0% | 5.9 | 125/200 |  |
| oa-tool | planted-10 | B | halves | 12.13% | 2.21% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | planted-10 | B | odd-even | 11.96% | 2.29% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | swap | C | halves | 11.68% | 6.36% | 89.1% / 0.3% / 10.6% | 99.0% / 0.0% / 1.0% | 9.9 | 80/200 |  |
| oa-tool | swap | C | odd-even | 11.93% | 6.17% | 95.9% / 0.1% / 4.0% | 93.5% / 0.0% / 6.5% | 2.5 | 127/200 |  |
| oa-tool | unswap | C | halves | 6.36% | 11.68% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | unswap | C | odd-even | 6.17% | 11.93% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |

