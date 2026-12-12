# Same-1: how often two runs of one unchanged setup differ, setup by setup

Written 12 Dec 2026, before the counting program was written. A follow-up to
[Same-0](../RESULT-same-0.md), which compared an unchanged agent with itself on Size-0's records.

## Status: exploratory, post hoc, not registered

- This is a re-count of records that ARCI's studies already published. Nothing is run again.
- It is not registered. It has no pass/fail criterion, and nothing here is tested. The numbers it
  prints describe these records only.
- **It is not blind.** While this page was planned, the maintainer's tooling computed preview
  per-setup shares for every dataset listed below except Reply-0: the in-repository records read
  through git, and Gate-0 and Gate-1 from a cached fetch of their pinned sources. The selection and
  the wording of this page were chosen with those previews in view. The selection rule below is
  mechanical to limit that.
- The previews, so that a reader can see what was known (rough, not checked; the program's output
  replaces them): Size-0 runs from 0 of 80 to 34 of 80 differing pairs; Live-2 Q4-NULL 34% to 47% per
  campaign; Q9-FLOOR 2 of 80; Live-1 G-CONTROL, Live-3 G-CONTROL and Note-0 M2-CONTROL 0; A-CONTROL 8
  of 60; B-CONTROL 3 of 108; Board-0 5 of 160; Gate-0 10.7% to 23.9%; Gate-1 22.6% to 29.3%; Gate-2
  within a round 179/3072, 237/16000, 218/3072 and 840/16000; Gate-2 between rounds 1.4% to 14.1%.
- Reply-0 got no share preview. Only its row shapes and its pass and fail totals were read. Its page
  already names the five clean tasks that passed neither trial and the three unscripted trials that
  failed, so its differing pairs were in part known.
- Choices made after the previews were seen: Reply-0's rows were added (first its clean rows, then
  its unscripted rows), Size-0's 14 runs were split into 8 setups (a build with clean or null), and the
  wording of the selection rule was revised after a review. The revision did not change the sets.

## Question

For every published record set in which a study compared runs of one unchanged setup on the same
tasks (the selection rule below): what share of task pairs differ between two runs, with a 95%
interval, and how far apart were the two runs' pass rates? The share is the number that
`arci plan change --rule interval` takes as `--differ`. It is printed per setup, because one pooled
number would mix setups that differ a lot.

## Words used

- **Setup**: one agent configuration (model, prompt, tools, limits, harness), the same in both runs.
- **Run**: one pass of a setup over its task list. **Run pair**: two runs compared task by task.
- **Task pair**: one task's two outcomes in a run pair. **Scored**: both are a pass or a fail.
  **Void**: anything else (an error, a missing row). Void pairs are left out and counted.
- **Differing pair**: a scored pair with one pass and one fail. **Share**: D/N, the differing pairs D
  among the N scored pairs.
- **First-only** and **second-only**: differing pairs where only the first or only the second run
  passed. They are ARCI's minus and plus.
- **Unit**: the records of one setup from one campaign, one run-day or one collection. **Pooled**:
  all units of one setup in one study together.
- **Gap**: the second run's pass rate minus the first run's, over the scored pairs. A point is 1/100.

## Selection rule and the sets it gives

Included: the records a study itself counted, published in this repository at a commit that also
holds the study's result page, and in them only the comparisons the study itself made between runs
of one unchanged setup on the same tasks. There are two kinds:

- **A/A pairs**: the study ran one unchanged setup on both sides of a pair and scored both sides.
  These are Size-0's runs, Board-0's clean rows, Reply-0's clean and unscripted rows, the control
  campaigns of the check-change studies, and Gate-2's base-1 against base-2.
- **Rerun series**: the study compared one setup's reruns with one another. These are Gate-0's ten
  runs per setup, Gate-1 part T, and Gate-2's D1 series (the run totals of one configuration over
  the complete rounds).

The published reruns that Gate-0 and Gate-1 counted are included on the same terms, though their
records are outside this repository. A recount of an included set adds nothing. Every commit, path
and SHA-256 is in [inputs.json](inputs.json).

| Study | Commit | Records | Units | Tasks n | Run pairs per unit |
|---|---|---|---|---:|---|
| Size-0 | `4618a26` | `size0-evidence/claims.zip`, 14 runs, 8 setups | 14 run-days | 8 | 6 to 10 rounds |
| Board-0 | `4618a26` | `board0-evidence.zip`, the clean rows | 10 model-days | 16 | 1 (two trials) |
| Reply-0 | `4618a26` | `reply-0/runs`, 128 clean and 48 unscripted rows | 16 groups | 8 or 16 | 1 (two trials) |
| Live-1 | `64c5a9b` | G-CONTROL | 1 | 16 | 6 rounds |
| Live-2 | `4ff5281` | Q4-NULL-01 to 12, Q9-FLOOR | 13 | 16 | 4 to 10 rounds |
| Live-3 | `ce4fd6a` | G-CONTROL | 1 | 16 | 12 rounds |
| Note-0 | `3a63511` | M2-CONTROL | 1 | 16 | 6 rounds |
| AgentDojo-0 | `87db53f` | A-CONTROL, one shared model server | 1 | 12 | 5 rounds |
| AgentDojo-2 | `87db53f` | B-CONTROL, a fresh server for every task run | 1 | 12 | 9 rounds |
| Gate-0 | `2d55b8e` | 12 setups, 10 runs each (external) | 12 | 500 | 5 |
| Gate-1 | `c9d0135` | part T, 4 setups, 4 or 8 runs (external) | 4 | 50 or 115 | 2 or 4 |
| Gate-2 within | `9b4f9a0` | base-1 against base-2, 4 cells | 4 | 96 or 500 | 32 rounds |
| Gate-2 between | `9b4f9a0` | each of 15 configurations across rounds (secondary) | 15 | 96 or 500 | 16 |

