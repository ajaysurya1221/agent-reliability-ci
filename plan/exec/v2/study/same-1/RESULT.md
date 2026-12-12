# Result, Same-1: how often two runs of one unchanged setup differ, setup by setup

Nothing new was run for this page. In records that earlier studies published, one unchanged agent
setup ran twice on the same tasks; for each setup, this page counts how often one run passed a task
and the other run failed it, out of the tasks that both runs scored. That share is the number the
interval planner, `arci plan change --rule interval`, takes as `--differ`.

**The share ran from none to almost half, depending on the setup.** By kind of setup:

- Local models, two copies compared round by round (Size-0, Live-1 to 3, Note-0, AgentDojo-0
  and 2): 0.0% to 46.9%.
- Local models, each task run twice (Board-0, Reply-0): 0.0% to 25.0%.
- Other people's published reruns (Gate-0 on SWE-bench Verified, Gate-1 on tau-bench): 10.6% to
  34.0%.
- Hosted models (Gate-2): 1.5% to 7.1% for two identical configurations in one round, 1.4% to
  14.1% for one configuration in two rounds.

One model tag, Gemma 4 12B, differed in no pair in its Size-0 and Reply-0 rows and in the controls
of Live-1, Live-3 and Note-0 (pass rates 93.7% to 100%). As AgentDojo's identical copy, the same
tag differed in 8 of 60 pairs on one shared model server and in 3 of 108 with a fresh server for
every task run (two campaigns, run at different times; their intervals overlap). Live-2's twelve
identical copies of Qwen 3.5 4B, each a campaign of up to 10 paired rounds, differed in 34.4% to
46.9% of pairs per campaign (55 to 75 of 160, and 24 of 64 in the one that stopped at round 4).
These numbers describe these records only. Another setup's share is not a measurement of yours.

| Records | Kind | Unit rows | Share, lowest to highest | Pass rates |
|---|---|---:|---|---|
| Size-0, 4 local models, clean and null, 8 tasks | local, paired | 14 | 0 of 80 (0.0%) to 34 of 80 (42.5%) | 0.0% to 100.0% |
| Board-0 clean rows, 5 local models, 16 tasks | local, two trials | 10 | 0 of 16 (0.0%) to 3 of 16 (18.8%) | 75.0% to 100.0% |
| Reply-0 clean and unscripted rows, 2 local models | local, two trials | 16 | 0 of 8 (0.0%) to 2 of 8 (25.0%) | 75.0% to 100.0% |
| Gemma 4 12B controls: Live-1, Live-3, Note-0, 16 tasks | local, paired | 3 | 0 of 95, 0 of 191, 0 of 95 | 93.7% to 94.7% |
| Live-2 Q4-NULL, Qwen 3.5 4B, 12 campaigns, 16 tasks | local, paired | 12 | 55 of 160 (34.4%) to 75 of 160 (46.9%) | 31.3% to 41.3% |
| Live-2 Q9-FLOOR, 16 tasks | local, paired | 1 | 2 of 80 (2.5%) | 1.3% |
| AgentDojo-0 A-CONTROL, Gemma 4 12B, one shared server, 12 tasks | local, paired | 1 | 8 of 60 (13.3%) | 66.7% |
| AgentDojo-2 B-CONTROL, Gemma 4 12B, a fresh server per task run | local, paired | 1 | 3 of 108 (2.8%) | 81.9% |
| Gate-0, SWE-bench Verified, 500 tasks, 10 runs each | published reruns | 12 | 264 of 2,500 (10.6%) to 600 of 2,500 (24.0%) | 16.4% to 63.8% |
| Gate-1 part T, tau-bench, 50 or 115 tasks | published reruns | 4 | 50 of 230 (21.7%) to 34 of 100 (34.0%) | 42.0% to 69.2% |
| Gate-2 within a round, 96 or 500 tasks | hosted reruns | 4 | 237 of 16,000 (1.5%) to 218 of 3,072 (7.1%) | 76.8% to 83.8% |
| Gate-2 between rounds, 15 configurations | hosted reruns | 15 | 110 of 8,000 (1.4%) to 216 of 1,536 (14.1%) | 68.8% to 83.9% |

The full tables at the end of this page give every unit with its 95% interval.

## Status: exploratory, post hoc, not registered, not blind

- A re-count of records already published: by ARCI's studies, and for Gate-0 and Gate-1 by
  other people. Nothing was run again. Not registered. No pass/fail criterion; nothing is tested.
- **Not blind.** While the plan ([SPEC.md](SPEC.md), commit `6eb3e98`) was written, the
  maintainer's tooling computed rough preview shares for every set except Reply-0, and the
  selection and wording were chosen with them in view; the selection rule is mechanical to limit
  that. SPEC.md lists the previews, and every one agrees with the output below, so the main
  numbers were known in rough form before the program was written. For Gate-0 and Gate-1 the
  previews were the all-run-pairs shares; the disjoint-pair shares used above are not among them.
- Reply-0 got no share preview, but its page already names the clean tasks that passed neither
  trial and the unscripted trials that failed, so its differing pairs were in part known.
- Chosen after the previews: adding Reply-0's rows, splitting Size-0's 14 runs into 8 setups (a
  build with clean or null), and the wording of the selection rule, revised after a review
  without changing the sets. The programs and their output came later, in commit `dc7fea2`.

## Read this first

- **What the share is.** D/N: the D task pairs where one run passed and the other failed, among
  the N pairs where both runs gave a pass or a fail.
- **Why per setup.** One pooled number would mix setups that differ a lot. Counts also vary
  between units of one setup: Board-0's M4 slot differed in 3 of 16 pairs on day 1 and 0 of 16 on
  day 2; the intervals overlap (6.5% to 43.1%, 0.0% to 19.4%).
- **Read the pass rate beside the share.** D/N is never above twice the smaller of the pass rate
  and the fail rate, so a setup that passes nearly everything, or nearly nothing, cannot differ
  much. Small units give wide intervals: 0 of 8 pairs has a 95% interval up to 32.5%, 0 of 16 up
  to 19.4%.
- **Another setup's share is not a measurement of yours.** Model, prompt, tools, harness, task
  list, temperature and model server differ from row to row.
- **How to measure your own.** Run your unchanged agent in several run pairs on your task list,
  or take the two sides of a pilot campaign of an identical copy, and count D and N as above. Two
  runs of 16 tasks give only 16 task pairs; 10 run pairs give 160. If 12 of 160 differed:
  `arci plan change --rule interval --tasks 16 --max-rounds 10 --differ 12/160`. `--differ` also
  takes a decimal (`0.075`), and `0/80` is taken; D = N is refused. The interval planner refuses
  `--pilot` and `--agreement`, so the share goes in only through `--differ`. The default rule
  takes `--agreement (N-D)/N` with `--baseline-rate` and `--candidate-rate`.
- **The interval's assumption.** Wilson treats the N pairs as independent. Tasks that flip at
  different rates make it conservative on that count. If whole runs shift together (one model
  server, one time of day, one provider state), it is too narrow. Gate-1 saw a hint of this in
  one setup (`RESULT-gate-1.md` at `c9d0135`, part T), and Gate-2 measured the size of such shifts
  (`RESULT-gate-2.md` at `9b4f9a0`). Neither page is on this branch.

## Words used

- **Setup**: one agent configuration (model, prompt, tools, limits, harness), the same in both
  runs. **Run**: one pass of a setup over its task list. **Run pair**: two runs compared task by
  task.
- **Task pair**: one task's two outcomes in a run pair. **Scored**: both are a pass or a fail.
  **Void**: anything else; left out and counted.
- **Differing pair**: one pass and one fail. **Share**: D/N. **First-only** and
  **second-only**: differing pairs where only the first or only the second run passed (ARCI's
  minus and plus; the direction means nothing here).
- **Unit**: one setup's records from one campaign, run-day or collection. **Pooled**: all units
  of one setup in one study.
- **Gap**: the second run's pass rate minus the first's. A **point** is 1/100 of a pass rate.
- **All run pairs**: for designs the study did not pair (Gate-0, Gate-1, Gate-2 between), the
  share over every pair of runs, beside the share over disjoint consecutive pairs.
- **D = 0 bound**: the exact one-sided 97.5% upper bound on the share when no pair differed.
- **Model SD**: the gap SD that the planner's model gives (each pair a loss or a gain with
  probability v/2, v = D/N).

## The tables

Below the marked line at the end of this page is `out/a/tables.md`, byte for byte, as `same1.py`
wrote it; a test checks this. Gate-0 and Gate-1 rows are in raw mode, read from the pinned
published files; every other row is read from the records in git at the commits of
[inputs.json](inputs.json).

## Short readings

Each describes these records. None says why a share is what it is.

- **One build, clean and null (Size-0).** The 4B build passed 89.6% and 88.1% of its clean task
  runs and differed in 8 of 48 and 19 of 80 pairs; with the null reply it passed 0.7% and 0.0% and
  differed in 1 of 72 and 0 of 80. The 9B build (pass rates 70.0% clean, 30.6% and 33.8% null)
  differed in 29 to 34 of 80 in all four runs.
- **One model tag, Gemma 4 12B, in many rows.** Every row with this tag: Size-0 g12, clean and
  null, 0 of 80 each (pass rate 100.0%); Reply-0's seven 12B units, 0 in all (100.0%); Board-0's
  M2 slot, 1 of 16 on each day (90.6%); AgentDojo-0's A-CONTROL, 8 of 60 (66.7%); AgentDojo-2's
  B-CONTROL, 3 of 108 (81.9%); and the controls of Live-1, Live-3 and Note-0, 0 of 95, 0 of 191
  and 0 of 95. Those three passed on both sides in 90 of 95, 179 of 191 and 90 of 95 scored pairs
  and failed on both sides in the rest. A share is at most twice the fail rate, so at their pass
  rates it could have reached 10.5%, 12.6% and 10.5%; it was 0 (D = 0 bounds 3.9%, 2.0% and
  3.9%). The rows differ in tasks and harness. The tag's zero shares all came with pass rates of
  93.7% or more.
- **One setup, twelve campaigns (Live-2 Q4-NULL).** Pass rates 31.3% to 41.3%. 13 to 15 of the
  16 tasks differed in each campaign, and 2 to 7 of the 10 one-run gaps of each 10-round campaign
  were ten points or more either way. The lowest and highest campaign's intervals overlap (27.4%
  to 42.1%, 39.3% to 54.6%).
