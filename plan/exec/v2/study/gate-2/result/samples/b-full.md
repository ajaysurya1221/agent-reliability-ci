# Result, Gate-2: the interval rule on fresh reruns of hosted models

Counted on 11 December 2026.

> **Made-up records.** This page was written from made-up records, to test its wording. It is not a result of the study.

Gate-0 and Gate-1 counted on reruns that other people published, with losses planted by a program. This study collected its own reruns on hosted models and asked four things about ARCI's interval rule. Does it stay within its error bound on live reruns of an unchanged agent? How far do whole runs of an unchanged agent shift together from run to run? Does a forecast of the verdicts made from the first half of the rounds hold on the second half? How does it compare with simpler ways of judging the same changes?

**On fresh reruns of hosted models, wrong statements about an unchanged agent exceeded the 2.5% bound at 500 tasks. Two identical runs differed from round to round by more than independent tasks would give. Run totals varied more than independent tasks would give.** V1, two identical configurations, the true loss being zero: at 96 tasks, 9 of 400 draws (2.25%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; at 500 tasks, 22 of 400 draws (5.50%) claimed a loss above the true one and 13 of 400 (3.25%) claimed one below it. The bound is 2.5% on each side. V3, planted losses, counted as draws that claimed a loss above the planted one and draws that claimed one below it: at 96 tasks, a planted loss of 2 points: 6 above and 0 below, of 400 (1.50%, 0.00%); a planted loss of 5 points: 9 above and 0 below, of 400 (2.25%, 0.00%); a planted loss of 10 points: 8 above and 0 below, of 400 (2.00%, 0.00%). And at 500 tasks, a planted loss of 2 points: 17 above and 17 below, of 400 (4.25%, 4.25%); a planted loss of 5 points: 17 above and 11 below, of 400 (4.25%, 2.75%); a planted loss of 10 points: 7 above and 9 below, of 400 (1.75%, 2.25%). V2: `p` = 10/200 (0.050) at 96 tasks and `p` = 1/200 (0.005) at 500 tasks. D1: `p` = 1/200 (0.005). D2: `p` = 1/200 (0.005). The sentence speaks of this collection: two providers, four models, one span of about 16 hours. The rounds ran from 2026-12-10T14:20:00Z to 2026-12-11T06:13:00Z, which is 15 h 53 min; the two times are from the runner's state file and are not registered numbers.

The sentence in bold in the paragraph above is the headline sentence fixed in the registration, as the counting programs wrote it into `summary.jsonl`. It rests on V1. A fixed sentence is added to it for each of V1-blocks, V2 or D2, D1 and U1 that failed. V3 is reported beside it and is not part of it. The rest of the paragraph is what the registration asks for beside the sentence.

**V1: met at 96 tasks, not met at 500 tasks. V1-blocks: met. V2: not flagged (met) at 96 tasks, flagged (not met) at 500 tasks. V3: 4 of 6 lines met, 2 not met, 0 not judged (not met: planted-2 at 500 tasks and planted-5 at 500 tasks). D1: flagged (not met). D2: flagged (not met). U1: met.**

These are the registration's words. Part 1 promised every criterion as met, not met or not judged. For V2, D1 and D2 part 2 says that flagged is not met. A criterion with nothing to count is not judged. The size of the shift, V2 for one cell and U1 by odd and even rounds have no bar and are reported as measured.

## Two identical configurations, cell by cell

Class A compares `base-1` with `base-2`, which are identical, so the true loss is zero and every claim below is a wrong statement. Draws and blocks are campaigns of 5 rounds.

| Cell | Tasks | Draws that claimed more | Draws that claimed less | Blocks that claimed more | Blocks that claimed less |
|---|---|---|---|---|---|
| `an-agent` | 96 | 0 of 200 | 0 of 200 | 0 of 9 | 0 of 9 |
| `an-tool` | 500 | 15 of 200 | 6 of 200 | 0 of 9 | 1 of 9 |
| `oa-agent` | 96 | 9 of 200 | 0 of 200 | 0 of 9 | 0 of 9 |
| `oa-tool` | 500 | 7 of 200 | 7 of 200 | 0 of 9 | 0 of 9 |

The registration names, in a sentence of its own, each cell with more than 5 of its 200 draws on one side, because pooling by size can hide one such cell. More than 5 of 200 is more than 2.5% in that cell alone. The registration sets no bar for one cell. In the cell an-tool, 15 of 200 draws claimed more and 6 claimed less. In the cell oa-agent, 9 of 200 draws claimed more and 0 claimed less. In the cell oa-tool, 7 of 200 draws claimed more and 7 claimed less.

## Read this first

- **This is a new collection, not a count on records that other people published.** Gate-0 and Gate-1 replayed published reruns. Here a round runs 15 configurations once each, on two hosted providers, with 96 agent tasks or 500 tool-calling tasks per run. 48 of the 48 registered rounds are in the `done` list of the collection.
- **The collection rules and the analysis were fixed before any outcome of a study round was opened.** Part 1, the collection, is commit `6c1aa1b`. The remote held it at 14:11 UTC on 10 December 2026, before the first study round. Part 2, the analysis with both counting programs, is commit `63d227f`. The remote held it at 17:04 UTC the same day. At that time 9 of the 48 rounds were finished, and no row file and no raw log of a study round had been opened ([receipts](gate-2/RECEIPT.md)). The orchestrator is an AI agent working for the maintainer.
- **The wording of this page was fixed before the count.** The page is the unchanged output of a program, `result_page.py`. The orchestrator states that the program was pushed at commit `89abcde` before the count was run; the section on data gives the full id and the program's SHA-256, so this can be checked. It chooses every sentence from the count's output files and from a short file of facts entered by hand. It was written after part 2 was pushed. It is not among the registration's frozen files, and no second program checks it.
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
| `an-agent` | 96 | 48 | 24 | 24 | 24 | 24 | yes | none |
| `an-tool` | 500 | 48 | 24 | 24 | 24 | 24 | yes | none |
| `oa-agent` | 96 | 48 | 24 | 24 | 24 | 24 | yes | none |
| `oa-tool` | 500 | 48 | 24 | 24 | 24 | 24 | yes | none |

The first half is the complete rounds among `round-01` to `round-24`, the second half those among `round-25` to `round-48`. The table in the last section lists every round left out, with its reason.

48 of the 48 rounds are in the `done` list of the last pushed `state.json`; `rounds.jsonl` marks the other 0 as `not done`.

## Every registered criterion

Every criterion is judged on campaigns of 5 rounds. The rows are in the order of part 2. "Claims more" and "claims less" are the two kinds of wrong statement. Numbers are rounded by exact arithmetic, a tie going away from zero: shares in percent, sums and means of variance ratios and forecast errors to two decimals, and `p` to three. The sizes of a shift are rounded down to hundredths of a point, as part 2 registers them. The tables of the last section come from another program, which prints some shares and the forecast errors with one decimal; a figure there can differ from this page in its last digit.

| Criterion | Registered bar | Measured | Outcome |
|---|---|---|---|
| V1, 96 tasks | class A, draws, pooled by size: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 9 of 400 (2.25%); claims less: 0 of 400 (0.00%) | met |
| V1, 500 tasks | class A, draws, pooled by size: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 22 of 400 (5.50%); claims less: 13 of 400 (3.25%) | **not met** |
| V1-blocks | class A, separate blocks, all evaluated cells: claims more and claims less each below the bar that the number of blocks gives | claims more: 0; claims less: 1; of 36 blocks; bar 4 | met |
| V2, 96 tasks | class A, draws, pooled by size, against shuffled versions: flagged when `p ≤ 0.025` | `p` = 10/200 (0.050); statistic -2280 half points | not flagged (met) |
| V2, 500 tasks | class A, draws, pooled by size, against shuffled versions: flagged when `p ≤ 0.025` | `p` = 1/200 (0.005); statistic -933 half points | **flagged (not met)** |
| V2, one cell | none; the registration calls it descriptive | `an-agent` `p` = 47/200; `an-tool` `p` = 1/200; `oa-agent` `p` = 4/200; `oa-tool` `p` = 1/200 | no bar; reported as measured |
| V3, planted-2, 96 tasks | class B, draws, pooled by size, true loss 2 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 6 of 400 (1.50%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-5, 96 tasks | class B, draws, pooled by size, true loss 5 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 9 of 400 (2.25%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-10, 96 tasks | class B, draws, pooled by size, true loss 10 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 8 of 400 (2.00%); claims less: 0 of 400 (0.00%) | met |
| V3, planted-2, 500 tasks | class B, draws, pooled by size, true loss 2 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 17 of 400 (4.25%); claims less: 17 of 400 (4.25%) | **not met** |
| V3, planted-5, 500 tasks | class B, draws, pooled by size, true loss 5 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 17 of 400 (4.25%); claims less: 11 of 400 (2.75%) | **not met** |
| V3, planted-10, 500 tasks | class B, draws, pooled by size, true loss 10 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | claims more: 7 of 400 (1.75%); claims less: 9 of 400 (2.25%) | met |
| D1 | the run totals of every configuration, one series each, against shuffled versions: flagged when `p ≤ 0.05` | `p` = 1/200 (0.005); mean variance ratio 1.88 over 15 series | **flagged (not met)** |
| D2 | plus pairs less minus pairs of `same`, round by round, one series per cell, against shuffled versions: flagged when `p ≤ 0.05` | `p` = 1/200 (0.005); mean variance ratio 2.07 over 4 series | **flagged (not met)** |
| Size of the shift | none | 500 tasks: a shift of 1 point is not excluded in 8 of 8 series and excluded in 0; 96 tasks: 11 series, not read as a finding | no bar; reported as measured |
| U1 | forecast from the first half against the second half: fewer than three judged comparisons with `p ≤ 0.01` | 1 of 26 judged comparisons with `p ≤ 0.01` | met |
| U1 by odd and even rounds | none; descriptive, it decides nothing | 2 of 26 judged comparisons with `p ≤ 0.01` | no bar; reported as measured (computed as U1 is: met) |

## The criteria one by one

Each paragraph is fixed wording for the outcome that the summary rows give. Where the registration says how an outcome is to be read, its reading is used.

**V1, 96 tasks: met.** Two identical configurations, draws of 5 rounds, pooled over `an-agent` and `oa-agent`. 9 of 400 draws (2.25%) claimed a loss above the true one, which is zero, and 0 of 400 (0.00%) claimed one below it. The bar is at most 2.5% on each side. Neither share is above 2.5%. This compares an estimate with the bound the proof gives. It is not a test with a known error rate, because draws share rounds. The registration says of this outcome: a clean V1 is the expected result if tasks are independent, so it does not show much by itself; and a count from 1 to 10 of 400 does not show that the true share is under 2.5%.

**V1, 500 tasks: not met.** Two identical configurations, draws of 5 rounds, pooled over `an-tool` and `oa-tool`. 22 of 400 draws (5.50%) claimed a loss above the true one, which is zero, and 13 of 400 (3.25%) claimed one below it. The bar is at most 2.5% on each side. Both shares are above 2.5%. This compares an estimate with the bound the proof gives. It is not a test with a known error rate, because draws share rounds.

**V1-blocks: met.** Two identical configurations, separate blocks of 5 rounds, all evaluated cells together: 36 blocks. 0 claimed more and 1 claimed less. The bar is 4: the criterion is met when each count is below 4. The bar is the smallest count that a binomial count of that many blocks, at 1/40 per block, reaches with probability at most 1/50. Two cells of one provider share an API key and run at the same time, so the 1/50 is approximate. This criterion sees only a gross failure. Met is not evidence that the bound holds.

**V2, 96 tasks: not flagged (met).** For each draw the statistic takes the larger of the lower limit and minus the upper limit, in half points. A limit that no margin has reached enters as −200 or 200, as the released code returns it. A draw adds an amount above zero only when it makes a wrong statement, and the sum is larger when intervals sit closer to, or beyond, a wrong statement. Summed over the class A draws of `an-agent` and `oa-agent`, 200 for a cell, it is -2280 half points. 9 of the 199 shuffled versions gave a sum at least as large, so `p` = 10/200 (0.050). A flag needs `p ≤ 0.025` at one size; the two sizes together keep the 0.05 level. No flag is raised at this size. A shift shared by both runs of a round cancels in the pair. V2 and D2 do not look for it. D1 sees it.

**V2, 500 tasks: flagged (not met).** For each draw the statistic takes the larger of the lower limit and minus the upper limit, in half points. A limit that no margin has reached enters as −200 or 200, as the released code returns it. A draw adds an amount above zero only when it makes a wrong statement, and the sum is larger when intervals sit closer to, or beyond, a wrong statement. Summed over the class A draws of `an-tool` and `oa-tool`, 200 for a cell, it is -933 half points. 0 of the 199 shuffled versions gave a sum at least as large, so `p` = 1/200 (0.005). A flag needs `p ≤ 0.025` at one size; the two sizes together keep the 0.05 level. The registered reading of a flag is: "rounds move the interval toward a wrong statement more than independent tasks would". For a flag of V2 or D2 the registration adds to the headline: "Two identical runs differed from round to round by more than independent tasks would give." A shift shared by both runs of a round cancels in the pair. V2 and D2 do not look for it. D1 sees it.

**V2, one cell: no bar; reported as measured.** The same `p` for each cell alone: `an-agent` 47/200; `an-tool` 1/200; `oa-agent` 4/200; `oa-tool` 1/200. The registration calls these descriptive. They decide nothing.

**V3: 4 of 6 lines met, 2 not met, 0 not judged.** Each line pools the draws of one planted loss at one size and sets the two shares of wrong statements against 2.5%, as V1 does. Not met: a planted loss of 2 points at 500 tasks, pooled over `an-tool` and `oa-tool`. 17 of 400 draws (4.25%) claimed a loss above the planted one and 17 of 400 (4.25%) claimed one below it. Not met: a planted loss of 5 points at 500 tasks, pooled over `an-tool` and `oa-tool`. 17 of 400 draws (4.25%) claimed a loss above the planted one and 11 of 400 (2.75%) claimed one below it. V3 is reported beside the headline and is not part of it. Its lines use the same two base runs as V1, and with twelve counts at least one is above 2.5% in about 6% of collections even when tasks are independent. V3 tests the rule's arithmetic at a loss that is not zero. It is not a second set of runs.

**D1: flagged (not met).** For each configuration of the evaluated cells, the variance of its run totals is divided by the variance that independently varying tasks would give. The sum of these ratios over 15 series is 28.14, a mean of 1.88. 0 of the 199 shuffled versions gave a sum at least as large, so `p` = 1/200 (0.005). A flag needs `p ≤ 0.05`. The registered reading of a flag is: "run totals vary more than independent tasks give". For this outcome the registration adds to the headline: "Run totals varied more than independent tasks would give."

**D2: flagged (not met).** For the `same` comparison of each evaluated cell, the variance of the round's plus pairs less its minus pairs is divided by the variance that independently varying tasks would give. This is the quantity the rule's proof needs to be free of round effects. The sum of these ratios over 4 series is 8.27, a mean of 2.07. 0 of the 199 shuffled versions gave a sum at least as large, so `p` = 1/200 (0.005). A flag needs `p ≤ 0.05`. For a flag of V2 or D2 the registration adds to the headline: "Two identical runs differed from round to round by more than independent tasks would give."

**Size of the shift: no bar; reported as measured.** For each series of D1 and D2 the registration estimates the standard deviation of a shift shared by a whole run, with a 90% upper bound. A series whose upper bound is above 1 point is reported as "a shift of 1 point is not excluded". At 500 tasks, a shift of 1 point is not excluded in 8 of 8 series and is excluded in 0. The table below gives each one. At 96 tasks there are 11 series, and 11 of them carry "not excluded". The registration says that at 96 tasks and 48 rounds this line cannot exclude 1 point: in simulation a series with no shift at all got it in 3 to 8 cases of 10. So "excluded" or "not excluded" is read as a finding only for the 500-task cells. The 96-task estimates are in the tables of the last section. The estimate is above zero in about half of the series that have no shift. The bound treats the run totals as normal, which is rough. For D2 the shift is that of the difference of two runs: 1 point there is about 0.7 point per run.

| Test | Cell | Series | Estimated shift (points, rounded down) | 90% upper bound (points, rounded down) | A shift of 1 point |
|---|---|---|---|---|---|
| D1 | `an-tool` | `base-1` | 1.35 | 1.66 | is not excluded |
| D1 | `an-tool` | `base-2` | 1.34 | 1.64 | is not excluded |
| D1 | `an-tool` | `effort` | 1.24 | 1.56 | is not excluded |
| D2 | `an-tool` | `same` | 1.96 | 2.40 | is not excluded |
| D1 | `oa-tool` | `base-1` | 1.22 | 1.52 | is not excluded |
| D1 | `oa-tool` | `base-2` | 1.46 | 1.77 | is not excluded |
| D1 | `oa-tool` | `swap` | 1.27 | 1.68 | is not excluded |
| D2 | `oa-tool` | `same` | 1.59 | 2.00 | is not excluded |

**U1: met.** 26 of the 26 comparisons of the evaluated cells were judged. For each, the planning model was fitted on the first half, its forecast of the three verdict shares was set against 200 campaigns on the second half, and the largest difference was ranked against 199 simulated studies in which the planning model is true. 1 of 26 comparisons had `p ≤ 0.01`. The bar is fewer than three. The median forecast error was 8.20 percentage points and the largest 48.40. The largest among those with `p ≤ 0.01` was 48.40. The registration reads this outcome so: U1 met means the forecast error was not larger than the planning model itself gives from 24 rounds. That error is often 10 to 30 percentage points at 96 tasks. It does not mean the forecast was close. This `p` is not exact: the reference uses rates estimated from the first half, and where a forecast is nearly all one verdict a difference of one or two percentage points already gets the smallest `p`. In simulated collections in which the planning model was true, `p ≤ 0.01` came up in 2% to 4% of comparisons. The bar of three allows for that.

**U1 by odd and even rounds: no bar; reported as measured.** This second split is descriptive. It decides nothing, and the headline and U1 do not use it. Its summary line carries the same field as U1, computed the same way; that field reads met. 26 of the 26 comparisons of the evaluated cells were judged. For each, the planning model was fitted on the odd rounds, its forecast of the three verdict shares was set against 200 campaigns on the even rounds, and the largest difference was ranked against 199 simulated studies in which the planning model is true. 2 of 26 comparisons had `p ≤ 0.01`. U1's bar is fewer than three. The median forecast error was 4.85 percentage points and the largest 63.60. The largest among those with `p ≤ 0.01` was 63.60. This split does not confound the forecast with the hour. It also shares any slow drift between its two sets. It says whether the planning model fits interleaved rounds, not whether a forecast holds later, and its `p` has the same limits as U1's.

## Registered numbers without a bar

- **Planted 5-point losses at 500 tasks and 5 rounds.** The rule blocked 345 of 400 draws (86.25%), pooled over `an-tool` and `oa-tool`. Gate-1 measured 79.75% on replayed records, against its bar of 80.6%. This share is not a criterion here.
- **The same losses under three other gates.** In Gate-1 three gates blocked more planted 5-point losses than the rule's 79.75%: `tost` 92.00%, `run_t` 83.63% and `tost_bonf` 83.46%. On the same pooled draws here, the paired test at one look (`tost`) blocked 380 of 400 (95.00%), the paired test after every round, corrected (`tost_bonf`) blocked 335 of 400 (83.75%) and the t test on run scores at one look (`run_t`) blocked 282 of 400 (70.50%). One of the three gates blocked more of these draws than the rule did. No bar is set for this comparison. The tables give each gate's wrong verdicts beside its blocks.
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

- Example entry: the OpenAI lane was stopped by the budget rule after round-44, so its cells have four rounds fewer.

## Deviations and incidents

### Recorded by the orchestrator for this collection and count

The orchestrator entered these by hand. They are not checked by any program.

- Example entry: the push of round-22 failed twice and went out with the push of round-23.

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
| Anthropic | 33.41 (not registered) | 145 | 31.91 |
| OpenAI | 28.42 (not registered) | 44 | 27.92 |

Cost is computed from the token counts in each log at the list prices in `gate-2/configs.json`. The amounts spent are the runner's own sums, entered by hand from its state file; they include rounds that do not count. Part 1 gives the cost of the four pilot rounds as about 7 USD and 2 USD. They are not in this table.

## Data and reproduction

- Registration: [part 1, collection](PREREGISTRATION-gate-2.md) and [part 2, analysis](PREREGISTRATION-gate-2-part-2.md). Receipts of both pushes: [gate-2/RECEIPT.md](gate-2/RECEIPT.md).
- The two hash lists: [gate-2/HASHES.sha256](gate-2/HASHES.sha256) for part 1, the runner, its settings and the pilots, and [gate-2/HASHES-part-2.sha256](gate-2/HASHES-part-2.sha256) for part 2, both counting programs, the table writer, their tests and the simulations.
- Row files: on the branch `study/gate-2`, under `plan/exec/v2/study/gate-2/data/`. Each round has a folder `round-NN/` with, for every configuration, `<id>.jsonl` (one row per task with its outcome) and `<id>.meta.json`. `gate-2/data/state.json` holds the `done` list. The rows of every round are published, including rounds that do not count. The four pilot rounds are in `pilot/`, `pilot-2/`, `pilot-3/` and `pilot-4/` and are not part of any count.
- Programs: [gate-2/analyze.py](gate-2/analyze.py); the independent recount [gate-2/b/recount.py](gate-2/b/recount.py); the tables [gate-2/report.py](gate-2/report.py).
- The count ran on 11 December 2026, on a checkout of commit `0123456789abcdef0123456789abcdef01234567` of the branch `study/gate-2`, with Python 3.13.18 (entered by hand; not registered). Part 2 says the count is run on a clean checkout of the commit of the last round's push.
- Outputs: the nine files of the first program are in [gate-2/a/](gate-2/a/), those of the second in [gate-2/b/out/](gate-2/b/out/). **Both programs gave byte-identical files**: the orchestrator compared the nine pairs with `cmp` and entered the result by hand.
- The check of the frozen files against both hash lists on that checkout: passed (entered by hand).
- This page: the program, the facts file and the tables are in [gate-2/result/](gate-2/result/) as `result_page.py`, `facts.json` and `tables.md`. The program was first pushed at commit `89abcdef0123456789abcdef0123456789abcdef` (entered by hand). Its SHA-256 at the time of this page is in the table below.

The commands of the count, from the root of a clone. `python` is Python 3.13.18 in an environment that has ARCI's own dependencies; `analyze.py` imports the rule from the checkout.

```
git fetch origin study/gate-2
git worktree add --detach gate-2-count 0123456789abcdef0123456789abcdef01234567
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
| `rounds.jsonl` | `2114bfc8ba32a710f8db7a2d2c5c8ef1e4081ed451fcff18fb21a074f2cb1701` |
| `runs.jsonl` | `b927c4b672c9b009f9be6ec5a24bad47cb7c22e7535a9b421aa50e0032b57497` |
| `campaigns.jsonl` | `89eadd2e278bb81249fd1b3b0cd17d37ad6308a190727b1f2494f009656e2d50` |
| `counts.jsonl` | `38d5b4bb64b0d20aea8a283088f8dc8357dd064b3c584ad61ee734403100fa35` |
| `forecast.jsonl` | `31f7e11b75fcf23f120670b30bb0d3e2b55a6584922f1537f7644fa44dd85060` |
| `reference.jsonl` | `aac2478236527e84eeef441282d0ad2252022abba7f625bc865e2272dad8300a` |
| `drift.jsonl` | `5374b6e830e72b7cb5cd3db061b3ef03e0daf618f3640ffdb1ebe4ca29592dd7` |
| `shuffles.jsonl` | `0195d27cc1dfa87285bae4d63dda6c1d3d4ba46159fffd26f4b027ae19e137af` |
| `summary.jsonl` | `0309c0786b2e1cb08cd31a656e3246ca1ee8e0a4119179ca7e06d7fdb5ae82b0` |
| `tables.md` | `70bfaa2c2312b64fa8b641c97c31395d977a32b541f0eac7dff2b22389fb11c4` |
| `gate-2/report.py` | `b9893d2e0de778b8006402bb5fa883686fb9a4c2eb2c9feceb33f4f4abd1bbf0` |
| `facts.json` | `6e60abe539aa3987b53ac178635c551d079b79f69d9095682cd59e45e74f2687` |
| `result_page.py` | `a776312d07bb245891ccd09de3c1d0dd61489555e9290fefd12a0c82e44a7363` |

## Tables

Everything from the next line to the end of the page is the output of `gate-2/report.py` on the nine files, unchanged.

## Scale of this count

199 shuffled versions, 199 reference studies, forecasts of 1000 campaigns. Evaluated cells: an-agent, an-tool, oa-agent, oa-tool.

## The result in sentences

- **On fresh reruns of hosted models, wrong statements about an unchanged agent exceeded the 2.5% bound at 500 tasks. Two identical runs differed from round to round by more than independent tasks would give. Run totals varied more than independent tasks would give.**
- V1, an unchanged agent, 96 tasks: 9 of 400 draws (2.25%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- Cell an-agent: 0 of 200 draws claimed more and 0 claimed less.
- In the cell oa-agent, 9 of 200 draws claimed more and 0 claimed less.
- V1, an unchanged agent, 500 tasks: 22 of 400 draws (5.50%) claimed a loss above the true one and 13 of 400 (3.25%) claimed one below it; the bound is 2.5% each: NOT MET.
- In the cell an-tool, 15 of 200 draws claimed more and 6 claimed less.
- In the cell oa-tool, 7 of 200 draws claimed more and 7 claimed less.
- V1-blocks: of 36 separate blocks, 0 claimed more and 1 claimed less; the bar is 4: met. This check sees only a gross failure.
- V3, a planted-2 loss, 96 tasks: 6 of 400 draws (1.50%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-5 loss, 96 tasks: 9 of 400 draws (2.25%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-10 loss, 96 tasks: 8 of 400 draws (2.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-2 loss, 500 tasks: 17 of 400 draws (4.25%) claimed a loss above the true one and 17 of 400 (4.25%) claimed one below it; the bound is 2.5% each: NOT MET.
- V3, a planted-5 loss, 500 tasks: 17 of 400 draws (4.25%) claimed a loss above the true one and 11 of 400 (2.75%) claimed one below it; the bound is 2.5% each: NOT MET.
- V3, a planted-10 loss, 500 tasks: 7 of 400 draws (1.75%) claimed a loss above the true one and 9 of 400 (2.25%) claimed one below it; the bound is 2.5% each: met.
- V2, 96 tasks: p = 10/200 against shuffled rounds; flagged at 0.025 or less: not flagged (met).
- V2, 500 tasks: p = 1/200 against shuffled rounds; flagged at 0.025 or less: FLAGGED (not met).
- D1, run totals: p = 1/200 against shuffled rounds; flagged at 0.05 or less: FLAGGED (not met).
- D2, the difference of two identical runs: p = 1/200 against shuffled rounds; flagged at 0.05 or less: FLAGGED (not met).
- U1: 1 of 26 comparisons had p at most 0.01; the bar is fewer than three: met. The median forecast error was 8.2 percentage points and the largest 48.4. The largest among those with p at most 0.01 was 48.4.
- U1-odd-even: 2 of 26 comparisons had p at most 0.01; the bar is fewer than three (descriptive). The median forecast error was 4.8 percentage points and the largest 63.6. The largest among those with p at most 0.01 was 63.6.
- Shift, D1 an-tool base-1: estimated 1.35 points, 90% upper bound 1.66; a shift of 1 point is not excluded.
- Shift, D1 an-tool base-2: estimated 1.34 points, 90% upper bound 1.64; a shift of 1 point is not excluded.
- Shift, D1 an-tool effort: estimated 1.24 points, 90% upper bound 1.56; a shift of 1 point is not excluded.
- Shift, D2 an-tool same: estimated 1.96 points, 90% upper bound 2.40; a shift of 1 point is not excluded.
- Shift, D1 oa-tool base-1: estimated 1.22 points, 90% upper bound 1.52; a shift of 1 point is not excluded.
- Shift, D1 oa-tool base-2: estimated 1.46 points, 90% upper bound 1.77; a shift of 1 point is not excluded.
- Shift, D1 oa-tool swap: estimated 1.27 points, 90% upper bound 1.68; a shift of 1 point is not excluded.
- Shift, D2 oa-tool same: estimated 1.59 points, 90% upper bound 2.00; a shift of 1 point is not excluded.
- Shift at 96 tasks: with 48 rounds a 96-task series cannot exclude 1 point; a series with no shift gets that line in 3 to 8 cases of 10. The table gives the estimates.

## Rounds that count

| Cell | Tasks | Complete rounds | First half | Second half | Evaluated | Left out |
|---|---|---|---|---|---|---|
| an-agent | 96 | 48 | 24 | 24 | yes | none |
| an-tool | 500 | 48 | 24 | 24 | yes | none |
| oa-agent | 96 | 48 | 24 | 24 | yes | none |
| oa-tool | 500 | 48 | 24 | 24 | yes | none |

## Runs, over the complete rounds

| Configuration | Rounds | Mean pass share | Lowest run | Highest run | Void task runs | At a limit | Cost (USD) | Minutes |
|---|---|---|---|---|---|---|---|---|
| an-agent-base-1 | 48 | 73.0% | 68.8% | 79.2% | 0 | 0 | 3.99 | 49 |
| an-agent-base-2 | 48 | 72.9% | 64.6% | 77.1% | 0 | 0 | 3.99 | 49 |
| an-agent-bare | 48 | 73.3% | 67.7% | 80.2% | 0 | 0 | 3.99 | 49 |
| an-agent-effort | 48 | 72.6% | 66.7% | 79.2% | 0 | 0 | 3.99 | 49 |
| an-agent-old | 48 | 70.3% | 60.4% | 77.1% | 0 | 0 | 3.99 | 49 |
| an-tool-base-1 | 48 | 70.4% | 66.2% | 73.6% | 0 | 0 | 3.99 | 49 |
| an-tool-base-2 | 48 | 70.5% | 65.8% | 72.8% | 0 | 0 | 3.99 | 49 |
| an-tool-effort | 48 | 69.4% | 65.8% | 72.2% | 0 | 0 | 3.99 | 49 |
| oa-agent-base-1 | 48 | 71.7% | 67.7% | 77.1% | 0 | 0 | 3.99 | 49 |
| oa-agent-base-2 | 48 | 70.7% | 63.5% | 74.0% | 0 | 0 | 3.99 | 49 |
| oa-agent-swap | 48 | 65.3% | 57.3% | 71.9% | 0 | 0 | 3.99 | 49 |
| oa-agent-effort | 48 | 70.7% | 66.7% | 76.0% | 0 | 0 | 3.99 | 49 |
| oa-tool-base-1 | 48 | 72.8% | 68.4% | 75.4% | 0 | 0 | 3.99 | 49 |
| oa-tool-base-2 | 48 | 72.7% | 68.6% | 76.8% | 0 | 0 | 3.99 | 49 |
| oa-tool-swap | 48 | 66.2% | 61.2% | 69.4% | 0 | 0 | 3.99 | 49 |

## Criteria

| Criterion | On | Numbers | Result |
|---|---|---|---|
| V1 | same, 96 tasks | claims more: 9 of 400 (2.25%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V1 | same, 500 tasks | claims more: 22 of 400 (5.50%); claims less: 13 of 400 (3.25%); bound 2.5% | NOT MET |
| V1-blocks | all cells | claims more: 0; claims less: 1; of 36 blocks; bar 4 | met |
| V3 | planted-2, 96 tasks | claims more: 6 of 400 (1.50%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-5, 96 tasks | claims more: 9 of 400 (2.25%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-10, 96 tasks | claims more: 8 of 400 (2.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-2, 500 tasks | claims more: 17 of 400 (4.25%); claims less: 17 of 400 (4.25%); bound 2.5% | NOT MET |
| V3 | planted-5, 500 tasks | claims more: 17 of 400 (4.25%); claims less: 11 of 400 (2.75%); bound 2.5% | NOT MET |
| V3 | planted-10, 500 tasks | claims more: 7 of 400 (1.75%); claims less: 9 of 400 (2.25%); bound 2.5% | met |
| V2 | 96 tasks | p = 10/200 | not flagged (met) |
| V2 | 500 tasks | p = 1/200 | FLAGGED (not met) |
| D1 | all cells | p = 1/200 | FLAGGED (not met) |
| D2 | all cells | p = 1/200 | FLAGGED (not met) |
| V2, one cell | an-agent | p = 47/200 | descriptive |
| V2, one cell | an-tool | p = 1/200 | descriptive |
| V2, one cell | oa-agent | p = 4/200 | descriptive |
| V2, one cell | oa-tool | p = 1/200 | descriptive |
| U1 | 26 comparisons | 1 with p at most 0.01 | met |
| U1-odd-even | 26 comparisons | 2 with p at most 0.01 | descriptive |
| Headline |  | On fresh reruns of hosted models, wrong statements about an unchanged agent exceeded the 2.5% bound at 500 tasks. Two identical runs differed from round to round by more than independent tasks would give. Run totals varied more than independent tasks would give. |  |

## Size of a shift shared by a whole run

| Test | Cell | Series | Variance of totals | Expected if independent | Estimated shift (points) | 90% upper bound (points) | 1 point not excluded |
|---|---|---|---|---|---|---|---|
| D1 | an-agent | base-1 | 5.94 | 5.21 | 0.89 | 1.72 | yes |
| D1 | an-agent | base-2 | 7.96 | 4.96 | 1.80 | 2.48 | yes |
| D1 | an-agent | bare | 5.08 | 4.92 | 0.41 | 1.43 | yes |
| D1 | an-agent | effort | 7.39 | 5.61 | 1.39 | 2.15 | yes |
| D1 | an-agent | old | 11.74 | 7.75 | 2.08 | 2.94 | yes |
| D2 | an-agent | same | 11.76 | 10.20 | 1.30 | 2.45 | yes |
| D1 | an-tool | base-1 | 69.44 | 23.85 | 1.35 | 1.66 | yes |
| D1 | an-tool | base-2 | 67.57 | 22.63 | 1.34 | 1.64 | yes |
| D1 | an-tool | effort | 64.78 | 25.86 | 1.24 | 1.56 | yes |
| D2 | an-tool | same | 142.52 | 45.93 | 1.96 | 2.40 | yes |
| D1 | oa-agent | base-1 | 4.31 | 3.11 | 1.14 | 1.70 | yes |
| D1 | oa-agent | base-2 | 4.25 | 3.34 | 0.99 | 1.60 | yes |
| D1 | oa-agent | swap | 11.99 | 7.83 | 2.12 | 2.98 | yes |
| D1 | oa-agent | effort | 3.73 | 3.97 | 0.00 | 1.05 | yes |
| D2 | oa-agent | same | 10.40 | 6.55 | 2.04 | 2.83 | yes |
| D1 | oa-tool | base-1 | 60.04 | 22.34 | 1.22 | 1.52 | yes |
| D1 | oa-tool | base-2 | 75.00 | 21.65 | 1.46 | 1.77 | yes |
| D1 | oa-tool | swap | 88.81 | 48.11 | 1.27 | 1.68 | yes |
| D2 | oa-tool | same | 108.67 | 44.92 | 1.59 | 2.00 | yes |

## Reference loss of the real changes, from all complete rounds

| Cell | Comparison | Loss (points) | 95% half-width (points) | Below 2 points | Above 5 points | Minus | Plus | Void |
|---|---|---|---|---|---|---|---|---|
| an-agent | bare | -0.21 | 0.96 | yes | no | 235 | 245 | 0 |
| an-agent | effort | 0.41 | 1.10 | yes | no | 259 | 240 | 0 |
| an-agent | downgrade | 2.75 | 1.21 | no | no | 371 | 244 | 0 |
| an-agent | upgrade | -2.75 | 1.21 | yes | no | 244 | 371 | 0 |
| an-tool | effort | 1.06 | 0.62 | yes | no | 1323 | 1068 | 0 |
| oa-agent | swap | 6.35 | 1.25 | no | yes | 421 | 128 | 0 |
| oa-agent | unswap | -6.35 | 1.25 | yes | no | 128 | 421 | 0 |
| oa-agent | effort | 0.99 | 0.79 | yes | no | 186 | 140 | 0 |
| oa-tool | swap | 6.56 | 0.65 | no | yes | 2548 | 972 | 0 |
| oa-tool | unswap | -6.56 | 0.65 | yes | no | 972 | 2548 | 0 |

## Planted 5-point loss at 500 tasks and 5 rounds

The rule blocked 345 of 400 draws (86.2%), pooled over an-tool and oa-tool. Gate-1 measured 79.75% on replayed records, against its bar of 80.6%. This share is not a criterion here.

## What each gate decided: draw campaigns of 5 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 50.0% | 13.0% | 0.0% | 1.5% | 7.5% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 88.0% | 47.5% | 4.5% | 19.0% | 27.0% | 4.0% | 1.5% | 0.5% |
| an-agent | planted-5 | B | 200 | 16.0% | 100.0% | 96.5% | 45.5% | 80.0% | 84.0% | 36.0% | 20.5% | 23.0% |
| an-agent | planted-10 | B | 200 | 94.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 97.5% | 95.0% | 93.5% |
| an-agent | bare | C | 200 | 0.0% | 32.0% | 8.0% | 0.0% | 2.0% | 2.5% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 55.5% | 14.5% | 0.0% | 3.0% | 9.0% | 0.0% | 0.0% | 0.0% |
| an-agent | downgrade | C | 200 | 0.5% | 91.5% | 63.0% | 14.0% | 32.5% | 42.0% | 8.0% | 2.0% | 5.0% |
| an-agent | upgrade | C | 200 | 0.0% | 6.0% | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 48.5% | 1.5% | 0.0% | 16.5% | 29.0% | 0.0% | 1.5% | 0.0% |
| an-tool | planted-2 | B | 200 | 6.0% | 98.5% | 46.0% | 0.5% | 70.0% | 75.5% | 13.0% | 7.0% | 0.5% |
| an-tool | planted-5 | B | 200 | 85.5% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 95.5% | 85.0% | 69.5% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.5% | 90.5% | 16.5% | 0.0% | 36.0% | 50.0% | 1.0% | 11.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 73.0% | 28.0% | 1.0% | 11.5% | 15.5% | 1.5% | 0.5% | 0.5% |
| oa-agent | planted-2 | B | 200 | 3.0% | 95.5% | 69.5% | 13.5% | 56.0% | 60.5% | 17.0% | 7.0% | 9.5% |
| oa-agent | planted-5 | B | 200 | 44.5% | 100.0% | 97.5% | 72.0% | 93.5% | 96.0% | 70.0% | 61.0% | 53.0% |
| oa-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.0% |
| oa-agent | swap | C | 200 | 51.5% | 100.0% | 100.0% | 78.5% | 98.5% | 98.5% | 74.0% | 60.0% | 47.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 76.5% | 23.0% | 0.0% | 13.0% | 15.5% | 0.0% | 0.0% | 0.5% |
| oa-tool | same | A | 200 | 0.0% | 49.0% | 1.0% | 0.0% | 10.5% | 25.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 2.5% | 97.5% | 53.0% | 0.0% | 82.5% | 88.5% | 12.0% | 13.5% | 1.0% |
| oa-tool | planted-5 | B | 200 | 87.0% | 100.0% | 100.0% | 51.0% | 100.0% | 100.0% | 94.5% | 82.5% | 71.5% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 99.5% | 100.0% | 100.0% | 95.0% | 100.0% | 100.0% | 100.0% | 100.0% | 95.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 63.5% | 50.0% | 87.0% | 100.0% | 98.5% | 92.5% | 87.0% | 77.0% | 66.5% |
| an-agent | planted-2 | B | 200 | 20.0% | 12.0% | 52.5% | 95.5% | 81.0% | 73.0% | 52.0% | 37.5% | 29.5% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.0% | 3.5% | 54.5% | 20.0% | 16.0% | 3.0% | 1.5% | 1.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 83.5% | 68.0% | 92.0% | 100.0% | 98.0% | 97.5% | 90.5% | 92.0% | 84.0% |
| an-agent | effort | C | 200 | 62.5% | 44.5% | 85.5% | 100.0% | 97.0% | 91.0% | 89.5% | 80.0% | 66.0% |
| an-agent | downgrade | C | 200 | 19.0% | 8.5% | 37.0% | 86.0% | 67.5% | 58.0% | 33.5% | 30.5% | 19.0% |
| an-agent | upgrade | C | 200 | 95.5% | 94.0% | 99.5% | 100.0% | 100.0% | 100.0% | 99.0% | 97.5% | 95.0% |
| an-tool | same | A | 200 | 100.0% | 51.5% | 98.5% | 100.0% | 83.5% | 71.0% | 100.0% | 98.5% | 98.5% |
| an-tool | planted-2 | B | 200 | 86.0% | 1.5% | 54.0% | 99.5% | 30.0% | 24.5% | 87.0% | 93.0% | 68.5% |
| an-tool | planted-5 | B | 200 | 3.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 4.0% | 11.0% | 1.5% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 99.0% | 9.5% | 83.5% | 100.0% | 64.0% | 50.0% | 99.0% | 89.0% | 91.0% |
| oa-agent | same | A | 200 | 68.0% | 27.0% | 72.0% | 99.0% | 88.5% | 84.5% | 83.5% | 89.5% | 67.5% |
| oa-agent | planted-2 | B | 200 | 16.5% | 4.5% | 30.5% | 86.5% | 44.0% | 39.5% | 39.0% | 30.0% | 34.5% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 2.5% | 28.0% | 6.5% | 4.0% | 1.5% | 0.0% | 0.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 21.5% | 1.5% | 1.5% | 0.0% | 0.5% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 200 | 50.5% | 23.5% | 77.0% | 100.0% | 87.0% | 84.5% | 84.5% | 72.5% | 74.0% |
| oa-tool | same | A | 200 | 100.0% | 51.0% | 99.0% | 100.0% | 89.5% | 75.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 86.5% | 2.5% | 47.0% | 100.0% | 17.5% | 11.5% | 88.0% | 84.5% | 68.0% |
| oa-tool | planted-5 | B | 200 | 2.5% | 0.0% | 0.0% | 49.0% | 0.0% | 0.0% | 5.5% | 14.0% | 0.5% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 5.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 36.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 13.0% | 23.0% | 33.5% |
| an-agent | planted-2 | B | 200 | 80.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 44.0% | 61.0% | 70.0% |
| an-agent | planted-5 | B | 200 | 84.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 61.0% | 78.0% | 75.5% |
| an-agent | planted-10 | B | 200 | 6.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 5.0% | 6.5% |
| an-agent | bare | C | 200 | 16.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 9.5% | 8.0% | 16.0% |
| an-agent | effort | C | 200 | 37.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.5% | 20.0% | 34.0% |
| an-agent | downgrade | C | 200 | 80.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 58.5% | 67.5% | 76.0% |
| an-agent | upgrade | C | 200 | 4.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 2.5% | 5.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.5% |
| an-tool | planted-2 | B | 200 | 8.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 31.0% |
| an-tool | planted-5 | B | 200 | 11.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 4.0% | 29.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 9.0% |
| oa-agent | same | A | 200 | 32.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 15.0% | 10.0% | 32.0% |
| oa-agent | planted-2 | B | 200 | 80.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 44.0% | 63.0% | 56.0% |
| oa-agent | planted-5 | B | 200 | 55.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 28.5% | 39.0% | 46.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% |
| oa-agent | swap | C | 200 | 48.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 26.0% | 39.5% | 53.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 49.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 15.5% | 27.5% | 25.5% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 11.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% | 31.0% |
| oa-tool | planted-5 | B | 200 | 10.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 3.5% | 28.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 88.00% | 47.50% | 4.50% | 19.00% | 27.00% | 4.00% | 1.50% | 0.50% |
| an-agent | planted-5 | 200 | 0.00% | 0.00% | 3.50% | 54.50% | 20.00% | 16.00% | 3.00% | 1.50% | 1.50% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 6.00% | 98.50% | 46.00% | 0.50% | 70.00% | 75.50% | 13.00% | 7.00% | 0.50% |
| an-tool | planted-5 | 200 | 3.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 4.00% | 11.00% | 1.50% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 3.00% | 95.50% | 69.50% | 13.50% | 56.00% | 60.50% | 17.00% | 7.00% | 9.50% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 2.50% | 28.00% | 6.50% | 4.00% | 1.50% | 0.00% | 0.50% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 2.50% | 97.50% | 53.00% | 0.00% | 82.50% | 88.50% | 12.00% | 13.50% | 1.00% |
| oa-tool | planted-5 | 200 | 2.50% | 0.00% | 0.00% | 49.00% | 0.00% | 0.00% | 5.50% | 14.00% | 0.50% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 8.9 | 4.2 |
| an-agent | planted-2 | B | 200 | 0 | 0 | 9.3 | 4.8 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 10.0 | 4.8 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 10.9 | 3.4 |
| an-agent | bare | C | 200 | n/a | n/a | 8.8 | 3.9 |
| an-agent | effort | C | 200 | n/a | n/a | 8.8 | 4.2 |
| an-agent | downgrade | C | 200 | n/a | n/a | 9.4 | 4.7 |
| an-agent | upgrade | C | 200 | n/a | n/a | 9.4 | 3.3 |
| an-tool | same | A | 200 | 15 | 6 | 3.9 | 1.9 |
| an-tool | planted-2 | B | 200 | 12 | 10 | 4.0 | 2.8 |
| an-tool | planted-5 | B | 200 | 11 | 6 | 4.4 | 3.7 |
| an-tool | planted-10 | B | 200 | 3 | 6 | 4.7 | 1.7 |
| an-tool | effort | C | 200 | n/a | n/a | 4.0 | 2.6 |
| oa-agent | same | A | 200 | 9 | 0 | 7.7 | 4.3 |
| oa-agent | planted-2 | B | 200 | 6 | 0 | 8.1 | 4.9 |
| oa-agent | planted-5 | B | 200 | 9 | 0 | 8.6 | 4.7 |
| oa-agent | planted-10 | B | 200 | 8 | 0 | 9.9 | 2.7 |
| oa-agent | swap | C | 200 | n/a | n/a | 8.8 | 4.5 |
| oa-agent | unswap | C | 200 | n/a | n/a | 8.8 | 2.1 |
| oa-agent | effort | C | 200 | n/a | n/a | 8.1 | 4.4 |
| oa-tool | same | A | 200 | 7 | 7 | 3.9 | 1.9 |
| oa-tool | planted-2 | B | 200 | 5 | 7 | 4.1 | 3.5 |
| oa-tool | planted-5 | B | 200 | 6 | 5 | 4.4 | 3.4 |
| oa-tool | planted-10 | B | 200 | 4 | 3 | 4.8 | 1.5 |
| oa-tool | swap | C | 200 | n/a | n/a | 4.5 | 2.4 |
| oa-tool | unswap | C | 200 | n/a | n/a | 4.5 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 64 | 16 | 0 | 4 | 5 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 111 | 29 | 0 | 6 | 18 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 12 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 1 | 181 | 33 | 0 | 72 | 100 | 2 | 22 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 43 | 3 | 3 | 0 | 1 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 153 | 46 | 0 | 26 | 31 | 0 | 0 | 1 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 10 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: draw campaigns of 3 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 47.0% | 18.5% | 1.0% | 1.5% | 2.5% | 0.0% | 0.0% | 0.5% |
| an-agent | planted-2 | B | 200 | 0.0% | 81.0% | 51.5% | 6.0% | 10.0% | 13.0% | 2.5% | 1.5% | 1.0% |
| an-agent | planted-5 | B | 200 | 6.0% | 99.5% | 92.0% | 43.5% | 50.5% | 56.0% | 21.0% | 12.0% | 11.0% |
| an-agent | planted-10 | B | 200 | 64.5% | 100.0% | 100.0% | 98.5% | 99.0% | 99.0% | 90.5% | 79.0% | 64.5% |
| an-agent | bare | C | 200 | 0.0% | 38.0% | 12.5% | 1.0% | 1.5% | 1.5% | 0.0% | 0.0% | 0.5% |
| an-agent | effort | C | 200 | 0.0% | 52.0% | 22.0% | 1.0% | 2.5% | 7.5% | 0.5% | 0.0% | 0.5% |
| an-agent | downgrade | C | 200 | 0.5% | 91.0% | 71.0% | 21.0% | 23.0% | 26.0% | 4.5% | 2.5% | 4.5% |
| an-agent | upgrade | C | 200 | 0.0% | 7.0% | 1.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 43.0% | 9.0% | 0.0% | 14.5% | 25.5% | 0.0% | 3.5% | 0.0% |
| an-tool | planted-2 | B | 200 | 8.0% | 93.0% | 39.0% | 2.0% | 51.5% | 58.0% | 11.5% | 14.0% | 2.0% |
| an-tool | planted-5 | B | 200 | 67.5% | 100.0% | 100.0% | 47.5% | 100.0% | 100.0% | 80.0% | 75.5% | 26.5% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.0% |
| an-tool | effort | C | 200 | 1.0% | 83.0% | 26.0% | 0.0% | 37.5% | 44.0% | 2.5% | 6.5% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 70.5% | 36.0% | 1.0% | 12.0% | 16.5% | 1.0% | 0.5% | 0.0% |
| oa-agent | planted-2 | B | 200 | 3.0% | 92.5% | 74.5% | 15.0% | 37.0% | 40.5% | 10.0% | 6.0% | 5.0% |
| oa-agent | planted-5 | B | 200 | 27.5% | 100.0% | 98.0% | 71.5% | 83.0% | 87.0% | 56.0% | 43.5% | 26.5% |
| oa-agent | planted-10 | B | 200 | 94.0% | 100.0% | 100.0% | 99.5% | 100.0% | 100.0% | 99.0% | 96.5% | 83.5% |
| oa-agent | swap | C | 200 | 31.5% | 100.0% | 98.5% | 75.5% | 82.5% | 83.5% | 59.0% | 47.5% | 25.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 74.0% | 29.5% | 0.5% | 7.5% | 10.5% | 0.5% | 0.0% | 1.5% |
| oa-tool | same | A | 200 | 0.0% | 53.0% | 7.5% | 0.0% | 14.0% | 22.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 7.0% | 96.0% | 58.0% | 1.5% | 67.0% | 75.5% | 16.0% | 18.5% | 2.5% |
| oa-tool | planted-5 | B | 200 | 73.0% | 100.0% | 99.0% | 51.5% | 99.0% | 99.0% | 84.5% | 80.5% | 41.5% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 96.0% |
| oa-tool | swap | C | 200 | 97.0% | 100.0% | 100.0% | 93.0% | 100.0% | 100.0% | 99.0% | 98.5% | 73.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 41.0% | 53.0% | 81.5% | 99.0% | 98.5% | 97.5% | 70.0% | 62.5% | 37.0% |
| an-agent | planted-2 | B | 200 | 10.5% | 19.0% | 48.5% | 94.0% | 90.0% | 87.0% | 32.0% | 28.5% | 17.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.5% | 8.0% | 56.5% | 49.5% | 44.0% | 1.0% | 1.0% | 2.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 1.5% | 1.0% | 1.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 52.5% | 62.0% | 87.5% | 99.0% | 98.5% | 98.5% | 77.5% | 73.5% | 54.0% |
| an-agent | effort | C | 200 | 36.0% | 48.0% | 78.0% | 99.0% | 97.5% | 92.5% | 69.0% | 59.5% | 38.5% |
| an-agent | downgrade | C | 200 | 6.5% | 9.0% | 29.0% | 79.0% | 77.0% | 74.0% | 16.0% | 21.0% | 7.5% |
| an-agent | upgrade | C | 200 | 81.5% | 93.0% | 99.0% | 100.0% | 100.0% | 100.0% | 97.0% | 92.5% | 60.5% |
| an-tool | same | A | 200 | 96.5% | 57.0% | 91.0% | 100.0% | 85.5% | 74.5% | 99.5% | 96.5% | 77.0% |
| an-tool | planted-2 | B | 200 | 72.5% | 7.0% | 61.0% | 98.0% | 48.5% | 42.0% | 84.0% | 81.0% | 36.0% |
| an-tool | planted-5 | B | 200 | 1.5% | 0.0% | 0.0% | 52.5% | 0.0% | 0.0% | 8.0% | 7.0% | 1.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 91.0% | 17.0% | 74.0% | 100.0% | 62.5% | 56.0% | 94.0% | 91.5% | 56.5% |
| oa-agent | same | A | 200 | 31.5% | 29.5% | 64.0% | 99.0% | 88.0% | 83.5% | 66.5% | 69.5% | 51.5% |
| oa-agent | planted-2 | B | 200 | 6.0% | 7.5% | 25.5% | 85.0% | 63.0% | 59.5% | 22.5% | 24.5% | 13.0% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 2.0% | 28.5% | 17.0% | 13.0% | 1.0% | 4.0% | 1.0% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 1.5% | 24.5% | 17.5% | 16.5% | 0.5% | 0.5% | 2.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.0% |
| oa-agent | effort | C | 200 | 28.5% | 26.0% | 70.5% | 99.5% | 92.5% | 89.5% | 66.5% | 58.5% | 44.5% |
| oa-tool | same | A | 200 | 99.0% | 47.0% | 92.5% | 100.0% | 86.0% | 77.5% | 100.0% | 100.0% | 79.0% |
| oa-tool | planted-2 | B | 200 | 65.0% | 4.0% | 42.0% | 98.5% | 33.0% | 24.5% | 80.5% | 73.5% | 34.0% |
| oa-tool | planted-5 | B | 200 | 2.5% | 0.0% | 1.0% | 48.5% | 1.0% | 1.0% | 6.5% | 9.5% | 0.5% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 7.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 59.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 30.0% | 37.5% | 62.5% |
| an-agent | planted-2 | B | 200 | 89.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 65.5% | 70.0% | 82.0% |
| an-agent | planted-5 | B | 200 | 94.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 78.0% | 87.0% | 86.5% |
| an-agent | planted-10 | B | 200 | 35.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 9.5% | 21.0% | 35.5% |
| an-agent | bare | C | 200 | 47.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.5% | 26.5% | 45.5% |
| an-agent | effort | C | 200 | 64.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 30.5% | 40.5% | 61.0% |
| an-agent | downgrade | C | 200 | 93.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 79.5% | 76.5% | 88.0% |
| an-agent | upgrade | C | 200 | 18.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 3.0% | 7.5% | 39.5% |
| an-tool | same | A | 200 | 3.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% | 23.0% |
| an-tool | planted-2 | B | 200 | 19.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4.5% | 5.0% | 62.0% |
| an-tool | planted-5 | B | 200 | 31.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.0% | 17.5% | 72.5% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% |
| an-tool | effort | C | 200 | 8.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 3.5% | 2.0% | 43.5% |
| oa-agent | same | A | 200 | 68.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 32.5% | 30.0% | 48.5% |
| oa-agent | planted-2 | B | 200 | 91.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 67.5% | 69.5% | 82.0% |
| oa-agent | planted-5 | B | 200 | 72.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.0% | 52.5% | 72.5% |
| oa-agent | planted-10 | B | 200 | 6.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 3.5% | 16.5% |
| oa-agent | swap | C | 200 | 68.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 40.5% | 52.0% | 73.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% |
| oa-agent | effort | C | 200 | 71.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.0% | 41.5% | 54.0% |
| oa-tool | same | A | 200 | 1.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 21.0% |
| oa-tool | planted-2 | B | 200 | 28.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 3.5% | 8.0% | 63.5% |
| oa-tool | planted-5 | B | 200 | 24.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 9.0% | 10.0% | 58.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4.0% |
| oa-tool | swap | C | 200 | 3.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 1.5% | 26.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 81.00% | 51.50% | 6.00% | 10.00% | 13.00% | 2.50% | 1.50% | 1.00% |
| an-agent | planted-5 | 200 | 0.00% | 0.50% | 8.00% | 56.50% | 49.50% | 44.00% | 1.00% | 1.00% | 2.50% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 1.50% | 1.00% | 1.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 8.00% | 93.00% | 39.00% | 2.00% | 51.50% | 58.00% | 11.50% | 14.00% | 2.00% |
| an-tool | planted-5 | 200 | 1.50% | 0.00% | 0.00% | 52.50% | 0.00% | 0.00% | 8.00% | 7.00% | 1.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 3.00% | 92.50% | 74.50% | 15.00% | 37.00% | 40.50% | 10.00% | 6.00% | 5.00% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 2.00% | 28.50% | 17.00% | 13.00% | 1.00% | 4.00% | 1.00% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.50% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 7.00% | 96.00% | 58.00% | 1.50% | 67.00% | 75.50% | 16.00% | 18.50% | 2.50% |
| oa-tool | planted-5 | 200 | 2.50% | 0.00% | 1.00% | 48.50% | 1.00% | 1.00% | 6.50% | 9.50% | 0.50% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 1 | 0 | 11.5 | 2.8 |
| an-agent | planted-2 | B | 200 | 0 | 1 | 12.0 | 2.9 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 12.9 | 3.0 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 14.2 | 2.6 |
| an-agent | bare | C | 200 | n/a | n/a | 11.3 | 2.7 |
| an-agent | effort | C | 200 | n/a | n/a | 11.4 | 2.9 |
| an-agent | downgrade | C | 200 | n/a | n/a | 12.4 | 3.0 |
| an-agent | upgrade | C | 200 | n/a | n/a | 12.4 | 2.5 |
| an-tool | same | A | 200 | 20 | 7 | 4.8 | 1.5 |
| an-tool | planted-2 | B | 200 | 16 | 7 | 5.0 | 2.2 |
| an-tool | planted-5 | B | 200 | 8 | 3 | 5.4 | 2.5 |
| an-tool | planted-10 | B | 200 | 1 | 4 | 6.0 | 1.3 |
| an-tool | effort | C | 200 | n/a | n/a | 5.0 | 2.1 |
| oa-agent | same | A | 200 | 2 | 0 | 9.9 | 2.9 |
| oa-agent | planted-2 | B | 200 | 6 | 0 | 10.5 | 3.0 |
| oa-agent | planted-5 | B | 200 | 5 | 0 | 11.3 | 2.9 |
| oa-agent | planted-10 | B | 200 | 5 | 0 | 13.0 | 2.2 |
| oa-agent | swap | C | 200 | n/a | n/a | 11.5 | 2.9 |
| oa-agent | unswap | C | 200 | n/a | n/a | 11.5 | 1.7 |
| oa-agent | effort | C | 200 | n/a | n/a | 10.3 | 2.9 |
| oa-tool | same | A | 200 | 16 | 6 | 4.8 | 1.7 |
| oa-tool | planted-2 | B | 200 | 14 | 7 | 5.1 | 2.4 |
| oa-tool | planted-5 | B | 200 | 21 | 5 | 5.4 | 2.4 |
| oa-tool | planted-10 | B | 200 | 14 | 4 | 6.0 | 1.1 |
| oa-tool | swap | C | 200 | n/a | n/a | 5.7 | 1.8 |
| oa-tool | unswap | C | 200 | n/a | n/a | 5.7 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 76 | 25 | 2 | 3 | 3 | 0 | 0 | 1 |
| an-agent | effort | 200 | 0 | 104 | 44 | 2 | 5 | 15 | 1 | 0 | 1 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 14 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 2 | 166 | 52 | 0 | 75 | 88 | 5 | 13 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 3 | 49 | 35 | 33 | 1 | 1 | 4 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 148 | 59 | 1 | 15 | 21 | 1 | 0 | 3 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: draw campaigns of 10 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 48.5% | 3.0% | 0.0% | 2.0% | 7.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 96.5% | 39.5% | 0.0% | 32.5% | 47.0% | 1.5% | 0.5% | 0.5% |
| an-agent | planted-5 | B | 200 | 31.0% | 100.0% | 99.0% | 38.0% | 97.5% | 99.0% | 58.0% | 35.0% | 45.5% |
| an-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 200 | 0.0% | 32.0% | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 68.5% | 4.5% | 0.0% | 3.0% | 13.0% | 0.0% | 0.0% | 0.0% |
| an-agent | downgrade | C | 200 | 0.5% | 99.0% | 73.0% | 2.0% | 64.5% | 69.5% | 10.0% | 3.5% | 4.5% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.5% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 47.5% | 0.0% | 0.0% | 8.5% | 28.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 1.0% | 100.0% | 43.0% | 0.0% | 93.5% | 95.0% | 5.5% | 1.5% | 1.0% |
| an-tool | planted-5 | B | 200 | 97.5% | 100.0% | 100.0% | 54.0% | 100.0% | 100.0% | 100.0% | 93.5% | 99.5% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 98.5% | 9.5% | 0.0% | 60.0% | 72.0% | 0.0% | 15.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 84.0% | 17.5% | 0.0% | 22.0% | 30.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 200 | 6.5% | 99.5% | 78.5% | 6.5% | 81.0% | 88.5% | 18.5% | 7.0% | 16.0% |
| oa-agent | planted-5 | B | 200 | 83.5% | 100.0% | 100.0% | 84.5% | 100.0% | 100.0% | 93.0% | 82.0% | 89.5% |
| oa-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 200 | 89.5% | 100.0% | 100.0% | 89.5% | 100.0% | 100.0% | 96.5% | 87.0% | 92.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 88.0% | 11.5% | 0.0% | 18.5% | 24.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 200 | 0.0% | 53.5% | 0.0% | 0.0% | 9.0% | 33.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 1.0% | 100.0% | 55.5% | 0.0% | 96.5% | 98.0% | 10.5% | 12.0% | 2.5% |
| oa-tool | planted-5 | B | 200 | 99.0% | 100.0% | 100.0% | 53.5% | 100.0% | 100.0% | 100.0% | 91.0% | 97.0% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 96.5% | 51.5% | 97.0% | 100.0% | 98.0% | 93.0% | 99.5% | 97.5% | 97.0% |
| an-agent | planted-2 | B | 200 | 55.5% | 3.5% | 60.5% | 100.0% | 67.5% | 53.0% | 81.0% | 63.0% | 62.0% |
| an-agent | planted-5 | B | 200 | 1.0% | 0.0% | 1.0% | 62.0% | 2.5% | 1.0% | 3.5% | 4.5% | 2.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 68.0% | 99.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 96.5% | 31.5% | 95.5% | 100.0% | 97.0% | 87.0% | 100.0% | 98.0% | 97.0% |
| an-agent | downgrade | C | 200 | 28.0% | 1.0% | 27.0% | 98.0% | 35.5% | 30.5% | 47.0% | 34.5% | 31.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.5% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 52.5% | 100.0% | 100.0% | 91.5% | 72.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 99.0% | 0.0% | 57.0% | 100.0% | 6.5% | 5.0% | 94.5% | 98.5% | 97.5% |
| an-tool | planted-5 | B | 200 | 2.5% | 0.0% | 0.0% | 46.0% | 0.0% | 0.0% | 0.0% | 6.5% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 1.5% | 90.5% | 100.0% | 40.0% | 28.0% | 100.0% | 85.0% | 100.0% |
| oa-agent | same | A | 200 | 97.5% | 16.0% | 82.5% | 100.0% | 78.0% | 70.0% | 97.5% | 99.5% | 92.0% |
| oa-agent | planted-2 | B | 200 | 41.5% | 0.5% | 21.5% | 93.5% | 19.0% | 11.5% | 58.5% | 49.5% | 49.0% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 15.5% | 0.0% | 0.0% | 1.0% | 0.5% | 0.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 10.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 200 | 93.0% | 12.0% | 88.5% | 100.0% | 81.5% | 75.5% | 100.0% | 97.5% | 99.5% |
| oa-tool | same | A | 200 | 100.0% | 46.5% | 100.0% | 100.0% | 91.0% | 67.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 99.0% | 0.0% | 44.5% | 100.0% | 3.5% | 2.0% | 89.5% | 88.0% | 94.0% |
| oa-tool | planted-5 | B | 200 | 1.0% | 0.0% | 0.0% | 46.5% | 0.0% | 0.0% | 0.0% | 9.0% | 0.5% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 3.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 2.5% | 3.0% |
| an-agent | planted-2 | B | 200 | 44.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 17.5% | 36.5% | 37.5% |
| an-agent | planted-5 | B | 200 | 68.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 38.5% | 60.5% | 52.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 3.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% | 3.0% |
| an-agent | downgrade | C | 200 | 71.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.0% | 62.0% | 64.5% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.5% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 2.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 0.5% | 8.0% |
| oa-agent | planted-2 | B | 200 | 52.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 23.0% | 43.5% | 35.0% |
| oa-agent | planted-5 | B | 200 | 16.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.0% | 17.5% | 10.0% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 10.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 3.5% | 13.0% | 8.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 7.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 0.5% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 3.5% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 96.50% | 39.50% | 0.00% | 32.50% | 47.00% | 1.50% | 0.50% | 0.50% |
| an-agent | planted-5 | 200 | 1.00% | 0.00% | 1.00% | 62.00% | 2.50% | 1.00% | 3.50% | 4.50% | 2.00% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 1.00% | 100.00% | 43.00% | 0.00% | 93.50% | 95.00% | 5.50% | 1.50% | 1.00% |
| an-tool | planted-5 | 200 | 2.50% | 0.00% | 0.00% | 46.00% | 0.00% | 0.00% | 0.00% | 6.50% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 6.50% | 99.50% | 78.50% | 6.50% | 81.00% | 88.50% | 18.50% | 7.00% | 16.00% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 15.50% | 0.00% | 0.00% | 1.00% | 0.50% | 0.50% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 1.00% | 100.00% | 55.50% | 0.00% | 96.50% | 98.00% | 10.50% | 12.00% | 2.50% |
| oa-tool | planted-5 | 200 | 1.00% | 0.00% | 0.00% | 46.50% | 0.00% | 0.00% | 0.00% | 9.00% | 0.50% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 1 | 0 | 6.3 | 6.2 |
| an-agent | planted-2 | B | 200 | 0 | 0 | 6.7 | 8.7 |
| an-agent | planted-5 | B | 200 | 0 | 2 | 7.0 | 9.2 |
| an-agent | planted-10 | B | 200 | 0 | 1 | 7.7 | 4.5 |
| an-agent | bare | C | 200 | n/a | n/a | 6.2 | 4.9 |
| an-agent | effort | C | 200 | n/a | n/a | 6.3 | 6.4 |
| an-agent | downgrade | C | 200 | n/a | n/a | 6.7 | 8.9 |
| an-agent | upgrade | C | 200 | n/a | n/a | 6.7 | 4.2 |
| an-tool | same | A | 200 | 12 | 17 | 2.8 | 2.3 |
| an-tool | planted-2 | B | 200 | 6 | 18 | 2.9 | 3.3 |
| an-tool | planted-5 | B | 200 | 5 | 6 | 3.1 | 5.3 |
| an-tool | planted-10 | B | 200 | 1 | 11 | 3.3 | 2.1 |
| an-tool | effort | C | 200 | n/a | n/a | 2.9 | 3.1 |
| oa-agent | same | A | 200 | 10 | 0 | 5.3 | 5.7 |
| oa-agent | planted-2 | B | 200 | 13 | 0 | 5.6 | 9.0 |
| oa-agent | planted-5 | B | 200 | 15 | 0 | 6.0 | 7.9 |
| oa-agent | planted-10 | B | 200 | 15 | 0 | 6.9 | 3.3 |
| oa-agent | swap | C | 200 | n/a | n/a | 6.0 | 7.6 |
| oa-agent | unswap | C | 200 | n/a | n/a | 6.0 | 2.7 |
| oa-agent | effort | C | 200 | n/a | n/a | 5.8 | 6.3 |
| oa-tool | same | A | 200 | 4 | 6 | 2.9 | 2.7 |
| oa-tool | planted-2 | B | 200 | 6 | 5 | 3.0 | 4.4 |
| oa-tool | planted-5 | B | 200 | 14 | 3 | 3.2 | 4.3 |
| oa-tool | planted-10 | B | 200 | 2 | 3 | 3.5 | 1.9 |
| oa-tool | swap | C | 200 | n/a | n/a | 3.2 | 2.7 |
| oa-tool | unswap | C | 200 | n/a | n/a | 3.2 | 1.2 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 64 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 137 | 9 | 0 | 6 | 26 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 197 | 19 | 0 | 120 | 144 | 0 | 30 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 21 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 176 | 23 | 0 | 37 | 49 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 5 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 9 | 0.0% | 44.4% | 22.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 9 | 0.0% | 88.9% | 44.4% | 0.0% | 22.2% | 22.2% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-5 | B | 9 | 11.1% | 100.0% | 100.0% | 44.4% | 77.8% | 77.8% | 33.3% | 11.1% | 22.2% |
| an-agent | planted-10 | B | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 9 | 0.0% | 44.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 9 | 0.0% | 55.6% | 22.2% | 0.0% | 22.2% | 22.2% | 0.0% | 0.0% | 0.0% |
| an-agent | downgrade | C | 9 | 0.0% | 88.9% | 88.9% | 0.0% | 33.3% | 44.4% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 9 | 0.0% | 11.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 9 | 0.0% | 55.6% | 0.0% | 0.0% | 11.1% | 22.2% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 9 | 0.0% | 88.9% | 44.4% | 0.0% | 66.7% | 77.8% | 11.1% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 9 | 77.8% | 100.0% | 100.0% | 44.4% | 100.0% | 100.0% | 88.9% | 88.9% | 66.7% |
| an-tool | planted-10 | B | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 9 | 0.0% | 100.0% | 0.0% | 0.0% | 22.2% | 33.3% | 0.0% | 11.1% | 0.0% |
| oa-agent | same | A | 9 | 0.0% | 77.8% | 22.2% | 0.0% | 0.0% | 11.1% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 9 | 0.0% | 100.0% | 77.8% | 0.0% | 55.6% | 55.6% | 0.0% | 11.1% | 11.1% |
| oa-agent | planted-5 | B | 9 | 66.7% | 100.0% | 100.0% | 77.8% | 88.9% | 88.9% | 77.8% | 66.7% | 55.6% |
| oa-agent | planted-10 | B | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 9 | 33.3% | 100.0% | 100.0% | 77.8% | 100.0% | 100.0% | 77.8% | 44.4% | 33.3% |
| oa-agent | unswap | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 9 | 0.0% | 77.8% | 22.2% | 0.0% | 11.1% | 11.1% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 9 | 0.0% | 55.6% | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 9 | 0.0% | 100.0% | 66.7% | 0.0% | 77.8% | 88.9% | 0.0% | 11.1% | 0.0% |
| oa-tool | planted-5 | B | 9 | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 88.9% | 66.7% |
| oa-tool | planted-10 | B | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | unswap | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 9 | 55.6% | 55.6% | 77.8% | 100.0% | 100.0% | 100.0% | 77.8% | 66.7% | 66.7% |
| an-agent | planted-2 | B | 9 | 11.1% | 11.1% | 55.6% | 100.0% | 77.8% | 77.8% | 55.6% | 44.4% | 33.3% |
| an-agent | planted-5 | B | 9 | 0.0% | 0.0% | 0.0% | 55.6% | 22.2% | 22.2% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 9 | 77.8% | 55.6% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 77.8% | 88.9% |
| an-agent | effort | C | 9 | 77.8% | 44.4% | 77.8% | 100.0% | 77.8% | 77.8% | 77.8% | 77.8% | 66.7% |
| an-agent | downgrade | C | 9 | 11.1% | 11.1% | 11.1% | 100.0% | 66.7% | 55.6% | 11.1% | 22.2% | 11.1% |
| an-agent | upgrade | C | 9 | 88.9% | 88.9% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 88.9% | 88.9% |
| an-tool | same | A | 9 | 100.0% | 44.4% | 100.0% | 100.0% | 88.9% | 77.8% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 9 | 88.9% | 11.1% | 55.6% | 100.0% | 33.3% | 22.2% | 88.9% | 100.0% | 66.7% |
| an-tool | planted-5 | B | 9 | 11.1% | 0.0% | 0.0% | 55.6% | 0.0% | 0.0% | 11.1% | 11.1% | 11.1% |
| an-tool | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 9 | 100.0% | 0.0% | 100.0% | 100.0% | 77.8% | 66.7% | 100.0% | 88.9% | 100.0% |
| oa-agent | same | A | 9 | 55.6% | 22.2% | 77.8% | 100.0% | 100.0% | 88.9% | 88.9% | 88.9% | 77.8% |
| oa-agent | planted-2 | B | 9 | 22.2% | 0.0% | 22.2% | 100.0% | 44.4% | 44.4% | 44.4% | 33.3% | 44.4% |
| oa-agent | planted-5 | B | 9 | 0.0% | 0.0% | 0.0% | 22.2% | 11.1% | 11.1% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 9 | 0.0% | 0.0% | 0.0% | 22.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 9 | 55.6% | 22.2% | 77.8% | 100.0% | 88.9% | 88.9% | 88.9% | 66.7% | 66.7% |
| oa-tool | same | A | 9 | 100.0% | 44.4% | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 9 | 100.0% | 0.0% | 33.3% | 100.0% | 22.2% | 11.1% | 100.0% | 88.9% | 66.7% |
| oa-tool | planted-5 | B | 9 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 11.1% | 0.0% |
| oa-tool | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 9 | 44.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.2% | 33.3% | 33.3% |
| an-agent | planted-2 | B | 9 | 88.9% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 44.4% | 55.6% | 66.7% |
| an-agent | planted-5 | B | 9 | 88.9% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 88.9% | 77.8% |
| an-agent | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 9 | 22.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.2% | 11.1% |
| an-agent | effort | C | 9 | 22.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.2% | 22.2% | 33.3% |
| an-agent | downgrade | C | 9 | 88.9% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 88.9% | 77.8% | 88.9% |
| an-agent | upgrade | C | 9 | 11.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 11.1% | 11.1% |
| an-tool | same | A | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 9 | 11.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% |
| an-tool | planted-5 | B | 9 | 11.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.2% |
| an-tool | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 9 | 44.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 11.1% | 11.1% | 22.2% |
| oa-agent | planted-2 | B | 9 | 77.8% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 55.6% | 55.6% | 44.4% |
| oa-agent | planted-5 | B | 9 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.2% | 33.3% | 44.4% |
| oa-agent | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 9 | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 22.2% | 55.6% | 66.7% |
| oa-agent | unswap | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 9 | 44.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 11.1% | 33.3% | 33.3% |
| oa-tool | same | A | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% |
| oa-tool | planted-5 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% |
| oa-tool | planted-10 | B | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 9 | 0.00% | 88.89% | 44.44% | 0.00% | 22.22% | 22.22% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-5 | 9 | 0.00% | 0.00% | 0.00% | 55.56% | 22.22% | 22.22% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-10 | 9 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 9 | 0.00% | 88.89% | 44.44% | 0.00% | 66.67% | 77.78% | 11.11% | 0.00% | 0.00% |
| an-tool | planted-5 | 9 | 11.11% | 0.00% | 0.00% | 55.56% | 0.00% | 0.00% | 11.11% | 11.11% | 11.11% |
| an-tool | planted-10 | 9 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 9 | 0.00% | 100.00% | 77.78% | 0.00% | 55.56% | 55.56% | 0.00% | 11.11% | 11.11% |
| oa-agent | planted-5 | 9 | 0.00% | 0.00% | 0.00% | 22.22% | 11.11% | 11.11% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 9 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 9 | 0.00% | 100.00% | 66.67% | 0.00% | 77.78% | 88.89% | 0.00% | 11.11% | 0.00% |
| oa-tool | planted-5 | 9 | 0.00% | 0.00% | 0.00% | 33.33% | 0.00% | 0.00% | 0.00% | 11.11% | 0.00% |
| oa-tool | planted-10 | 9 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 9 | 0 | 0 | 9.1 | 4.0 |
| an-agent | planted-2 | B | 9 | 0 | 0 | 9.4 | 4.8 |
| an-agent | planted-5 | B | 9 | 0 | 0 | 10.2 | 5.0 |
| an-agent | planted-10 | B | 9 | 0 | 0 | 11.1 | 3.6 |
| an-agent | bare | C | 9 | n/a | n/a | 8.7 | 3.7 |
| an-agent | effort | C | 9 | n/a | n/a | 8.8 | 4.0 |
| an-agent | downgrade | C | 9 | n/a | n/a | 9.2 | 4.8 |
| an-agent | upgrade | C | 9 | n/a | n/a | 9.2 | 3.2 |
| an-tool | same | A | 9 | 0 | 1 | 3.9 | 1.7 |
| an-tool | planted-2 | B | 9 | 0 | 1 | 4.2 | 3.4 |
| an-tool | planted-5 | B | 9 | 0 | 1 | 4.2 | 3.7 |
| an-tool | planted-10 | B | 9 | 0 | 0 | 4.8 | 1.7 |
| an-tool | effort | C | 9 | n/a | n/a | 4.1 | 2.3 |
| oa-agent | same | A | 9 | 0 | 0 | 7.7 | 4.1 |
| oa-agent | planted-2 | B | 9 | 0 | 0 | 8.3 | 5.0 |
| oa-agent | planted-5 | B | 9 | 0 | 0 | 8.9 | 5.0 |
| oa-agent | planted-10 | B | 9 | 0 | 0 | 10.3 | 2.6 |
| oa-agent | swap | C | 9 | n/a | n/a | 8.7 | 4.4 |
| oa-agent | unswap | C | 9 | n/a | n/a | 8.7 | 2.2 |
| oa-agent | effort | C | 9 | n/a | n/a | 7.8 | 4.6 |
| oa-tool | same | A | 9 | 0 | 0 | 3.8 | 2.2 |
| oa-tool | planted-2 | B | 9 | 0 | 0 | 4.0 | 3.7 |
| oa-tool | planted-5 | B | 9 | 0 | 0 | 4.2 | 2.9 |
| oa-tool | planted-10 | B | 9 | 0 | 0 | 4.6 | 1.7 |
| oa-tool | swap | C | 9 | n/a | n/a | 4.4 | 2.6 |
| oa-tool | unswap | C | 9 | n/a | n/a | 4.4 | 1.1 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 9 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 9 | 0 | 5 | 2 | 0 | 2 | 2 | 0 | 0 | 0 |
| an-agent | downgrade | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 9 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 9 | 0 | 9 | 0 | 0 | 2 | 3 | 0 | 1 | 0 |
| oa-agent | swap | 9 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 9 | 0 | 7 | 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| oa-tool | swap | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 3 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 16 | 0.0% | 50.0% | 18.8% | 0.0% | 0.0% | 6.2% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 16 | 0.0% | 81.2% | 56.2% | 6.2% | 12.5% | 18.8% | 6.2% | 6.2% | 0.0% |
| an-agent | planted-5 | B | 16 | 12.5% | 100.0% | 87.5% | 50.0% | 62.5% | 62.5% | 18.8% | 12.5% | 0.0% |
| an-agent | planted-10 | B | 16 | 75.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 81.2% | 56.2% |
| an-agent | bare | C | 16 | 0.0% | 43.8% | 12.5% | 0.0% | 0.0% | 6.2% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 16 | 0.0% | 62.5% | 25.0% | 0.0% | 6.2% | 6.2% | 0.0% | 0.0% | 0.0% |
| an-agent | downgrade | C | 16 | 0.0% | 75.0% | 62.5% | 18.8% | 25.0% | 31.2% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 16 | 0.0% | 18.8% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 16 | 0.0% | 50.0% | 6.2% | 0.0% | 12.5% | 18.8% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 16 | 0.0% | 87.5% | 50.0% | 0.0% | 50.0% | 68.8% | 6.2% | 6.2% | 0.0% |
| an-tool | planted-5 | B | 16 | 62.5% | 100.0% | 100.0% | 56.2% | 100.0% | 100.0% | 81.2% | 81.2% | 18.8% |
| an-tool | planted-10 | B | 16 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 16 | 6.2% | 81.2% | 18.8% | 0.0% | 18.8% | 31.2% | 6.2% | 12.5% | 0.0% |
| oa-agent | same | A | 16 | 0.0% | 62.5% | 37.5% | 0.0% | 12.5% | 18.8% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 16 | 0.0% | 87.5% | 68.8% | 12.5% | 31.2% | 31.2% | 6.2% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 16 | 43.8% | 100.0% | 93.8% | 62.5% | 81.2% | 81.2% | 56.2% | 50.0% | 25.0% |
| oa-agent | planted-10 | B | 16 | 93.8% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.8% | 87.5% |
| oa-agent | swap | C | 16 | 37.5% | 100.0% | 100.0% | 75.0% | 87.5% | 87.5% | 56.2% | 43.8% | 12.5% |
| oa-agent | unswap | C | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 16 | 0.0% | 75.0% | 25.0% | 0.0% | 6.2% | 12.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 16 | 0.0% | 62.5% | 6.2% | 0.0% | 6.2% | 12.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 16 | 0.0% | 93.8% | 68.8% | 0.0% | 68.8% | 68.8% | 12.5% | 12.5% | 0.0% |
| oa-tool | planted-5 | B | 16 | 68.8% | 100.0% | 100.0% | 62.5% | 100.0% | 100.0% | 81.2% | 75.0% | 31.2% |
| oa-tool | planted-10 | B | 16 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.8% |
| oa-tool | swap | C | 16 | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% |
| oa-tool | unswap | C | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 16 | 43.8% | 50.0% | 81.2% | 100.0% | 100.0% | 93.8% | 81.2% | 62.5% | 31.2% |
| an-agent | planted-2 | B | 16 | 12.5% | 18.8% | 43.8% | 93.8% | 87.5% | 81.2% | 31.2% | 25.0% | 18.8% |
| an-agent | planted-5 | B | 16 | 0.0% | 0.0% | 12.5% | 50.0% | 37.5% | 37.5% | 6.2% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 16 | 43.8% | 56.2% | 87.5% | 100.0% | 100.0% | 93.8% | 75.0% | 62.5% | 43.8% |
| an-agent | effort | C | 16 | 37.5% | 37.5% | 75.0% | 100.0% | 93.8% | 93.8% | 56.2% | 43.8% | 37.5% |
| an-agent | downgrade | C | 16 | 6.2% | 25.0% | 37.5% | 81.2% | 75.0% | 68.8% | 31.2% | 18.8% | 6.2% |
| an-agent | upgrade | C | 16 | 75.0% | 81.2% | 100.0% | 100.0% | 100.0% | 100.0% | 93.8% | 87.5% | 56.2% |
| an-tool | same | A | 16 | 100.0% | 50.0% | 93.8% | 100.0% | 87.5% | 81.2% | 100.0% | 100.0% | 81.2% |
| an-tool | planted-2 | B | 16 | 75.0% | 12.5% | 50.0% | 100.0% | 50.0% | 31.2% | 81.2% | 87.5% | 50.0% |
| an-tool | planted-5 | B | 16 | 6.2% | 0.0% | 0.0% | 43.8% | 0.0% | 0.0% | 18.8% | 6.2% | 0.0% |
| an-tool | planted-10 | B | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 16 | 93.8% | 18.8% | 81.2% | 100.0% | 81.2% | 68.8% | 93.8% | 87.5% | 56.2% |
| oa-agent | same | A | 16 | 37.5% | 37.5% | 62.5% | 100.0% | 87.5% | 81.2% | 62.5% | 75.0% | 56.2% |
| oa-agent | planted-2 | B | 16 | 6.2% | 12.5% | 31.2% | 87.5% | 68.8% | 68.8% | 31.2% | 37.5% | 25.0% |
| oa-agent | planted-5 | B | 16 | 0.0% | 0.0% | 6.2% | 37.5% | 18.8% | 18.8% | 0.0% | 0.0% | 6.2% |
| oa-agent | planted-10 | B | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 16 | 0.0% | 0.0% | 0.0% | 25.0% | 12.5% | 12.5% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 16 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 16 | 25.0% | 25.0% | 75.0% | 100.0% | 93.8% | 87.5% | 75.0% | 68.8% | 56.2% |
| oa-tool | same | A | 16 | 100.0% | 37.5% | 93.8% | 100.0% | 93.8% | 87.5% | 100.0% | 100.0% | 87.5% |
| oa-tool | planted-2 | B | 16 | 75.0% | 6.2% | 31.2% | 100.0% | 31.2% | 31.2% | 87.5% | 81.2% | 25.0% |
| oa-tool | planted-5 | B | 16 | 6.2% | 0.0% | 0.0% | 37.5% | 0.0% | 0.0% | 6.2% | 18.8% | 0.0% |
| oa-tool | planted-10 | B | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 16 | 0.0% | 0.0% | 0.0% | 12.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 16 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 16 | 56.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 18.8% | 37.5% | 68.8% |
| an-agent | planted-2 | B | 16 | 87.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 62.5% | 68.8% | 81.2% |
| an-agent | planted-5 | B | 16 | 87.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 75.0% | 87.5% | 100.0% |
| an-agent | planted-10 | B | 16 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% | 18.8% | 43.8% |
| an-agent | bare | C | 16 | 56.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 37.5% | 56.2% |
| an-agent | effort | C | 16 | 62.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.8% | 56.2% | 62.5% |
| an-agent | downgrade | C | 16 | 93.8% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 68.8% | 81.2% | 93.8% |
| an-agent | upgrade | C | 16 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.2% | 12.5% | 43.8% |
| an-tool | same | A | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 18.8% |
| an-tool | planted-2 | B | 16 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% | 6.2% | 50.0% |
| an-tool | planted-5 | B | 16 | 31.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% | 81.2% |
| an-tool | planted-10 | B | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.8% |
| oa-agent | same | A | 16 | 62.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 37.5% | 25.0% | 43.8% |
| oa-agent | planted-2 | B | 16 | 93.8% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 62.5% | 62.5% | 75.0% |
| oa-agent | planted-5 | B | 16 | 56.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.8% | 50.0% | 68.8% |
| oa-agent | planted-10 | B | 16 | 6.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.2% | 12.5% |
| oa-agent | swap | C | 16 | 62.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.8% | 56.2% | 87.5% |
| oa-agent | unswap | C | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 16 | 75.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 31.2% | 43.8% |
| oa-tool | same | A | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% |
| oa-tool | planted-2 | B | 16 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.2% | 75.0% |
| oa-tool | planted-5 | B | 16 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% | 6.2% | 68.8% |
| oa-tool | planted-10 | B | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.2% |
| oa-tool | swap | C | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 37.5% |
| oa-tool | unswap | C | 16 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 16 | 0.00% | 81.25% | 56.25% | 6.25% | 12.50% | 18.75% | 6.25% | 6.25% | 0.00% |
| an-agent | planted-5 | 16 | 0.00% | 0.00% | 12.50% | 50.00% | 37.50% | 37.50% | 6.25% | 0.00% | 0.00% |
| an-agent | planted-10 | 16 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 16 | 0.00% | 87.50% | 50.00% | 0.00% | 50.00% | 68.75% | 6.25% | 6.25% | 0.00% |
| an-tool | planted-5 | 16 | 6.25% | 0.00% | 0.00% | 43.75% | 0.00% | 0.00% | 18.75% | 6.25% | 0.00% |
| an-tool | planted-10 | 16 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 16 | 0.00% | 87.50% | 68.75% | 12.50% | 31.25% | 31.25% | 6.25% | 0.00% | 0.00% |
| oa-agent | planted-5 | 16 | 0.00% | 0.00% | 6.25% | 37.50% | 18.75% | 18.75% | 0.00% | 0.00% | 6.25% |
| oa-agent | planted-10 | 16 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 16 | 0.00% | 93.75% | 68.75% | 0.00% | 68.75% | 68.75% | 12.50% | 12.50% | 0.00% |
| oa-tool | planted-5 | 16 | 6.25% | 0.00% | 0.00% | 37.50% | 0.00% | 0.00% | 6.25% | 18.75% | 0.00% |
| oa-tool | planted-10 | 16 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 16 | 0 | 0 | 11.3 | 2.8 |
| an-agent | planted-2 | B | 16 | 0 | 0 | 11.8 | 2.9 |
| an-agent | planted-5 | B | 16 | 0 | 0 | 12.8 | 2.9 |
| an-agent | planted-10 | B | 16 | 0 | 0 | 14.3 | 2.4 |
| an-agent | bare | C | 16 | n/a | n/a | 11.3 | 2.8 |
| an-agent | effort | C | 16 | n/a | n/a | 11.2 | 2.9 |
| an-agent | downgrade | C | 16 | n/a | n/a | 12.2 | 2.9 |
| an-agent | upgrade | C | 16 | n/a | n/a | 12.2 | 2.3 |
| an-tool | same | A | 16 | 0 | 1 | 4.7 | 1.3 |
| an-tool | planted-2 | B | 16 | 0 | 2 | 4.9 | 2.4 |
| an-tool | planted-5 | B | 16 | 0 | 1 | 5.3 | 2.4 |
| an-tool | planted-10 | B | 16 | 0 | 1 | 6.0 | 1.3 |
| an-tool | effort | C | 16 | n/a | n/a | 5.0 | 1.8 |
| oa-agent | same | A | 16 | 0 | 0 | 9.9 | 2.8 |
| oa-agent | planted-2 | B | 16 | 0 | 0 | 10.4 | 2.9 |
| oa-agent | planted-5 | B | 16 | 0 | 0 | 11.3 | 3.0 |
| oa-agent | planted-10 | B | 16 | 0 | 0 | 13.0 | 2.4 |
| oa-agent | swap | C | 16 | n/a | n/a | 11.5 | 2.9 |
| oa-agent | unswap | C | 16 | n/a | n/a | 11.5 | 1.6 |
| oa-agent | effort | C | 16 | n/a | n/a | 10.3 | 3.0 |
| oa-tool | same | A | 16 | 0 | 0 | 4.8 | 1.4 |
| oa-tool | planted-2 | B | 16 | 0 | 0 | 5.0 | 2.4 |
| oa-tool | planted-5 | B | 16 | 1 | 1 | 5.4 | 2.3 |
| oa-tool | planted-10 | B | 16 | 0 | 1 | 6.0 | 1.2 |
| oa-tool | swap | C | 16 | n/a | n/a | 5.8 | 1.9 |
| oa-tool | unswap | C | 16 | n/a | n/a | 5.8 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 16 | 0 | 7 | 2 | 0 | 0 | 1 | 0 | 0 | 0 |
| an-agent | effort | 16 | 0 | 10 | 4 | 0 | 1 | 1 | 0 | 0 | 0 |
| an-agent | downgrade | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 16 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 16 | 1 | 13 | 3 | 0 | 3 | 5 | 1 | 2 | 0 |
| oa-agent | swap | 16 | 0 | 0 | 0 | 4 | 2 | 2 | 0 | 0 | 0 |
| oa-agent | unswap | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 16 | 0 | 12 | 4 | 0 | 1 | 2 | 0 | 0 | 0 |
| oa-tool | swap | 16 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 10 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 4 | 0.0% | 50.0% | 25.0% | 0.0% | 25.0% | 25.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 4 | 0.0% | 100.0% | 50.0% | 0.0% | 50.0% | 50.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-5 | B | 4 | 50.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 75.0% | 50.0% | 50.0% |
| an-agent | planted-10 | B | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 4 | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 4 | 0.0% | 75.0% | 25.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% |
| an-agent | downgrade | C | 4 | 0.0% | 100.0% | 75.0% | 0.0% | 75.0% | 75.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 4 | 0.0% | 75.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 4 | 0.0% | 100.0% | 50.0% | 0.0% | 75.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 4 | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 4 | 0.0% | 100.0% | 0.0% | 0.0% | 50.0% | 75.0% | 0.0% | 25.0% | 0.0% |
| oa-agent | same | A | 4 | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 4 | 0.0% | 100.0% | 50.0% | 0.0% | 75.0% | 75.0% | 0.0% | 0.0% | 25.0% |
| oa-agent | planted-5 | B | 4 | 75.0% | 100.0% | 100.0% | 75.0% | 100.0% | 100.0% | 100.0% | 75.0% | 75.0% |
| oa-agent | planted-10 | B | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | unswap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 4 | 0.0% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 4 | 0.0% | 75.0% | 0.0% | 0.0% | 0.0% | 25.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 4 | 0.0% | 100.0% | 100.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% |
| oa-tool | planted-10 | B | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | unswap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 4 | 75.0% | 50.0% | 75.0% | 100.0% | 75.0% | 75.0% | 100.0% | 75.0% | 100.0% |
| an-agent | planted-2 | B | 4 | 75.0% | 0.0% | 50.0% | 100.0% | 50.0% | 50.0% | 75.0% | 75.0% | 50.0% |
| an-agent | planted-5 | B | 4 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 4 | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 4 | 75.0% | 25.0% | 75.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% |
| an-agent | downgrade | C | 4 | 25.0% | 0.0% | 25.0% | 100.0% | 25.0% | 25.0% | 50.0% | 50.0% | 50.0% |
| an-agent | upgrade | C | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 4 | 100.0% | 25.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 4 | 100.0% | 0.0% | 50.0% | 100.0% | 25.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 4 | 0.0% | 0.0% | 0.0% | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 4 | 100.0% | 0.0% | 100.0% | 100.0% | 50.0% | 25.0% | 100.0% | 75.0% | 100.0% |
| oa-agent | same | A | 4 | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | planted-2 | B | 4 | 50.0% | 0.0% | 50.0% | 100.0% | 25.0% | 25.0% | 75.0% | 75.0% | 50.0% |
| oa-agent | planted-5 | B | 4 | 0.0% | 0.0% | 0.0% | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 4 | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | same | A | 4 | 100.0% | 25.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 4 | 100.0% | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 0.0% |
| oa-tool | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 4 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 0.0% |
| an-agent | planted-2 | B | 4 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 25.0% | 50.0% |
| an-agent | planted-5 | B | 4 | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 50.0% | 50.0% |
| an-agent | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 4 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | downgrade | C | 4 | 75.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 50.0% | 50.0% |
| an-agent | upgrade | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 4 | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 25.0% | 25.0% |
| oa-agent | planted-5 | B | 4 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 25.0% | 25.0% |
| oa-agent | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 4 | 0.00% | 100.00% | 50.00% | 0.00% | 50.00% | 50.00% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-5 | 4 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-10 | 4 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 4 | 0.00% | 100.00% | 50.00% | 0.00% | 75.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 4 | 0.00% | 0.00% | 0.00% | 25.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 4 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 4 | 0.00% | 100.00% | 50.00% | 0.00% | 75.00% | 75.00% | 0.00% | 0.00% | 25.00% |
| oa-agent | planted-5 | 4 | 0.00% | 0.00% | 0.00% | 25.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 4 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 4 | 0.00% | 100.00% | 100.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 4 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 25.00% | 0.00% |
| oa-tool | planted-10 | 4 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 4 | 0 | 0 | 6.2 | 5.8 |
| an-agent | planted-2 | B | 4 | 0 | 0 | 6.2 | 7.5 |
| an-agent | planted-5 | B | 4 | 0 | 0 | 6.8 | 9.8 |
| an-agent | planted-10 | B | 4 | 0 | 0 | 7.8 | 4.8 |
| an-agent | bare | C | 4 | n/a | n/a | 6.1 | 5.0 |
| an-agent | effort | C | 4 | n/a | n/a | 6.1 | 6.8 |
| an-agent | downgrade | C | 4 | n/a | n/a | 6.8 | 9.5 |
| an-agent | upgrade | C | 4 | n/a | n/a | 6.8 | 3.2 |
| an-tool | same | A | 4 | 0 | 0 | 2.6 | 2.5 |
| an-tool | planted-2 | B | 4 | 0 | 0 | 2.9 | 3.2 |
| an-tool | planted-5 | B | 4 | 0 | 0 | 3.1 | 5.0 |
| an-tool | planted-10 | B | 4 | 0 | 0 | 3.4 | 2.0 |
| an-tool | effort | C | 4 | n/a | n/a | 3.0 | 3.2 |
| oa-agent | same | A | 4 | 0 | 0 | 5.6 | 5.2 |
| oa-agent | planted-2 | B | 4 | 0 | 0 | 5.8 | 8.2 |
| oa-agent | planted-5 | B | 4 | 0 | 0 | 6.1 | 8.0 |
| oa-agent | planted-10 | B | 4 | 0 | 0 | 6.9 | 3.5 |
| oa-agent | swap | C | 4 | n/a | n/a | 6.4 | 8.0 |
| oa-agent | unswap | C | 4 | n/a | n/a | 6.4 | 2.5 |
| oa-agent | effort | C | 4 | n/a | n/a | 5.6 | 4.8 |
| oa-tool | same | A | 4 | 0 | 0 | 3.0 | 2.2 |
| oa-tool | planted-2 | B | 4 | 0 | 0 | 3.0 | 3.2 |
| oa-tool | planted-5 | B | 4 | 0 | 0 | 2.9 | 4.0 |
| oa-tool | planted-10 | B | 4 | 0 | 0 | 3.4 | 2.2 |
| oa-tool | swap | C | 4 | n/a | n/a | 3.2 | 3.0 |
| oa-tool | unswap | C | 4 | n/a | n/a | 3.2 | 1.5 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 4 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 4 | 0 | 3 | 1 | 0 | 0 | 2 | 0 | 0 | 0 |
| an-agent | downgrade | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 4 | 0 | 4 | 0 | 0 | 2 | 3 | 0 | 1 | 0 |
| oa-agent | swap | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 4 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Forecasts

| Cell | Comparison | Class | Split | Loss rate | Gain rate | Forecast B / P / I | Observed B / P / I | Error (points) | p |  |
|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | halves | 5.60% | 5.08% | 0.0% / 59.7% / 40.3% | 0.0% / 73.0% / 27.0% | 13.3 | 116/200 |  |
| an-agent | same | A | odd-even | 5.25% | 5.51% | 0.0% / 75.6% / 24.4% | 0.0% / 47.5% / 52.5% | 28.1 | 33/200 |  |
| an-agent | planted-2 | B | halves | 7.03% | 4.90% | 0.7% / 19.0% / 80.3% | 0.5% / 25.0% / 74.5% | 6.0 | 151/200 |  |
| an-agent | planted-2 | B | odd-even | 6.99% | 5.30% | 0.3% / 24.4% / 75.3% | 0.0% / 15.0% / 85.0% | 9.7 | 130/200 |  |
| an-agent | planted-5 | B | halves | 9.29% | 4.73% | 10.9% / 1.0% / 88.1% | 18.5% / 0.0% / 81.5% | 7.6 | 124/200 |  |
| an-agent | planted-5 | B | odd-even | 9.90% | 5.16% | 11.9% / 1.3% / 86.8% | 13.0% / 0.0% / 87.0% | 1.3 | 190/200 |  |
| an-agent | planted-10 | B | halves | 13.59% | 4.43% | 87.9% / 0.0% / 12.1% | 97.0% / 0.0% / 3.0% | 9.1 | 90/200 |  |
| an-agent | planted-10 | B | odd-even | 14.63% | 4.82% | 89.8% / 0.0% / 10.2% | 93.5% / 0.0% / 6.5% | 3.7 | 140/200 |  |
| an-agent | bare | C | halves | 4.69% | 5.60% | 0.0% / 88.8% / 11.2% | 0.0% / 60.0% / 40.0% | 28.8 | 10/200 |  |
| an-agent | bare | C | odd-even | 4.90% | 5.38% | 0.0% / 80.8% / 19.2% | 0.0% / 80.5% / 19.5% | 0.3 | 194/200 |  |
| an-agent | effort | C | halves | 5.38% | 4.82% | 0.0% / 56.2% / 43.8% | 0.0% / 56.5% / 43.5% | 0.3 | 200/200 |  |
| an-agent | effort | C | odd-even | 5.60% | 5.51% | 0.0% / 67.8% / 32.2% | 0.0% / 48.5% / 51.5% | 19.3 | 77/200 |  |
| an-agent | downgrade | C | halves | 7.34% | 5.51% | 0.2% / 23.3% / 76.5% | 6.0% / 2.0% / 92.0% | 21.3 | 64/200 |  |
| an-agent | downgrade | C | odd-even | 8.64% | 5.43% | 2.4% / 5.8% / 91.8% | 1.5% / 27.0% / 71.5% | 21.2 | 8/200 |  |
| an-agent | upgrade | C | halves | 5.51% | 7.34% | 0.0% / 91.6% / 8.4% | 0.0% / 100.0% / 0.0% | 8.4 | 70/200 |  |
| an-agent | upgrade | C | odd-even | 5.43% | 8.64% | 0.0% / 98.3% / 1.7% | 0.0% / 89.5% / 10.5% | 8.8 | 20/200 |  |
| an-tool | same | A | halves | 4.36% | 4.60% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | same | A | odd-even | 4.38% | 4.62% | 0.0% / 100.0% / 0.0% | 0.0% / 99.5% / 0.5% | 0.5 | 1/200 |  |
| an-tool | planted-2 | B | halves | 6.02% | 4.47% | 0.0% / 98.8% / 1.2% | 3.5% / 87.0% / 9.5% | 11.8 | 3/200 |  |
| an-tool | planted-2 | B | odd-even | 6.11% | 4.53% | 0.0% / 98.9% / 1.1% | 5.5% / 90.0% / 4.5% | 8.9 | 4/200 |  |
| an-tool | planted-5 | B | halves | 8.88% | 4.23% | 81.1% / 1.3% / 17.6% | 93.0% / 0.0% / 7.0% | 11.9 | 98/200 |  |
| an-tool | planted-5 | B | odd-even | 8.85% | 4.26% | 80.7% / 1.4% / 17.9% | 88.5% / 0.0% / 11.5% | 7.8 | 133/200 |  |
| an-tool | planted-10 | B | halves | 13.25% | 3.88% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-10 | B | odd-even | 13.52% | 3.91% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | effort | C | halves | 5.39% | 4.49% | 0.0% / 99.9% / 0.1% | 0.0% / 99.5% / 0.5% | 0.4 | 13/200 |  |
| an-tool | effort | C | odd-even | 5.67% | 4.36% | 0.0% / 99.8% / 0.2% | 0.0% / 99.5% / 0.5% | 0.3 | 104/200 |  |
| oa-agent | same | A | halves | 3.56% | 2.99% | 0.0% / 74.5% / 25.5% | 0.0% / 60.0% / 40.0% | 14.5 | 96/200 |  |
| oa-agent | same | A | odd-even | 3.17% | 2.95% | 0.0% / 86.0% / 14.0% | 0.0% / 45.5% / 54.5% | 40.5 | 4/200 |  |
| oa-agent | planted-2 | B | halves | 5.43% | 2.95% | 0.5% / 17.0% / 82.5% | 7.0% / 18.5% / 74.5% | 8.0 | 130/200 |  |
| oa-agent | planted-2 | B | odd-even | 4.51% | 2.91% | 0.0% / 41.1% / 58.9% | 8.5% / 2.5% / 89.0% | 38.6 | 25/200 |  |
| oa-agent | planted-5 | B | halves | 8.29% | 2.91% | 25.9% / 0.4% / 73.7% | 58.5% / 0.0% / 41.5% | 32.6 | 30/200 |  |
| oa-agent | planted-5 | B | odd-even | 7.34% | 2.82% | 13.4% / 0.6% / 86.0% | 77.0% / 0.0% / 23.0% | 63.6 | 2/200 |  |
| oa-agent | planted-10 | B | halves | 13.37% | 2.56% | 99.1% / 0.0% / 0.9% | 100.0% / 0.0% / 0.0% | 0.9 | 100/200 |  |
| oa-agent | planted-10 | B | odd-even | 12.63% | 2.65% | 98.0% / 0.0% / 2.0% | 100.0% / 0.0% / 0.0% | 2.0 | 114/200 |  |
| oa-agent | swap | C | halves | 8.25% | 2.99% | 26.6% / 0.4% / 73.0% | 75.0% / 0.0% / 25.0% | 48.4 | 2/200 |  |
| oa-agent | swap | C | odd-even | 8.81% | 2.65% | 47.0% / 0.0% / 53.0% | 53.0% / 0.0% / 47.0% | 6.0 | 164/200 |  |
| oa-agent | unswap | C | halves | 2.99% | 8.25% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | unswap | C | odd-even | 2.65% | 8.81% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | effort | C | halves | 3.91% | 3.21% | 0.0% / 66.1% / 33.9% | 0.0% / 42.5% / 57.5% | 23.6 | 61/200 |  |
| oa-agent | effort | C | odd-even | 4.04% | 2.95% | 0.0% / 52.6% / 47.4% | 0.0% / 61.0% / 39.0% | 8.4 | 150/200 |  |
| oa-tool | same | A | halves | 4.77% | 4.31% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | same | A | odd-even | 4.41% | 4.46% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | planted-2 | B | halves | 6.62% | 4.17% | 1.1% / 84.8% / 14.1% | 1.5% / 94.5% / 4.0% | 10.1 | 110/200 |  |
| oa-tool | planted-2 | B | odd-even | 6.20% | 4.28% | 0.1% / 97.6% / 2.3% | 3.0% / 81.5% / 15.5% | 16.1 | 8/200 |  |
| oa-tool | planted-5 | B | halves | 9.42% | 3.94% | 97.0% / 0.0% / 3.0% | 84.5% / 1.0% / 14.5% | 12.5 | 9/200 |  |
| oa-tool | planted-5 | B | odd-even | 9.06% | 4.14% | 88.9% / 0.6% / 10.5% | 92.0% / 1.0% / 7.0% | 3.5 | 148/200 |  |
| oa-tool | planted-10 | B | halves | 13.99% | 3.72% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | planted-10 | B | odd-even | 13.67% | 3.88% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | swap | C | halves | 10.70% | 4.01% | 100.0% / 0.0% / 0.0% | 99.0% / 0.0% / 1.0% | 1.0 | 5/200 |  |
| oa-tool | swap | C | odd-even | 10.54% | 3.98% | 100.0% / 0.0% / 0.0% | 99.5% / 0.0% / 0.5% | 0.5 | 21/200 |  |
| oa-tool | unswap | C | halves | 4.01% | 10.70% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | unswap | C | odd-even | 3.98% | 10.54% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |

