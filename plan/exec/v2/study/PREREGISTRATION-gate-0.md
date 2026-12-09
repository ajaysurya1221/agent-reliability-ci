# Gate-0: are ARCI's error bars right on real agent reruns? (registration of a count on published records)

Registered 9 December 2026, before any outcome in the data below was read. This is not a new
run. It is a count on evaluation records that other people published. Operator and
orchestrator: an AI agent (Claude) working for the maintainer. A second AI agent recounts
everything from this text alone.

## The question

ARCI compares an old and a new version of an agent on the same tasks and stops when its
evidence crosses a bar. The same arithmetic, read at every margin at once, gives an interval:
"the loss is above `lo` and below `hi`". [gate-0/PROOF.md](gate-0/PROOF.md) proves that this
statement is wrong with probability at most 5%, however many rounds are looked at, under
three assumptions (A1 to A3 on that page): within a round the tasks are jointly independent,
the loss is the same in every round, and whole rounds are paired in a fixed order.

Real agent runs may break the first assumption: a provider incident or a harness fault can
move many tasks of one run together. So the question is an empirical one.

**When an agent is compared with its own reruns, so the true loss is zero, how often does
ARCI's 95% interval say there is a loss or a gain? And with a release rule read off that
interval, how often does ARCI block, ship or stay undecided, next to the checks teams use
today and next to the classical tests?**

The interval and the two-margin rule are not in ARCI 3.7.0. The released tool has one margin
(10 points by default). This study uses the released arithmetic and reads it in a new way.

## Records

- **Data.** Hugging Face dataset `ASSERT-KTH/agentic-evals-artifacts`, revision
  `5db0c4b69382d160a313d7ceaded915398c63e13`, licence CC-BY-4.0. It holds the artifacts of
  "On Randomness in Agentic Evals" (Bjarnason, Silva, Monperrus; arXiv 2602.07150).
- **Shape.** 12 setups (2 scaffolds × 3 models × 2 temperature settings), each run 10 times on
  the 500 tasks of SWE-bench Verified: 120 runs, 60,000 task attempts.
- **Files.** One SWE-bench evaluation report per run. [gate-0/fetch.py](gate-0/fetch.py) lists
  the revision's files. It considers a path with exactly three parts,
  `<setup>/<run directory>/<file>`, where `<setup>` is one of the 12 names below, the file
  name ends in `.json` and the file is under 1,000,000 bytes. The run number is the integer at
  the end of the run directory's name, after its last underscore. Among the files considered for a run, the report is
  the one that parses as a JSON object with a `resolved_ids` list. There must be exactly one
  per run, and run numbers 0 to 9 for each setup.
- **Manifest.** [gate-0/MANIFEST.sha256](gate-0/MANIFEST.sha256) has one line per file: the
  SHA-256, the local name (`<setup>/run-<N>.json`), the size in bytes and the source path,
  separated by two spaces.
- **Outcome.** A task **passes** in a run if its id is in that run's `resolved_ids`. Otherwise
  it **fails**. There is no third outcome: a task the report lists as errored, empty or
  unresolved is a fail.
- **Tasks.** The task list is the union, over all 120 files, of every top-level list whose key
  ends in `_ids`. It must hold exactly 500 ids. Tasks are sorted by id as plain strings.
- **Setups.** The 12 directory names, with the scaffold, model and temperature setting read
  from each name:

| Setup (directory name) | Scaffold | Model | Temperature |
|---|---|---|---|
| `nano-agent-Qwen_Qwen3-32B` | nano-agent | qwen3-32b | default |
| `nano-agent-Qwen_Qwen3-32B-temp0` | nano-agent | qwen3-32b | temp0 |
| `nano-agent-agentica-org_DeepSWE-Preview` | nano-agent | deepswe | default |
| `nano-agent-agentica-org_DeepSWE-Preview__temp0` | nano-agent | deepswe | temp0 |
| `nano-agent-mistral_devstral-2512` | nano-agent | devstral | default |
| `nano-agent-mistral_devstral-2512__temp0` | nano-agent | devstral | temp0 |
| `r2e-gym-Qwen_Qwen3-32B` | r2e-gym | qwen3-32b | default |
| `r2e-gym-Qwen_Qwen3-32B__temp0` | r2e-gym | qwen3-32b | temp0 |
| `r2e-gym-agentica-org__DeepSWE-preview` | r2e-gym | deepswe | default |
| `r2e-gym-agentica-org__DeepSWE-preview__temp0` | r2e-gym | deepswe | temp0 |
| `r2e-gym-mistral_devstral-2512` | r2e-gym | devstral | default |
| `r2e-gym-mistral_devstral-2512__temp0` | r2e-gym | devstral | temp0 |

- **One oddity, noted before any outcome was read.** In two directories the report file
  names carry the other scaffold's name, and in the first also the other temperature setting
  (`temp_0.0` in a directory labelled default). The reports in `nano-agent-agentica-org_DeepSWE-Preview`
  are named `deepswe_32b_agent_swebv_eval_temp_0.0_…r2egym…`. The reports in
  `r2e-gym-agentica-org__DeepSWE-preview__temp0` are named `nano-agent-hosted_vllm__…`. All
  ten reports in each directory share one pattern. This is what a swap of those two
  directories would look like, but the file names alone do not prove one. This study uses
  the directory names. The same-agent comparisons do not depend on the labels. The
  real-change tables do: the 16 ordered pairs that involve either directory are marked
  "label disputed".

## What was already known when this was written

- The orchestrator had read the paper's summary: single-run scores on this benchmark move by
  2.2 to 6.0 points between reruns. It had read the dataset's README and its file listing.
- `fetch.py` had been run. It prints file names, sizes and hashes, and checks that the task
  list has 500 ids and that each file is plain UTF-8 starting with `{`. It prints no pass
  count. The orchestrator saw the file sizes (about 45
  to 51 kB each). Sizes differ by up to 5 kB, so they may track how many tasks a run lists
  under more than one key, for example completed against errored or empty-patch. The
  orchestrator did not compare sizes across runs or setups.
- **No outcome had been read.** No pass count, pass rate or per-task result of any run or
  setup had been computed, printed or seen by the orchestrator or by any agent it started.
- All code was developed and tested on hand-made data only
  ([gate-0/tests/test_gate0.py](gate-0/tests/test_gate0.py)).
- Simulations on hand-made pass rates had been run
  ([gate-0/boundary.md](gate-0/boundary.md)). They show what each gate does when the proof's
  assumptions hold exactly, and how C1 reacts when they are broken on purpose.
- **Dry run and review.** The whole count had been run on synthetic data in the registered
  file layout ([gate-0/synthetic.py](gate-0/synthetic.py)). A second agent had written the
  recount program from a draft of this page and matched the main program byte for byte on
  that synthetic data. Review agents had then attacked the work in three rounds: four on the
  first draft, three on the corrected page and code, and two in a last check of the text
  against the code. They saw synthetic data only.
  This page includes their corrections. Two rival gates, `tost_bonf` and `run_t`, were added because the review
  showed they are stronger rivals than the ones in the draft.
- **Where the bars came from.** The 2.5% in C1 and C2 is the proof's bound. The 70% in C3 was
  set in the approved plan before any simulation. The simulations then gave 63.7% to 68.6%
  under ideal conditions with hand-made pass rates, and 70% was reached in 0 of 100
  simulated studies. So C3 is expected to fail unless fewer tasks flip between real runs
  than in the hand-made rates. It was kept as written.
- Earlier, on a different dataset (the Terminal-Bench 2.0 leaderboard), the orchestrator had
  simulated ARCI's power. That work chose the 2-point and 5-point margins used here. One number
  from it is withdrawn: "approximate methods are wrong 7–8% of the time at 16 tasks" came from
  a faulty quick implementation. Nothing here relies on it.

## Definitions

**Hash.** `H(s)` is the lowercase hex SHA-256 of the UTF-8 bytes of the string `s`. "Order
items by `H(prefix + item)`" means ascending order of that hex string. A number inside a
hashed string is written in decimal with no padding.

**Round.** A comparison has an old side and a new side, each a list of `k` runs. Round `j`
pairs the `j`-th old run with the `j`-th new run on every task of the task set. `k` is the
**budget**: 1, 2, 3 or 5 runs per side.

**Pair counts.** In a round, a task is a **minus** if the old run passed and the new run
failed, a **plus** if the old run failed and the new run passed, otherwise a **zero**.

**Task sets.** `all` is the 500 tasks (`n` = 500). There are ten subsets, named `s0` to `s9`
(`n` = 50). Subset `s<q>` is the 50 task ids with the smallest
`H("gate-0|subset|" + q + "|" + task_id)`, where `q` is the number 0 to 9. A 50-task set
stands for the size of a typical private suite.

