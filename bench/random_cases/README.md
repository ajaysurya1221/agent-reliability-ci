# Replays of the rule that draws single cases

`arci check-change --rule random-cases` is an opt-in rule, also called Random Case Draw. It does not
run the whole list of cases in every round. It draws one case at random and runs it once with the
old and once with the new version. This is a **pair**. A **case** is one task of the list. After
each pair, the rule stops with PASS, BLOCK or ERROR, or it goes on. ERROR means here that a service
is probably down. [Its contract](../../docs/STATISTICS_RANDOM_CASES.md) says what it promises, and
why.

A live test with fresh answers of real models comes next. [Its plan](live/PLAN.md) was fixed before the
first campaign.

This folder plays the rule on the settings of [the older replays](../random_order/README.md). There,
the three older rules of ARCI were played: the standard rule, the case-history rule and the
random-order rule. It uses the same modules as ARCI itself, and it needs no network and no key.

```bash
python -m bench.random_cases.replay show
```

This prints [all tables](TABLES.md) in a few seconds, from the counts in [results](results) and in
[the results of the older replays](../random_order/results). To play all campaigns again, start the
parts of each table and then join them:

```bash
for table in miro miro-margin decafclaw decafclaw-margin made-up margin kinds outages; do
  for part in 1 2 3; do
    python -m bench.random_cases.replay play $table --part $part/3 --out runs/random_cases &
  done
  wait
done
python -m bench.random_cases.replay play kinds-rounds --out runs/random_cases
python -m bench.random_cases.replay join runs/random_cases
python -m bench.random_cases.replay show --write
```

All parts together need many hours on one core. They can also run one after the other or on
different machines, and each one says how long it took. `--runs` sets the number of campaigns for
each setting and way. The draws depend only on the names of the settings and ways. So everybody gets
the same counts, with any number of parts. The line with `kinds-rounds` plays the three older rules
on the one group of settings that the older replays do not have.

## What it does

We always know the real loss. So we can set the margin above it (PASS is right), below it (BLOCK is
right) or exactly at it. Then both are wrong, and each of them may come in at most 2.5% of the
campaigns.

- **Recorded launches** of miro-mcp-server and of the study of decafclaw (tables 1 and 2). These are
  the settings of tables 1 and 2 of [the older page](../random_order/TABLES.md). A pair takes the
  results that its case had in a recorded launch, and this launch is drawn anew for each pair.
- **Made-up suites** (tables 2 and 3). These are the settings of tables 3 and 4 of the older page:
  six suites, in which nothing moves, or good and bad moments make the cases easier or harder.
- **Six kinds of suites** with 50 cases (table 4). They go from a list in which all cases always
  pass to a list in which every case is like a coin. All four rules play them.
- **Outages** (table 5). A service that both versions use goes down before one of the first 100
  pairs, and it stays down.

The rule is used in three ways: with one old result for each case, with 10 of them, and with 8 pairs
at a time. The one old result comes from the first launch, which every campaign needs to find the
cases.

## What differs from the older replays

- **The cost is counted in case runs.** The older rules run all `N` cases in every round, so they
  need `N (1 + 2 rounds)` runs of a case. The new rule needs `N + 2 pairs`. Divided by `N`, this is
  the number of launches in the older tables.
- **All rules have the same cap:** 40 runs of each case with each version, on average. For the new
  rule this is `40 N` pairs. That is not the default of ARCI, which is 100 divided by the margin
  (2,000 pairs for a margin of 5 points), but at least 500 and at most 20,000 pairs. With few cases
  the cap here is lower than this default, and with many cases it is higher. If a list is short and
  the margin is small, the cap is too low for any PASS of the new rule, even if no result ever
  differs. This is so in about one of five settings of decafclaw with the margin 2 or 3 points above
  the loss. ARCI would refuse such a plan before the first pair. Here it counts as a campaign
  without a verdict.
- **A moment moves less at once.** In the older replays, a good or a bad moment moves all cases of a
  launch. Here it moves the runs that start at the same time, and with one pair at a time this is a
  single run. If each launch has a new moment, this is much easier for the new rule. A stretch that
  lasts is as long as in the older replays, counted in case runs.
- **Bad moments that last do not show in the recorded launches.** Each pair takes its results from a
  recorded launch of its own. In real use, a bad moment can last over many pairs. The older rules
  play whole recorded launches, so a bad moment at least stays within its launch there. Tables 2 and
  3 have stretches that last, in made-up suites.
- **The old results come from a calm time.** In the made-up suites, no moment moves them. In real
  use, the first launch has its moment too, and then the old results are worse hints. In a few
  trials of our own this made no clear difference to the number of pairs. The limit does not depend
  on the hints.