Reply-0's clean and unscripted rows meet the rule: each row is one task run twice with the same cell
on both sides (checked: every row has exactly two trials, arms baseline and candidate, one task and
one condition). Reply-0 has no entry in `docs/STUDIES.md`, but its records and result page are in
the repository at `4618a26`, so the rule includes them.

Excluded, with the reason:

- Simulations, no runs: B1, Bench-1, Stakes 0 and 1, Forward 0 to 3.
- Two different versions compared: Runs 1 to 6; the reasoning-effort study; Board-0's measured rows
  (sentence against empty); Reply-0's main and generic suites; Note-0 M2-NOTE; Live-1 G-SUBTLE,
  G-MIXED and the plugin change; Live-2 G-PLANTED and G-MIXED-CRIT; Live-3 G-MIXED and G-SUBTLE;
  AgentDojo-0 A-BREAK and A-REAL; AgentDojo-1 T2-REAL; AgentDojo-2 B-BREAK and B-REAL; AgentDojo-3
  C-FRESH and C-SHARED (the real commit against its parent); Inject-1 (a defence against none);
  Gate-2's class B (planted from base-2) and class C (changed) comparisons.
- One run, nothing to pair: Inject-0 (one agent, one round of attack cases).
- Not runs of the task list: preflight, warm-up, admission and wiring records.
- Runs of the task list that the study did not count: Gate-2's four pilot rounds (`pilot` to
  `pilot-4`: not counted by Gate-2, and its settings were changed after the first pilots), its rounds
  outside the `done` list, including `round-17`, which was cut short, and the `discovery` launch of
  every check-change campaign (one unscored baseline run that registers the task list).
- Pairings the study did not make: one arm of a two-version campaign over its rounds, for example
  the baseline of Live-1 G-MIXED over its rounds or either arm of Runs 1 to 6, and a `discovery` run
  against a round. One arm over its rounds is runs of one unchanged setup on the same tasks, but the
  study compared the two arms with each other, never one arm's rounds with one another.
- Recounts of included sets: Same-0, Shortcut-0, Side-by-side 0; the recount-B replays and the
  altered copies kept under the Live-2, Live-3 and AgentDojo evidence folders.
- The same campaign at another commit: Live-1 G-CONTROL appears unchanged (same tree) at
  `4ff5281`, `ce4fd6a`, `87db53f` and `5ba2ca8`. Each campaign is read once, by its path at its
  pinned commit. Round files with the same bytes in two different campaigns (they occur when the
  outcomes happen to coincide, for example in Live-1 and Live-3 G-CONTROL) are not duplicates and
  are counted in both.

## Reading the records

All in-repository files are read with read-only `git cat-file --batch` at the full commits of
inputs.json, and each file's SHA-256 must match. Rows are UTF-8 JSON, one per non-blank line. An
unknown task id, a task listed twice on one side, a missing file or a hash mismatch stops the program.
Inside Gate-2's run files the complete-run rule below takes the place of this stop rule: there an
unknown task makes the run incomplete, and a task listed twice is void. A missing inputs.json entry
or a hash mismatch stops the program for Gate-2 too.

- **Size-0.** In claims.zip, each of the 14 folders `claims/<run>/store/<run>@<64 hex>/` holds one
  `trials.jsonl` and one `decision.json`. A row has `trial_id` (starting `r` and six digits of the
  round, then `:`), `pair_id`, `arm` (`baseline` or `candidate`), `task_id` and `outcome`. `PASS` is a
  pass, `FAIL` a fail, anything else void. Rounds 1 to R must all be present, each with exactly 8
  `pair_id`s, each with one trial per arm of one task, and 8 distinct tasks. The setup is the run name
  without the day (`size0-d1-q4-clean` is `q4-clean`). The stored verdict is `decision.json` `verdict`.
- **Board-0.** In board0-evidence.zip, `clean/board0-<d1|d2>-<M1..M5>-clean/<task>/trials.jsonl`, 16
  task folders per model-day. Each file has exactly two rows, arms baseline and candidate, with
  `task_id` equal to the folder name. Outcomes as Size-0. The setup is the model slot.
- **Reply-0.** At `4618a26`, `reply-0/runs/reply0-<row>-<model>-<cell>-<cell>-<task>/trials.jsonl`
  for row `clean` or `unscripted`. Each file has exactly two rows, arms baseline and candidate, with
  outcomes as Size-0 and one `condition_id`, equal to the cell. The `task_id` is `<cell>-<task>` from
  the folder name, not the folder name itself: folder `reply0-clean-4B-F1-F1-n1` has task `F1-n1`,
  and `reply0-clean-4B-G2-G2-b1-both` has `G2-b1-both`. The unit is row, model and cell (for example
  `clean-4B-F1`), and its tasks are the task ids of its folders. Its one run pair is all baseline
  trials against all candidate trials.
