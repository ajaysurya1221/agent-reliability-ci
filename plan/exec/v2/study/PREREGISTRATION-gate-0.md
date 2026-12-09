# Gate-0: are ARCI's error bars right on real agent reruns? (registration of a count on published records)

Registered 9 December 2026, before any outcome in the data below was read. This is not a new
run. It is a count on evaluation records that other people published. Operator and
orchestrator: an AI agent (Claude) working for the maintainer. A second AI agent recounts
everything from this text alone.

## The question

ARCI compares an old and a new version of an agent on the same tasks and stops when its
evidence crosses a bar. The same arithmetic, read at every margin at once, gives an interval:
"the loss is above `lo` and below `hi`". [gate-0/PROOF.md](gate-0/PROOF.md) proves that this
statement is wrong with probability at most 5%, however many rounds are looked at, if the
tasks within a round are independent of each other.

Real agent runs may break that condition: a provider incident or a harness fault can move many
tasks of one run together. So the question is an empirical one.

**When an agent is compared with its own reruns, so the true loss is exactly zero, how often
does ARCI's 95% interval say there is a loss or a gain? And with a release rule read off that
interval, how often does ARCI block, ship or stay undecided, next to the checks teams use today?**

## Records

- **Data.** Hugging Face dataset `ASSERT-KTH/agentic-evals-artifacts`, revision
  `5db0c4b69382d160a313d7ceaded915398c63e13`, licence CC-BY-4.0. It holds the artifacts of
  "On Randomness in Agentic Evals" (Bjarnason, Silva, Monperrus; arXiv 2602.07150).
- **Shape.** 12 setups (2 scaffolds × 3 models × 2 temperature settings), each run 10 times on
  the 500 tasks of SWE-bench Verified: 120 runs, 60,000 task outcomes.
- **Files.** One SWE-bench evaluation report per run. [gate-0/fetch.py](gate-0/fetch.py)
  downloads, for each of the 12 setup directories and each run directory, every `.json` file
  under 1,000,000 bytes, and keeps the one that is a JSON object with a `resolved_ids` list.
  There must be exactly one per run, and run numbers 0 to 9 per setup.
  [gate-0/MANIFEST.sha256](gate-0/MANIFEST.sha256) lists the SHA-256, the local name
  (`<setup>/run-<N>.json`), the size and the source path of all 120 files.
- **Outcome.** A task **passes** in a run if its id is in that run's `resolved_ids`. Otherwise
  it **fails**. There is no third outcome.
- **Tasks.** The task list is the union, over all 120 files, of every top-level list whose key
  ends in `_ids`. It must hold exactly 500 ids. Tasks are sorted by id as plain strings.
- **Setup names** are the 12 directory names. The scaffold, model and temperature setting of
  each are read from the name, as listed in `SETUPS` in [gate-0/gate0.py](gate-0/gate0.py).
- **One oddity, noted before any outcome was read.** In two DeepSWE directories the report
  file names do not match the directory name (the `nano-agent-…DeepSWE-Preview` reports are
  named `…r2egym…`, and the `r2e-gym-…DeepSWE-preview__temp0` reports are named `nano-agent-…`).
  All ten reports in each directory share one naming pattern. This study uses directory names.
  The same-agent test does not depend on the labels. The real-change tables do, and say so.

## What was already known when this was written

- The orchestrator had read the paper's summary: single-run scores on this benchmark move by
  2.2 to 6.0 points between reruns. It had read the dataset's README and its file listing
  (names and sizes).
- `fetch.py` had been run. It prints file names, sizes and hashes, and checks that the task
  list has 500 ids. It prints no pass count.
- **No outcome had been read.** No pass count, pass rate or per-task result of any run or
  setup had been computed, printed or seen by the orchestrator.
- All code was developed and tested on hand-made data only
  ([gate-0/tests/test_gate0.py](gate-0/tests/test_gate0.py)).
- A simulation on hand-made pass rates had been run
  ([gate-0/boundary.md](gate-0/boundary.md)). It shows what each gate does when the
  proof's conditions hold exactly. The predictions below lean on it.
- Earlier, on a different dataset (the Terminal-Bench 2.0 leaderboard), the orchestrator had
  simulated ARCI's power. That work chose the 2-point and 5-point margins used here. One number
  from it is withdrawn: "approximate methods are wrong 7–8% of the time at 16 tasks" came from
  a faulty quick implementation. Nothing here relies on it.