- **There are fewer campaigns.** One campaign of this rule takes much longer to compute. So the
  numbers of the new rule have more noise, and single settings say little. The tables name the
  noise.
- **The rules did not see the same draws.** On the older page they did.

## What it shows

The sentences and the numbers in this part are made from the counts. [The tables](TABLES.md) have
the numbers of campaigns, the noise and many more lines. **The new rule** is here the rule with one
old result and one pair at a time, if nothing else is said.

<!-- numbers from results/ begin -->

- **What it saves depends on the cases.** In the lines with 50 cases, the new rule needs between
  0.50 and 1.19 times the runs of the cheapest older rule. It needs fewer in 8 of the 12 lines. It
  does not in these: `all 50 can go either way, mostly right (90%)` with a loss of 0 points, `all 50
  can go either way, mostly right (90%)` with a loss of 20 points, `all 50 can go either way (70%)`
  with a loss of 0 points and `all 50 can go either way (70%)` with a loss of 20 points. It saves
  most where most cases always give the same result.
- **Next to the other two rules:** in these lines, the case-history rule needs between 1.16 and 5.19
  times the runs of the new rule, and the random-order rule needs between 1.27 and 5.98 times the
  runs.
- **Old results help if many cases can go either way.** With 10 of them, the new rule needs between
  0.64 and 1.00 times the runs that it needs with one.
- **Recorded launches of miro-mcp-server, margin 2 points away from the loss:** the new rule gives
  the right verdict in 64.1% of the campaigns. That is more often than the standard rule (36.4%),
  but less often than the case-history rule (85.3%) and the random-order rule (73.1%). With 10 old
  results it is 60.7%.
- **Recorded launches of miro-mcp-server, margin 3 points away from the loss:** the new rule gives
  the right verdict in 93.9% of the campaigns. That is more often than the standard rule (75.4%),
  but less often than the case-history rule (98.9%) and the random-order rule (96.6%). With 10 old
  results it is 92.4%.
- **Recorded launches of miro-mcp-server, margin 10 points away:** the new rule needs 3.9 launches
  on average. The older rules need 5.2 (standard), 13.1 (case-history) and 16.9 (random-order).
- **Recorded launches of decafclaw, margin 2 points away from the loss:** the new rule gives the
  right verdict in 59.5% of the campaigns. That is more often than the standard rule (47.2%), but
  less often than the case-history rule (74.1%) and the random-order rule (62.0%). With 10 old
  results it is 69.4%.
- **Recorded launches of decafclaw, margin 3 points away from the loss:** the new rule gives the
  right verdict in 81.5% of the campaigns. That is less often than the standard rule (81.7%), the
  case-history rule (94.5%) and the random-order rule (89.7%). With 10 old results it is 89.3%.
- **Recorded launches of decafclaw, margin 10 points away:** the new rule needs 7.1 launches on
  average. The older rules need 8.3 (standard), 13.6 (case-history) and 17.5 (random-order).
- **With the margin exactly at the loss, both verdicts are wrong.** The limit is 2.5% for each of
  them. In the 54 means of table 2 for the new rule, the highest one is 3.33%. That is above the
  limit, but not by more than the noise. The standard rule goes far over it if moments are strong.
- **How well it sees an outage depends on what still works.** If the new version is really worse and
  nothing works any more, 99.5% of the campaigns end in ERROR, and 0.0% in a PASS. If 40% of the
  right answers still come, it is 36.8% and 0.7%, and with 80% it is 0.0% and 0.5%.
- **A false alarm is possible.** In all tables without an outage, 1,000 of 89,580 campaigns ended in
  ERROR.

The share of right and of wrong verdicts, and the cost in runs of the whole list:

| Campaigns | What is counted | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---|---:|---:|---:|---:|---:|---:|
| miro-mcp-server, margin 2 points away | right verdict | 36.4% | 85.3% | 73.1% | 64.1% | 60.7% | 62.9% |
| miro-mcp-server, margin 2 points away | launches on average | 65.8 | 55.7 | 62.9 | 52.7 | 55.0 | 53.6 |
| miro-mcp-server, margin 3 points away | right verdict | 75.4% | 98.9% | 96.6% | 93.9% | 92.4% | 94.5% |
| miro-mcp-server, margin 3 points away | launches on average | 42.5 | 37.1 | 43.9 | 32.1 | 33.6 | 33.0 |
| miro-mcp-server, margin 10 points away | right verdict | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| miro-mcp-server, margin 10 points away | launches on average | 5.2 | 13.1 | 16.9 | 3.9 | 3.9 | 4.2 |
| miro-mcp-server, margin at the loss | wrong PASS / wrong BLOCK | 0.29% / 0.58% | 1.34% / 1.41% | 0.46% / 0.53% | 1.58% / 1.67% | 2.46% / 2.28% | 1.23% / 2.02% |
| decafclaw, margin 2 points away | right verdict | 47.2% | 74.1% | 62.0% | 59.5% | 69.4% | 58.9% |
| decafclaw, margin 2 points away | launches on average | 62.5 | 56.6 | 65.6 | 60.0 | 46.6 | 60.7 |
| decafclaw, margin 3 points away | right verdict | 81.7% | 94.5% | 89.7% | 81.5% | 89.3% | 82.3% |
| decafclaw, margin 3 points away | launches on average | 43.7 | 39.2 | 48.9 | 43.2 | 30.7 | 43.2 |
| decafclaw, margin 10 points away | right verdict | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| decafclaw, margin 10 points away | launches on average | 8.3 | 13.6 | 17.5 | 7.1 | 5.8 | 7.5 |
| decafclaw, margin at the loss | wrong PASS / wrong BLOCK | 0.38% / 0.40% | 0.86% / 1.16% | 0.31% / 0.29% | 1.08% / 0.54% | 1.72% / 1.81% | 0.98% / 0.59% |
| made-up, nothing moves | right verdict | 82.8% | 90.2% | 88.5% | 96.0% | 98.6% | 95.3% |
| made-up, nothing moves | launches on average | 37.4 | 42.0 | 46.3 | 25.5 | 19.7 | 26.8 |
| made-up, the second launch of each round is harder | right verdict | 82.9% | 71.1% | 84.3% | 95.2% | 98.0% | 96.0% |
| made-up, the second launch of each round is harder | launches on average | 34.8 | 51.6 | 49.7 | 26.2 | 20.5 | 26.4 |
| made-up, good and bad stretches that last | right verdict | 80.9% | 82.2% | 79.3% | 94.9% | 97.8% | 93.8% |
| made-up, good and bad stretches that last | launches on average | 37.3 | 49.0 | 53.2 | 27.0 | 21.6 | 28.0 |
| made-up, a new moment for each launch | right verdict | 80.9% | 55.0% | 61.7% | 93.1% | 96.7% | 94.2% |
| made-up, a new moment for each launch | launches on average | 33.8 | 59.8 | 61.7 | 28.2 | 22.1 | 28.4 |
| made-up, margin at the loss, nothing moves | wrong PASS / wrong BLOCK | 0.81% / 0.82% | 1.14% / 1.21% | 0.67% / 0.71% | 1.50% / 2.17% | 2.00% / 3.00% | 1.33% / 1.33% |
| made-up, margin at the loss, the second launch of each round is harder (strong) | wrong PASS / wrong BLOCK | 34.42% / 36.15% | 2.99% / 2.84% | 1.03% / 0.89% | 3.33% / 1.33% | 2.83% / 2.50% | 1.33% / 1.33% |
| made-up, margin at the loss, good and bad stretches that last (strong) | wrong PASS / wrong BLOCK | 17.41% / 18.72% | 2.62% / 2.49% | 0.87% / 0.83% | 1.33% / 1.33% | 2.17% / 1.00% | 1.50% / 0.83% |
| made-up, margin at the loss, a new moment for each launch (strong) | wrong PASS / wrong BLOCK | 38.48% / 40.34% | 1.33% / 1.37% | 1.49% / 1.66% | 2.17% / 2.67% | 2.50% / 2.50% | 1.00% / 1.83% |

Single runs of a case until the verdict, on average:

| 50 cases, margin of 10 points | Loss | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---|---:|---:|---:|---:|---:|---:|
| all 50 always pass | 0 points | 250 | 650 | 750 | 125 | 126 | 132 |
| all 50 always pass | 20 points | 350 | 650 | 750 | 183 | 182 | 190 |
| 40 always pass, 10 can go either way (70%) | 0 points | 320 | 664 | 810 | 212 | 173 | 232 |
| 40 always pass, 10 can go either way (70%) | 20 points | 512 | 671 | 845 | 285 | 252 | 301 |
| 25 always pass, 5 always fail, 20 can go either way (70%) | 0 points | 441 | 756 | 954 | 324 | 262 | 319 |
| 25 always pass, 5 always fail, 20 can go either way (70%) | 20 points | 686 | 800 | 969 | 397 | 325 | 417 |
| all 50 can go either way, mostly right (90%) | 0 points | 453 | 775 | 980 | 459 | 345 | 474 |
| all 50 can go either way, mostly right (90%) | 20 points | 635 | 1,002 | 1,222 | 666 | 536 | 774 |
| all 50 can go either way (70%) | 0 points | 956 | 1,280 | 1,407 | 998 | 666 | 1,037 |
| all 50 can go either way (70%) | 20 points | 962 | 1,338 | 1,464 | 1,149 | 739 | 1,153 |
| all 50 can go either way (50%) | 0 points | 1,202 | 1,414 | 1,521 | 1,142 | 810 | 1,208 |
| all 50 can go either way (50%) | 20 points | 1,010 | 1,377 | 1,511 | 998 | 782 | 1,068 |