- **A shared server and a fresh server (AgentDojo, Gemma 4 12B).** A-CONTROL, one shared server:
  8 of 60 (13.3%, 95% Wilson 6.9% to 24.2%), pass rate 66.7%, 4 of 12 tasks differed. B-CONTROL,
  a fresh server per task run: 3 of 108 (2.8%, 0.9% to 7.9%), pass rate 81.9%, 2 of 12 tasks. The
  intervals overlap. Each is one campaign, run at a different time, with a different pass rate: a
  contrast between two records, not a measured effect of the server. If a shared server moves
  whole runs together, the A-CONTROL interval is too narrow.
- **Within a round and between rounds (Gate-2).** In each cell, pairs from consecutive complete
  rounds differed about as often as two identical configurations in the same round; a cell's three
  shares are within 0.7 points of one another.

  | Cell | base-1 against base-2, same round | base-1, between rounds | base-2, between rounds |
  |---|---|---|---|
  | `an-agent`, 96 tasks | 179 of 3,072 (5.8%) | 90 of 1,536 (5.9%) | 91 of 1,536 (5.9%) |
  | `an-tool`, 500 tasks | 237 of 16,000 (1.5%) | 110 of 8,000 (1.4%) | 127 of 8,000 (1.6%) |
  | `oa-agent`, 96 tasks | 218 of 3,072 (7.1%) | 107 of 1,536 (7.0%) | 115 of 1,536 (7.5%) |
  | `oa-tool`, 500 tasks | 840 of 16,000 (5.3%) | 399 of 8,000 (5.0%) | 451 of 8,000 (5.6%) |

  The highest between-round shares belong to configurations that differ from their cell's base
  and pass fewer tasks: `oa-agent-swap` 14.1%, `oa-tool-swap` 11.0%, `an-agent-old` 9.6%.
- **Temperature 0 and the default (Gate-0).** No temp0 setup was near zero: 10.6% to 24.0%.

  | Scaffold and model | Default: D of 2,500, share, pass rate | temp0: D of 2,500, share, pass rate |
  |---|---|---|
  | nano-agent, Qwen3-32B | 279, 11.2%, 16.4% | 264, 10.6%, 16.4% |
  | nano-agent, devstral | 319, 12.8%, 63.5% | 337, 13.5%, 63.8% |
  | r2e-gym, Qwen3-32B | 443, 17.7%, 23.9% | 436, 17.4%, 22.3% |
  | r2e-gym, devstral | 583, 23.3%, 34.9% | 600, 24.0%, 35.4% |
  | nano-agent, DeepSWE | 489, 19.6%, 31.4% | 336, 13.4%, 20.4% |
  | r2e-gym, DeepSWE | 464, 18.6%, 34.4% | 340, 13.6%, 19.2% |

  In the four Qwen3-32B and devstral pairs the shares differ by less than one point, and so do the
  pass rates except r2e-gym Qwen3-32B (23.9% and 22.3%). In the two DeepSWE pairs the temp0 share
  and pass rate are lower. But two of those four folders are the ones Gate-0's registration
  flagged before any outcome was read (`PREREGISTRATION-gate-0.md` at `2d55b8e`): nano-agent
  DeepSWE default, whose report file names say `r2egym` and `temp_0.0`, and r2e-gym DeepSWE temp0,
  whose file names say `nano-agent`. If those two folders were swapped, each DeepSWE pair's shares
  would differ by about one point or less (pass rates by 1.2 and 3.0 points). The names alone do
  not show a swap; this page uses the folder names, as Gate-0 did.
- **Where the differing pairs sit.** Over 32 run pairs, Gate-2's within rows had their differing
  pairs on only 22 of 96, 46 of 500, 29 of 96 and 110 of 500 tasks; each Q4-NULL campaign had them
  on 13 to 15 of 16. A share is an average over tasks that flip at very different rates; the
  planner's model gives every pair the same rates. The gap table prints the observed gap SD beside
  the model's. On Gate-2's within rows, 32 run pairs each, the two were close (2.7 against 2.5,
  0.5 against 0.5, 2.8 against 2.7, 1.0 against 1.0 points). In Size-0, Live-2 and Gate-0, with 4
  to 10 run pairs per unit, they were scattered: for example 12.1 against 17.2 (Size-0 d2
  q4-clean), 7.2 against 15.3 (Q4-NULL-06), 21.3 against 16.2 (Q4-NULL-07) and 2.6 against 1.6
  (Gate-0 nano-agent devstral temp0). This is a description, not a check of the planner.
- **Beside the stored verdicts.** The five control campaigns all ended PASS. Of the twelve
  Q4-NULL campaigns, 2 ended PASS and 10 INCONCLUSIVE at the 10-round cap. Q9-FLOOR's BLOCK came
  from the release candidate's floor (pass rate 1.3%), not from differing pairs (2 of 80). Size-0's
  14 runs ended 7 PASS, 7 INCONCLUSIVE, 0 BLOCK. Nothing here says whether a verdict was right.
  The Gate studies judged their own rules on these reruns, per setup: `RESULT-gate-0.md` at
  `2d55b8e` ("C1 in detail", says loss / says gain per setup), `RESULT-gate-1.md` at `c9d0135`
  (part T) and `RESULT-gate-2.md` at `9b4f9a0` (the sections "What each gate decided"). None of
  the three is on this branch. Their verdict numbers are not quoted, because SPEC.md requires every
  number on this page to come from `out/a/tables.md`; this departs from item 8 of SPEC.md's plan
  for the page, which put them beside the shares.

## Pooled numbers (a footer, with a caution)

A pooled row joins the units of one setup within one study: Size-0's six Qwen setups, Board-0's
five slots and Live-2's Q4-NULL; nothing is pooled across studies. It is not one rate, and its
interval treats every pair as independent. Pooled, Q4-NULL differed in 741 of 1,824 pairs (40.6%,
95% Wilson 38.3% to 42.9%), but 7 of its 12 campaign shares lie outside that interval.

## Checks

All 18 checks passed, in raw mode; the program writes no output file otherwise. The Checks table
at the end gives each value, and SPEC.md says what each one compares: the pinned inputs and their
SHA-256, the studies' published rows, verdicts and run totals (for Size-0, 3 of 14 first
three-round blocks ten points or more apart, as Same-0 published), and the Gate studies' outputs.

**Two counts.** SPEC.md required `b/recount.py` to be written from SPEC.md and inputs.json alone,
without reading `same1.py`, its tests or `out/a/`; the message of commit `dc7fea2` says it was
written from the spec alone. It counted everything again in raw mode. Its `setups.jsonl`,
`gaps.jsonl` and `checks.jsonl` are byte-equal to the first count's (`cmp`), and the two pairs
files are equal after decompression.

## Not claimed

- A share for any other agent, model, task list or temperature.
- That the direction means anything, or that the planner was checked.
- That pooled rows are one rate, or that run pairs are independent.
- That a server, a temperature, a condition or a suite caused any difference in share.
- Anything about the studies' own verdicts being right or wrong, or anything new: that agents
  vary from run to run is already published by others.

## Data and reproduction

Every input is pinned in [inputs.json](inputs.json) by commit, path and SHA-256: `4618a26`
(Size-0, Board-0, Reply-0), `64c5a9b` (Live-1), `4ff5281` (Live-2), `ce4fd6a` (Live-3), `3a63511`
(Note-0), `87db53f` (AgentDojo-0 and 2), `2d55b8e` and `c9d0135` (the Gate-0 and Gate-1 fetch
scripts and manifests) and `9b4f9a0` (Gate-2). From the repository root, with `WORK` an empty
folder:

    git fetch origin v2/phase0 v3/live-2 v3/adojo-3 study/gate-1 study/gate-2
    plan/exec/v2/study/same-1/run.sh fetch WORK
    plan/exec/v2/study/same-1/run.sh --gate0-data WORK/gate-0/data --gate1-data WORK/gate-1/data

The first call needs network access: it runs the pinned fetch scripts and compares the manifests.
The second needs none: it runs both counts, compares them byte for byte and runs the tests.
Without the data folders, Gate-0 and Gate-1 run in offline mode; this page uses raw mode.
`out/pairs.jsonl.gz` keeps the derived task pairs of the in-repository records, so the page can be
redone if a branch disappears.

**Attribution.** Gate-0's rows are counts derived from the dataset
`ASSERT-KTH/agentic-evals-artifacts` on Hugging Face, revision
`5db0c4b69382d160a313d7ceaded915398c63e13`, licensed CC-BY-4.0. Gate-1's rows are counts derived
from `historical_trajectories` of the GitHub repository `sierra-research/tau-bench`, commit
`59a200c6d575d595120f1cb70fea53cef0632f6b`, under the MIT licence. Their raw files are not
committed, and no per-task row from them is republished; only per-setup counts are.

Everything below this line is `out/a/tables.md`, unchanged.

<!-- tables.md below, generated by same1.py; do not edit -->

# Same-1 tables

Written by `same1.py`. Gate-0 rows: raw mode. Gate-1 rows: raw mode. Every other row is read from the records in git.

Share is D/N, the differing task pairs D among the N scored pairs, in percent with
one decimal (rounded half up). The 95% Wilson ends are rounded outward to 0.1%.
Wilson treats the N task pairs as independent; when whole runs shift together it is
too narrow (SPEC.md, "The interval's assumption"). Gaps are the second run minus the
first run, in points (1/100 of a pass rate) with one decimal, rounded half away from
zero. `-` marks a value that does not apply or is not known in offline mode.

## Per setup