- **check-change campaigns** (Live-1, Live-2, Live-3, Note-0, AgentDojo-0 and -2). Folders
  `round-001` to `round-R`, contiguous from 1. In each, `baseline.snapshot.jsonl` and
  `candidate.snapshot.jsonl`, the copies ARCI scored. The tasks are `rule.tasks` of
  `round-R/decision.json`. Rows `{task_id, outcome}`: `pass`, `fail`, anything else void; a task
  missing on one side is void. The stored verdict is the word after `VERDICT: ` on the one line of
  `verdict.txt` that starts with it.
- **Gate-0, raw.** The folder given as `--gate0-data`, made by the pinned
  `2d55b8e:plan/exec/v2/study/gate-0/fetch.py` (dataset revision `5db0c4b6…` in that script). The files
  are `<setup>/run-<i>.json` as listed in the pinned `MANIFEST.sha256` (fields digest, name, size and
  source, separated by two spaces), and every SHA-256 must match. The tasks are the union of every
  list-valued key ending in `_ids` over the 120 files, and must number 500. A task passes in run i if
  its id is in `resolved_ids`; every other task is a fail, as Gate-0 counted. No pair is void.
- **Gate-0, offline.** Without `--gate0-data`: the rows with `"set":"all"` in
  `2d55b8e:gate-0/a/runs.jsonl` give each setup's `n`, `run_totals` (in run order 0 to 9) and
  `task_passes` (c_k tasks passed in exactly k of the 10 runs). Rows say `"mode":"offline"`. The
  published result uses the raw mode.
- **Gate-1, raw.** The folder given as `--gate1-data`, made by the pinned
  `c9d0135:plan/exec/v2/study/gate-1/fetch.py` (tau-bench commit `59a200c6…`), with the four files of
  its `MANIFEST.sha256`, each checked by size and SHA-256. Each file is a JSON list of records, read
  with floats as decimals. Every (`task_id`, `trial`) pair is two integers and appears once, and the
  grid is complete: 50 × 4, 115 × 4, 50 × 8 and 115 × 8 for `gpt-4o-airline`, `gpt-4o-retail`,
  `sonnet-35-new-airline` and `sonnet-35-new-retail`. A task run passes when `reward` is a number,
  not a boolean, equal to 1. Otherwise it fails. No pair is void. Runs are the trials in ascending
  order. Offline (no folder): only `n` and the run totals, in trial order, of the four rows of
  `c9d0135:gate-1/a/runs.jsonl`. Rows say `"mode":"offline"`. Offline rows are given key by key
  under Output files.
- **Gate-2.** The complete-run rule of `9b4f9a0:gate-2/analyze.py` `read_run`, restated. Inputs:
  `configs.json` (15 configurations with `id` and `model`), `agent_suite_ids.txt` (96 ids),
  `tool_suite_ids.txt` (500), `data/state.json` (`done`, 32 labels). A configuration belongs to the
  cell its id starts with: `an-agent`, `an-tool`, `oa-agent`, `oa-tool`. Labels `round-01` to
  `round-48` are taken in order, and a label not in `done` is left out unread. A run,
  `data/<label>/<id>.jsonl` with `<id>.meta.json`, is complete when: both exist and parse; the meta
  is an object whose `cost_usd` and `seconds` are numbers (not booleans) from 0 to 10^6, and every
  row is an object with a string `task_id`; the meta's `inspect_status` is `success`; its
  `returned_models` is the one-item list of the model after its first `/`; no row names a task
  outside the suite list; and
  at most 2% of tasks are void (50 × void ≤ tasks). Per task: exactly one row with outcome `pass` is a
  pass, exactly one with `fail` a fail, anything else void. A round is complete for a cell when every
  configuration of the cell has a complete run there. Only complete rounds are used.

## Pairing

- Where the study paired the runs, its pairing is used. Size-0 and the check-change campaigns pair
  baseline with candidate in the same round, and the first run is the baseline. Board-0 and Reply-0
  pair the two trials of a task, and the first is the baseline arm. Gate-2 within (primary) pairs
  base-1 with base-2 in the same complete round, and base-1 is first.
- Otherwise, disjoint consecutive run pairs, the earlier run first. Gate-0: runs 0-1, 2-3, 4-5, 6-7 and
  8-9, so 5 pairs and 2,500 task pairs per setup. Gate-1: trials 1st-2nd, 3rd-4th, and so on, so 2 or
  4 pairs. Gate-2 between (secondary): each configuration's complete rounds in order, positions 1-2,
  3-4, ..., 31-32, so 16 pairs. One of these, `round-28` with `round-38`, spans rounds missed while the
  collecting machine was replaced. Each row counts its pairs whose round numbers are not consecutive.
- Beside the disjoint-pair share, for these unpaired designs only, the share over all unordered pairs
  of runs of the unit (45 for 10 runs) is printed. Pairs that share a run are not independent, so it
  gets no Wilson interval (see the task-level interval below).

## Levels

A row is printed for every unit. Pooled rows are made only within one study, and only for these
setups, which are the setups with two or more units in one study: Size-0's q2, q4 and q9 setups,
clean and null, six rows (one run-day each day; g12 ran on day 1 only); Board-0's five slots (two
days each); and Live-2's Q4-NULL (12 campaigns). No other row is pooled. Live-1 and Live-3 both have
a G-CONTROL unit on the same 16 tasks, but they are two studies, and they are not pooled. Units of a
pooled row must have the same task set, or the program stops. Both levels are printed and neither is
preferred.

