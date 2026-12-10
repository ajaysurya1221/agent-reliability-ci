# Result, Gate-2: the interval rule on fresh reruns of hosted models

Counted on 11 December 2026.

> **Made-up records.** This page was written from made-up records, to test its wording. It is not a result of the study.

> **This is not the registered count.** These outputs were written at another scale: 9 shuffled versions, 9 reference studies and forecasts of 100 campaigns. The registered count uses 199, 199 and 1,000. Part 2 keeps the other scale for tests on made-up records. Nothing on this page is a result of the study. At this scale the smallest `p` is 1/10 against shuffled versions and 1/10 against reference studies, so V2 cannot be flagged, D1 and D2 cannot be flagged and no comparison of U1 can have `p ≤ 0.01`.

Gate-0 and Gate-1 counted on reruns that other people published, with losses planted by a program. This study collected its own reruns on hosted models and asked four things about ARCI's interval rule. Does it stay within its error bound on live reruns of an unchanged agent? How far do whole runs of an unchanged agent shift together from run to run? Does a forecast of the verdicts made from the first half of the rounds hold on the second half? How does it compare with simpler ways of judging the same changes?

**The headline is not judged.** The registration writes `not judged` in place of the headline sentence unless both V1 lines were judged. Here V1 was not judged at 96 and at 500 tasks, because no cell of that size has the registered minimum of 30 complete rounds. V1, two identical configurations, the true loss being zero: at 96 tasks, not judged; at 500 tasks, not judged. The bound is 2.5% on each side. V3, planted losses, counted as draws that claimed a loss above the planted one and draws that claimed one below it: at 96 tasks, a planted loss of 2 points: not judged; a planted loss of 5 points: not judged; a planted loss of 10 points: not judged. And at 500 tasks, a planted loss of 2 points: not judged; a planted loss of 5 points: not judged; a planted loss of 10 points: not judged. V2: not judged at 96 tasks and not judged at 500 tasks. D1: not judged. D2: not judged. No cell was evaluated, so no sentence speaks of this collection.

The registration asks for the numbers of V1 and V3 and for V2, D1 and D2 with their `p` in the paragraph of the headline. They are given above as far as they were judged.

**V1: not judged at 96 tasks, not judged at 500 tasks. V1-blocks: not judged. V2: not judged at 96 tasks, not judged at 500 tasks. V3: 0 of 6 lines met, 0 not met, 6 not judged. D1: not judged. D2: not judged. U1: not judged.**

These are the registration's words. Part 1 promised every criterion as met, not met or not judged. For V2, D1 and D2 part 2 says that flagged is not met. A criterion with nothing to count is not judged. The size of the shift, V2 for one cell and U1 by odd and even rounds have no bar and are reported as measured.

## Two identical configurations, cell by cell

No cell was evaluated, so there is no class A count to give.

## Read this first

- **This is a new collection, not a count on records that other people published.** Gate-0 and Gate-1 replayed published reruns. Here a round runs 15 configurations once each, on two hosted providers, with 96 agent tasks or 500 tool-calling tasks per run. 20 of the 48 registered rounds are in the `done` list of the collection.
- **The collection rules and the analysis were fixed before any outcome of a study round was opened.** Part 1, the collection, is commit `6c1aa1b`. The remote held it at 14:11 UTC on 10 December 2026, before the first study round. Part 2, the analysis with both counting programs, is commit `63d227f`. The remote held it at 17:04 UTC the same day. At that time 9 of the 48 rounds were finished, and no row file and no raw log of a study round had been opened ([receipts](gate-2/RECEIPT.md)). The orchestrator is an AI agent working for the maintainer.
- **The wording of this page was fixed before the count.** The page is the unchanged output of a program, `result_page.py`. The orchestrator states that the program was pushed at commit `89abcde` before the count was run; the section on data gives the full id and the program's SHA-256, so this can be checked. It chooses every sentence from the count's output files and from a short file of facts entered by hand. It was written after part 2 was pushed. It is not among the registration's frozen files, and no second program checks it.
- **No cell was evaluated.** No cell has the registered minimum of 30 complete rounds. Every criterion is not judged.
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
| `an-agent` | 96 | 20 | 20 | 0 | 10 | 10 | **no** | not done: 28 |
| `an-tool` | 500 | 20 | 20 | 0 | 10 | 10 | **no** | not done: 28 |
| `oa-agent` | 96 | 20 | 20 | 0 | 10 | 10 | **no** | not done: 28 |
| `oa-tool` | 500 | 20 | 20 | 0 | 10 | 10 | **no** | not done: 28 |