### Size-0 (local-paired, `4618a26`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pooled q2-clean | q2-clean | 8 | 20 | 160 | 0 | 37 | 23.1% | 17.2% to 30.3% | - | 12.2% | 21 | 16 | 8 | - |
| pooled q2-null | q2-null | 8 | 20 | 160 | 0 | 10 | 6.3% | 3.4% to 11.2% | - | 3.1% | 5 | 5 | 5 | - |
| pooled q4-clean | q4-clean | 8 | 16 | 128 | 0 | 27 | 21.1% | 14.9% to 29.0% | - | 88.7% | 8 | 19 | 8 | - |
| pooled q4-null | q4-null | 8 | 19 | 152 | 0 | 1 | 0.7% | 0.1% to 3.7% | - | 0.3% | 0 | 1 | 1 | - |
| pooled q9-clean | q9-clean | 8 | 20 | 160 | 0 | 64 | 40.0% | 32.7% to 47.8% | - | 70.0% | 29 | 35 | 8 | - |
| pooled q9-null | q9-null | 8 | 20 | 160 | 0 | 63 | 39.4% | 32.1% to 47.2% | - | 32.2% | 36 | 27 | 8 | - |
| unit size0-d1-g12-clean | g12-clean | 8 | 10 | 80 | 0 | 0 | 0.0% | 0.0% to 4.6% | 4.6% | 100.0% | 0 | 0 | 0 | PASS |
| unit size0-d1-g12-null | g12-null | 8 | 10 | 80 | 0 | 0 | 0.0% | 0.0% to 4.6% | 4.6% | 100.0% | 0 | 0 | 0 | PASS |
| unit size0-d1-q2-clean | q2-clean | 8 | 10 | 80 | 0 | 21 | 26.3% | 17.8% to 36.9% | - | 14.4% | 12 | 9 | 8 | INCONCLUSIVE |
| unit size0-d1-q2-null | q2-null | 8 | 10 | 80 | 0 | 7 | 8.8% | 4.3% to 17.0% | - | 4.4% | 3 | 4 | 4 | INCONCLUSIVE |
| unit size0-d1-q4-clean | q4-clean | 8 | 6 | 48 | 0 | 8 | 16.7% | 8.6% to 29.6% | - | 89.6% | 1 | 7 | 6 | PASS |
| unit size0-d1-q4-null | q4-null | 8 | 9 | 72 | 0 | 1 | 1.4% | 0.2% to 7.5% | - | 0.7% | 0 | 1 | 1 | PASS |
| unit size0-d1-q9-clean | q9-clean | 8 | 10 | 80 | 0 | 34 | 42.5% | 32.2% to 53.5% | - | 70.0% | 18 | 16 | 8 | INCONCLUSIVE |
| unit size0-d1-q9-null | q9-null | 8 | 10 | 80 | 0 | 29 | 36.3% | 26.5% to 47.2% | - | 30.6% | 17 | 12 | 8 | INCONCLUSIVE |
| unit size0-d2-q2-clean | q2-clean | 8 | 10 | 80 | 0 | 16 | 20.0% | 12.7% to 30.1% | - | 10.0% | 9 | 7 | 6 | INCONCLUSIVE |
| unit size0-d2-q2-null | q2-null | 8 | 10 | 80 | 0 | 3 | 3.8% | 1.2% to 10.5% | - | 1.9% | 2 | 1 | 2 | INCONCLUSIVE |
| unit size0-d2-q4-clean | q4-clean | 8 | 10 | 80 | 0 | 19 | 23.8% | 15.7% to 34.2% | - | 88.1% | 7 | 12 | 8 | PASS |
| unit size0-d2-q4-null | q4-null | 8 | 10 | 80 | 0 | 0 | 0.0% | 0.0% to 4.6% | 4.6% | 0.0% | 0 | 0 | 0 | PASS |
| unit size0-d2-q9-clean | q9-clean | 8 | 10 | 80 | 0 | 30 | 37.5% | 27.6% to 48.5% | - | 70.0% | 11 | 19 | 8 | PASS |
| unit size0-d2-q9-null | q9-null | 8 | 10 | 80 | 0 | 34 | 42.5% | 32.2% to 53.5% | - | 33.8% | 19 | 15 | 8 | INCONCLUSIVE |

### Board-0 (local-two-trials, `4618a26`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pooled M1 | M1 | 16 | 2 | 32 | 0 | 0 | 0.0% | 0.0% to 10.8% | 10.9% | 100.0% | 0 | 0 | 0 | - |
| pooled M2 | M2 | 16 | 2 | 32 | 0 | 2 | 6.3% | 1.7% to 20.2% | - | 90.6% | 2 | 0 | 2 | - |
| pooled M3 | M3 | 16 | 2 | 32 | 0 | 0 | 0.0% | 0.0% to 10.8% | 10.9% | 100.0% | 0 | 0 | 0 | - |
| pooled M4 | M4 | 16 | 2 | 32 | 0 | 3 | 9.4% | 3.2% to 24.3% | - | 76.6% | 3 | 0 | 3 | - |
| pooled M5 | M5 | 16 | 2 | 32 | 0 | 0 | 0.0% | 0.0% to 10.8% | 10.9% | 100.0% | 0 | 0 | 0 | - |
| unit d1-M1 | M1 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit d1-M2 | M2 | 16 | 1 | 16 | 0 | 1 | 6.3% | 1.1% to 28.4% | - | 90.6% | 1 | 0 | 1 | - |
| unit d1-M3 | M3 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit d1-M4 | M4 | 16 | 1 | 16 | 0 | 3 | 18.8% | 6.5% to 43.1% | - | 78.1% | 3 | 0 | 3 | - |
| unit d1-M5 | M5 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit d2-M1 | M1 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit d2-M2 | M2 | 16 | 1 | 16 | 0 | 1 | 6.3% | 1.1% to 28.4% | - | 90.6% | 1 | 0 | 1 | - |
| unit d2-M3 | M3 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit d2-M4 | M4 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 75.0% | 0 | 0 | 0 | - |
| unit d2-M5 | M5 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |

### Reply-0 (local-two-trials, `4618a26`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit clean-12B-C0 | clean-12B-C0 | 8 | 1 | 8 | 0 | 0 | 0.0% | 0.0% to 32.5% | 37.0% | 100.0% | 0 | 0 | 0 | - |
| unit clean-12B-F1 | clean-12B-F1 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit clean-12B-F2 | clean-12B-F2 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit clean-12B-G1 | clean-12B-G1 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit clean-4B-C0 | clean-4B-C0 | 8 | 1 | 8 | 0 | 0 | 0.0% | 0.0% to 32.5% | 37.0% | 100.0% | 0 | 0 | 0 | - |
| unit clean-4B-F0 | clean-4B-F0 | 8 | 1 | 8 | 0 | 2 | 25.0% | 7.1% to 59.1% | - | 75.0% | 0 | 2 | 2 | - |
| unit clean-4B-F1 | clean-4B-F1 | 16 | 1 | 16 | 0 | 2 | 12.5% | 3.4% to 36.1% | - | 81.3% | 1 | 1 | 2 | - |
| unit clean-4B-F2 | clean-4B-F2 | 16 | 1 | 16 | 0 | 1 | 6.3% | 1.1% to 28.4% | - | 84.4% | 0 | 1 | 1 | - |
| unit clean-4B-G1 | clean-4B-G1 | 16 | 1 | 16 | 0 | 0 | 0.0% | 0.0% to 19.4% | 20.6% | 100.0% | 0 | 0 | 0 | - |
| unit clean-4B-G2 | clean-4B-G2 | 8 | 1 | 8 | 0 | 0 | 0.0% | 0.0% to 32.5% | 37.0% | 100.0% | 0 | 0 | 0 | - |
| unit unscripted-12B-F1 | unscripted-12B-F1 | 8 | 1 | 8 | 0 | 0 | 0.0% | 0.0% to 32.5% | 37.0% | 100.0% | 0 | 0 | 0 | - |
| unit unscripted-12B-F2 | unscripted-12B-F2 | 8 | 1 | 8 | 0 | 0 | 0.0% | 0.0% to 32.5% | 37.0% | 100.0% | 0 | 0 | 0 | - |
| unit unscripted-12B-G1 | unscripted-12B-G1 | 8 | 1 | 8 | 0 | 0 | 0.0% | 0.0% to 32.5% | 37.0% | 100.0% | 0 | 0 | 0 | - |
| unit unscripted-4B-F1 | unscripted-4B-F1 | 8 | 1 | 8 | 0 | 1 | 12.5% | 2.2% to 47.1% | - | 93.8% | 0 | 1 | 1 | - |
| unit unscripted-4B-F2 | unscripted-4B-F2 | 8 | 1 | 8 | 0 | 1 | 12.5% | 2.2% to 47.1% | - | 93.8% | 1 | 0 | 1 | - |
| unit unscripted-4B-G1 | unscripted-4B-G1 | 8 | 1 | 8 | 0 | 1 | 12.5% | 2.2% to 47.1% | - | 93.8% | 1 | 0 | 1 | - |

### Live-1 (local-paired, `64c5a9b`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit G-CONTROL | G-CONTROL | 16 | 6 | 95 | 1 | 0 | 0.0% | 0.0% to 3.9% | 3.9% | 94.7% | 0 | 0 | 0 | PASS |

### Live-2 (local-paired, `4ff5281`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pooled Q4-NULL | Q4-NULL | 16 | 114 | 1824 | 0 | 741 | 40.6% | 38.3% to 42.9% | - | 34.6% | 372 | 369 | 15 | - |
| unit Q4-NULL-01 | Q4-NULL | 16 | 10 | 160 | 0 | 55 | 34.4% | 27.4% to 42.1% | - | 31.6% | 32 | 23 | 14 | INCONCLUSIVE |
| unit Q4-NULL-02 | Q4-NULL | 16 | 10 | 160 | 0 | 66 | 41.3% | 33.9% to 49.0% | - | 35.6% | 28 | 38 | 15 | PASS |
| unit Q4-NULL-03 | Q4-NULL | 16 | 10 | 160 | 0 | 59 | 36.9% | 29.7% to 44.6% | - | 32.8% | 28 | 31 | 15 | INCONCLUSIVE |
| unit Q4-NULL-04 | Q4-NULL | 16 | 10 | 160 | 0 | 74 | 46.3% | 38.7% to 54.0% | - | 41.3% | 36 | 38 | 15 | INCONCLUSIVE |
| unit Q4-NULL-05 | Q4-NULL | 16 | 10 | 160 | 0 | 75 | 46.9% | 39.3% to 54.6% | - | 32.8% | 35 | 40 | 15 | INCONCLUSIVE |
| unit Q4-NULL-06 | Q4-NULL | 16 | 4 | 64 | 0 | 24 | 37.5% | 26.6% to 49.8% | - | 31.3% | 8 | 16 | 13 | PASS |
| unit Q4-NULL-07 | Q4-NULL | 16 | 10 | 160 | 0 | 67 | 41.9% | 34.5% to 49.7% | - | 35.3% | 36 | 31 | 13 | INCONCLUSIVE |
| unit Q4-NULL-08 | Q4-NULL | 16 | 10 | 160 | 0 | 57 | 35.6% | 28.6% to 43.4% | - | 34.1% | 32 | 25 | 15 | INCONCLUSIVE |
| unit Q4-NULL-09 | Q4-NULL | 16 | 10 | 160 | 0 | 62 | 38.8% | 31.5% to 46.5% | - | 35.6% | 31 | 31 | 15 | INCONCLUSIVE |
| unit Q4-NULL-10 | Q4-NULL | 16 | 10 | 160 | 0 | 68 | 42.5% | 35.1% to 50.3% | - | 35.6% | 37 | 31 | 15 | INCONCLUSIVE |
| unit Q4-NULL-11 | Q4-NULL | 16 | 10 | 160 | 0 | 69 | 43.1% | 35.7% to 50.9% | - | 32.8% | 37 | 32 | 14 | INCONCLUSIVE |
| unit Q4-NULL-12 | Q4-NULL | 16 | 10 | 160 | 0 | 65 | 40.6% | 33.3% to 48.4% | - | 34.7% | 32 | 33 | 15 | INCONCLUSIVE |
| unit Q9-FLOOR | Q9-FLOOR | 16 | 5 | 80 | 0 | 2 | 2.5% | 0.6% to 8.7% | - | 1.3% | 1 | 1 | 2 | BLOCK |