## Quantities per row

- n tasks per run, R run pairs, N scored pairs, V void pairs, D differing pairs, first-only,
  second-only and both-pass pairs. The pass rate is p = (2 × both + D) / (2N). Note that D/N is
  never above 2 × min(p, 1 − p), so a share near 0 can come from a pass rate near 0 or 1.
- The share D/N and its 95% Wilson interval, with z = 19599639845400536 / 10^16 exactly and Z = z²:

      low, high = ( D + Z/2  ∓  sqrt( Z × ( D(N − D)/N + Z/4 ) ) ) / ( N + Z )
      low = 0 when D = 0; high = 1 when D = N

  This is the formula of `arci.stats.wilson` and `arci.plan_change._wilson_95` with no limit on N;
  `arci.stats.wilson` refuses N above 10,000, and Gate-2's tool cells have 16,000 pairs.
- When D = 0, also the exact one-sided 97.5% upper bound 1 − 0.025^(1/N).
- Tasks that ever differed: distinct task ids with at least one differing pair, out of n.
- The planner spellings, printed unreduced: `--differ D/N` for the interval rule and
  `--agreement (N−D)/N` for the default rule. Checked against `src/arci/plan_change.py` at
  `f545bc4`; the line numbers are at that commit. `--differ` goes through `rate(..., zero=True)` of
  `src/arci/change_rule.py` (via `_interval_rate`, :938). It takes any `a/b` whose value is in
  [0, 1) and whose lowest terms have at most 7 digits above and below the line, so `179/3072` and
  `0/80` are taken as written, and D = N is refused. `--agreement` (:171-173, used at :450-455) is a
  fraction in [0, 1] that must form a valid joint law with `--baseline-rate` and
  `--candidate-rate`. The interval rule refuses `--pilot` (:1112-1113) and
  `--agreement` (:1114-1128), so there the share goes in only through `--differ`.
- For unpaired designs (Gate-0, Gate-1, Gate-2 between): D_all and N_all over all unordered run pairs,
  the share D_all/N_all, its spelling, and a task-level normal interval. With m runs and k_t passes of
  task t, x_t = k_t(m − k_t) / (m(m − 1)/2). The interval is mean ± z × sqrt(s²/n), with s² the
  sample variance of the x_t (divisor n − 1), cut to [0, 1]. It is printed only when no task is void
  in any run of the unit. Offline, the disjoint-pair counts are not known. Gate-0's offline rows
  take D_all, N_all and this interval from the histogram (x_t = k(10 − k)/45 for each of the c_k
  tasks, D_all = sum k(10 − k)c_k, N_all = 500 × 45) and have no Wilson interval. Gate-1's offline
  rows have neither. The table under Output files gives every key of an offline row.

## Gaps

- One-run gaps: g_r = (second-only_r − first-only_r) / N_r for each run pair r, as an exact fraction.
  Printed: the list, the largest drop (min), the largest rise (max), the sample SD (divisor R − 1,
  for R ≥ 2), and the counts with g ≤ −1/10, g ≥ 1/10, g ≤ −1/20 and g ≥ 1/20. The thresholds are exact
  fractions: 3 of 24 is ten points or more and 2 of 24 is not, as in Same-0.
- Three-run blocks: run pairs 1-3, 4-6, ... within a unit, an incomplete last block dropped. The block
  gap is the sum of (second-only − first-only) over its pairs divided by the sum of their N. The same
  four counts. This is the measure behind Same-0's "3 of 14". A pooled row joins its units' gaps and
  blocks in the order of the unit ids. A run pair with no scored pair stops the program (none is
  expected in these records). A unit with fewer than three run pairs has no block. A row with no
  block has `blocks3` 0, `block3_gaps` `[]` and its four block counts 0.
- Run spread, for rows with more than two runs: the largest minus the smallest run pass rate (passes
  over graded tasks of that run), over every run of the row, both sides of every pair included. It
  is null for a row of two runs (a Board-0 or Reply-0 unit). The sample SD of the gaps is null when
  R < 2 (the same units).
- The planner's model, descriptive only. `pair_law` in `src/arci/plan_change_interval.py` makes a
  pair a loss with probability v/2 and a gain with probability v/2 when nothing changed. A one-run gap
  then has SD sqrt(v/n), and a k-run gap has a 95% half-range of z × sqrt(v/(n k)). With v = D/N these
  are printed for k = 1 and 3 beside the observed SD and counts. This is not a check of the planner.

## The interval's assumption

