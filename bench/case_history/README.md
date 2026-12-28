# Replays of the case-history rule

`arci check-change --rule case-history` is an opt-in and experimental rule. It is made for losses close
to the margin. [Its contract](../../docs/STATISTICS_CASE_HISTORY.md) says how it decides. This folder
plays it many times and compares it with the standard rule. It uses the same module as ARCI itself, and
it needs no network and no key. The [folder `lean`](lean/README.md) has the proof of the error limit,
checked by a computer.

```bash
python -m bench.case_history.replay --runs 150
```

This prints [tables 1 to 7](TABLES.md). It takes about 45 minutes with 2 processes, and `--jobs` sets
another number. The [tables with whole launches of another project](miro/TABLES.md) come from `python -m
bench.case_history.miro.report`, in about 10 minutes. The draws are fixed, so everybody gets the same
page.

## What it does

The study of [21 real changes](../decafclaw_history/README.md) has 51 comparisons of an old and a new
version. Each version answered the same cases in 30 launches. We also swap the two versions, so there
are 102 rows.

A replay draws whole launches of both versions at random, and the same launch can come again. So we know
the real loss of each row exactly. Then we can set the margin a little above it (PASS is right), a
little below it (BLOCK is right) or exactly at it (both are wrong).

Table 3 uses made-up answers instead. There, the cases of a launch have good and bad moments together.
In table 4, one launch in the first 20 rounds failed completely, and all its cases were graded as fails.

In table 5, the old launches play both versions, and then the new version is made worse: by rare
outages, or a little more in every round. There, we set the margin to the average loss of all 40 rounds.
So neither PASS nor BLOCK is right. The last lines of that table are about one launch in the first 20
rounds in which only about a fifth of the cases failed.

The rule was found and tuned with the samples of the study, and tables 1, 2, 4 and 5 use the same
samples. Table 6 uses other answers: those of ARCI's own runs in the study. The formula was not chosen
with them, but their verdicts were the reason to look for a new rule. First, each run is played once, in
its real order. Then tables 1 and 2 and the last lines of table 5 are made again from these answers, for
30 comparisons in both directions. Table 1 is also shown for the same 30 with the samples.