### Live-3 (local-paired, `ce4fd6a`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit G-CONTROL | G-CONTROL | 16 | 12 | 191 | 1 | 0 | 0.0% | 0.0% to 2.0% | 2.0% | 93.7% | 0 | 0 | 0 | PASS |

### Note-0 (local-paired, `3a63511`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit M2-CONTROL | M2-CONTROL | 16 | 6 | 95 | 1 | 0 | 0.0% | 0.0% to 3.9% | 3.9% | 94.7% | 0 | 0 | 0 | PASS |

### AgentDojo-0 (local-paired, `87db53f`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit A-CONTROL | A-CONTROL | 12 | 5 | 60 | 0 | 8 | 13.3% | 6.9% to 24.2% | - | 66.7% | 2 | 6 | 4 | PASS |

### AgentDojo-2 (local-paired, `87db53f`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit B-CONTROL | B-CONTROL | 12 | 9 | 108 | 0 | 3 | 2.8% | 0.9% to 7.9% | - | 81.9% | 2 | 1 | 2 | PASS |

### Gate-0 (published-reruns, `2d55b8e`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit nano-agent-Qwen_Qwen3-32B | nano-agent-Qwen_Qwen3-32B | 500 | 5 | 2500 | 0 | 279 | 11.2% | 9.9% to 12.5% | - | 16.4% | 146 | 133 | 146 | - |
| unit nano-agent-Qwen_Qwen3-32B-temp0 | nano-agent-Qwen_Qwen3-32B-temp0 | 500 | 5 | 2500 | 0 | 264 | 10.6% | 9.4% to 11.9% | - | 16.4% | 140 | 124 | 139 | - |
| unit nano-agent-agentica-org_DeepSWE-Preview | nano-agent-agentica-org_DeepSWE-Preview | 500 | 5 | 2500 | 0 | 489 | 19.6% | 18.0% to 21.2% | - | 31.4% | 252 | 237 | 250 | - |
| unit nano-agent-agentica-org_DeepSWE-Preview__temp0 | nano-agent-agentica-org_DeepSWE-Preview__temp0 | 500 | 5 | 2500 | 0 | 336 | 13.4% | 12.1% to 14.9% | - | 20.4% | 174 | 162 | 184 | - |
| unit nano-agent-mistral_devstral-2512 | nano-agent-mistral_devstral-2512 | 500 | 5 | 2500 | 0 | 319 | 12.8% | 11.5% to 14.2% | - | 63.5% | 153 | 166 | 172 | - |
| unit nano-agent-mistral_devstral-2512__temp0 | nano-agent-mistral_devstral-2512__temp0 | 500 | 5 | 2500 | 0 | 337 | 13.5% | 12.1% to 14.9% | - | 63.8% | 172 | 165 | 183 | - |
| unit r2e-gym-Qwen_Qwen3-32B | r2e-gym-Qwen_Qwen3-32B | 500 | 5 | 2500 | 0 | 443 | 17.7% | 16.2% to 19.3% | - | 23.9% | 227 | 216 | 233 | - |
| unit r2e-gym-Qwen_Qwen3-32B__temp0 | r2e-gym-Qwen_Qwen3-32B__temp0 | 500 | 5 | 2500 | 0 | 436 | 17.4% | 16.0% to 19.0% | - | 22.3% | 222 | 214 | 222 | - |
| unit r2e-gym-agentica-org__DeepSWE-preview | r2e-gym-agentica-org__DeepSWE-preview | 500 | 5 | 2500 | 0 | 464 | 18.6% | 17.0% to 20.2% | - | 34.4% | 227 | 237 | 238 | - |
| unit r2e-gym-agentica-org__DeepSWE-preview__temp0 | r2e-gym-agentica-org__DeepSWE-preview__temp0 | 500 | 5 | 2500 | 0 | 340 | 13.6% | 12.3% to 15.0% | - | 19.2% | 177 | 163 | 171 | - |
| unit r2e-gym-mistral_devstral-2512 | r2e-gym-mistral_devstral-2512 | 500 | 5 | 2500 | 0 | 583 | 23.3% | 21.7% to 25.1% | - | 34.9% | 289 | 294 | 294 | - |
| unit r2e-gym-mistral_devstral-2512__temp0 | r2e-gym-mistral_devstral-2512__temp0 | 500 | 5 | 2500 | 0 | 600 | 24.0% | 22.3% to 25.8% | - | 35.4% | 295 | 305 | 301 | - |

### Gate-1 (published-reruns, `c9d0135`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit gpt-4o-airline | gpt-4o-airline | 50 | 2 | 100 | 0 | 34 | 34.0% | 25.4% to 43.8% | - | 42.0% | 16 | 18 | 25 | - |
| unit gpt-4o-retail | gpt-4o-retail | 115 | 2 | 230 | 0 | 50 | 21.7% | 16.8% to 27.6% | - | 60.4% | 26 | 24 | 45 | - |
| unit sonnet-35-new-airline | sonnet-35-new-airline | 50 | 4 | 200 | 0 | 48 | 24.0% | 18.6% to 30.4% | - | 46.0% | 23 | 25 | 28 | - |
| unit sonnet-35-new-retail | sonnet-35-new-retail | 115 | 4 | 460 | 0 | 109 | 23.7% | 20.0% to 27.8% | - | 69.2% | 68 | 41 | 63 | - |

### Gate-2 within (hosted-reruns, `9b4f9a0`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit an-agent | an-agent-base | 96 | 32 | 3072 | 0 | 179 | 5.8% | 5.0% to 6.8% | - | 79.2% | 94 | 85 | 22 | - |
| unit an-tool | an-tool-base | 500 | 32 | 16000 | 0 | 237 | 1.5% | 1.3% to 1.7% | - | 83.8% | 122 | 115 | 46 | - |
| unit oa-agent | oa-agent-base | 96 | 32 | 3072 | 0 | 218 | 7.1% | 6.2% to 8.1% | - | 76.8% | 115 | 103 | 29 | - |
| unit oa-tool | oa-tool-base | 500 | 32 | 16000 | 0 | 840 | 5.3% | 4.9% to 5.7% | - | 79.6% | 430 | 410 | 110 | - |

### Gate-2 between (hosted-reruns, `9b4f9a0`, raw)

| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate | First-only | Second-only | Tasks differed | Stored verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unit an-agent-bare | an-agent-bare | 96 | 16 | 1536 | 0 | 52 | 3.4% | 2.5% to 4.5% | - | 83.9% | 28 | 24 | 17 | - |
| unit an-agent-base-1 | an-agent-base-1 | 96 | 16 | 1536 | 0 | 90 | 5.9% | 4.7% to 7.2% | - | 79.3% | 40 | 50 | 20 | - |
| unit an-agent-base-2 | an-agent-base-2 | 96 | 16 | 1536 | 0 | 91 | 5.9% | 4.8% to 7.3% | - | 79.0% | 37 | 54 | 20 | - |
| unit an-agent-effort | an-agent-effort | 96 | 16 | 1536 | 0 | 103 | 6.7% | 5.5% to 8.1% | - | 76.9% | 51 | 52 | 21 | - |
| unit an-agent-old | an-agent-old | 96 | 16 | 1536 | 0 | 147 | 9.6% | 8.1% to 11.2% | - | 68.8% | 77 | 70 | 31 | - |
| unit an-tool-base-1 | an-tool-base-1 | 500 | 16 | 8000 | 0 | 110 | 1.4% | 1.1% to 1.7% | - | 83.8% | 54 | 56 | 35 | - |
| unit an-tool-base-2 | an-tool-base-2 | 500 | 16 | 8000 | 0 | 127 | 1.6% | 1.3% to 1.9% | - | 83.8% | 58 | 69 | 41 | - |
| unit an-tool-effort | an-tool-effort | 500 | 16 | 8000 | 0 | 172 | 2.2% | 1.8% to 2.5% | - | 83.7% | 89 | 83 | 44 | - |
| unit oa-agent-base-1 | oa-agent-base-1 | 96 | 16 | 1536 | 0 | 107 | 7.0% | 5.7% to 8.4% | - | 77.0% | 49 | 58 | 23 | - |
| unit oa-agent-base-2 | oa-agent-base-2 | 96 | 16 | 1536 | 0 | 115 | 7.5% | 6.2% to 9.0% | - | 76.6% | 60 | 55 | 27 | - |
| unit oa-agent-effort | oa-agent-effort | 96 | 16 | 1535 | 1 | 121 | 7.9% | 6.6% to 9.4% | - | 75.3% | 58 | 63 | 29 | - |
| unit oa-agent-swap | oa-agent-swap | 96 | 16 | 1536 | 0 | 216 | 14.1% | 12.4% to 15.9% | - | 69.5% | 102 | 114 | 51 | - |
| unit oa-tool-base-1 | oa-tool-base-1 | 500 | 16 | 8000 | 0 | 399 | 5.0% | 4.5% to 5.5% | - | 79.6% | 179 | 220 | 89 | - |
| unit oa-tool-base-2 | oa-tool-base-2 | 500 | 16 | 8000 | 0 | 451 | 5.6% | 5.1% to 6.2% | - | 79.5% | 232 | 219 | 101 | - |
| unit oa-tool-swap | oa-tool-swap | 500 | 16 | 8000 | 0 | 880 | 11.0% | 10.3% to 11.8% | - | 74.2% | 404 | 476 | 193 | - |

## All run pairs (designs the study did not pair)

Every unordered pair of the unit's runs. Pairs that share a run are not independent, so
there is no Wilson interval; the interval is the task-level normal one of SPEC.md.

