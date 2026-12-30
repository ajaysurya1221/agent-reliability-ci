# A simple known test next to the random-order rule

`python -m bench.random_order.known_test show` prints this page from the counts in
[results](results).

[The random-order rule](../../docs/STATISTICS_RANDOM_ORDER.md) says that each wrong verdict comes
with a chance of at most 2.5%. A much simpler test has the same limit and uses the same draw. It is
not new, and it needs one condition less: the cases of a round may influence each other. This page
shows how the two do on the same campaigns.

To play all campaigns again, which takes about three minutes on one core:

```bash
python -m bench.random_order.known_test play miro decafclaw made-up
python -m bench.random_order.known_test play miro-margin decafclaw-margin margin outages-margin
python -m bench.random_order.known_test show --write
```

**In short:**

- **If the margin is close to the loss, 40 rounds are not enough for the known test.** We played
  54,150 campaigns with recorded launches and a margin 2, 3 or 4 points away from the loss. The
  known test had the right verdict in none of them, with each of four ways to bet. The random-order
  rule had it in 73.1%, 96.6% and 99.8% on miro-mcp-server and in 62.0%, 89.7% and 97.6% in the
  study of decafclaw.
- **At 10 points it works, but it is slow.** With its largest bet, it had the right verdict in 53.3%
  of the campaigns on miro-mcp-server and in 96.2% in the study. That took 75.3 and 72.0 launches on
  average. The random-order rule had 100.0% in both, after 16.9 and 17.5 launches.