The cell `an-agent` has 20 complete rounds. That is below the registered minimum of 30, so it is not evaluated. It appears in `rounds.jsonl` and `runs.jsonl` and nowhere else.

The cell `an-tool` has 20 complete rounds. That is below the registered minimum of 30, so it is not evaluated. It appears in `rounds.jsonl` and `runs.jsonl` and nowhere else.

The cell `oa-agent` has 20 complete rounds. That is below the registered minimum of 30, so it is not evaluated. It appears in `rounds.jsonl` and `runs.jsonl` and nowhere else.

The cell `oa-tool` has 20 complete rounds. That is below the registered minimum of 30, so it is not evaluated. It appears in `rounds.jsonl` and `runs.jsonl` and nowhere else.

The first half is the complete rounds among `round-01` to `round-24`, the second half those among `round-25` to `round-48`. The table in the last section lists every round left out, with its reason.

20 of the 48 rounds are in the `done` list of the last pushed `state.json`; `rounds.jsonl` marks the other 28 as `not done`. The lines below say what happened to each. The orchestrator entered them by hand from the runner's log and its state file. They are not registered.

- `round-21` to `round-48`: not run. Reason given: Example entry: the made-up collection ends before this round.

## Every registered criterion

Every criterion is judged on campaigns of 5 rounds. The rows are in the order of part 2. "Claims more" and "claims less" are the two kinds of wrong statement. Numbers are rounded by exact arithmetic, a tie going away from zero: shares in percent, sums and means of variance ratios and forecast errors to two decimals, and `p` to three. The sizes of a shift are rounded down to hundredths of a point, as part 2 registers them. The tables of the last section come from another program, which prints some shares and the forecast errors with one decimal; a figure there can differ from this page in its last digit.

| Criterion | Registered bar | Measured | Outcome |
|---|---|---|---|
| V1, 96 tasks | class A, draws, pooled by size: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 96 tasks was evaluated | not judged |
| V1, 500 tasks | class A, draws, pooled by size: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 500 tasks was evaluated | not judged |
| V1-blocks | class A, separate blocks, all evaluated cells: claims more and claims less each below the bar that the number of blocks gives | no cell was evaluated | not judged |
| V2, 96 tasks | class A, draws, pooled by size, against shuffled versions: flagged when `p ≤ 0.025` | no cell of 96 tasks was evaluated | not judged |
| V2, 500 tasks | class A, draws, pooled by size, against shuffled versions: flagged when `p ≤ 0.025` | no cell of 500 tasks was evaluated | not judged |
| V2, one cell | none; the registration calls it descriptive | no cell was evaluated | no bar; reported as measured |
| V3, planted-2, 96 tasks | class B, draws, pooled by size, true loss 2 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 96 tasks was evaluated | not judged |
| V3, planted-5, 96 tasks | class B, draws, pooled by size, true loss 5 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 96 tasks was evaluated | not judged |
| V3, planted-10, 96 tasks | class B, draws, pooled by size, true loss 10 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 96 tasks was evaluated | not judged |
| V3, planted-2, 500 tasks | class B, draws, pooled by size, true loss 2 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 500 tasks was evaluated | not judged |
| V3, planted-5, 500 tasks | class B, draws, pooled by size, true loss 5 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 500 tasks was evaluated | not judged |
| V3, planted-10, 500 tasks | class B, draws, pooled by size, true loss 10 points: claims more at most 2.5% of the pooled draws, and claims less at most 2.5% | no cell of 500 tasks was evaluated | not judged |
| D1 | the run totals of every configuration, one series each, against shuffled versions: flagged when `p ≤ 0.05` | no series to count | not judged |
| D2 | plus pairs less minus pairs of `same`, round by round, one series per cell, against shuffled versions: flagged when `p ≤ 0.05` | no series to count | not judged |
| Size of the shift | none | no series: no cell was evaluated | no bar; reported as measured |
| U1 | forecast from the first half against the second half: fewer than three judged comparisons with `p ≤ 0.01` | no comparison was judged | not judged |
| U1 by odd and even rounds | none; descriptive, it decides nothing | no comparison was judged | no bar; reported as measured (computed as U1 is: not judged) |