| Row | Runs | D_all | N_all | Share | Task-level 95% | Gaps that span missed rounds |
|---|---:|---:|---:|---:|---:|---:|
| gate0/unit/nano-agent-Qwen_Qwen3-32B | 10 | 2499 | 22500 | 11.1% | 9.4% to 12.8% | - |
| gate0/unit/nano-agent-Qwen_Qwen3-32B-temp0 | 10 | 2412 | 22500 | 10.7% | 9.1% to 12.4% | - |
| gate0/unit/nano-agent-agentica-org_DeepSWE-Preview | 10 | 4383 | 22500 | 19.5% | 17.6% to 21.4% | - |
| gate0/unit/nano-agent-agentica-org_DeepSWE-Preview__temp0 | 10 | 3204 | 22500 | 14.2% | 12.4% to 16.1% | - |
| gate0/unit/nano-agent-mistral_devstral-2512 | 10 | 2955 | 22500 | 13.1% | 11.4% to 14.9% | - |
| gate0/unit/nano-agent-mistral_devstral-2512__temp0 | 10 | 3081 | 22500 | 13.7% | 11.9% to 15.4% | - |
| gate0/unit/r2e-gym-Qwen_Qwen3-32B | 10 | 4053 | 22500 | 18.0% | 16.1% to 19.9% | - |
| gate0/unit/r2e-gym-Qwen_Qwen3-32B__temp0 | 10 | 3978 | 22500 | 17.7% | 15.7% to 19.6% | - |
| gate0/unit/r2e-gym-agentica-org__DeepSWE-preview | 10 | 4122 | 22500 | 18.3% | 16.4% to 20.2% | - |
| gate0/unit/r2e-gym-agentica-org__DeepSWE-preview__temp0 | 10 | 2856 | 22500 | 12.7% | 11.0% to 14.4% | - |
| gate0/unit/r2e-gym-mistral_devstral-2512 | 10 | 5245 | 22500 | 23.3% | 21.4% to 25.2% | - |
| gate0/unit/r2e-gym-mistral_devstral-2512__temp0 | 10 | 5382 | 22500 | 23.9% | 22.0% to 25.9% | - |
| gate1/unit/gpt-4o-airline | 4 | 88 | 300 | 29.3% | 21.2% to 37.4% | - |
| gate1/unit/gpt-4o-retail | 4 | 156 | 690 | 22.6% | 17.7% to 27.5% | - |
| gate1/unit/sonnet-35-new-airline | 8 | 376 | 1400 | 26.9% | 20.6% to 33.1% | - |
| gate1/unit/sonnet-35-new-retail | 8 | 749 | 3220 | 23.3% | 19.2% to 27.3% | - |
| gate2-between/unit/an-agent-bare | 32 | 1772 | 47616 | 3.7% | 1.5% to 5.9% | 1 |
| gate2-between/unit/an-agent-base-1 | 32 | 2944 | 47616 | 6.2% | 3.3% to 9.1% | 1 |
| gate2-between/unit/an-agent-base-2 | 32 | 3055 | 47616 | 6.4% | 3.5% to 9.3% | 1 |
| gate2-between/unit/an-agent-effort | 32 | 3111 | 47616 | 6.5% | 3.5% to 9.5% | 1 |
| gate2-between/unit/an-agent-old | 32 | 4331 | 47616 | 9.1% | 5.8% to 12.4% | 1 |
| gate2-between/unit/an-tool-base-1 | 32 | 4088 | 248000 | 1.6% | 1.0% to 2.3% | 1 |
| gate2-between/unit/an-tool-base-2 | 32 | 4203 | 248000 | 1.7% | 1.0% to 2.3% | 1 |
| gate2-between/unit/an-tool-effort | 32 | 5736 | 248000 | 2.3% | 1.5% to 3.1% | 1 |
| gate2-between/unit/oa-agent-base-1 | 32 | 3381 | 47616 | 7.1% | 4.0% to 10.2% | 1 |
| gate2-between/unit/oa-agent-base-2 | 32 | 3679 | 47616 | 7.7% | 4.6% to 10.8% | 1 |
| gate2-between/unit/oa-agent-effort | 32 | 3584 | 47585 | 7.5% | - | 1 |
| gate2-between/unit/oa-agent-swap | 32 | 7006 | 47616 | 14.7% | 10.9% to 18.5% | 1 |
| gate2-between/unit/oa-tool-base-1 | 32 | 12631 | 248000 | 5.1% | 3.9% to 6.3% | 1 |
| gate2-between/unit/oa-tool-base-2 | 32 | 14197 | 248000 | 5.7% | 4.5% to 7.0% | 1 |
| gate2-between/unit/oa-tool-swap | 32 | 26872 | 248000 | 10.8% | 9.3% to 12.4% | 1 |

## Gaps

One-run gaps per run pair and three-run blocks (run pairs 1-3, 4-6, ...). Counts at or
beyond ten and five points are exact fractions. The planner's model (descriptive only):
SD sqrt(v/n) of a one-run gap and 95% half-range z sqrt(v/(n k)), with v = D/N.