## Definitions

**Hash.** `H(s)` is the lowercase hex SHA-256 of the UTF-8 bytes of the string `s`. "Order
items by `H(prefix + item)`" means ascending order of that hex string, with the item written
in decimal if it is a number.

**Round.** A comparison has an old side and a new side, each a list of `k` runs. Round `j`
pairs the `j`-th old run with the `j`-th new run on every task of the task set. `k` is the
**budget**: 1, 2, 3 or 5 runs per side.

**Pair counts.** In a round, a task is a **minus** if the old run passed and the new run
failed, a **plus** if the old run failed and the new run passed, otherwise a **zero**.

**Task sets.** `all` is the 500 tasks. Subset `s0` … `s9`: subset `s` is the 50 task ids with
the smallest `H("gate-0|subset|" + s + "|" + task_id)`. A 50-task set stands for the size of
a typical private suite.

**Class A: an agent against itself.** For each setup and budget `k`, both sides come from
that setup's ten runs:

- `k = 1`: all 90 ordered pairs (old run `b`, new run `c`) with `b ≠ c`. Split number `i`
  counts them from 0 with `b` ascending, then `c` ascending.
- `k = 2, 3, 5`: splits `i = 0 … 199`. Order the run numbers 0–9 by
  `H("gate-0|A|" + setup + "|k=" + k + "|i=" + i + "|run=" + run)`. The first `k` are the
  old runs, in that order. The next `k` are the new runs, in that order.

The true loss is zero: both sides are draws of one configuration.

**Shuffled versions.** Version `v` of a setup moves each task's ten outcomes between runs.
For each task, order the run numbers by
`H("gate-0|shuffle|" + v + "|" + setup + "|" + task_id + "|run=" + run)`; shuffled run `j`
gets the task's real outcome from the `j`-th run in that order. Each task keeps its pass
count. Anything that moved whole runs together is destroyed. Class A is replayed on the real
data and on shuffled versions 0–19, with the same splits.

**Class B: planted losses.** Class A's real splits, with passes on the new side turned into
fails. For a loss of `L` points (`L` = 2, 5, 10), a setup and a task set of `n` tasks:

- `P` is the setup's number of passes over all ten runs on the task set.
- If `100·P < 2·L·10·n` (the pass rate is under twice the loss), the combination is skipped.
- For new-side run `r` of split `i` at budget `k`, task `t` has the draw
  `u` = the first 16 hex digits of
  `H("gate-0|flip|" + setup + "|k=" + k + "|i=" + i + "|" + task_id + "|run=" + r)`, read
  as an integer.
- The task's outcome in that run becomes a fail when `u·100·P < L·10·n·2^64`.

Each pass is flipped with probability `L/100` divided by the pass rate, so the planted loss,
averaged over splits, is exactly `L` points. One draw `u` serves all three losses and all
task sets.

**Class C: real changes.** The 48 ordered pairs of setups (24 unordered pairs, both
directions) that differ in exactly one of scaffold, model and temperature setting. For
`k = 1`: all 100 pairs (old run `b`, new run `c`), `b` ascending then `c` ascending. For
`k = 2, 3, 5`: splits `i = 0 … 199`; with
`label = "gate-0|C|" + old_setup + "|" + new_setup + "|k=" + k + "|i=" + i`, the old runs
are the first `k` run numbers ordered by `H(label + "|old|run=" + run)`, the new runs the
first `k` ordered by `H(label + "|new|run=" + run)`. Real data only.

Every class is counted on `all` and on each of the ten subsets.

## The interval and the ARCI gates

Factors, wealth, the bar of 40 and crossing are defined in [gate-0/PROOF.md](gate-0/PROOF.md).
Margins are on the grid `j/200`, `j = −199 … 199` (half a point apart). All arithmetic is
exact.

**A look.** After round `r`, take the cumulative minus, zero and plus counts of rounds 1 to
`r`. For a set of stakes:

- `lo_r` = the largest `j` at which the BLOCK-side wealth is at least 40 (−200 if none);
- `hi_r` = the smallest `j` at which the PASS-side wealth is at least 40 (200 if none).