## The criteria one by one

Each paragraph is fixed wording for the outcome that the summary rows give. Where the registration says how an outcome is to be read, its reading is used.

**V1, 96 tasks: not judged.** No cell of 96 tasks was evaluated. A cell is evaluated when it has at least 30 complete rounds.

**V1, 500 tasks: not judged.** No cell of 500 tasks was evaluated. A cell is evaluated when it has at least 30 complete rounds.

**V1-blocks: not judged.** No cell was evaluated, so there is no block.

**V2, 96 tasks: not judged.** No cell of 96 tasks was evaluated.

**V2, 500 tasks: not judged.** No cell of 500 tasks was evaluated.

**V2, one cell: no bar; reported as measured.** No cell was evaluated, so there is nothing to report.

**V3: 0 of 6 lines met, 0 not met, 6 not judged.** Each line pools the draws of one planted loss at one size and sets the two shares of wrong statements against 2.5%, as V1 does. Not judged: a planted loss of 2 points at 96 tasks: no cell of 96 tasks was evaluated. Not judged: a planted loss of 5 points at 96 tasks: no cell of 96 tasks was evaluated. Not judged: a planted loss of 10 points at 96 tasks: no cell of 96 tasks was evaluated. Not judged: a planted loss of 2 points at 500 tasks: no cell of 500 tasks was evaluated. Not judged: a planted loss of 5 points at 500 tasks: no cell of 500 tasks was evaluated. Not judged: a planted loss of 10 points at 500 tasks: no cell of 500 tasks was evaluated. V3 is reported beside the headline and is not part of it. Its lines use the same two base runs as V1, and with twelve counts at least one is above 2.5% in about 6% of collections even when tasks are independent. V3 tests the rule's arithmetic at a loss that is not zero. It is not a second set of runs.

**D1: not judged.** No cell was evaluated, so there is no series.

**D2: not judged.** No cell was evaluated, so there is no series.

**Size of the shift: no bar; reported as measured.** No cell was evaluated, so there is no series.

**U1: not judged.** No cell was evaluated.

**U1 by odd and even rounds: no bar; reported as measured.** This second split is descriptive. It decides nothing, and the headline and U1 do not use it. Its summary line carries the same field as U1, computed the same way; that field reads not judged. No cell was evaluated.

## Registered numbers without a bar

- **Planted 5-point losses at 500 tasks and 5 rounds.** No 500-task cell has this comparison, so the share that part 2 sets beside Gate-1's 79.75% is not given.
- **The other gates and the real changes.** The fourth question, how the rule compares with simpler ways of judging the same changes, has no criterion. No cell was evaluated, so the tables of the last section hold no campaign.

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
- **The yardsticks are computed, not observed.** V2, D1 and D2 are ranked against 9 shuffled versions of the same records, and U1 against 9 simulated studies per comparison in which the planning model is true. No `p` can be smaller than 1/10 against shuffled versions or 1/10 against simulated studies. Part 2 says the simulated numbers are reproducible on the registered build, Python 3.13.18 on Linux.
- **The operating numbers quoted on this page come from simulations that are not part of the registered count.** A reviewer made them before part 2 was frozen, on made-up collections with one normal shift of the pass rate per run. They use no study record, and no second program checks them. Real runs may differ in other ways, and these numbers do not cover them.
- **Pilot outcomes are excluded, and one pilot was seen.** Four pilot rounds ran before part 1 was frozen. They are not part of any count. The outcomes of the first were read, task by task, before the registration, and settings were changed after it for reasons that part 1 states. The row files of the other three were not opened before part 2 was pushed. Two three-task smoke runs per suite and provider were also made before the registration. The 12 outcomes of the first were seen; the second printed none. Neither is kept in the repository.
- **Three thresholds were chosen without data.** They are the 2% rule for void tasks, the minimum of 30 complete rounds and the minimum of 10 complete rounds per half.
- **Campaigns with many void pairs are still judged.** A void pair is handled as the released rule handles an errored pair: as a gain on the BLOCK side and as a loss on the PASS side. The released rule also returns ERROR once a campaign has more void pairs than 1% of its pairs, rounded up. That limit is not applied here. `runs.jsonl` gives the void counts of every run.
- **U1 checks the planning model that part 2 states.** The planner being added to ARCI uses the same model, but its code is not what is run here.
- **`an-agent-old` differs from the base in more than the model's age.** The newer model reasons before it answers by default and the older one does not.
- **The second counting program is not independent everywhere.** For six places that part 2 lists, an agent that could read both programs changed the second one to follow the revised page.
- **Three things are not checked twice.** They are the table writer `gate-2/report.py`, the simulations in `gate-2/sim/` and the program that wrote this page. A wrong constant in part 2 would be copied by both counting programs.
- **The raw logs are not published.** They stay on the collecting machine. Each meta file has the SHA-256 of its log. If the machine was replaced, the rows of earlier rounds can no longer be checked against their logs.