**Class A: an agent against itself.** For each setup and budget `k`, both sides come from
that setup's ten runs:

- `k = 1`: all 90 ordered pairs (old run `b`, new run `c`) with `b ≠ c`. Split number `i`
  counts them from 0 with `b` ascending, then `c` ascending.
- `k = 2, 3, 5`: splits `i = 0 … 199`. Order the run numbers 0–9 by
  `H("gate-0|A|" + setup + "|k=" + k + "|i=" + i + "|run=" + run)`. The first `k` are the
  old runs, in that order. The next `k` are the new runs, in that order.

The true loss is zero: both sides are runs of one configuration.

**Shuffled versions.** Version `v` of a setup moves each task's ten outcomes between runs.
For each task, order the run numbers by
`H("gate-0|shuffle|" + v + "|" + setup + "|" + task_id + "|run=" + run)`. Shuffled run `j`,
counting from 0, gets the task's real outcome from the `j`-th run in that order. Each task
keeps its pass count. Anything that moved whole runs together is destroyed. Class A is
replayed on the real data (version `real`) and on shuffled versions 0–19 (version
`shuffle-<v>`), with the same splits.

**Class B: planted losses.** Class A's real splits, with passes on the new side turned into
fails. For a loss of `L` points (`L` = 2, 5, 10), a setup and a task set of `n` tasks:

- `P` is the setup's number of passes over all ten real runs on the task set.
- If `100·P < 2·L·10·n` (the pass rate is under twice the loss), the combination of setup,
  task set and loss is skipped. It has no rows in the output and is left out of every pooled
  number.
- For split `i` at budget `k` and a new-side run whose real run number is `run`, task `t`
  has the draw `u` = the first 16 hex digits of
  `H("gate-0|flip|" + setup + "|k=" + k + "|i=" + i + "|" + task_id + "|run=" + run)`, read
  as an integer.
- The task's outcome in that new-side run becomes a fail when `u·100·P < L·10·n·2^64`.

One draw `u` serves all three losses and all task sets. Each pass is flipped with probability
`L/100` divided by the setup's observed pass rate on the task set. So a comparison's planted
loss is `L` points times its new-side runs' pass rate over the setup's ten-run pass rate:
`L` on average over the runs. The true loss of a cell is `L` times the
setup's true pass rate over its observed one. For the hand-made pass rates of
[gate-0/boundary.md](gate-0/boundary.md) and independent tasks, that ratio has a standard
deviation of about 0.8% on 500 tasks and 2.5% on 50 tasks, by calculation. Setups with low
pass rates, or runs that drift, are further off. The counts below treat the loss as exactly
`L`.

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
`r = 1 … k`. It reads "the loss is above `lo/2` points and below `hi/2` points". The two
claims are made separately, so `lo` can end up at or above `hi`. The width `hi − lo` is then
zero or negative and is recorded as it is. Such a comparison can count as both "says there
is a loss" and "says there is a gain".

**Stakes.** *Shipped*: 1/4 and 1/2, as in ARCI 3.7.0. *Wide*: 1/16, 1/8, 1/4 and 1/2, a
variant that is not in any release.

**ARCI gates.** Each stops at the first round where it gives BLOCK or PASS, and is
INCONCLUSIVE if no round up to `k` does. BLOCK is checked first.

| Name | Stakes | BLOCK at round `r` when | PASS at round `r` when |
|---|---|---|---|
| `arci_2_5` (**the headline rule**) | shipped | `lo_r ≥ 4` (loss above 2 points) | `hi_r ≤ 10` (loss below 5 points) |
| `arci_2_10` | shipped | `lo_r ≥ 4` | `hi_r ≤ 20` (below 10 points) |
| `arci_2_5_wide` | wide | `lo_r ≥ 4` | `hi_r ≤ 10` |
| `arci_shipped` | shipped | `lo_r ≥ 20` | `hi_r ≤ 20` |

`arci_shipped` is the released rule with its default margin of 10 points. The main program
computes it with the released code itself (`RoundState` with `Design(n, 1/10, "none")` in
`arci.change_rule`, version 3.7.0), fed each round's counts, and stops with an error if that
ever differs from the two inequalities above. For the shipped stakes, every wealth
comparison is made by the released `Wealth` and `FactorGrid.build`.