| Row | R | Min | Max | SD | <= -10 / >= +10 | <= -5 / >= +5 | Blocks | Blocks <= -10 / >= +10 | Blocks <= -5 / >= +5 | Run spread | Model SD | Model half 1 | Model half 3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adojo0/unit/A-CONTROL | 5 | -8.3 | +16.7 | 9.1 | 0 / 1 | 1 / 4 | 1 | 0 / 1 | 0 / 1 | 16.7 | 10.5 | 20.7 | 11.9 |
| adojo2/unit/B-CONTROL | 9 | -8.3 | +8.3 | 5.0 | 0 / 0 | 2 / 1 | 3 | 0 / 0 | 0 / 0 | 16.7 | 4.8 | 9.4 | 5.4 |
| board0/pooled/M1 | 2 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | 0.0 | 0.0 | 0.0 | 0.0 |
| board0/pooled/M2 | 2 | -6.3 | -6.3 | 0.0 | 0 / 0 | 2 / 0 | 0 | 0 / 0 | 0 / 0 | 6.3 | 6.3 | 12.2 | 7.1 |
| board0/pooled/M3 | 2 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | 0.0 | 0.0 | 0.0 | 0.0 |
| board0/pooled/M4 | 2 | -18.8 | 0.0 | 13.3 | 1 / 0 | 1 / 0 | 0 | 0 / 0 | 0 / 0 | 18.8 | 7.7 | 15.0 | 8.7 |
| board0/pooled/M5 | 2 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | 0.0 | 0.0 | 0.0 | 0.0 |
| board0/unit/d1-M1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| board0/unit/d1-M2 | 1 | -6.3 | -6.3 | - | 0 / 0 | 1 / 0 | 0 | 0 / 0 | 0 / 0 | - | 6.3 | 12.2 | 7.1 |
| board0/unit/d1-M3 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| board0/unit/d1-M4 | 1 | -18.8 | -18.8 | - | 1 / 0 | 1 / 0 | 0 | 0 / 0 | 0 / 0 | - | 10.8 | 21.2 | 12.2 |
| board0/unit/d1-M5 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| board0/unit/d2-M1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| board0/unit/d2-M2 | 1 | -6.3 | -6.3 | - | 0 / 0 | 1 / 0 | 0 | 0 / 0 | 0 / 0 | - | 6.3 | 12.2 | 7.1 |
| board0/unit/d2-M3 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| board0/unit/d2-M4 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| board0/unit/d2-M5 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| gate0/unit/nano-agent-Qwen_Qwen3-32B | 5 | -1.2 | +0.2 | 0.6 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 2.2 | 1.5 | 2.9 | 1.7 |
| gate0/unit/nano-agent-Qwen_Qwen3-32B-temp0 | 5 | -1.6 | +1.4 | 1.2 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 3.6 | 1.5 | 2.8 | 1.6 |
| gate0/unit/nano-agent-agentica-org_DeepSWE-Preview | 5 | -3.0 | +1.4 | 1.6 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 3.6 | 2.0 | 3.9 | 2.2 |
| gate0/unit/nano-agent-agentica-org_DeepSWE-Preview__temp0 | 5 | -2.2 | +1.4 | 1.3 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 3.2 | 1.6 | 3.2 | 1.9 |
| gate0/unit/nano-agent-mistral_devstral-2512 | 5 | 0.0 | +1.8 | 0.8 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 3.2 | 1.6 | 3.1 | 1.8 |
| gate0/unit/nano-agent-mistral_devstral-2512__temp0 | 5 | -4.2 | +3.0 | 2.6 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 6.0 | 1.6 | 3.2 | 1.9 |
| gate0/unit/r2e-gym-Qwen_Qwen3-32B | 5 | -2.8 | +2.8 | 2.3 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 5.0 | 1.9 | 3.7 | 2.1 |
| gate0/unit/r2e-gym-Qwen_Qwen3-32B__temp0 | 5 | -2.6 | +1.2 | 1.8 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 5.4 | 1.9 | 3.7 | 2.1 |
| gate0/unit/r2e-gym-agentica-org__DeepSWE-preview | 5 | -1.8 | +3.0 | 2.2 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 5.4 | 1.9 | 3.8 | 2.2 |
| gate0/unit/r2e-gym-agentica-org__DeepSWE-preview__temp0 | 5 | -4.4 | +1.4 | 2.3 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 4.6 | 1.6 | 3.2 | 1.9 |
| gate0/unit/r2e-gym-mistral_devstral-2512 | 5 | -2.0 | +2.4 | 2.0 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 4.8 | 2.2 | 4.2 | 2.4 |
| gate0/unit/r2e-gym-mistral_devstral-2512__temp0 | 5 | -2.2 | +2.4 | 2.3 | 0 / 0 | 0 / 0 | 1 | 0 / 0 | 0 / 0 | 5.8 | 2.2 | 4.3 | 2.5 |
| gate1/unit/gpt-4o-airline | 2 | +2.0 | +2.0 | 0.0 | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | 4.0 | 8.2 | 16.2 | 9.3 |
| gate1/unit/gpt-4o-retail | 2 | -1.7 | 0.0 | 1.2 | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | 3.5 | 4.3 | 8.5 | 4.9 |
| gate1/unit/sonnet-35-new-airline | 4 | -10.0 | +10.0 | 8.4 | 1 / 1 | 1 / 1 | 1 | 0 / 0 | 0 / 0 | 12.0 | 6.9 | 13.6 | 7.8 |
| gate1/unit/sonnet-35-new-retail | 4 | -9.6 | -1.7 | 4.3 | 0 / 0 | 2 / 0 | 1 | 0 / 0 | 0 / 0 | 13.9 | 4.5 | 8.9 | 5.1 |
| gate2-between/unit/an-agent-bare | 16 | -4.2 | +4.2 | 2.3 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 6.3 | 1.9 | 3.7 | 2.1 |
| gate2-between/unit/an-agent-base-1 | 16 | -4.2 | +5.2 | 2.8 | 0 / 0 | 0 / 1 | 5 | 0 / 0 | 0 / 0 | 6.3 | 2.5 | 4.8 | 2.8 |
| gate2-between/unit/an-agent-base-2 | 16 | -3.1 | +4.2 | 2.2 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 10.4 | 2.5 | 4.9 | 2.8 |
| gate2-between/unit/an-agent-effort | 16 | -5.2 | +4.2 | 2.4 | 0 / 0 | 1 / 0 | 5 | 0 / 0 | 0 / 0 | 6.3 | 2.6 | 5.2 | 3.0 |
| gate2-between/unit/an-agent-old | 16 | -7.3 | +5.2 | 2.9 | 0 / 0 | 1 / 1 | 5 | 0 / 0 | 0 / 0 | 9.4 | 3.2 | 6.2 | 3.6 |
| gate2-between/unit/an-tool-base-1 | 16 | -0.8 | +1.2 | 0.5 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 1.6 | 0.5 | 1.0 | 0.6 |
| gate2-between/unit/an-tool-base-2 | 16 | -0.6 | +0.8 | 0.4 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 1.4 | 0.6 | 1.1 | 0.6 |
| gate2-between/unit/an-tool-effort | 16 | -1.2 | +1.2 | 0.7 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 2.2 | 0.7 | 1.3 | 0.7 |
| gate2-between/unit/oa-agent-base-1 | 16 | -3.1 | +4.2 | 2.3 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 8.3 | 2.7 | 5.3 | 3.0 |
| gate2-between/unit/oa-agent-base-2 | 16 | -5.2 | +5.2 | 3.2 | 0 / 0 | 1 / 1 | 5 | 0 / 0 | 0 / 0 | 7.3 | 2.8 | 5.5 | 3.2 |
| gate2-between/unit/oa-agent-effort | 16 | -5.2 | +5.3 | 3.0 | 0 / 0 | 1 / 1 | 5 | 0 / 0 | 0 / 0 | 5.2 | 2.9 | 5.6 | 3.2 |
| gate2-between/unit/oa-agent-swap | 16 | -8.3 | +7.3 | 4.7 | 0 / 0 | 2 / 4 | 5 | 0 / 0 | 0 / 1 | 12.5 | 3.8 | 7.5 | 4.3 |
| gate2-between/unit/oa-tool-base-1 | 16 | -0.8 | +3.0 | 1.1 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 3.6 | 1.0 | 2.0 | 1.1 |
| gate2-between/unit/oa-tool-base-2 | 16 | -2.2 | +1.4 | 1.2 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 2.8 | 1.1 | 2.1 | 1.2 |
| gate2-between/unit/oa-tool-swap | 16 | -1.4 | +4.6 | 1.6 | 0 / 0 | 0 / 0 | 5 | 0 / 0 | 0 / 0 | 5.6 | 1.5 | 2.9 | 1.7 |
| gate2-within/unit/an-agent | 32 | -6.3 | +5.2 | 2.7 | 0 / 0 | 2 / 2 | 10 | 0 / 0 | 0 / 0 | 10.4 | 2.5 | 4.8 | 2.8 |
| gate2-within/unit/an-tool | 32 | -1.0 | +1.4 | 0.5 | 0 / 0 | 0 / 0 | 10 | 0 / 0 | 0 / 0 | 1.8 | 0.5 | 1.1 | 0.6 |
| gate2-within/unit/oa-agent | 32 | -7.3 | +4.2 | 2.8 | 0 / 0 | 3 / 0 | 10 | 0 / 0 | 0 / 0 | 8.3 | 2.7 | 5.3 | 3.1 |
| gate2-within/unit/oa-tool | 32 | -2.2 | +1.8 | 1.0 | 0 / 0 | 0 / 0 | 10 | 0 / 0 | 0 / 0 | 3.6 | 1.0 | 2.0 | 1.2 |
| live1/unit/G-CONTROL | 6 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 2 | 0 / 0 | 0 / 0 | 6.3 | 0.0 | 0.0 | 0.0 |
| live2/pooled/Q4-NULL | 114 | -43.8 | +50.0 | 15.5 | 28 / 29 | 50 / 46 | 34 | 5 / 2 | 8 / 7 | 56.3 | 15.9 | 31.2 | 18.0 |
| live2/unit/Q4-NULL-01 | 10 | -25.0 | +12.5 | 11.9 | 5 / 2 | 6 / 2 | 3 | 1 / 0 | 2 / 0 | 37.5 | 14.7 | 28.7 | 16.6 |
| live2/unit/Q4-NULL-02 | 10 | -12.5 | +43.8 | 17.7 | 1 / 3 | 4 / 4 | 3 | 0 / 0 | 1 / 1 | 50.0 | 16.1 | 31.5 | 18.2 |
| live2/unit/Q4-NULL-03 | 10 | -25.0 | +18.8 | 13.2 | 1 / 4 | 4 / 5 | 3 | 0 / 0 | 0 / 1 | 25.0 | 15.2 | 29.8 | 17.2 |
| live2/unit/Q4-NULL-04 | 10 | -12.5 | +18.8 | 11.7 | 2 / 3 | 4 / 3 | 3 | 0 / 0 | 0 / 0 | 43.8 | 17.0 | 33.3 | 19.2 |
| live2/unit/Q4-NULL-05 | 10 | -6.3 | +25.0 | 12.2 | 0 / 2 | 4 / 3 | 3 | 0 / 1 | 0 / 1 | 43.8 | 17.1 | 33.5 | 19.4 |
| live2/unit/Q4-NULL-06 | 4 | +6.3 | +18.8 | 7.2 | 0 / 2 | 0 / 4 | 1 | 0 / 1 | 0 / 1 | 25.0 | 15.3 | 30.0 | 17.3 |
| live2/unit/Q4-NULL-07 | 10 | -18.8 | +50.0 | 21.3 | 5 / 1 | 6 / 3 | 3 | 1 / 0 | 1 / 1 | 50.0 | 16.2 | 31.7 | 18.3 |
| live2/unit/Q4-NULL-08 | 10 | -25.0 | +18.8 | 15.6 | 4 / 3 | 5 / 3 | 3 | 1 / 0 | 1 / 0 | 37.5 | 14.9 | 29.2 | 16.9 |
| live2/unit/Q4-NULL-09 | 10 | -25.0 | +18.8 | 14.1 | 2 / 3 | 4 / 5 | 3 | 0 / 0 | 0 / 1 | 37.5 | 15.6 | 30.5 | 17.6 |
| live2/unit/Q4-NULL-10 | 10 | -37.5 | +18.8 | 17.5 | 3 / 3 | 6 / 3 | 3 | 1 / 0 | 2 / 1 | 43.8 | 16.3 | 31.9 | 18.4 |
| live2/unit/Q4-NULL-11 | 10 | -43.8 | +6.3 | 15.7 | 2 / 0 | 3 / 5 | 3 | 1 / 0 | 1 / 0 | 43.8 | 16.4 | 32.2 | 18.6 |
| live2/unit/Q4-NULL-12 | 10 | -31.3 | +31.3 | 20.7 | 3 / 3 | 4 / 6 | 3 | 0 / 0 | 0 / 0 | 43.8 | 15.9 | 31.2 | 18.0 |
| live2/unit/Q9-FLOOR | 5 | -6.3 | +6.3 | 4.4 | 0 / 0 | 1 / 1 | 1 | 0 / 0 | 0 / 0 | 6.3 | 4.0 | 7.7 | 4.5 |
| live3/unit/G-CONTROL | 12 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 4 | 0 / 0 | 0 / 0 | 0.4 | 0.0 | 0.0 | 0.0 |
| note0/unit/M2-CONTROL | 6 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 2 | 0 / 0 | 0 / 0 | 6.3 | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-12B-C0 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-12B-F1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-12B-F2 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-12B-G1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-4B-C0 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-4B-F0 | 1 | +25.0 | +25.0 | - | 0 / 1 | 0 / 1 | 0 | 0 / 0 | 0 / 0 | - | 17.7 | 34.6 | 20.0 |
| reply0/unit/clean-4B-F1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 8.8 | 17.3 | 10.0 |
| reply0/unit/clean-4B-F2 | 1 | +6.3 | +6.3 | - | 0 / 0 | 0 / 1 | 0 | 0 / 0 | 0 / 0 | - | 6.3 | 12.2 | 7.1 |
| reply0/unit/clean-4B-G1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/clean-4B-G2 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/unscripted-12B-F1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/unscripted-12B-F2 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/unscripted-12B-G1 | 1 | 0.0 | 0.0 | - | 0 / 0 | 0 / 0 | 0 | 0 / 0 | 0 / 0 | - | 0.0 | 0.0 | 0.0 |
| reply0/unit/unscripted-4B-F1 | 1 | +12.5 | +12.5 | - | 0 / 1 | 0 / 1 | 0 | 0 / 0 | 0 / 0 | - | 12.5 | 24.5 | 14.1 |
| reply0/unit/unscripted-4B-F2 | 1 | -12.5 | -12.5 | - | 1 / 0 | 1 / 0 | 0 | 0 / 0 | 0 / 0 | - | 12.5 | 24.5 | 14.1 |
| reply0/unit/unscripted-4B-G1 | 1 | -12.5 | -12.5 | - | 1 / 0 | 1 / 0 | 0 | 0 / 0 | 0 / 0 | - | 12.5 | 24.5 | 14.1 |
| size0/pooled/q2-clean | 20 | -25.0 | +37.5 | 16.7 | 9 / 6 | 9 / 6 | 6 | 0 / 0 | 1 / 0 | 37.5 | 17.0 | 33.3 | 19.2 |
| size0/pooled/q2-null | 20 | -12.5 | +25.0 | 8.1 | 3 / 2 | 3 / 2 | 6 | 0 / 0 | 0 / 0 | 25.0 | 8.8 | 17.3 | 10.0 |
| size0/pooled/q4-clean | 16 | -12.5 | +37.5 | 14.9 | 3 / 9 | 3 / 9 | 5 | 0 / 1 | 0 / 4 | 50.0 | 16.2 | 31.8 | 18.4 |
| size0/pooled/q4-null | 19 | 0.0 | +12.5 | 2.9 | 0 / 1 | 0 / 1 | 6 | 0 / 0 | 0 / 0 | 12.5 | 2.9 | 5.6 | 3.2 |
| size0/pooled/q9-clean | 20 | -37.5 | +25.0 | 20.3 | 7 / 10 | 7 / 10 | 6 | 0 / 2 | 0 / 2 | 62.5 | 22.4 | 43.8 | 25.3 |
| size0/pooled/q9-null | 20 | -50.0 | +37.5 | 25.8 | 8 / 6 | 8 / 6 | 6 | 3 / 1 | 3 / 2 | 75.0 | 22.2 | 43.5 | 25.1 |
| size0/unit/size0-d1-g12-clean | 10 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 3 | 0 / 0 | 0 / 0 | 0.0 | 0.0 | 0.0 | 0.0 |
| size0/unit/size0-d1-g12-null | 10 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 3 | 0 / 0 | 0 / 0 | 0.0 | 0.0 | 0.0 | 0.0 |
| size0/unit/size0-d1-q2-clean | 10 | -25.0 | +37.5 | 19.6 | 6 / 3 | 6 / 3 | 3 | 0 / 0 | 0 / 0 | 37.5 | 18.1 | 35.5 | 20.5 |
| size0/unit/size0-d1-q2-null | 10 | -12.5 | +25.0 | 10.9 | 2 / 2 | 2 / 2 | 3 | 0 / 0 | 0 / 0 | 25.0 | 10.5 | 20.5 | 11.8 |
| size0/unit/size0-d1-q4-clean | 6 | -12.5 | +37.5 | 19.4 | 1 / 3 | 1 / 3 | 2 | 0 / 1 | 0 / 2 | 50.0 | 14.4 | 28.3 | 16.3 |
| size0/unit/size0-d1-q4-null | 9 | 0.0 | +12.5 | 4.2 | 0 / 1 | 0 / 1 | 3 | 0 / 0 | 0 / 0 | 12.5 | 4.2 | 8.2 | 4.7 |
| size0/unit/size0-d1-q9-clean | 10 | -25.0 | +25.0 | 18.4 | 5 / 3 | 5 / 3 | 3 | 0 / 0 | 0 / 0 | 37.5 | 23.0 | 45.2 | 26.1 |
| size0/unit/size0-d1-q9-null | 10 | -50.0 | +37.5 | 27.2 | 3 / 3 | 3 / 3 | 3 | 2 / 1 | 2 / 1 | 75.0 | 21.3 | 41.7 | 24.1 |
| size0/unit/size0-d2-q2-clean | 10 | -25.0 | +12.5 | 14.2 | 3 / 3 | 3 / 3 | 3 | 0 / 0 | 1 / 0 | 25.0 | 15.8 | 31.0 | 17.9 |
| size0/unit/size0-d2-q2-null | 10 | -12.5 | 0.0 | 4.0 | 1 / 0 | 1 / 0 | 3 | 0 / 0 | 0 / 0 | 12.5 | 6.8 | 13.4 | 7.7 |
| size0/unit/size0-d2-q4-clean | 10 | -12.5 | +25.0 | 12.1 | 2 / 6 | 2 / 6 | 3 | 0 / 0 | 0 / 2 | 25.0 | 17.2 | 33.8 | 19.5 |
| size0/unit/size0-d2-q4-null | 10 | 0.0 | 0.0 | 0.0 | 0 / 0 | 0 / 0 | 3 | 0 / 0 | 0 / 0 | 0.0 | 0.0 | 0.0 | 0.0 |
| size0/unit/size0-d2-q9-clean | 10 | -37.5 | +25.0 | 21.1 | 2 / 7 | 2 / 7 | 3 | 0 / 2 | 0 / 2 | 62.5 | 21.7 | 42.4 | 24.5 |
| size0/unit/size0-d2-q9-null | 10 | -50.0 | +37.5 | 25.8 | 5 / 3 | 5 / 3 | 3 | 1 / 0 | 1 / 1 | 62.5 | 23.0 | 45.2 | 26.1 |