**Interval at budget `k`.** `lo` = the largest `lo_r`, and `hi` = the smallest `hi_r`, over
`r = 1 … k`. It reads "the loss is above `lo/2` points and below `hi/2` points".

**Stakes.** *Shipped*: 1/4 and 1/2, as in ARCI 3.7.0. *Wide*: 1/16, 1/8, 1/4 and 1/2, a
variant that is not in any release.

**ARCI gates.** Each stops at the first round where it gives BLOCK or PASS, and is
INCONCLUSIVE if no round up to `k` does. BLOCK is checked first.

| Name | Stakes | BLOCK at round `r` when | PASS at round `r` when |
|---|---|---|---|
| `arci_2_5` (**the headline rule**) | shipped | `lo_r ≥ 4` (loss above 2 points) | `hi_r ≤ 10` (loss below 5 points) |
| `arci_2_10` | shipped | `lo_r ≥ 4` | `hi_r ≤ 20` (below 10 points) |
| `arci_2_5_wide` | wide | `lo_r ≥ 4` | `hi_r ≤ 10` |
| `arci_shipped` | shipped | the shipped rule with margin 1/10 | the shipped rule with margin 1/10 |

`arci_shipped` is computed by the released code itself (`RoundState` with
`Design(n, 1/10, "none")` in `arci.change_rule`, version 3.7.0), fed each round's counts. For
the shipped stakes, every wealth comparison is made by the released `Wealth` and
`FactorGrid.build`. The program stops with an error if the released rule and the interval
ever disagree (`lo ≥ 20` must mean BLOCK, `hi ≤ 20` must mean PASS).

## The other gates

`B` and `C` are the old and new sides' total passes over the `k` rounds on the task set, and
`N = n·k`. Minus and plus are totals over the rounds so far.

| Name | Stands for | BLOCK when (otherwise it ships, counted as PASS) |
|---|---|---|
| `drop_any` | "the score went down" | `C < B` |
| `drop_2pt` | a 2-point threshold | `50·(B − C) ≥ N` |
| `drop_5pt` | a 5-point threshold | `20·(B − C) ≥ N` |
| `wilson` | error bars that do not overlap | the upper Wilson 95% limit of `C/N` is below the lower limit of `B/N` |
| `fisher` | Fisher's exact test | `C < B` and the one-sided exact p-value is under 1/40 |
| `sign` | the classical paired test, one look | minus > plus and the exact one-sided sign-test p-value is under 1/40 |
| `sign_peek` | "rerun until it goes red" | the `sign` rule holds on the cumulative counts after any round 1 … `k` |

- **Wilson.** With `z = 1.959963984540054` and `p = x/N`: centre
  `(p + z²/2N)/(1 + z²/N)`, half-width `z·sqrt(p(1−p)/N + z²/4N²)/(1 + z²/N)`, in 64-bit
  floating point.
- **Fisher.** p-value = `Σ comb(B+C, x)·comb(2N−B−C, N−x) / comb(2N, N)` over
  `x = max(0, B+C−N) … C`. Exact.
- **Sign.** p-value = `Σ comb(m, x) / 2^m` over `x = minus … m`, with `m = minus + plus`. Exact.

Two more gates give the classical methods the same two margins as the headline rule
(tolerance `τ = 2` points, margin `δ = 5` points):