- **Close to the margin, no other test of this kind can do much better.** Take any test that keeps
  its limit however the cases of a round influence each other. At 4 points and with 40 rounds, it
  has the right verdict in at most 13.3% of the campaigns on average. There is [a short
  proof](#why-no-such-test-is-much-faster).
- **The random-order rule assumes more:** the cases must not influence each other. If they do, its
  limit can break. That of the known test still holds. In [an example](#cases-that-fail-together), a
  wrong PASS comes in at least 43.0% of the campaigns with the rule, and in 2.3% with the known
  test.

## The known test

Let `m` be the margin. Each round gives one number `x`: the share of cases that passed with the new
version minus the share that passed with the old one. There is one account for PASS and one for
BLOCK, and both start at 1. Before the draw of a round, each side chooses a bet. After the round,
its account is multiplied by a factor:

```text
PASS:    factor = 1 + bet (x + m)      with a bet from 0 to 1 / (1 - m)
BLOCK:   factor = 1 - bet (x + m)      with a bet from 0 to 1 / (1 + m)
```

A larger bet is not legal, because a factor could be negative then. The verdict comes when an
account has reached 40.

**Why its limit holds.** Say that PASS is wrong, so the loss is `m` or more. Because of the draw,
`x` is then `-m` or less on average in each round, whatever happened before. So the factor is 1 or
less on average. Such an account reaches 40 times its start with a chance of at most 1 in 40, or
2.5% (Ville's inequality). BLOCK is the same with the signs changed. The proof uses only the average
of `x`. So the cases of a round may influence each other in any way.

[Waudby-Smith and Ramdas](https://arxiv.org/abs/2010.09686) describe such bets on an average.
[Chettupalli and Dingari](https://arxiv.org/abs/2611.40028) use them with a margin and a random
order, to test whether a skill helps an agent. [Gao and others](https://arxiv.org/abs/2609.32248)
take a whole run as one number if its cases may influence each other. We do this with each round.

We play it in four ways:

- **Largest bet:** always the largest legal bet. If the new version fails all cases in a round in
  which the old one passes them all, the PASS account is empty for good.
- **Mixture:** the money is split into 24 equal parts, with bets of 1/24, 2/24 and so on up to the
  largest legal one. This is the careful way if you do not know what will come.
- **Best bet in hindsight:** for each setting, the one of these 24 bets with the most right
  verdicts. Nobody can know it before. On this page, no other one of them had more right verdicts
  than the largest bet.
- **With a forecast:** the largest bet again, but first it takes off what the order seems to do. Let
  `h` be half of the difference between the mean `x` of the two orders in the earlier rounds. It
  bets on `x - h` if the old version ran first, and on `x + h` if the new one did. The draw makes
  this fair. The largest legal bet is a little smaller then: `1/(1+|h|-m)` or `1/(1+|h|+m)`.

The conditions, next to those of the rule:

| | Known test | Random-order rule |
|---|---|---|
| A fair draw decides which version runs first | needed | needed |
| The loss is on the same side of the margin in every round | needed | needed |
| Good and bad moments may hit many cases at once | yes | yes |
| The cases of a round may influence each other | **yes** | **no** |

## Recorded launches

These are the campaigns of tables 1 and 2 on [the page of the rules](TABLES.md). First,
miro-mcp-server:

| The margin is | Random-order rule | Largest bet | Best bet in hindsight | Mixture | With a forecast | At most, any test | Rounds it needs |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 73.1% (62.9) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 5.7% | 185 |
| 3 points away from the loss | 96.6% (43.9) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 8.8% | 123 |
| 4 points away from the loss | 99.8% (32.9) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 13.3% | 93 |
| 10 points away from the loss | 100.0% (16.9) | 53.3% (75.3) | 53.3% (75.3) | 2.2% (81.0) | 52.9% (75.6) | 84.6% | 40 |

This is the share of the right verdict, and in brackets the launches on average. A campaign without
a verdict has 81 launches. Each setting was played 100 times, which makes 17,100 campaigns. The
noise (two standard errors) is at most 1.28 points and 0.5 launches. The known test gave no wrong
verdicts in them, whichever way it bet.

And the study of decafclaw:

| The margin is | Random-order rule | Largest bet | Best bet in hindsight | Mixture | With a forecast | At most, any test | Rounds it needs |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 62.0% (65.6) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 5.6% | 182 |
| 3 points away from the loss | 89.7% (48.9) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 8.5% | 121 |
| 4 points away from the loss | 97.6% (37.5) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 12.9% | 91 |
| 10 points away from the loss | 100.0% (17.5) | 96.2% (72.0) | 96.2% (72.0) | 0.5% (81.0) | 94.7% (72.6) | 100.0% | 35 |
| 5 points, nothing changed | 99.5% (28.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 0.0% (81.0) | 19.5% | 72 |

This is the share of the right verdict, and in brackets the launches on average. A campaign without
a verdict has 81 launches. Each setting was played 150 times, which makes 70,950 campaigns. The
noise (two standard errors) is at most 0.72 points and 0.2 launches. The known test gave no wrong
verdicts in them, whichever way it bet.

The last two columns are not played but calculated, [see below](#why-no-such-test-is-much-faster).
`At most, any test` is a limit for every test that keeps its 2.5% however the cases of a round
influence each other. `Rounds it needs` is about the known test with the largest bet.

## Made-up campaigns

These are the campaigns of table 3 there. The margins are 2 to 5 points, and the loss is zero or
about twice the margin.

| Good and bad moments | Random-order rule | Largest bet | Best bet in hindsight | Mixture | With a forecast |
|---|---:|---:|---:|---:|---:|
| nothing moves | 88.5% (46.3) | 0.1% (81.0) | 0.1% (81.0) | 0.0% (81.0) | 0.0% (81.0) |
| the second launch of each round is harder | 84.3% (49.7) | 0.1% (81.0) | 0.1% (81.0) | 0.0% (81.0) | 0.0% (81.0) |
| good and bad stretches that last | 79.3% (53.2) | 0.1% (81.0) | 0.1% (81.0) | 0.0% (81.0) | 0.1% (81.0) |
| a new moment for each launch | 61.7% (61.7) | 0.1% (81.0) | 0.1% (81.0) | 0.0% (81.0) | 0.1% (81.0) |

This is the share of the right verdict, and in brackets the launches on average. A campaign without
a verdict has 81 launches. Each setting was played 1,000 times, which makes 48,000 campaigns. The
noise (two standard errors) is at most 0.78 points and 0.3 launches. The known test gave no wrong
verdicts in them, whichever way it bet.

## The margin exactly at the loss

Now both verdicts are wrong, and the limit is 2.5% for each.

| Campaigns | Random-order rule | Largest bet | Worst bet in hindsight | Mixture | With a forecast |
|---|---:|---:|---:|---:|---:|
| recorded, miro-mcp-server | 0.46% / 0.53% | 0.00% / 0.00% | 0.00% / 0.00% | 0.00% / 0.00% | 0.00% / 0.00% |
| recorded, study of decafclaw | 0.31% / 0.29% | 0.00% / 0.00% | 0.00% / 0.00% | 0.00% / 0.00% | 0.00% / 0.00% |
| made-up, with and without good and bad moments | 1.00% / 0.99% | 0.01% / 0.00% | 0.01% / 0.00% | 0.00% / 0.00% | 0.01% / 0.00% |
| made-up, with outages now and then | 0.64% / 0.63% | 0.00% / 0.00% | 0.00% / 0.00% | 0.00% / 0.00% | 0.00% / 0.00% |

This is the share of wrong PASS / wrong BLOCK. The noise (two standard errors) is at most 0.17
points. In a single setting, the known test had one of the wrong verdicts in at most 0.13% of the
campaigns.

The known test keeps its limit here. But this says little, because it hardly ever gives any verdict
in these campaigns. The next example brings it close to its limit.

## Cases that fail together

There are 20 cases, and the margin is 10 points. Both versions pass all cases. But in each round,
with a chance of 10%, the new version fails all of them at once, for example because it does not
start. So its loss is 10 points. That is exactly the margin, and PASS is wrong. Here one thing
decides about all cases, and the random-order rule does not allow this.

| | PASS, if no round fails | Wrong PASS |
|---|---:|---:|
| Random-order rule | round 8 | at least 43.0% |
| Known test, largest bet | round 36 | 2.3% |

The shares are the chance that the first 8 or 36 rounds go well, `0.9^8` and `0.9^36`. After one bad
round, the account of the largest bet is empty. So if your cases can fail together like this, do not
use the random-order rule. The known test is not in ARCI. [The
contract](../../docs/STATISTICS_RANDOM_ORDER.md#another-rule-with-a-limit-for-bad-moments) names an
option that allows such cases, under other conditions.

## Why no such test is much faster

**If nothing differs, a margin below 8.8 points can never give PASS in 40 rounds with the known
test.** Say that `x` is 0 in every round. Then the factor of the PASS side is `1 + bet m`. With the
largest legal bet that is `1 + m/(1-m)`, which is `1/(1-m)`. So after `K` rounds the account is at
most `1/(1-m)^K`, whatever the bets were. It has to reach 40. So `m` has to be at least
`1 - 40^(-1/K)`, and for 40 rounds that is 8.81 points. The forecast is 0 here, so it changes
nothing. This is the same if a round has as many wins as losses.

With a margin of 10 points, the largest bet arrives in round 36: `1/0.9^35` is 39.95, and `1/0.9^36`
is 44.39.

**If the results vary, luck can help, but not often, and this is so for every test of this kind.**
Take any test that keeps the 2.5% however the cases influence each other. It may bet or not, and it
may look at every single result. Say that PASS is right, because the loss is below the margin by
`d`. Let `q` be the chance that the test says PASS in one of the first `K` rounds.

Now make the new version worse. In each round, with a chance of `p`, all cases pass with the old
version and fail with the new one, whichever runs first. Else the round stays as it was. Choose
`p = d / (1 - m + d)`. Then the loss is exactly the margin, because `(1-p) (m-d) + p` is `m`. So
PASS is wrong now, and it may come in at most 1 of 40 campaigns. But with the chance `(1-p)^K`, none
of the first `K` rounds is a bad one, and then the test sees the same as before. So `q (1-p)^K` is
at most 1/40. In other words, `q` is at most `g^K/40`, where `g` is `1/(1-p)`. For BLOCK it is the
same, but in a bad round all cases fail with the old version and pass with the new one. This gives:

```text
PASS:    g = 1 + d / (1 - m)
BLOCK:   g = 1 + d / (1 + m)
```

This is the column `At most, any test`. [The example above](#cases-that-fail-together) is made in
this way: nothing differs, so `d` is the margin, and `p` is 10%. With a margin of 3 points and 40
rounds, a version that does not differ gets PASS with a chance of at most 8.5%. A rule that does
better has to exclude such bad rounds, as the random-order rule does. It does not have to exclude
every influence. If you know small groups of cases, and only cases of the same group can influence
each other, a test may use this and do better. [Gao and others](https://arxiv.org/abs/2609.32248)
have a test with such groups.

For the known test, `g` is also the average factor of the largest bet, for the side that is right.
`Rounds it needs` is the first `K` with `g^K` of 40 or more. In this round the verdict comes with
the largest bet, if every round shows exactly the average. Both columns are means over the settings
of a line.

## What this page does not show

- **More than 40 rounds.** The random-order rule stops there. The known test could go on, and
  `Rounds it needs` says about how long.
- **Whether cases influence each other in real suites.** In the made-up campaigns they do not, once
  the moment of a launch is known. For the recorded launches we do not know it. The bets of the rule
  were tuned on made-up campaigns like these.
- **A verdict by lot.** The known test can come close to the column `At most, any test` if one more
  random draw at the end may give the verdict, with a chance of the account divided by 40. This
  keeps the 2.5%. In a run that is not in the repository, the largest bet then had the right verdict
  in 5.7%, 8.8%, 13.3% and 83.9% of the campaigns on miro-mcp-server, for 2, 3, 4 and 10 points. The
  draws of the order can also be this lot. A side then bets on which version will run first, and
  that is legal as long as its account cannot fall below 0. In another run that is not in the
  repository, a test with such bets had the right verdict in 8.3% and 74.7% of the campaigns on
  miro-mcp-server, for 4 and 10 points. In the study it had it in 8.5% and 96.9%. We count neither
  of the two, because much of such a verdict is luck that has nothing to do with the two versions.
