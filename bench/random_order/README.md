# Replays of the random-order rule

`arci check-change --rule random-order` is an opt-in rule. In each round, a random draw decides which
version runs first, and the rule uses this draw. So its limit of 2.5% for each wrong verdict can also
hold when one launch of a round had better or worse conditions than the other. For that, the real loss
has to stay on the same side of the margin in good and in bad conditions, and the tasks must not
influence each other. [Its contract](../../docs/STATISTICS_RANDOM_ORDER.md) says this exactly, and how
the rule decides. A **case** in this folder is one task of a suite. This folder plays the three rules of
ARCI on the same campaigns. It uses the same modules as ARCI itself, and it needs no network and no key.

```bash
python -m bench.random_order.replay show
```

This prints [all tables](TABLES.md) in a second, from the counts in [results](results). To play all
campaigns again, start the parts of each table and then join them:

```bash
for table in miro miro-margin decafclaw decafclaw-margin made-up margin outages outages-margin; do
  for part in 1 2 3; do
    python -m bench.random_order.replay play $table --part $part/3 --out runs/random_order &
  done
  wait
done
python -m bench.random_order.replay join runs/random_order
python -m bench.random_order.replay show --write
```

All parts together need about three hours on one core. They can also run one after the other or on
different machines, and each one says how long it took. `--runs` sets the number of campaigns for each
setting. The draws depend only on the names of the settings. So everybody gets the same counts, with any
number of parts.

## What it does

A campaign has up to 40 rounds, and each round has one launch of the old and one of the new version. We
always know the real loss. So we can set the margin above it (PASS is right), below it (BLOCK is right)
or exactly at it (both are wrong).

- **Recorded launches of miro-mcp-server** (table 1). These are the campaigns of [the older
  page](../case_history/miro/TABLES.md) that draw whole rounds. Each recorded round keeps the order in
  which its two launches really ran. In this record, each version of a pair ran first in 20 of the 40
  rounds, so a drawn round is like a fair coin.
- **Recorded launches of the study of decafclaw** (table 2). These are the campaigns of tables 1 and 2
  of [the older page](../case_history/TABLES.md). There, each launch is drawn on its own. So the order
  has nothing to tell, and a coin gives it.
- **Made-up campaigns** (tables 3 and 4). Some cases can go either way, and good or bad moments make
  them easier or harder together. Either nothing moves, or the second launch of each round is harder, or
  good and bad stretches last for about 10 launches, or each launch has a new moment. The moments never
  look at which version runs.
- **Outages** (table 5). For some rounds in a row, all right answers or most of them turn into fails with
  both versions. In one line, that happens to only one launch of each round.