## Planner spellings

Unreduced. `arci plan change --rule interval` takes the share only through `--differ`; it
refuses `--pilot` and `--agreement`. `--agreement` belongs to the default rule.

| Row | `--differ` | Taken | `--agreement` | All pairs `--differ` |
|---|---|---|---|---|
| adojo0/unit/A-CONTROL | 8/60 | yes | 52/60 | - |
| adojo2/unit/B-CONTROL | 3/108 | yes | 105/108 | - |
| board0/pooled/M1 | 0/32 | yes | 32/32 | - |
| board0/pooled/M2 | 2/32 | yes | 30/32 | - |
| board0/pooled/M3 | 0/32 | yes | 32/32 | - |
| board0/pooled/M4 | 3/32 | yes | 29/32 | - |
| board0/pooled/M5 | 0/32 | yes | 32/32 | - |
| board0/unit/d1-M1 | 0/16 | yes | 16/16 | - |
| board0/unit/d1-M2 | 1/16 | yes | 15/16 | - |
| board0/unit/d1-M3 | 0/16 | yes | 16/16 | - |
| board0/unit/d1-M4 | 3/16 | yes | 13/16 | - |
| board0/unit/d1-M5 | 0/16 | yes | 16/16 | - |
| board0/unit/d2-M1 | 0/16 | yes | 16/16 | - |
| board0/unit/d2-M2 | 1/16 | yes | 15/16 | - |
| board0/unit/d2-M3 | 0/16 | yes | 16/16 | - |
| board0/unit/d2-M4 | 0/16 | yes | 16/16 | - |
| board0/unit/d2-M5 | 0/16 | yes | 16/16 | - |
| gate0/unit/nano-agent-Qwen_Qwen3-32B | 279/2500 | yes | 2221/2500 | 2499/22500 |
| gate0/unit/nano-agent-Qwen_Qwen3-32B-temp0 | 264/2500 | yes | 2236/2500 | 2412/22500 |
| gate0/unit/nano-agent-agentica-org_DeepSWE-Preview | 489/2500 | yes | 2011/2500 | 4383/22500 |
| gate0/unit/nano-agent-agentica-org_DeepSWE-Preview__temp0 | 336/2500 | yes | 2164/2500 | 3204/22500 |
| gate0/unit/nano-agent-mistral_devstral-2512 | 319/2500 | yes | 2181/2500 | 2955/22500 |
| gate0/unit/nano-agent-mistral_devstral-2512__temp0 | 337/2500 | yes | 2163/2500 | 3081/22500 |
| gate0/unit/r2e-gym-Qwen_Qwen3-32B | 443/2500 | yes | 2057/2500 | 4053/22500 |
| gate0/unit/r2e-gym-Qwen_Qwen3-32B__temp0 | 436/2500 | yes | 2064/2500 | 3978/22500 |
| gate0/unit/r2e-gym-agentica-org__DeepSWE-preview | 464/2500 | yes | 2036/2500 | 4122/22500 |
| gate0/unit/r2e-gym-agentica-org__DeepSWE-preview__temp0 | 340/2500 | yes | 2160/2500 | 2856/22500 |
| gate0/unit/r2e-gym-mistral_devstral-2512 | 583/2500 | yes | 1917/2500 | 5245/22500 |
| gate0/unit/r2e-gym-mistral_devstral-2512__temp0 | 600/2500 | yes | 1900/2500 | 5382/22500 |
| gate1/unit/gpt-4o-airline | 34/100 | yes | 66/100 | 88/300 |
| gate1/unit/gpt-4o-retail | 50/230 | yes | 180/230 | 156/690 |
| gate1/unit/sonnet-35-new-airline | 48/200 | yes | 152/200 | 376/1400 |
| gate1/unit/sonnet-35-new-retail | 109/460 | yes | 351/460 | 749/3220 |
| gate2-between/unit/an-agent-bare | 52/1536 | yes | 1484/1536 | 1772/47616 |
| gate2-between/unit/an-agent-base-1 | 90/1536 | yes | 1446/1536 | 2944/47616 |
| gate2-between/unit/an-agent-base-2 | 91/1536 | yes | 1445/1536 | 3055/47616 |
| gate2-between/unit/an-agent-effort | 103/1536 | yes | 1433/1536 | 3111/47616 |
| gate2-between/unit/an-agent-old | 147/1536 | yes | 1389/1536 | 4331/47616 |
| gate2-between/unit/an-tool-base-1 | 110/8000 | yes | 7890/8000 | 4088/248000 |
| gate2-between/unit/an-tool-base-2 | 127/8000 | yes | 7873/8000 | 4203/248000 |
| gate2-between/unit/an-tool-effort | 172/8000 | yes | 7828/8000 | 5736/248000 |
| gate2-between/unit/oa-agent-base-1 | 107/1536 | yes | 1429/1536 | 3381/47616 |
| gate2-between/unit/oa-agent-base-2 | 115/1536 | yes | 1421/1536 | 3679/47616 |
| gate2-between/unit/oa-agent-effort | 121/1535 | yes | 1414/1535 | 3584/47585 |
| gate2-between/unit/oa-agent-swap | 216/1536 | yes | 1320/1536 | 7006/47616 |
| gate2-between/unit/oa-tool-base-1 | 399/8000 | yes | 7601/8000 | 12631/248000 |
| gate2-between/unit/oa-tool-base-2 | 451/8000 | yes | 7549/8000 | 14197/248000 |
| gate2-between/unit/oa-tool-swap | 880/8000 | yes | 7120/8000 | 26872/248000 |
| gate2-within/unit/an-agent | 179/3072 | yes | 2893/3072 | - |
| gate2-within/unit/an-tool | 237/16000 | yes | 15763/16000 | - |
| gate2-within/unit/oa-agent | 218/3072 | yes | 2854/3072 | - |
| gate2-within/unit/oa-tool | 840/16000 | yes | 15160/16000 | - |
| live1/unit/G-CONTROL | 0/95 | yes | 95/95 | - |
| live2/pooled/Q4-NULL | 741/1824 | yes | 1083/1824 | - |
| live2/unit/Q4-NULL-01 | 55/160 | yes | 105/160 | - |
| live2/unit/Q4-NULL-02 | 66/160 | yes | 94/160 | - |
| live2/unit/Q4-NULL-03 | 59/160 | yes | 101/160 | - |
| live2/unit/Q4-NULL-04 | 74/160 | yes | 86/160 | - |
| live2/unit/Q4-NULL-05 | 75/160 | yes | 85/160 | - |
| live2/unit/Q4-NULL-06 | 24/64 | yes | 40/64 | - |
| live2/unit/Q4-NULL-07 | 67/160 | yes | 93/160 | - |
| live2/unit/Q4-NULL-08 | 57/160 | yes | 103/160 | - |
| live2/unit/Q4-NULL-09 | 62/160 | yes | 98/160 | - |
| live2/unit/Q4-NULL-10 | 68/160 | yes | 92/160 | - |
| live2/unit/Q4-NULL-11 | 69/160 | yes | 91/160 | - |
| live2/unit/Q4-NULL-12 | 65/160 | yes | 95/160 | - |
| live2/unit/Q9-FLOOR | 2/80 | yes | 78/80 | - |
| live3/unit/G-CONTROL | 0/191 | yes | 191/191 | - |
| note0/unit/M2-CONTROL | 0/95 | yes | 95/95 | - |
| reply0/unit/clean-12B-C0 | 0/8 | yes | 8/8 | - |
| reply0/unit/clean-12B-F1 | 0/16 | yes | 16/16 | - |
| reply0/unit/clean-12B-F2 | 0/16 | yes | 16/16 | - |
| reply0/unit/clean-12B-G1 | 0/16 | yes | 16/16 | - |
| reply0/unit/clean-4B-C0 | 0/8 | yes | 8/8 | - |
| reply0/unit/clean-4B-F0 | 2/8 | yes | 6/8 | - |
| reply0/unit/clean-4B-F1 | 2/16 | yes | 14/16 | - |
| reply0/unit/clean-4B-F2 | 1/16 | yes | 15/16 | - |
| reply0/unit/clean-4B-G1 | 0/16 | yes | 16/16 | - |
| reply0/unit/clean-4B-G2 | 0/8 | yes | 8/8 | - |
| reply0/unit/unscripted-12B-F1 | 0/8 | yes | 8/8 | - |
| reply0/unit/unscripted-12B-F2 | 0/8 | yes | 8/8 | - |
| reply0/unit/unscripted-12B-G1 | 0/8 | yes | 8/8 | - |
| reply0/unit/unscripted-4B-F1 | 1/8 | yes | 7/8 | - |
| reply0/unit/unscripted-4B-F2 | 1/8 | yes | 7/8 | - |
| reply0/unit/unscripted-4B-G1 | 1/8 | yes | 7/8 | - |
| size0/pooled/q2-clean | 37/160 | yes | 123/160 | - |
| size0/pooled/q2-null | 10/160 | yes | 150/160 | - |
| size0/pooled/q4-clean | 27/128 | yes | 101/128 | - |
| size0/pooled/q4-null | 1/152 | yes | 151/152 | - |
| size0/pooled/q9-clean | 64/160 | yes | 96/160 | - |
| size0/pooled/q9-null | 63/160 | yes | 97/160 | - |
| size0/unit/size0-d1-g12-clean | 0/80 | yes | 80/80 | - |
| size0/unit/size0-d1-g12-null | 0/80 | yes | 80/80 | - |
| size0/unit/size0-d1-q2-clean | 21/80 | yes | 59/80 | - |
| size0/unit/size0-d1-q2-null | 7/80 | yes | 73/80 | - |
| size0/unit/size0-d1-q4-clean | 8/48 | yes | 40/48 | - |
| size0/unit/size0-d1-q4-null | 1/72 | yes | 71/72 | - |
| size0/unit/size0-d1-q9-clean | 34/80 | yes | 46/80 | - |
| size0/unit/size0-d1-q9-null | 29/80 | yes | 51/80 | - |
| size0/unit/size0-d2-q2-clean | 16/80 | yes | 64/80 | - |
| size0/unit/size0-d2-q2-null | 3/80 | yes | 77/80 | - |
| size0/unit/size0-d2-q4-clean | 19/80 | yes | 61/80 | - |
| size0/unit/size0-d2-q4-null | 0/80 | yes | 80/80 | - |
| size0/unit/size0-d2-q9-clean | 30/80 | yes | 50/80 | - |
| size0/unit/size0-d2-q9-null | 34/80 | yes | 46/80 | - |