**Further limits recorded for this count.** None recorded.

## Deviations and incidents

### Recorded by the orchestrator for this collection and count

None recorded.

### Found by this program in its inputs

- The outputs are not at the registered scale. This is not the registered count.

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
| Anthropic | 14.80 (not registered) | 145 | 13.30 |
| OpenAI | 12.13 (not registered) | 44 | 11.63 |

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
| `rounds.jsonl` | `6f96c9e01bcfd58f2077398c5139fb3121e8802ee4efdb0103cd0f8b9e8d9528` |
| `runs.jsonl` | `3a9486bb4bef7e88d11d6de1412be5fd7f226f1f7805efbdea554991117f6ec1` |
| `campaigns.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `counts.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `forecast.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `reference.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `drift.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `shuffles.jsonl` | `4f73dc6f64f3b33f4ded86bb877b4c516413fc11a425e11b96d8920253dd6fc1` |
| `summary.jsonl` | `ca747d067f202e926056a409e8fd91b45ba47a8d6c1608bb723820e836b17c90` |
| `tables.md` | `1878dffa3e5d11eab62841b7a0f6a0282576d619e244ba349c133c44959467c9` |
| `gate-2/report.py` | `b9893d2e0de778b8006402bb5fa883686fb9a4c2eb2c9feceb33f4f4abd1bbf0` |
| `facts.json` | `8f9bbd7eda4efa0eba469bd27ec67fde1f71abf86ebd3ea052308b339d406fee` |
| `result_page.py` | `a776312d07bb245891ccd09de3c1d0dd61489555e9290fefd12a0c82e44a7363` |

## Tables

Everything from the next line to the end of the page is the output of `gate-2/report.py` on the nine files, unchanged.

## Scale of this count

9 shuffled versions, 9 reference studies, forecasts of 100 campaigns. Evaluated cells: none.

## The result in sentences

- **not judged**
- V1, an unchanged agent, 96 tasks: not judged.
- V1, an unchanged agent, 500 tasks: not judged.
- V1-blocks: not judged.
- V3, a planted-2 loss, 96 tasks: not judged.
- V3, a planted-5 loss, 96 tasks: not judged.
- V3, a planted-10 loss, 96 tasks: not judged.
- V3, a planted-2 loss, 500 tasks: not judged.
- V3, a planted-5 loss, 500 tasks: not judged.
- V3, a planted-10 loss, 500 tasks: not judged.
- V2, 96 tasks: not judged.
- V2, 500 tasks: not judged.
- D1, run totals: not judged.
- D2, the difference of two identical runs: not judged.
- U1: not judged.
- U1-odd-even: not judged.

## Rounds that count

| Cell | Tasks | Complete rounds | First half | Second half | Evaluated | Left out |
|---|---|---|---|---|---|---|
| an-agent | 96 | 20 | 20 | 0 | no | 21 (not done); 22 (not done); 23 (not done); 24 (not done); 25 (not done); 26 (not done); 27 (not done); 28 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done); 38 (not done); 39 (not done); 40 (not done); 41 (not done); 42 (not done); 43 (not done); 44 (not done); 45 (not done); 46 (not done); 47 (not done); 48 (not done) |
| an-tool | 500 | 20 | 20 | 0 | no | 21 (not done); 22 (not done); 23 (not done); 24 (not done); 25 (not done); 26 (not done); 27 (not done); 28 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done); 38 (not done); 39 (not done); 40 (not done); 41 (not done); 42 (not done); 43 (not done); 44 (not done); 45 (not done); 46 (not done); 47 (not done); 48 (not done) |
| oa-agent | 96 | 20 | 20 | 0 | no | 21 (not done); 22 (not done); 23 (not done); 24 (not done); 25 (not done); 26 (not done); 27 (not done); 28 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done); 38 (not done); 39 (not done); 40 (not done); 41 (not done); 42 (not done); 43 (not done); 44 (not done); 45 (not done); 46 (not done); 47 (not done); 48 (not done) |
| oa-tool | 500 | 20 | 20 | 0 | no | 21 (not done); 22 (not done); 23 (not done); 24 (not done); 25 (not done); 26 (not done); 27 (not done); 28 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done); 38 (not done); 39 (not done); 40 (not done); 41 (not done); 42 (not done); 43 (not done); 44 (not done); 45 (not done); 46 (not done); 47 (not done); 48 (not done) |

## Runs, over the complete rounds

| Configuration | Rounds | Mean pass share | Lowest run | Highest run | Void task runs | At a limit | Cost (USD) | Minutes |
|---|---|---|---|---|---|---|---|---|
| an-agent-base-1 | 20 | 75.5% | 69.8% | 80.2% | 0 | 0 | 1.66 | 20 |
| an-agent-base-2 | 20 | 75.4% | 70.8% | 80.2% | 0 | 0 | 1.66 | 20 |
| an-agent-bare | 20 | 75.8% | 70.8% | 79.2% | 0 | 0 | 1.66 | 20 |
| an-agent-effort | 20 | 74.1% | 70.8% | 77.1% | 0 | 0 | 1.66 | 20 |
| an-agent-old | 20 | 72.4% | 66.7% | 78.1% | 0 | 0 | 1.66 | 20 |
| an-tool-base-1 | 20 | 71.6% | 69.2% | 72.8% | 0 | 0 | 1.66 | 20 |
| an-tool-base-2 | 20 | 71.3% | 70.0% | 73.4% | 0 | 0 | 1.66 | 20 |
| an-tool-effort | 20 | 70.7% | 68.8% | 72.4% | 0 | 0 | 1.66 | 20 |
| oa-agent-base-1 | 20 | 72.4% | 65.6% | 77.1% | 0 | 0 | 1.66 | 20 |
| oa-agent-base-2 | 20 | 72.6% | 67.7% | 78.1% | 0 | 0 | 1.66 | 20 |
| oa-agent-swap | 20 | 64.4% | 57.3% | 71.9% | 0 | 0 | 1.66 | 20 |
| oa-agent-effort | 20 | 71.4% | 65.6% | 75.0% | 0 | 0 | 1.66 | 20 |
| oa-tool-base-1 | 20 | 69.7% | 68.6% | 70.8% | 0 | 0 | 1.66 | 20 |
| oa-tool-base-2 | 20 | 69.4% | 68.0% | 70.4% | 0 | 0 | 1.66 | 20 |
| oa-tool-swap | 20 | 63.5% | 61.2% | 65.6% | 0 | 0 | 1.66 | 20 |

## Criteria

| Criterion | On | Numbers | Result |
|---|---|---|---|
| V1 | same, 96 tasks |  | not judged |
| V1 | same, 500 tasks |  | not judged |
| V1-blocks | all cells |  | not judged |
| V3 | planted-2, 96 tasks |  | not judged |
| V3 | planted-5, 96 tasks |  | not judged |
| V3 | planted-10, 96 tasks |  | not judged |
| V3 | planted-2, 500 tasks |  | not judged |
| V3 | planted-5, 500 tasks |  | not judged |
| V3 | planted-10, 500 tasks |  | not judged |
| V2 | 96 tasks |  | not judged |
| V2 | 500 tasks |  | not judged |
| D1 | all cells |  | not judged |
| D2 | all cells |  | not judged |
| U1 | 0 comparisons | 0 with p at most 0.01 | not judged |
| U1-odd-even | 0 comparisons | 0 with p at most 0.01 | descriptive |
| Headline |  | not judged |  |

## Size of a shift shared by a whole run

| Test | Cell | Series | Variance of totals | Expected if independent | Estimated shift (points) | 90% upper bound (points) | 1 point not excluded |
|---|---|---|---|---|---|---|---|

## Reference loss of the real changes, from all complete rounds

| Cell | Comparison | Loss (points) | 95% half-width (points) | Below 2 points | Above 5 points | Minus | Plus | Void |
|---|---|---|---|---|---|---|---|---|

## Forecasts

| Cell | Comparison | Class | Split | Loss rate | Gain rate | Forecast B / P / I | Observed B / P / I | Error (points) | p |  |
|---|---|---|---|---|---|---|---|---|---|---|