The six made-up suites and the mild moments were in the question for which the rule was made, and its
bets were tuned with such campaigns. So its numbers in table 3 may look too good. The recorded launches
were not in that question. After a review, one bet was changed, for campaigns in which only 1 to 7 cases
vary. Its share of three eighths was chosen on made-up campaigns with other seeds. [The
contract](../../docs/STATISTICS_RANDOM_ORDER.md#what-a-lost-pair-can-cost) says why.

For the two older rules, the columns of tables 1 and 2 are the same numbers as on the older pages.

[Another page](KNOWN_TEST.md) plays a simple known test on the same campaigns. It uses the same draw, and
its limit also holds if the cases influence each other. But with a margin close to the loss, 40 rounds
are not enough for it.

## What it shows

These are means over the settings of a line. [The tables](TABLES.md) have the numbers of campaigns, the
noise and many more lines.

<!-- numbers from results/ begin -->

| Campaigns | What is counted | Standard | Case history | Random order |
|---|---|---:|---:|---:|
| miro-mcp-server, margin 2 points away | right verdict | 36.4% | 85.3% | 73.1% |
| miro-mcp-server, margin 3 points away | right verdict | 75.4% | 98.9% | 96.6% |
| miro-mcp-server, margin 10 points away | launches on average | 5.2 | 13.1 | 16.9 |
| miro-mcp-server, margin at the loss | wrong PASS / wrong BLOCK | 0.29% / 0.58% | 1.34% / 1.41% | 0.46% / 0.53% |
| decafclaw, margin 2 points away | right verdict | 47.2% | 74.1% | 62.0% |
| decafclaw, margin 3 points away | right verdict | 81.7% | 94.5% | 89.7% |
| decafclaw, margin 10 points away | launches on average | 8.3 | 13.6 | 17.5 |
| decafclaw, margin at the loss | wrong PASS / wrong BLOCK | 0.38% / 0.40% | 0.86% / 1.16% | 0.31% / 0.29% |
| made-up, nothing moves | right verdict | 82.8% | 90.2% | 88.5% |
| made-up, the second launch of each round is harder | right verdict | 82.9% | 71.1% | 84.3% |
| made-up, good and bad stretches that last | right verdict | 80.9% | 82.2% | 79.3% |
| made-up, a new moment for each launch | right verdict | 80.9% | 55.0% | 61.7% |
| made-up, margin at the loss, nothing moves | wrong PASS / wrong BLOCK | 0.81% / 0.82% | 1.14% / 1.21% | 0.67% / 0.71% |
| made-up, margin at the loss, the second launch of each round is harder (strong) | wrong PASS / wrong BLOCK | 34.42% / 36.15% | 2.99% / 2.84% | 1.03% / 0.89% |
| made-up, margin at the loss, good and bad stretches that last (strong) | wrong PASS / wrong BLOCK | 17.41% / 18.72% | 2.62% / 2.49% | 0.87% / 0.83% |
| made-up, margin at the loss, a new moment for each launch (strong) | wrong PASS / wrong BLOCK | 38.48% / 40.34% | 1.33% / 1.37% | 1.49% / 1.66% |
| made-up, a real loss, 5 rounds in a row, both launches fail | wrong PASS | 3.7% | 0.1% | 0.0% |
| made-up, a real loss, 10 rounds in a row, both launches fail | wrong PASS | 9.7% | 8.4% | 3.4% |
| made-up, a real loss, 20 rounds in a row, both launches fail | wrong PASS | 34.3% | 55.5% | 24.9% |
| made-up, margin at the mean loss, outages now and then | wrong PASS / wrong BLOCK | 1.88% / 1.24% | 2.24% / 1.82% | 0.64% / 0.63% |

<!-- numbers from results/ end -->

- **On the recorded launches, it is weaker than the case-history rule.** If the loss is close to the
  margin, it gives the right verdict less often than the case-history rule, and more often than the
  standard rule. In clear cases it is the slowest of the three.
- **With good and bad moments it depends on their kind.** If the second launch of each round is harder,
  or if each launch has a new moment, it gives the right verdict more often than the case-history rule.
  If good and bad stretches last, it does so less often.
- **It stays below its limit in all lines with the margin at the loss,** and also in each single setting
  of [the tables](TABLES.md). The case-history rule goes over the limit in some settings with moments, and
  the standard rule goes far over it. A rule that gives
  verdicts too easily also has more right ones. So the many right verdicts of the standard rule with such
  moments are no advantage.
- **The longer an outage of both versions lasts, the more often a real loss gets a PASS.** That is so
  with all three rules.

## What it does not show

- **An outage that hits both versions hides a real loss.** Nothing in these three rules can see it. A
  round in which all cases fail with both versions looks like a round without a loss. The limit of 2.5%
  holds only if the loss is on the same side of the margin in every round, and here it is not. So [let
  your tests report an outage as an error](../../docs/recipes/verdict.md#if-the-judge-can-break) and
  not as a fail.
- **An outage of only one launch can lead to a wrong PASS too, and table 5 does not show it.** Such a round
  shows half of the real loss, on average over both orders. In table 5 the loss is twice the margin, so
  half of it is still at the margin, and the limit holds. With a loss between one and two margins it does
  not. [The contract](../../docs/STATISTICS_RANDOM_ORDER.md#what-is-not-covered) has numbers for this.
- **No table has a service that only one version uses.** If such a service is down, the same version fails
  in both orders, and the draw does not help. The contract has numbers for this too.
- The tables do not prove the limit. The proof does, and [the
  contract](../../docs/STATISTICS_RANDOM_ORDER.md) names its conditions. [The folder
  `lean`](lean/README.md) has a proof that a computer checks. A table can only find a big mistake.
- In all made-up campaigns, the cases of a launch are independent once its moment is known. If the
  result of one case changes the result of another one, the limit has no proof.
- We do not know how strong good and bad moments are in practice. In the recorded launches of
  miro-mcp-server we could hardly see any.
- The recorded launches come from two projects. The pairs of one project share versions and cases, so
  they are not separate tests.
- No table here has a suite with only a handful of cases. [The
  contract](../../docs/STATISTICS_RANDOM_ORDER.md#what-the-evidence-allows) has one: with 5 cases, this
  rule finds a real loss less often than the case-history rule.
- No table here comes from campaigns that were really run with this rule. [One live test](live/README.md)
  had such campaigns, with fresh answers of one model on one project. It met all pass marks that we had
  fixed before, but the right verdict came less often than forecast.
- The noise under the tables comes only from the draws. If the models had answered once more, the
  numbers would move too.