## The other gates

`B` and `C` are the old and new sides' total passes over the `k` rounds on the task set, and
`N = n·k`. Minus and plus are totals over the rounds so far. These seven gates always decide:
when they do not BLOCK, they ship, which is counted as PASS.

| Name | Stands for | BLOCK when |
|---|---|---|
| `drop_any` | "the score went down" | `C < B` |
| `drop_2pt` | a 2-point threshold | `50·(B − C) ≥ N` |
| `drop_5pt` | a 5-point threshold | `20·(B − C) ≥ N` |
| `wilson` | error bars that do not overlap | the upper Wilson 95% limit of `C/N` is below the lower limit of `B/N` |
| `fisher` | Fisher's exact test | `C < B` and the one-sided exact p-value is under 1/40 |
| `sign` | the classical paired test, one look | minus > plus and the exact one-sided sign-test p-value is under 1/40 |
| `sign_peek` | "rerun until it goes red" | the `sign` rule holds on the cumulative counts after any round 1 … `k` |

- **Wilson.** In 64-bit floating point, with `z = 1.959963984540054` and `p = x/N`:
  `scale = 1 + z·z/N`, `centre = (p + z·z/(2·N))/scale`,
  `half = z·sqrt(p·(1 − p)/N + z·z/(4·N·N))/scale`, each evaluated left to right as
  written. The limits are `centre − half` and `centre + half`.
- **Fisher.** p-value = `Σ comb(B+C, x)·comb(2N−B−C, N−x) / comb(2N, N)` over
  `x = max(0, B+C−N) … C`. Exact.
- **Sign.** p-value = `Σ comb(m, x) / 2^m` over `x = minus … m`, with `m = minus + plus`. Exact.

Four more gates give classical tests the same two margins as the headline rule: tolerance
`τ = 0.02` (2 points) and margin `δ = 0.05` (5 points), as fractions. Each uses one rule.
For an estimated loss and a squared half-width `W`:

> BLOCK when `loss > τ` and `(loss − τ)² > W`; otherwise PASS when `loss < δ` and
> `(δ − loss)² > W`; otherwise INCONCLUSIVE.

All four use exact rational arithmetic. The constants `T` are written to six decimals and
used as those decimal fractions.

- `tost`: a paired test with tasks as the unit, at one look after round `k`. For each task,
  `d = (new passes − old passes)/k` over the `k` rounds. `loss = −mean(d)`. `s²` is the
  sample variance of `d` over tasks (divisor `n − 1`). `W = T²·s²/n`, with `T` the 97.5th
  percentile of Student's t with `n − 1` degrees of freedom: 2.009575 for 50 tasks and
  1.964729 for 500.
- `tost_peek`: the same test after each round `r = 1 … k`, on rounds 1 to `r` (with `k`
  replaced by `r`), with the same `T`. The first BLOCK or PASS stands. It makes no
  correction for looking more than once.
- `tost_bonf`: as `tost_peek`, but corrected for the `k` looks of the budget: `T` is the
  `1 − 0.025/k` percentile of Student's t with `n − 1` degrees of freedom, the same at every
  look of a comparison. This correction is conservative for looks at growing data. A
  group-sequential constant would decide a little more often; a reviewer's check put the
  gain at about three points of 5-point losses blocked.

| Tasks | `k = 1` | `k = 2` | `k = 3` | `k = 5` |
|---|---|---|---|---|
| 50 | 2.009575 | 2.312375 | 2.478953 | 2.679952 |
| 500 | 1.964729 | 2.248187 | 2.402079 | 2.585718 |

- `run_t`: a test with whole runs as the unit, at one look after round `k`. `B_1 … B_k` and
  `C_1 … C_k` are the passes of each old and each new run on the task set.
  `loss = (ΣB − ΣC)/(n·k)`. The pooled variance of a run's pass rate is
  `v = (Σ(B_r − mean B)² + Σ(C_r − mean C)²)/((2k − 2)·n²)`. `W = T²·v·2/k`, with `T` the
  97.5th percentile of Student's t with `2k − 2` degrees of freedom: 4.302653 for `k = 2`,
  2.776445 for `k = 3`, 2.306004 for `k = 5`. For `k = 1` it is always INCONCLUSIVE. It does
  not assume that tasks are independent within a run. When all old runs tie and all new runs
  tie, `v = 0` and the rule decides on the estimate alone. On 50 tasks at `k = 2` that is
  not rare, and it counts against this gate. On 50 tasks at `k = 5` it passes about 2.7% of
  exact 5-point losses in the simulation with every assumption true.

