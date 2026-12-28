# Replays of the case-history rule

`arci check-change --rule case-history` is an opt-in and experimental rule. It is made for small losses.
[Its contract](../../docs/STATISTICS_CASE_HISTORY.md) says how it decides. This folder plays it many
times and compares it with the standard rule. It uses the same module as ARCI itself, and it needs no
network and no key.

```bash
python -m bench.case_history.replay --runs 150
```

This prints [all tables](TABLES.md). It takes about half an hour with 2 processes, and `--jobs` sets
another number. The draws are fixed, so everybody gets the same page.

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
outages, or a little more in every round. There, the margin is the exact mean loss over all 40 rounds,
so both verdicts are wrong. The last lines of that table are about one launch in the first 20 rounds in
which only about a fifth of the cases failed.

The rule was found and tuned with the samples of the study, and tables 1, 2, 4 and 5 use the same
samples. Table 6 uses other answers: those of ARCI's own runs in the study. They were not used to choose
the rule. First, each run is played once, in its real order. Then tables 1 and 2 are made again from
these answers, for 30 comparisons in both directions.

## What it shows

All numbers are for at most 40 rounds.

- **It sees smaller losses.** With the margin 3 points away from the real loss, the right verdict came
  in 94.5% of the campaigns, after 39 launches on average. The standard rule had 82%, after 44 launches.
  At 2 points it was 74% against 47%.
- **On answers that were not used to choose it, it does about as well.** With the margin 3 points away,
  the right verdict came in 91% of the campaigns, and in 71% with the standard rule. At 2 points it was
  68% against 31%. With the margin at the real loss, a wrong PASS came in 1.3% and a wrong BLOCK in 1.1%
  on average, and in at most 3.1% for a single row. In the real order, 14 runs had used all of their 20
  rounds. The standard rule had 2 verdicts there and this rule 5, all of them right.
- **It is slower in clear cases,** because no PASS or BLOCK comes before round 6. With the margin 10
  points away, it needed 14 launches and the standard rule 8. If nothing had changed, it was 22 against
  17.
- **With the margin at exactly the real loss,** a wrong PASS came in 0.9% and a wrong BLOCK in 1.2% of
  the campaigns on average. The limit is 2.5% for each. The highest single row had 1.9% for PASS and
  2.9% for BLOCK.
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
  in one of the first 20 rounds. The wrong PASS came in 2.14% of the campaigns on average (standard
  rule: 2.96%), and the wrong BLOCK in 2.21% (3.23%). The highest single row had 6.3%, and 32.0% with
  the standard rule.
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
  Table 6 has other answers, but to the same cases, from the same project and about the same changes. A
  check on another project is still missing. It has to come before any release that recommends the rule.
- The 51 comparisons come from one project and share many cases. They are not 51 separate tests.
- BLOCK is the right verdict in only a few settings: 13 to 18 for a margin 2, 3 or 4 points away, and
  one for 10 points.
- We do not know how strong shared moments, outages and drifts are in practice. Tables 3 to 5 only show
  what they would do. Stronger or weaker ones give other numbers.