Table 7 has launches that we made up from the answers of another project.
[home-assistant-datasets](https://github.com/allenporter/home-assistant-datasets/tree/b7bf53d94bc0427a64ebca7a37676f32ced37840/reports)
by Allen Porter (Apache-2.0) asks many models to control a made-up home, and publishes the answers with
their grades. [other_project.csv](other_project.csv) has the names of the cases and the grades: `P` for
"Good" and `f` for all else, one letter for each time the case was asked. If the service failed, that
counts as a fail, as it does there. [A small program](other_project.py) made this file from the reports.
It takes the sets `assist`, `assist-mini` and `questions`. The fourth set has only 4 cases, and the
older reports in the archive do not number their trials.

We play all pairs of two kinds. 16 have one model and two versions of the software, with no report of
that model in between. 470 have two models and the same version. The first kind is closer to how ARCI is
used. In two of these 16, the service failed for the new version, and the loss was more than 50 points.
No margin up to 30 points fits them, so the numbers for close margins come from the other 14.

That project asked each case mostly 4, 5 or 10 times, all in a row. So there are no launches that we
could draw. Also, a case that fails 1 time in 20 mostly looks perfect in so few answers. If we drew them
again and again, cases would look steadier than they are, and that would flatter this rule. So we first
estimate how often each case could really pass, from its own answers and from those of all other cases,
for both sides together. Then we draw pass rates from this estimate, and make up 100 launches with them.

This is the second version of table 7. The first one had only a part of the reports and a random choice
of the pairs, and it estimated each side on its own. A review showed that this was unfair to the
standard rule. We knew the results of the first version when we made the second one. The rule itself was
not changed after we saw the answers.

For the last check we recorded whole launches of another project ourselves.
[miro-mcp-server](https://github.com/olgasafonova/miro-mcp-server) by Olga Safonova (MIT) gives an agent
77 to 110 tools for a whiteboard, and its own cases ask for the right tool. We took eight of its
versions, the ones before and after four real changes to the texts of the tools. In each of 40 rounds,
every version answered 106 cases with `claude-haiku-5-5`. That makes 320 launches with 33,920 answers,
and none is missing.

[The plan](miro/PLAN.md) was written before the first call. It says what we count and how we read it,
and it names every later change. There were two trial runs. The first one failed a condition of the
plan, because only 2 cases ever changed their result. In the second one the model could think first, and
it could also answer without a tool. That run met all conditions. A first start of the main run, with
six versions, was stopped after one launch, and nobody looked at its answers. The rule was finished
before all of this, and it was not changed after we saw the answers.

These launches are drawn in two ways: both launches of a round together, as in a real run, or each one
on its own, as in tables 1 and 2. A third way draws 5 rounds in a row.

## What it shows

All numbers are for at most 40 rounds.

- **It decides more often if the loss is close to the margin.** With the margin 3 points away from the
  real loss, the right verdict came in 94.5% of the campaigns, after 39 launches on average. The
  standard rule had 82%, after 44 launches. At 2 points it was 74% against 47%.
- **On other answers of the same study, it does as well.** With the margin 3 points away, the right
  verdict came in 91.1% of the campaigns, and in 71.0% with the standard rule. At 2 points it was 68.2%
  against 31.0%. These are 30 comparisons that are harder than the rest, above all for the standard
  rule. On the samples, the same 30 gave 92.0% against 72.7%, and 66.4% against 31.5%.
- **In their real order, all verdicts were right.** In the 14 runs in which the standard rule had no
  verdict before round 20, this rule had 5 and the standard rule 2. In the 37 others the standard rule
  was done earlier, and this rule had 15 verdicts by then. ARCI ended each run when the standard rule
  had its verdict, so this is no fair race for either rule. One of the 5 is less sure: without the first
  10 launches, which gave us the idea for these runs, the loss of `cb0e7dce-haiku-to-luna` is 4.6 to 8.8
  points ([results of the study](../decafclaw_history/results/TABLES.md)) and no longer clearly above 5.
- **On launches made up from the answers of another project, it also decides more often.** With the
  margin 3 points away, it was 97.5% against 82.4% for two versions of the software, and 99.0% against
  65.4% for two models. At 2 points it was 84.4% against 52.1% for two versions of the software, and
  92.1% against 37.9% for two models.
- **On whole launches of another project, it decides far more often.** With both launches of a round
  drawn together and the margin 2 points away, the right verdict came in 85.3% of the campaigns, after
  56 launches on average. The standard rule had 36.4%, after 66. At 3 points it was 98.9% against 75.4%,
  after 37 and 43 launches. If each launch is drawn on its own, the numbers are nearly the same. The
  lead does not come from one version: without any one of the eight, it is still at least 46 points at 2
  points. But it depends on the versions. Most of the pairs are versions that do not follow each other.
  For the three real changes that we could play, the right verdict came in 85% against 51% at 2 points,
  and in 97% against 92% at 3.
- **On average, it stays within the limit there.** With the margin at the real loss, a wrong PASS came
  in 1.34% and a wrong BLOCK in 1.41% of the campaigns on average, and in 0.29% and 0.58% with the
  standard rule. Drawn on their own, it was 1.25% and 1.47% against 0.47% and 0.50%. The highest single
  row had 3.0% with both rules, which is within the noise of a single row. In a longer run that is not
  in the repository, one row was still a little above the limit, with a wrong PASS in 2.6% of the
  campaigns. With 5 rounds in a row it was 0.43% and 0.72% against 0.00% and 0.04%, and the highest row
  had 3.8%, or 3.2% in the longer run.
- **The estimate behind the made-up launches helps this rule a little.** We tested it with the samples:
  with the pass rates of all 30 launches, and with the rates that it gives if it sees only the first 5.
  At 2 points, this rule had 77.7% with the estimate and 75.8% with the known rates, and the standard
  rule had 48.6% and 48.5%. At 3 points it was 95.5% and 94.7%, and 81.5% and 81.8% with the standard
  rule. So the estimate looks about 2 points too good for this rule at 2 points, and less than 1 at 3.
  With other choices of 5 launches, its lead was about 3 points too big with the margin 2 points away,
  and about 1 with 3 points, in a run that is not in the repository.
- **It is slower in clear cases,** because no PASS or BLOCK comes before round 6. With the margin 10
  points away, it needed 14 launches and the standard rule 8. If nothing had changed, it was 22 against
  17. On the whole launches of the other project it was 13 against 5 with the margin 10 points away. In
  their real order and with a margin of 5 points, both rules gave the same verdict for all 56 rows
  there, and this rule needed 18 launches on average against 10.
- **It uses more of the allowed error.** With the margin at exactly the real loss, both verdicts are
  wrong, and the limit is 2.5% for each. A wrong PASS came in 0.86% and a wrong BLOCK in 1.16% of the
  campaigns on average. The standard rule had 0.38% and 0.40%. The highest single row of this rule had
  1.9% for PASS and 2.9% for BLOCK. In table 6 the averages were 1.34% and 1.07% against 0.32% and
  0.27%. There, this rule had three rows above 2.5% for PASS and one for BLOCK, with at most 3.1%. That
  is within the noise of a single row.
- **Two rows are a little above the limit for BLOCK.** A longer run with another program played them
  100,000 times each. This run is not in the repository. A wrong BLOCK came in 3.0% for a row with 83
  cases and in 2.7% for a row with 44. The cases of one recorded launch are not fully independent, and
  then the limit has no proof. On the first of these rows, the standard rule had 3.8% for a wrong PASS
  and 3.1% for a wrong BLOCK.
- **Shared bad moments do less harm, but only if they are short.** If every launch has a new moment, a
  wrong PASS or a wrong BLOCK came in at most 4% of the campaigns each, and in up to 48% with the
  standard rule. If a moment lasts for many launches, it was still 15.4% to 28.1%.
- **Waiting costs a little.** Without it, the right verdict would come in 95.2% and not 94.5% of the
  campaigns with the margin 3 points away, and about 2 launches earlier.
- **One launch that failed completely hardly ever gives a wrong verdict:** less than 0.1% against 73%,
  if it is one of the first 20 rounds.
  The price is that about half of the campaigns end without a verdict if nothing has changed and one
  launch of the new version failed.
- **A launch that failed only in part is not caught so well.** A failed launch of the old version can
  cause a wrong PASS, and one of the new version a wrong BLOCK. Here about a fifth of the cases failed
  in one of the first 20 rounds. The result depends on the answers. On the samples of the study, this
  rule was better on average: 2.14% wrong PASS (old version) and 2.21% wrong BLOCK (new version) against
  2.96% and 3.23% with the standard rule. But that lead comes from a few comparisons, above all from one
  with 83 cases. On the other answers of the same study, this rule was worse: 2.49% and 2.47% against
  1.67% and 1.86%. On launches made up from the answers of another project, it was 1.94% and 2.36%
  against 3.33% and 3.01% for two versions of the software, and 0.66% and 0.80% against 3.97% and 3.97%
  for two models. The highest single row had 6.3% on the samples, and 32.0% with the standard rule. In
  table 6 the highest row had 7.0% with this rule and 7.3% with the standard rule.
- **If the bad launch comes later, the standard rule is better on average.** In a run that is not in the
  repository, a launch that failed in part in rounds 21 to 40 gave these wrong verdicts in about 1.8% of
  the campaigns, and in about 0.8% with the standard rule. Over all 40 rounds the two were about equal.
- **Rare outages often give a wrong PASS.** Here each launch of the new version has a chance of 1 in 10
  to lose about 40% of its right answers. A wrong PASS came in 20.86% of the campaigns on average and in
  44.3% for the highest row. The standard rule had 31.11% and 59.0%, and also 25.92% wrong BLOCKs on
  average. An outage that has not happened yet leaves no trace in the results.
- **A slow drift gives a wrong PASS even more often,** because the first rounds look better than the
  average. Here the new version loses more and more of its right answers, up to 10% in the last round. A
  wrong PASS came in 34.34% of the campaigns on average and in 82.3% for the highest row. The standard
  rule had 44.39% and 93.7%.
- **A stronger drift is worse.** The drift above ends at a loss of about 6 to 8 points. In a run that is
  not in the repository, a drift that ends at 10 points gave a wrong PASS in 58.5% of the campaigns on
  average and in 99.7% for the highest row. The standard rule had 67.8% and nearly 100%.

## What it does not show

- The rule was found and tuned on the samples, so the numbers of tables 1, 2, 4 and 5 may look too good.
  Table 6 has other answers, but to the same cases, from the same project and about the same changes.
- Table 7 has another project, but no whole launches: each case there was asked several times in a row.
  So it shows nothing about launches that go up or down as a whole. The pairs share models and cases, so
  they are not separate tests. The 16 pairs with two versions are few, and most of them have the same
  set of cases. With other pairs, the lead of this rule could easily be 14 points bigger or smaller at 2
  points, and 10 at 3. We took that from the spread between the pairs, in a run that is not in the
  repository. The pairs with two models show how the rule does if many cases change. They are not what
  ARCI is mostly used for.
- **The launches of the other project hardly went up and down together.** We made three tests for it,
  and none found it for sure. One of them was just under its limit of 5% with the planned number of
  shuffles, and above it with more. Our best estimate is that a whole launch was typically about 0.7
  points better or worse than its cases on their own would give, and at most about 1.3. The first test
  would have found 1.3 points in 96% of made-up runs, but 0.7 points in only 26%. These numbers come
  from a run that is not in the repository. So it is still open what the rule does with strong ups and
  downs of real launches. In a simulation that is not in the repository either, all launches of about 10
  rounds in a row were better or worse together, typically by about 3 points. There this rule gave each
  wrong verdict in about 4% of the campaigns, and the standard rule in about 1%.
- The eight versions there make 28 pairs, but they share one project, one model and the same cases. So
  they are not 28 separate tests. In a run that is not in the repository, we drew versions, rounds and
  cases again. In 95% of these draws, the lead was between 21 and 69 points at 2 points, and between 2
  and 43 at 3.
- Of the wrong answers there, 82% are answers without any tool. The caller of the project's author
  forces the model to pick a tool, and we did not. When it used one, it was the right one in 87%. It got
  the tools without their parameters and only one turn. So the numbers say nothing about how good that
  project is, and the losses mostly show how often the model used a tool at all.
- The noise under the tables comes only from the draws. If the models had answered once more, the
  numbers would move too. In runs that are not in the repository, that was about 2 points at a distance
  of 2 points and about 1 point at 3 for tables 1 to 6. For the whole launches of the other project, the
  lead moved by up to about 10 points at 2 points and by up to about 4 at 3.
- The 51 comparisons come from one project and share many cases. They are not 51 separate tests.
- In table 1, BLOCK is the right verdict in only a few settings: 13 to 18 for a margin 2, 3 or 4 points
  away, and one for 10 points.
- We do not know how strong shared moments, outages and drifts are in practice. Tables 3 to 5 only show
  what they would do. Stronger or weaker ones give other numbers.