**How the gates are scored.** A BLOCK is called wrong when the true loss is 2 points or
less. Shipping is called wrong when the true loss is 5 points or more. This scoring is the
headline rule's own claim, and it is not every gate's claim:

- `sign`, `sign_peek`, `fisher`, `wilson` and `drop_any` only claim "there is a loss". On
  a 2-point planted loss their BLOCK is a correct statement. Their numbers on class A are
  the fair test of them.
- `drop_2pt` and `drop_5pt` sit on their thresholds, so about half of the losses planted at
  the threshold fall on each side.
- `arci_shipped` only claims to separate losses above and below 10 points.
- `tost`, `tost_bonf` and `run_t` are 2.5% tests, and the 2-point and 5-point losses are
  planted exactly on their margins. So their wrong share is near 2.5% by design. In 100
  simulated studies of this size with every assumption true
  ([gate-0/boundary.md](gate-0/boundary.md), section 5), their means were 1.3% to 2.5%, the
  share moved by 0.3 to 0.7 points from study to study, and the largest single share was
  4.21%. So for these three a share between 2.5% and 4.5% is not read as a failure of the
  test. ARCI's interval runs near 0.5% and never passed 2.5% in those studies, so it gets no
  such allowance: C1 and C2 are judged at 2.5%.

The tables show all three verdict counts for every gate, so each can be read against its own
claim.

## What is written down

`gate0.py` writes four files. Each line is one JSON object. Keys are sorted at every level.
The separators are `,` and `:` with no spaces. Every number is an integer. Characters outside
ASCII, if any, are written as Python's `json.dumps` writes them by default (`\uXXXX` with
lowercase hex digits, and a surrogate pair above U+FFFF). Every line ends with a newline. The
lines of a file are sorted in byte order. The recount must reproduce all four files byte for
byte.

- `counts.jsonl`: one row for each class, version, old setup, new setup, planted loss, task
  set and budget. Keys:
  - `class` (`A`, `B`, `C`); `version` (`real` or `shuffle-<v>`; always `real` for B and C);
    `old` and `new` (setup names; the same name twice for A and B); `loss` (0 for A; 2, 5 or
    10 for B; null for C); `set`; `n`; `k`; `splits` (comparisons in the row);
  - `drop_sum`: the sum, over the row's comparisons, of `B − C`;
  - `gates`: an object with one key per gate (15 gates), each a list of three counts
    `[BLOCK, PASS, INCONCLUSIVE]`;
  - `interval`: an object with keys `shipped` and `wide`, each an object with `claims_more`
    (comparisons with `lo ≥ truth`), `claims_less` (`hi ≤ truth`), `lo_sum`, `hi_sum` (sums
    of `lo` and `hi`), and `width` (a list of pairs `[hi − lo, comparisons]`, ascending).
    `truth` is 0 for classes A and C and `2·L` for class B, on the `j` grid.
- `runs.jsonl`: for each setup and task set, on the real data: `setup`, `set`, `n`,
  `run_totals` (passes of runs 0–9) and `task_passes` (how many tasks passed 0, 1, … 10 of
  the ten runs).
- `shuffles.jsonl`: for each setup: `class` = `S`, `setup`, `spread` and `shuffled_spread`.
  With `T_0 … T_9` the run totals on all 500 tasks, `spread = 10·ΣT² − (ΣT)²`.
  `shuffled_spread` lists the same number for shuffled versions 0–198, in order.
- `reports.jsonl`: for each setup and run: `setup`, `run` (the run number, an integer 0–9)
  and `ids`. `ids` is an object whose keys are the report's own top-level keys that end in
  `_ids` and hold a list, unchanged. Each value is the number of entries in that list,
  repeats included. It shows what the tasks counted as fails were called.

[gate-0/tables.py](gate-0/tables.py) turns these files into the criteria and tables. It reads
nothing else.

## Criteria