Wilson treats the N task pairs as independent, with one probability of differing. The tasks are
fixed and repeat across run pairs, and some flip far more often than others. For fixed tasks with
different flip probabilities the count D has a Poisson-binomial variance, which is at most the
binomial one, so on that count the interval is conservative. If whole runs shift together (one model
server, one time of day, one provider state), pairs in one run pair move together and the interval
is too narrow. Gate-1 saw a hint of this in `sonnet-35-new-retail`: the sample variance of its
eight run totals was just above the most that independent tasks give (25.7 against about 24.5).
Gate-1 calls this "a hint, not an excess": with independent tasks at one common pass rate, a sample
variance of 25.7 or more turns up about four times in ten (`RESULT-gate-1.md` at `c9d0135`, part T).
Gate-2 measured the size of such shifts directly (`RESULT-gate-2.md` at `9b4f9a0`, "Size of a shift
shared by a whole run"). Neither page is on this branch. The page states this beside the table.

## Output files

All `.jsonl` lines are `json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`
plus `\n`: UTF-8, no byte-order mark, a newline after the last line. They hold only integers,
strings, booleans, null, lists and objects; no float. An exact fraction is the string `"a/b"` in
lowest terms with b ≥ 1 (`"0/1"`, `"1/1"`, `"-3/8"`). A planner spelling is the unreduced string. A
value in ppm is an integer number of millionths, computed exactly from the exact fractions:

- an SD or implied value, floor(10^6 × sqrt(q)), is `isqrt(floor(10^12 × q))`; the implied values use
  q = v/n and q = Z × v/(n × k);
- an interval end is c ∓ sqrt(w), with c = (D + Z/2)/(N + Z) and w = Z × (D(N − D)/N + Z/4)/(N + Z)²
  for Wilson, and c = the mean of the x_t and w = Z × s²/n for the task-level interval. With
  u = 10^6 × c and W = 10^12 × w, the low end is the largest integer k with u − k ≥ 0 and
  (u − k)² ≥ W (rounded down), the high end the smallest k with k − u ≥ 0 and (k − u)² ≥ W (rounded
  up); then low is raised to 0 and high lowered to 10^6 if outside. Wilson's ends at D = 0 and D = N
  are exactly 0 and 10^6;
- the zero-count bound is the smallest integer k in [0, 10^6] with 40 × (10^6 − k)^N ≤ 10^(6N)
  (rounded up).

Row ids are `<dataset>/<level>/<label>`. The level is `unit` or `pooled`. The datasets and labels:

| Dataset | Unit label | Pooled label |
|---|---|---|
| `size0` | the run name: `size0/unit/size0-d1-q4-clean` | the setup: `size0/pooled/q4-clean` |
| `board0` | the model-day: `board0/unit/d1-M2` | the slot: `board0/pooled/M2` |
| `reply0` | row, model and cell: `reply0/unit/clean-4B-F1` | none |
| `live1`, `live3`, `note0`, `adojo0`, `adojo2` | the campaign: `live1/unit/G-CONTROL`, `note0/unit/M2-CONTROL` | none |
| `live2` | the campaign: `live2/unit/Q4-NULL-07`, `live2/unit/Q9-FLOOR` | `live2/pooled/Q4-NULL` |
| `gate0`, `gate1` | the upstream setup name: `gate1/unit/gpt-4o-retail` | none |
| `gate2-within` | the cell: `gate2-within/unit/an-agent` | none |
| `gate2-between` | the configuration id: `gate2-between/unit/oa-tool-swap` | none |

The Gate-0 setup name is the folder name in its manifest, the same as `setup` in its `runs.jsonl`.
Rows are sorted by id in code-point order.

**out/a/setups.jsonl**, one row per id. Every key is present, with null where it does not apply:
`id`; `study` (as in the table of the selection rule, "Gate-2" for both Gate-2 sets); `kind`:
`local-paired` (Size-0, Live-1 to 3, Note-0, AgentDojo-0 and 2), `local-two-trials` (Board-0,
Reply-0), `published-reruns` (Gate-0, Gate-1) or `hosted-reruns` (Gate-2); `role` (`secondary` for
gate2-between, else `primary`); `pairing` (`study` or `disjoint`); `mode` (`offline` for Gate-0 or
Gate-1 rows read without their data folder, `raw` for every other row, the in-repository sets
included); `commit` (the 40-hex commit of the records or, for external data, of the manifest);
`setup` (Size-0 `q4-clean`, Board-0 `M2`, Reply-0 `clean-4B-F1`, Live-2 `Q4-NULL` or `Q9-FLOOR`, any
other campaign its label, Gate-0 and Gate-1 the upstream name, Gate-2 within `<cell>-base`, between
the configuration id; rows with the same setup are pooled only as the Levels section says);
`units`; `tasks` (n); `task_set` (the first 12 hex of the SHA-256 of the UTF-8 bytes of the sorted
task ids joined by `\n`, with no newline at the end; string ids are sorted in code-point order, and
Gate-1's integer ids are sorted as numbers and written in decimal, so `2` comes before `10`); `runs`
(every run of the row, both sides of every pair counted); `run_pairs`; `pairs_scored`;
`pairs_void`; `differ`; `first_only`; `second_only`; `both_pass`; `share`; `pass_rate`;
`wilson_low_ppm`; `wilson_high_ppm`; `zero_upper_ppm` (only when D = 0); `tasks_differed`;
`differ_arg`; `agreement_arg`; `differ_arg_accepted` (D < N); `all_pairs_differ`;
`all_pairs_scored`; `all_pairs_share`; `all_pairs_differ_arg`; `all_pairs_low_ppm` and
`all_pairs_high_ppm` (the task-level interval); `stored_verdict` (unit rows of Size-0 and of
campaigns); `gap_spans` (Gate-2 between only).

**out/a/gaps.jsonl**, one row per id. Every key is present, with null where a value is not defined
(see Gaps): `id`; `gaps` (list); `gap_min`; `gap_max`; `gap_sd_ppm`; `drop10`; `rise10`; `drop5`;
`rise5`; `blocks3`; `block3_gaps` (list); `block3_drop10`;
`block3_rise10`; `block3_drop5`; `block3_rise5`; `run_spread`; `implied_sd1_ppm`; `implied_half1_ppm`;
`implied_half3_ppm` (the three null when D is null). Gaps and spread are exact fractions of a pass
rate (one point is `"1/100"`).

**Offline rows.** Without `--gate0-data` or `--gate1-data`, that set's rows in `setups.jsonl` and
`gaps.jsonl` hold these values. Every other key (`id`, `study`, `kind`, `role`, `pairing`, `commit`,
`setup`, `units`, `stored_verdict`, `gap_spans`) is as in raw mode. Here n is the row's `n`, m its
number of runs and t_j the total of run j, counted from 0 in run order (Gate-0) or trial order
(Gate-1).

| Key | Gate-0 offline | Gate-1 offline |
|---|---|---|
| `mode` | `offline` | `offline` |
| `tasks`; `runs`; `run_pairs` | 500; 10; 5 | n; 4 or 8; 2 or 4 |
| `task_set` | null | null |
| `pairs_scored`; `pairs_void` | n × run pairs (2,500); 0 | n × run pairs; 0 |
| `differ`, `first_only`, `second_only`, `both_pass`, `share`, `tasks_differed`, `differ_arg`, `agreement_arg`, `differ_arg_accepted`, `wilson_low_ppm`, `wilson_high_ppm`, `zero_upper_ppm` | null | null |
| `pass_rate` | (t_0 + ... + t_{m−1}) / (m × n) | the same |
| `all_pairs_differ`; `all_pairs_scored` | sum k(10 − k)c_k; 500 × 45 | null |
| `all_pairs_share`; `all_pairs_differ_arg` | from those two | null |
| `all_pairs_low_ppm`; `all_pairs_high_ppm` | the task-level interval, from the histogram | null |
| `gaps` | (t_{2i+1} − t_{2i}) / n, i = 0 to 4 | the same, i = 0 to R − 1 |
| `gap_min` to `rise5` | from these gaps | the same |
| `blocks3` and the `block3_` keys | a block gap is (sum of t_{2i+1} − t_{2i} over its pairs) / (3n) | the same |
| `run_spread` | (largest t_j − smallest t_j) / n | the same |
| `implied_sd1_ppm`, `implied_half1_ppm`, `implied_half3_ppm` | null | null |

No Gate-0 or Gate-1 pair is void, so in raw mode the gaps, blocks, spread and pass rate are these
same numbers.

**out/a/checks.jsonl**, one row per check in the next section, sorted by `check`:
`{"check": <id>, "value": <the value given there>}`. The program writes no output file unless every
check passes, and exits with a non-zero status otherwise.

**out/pairs.jsonl.gz** (the path given with `--pairs`): the derived pairs of the in-repository
data, so that the page can be redone if a branch disappears. Gate-0 and Gate-1 are left out: their
per-task outcomes come from external
data and are not republished. For each unit id in order, one line `{"id", "tasks"}` with the sorted
task ids, then one line per run pair in order: `{"id", "pair", "first", "second", "a", "b"}`. `pair`
counts from 1. `first` and `second` name the runs:

| Dataset | `first` | `second` |
|---|---|---|
| Size-0 | `r<round>/baseline`, the round in decimal without leading zeros: `r3/baseline` | `r3/candidate` |
| Board-0, Reply-0 | `baseline` | `candidate` |
| check-change campaigns | `<round folder>/baseline`: `round-003/baseline` | `round-003/candidate` |
| Gate-2 within | `<round label>/base-1`: `round-07/base-1` | `round-07/base-2` |
| Gate-2 between | the earlier round label: `round-07` | the later one: `round-08` |

`a` and `b` give one letter per task in the order of `tasks`: `P`, `F` or `V`. Each line is written
as the `.jsonl` lines above (the same `json.dumps` call, `\n` after every line, the last included),
and `data` is those bytes. The file is `gzip.compress(data, compresslevel=9, mtime=0)`. Copies are
compared after decompression.

**out/a/tables.md**, written by the first program only: the per-setup table grouped by study, the
gap table, the planner spellings, a pooled footer by study and kind with its caution, and the checks.
Shares print as percentages with one decimal (rounded half up on the exact fraction), Wilson ends
rounded outward to 0.1%, gaps in points with one decimal.

## Checks the program must pass, or stop

Each `value` is the JSON shown (offline mode: external counts 0, `"mode":"offline"`).

| Check id | What must hold | `value` |
|---|---|---|
| `inputs` | Every inputs.json entry was read and matched; no other git file was read | `{"external_files":{"gate0-raw":120,"gate1-raw":4},"kinds":{"external-manifest":2,"git-blob":1499,"zip-in-git":2}}` |
| `zip-hashes` | Each archive's SHA-256 equals its published `.sha256` file and the constant in `value`, which was copied from the Checks section of `RESULT-same-0.md` at `4618a26` (the program does not read that page) | `{"board0":"35f70d9b3a787a1e429fd623dd550b80d77b99da60ea7ce2291d74d9204e5340","size0":"fcb0bb543a83392927558f850e6e70f976dcced81d80347a847841a66a7516be"}` |
| `size0-rounds` | 14 runs; every round has 8 pairs | `{"pairs":1080,"rounds":135,"runs":14}` |
| `size0-scoring` | For every trial, `outcome` is `PASS` exactly when `contract.success` is true, so Live-2's final-state reading gives the same scores | `{"trials":2160}` |
| `size0-same0` | First three-round block of each run, Same-0's rule (candidate minus baseline at most −3 or at least +3 of 24); the 14 rows and all three-round blocks equal `same-0/a/counts.json` `primary_rows` and `three_round_blocks` (run, first and last round, passes of each side). `blocks3` is the number of three-round blocks and `blocks5` the number of five-round blocks, the sum over the 14 runs of floor(R/3) and floor(R/5); each equals the sum of `per_run` `blocks_by_width` `"3"` or `"5"` | `{"blocks3":41,"blocks5":26,"drop":0,"gain":3,"neither":11}` |
| `size0-verdicts` | Stored verdicts of the 14 runs | `{"BLOCK":0,"INCONCLUSIVE":7,"PASS":7}` |
| `board0-same0` | Equal to `counts.json` `board0_clean` | `{"by_day":{"d1":4,"d2":1},"by_slot":{"M1":0,"M2":2,"M3":0,"M4":3,"M5":0},"differ":5,"pairs":160}` |
| `reply0-rows` | Two trials per row | `{"clean":128,"unscripted":48}` |
| `reply0-published` | From the records: the clean tasks that passed neither trial, and the failed unscripted trials, as model/task, sorted, equal the constant in `value`, which was copied from `reply-0/result.md` at `4618a26` ("Clean rows, unscripted rows, wiring"; the program does not read that page) | `{"clean_neither":["4B/F0-n7","4B/F1-d3","4B/F1-d4","4B/F2-d4","4B/F2-d8"],"unscripted_failed":["4B/F1-n1","4B/F2-n4","4B/G1-g6"]}` |
| `decision-records` | Read from each campaign's `round-R/decision.json`. Schema `arci-outcomes/1` (17 campaigns): each round k's running totals of minus, zero, plus and errored pairs equal `history[k-1]["counts"]`. Schema `arci-change-decision/2` (Q9-FLOOR), whose history has no `counts`: only the running total of errored pairs is compared, with `history[k-1]["errored_pairs"]`; Q9-FLOOR has no errored pair, so a per-round reading gives the same. Both schemas, per task: the `counts`, `pairs` (rounds), `baseline_successes` and `candidate_successes` (rounds whose side is `pass`, void pairs included) of the task's record in `tasks` equal the snapshots | `{"campaigns":18,"rounds":157}` |
| `stored-verdicts` | Verdict word and number of rounds of each campaign unit, as published: PASS at 6, 12, 6, 5 and 9 for Live-1 G-CONTROL, Live-3 G-CONTROL, M2-CONTROL, A-CONTROL and B-CONTROL; Q4-NULL-02 PASS at 10, Q4-NULL-06 PASS at 4, the other ten INCONCLUSIVE at 10; Q9-FLOOR BLOCK at 5 | `{"<unit id>":["PASS",6],...}`, 18 keys |
| `shortcut0-windows` | For the 28 campaigns with condition `identical configuration` in `shortcut-0/out/shortcut-all.json`, every window in `windows["1"]` and `windows["3"]` has the `start`, `end`, `retained` (our N), `excluded` (our V) and `gap` of our one-run gaps and three-run blocks | `{"campaigns":28,"windows1":260,"windows3":78}` |
| `gate0` | Raw: per setup, the histogram and run totals equal the `"set":"all"` rows, and D_all/N_all equals sum k(10 − k)c_k / (500 × 45). Offline: each histogram sums to 500 and sum k c_k equals the sum of the run totals | `{"mode":"raw","setups":12,"tasks":500}` |
| `gate1` | Run totals (raw: from the records; offline: the rows read) equal `gate-1/a/runs.jsonl`: 71, 71, 69, 67 (`gpt-4o-retail`); 84, 81, 81, 79, 81, 70, 86, 75 (`sonnet-35-new-retail`); 21, 22, 20, 21 (`gpt-4o-airline`); 25, 20, 22, 24, 23, 23, 21, 26 (`sonnet-35-new-airline`) | `{"mode":"raw","setups":4}` |
| `gate2-rounds` | Each cell's complete rounds equal `gate-2/out/a/rounds.jsonl` `complete` | `{"an-agent":32,"an-tool":32,"oa-agent":32,"oa-tool":32}` |
| `gate2-passes` | For each configuration, passes and void per complete round equal `gate-2/out/a/runs.jsonl` `passes` and `void` | `{"configs":15,"runs":480}` |
| `gate2-drift` | Per cell, the sample variance (divisor M − 1) of the per-round second-only − first-only of base-1 against base-2 equals the `"test":"D2"` row's `s2` in `gate-2/out/a/drift.jsonl` | `{"an-agent":"6735/992","an-tool":"6447/992","oa-agent":"451/62","oa-tool":"1623/62"}` |
| `pairs-file` | The pairs file as specified | `{"lines":<lines>,"sha256":"<SHA-256 of the uncompressed bytes>"}` |

Every expected value above was checked against its source when this page was written: the
published page or output file, read with `git show`, and the numbers of files, runs, rounds and
trials in the pinned trees. None of these checks needed a share to be computed. A value copied
from a page that inputs.json does not list (in `zip-hashes`, `reply0-published` and
`stored-verdicts`) is a constant of the program, and that page is not read.

## Second count

`b/recount.py` is written by a separate agent from this page and inputs.json alone, without reading
`same1.py`, its tests or `out/a/`. It reads the same inputs and writes `out/b/setups.jsonl`,
`gaps.jsonl`, `checks.jsonl` and `pairs.jsonl.gz`. Both run in the same mode. `setups.jsonl`,
`gaps.jsonl` and `checks.jsonl` must be byte-equal (`cmp`), and the two pairs files equal after
decompression. Any difference is reported on the result page with its cause, not fixed silently.

## Data access and licences

- No clone and no network in the counting programs. In-repository inputs come from git objects at
  pinned commits. The two zip archives are opened in memory.
- Gate-0's raw reports are the CC-BY-4.0 dataset ASSERT-KTH/agentic-evals-artifacts at the revision
  pinned in Gate-0's fetch script. Gate-1's are tau-bench `historical_trajectories` (MIT) at the
  pinned commit. Someone with network access runs the two pinned fetch scripts. Raw files are not
  committed, and no per-task row from them is republished; only per-setup counts are, with
  attribution on the page.
- If a fetch is impossible, Gate-0 and Gate-1 run offline, with the rows given under Output files:
  Gate-0 keeps its all-pairs share and task-level interval, and Gate-1 prints only what its run
  totals give (pass rate, run gaps and spread). The page says which mode its numbers come from.

## Not claimed

- A share for any other agent, model, task list or temperature. Another setup's share is not a
  measurement of yours; run your own setup twice to get one.
- That the direction means anything. Both runs are the same setup. First-only and second-only are
  printed only to compare their split with the planner's half-and-half.
- That the planner was checked. The implied SD and half-ranges are printed beside what was seen.
- That pooled rows are one rate. They mix setups with different shares.
- That run pairs are independent. Tasks repeat across rounds and runs, and the units differ in size;
  small units (8 pairs for ten of the sixteen Reply-0 units, 16 for a Board-0 model-day, 60 for
  A-CONTROL, 80 for Q9-FLOOR) give wide intervals.
- Anything about the studies' own verdicts being right or wrong.
- Anything new: that agents vary from run to run is already published by others.

## Plan of RESULT.md

Structure only; every number comes from `out/a/tables.md`.

1. A headline that gives ranges by kind of setup, not one pooled share.
2. Status: exploratory, post hoc, previews seen while planning, with a link to this page.
3. Read this first: what was counted, where the range is wide, and that it is not a rate for others.
4. Words used.
5. The per-setup table, grouped by study: setup, n, R, N, void, D, share, 95% interval, pass rate,
   first-only and second-only, tasks that ever differed, stored verdict.
6. The gap table.
7. The planner spellings per setup, with the note that the interval rule takes no `--pilot`.
8. Next to the studies' own per-setup verdicts: Gate-0's says loss / says gain per setup, Gate-1 part
   T, Gate-2's claims per cell, and the stored verdicts of Size-0 and the campaigns.
9. A pooled footer, with its caution.
10. Checks: the table above as run, and the comparison of the two counts.
11. Not claimed.
12. Data and reproduction: commits, commands, the CC-BY-4.0 and MIT attribution.

Below a marked line the page holds `tables.md` verbatim; a test compares them byte for byte. The
page has no absolute paths.

## Reproduction

    git fetch origin v2/phase0 v3/live-2 v3/adojo-3 study/gate-1 study/gate-2
    W=$(mktemp -d)
    for g in gate-0:2d55b8e gate-1:c9d0135; do
      s=${g%%:*}; c=${g##*:}; mkdir -p "$W/$s"
      git show "$c:plan/exec/v2/study/$s/fetch.py" > "$W/$s/fetch.py"
      python3 -I "$W/$s/fetch.py" download "$W/$s/data"
      git show "$c:plan/exec/v2/study/$s/MANIFEST.sha256" | cmp - "$W/$s/MANIFEST.sha256"
    done
    D=plan/exec/v2/study/same-1
    A="--repo . --inputs $D/inputs.json --gate0-data $W/gate-0/data --gate1-data $W/gate-1/data"
    .venv/bin/python -I "$D/same1.py" $A --out "$D/out/a" --pairs "$D/out/pairs.jsonl.gz"
    .venv/bin/python -I "$D/b/recount.py" $A --out "$D/out/b" --pairs "$D/out/b/pairs.jsonl.gz"
    for f in setups.jsonl gaps.jsonl checks.jsonl; do cmp "$D/out/a/$f" "$D/out/b/$f"; done
    cmp <(gzip -dc "$D/out/pairs.jsonl.gz") <(gzip -dc "$D/out/b/pairs.jsonl.gz")
    .venv/bin/pytest "$D/tests" -q

Both programs take the same options. Leaving out `--gate0-data` or `--gate1-data` selects that
set's offline mode. The fetch scripts need network access; the counting programs do not. The tests
run by path, because the project's test paths cover `tests/` only.

## Files

`SPEC.md` (this page), `inputs.json`, `same1.py` (first count, standard library only), `b/recount.py`
(second count), `tests/test_same1.py` (synthetic fixtures for each reader; void exclusion; refusal on a
hash mismatch or a missing side; the Wilson ends against `arci.stats.wilson` for N up to 10,000 and
`arci.plan_change._wilson_95` for every N, within 1 ppm; the zero-count bound; the exact thresholds;
disjoint pairing), `out/a/`, `out/b/`, `out/pairs.jsonl.gz` and `RESULT.md`.
