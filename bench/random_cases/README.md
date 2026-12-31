# Replays of the rule that draws single cases

`arci check-change --rule random-cases` is an opt-in rule, also called Random Case Draw. It does not
run the whole list of cases in every round. It draws one case at random and runs it once with the
old and once with the new version. This is a **pair**. A **case** is one task of the list. After
each pair, the rule stops with PASS, BLOCK or ERROR, or it goes on. ERROR means here that a service
is probably down. [Its contract](../../docs/STATISTICS_RANDOM_CASES.md) says what it promises, and
why.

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
<!-- numbers from results/ end -->

## What it does not show

- **It is no live test.** No number here comes from a campaign that was really run with this rule
  and with fresh answers of a model.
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
  contract](../../docs/STATISTICS_RANDOM_CASES.md) names its conditions. A table can only find a big
  mistake.
- We do not know how strong good and bad moments are in practice.
- The recorded launches come from two projects. The comparisons of one project share versions and
  cases, so they are not separate tests.
- The noise under the tables comes only from the draws. If the models had answered once more, the
  numbers would move too.