"Pooled" means summed over the 12 setups, and for 50 tasks also over the ten subsets. The
criteria are judged at the largest budget, `k = 5`: five runs per side, with a look after
every round. That gives 2,400 class A comparisons on 500 tasks and 24,000 on 50 tasks.
"At most 2.5%" includes 2.5% exactly. A criterion with several numbers fails if any of them
is over its bound. If none is over and one of them has no comparisons at all (every setup
skipped), the criterion is reported as not judged.

- **C1 (the headline; it can fail).** On class A, real data, shipped stakes: the pooled share
  of comparisons whose interval lies entirely above zero (`claims_more`, "says there is a
  loss") is at most 2.5%, and the pooled share entirely below zero (`claims_less`, "says
  there is a gain") is at most 2.5%. Both must hold on 500 tasks and on 50 tasks: four
  numbers.
- **C2 (the interval on planted losses).** On class B, shipped stakes, for each planted loss
  of 2, 5 and 10 points: the pooled share of comparisons whose interval lies entirely above
  the planted loss is at most 2.5%, and the share entirely below it is at most 2.5%. On 500
  tasks and on 50 tasks: twelve numbers. Every wrong verdict of the headline rule is one of
  these events or a C1 event (a BLOCK of a 2-point loss needs `lo ≥ 4`; a PASS of a 5-point
  loss needs `hi ≤ 10`), so its wrong-verdict shares are at most these numbers. They are
  reported beside them. The planted loss of a cell is `L` only on average (see class B), so
  a share just over 2.5% here is weaker evidence than one in C1; a reviewer's check put the
  effect at no more than about 0.3 points. C2 reuses class A's splits and noise, so it is not
  independent of C1.
- **C3 (usefulness; it can fail).** On 500 tasks, `arci_2_5` gives BLOCK on at least 70% of
  class B comparisons with a 5-point loss, pooled. The wide stakes are a secondary count:
  a wide-stakes number of 70% or more does not meet C3. There is no usefulness criterion on
  50 tasks: the simulations say the headline rule is undecided there most of the time, and
  the tables show how often.
- **C4 (run drift).** For each setup, the sample variance of the ten run totals is divided by
  the sum of the per-task sample variances, which is what it would be on average if each
  task's outcomes were spread over the runs at random. The ratio is reported for every setup.
  A setup whose tasks never vary has no ratio and is left out. The pooled test is exact: the
  statistic is the sum of the ratios, and the p-value is (1 + the number of shuffled versions
  0–198 whose statistic is at least the real one) / 200. The null hypothesis is that each
  task's ten outcomes are exchangeable across the runs, independently of the other tasks. The
  test is one-sided. A p-value of 0.05 or less is reported as "tasks within a run move
  together: run totals vary more than independent tasks give". That covers a shift of the
  whole run and also blocks of tasks moving together. The test does not see dependence that
  leaves the variance of run totals unchanged.

**How C1 and C4 are read together, fixed now:**

| C1 | C4 | Reading |
|---|---|---|
| holds | p > 0.05 | C1 held and the drift test found nothing. |
| holds | p ≤ 0.05 | Run totals vary more than independent tasks give, but the share of wrong interval statements stayed at or under 2.5% on this data. |
| fails | p ≤ 0.05 | C1 failed, and run totals vary more than independent tasks give. If no shuffled version reaches the real count, dependence between tasks within a run is the cause, and ARCI's claims need round clustering or a wider tolerance on data like this. |
| fails | p > 0.05 | C1 failed and the drift test does not explain why. Reported as an unexplained failure. |

The shuffled versions are the 20 replayed ones: the result page gives how many of them have
at least as many wrong interval statements as the real data. The count meant here, and in
"reaches the real count" above, is both sides added, shipped stakes, 500 tasks. If C1 fails
only through a 50-task number, the fourth reading is used, whatever the p-value: the failure
is reported as not explained by the drift test.

**What C1 can and cannot show.**

- The 2,400 comparisons reuse ten runs per setup. They are 12 groups of dependent
  comparisons. So the result page gives, beside each pooled share: the count for every
  setup, the number of setups whose own share is above 2.5%, and the lowest and highest
  pooled share when one setup is left out.
- [gate-0/boundary.md](gate-0/boundary.md) gives the simulated chance that C1 fails by luck
  when tasks are independent (0 of 48 studies), and how often it fails when every run
  drifts by a given amount. On 500 tasks C1 is a sharp test: in the simulation it never
  failed when the variance of run totals was 1.2 times what independent tasks give, failed
  in 8 of 40 studies at 1.4 times, and in 35 of 40 at 1.7 times. The 50-task shares react
  far less: their simulated means stay under 2.5% while that variance is up to about four
  times as large.
- The proof bounds the chance of a wrong statement in one comparison at 2.5% when its
  assumptions hold. It does not bound the count in a study: the count can pass 2.5% by luck
  with every assumption true, and stay under it when the true rate is higher.
- So C1 holding does not show that tasks are independent. It shows that on these 12 setups
  the observed share of wrong statements was at or under 2.5%, and it leaves room for drift
  of about half a point per run.

**The headline sentence, fixed now, whatever the numbers are:**

> On 120 real reruns of 12 agent setups (60,000 task attempts), with five runs per side and a
> look after each, ARCI's 95% interval wrongly said an agent was worse than its own rerun in
> X of 2,400 comparisons and better in Y of 2,400 (2.5% of 2,400 is 60 each; the proof bounds
> the chance of a wrong statement at 2.5% per comparison when its assumptions hold); on
> 50-task suites, X′ and Y′ of 24,000 (2.5% is 600). The comparisons reuse the same ten runs
> per setup.
> Read off that interval, the two-margin rule blocked Z of W planted 5-point losses on 500
> tasks (registered bar: 70%), and was undecided on U of 24,000 unchanged-agent comparisons
> on 50 tasks.

## Secondary counts (descriptive)

- C1, C2 and C3 for the wide stakes (`arci_2_5_wide`).
- C1's four numbers for each of the 20 replayed shuffled versions, beside the real data.
- C1 to C3 for each setup, and with each of the three models left out in turn. Twelve setups
  from three models are a small sample.
- Every gate, at every budget and both task-set sizes: BLOCK, PASS and INCONCLUSIVE on class
  A and on each planted loss. Also the same counts with an undecided gate forced to choose:
  "undecided means hold" for its own rerun and the 2-point loss, "undecided means ship" for
  the 5-point and 10-point losses.
- The mean score drop on class A and on each planted loss, from `drop_sum`, pooled over
  setups, for each task-set size and budget. It is a check on the planted loss.
- Each setup's own drift p-value from the same 199 shuffled versions. These twelve are
  descriptive and are not corrected for being twelve tests. The registered test is the
  pooled one.
- How many of the 20 replayed shuffled versions have at least as many wrong interval claims
  (both sides added) as the real data.
- Interval widths (median, in points) by budget and task-set size.
- Class C, per ordered pair, on 500 tasks: the loss over all ten runs per side, twice its
  standard error from the run totals, the median interval width, and the verdict counts of
  `arci_2_5`, `arci_shipped`, `tost` and `drop_any`. There is no known right answer here, and the replay reuses the runs
  that define the reference. The 16 pairs with a disputed label are marked.
- What the report files call the tasks that did not pass, from `reports.jsonl`.

## Checks

- A second agent wrote its own program, [gate-0/b/recount.py](gate-0/b/recount.py), from
  this page and PROOF.md, without reading `gate0.py`, `tables.py` or any other code of the
  study, and without access to the real data. It uses the Python standard library only, not
  ARCI. In the first dry run it had the main program's three output files on the synthetic
  data and checked its rows against them. In the second, after two gates and the fourth
  file were added, it compared hashes only. The orchestrator then normalised the program's
  layout with a formatter, without changing a statement, and reran it to the same hashes.
- The result page is written only if the recount's four files equal the main ones byte for
  byte. If they differ, this text decides which program is right, and the difference and its
  cause are reported. If the text can be read both ways, both counts are reported and the
  criteria are judged on the main program's.
- Both programs, the tests and the simulation outputs are frozen by hash in
  [gate-0/HASHES.sha256](gate-0/HASHES.sha256), pushed with this page. The push receipt (remote head and UTC time) is stored before the
  replay runs.
- The replay is run once. If the program fails, the failure and the fix are reported.

## Predictions, written before any count

Orchestrator, after the hand-made simulations in [gate-0/boundary.md](gate-0/boundary.md):

- **C1 holds**, with about two chances in three. Expected: each of the four shares between
  0.2% and 2%. With independent tasks the simulation gives about 0.5%; real runs probably
  drift a little, which pushes the 500-task shares up, and the simulation shows that a
  variance ratio of 1.4 is already enough to fail C1 in one study out of five. If C1 fails,
  it fails on 500 tasks, not on 50.
- **C2 holds.** Each of the twelve shares is under 1.5%.
- **C3 more likely fails than holds**, about three chances in four. Expected: `arci_2_5`
  blocks 55% to 75% of 5-point losses on 500 tasks. The simulated 66% depends on how many
  tasks flip between runs, which the orchestrator does not know for the real data. The wide
  stakes block about six points more.
- **C4.** The mean variance ratio is between 1.0 and 1.6. The orchestrator does not know
  whether the drift test will reach p ≤ 0.05; it guesses about even odds.
- `arci_shipped` gives PASS on at least 90% of 5-point losses on 500 tasks at `k = 5`. This
  is the weakness the two-margin rule addresses.
- **The classical tests decide more often than ARCI at a fixed budget.** On 500 tasks at
  `k = 5`, `tost`, `tost_bonf` and `run_t` each block more 5-point losses than `arci_2_5`
  (simulated: 95%, 86% and 89% against 66%). ARCI's interval is valid at any number of
  looks without choosing that number in advance; it pays for that in power.
- `tost_peek` blocks more than 2.5% of 2-point losses on 500 tasks and on 50 tasks at
  `k = 5`. `sign_peek` blocks more than 2.5% of class A at `k = 5`, on 500 tasks and on 50
  tasks.
- If C4 reports that tasks within a run move together, `tost` and `tost_bonf` block more than
  4.5% of 2-point losses on 500 tasks at `k = 5`, and `run_t` blocks less than 4%. If C4
  reports nothing, all three stay under 4.5%.
- On 50 tasks at `k = 5`, a gate that always decides must ship or block every time, so each
  of `drop_any`, `drop_2pt`, `drop_5pt`, `wilson`, `fisher`, `sign` and `sign_peek` either
  blocks more than 2.5% of class A or ships more than 2.5% of 5-point losses. This is close
  to arithmetic, not a discovery.
- On 50 tasks at `k = 5`, `arci_2_5` is undecided on more than half of class A comparisons
  and on more than 85% of 5-point losses.
- Median interval width on class A, real data, shipped stakes, at `k = 5`: 5 to 7 points on
  500 tasks, 11 to 15 points on 50 tasks.

Maintainer: none given.

## Not claimed

- **That ARCI's assumptions hold in general.** These are three open-weight models, two
  scaffolds and one benchmark. Nothing here covers hosted models, other benchmarks or
  private suites.
- **Independent comparisons.** Every split of a setup reuses the same ten runs. The 2,400
  comparisons are 12 groups of dependent comparisons, not 2,400 independent trials.
- **Independent campaigns.** All ten runs of a setup come from one campaign by one team.
  Drift between weeks, providers or harness versions is not in this data.
- **More than five looks.** The proof covers any number of looks. This count checks one to
  five.
- **Real regressions.** Class B plants a synthetic loss on real noise: passes are flipped at
  random, evenly across tasks. A real regression may hit a few tasks hard.
- **Errored trials.** Every task that is not resolved counts as a fail. How ARCI treats
  errored trials is not tested.
- **That ARCI beats the classical tests.** At a fixed number of looks, a corrected paired
  test or a run-level test is expected to decide more often. No claim is made that the
  interval is the most powerful valid method.
- **That 2 and 5 points are the right margins.** They were chosen from earlier simulations
  on other data, before this registration.
- **That the rival gates are what any named tool does.** `wilson` and `fisher` are
  constructions of documented practices (non-overlapping intervals; a significance test on
  pass counts), not tests of any product.
- **Anything about which setup is better.** Class C describes verdicts on labelled
  directories of someone else's data.
- **Anything about ARCI 3.7.0's default verdicts beyond the `arci_shipped` rows.** The
  interval and the two-margin rule are not in that release.

## Possible additions, outside the registered test

If time allows, two descriptive notes may be added to the result page, clearly marked: the
interval on ARCI's own earlier paired campaigns (records at commit `87db53f`), and aggregate
interval widths on the Terminal-Bench 2.0 leaderboard (revision `572b2614`). The orchestrator
has already analysed both datasets, so neither can test anything.

## Publication

The four output files of both counts, both programs, the tables and a result page are
published whatever the numbers are. Data: © the dataset authors, CC-BY-4.0, cited as
Bjarnason, Silva and Monperrus, "On Randomness in Agentic Evals", arXiv 2602.07150.