- `tost`: a fixed-sample paired test at one look, after round `k`. For each task,
  `d = (new passes − old passes)/k`. `loss = −mean(d)`. `s²` is the sample variance of `d`
  over tasks (divisor `n − 1`). With `T = 2.009575` for 50 tasks and `T = 1.964729` for 500
  (the 97.5th percentiles of Student's t with 49 and 499 degrees of freedom):
  BLOCK when `loss > τ` and `(loss − τ)² > T²·s²/n`; otherwise PASS when `loss < δ` and
  `(δ − loss)² > T²·s²/n`; otherwise INCONCLUSIVE. Exact rational arithmetic.
- `tost_peek`: the same test after each round `r = 1 … k` on rounds 1 to `r` (with `k`
  replaced by `r`); the first BLOCK or PASS stands.

`tost` is the strongest fair rival: it is expected to decide more often than ARCI at a fixed
budget. It makes no promise if it is looked at more than once.

## What is written down

`gate0.py` writes three files. Each line is one JSON object with sorted keys and no spaces;
lines are sorted. The recount must reproduce all three byte for byte.

- `counts.jsonl`: one row for each class, version, old setup, new setup, planted loss, task
  set and budget, with keys `class` (`A`, `B`, `C`), `version` (`real` or `shuffle-<v>`),
  `old`, `new`, `loss` (0 for A; 2, 5 or 10 for B; null for C), `set`, `n`, `k`, `splits`
  (comparisons in the row), and
  - `gates`: for each of the 13 gates, three counts `[BLOCK, PASS, INCONCLUSIVE]`;
  - `interval`: for `shipped` and `wide`: `claims_more` (comparisons with `lo ≥ truth`),
    `claims_less` (`hi ≤ truth`), `lo_sum`, `hi_sum` (sums of `lo` and `hi`), and `width`
    (sorted pairs `[hi − lo, comparisons]`). `truth` is 0 for classes A and C and `2·L` for
    class B, on the `j` grid.
- `runs.jsonl`: for each setup and task set: `setup`, `set`, `n`, `run_totals` (passes of
  runs 0–9) and `task_passes` (how many tasks passed 0, 1, … 10 of the ten runs).
- `shuffles.jsonl`: for each setup, key `class` = `S`, `setup`, `spread` and
  `shuffled_spread`. With `T_0 … T_9` the run totals on all 500 tasks,
  `spread = 10·ΣT² − (ΣT)²`. `shuffled_spread` lists the same number for shuffled versions
  0–198, in order.

[gate-0/tables.py](gate-0/tables.py) turns these files into the criteria and tables. It reads
nothing else.

## Criteria

"Pooled" means summed over the 12 setups, and for 50 tasks also over the ten subsets. The
criteria are judged at the largest budget, `k = 5`: five runs per side, with a look after
every round. That gives 2,400 class A comparisons on 500 tasks and 24,000 on 50 tasks.

- **C1 (the headline; it can fail).** On class A, real data, shipped stakes: the pooled share
  of comparisons whose interval lies entirely above zero (`claims_more`, "says there is a
  loss") is at most 2.5%, and the pooled share entirely below zero (`claims_less`, "says
  there is a gain") is at most 2.5%. Both must hold on 500 tasks and on 50 tasks: four
  numbers.
- **C2.** For `arci_2_5`, pooled, on 500 tasks and on 50 tasks: BLOCK on at most 2.5% of
  class A comparisons; BLOCK on at most 2.5% of class B comparisons with a 2-point loss;
  PASS on at most 2.5% of class B comparisons with a 5-point loss. Six numbers.
- **C3 (usefulness; it can fail).** On 500 tasks, `arci_2_5` gives BLOCK on at least 70% of
  class B comparisons with a 5-point loss, pooled.
- **C4 (run drift).** For each setup, the variance of the ten run totals is compared with
  the sum of the per-task sample variances, which is what independent tasks would give. The
  ratio is reported for every setup. The pooled test is exact: the statistic is the sum of
  the 12 ratios, and the p-value is (1 + the number of shuffled versions 0–198 whose
  statistic is at least the real one) / 200. A p-value of 0.05 or less is reported as
  "whole runs drift together".

**The headline sentence, fixed now, whatever the numbers are:** "On 60,000 real agent runs,
ARCI's 95% interval wrongly said an agent was worse than its own rerun in X of 2,400
comparisons and wrongly said it was better in Y of 2,400; on 50-task suites, in X′ and Y′ of
24,000."

How C1 behaves when the proof's conditions hold exactly is in
[gate-0/boundary.md](gate-0/boundary.md): the pooled shares are estimates from splits that
reuse the same ten runs, so they are noisier than the comparison counts suggest. That page
gives the simulated chance that C1 fails by bad luck alone.

## Secondary counts (descriptive)

- C1, C2 and C3 for the wide stakes (`arci_2_5_wide`).
- C1's four numbers for each of the 20 replayed shuffled versions, beside the real data.
- C1 to C3 for each setup, and with each of the three models left out in turn. Twelve setups
  from three models are a small sample.
- Every gate, at every budget and both task-set sizes: BLOCK on class A, BLOCK on a 2-point
  loss, PASS and INCONCLUSIVE and BLOCK on a 5-point loss, PASS on a 10-point loss.
  A BLOCK is called wrong when the true loss is 2 points or less. Shipping is called wrong
  when the true loss is 5 points or more. `arci_shipped` only claims to separate losses
  above and below 10 points, so its row is also read against its own claim.
- Interval widths (median, in points) by budget and task-set size.
- Class C, per ordered pair, on 500 tasks: the loss over all ten runs per side, twice its
  standard error from the run totals, and each gate's verdict counts. There is no known
  right answer here, and the replay reuses the runs that define the reference.

## Checks

- A second agent writes its own program from this page and PROOF.md, without reading
  `gate0.py`, `tables.py` or any output. It may use other libraries. The result page is
  written only if its three files equal the main ones byte for byte. A difference is
  investigated and reported.
- The code and its tests are frozen by hash in [gate-0/HASHES.sha256](gate-0/HASHES.sha256),
  pushed with this page. The push receipt (remote head and UTC time) is stored before the
  replay runs.
- The replay is run once. If the program fails, the failure and the fix are reported.

## Predictions, written before any count

Orchestrator, after the hand-made simulations in [gate-0/boundary.md](gate-0/boundary.md):

- **C1 holds**, with about three chances in four. Expected: each of the four shares between
  0.2% and 1.5%. With independent tasks the simulation gives about 0.5%; real runs probably
  drift a little, which pushes the 500-task shares up. If C1 fails, it fails on 500 tasks,
  not on 50.
- **C2 holds.** `arci_2_5` blocks under 0.5% of class A, under 1.5% of 2-point losses, and
  passes under 1.5% of 5-point losses.
- **C3 is close to the line and more likely fails than holds.** Expected: `arci_2_5` blocks
  55% to 72% of 5-point losses on 500 tasks. The wide stakes block a few points more.
- **C4.** The mean variance ratio is between 1.0 and 1.6. The orchestrator does not know
  whether the drift test will reach p ≤ 0.05; it guesses about even odds.
- `arci_shipped` gives PASS on at least 90% of 5-point losses on 500 tasks at `k = 5`. This
  is the weakness the two-margin rule addresses.
- `tost` decides (BLOCK or PASS) at least as often as `arci_2_5` in every pooled cell at
  `k = 5`. ARCI's edge is validity under repeated looks, not power at a fixed budget.
- `tost_peek` blocks more than 2.5% of 2-point losses on 500 tasks and on 50 tasks at
  `k = 5`. `sign_peek` blocks more than 2.5% of class A at `k = 5`.
- On 50 tasks at `k = 5`, every gate that always decides (`drop_any`, `drop_2pt`,
  `drop_5pt`, `wilson`, `fisher`, `sign`, `sign_peek`) is wrong more than 2.5% of the time
  in at least one of: BLOCK on class A, BLOCK on a 2-point loss, shipping a 5-point loss.
- Median interval width at `k = 5`: 5 to 7 points on 500 tasks, 11 to 15 points on 50 tasks.

Maintainer: none given.

## Not claimed

- **That ARCI's assumptions hold in general.** These are three open-weight models, two
  scaffolds and one benchmark. Nothing here covers hosted models, other benchmarks or
  private suites.
- **Independent comparisons.** Every split of a setup reuses the same ten runs. The 2,400
  comparisons are 12 groups of dependent comparisons, not 2,400 independent trials.
- **Real regressions.** Class B plants a synthetic loss on real noise: passes are flipped at
  random, evenly across tasks. A real regression may hit a few tasks hard.
- **That 2 and 5 points are the right margins.** They were chosen from earlier simulations
  on other data, before this registration.
- **That the rival gates are what any named tool does.** `wilson` and `fisher` are
  constructions of documented practices (non-overlapping intervals; a significance test on
  pass counts), not tests of any product.
- **Anything about which setup is better.** Class C describes verdicts on labelled
  directories of someone else's data.

## Possible additions, outside the registered test

If time allows, two descriptive notes may be added to the result page, clearly marked: the
interval on ARCI's own earlier paired campaigns (records at commit `87db53f`), and aggregate
interval widths on the Terminal-Bench 2.0 leaderboard (revision `572b2614`). The orchestrator
has already analysed both datasets, so neither can test anything.

## Publication

The three output files of both counts, both programs, the tables and a result page are
published whatever the numbers are. Data: © the dataset authors, CC-BY-4.0, cited as
Bjarnason, Silva and Monperrus, "On Randomness in Agentic Evals", arXiv 2602.07150.