How campaigns of the new rule end if a service goes down for good, with one pair at a time:

| What happens | The new version | ERROR | PASS | BLOCK | none |
|---|---|---:|---:|---:|---:|
| no outage | nothing changed | 0.0% | 96.7% | 0.0% | 3.3% |
| no outage | loses twice the margin | 0.0% | 0.0% | 95.3% | 4.7% |
| nothing works any more | nothing changed | 99.5% | 0.5% | 0.0% | 0.0% |
| nothing works any more | loses twice the margin | 99.5% | 0.0% | 0.5% | 0.0% |
| 20% of the right answers still come | nothing changed | 98.3% | 1.5% | 0.0% | 0.2% |
| 20% of the right answers still come | loses twice the margin | 98.0% | 0.0% | 1.5% | 0.5% |
| 40% of the right answers still come | nothing changed | 35.7% | 20.2% | 0.0% | 44.2% |
| 40% of the right answers still come | loses twice the margin | 36.8% | 0.7% | 1.8% | 60.7% |
| 60% of the right answers still come | nothing changed | 0.2% | 25.7% | 0.0% | 74.2% |
| 60% of the right answers still come | loses twice the margin | 0.5% | 1.3% | 4.2% | 94.0% |
| 80% of the right answers still come | nothing changed | 0.0% | 38.2% | 0.2% | 61.7% |
| 80% of the right answers still come | loses twice the margin | 0.0% | 0.5% | 12.7% | 86.8% |
| nothing works any more in one run of each pair | nothing changed | 0.0% | 14.3% | 0.7% | 85.0% |
| nothing works any more in one run of each pair | loses twice the margin | 0.0% | 1.3% | 5.5% | 93.2% |

<!-- numbers from results/ end -->

## What it does not show

- **It is no live test.** No number here comes from a campaign that was really run with this rule
  and with fresh answers of a model. [One live test](live/README.md) had such campaigns, with fresh
  answers of four models on three open-source projects.
- **A case that runs alone may behave differently.** All recorded results come from launches of the
  whole list. This rule runs one case at a time. If your cases need each other or disturb each
  other, these replays say nothing about that.
- **Time.** The tables count runs, not hours. Each single run starts your command once. If starting
  it takes long, many single runs can take more time than a few launches, also if they cost less.
  Running 8 pairs at a time helps with that.
- **How the rule was tuned.** The numbers in `src/arci/case_bets.py` decide how fast a verdict
  comes. They were chosen with seven other made-up suites, before the rule was played on the
  recorded launches. So the recorded launches did not shape them, but these suites did.
- **Losses of another size.** In all made-up suites in which one verdict is right, the new version
  loses nothing or exactly twice the margin. The rule bets on just these two cases, so they suit it.
  The recorded launches have losses at other distances, and there the rule has a harder time if the
  loss is close to the margin.
- **Real old results may be older.** In the replays, all old results come from the version that the
  campaign tests. If yours come from an earlier version or another model, they are worse hints, and
  the rule needs more pairs. The limit stays.
- **Outages that end.** In table 5, the service stays down. An outage that is over after some
  minutes may not lead to an ERROR.
- **Bad times that are no outage.** In made-up suites with long and strong bad stretches, the new rule
  often takes the bad stretch for an outage and ends in ERROR (table 2). Then you have a lower share
  of wrong verdicts, but also no answer.
- **Outages in suites where most cases fail.** In the suites of table 5, most cases always pass.
  This makes it easy to see that nothing works any more.
- **A service that only one version uses.** No table has this. If it goes down, all runs of one
  version fail, and no rule here can see that this is not the fault of the version.
- The tables do not prove the limit. The proof does, and [the
  contract](../../docs/STATISTICS_RANDOM_CASES.md) names its conditions. [The folder
  `lean`](lean/README.md) has a proof that a computer checks. A table can only find a big mistake.
- We do not know how strong good and bad moments are in practice.
- The recorded launches come from two projects. The comparisons of one project share versions and
  cases, so they are not separate tests.
- The noise under the tables comes only from the draws. If the models had answered once more, the
  numbers would move too.
