# 0038: a per-task warning across all tasks

Record of 2026-12-13. The maintainer asked for this step on 2026-12-12, after a reader of the
launch post wrote: "a task that passed in most baseline rounds and failed in every candidate
round fails the check on its own, whatever the overall verdict. With 6 tasks you can just list
them, with 96+ you'd want a correction for running that many per-task tests, or keep it as a
warning." It changes no verdict, no rule, no record format and no exit status. This record sets
no version and authorizes no release.

## The decision

1. After every check-change verdict that evaluated at least one round, ARCI prints a warning
   list: the tasks that got worse on their own, chosen across **all** registered tasks with a
   false discovery rate of at most 1 in 40. With none, it says that none was flagged.
2. The list is a warning. It never changes the verdict, the exit status, a sealed record, a
   digest, a manifest, a plan or the JSON report. A named task that must veto the verdict is
   still `--critical` (default rule).
3. It is printed on stdout and in `verdict.txt` for every rule, in `arci verdict` replays of
   `arci-change/2` and `arci-change/3` rules, and in the Markdown of `arci change-report`. It is
   not printed for ERROR or when no round was evaluated.

## The statistics

For task i, count over the evaluated rounds L, the rounds where the old version passed and the
new one failed, and W, the rounds where the old version failed and the new one passed. Rounds
where both sides agree, and errored pairs, are left out.

- Null hypothesis for task i: in every round, given everything before it, the chance of a loss
  is at most the chance of a win.
- For each stake b in [0, 1], the product over rounds of 1 + b(L_r - W_r) is a nonnegative
  supermartingale under that null, whatever the dependence between the two versions within a
  round and between tasks. A fixed mixture over b is one too.
- The e-value of task i is the uniform mixture over theta in (1/2, 1] with b = 2 theta - 1:

  e_i = integral from 1/2 to 1 of 2 (2 theta)^L (2 (1 - theta))^W d theta.

  It depends on L and W alone, so it is computed exactly, as a fraction, from the per-task
  counts ARCI already keeps. With W = 0 it equals (2^(L+1) - 1) / (L + 1).
- The tasks are combined with the e-Benjamini-Hochberg procedure (Wang and Ramdas, 2022), run
  once, on the e-values at the round where the campaign stopped: with K registered tasks and
  q = 1/40, sort the e-values in decreasing order and flag the k* largest, where k* is the
  largest k with e_(k) >= K / (q k). Its false discovery rate is at most q under any dependence
  between the tasks. The procedure is never applied to running maxima.
- Validity at ARCI's stopping round needs each per-task process to be a supermartingale for the
  shared round sequence. That holds under the assumption ARCI already states: rounds are
  independent of one another given what is registered, such as the randomized side order.

## What it can and cannot do

- Any valid paired test gains at most a factor of 2 per loss. With this mixture, a task alone
  needs at least 15 losses in a row with no win to be flagged among 96 tasks (11 among 6 tasks,
  13 among 20, 18 among 500). The output prints the number for the campaign and the rounds it evaluated, so a
  short run that could not flag anything says so.
- An empty list is not evidence that no task got worse.
- It is a warning. A gate that fails the check on its own (for example e-Holm at a family-wise
  error of 1/40, with its budget stated next to the main BLOCK budget) is left for a later
  record.

## Sources

- R. Wang, A. Ramdas, "False discovery rate control with e-values", JRSSB 2022 (e-BH, Theorem 2).
- V. Vovk, R. Wang, "E-values: calibration, combination and applications", Ann. Statist. 2021.
- Stopped e-BH and running-maxima pitfalls: recent work cited in the maintainer's research notes
  (e-BH on running maxima does not control the false discovery rate under arbitrary dependence).