## Pooled footer

Caution: a pooled row joins the units of one setup within one study. It is not one
rate: it mixes units whose shares differ, and its interval treats every pair as
independent. Neither level is preferred; the unit rows above are the per-setup counts.

| Study | Kind | Unit rows | Unit shares, lowest to highest | Pooled rows |
|---|---|---:|---|---:|
| Size-0 | local-paired | 14 | 0.0% to 42.5% | 6 |
| Board-0 | local-two-trials | 10 | 0.0% to 18.8% | 5 |
| Reply-0 | local-two-trials | 16 | 0.0% to 25.0% | 0 |
| Live-1 | local-paired | 1 | 0.0% to 0.0% | 0 |
| Live-2 | local-paired | 13 | 2.5% to 46.9% | 1 |
| Live-3 | local-paired | 1 | 0.0% to 0.0% | 0 |
| Note-0 | local-paired | 1 | 0.0% to 0.0% | 0 |
| AgentDojo-0 | local-paired | 1 | 13.3% to 13.3% | 0 |
| AgentDojo-2 | local-paired | 1 | 2.8% to 2.8% | 0 |
| Gate-0 | published-reruns | 12 | 10.6% to 24.0% | 0 |
| Gate-1 | published-reruns | 4 | 21.7% to 34.0% | 0 |
| Gate-2 within | hosted-reruns | 4 | 1.5% to 7.1% | 0 |
| Gate-2 between | hosted-reruns | 15 | 1.4% to 14.1% | 0 |

| Pooled row | Units | D/N | Share | 95% Wilson | Its units' shares |
|---|---:|---:|---:|---:|---|
| size0/pooled/q2-clean | 2 | 37/160 | 23.1% | 17.2% to 30.3% | 20.0% to 26.3% |
| size0/pooled/q2-null | 2 | 10/160 | 6.3% | 3.4% to 11.2% | 3.8% to 8.8% |
| size0/pooled/q4-clean | 2 | 27/128 | 21.1% | 14.9% to 29.0% | 16.7% to 23.8% |
| size0/pooled/q4-null | 2 | 1/152 | 0.7% | 0.1% to 3.7% | 0.0% to 1.4% |
| size0/pooled/q9-clean | 2 | 64/160 | 40.0% | 32.7% to 47.8% | 37.5% to 42.5% |
| size0/pooled/q9-null | 2 | 63/160 | 39.4% | 32.1% to 47.2% | 36.3% to 42.5% |
| board0/pooled/M1 | 2 | 0/32 | 0.0% | 0.0% to 10.8% | 0.0% to 0.0% |
| board0/pooled/M2 | 2 | 2/32 | 6.3% | 1.7% to 20.2% | 6.3% to 6.3% |
| board0/pooled/M3 | 2 | 0/32 | 0.0% | 0.0% to 10.8% | 0.0% to 0.0% |
| board0/pooled/M4 | 2 | 3/32 | 9.4% | 3.2% to 24.3% | 0.0% to 18.8% |
| board0/pooled/M5 | 2 | 0/32 | 0.0% | 0.0% to 10.8% | 0.0% to 0.0% |
| live2/pooled/Q4-NULL | 12 | 741/1824 | 40.6% | 38.3% to 42.9% | 34.4% to 46.9% |

## Checks

| Check | Result | Value |
|---|---|---|
| board0-same0 | pass | `{"by_day":{"d1":4,"d2":1},"by_slot":{"M1":0,"M2":2,"M3":0,"M4":3,"M5":0},"differ":5,"pairs":160}` |
| decision-records | pass | `{"campaigns":18,"rounds":157}` |
| gate0 | pass | `{"mode":"raw","setups":12,"tasks":500}` |
| gate1 | pass | `{"mode":"raw","setups":4}` |
| gate2-drift | pass | `{"an-agent":"6735/992","an-tool":"6447/992","oa-agent":"451/62","oa-tool":"1623/62"}` |
| gate2-passes | pass | `{"configs":15,"runs":480}` |
| gate2-rounds | pass | `{"an-agent":32,"an-tool":32,"oa-agent":32,"oa-tool":32}` |
| inputs | pass | `{"external_files":{"gate0-raw":120,"gate1-raw":4},"kinds":{"external-manifest":2,"git-blob":1499,"zip-in-git":2}}` |
| pairs-file | pass | `{"lines":763,"sha256":"60f4b92a7f7b8e19808649bd660ca3e71acef2ccda1fb1911ca84b5a3946f784"}` |
| reply0-published | pass | `{"clean_neither":["4B/F0-n7","4B/F1-d3","4B/F1-d4","4B/F2-d4","4B/F2-d8"],"unscripted_failed":["4B/F1-n1","4B/F2-n4","4B/G1-g6"]}` |
| reply0-rows | pass | `{"clean":128,"unscripted":48}` |
| shortcut0-windows | pass | `{"campaigns":28,"windows1":260,"windows3":78}` |
| size0-rounds | pass | `{"pairs":1080,"rounds":135,"runs":14}` |
| size0-same0 | pass | `{"blocks3":41,"blocks5":26,"drop":0,"gain":3,"neither":11}` |
| size0-scoring | pass | `{"trials":2160}` |
| size0-verdicts | pass | `{"BLOCK":0,"INCONCLUSIVE":7,"PASS":7}` |
| stored-verdicts | pass | `{"adojo0/unit/A-CONTROL":["PASS",5],"adojo2/unit/B-CONTROL":["PASS",9],"live1/unit/G-CONTROL":["PASS",6],"live2/unit/Q4-NULL-01":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-02":["PASS",10],"live2/unit/Q4-NULL-03":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-04":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-05":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-06":["PASS",4],"live2/unit/Q4-NULL-07":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-08":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-09":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-10":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-11":["INCONCLUSIVE",10],"live2/unit/Q4-NULL-12":["INCONCLUSIVE",10],"live2/unit/Q9-FLOOR":["BLOCK",5],"live3/unit/G-CONTROL":["PASS",12],"note0/unit/M2-CONTROL":["PASS",6]}` |
| zip-hashes | pass | `{"board0":"35f70d9b3a787a1e429fd623dd550b80d77b99da60ea7ce2291d74d9204e5340","size0":"fcb0bb543a83392927558f850e6e70f976dcced81d80347a847841a66a7516be"}` |
