# The random-order rule next to the other two

`python -m bench.random_order.replay show` prints this page from the counts in [results](results).

- **The rules:** the standard rule, the case-history rule and the random-order rule of
  `arci check-change`, each with at most 40 rounds. All three see the same launches. So a difference
  between two of them is less noisy than each number.
- **Launches:** one to find the cases, and two for each round.
- **The order:** in each round a fair coin decides which version runs first. Only the random-order
  rule looks at it.

## Table 1: recorded launches of miro-mcp-server

Eight versions with 106 cases, and 40 recorded rounds. [Their plan](../case_history/miro/PLAN.md)
says how they were recorded. A campaign draws 40 of these rounds, and the same round can come again.
Both launches of a round stay together, and so does the order in which they really ran. The
campaigns are those of [the older page](../case_history/miro/TABLES.md), drawn as rounds. The
numbers are averaged over the settings of a pair of versions and then over the pairs.

| The margin is | Pairs | Standard | Case history | Random order |
|---|---:|---:|---:|---:|
| 2 points away from the loss | 23 | 36.4% (65.8) | 85.3% (55.7) | 73.1% (62.9) |
| 2 points above it, so PASS is right | 22 | 27.5% (68.9) | 86.5% (55.0) | 74.2% (62.2) |
| 2 points below it, so BLOCK is right | 17 | 40.1% (64.7) | 81.4% (57.8) | 67.1% (66.6) |
| 3 points away from the loss | 23 | 75.4% (42.5) | 98.9% (37.1) | 96.6% (43.9) |
| 3 points above it, so PASS is right | 22 | 61.8% (48.4) | 98.9% (36.6) | 96.0% (43.6) |
| 3 points below it, so BLOCK is right | 17 | 85.1% (39.8) | 98.5% (39.1) | 96.2% (47.0) |
| 4 points away from the loss | 23 | 93.4% (24.9) | 100.0% (25.6) | 99.8% (32.9) |
| 4 points above it, so PASS is right | 21 | 85.8% (30.2) | 100.0% (25.6) | 99.5% (33.3) |
| 4 points below it, so BLOCK is right | 17 | 99.7% (21.6) | 99.9% (26.9) | 100.0% (34.1) |
| 10 points away from the loss | 27 | 100.0% (5.2) | 100.0% (13.1) | 100.0% (16.9) |
| 10 points above it, so PASS is right | 16 | 100.0% (5.0) | 100.0% (13.1) | 100.0% (17.1) |
| 10 points below it, so BLOCK is right | 16 | 100.0% (5.5) | 100.0% (13.1) | 100.0% (17.1) |

This is the share of the right verdict, and in brackets the launches on average. Each setting was
played 100 times, which makes 17,100 campaigns. The noise (two standard errors) is at most 2.26
points and 1.1 launches.

| Rule | Pairs | Wrong PASS | Highest | Pairs over 2.5% | Wrong BLOCK | Highest | Pairs over 2.5% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard | 19 | 0.29% | 1.2% | 0 | 0.58% | 2.8% | 1 |
| Case history | 19 | 1.34% | 2.2% | 0 | 1.41% | 2.5% | 0 |
| Random order | 19 | 0.46% | 1.5% | 0 | 0.53% | 1.2% | 0 |

Now the margin is exactly the loss, so both verdicts are wrong. The limit is 2.5% for each. Each
setting was played 400 times, which makes 7,600 campaigns. The noise (two standard errors) is at
most 0.27 points for a mean, and about 1.6 points for a single setting near 2.5%. The highest one is
picked because it is the highest, so it looks a little too high.

## Table 2: recorded launches of the study of decafclaw

The samples of [the study of 21 changes](../decafclaw_history/README.md): 51 comparisons in both
directions, with 30 launches of each version. Each launch is drawn on its own, and a coin gives the
order. The campaigns are those of tables 1 and 2 of [the older page](../case_history/TABLES.md). The
case-history rule was tuned with these answers, so its numbers may look too good here.

| The margin is | Settings | Standard | Case history | Random order |
|---|---:|---:|---:|---:|
| 2 points away from the loss | 86 | 47.2% (62.5) | 74.1% (56.6) | 62.0% (65.6) |
| 2 points above it, so PASS is right | 68 | 53.2% (59.5) | 76.1% (55.2) | 65.8% (64.0) |
| 2 points below it, so BLOCK is right | 18 | 24.7% (73.7) | 66.5% (61.7) | 47.4% (71.9) |
| 3 points away from the loss | 92 | 81.7% (43.7) | 94.5% (39.2) | 89.7% (48.9) |
| 3 points above it, so PASS is right | 77 | 83.6% (41.3) | 94.7% (38.3) | 90.4% (47.5) |
| 3 points below it, so BLOCK is right | 15 | 72.0% (56.0) | 93.7% (43.5) | 85.9% (56.4) |
| 4 points away from the loss | 97 | 95.9% (29.8) | 99.4% (28.4) | 97.6% (37.5) |
| 4 points above it, so PASS is right | 84 | 95.9% (28.3) | 99.4% (27.6) | 97.6% (36.4) |
| 4 points below it, so BLOCK is right | 13 | 95.6% (39.3) | 99.3% (33.3) | 97.7% (44.7) |
| 10 points away from the loss | 96 | 100.0% (8.3) | 100.0% (13.6) | 100.0% (17.5) |
| 10 points above it, so PASS is right | 95 | 100.0% (8.3) | 100.0% (13.6) | 100.0% (17.5) |
| 10 points below it, so BLOCK is right | 1 | 100.0% (10.8) | 100.0% (14.7) | 100.0% (23.3) |
| 5 points, nothing changed, so PASS is right | 102 | 99.8% (17.3) | 99.9% (21.7) | 99.5% (28.0) |

This is the share of the right verdict, and in brackets the launches on average. Each setting was
played 150 times, which makes 70,950 campaigns. The noise (two standard errors) is at most 1.73
points and 0.8 launches.

| Rule | Settings | Wrong PASS | Highest | Settings over 2.5% | Wrong BLOCK | Highest | Settings over 2.5% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard | 34 | 0.38% | 4.9% | 2 | 0.40% | 3.6% | 1 |
| Case history | 34 | 0.86% | 1.9% | 0 | 1.16% | 2.9% | 3 |
| Random order | 34 | 0.31% | 0.9% | 0 | 0.29% | 0.9% | 0 |

Now the margin is exactly the loss, so both verdicts are wrong. The limit is 2.5% for each. Each
setting was played 750 times, which makes 25,500 campaigns. The noise (two standard errors) is at
most 0.13 points for a mean, and about 1.1 points for a single setting near 2.5%. The highest one is
picked because it is the highest, so it looks a little too high.

## Table 3: made-up campaigns with a known loss

An open case can go either way. All others always give the same result:

| Suite | Cases | Open cases | Chance of an open case | Margin |
|---|---:|---:|---:|---:|
| A | 48 | 20 | 0.70 | 5.0 points |
| B | 106 | 36 | 0.03 to 0.97 | 3.0 points |
| C | 100 | 14 | 0.80 | 3.0 points |
| D | 106 | 30 | 0.50 | 2.0 points |
| E | 12 | 4 | 0.50 | 5.0 points |
| F | 48 | 20 | 0.70 | 4.2 points |

For each suite, PASS is right if nothing changed. BLOCK is right if the new version loses twice the
margin. Good and bad moments make the open cases of a launch easier or harder together, by 0.6 in
log odds. For a case with a chance of 70%, that is 56% or 81%. Such a moment does not depend on the
version. With `nothing moves`, there are none. With `good and bad stretches that last`, the next
launch has the same kind of moment with a chance of 90%. With `a new moment for each launch`, a coin
decides.

| Good and bad moments | Settings | Standard | Case history | Random order |
|---|---:|---:|---:|---:|
| nothing moves | 12 | 82.8% / 0.0% (18.2) | 90.2% / 0.0% (20.5) | 88.5% / 0.0% (22.6) |
| the second launch of each round is harder | 12 | 82.9% / 0.4% (16.9) | 71.1% / 0.0% (25.3) | 84.3% / 0.0% (24.3) |
| good and bad stretches that last | 12 | 80.9% / 0.2% (18.2) | 82.2% / 0.0% (24.0) | 79.3% / 0.0% (26.1) |
| a new moment for each launch | 12 | 80.9% / 1.6% (16.4) | 55.0% / 0.0% (29.4) | 61.7% / 0.0% (30.4) |

This is the share of the right verdict / of the wrong one, and in brackets the rounds on average. A
campaign without a verdict counts 40. Each setting was played 1,000 times, which makes 48,000
campaigns. The noise (two standard errors) is at most 0.78 points for the right verdict, 0.23 for
the wrong one and 0.22 rounds. A rule that gives verdicts too easily also has more right ones. So
this table does not count without the next one.

Each setting on its own:

| Good and bad moments | Suite | Right verdict | Standard | Case history | Random order |
|---|---|---|---:|---:|---:|
| nothing moves | A | PASS | 98.3% / 0.0% (13.2) | 99.5% / 0.0% (16.3) | 98.6% / 0.0% (19.1) |
| nothing moves | A | BLOCK | 99.0% / 0.0% (13.1) | 99.6% / 0.0% (16.5) | 98.8% / 0.0% (19.2) |
| nothing moves | B | PASS | 99.0% / 0.0% (11.6) | 99.7% / 0.0% (16.8) | 99.4% / 0.0% (17.5) |
| nothing moves | B | BLOCK | 99.7% / 0.0% (11.5) | 99.8% / 0.0% (16.6) | 99.8% / 0.0% (17.6) |
| nothing moves | C | PASS | 100.0% / 0.0% (5.6) | 100.0% / 0.0% (8.7) | 100.0% / 0.0% (11.5) |
| nothing moves | C | BLOCK | 100.0% / 0.0% (9.5) | 100.0% / 0.0% (9.4) | 100.0% / 0.0% (11.7) |
| nothing moves | D | PASS | 54.8% / 0.0% (27.8) | 83.8% / 0.0% (28.4) | 79.1% / 0.0% (30.2) |
| nothing moves | D | BLOCK | 56.0% / 0.1% (27.3) | 83.9% / 0.0% (28.1) | 80.1% / 0.0% (30.0) |
| nothing moves | E | PASS | 49.4% / 0.0% (31.4) | 61.7% / 0.0% (32.2) | 60.0% / 0.0% (33.8) |
| nothing moves | E | BLOCK | 52.8% / 0.0% (31.1) | 61.2% / 0.0% (31.3) | 56.9% / 0.0% (33.8) |
| nothing moves | F | PASS | 90.5% / 0.0% (18.5) | 96.2% / 0.0% (21.3) | 94.1% / 0.0% (23.9) |
| nothing moves | F | BLOCK | 93.7% / 0.0% (17.9) | 96.9% / 0.0% (20.4) | 94.6% / 0.0% (23.6) |
| the second launch of each round is harder | A | PASS | 93.9% / 0.0% (14.2) | 80.0% / 0.0% (24.7) | 96.7% / 0.0% (22.4) |
| the second launch of each round is harder | A | BLOCK | 98.9% / 0.1% (10.4) | 93.2% / 0.0% (19.3) | 99.3% / 0.0% (18.6) |
| the second launch of each round is harder | B | PASS | 96.3% / 0.3% (11.6) | 83.9% / 0.0% (23.7) | 98.1% / 0.0% (19.8) |
| the second launch of each round is harder | B | BLOCK | 97.1% / 0.2% (11.6) | 82.2% / 0.0% (24.0) | 98.5% / 0.0% (20.3) |
| the second launch of each round is harder | C | PASS | 100.0% / 0.0% (6.7) | 100.0% / 0.0% (11.6) | 100.0% / 0.0% (13.2) |
| the second launch of each round is harder | C | BLOCK | 100.0% / 0.0% (10.8) | 100.0% / 0.0% (12.0) | 100.0% / 0.0% (13.4) |
| the second launch of each round is harder | D | PASS | 68.8% / 1.7% (20.7) | 34.9% / 0.0% (34.1) | 74.1% / 0.0% (31.6) |
| the second launch of each round is harder | D | BLOCK | 63.6% / 1.9% (21.7) | 29.2% / 0.0% (34.9) | 65.1% / 0.0% (32.8) |
| the second launch of each round is harder | E | PASS | 49.6% / 0.1% (31.0) | 57.0% / 0.0% (32.8) | 52.0% / 0.0% (34.6) |
| the second launch of each round is harder | E | BLOCK | 48.9% / 0.0% (31.7) | 52.4% / 0.0% (32.5) | 45.8% / 0.0% (34.9) |
| the second launch of each round is harder | F | PASS | 84.1% / 0.2% (18.4) | 60.8% / 0.0% (29.3) | 86.1% / 0.0% (27.4) |
| the second launch of each round is harder | F | BLOCK | 94.1% / 0.2% (14.3) | 79.5% / 0.0% (24.6) | 95.6% / 0.0% (23.2) |
| good and bad stretches that last | A | PASS | 97.6% / 0.1% (12.8) | 98.0% / 0.0% (20.7) | 95.1% / 0.0% (22.8) |
| good and bad stretches that last | A | BLOCK | 94.4% / 0.1% (14.6) | 91.5% / 0.0% (22.4) | 88.9% / 0.0% (25.3) |
| good and bad stretches that last | B | PASS | 97.9% / 0.0% (11.8) | 96.9% / 0.0% (21.3) | 97.3% / 0.0% (22.0) |
| good and bad stretches that last | B | BLOCK | 97.0% / 0.4% (12.4) | 94.2% / 0.0% (22.4) | 95.0% / 0.0% (22.9) |
| good and bad stretches that last | C | PASS | 100.0% / 0.0% (5.8) | 100.0% / 0.0% (10.5) | 99.9% / 0.0% (12.4) |
| good and bad stretches that last | C | BLOCK | 99.9% / 0.0% (9.5) | 100.0% / 0.0% (10.8) | 99.8% / 0.0% (12.7) |
| good and bad stretches that last | D | PASS | 63.4% / 0.9% (24.1) | 64.7% / 0.0% (31.5) | 61.9% / 0.0% (33.8) |
| good and bad stretches that last | D | BLOCK | 51.8% / 0.7% (26.8) | 53.1% / 0.0% (33.1) | 47.6% / 0.0% (35.6) |
| good and bad stretches that last | E | PASS | 52.4% / 0.0% (30.4) | 64.5% / 0.0% (31.4) | 58.1% / 0.0% (33.8) |
| good and bad stretches that last | E | BLOCK | 40.4% / 0.0% (33.1) | 51.1% / 0.0% (33.1) | 44.4% / 0.0% (35.6) |
| good and bad stretches that last | F | PASS | 90.5% / 0.0% (17.2) | 89.5% / 0.0% (24.7) | 85.7% / 0.0% (27.4) |
| good and bad stretches that last | F | BLOCK | 85.7% / 0.1% (19.7) | 82.6% / 0.0% (26.3) | 77.8% / 0.0% (29.1) |
| a new moment for each launch | A | PASS | 94.3% / 0.4% (12.6) | 64.4% / 0.0% (29.6) | 74.4% / 0.0% (30.0) |
| a new moment for each launch | A | BLOCK | 90.7% / 0.6% (14.1) | 59.1% / 0.0% (30.0) | 69.0% / 0.0% (30.4) |
| a new moment for each launch | B | PASS | 94.1% / 1.1% (10.8) | 61.4% / 0.0% (30.3) | 73.9% / 0.0% (30.6) |
| a new moment for each launch | B | BLOCK | 92.7% / 1.8% (12.2) | 53.0% / 0.0% (31.5) | 68.8% / 0.0% (31.6) |
| a new moment for each launch | C | PASS | 100.0% / 0.0% (5.8) | 100.0% / 0.0% (12.2) | 100.0% / 0.0% (14.4) |
| a new moment for each launch | C | BLOCK | 99.9% / 0.0% (9.7) | 100.0% / 0.0% (12.3) | 99.8% / 0.0% (14.6) |
| a new moment for each launch | D | PASS | 68.8% / 6.1% (16.8) | 19.5% / 0.1% (37.0) | 30.7% / 0.0% (37.2) |
| a new moment for each launch | D | BLOCK | 63.5% / 7.2% (19.0) | 13.1% / 0.1% (38.2) | 21.3% / 0.0% (38.3) |
| a new moment for each launch | E | PASS | 53.0% / 0.0% (30.0) | 53.8% / 0.0% (32.6) | 48.8% / 0.0% (34.4) |
| a new moment for each launch | E | BLOCK | 45.1% / 0.0% (32.0) | 47.8% / 0.0% (33.3) | 40.1% / 0.0% (35.8) |
| a new moment for each launch | F | PASS | 86.0% / 0.8% (16.2) | 48.3% / 0.0% (32.3) | 61.1% / 0.0% (32.8) |
| a new moment for each launch | F | BLOCK | 82.2% / 1.2% (17.8) | 39.6% / 0.0% (33.4) | 52.7% / 0.0% (34.2) |

Here the noise is at most 3.16 points for the right verdict, 1.63 for the wrong one and 1.00 rounds.

## Table 4: made-up campaigns with the margin exactly at the loss

The same suites, but now both verdicts are wrong. A few cases have the whole loss, and no moment
moves them. The open cases are equal with both versions. So the loss is the margin in every round. A
mild moment is again 0.6 in log odds. A strong one is 2.0, and then a case with a chance of 70% has
24% or 95%.

| Good and bad moments | Strength | Settings | Standard | Case history | Random order |
|---|---|---:|---:|---:|---:|
| nothing moves |  | 6 | 0.81% / 0.82% | 1.14% / 1.21% | 0.67% / 0.71% |
| the second launch of each round is harder | mild | 6 | 4.36% / 4.92% | 2.23% / 2.04% | 0.91% / 0.83% |
| good and bad stretches that last | mild | 6 | 1.82% / 2.38% | 1.83% / 2.03% | 0.73% / 0.77% |
| a new moment for each launch | mild | 6 | 8.96% / 10.23% | 1.72% / 1.88% | 1.27% / 1.23% |
| the second launch of each round is harder | strong | 6 | 34.42% / 36.15% | 2.99% / 2.84% | 1.03% / 0.89% |
| good and bad stretches that last | strong | 6 | 17.41% / 18.72% | 2.62% / 2.49% | 0.87% / 0.83% |
| a new moment for each launch | strong | 6 | 38.48% / 40.34% | 1.33% / 1.37% | 1.49% / 1.66% |

This is the share of wrong PASS / wrong BLOCK. The limit is 2.5% for each. Each setting was played
3,000 times, which makes 126,000 campaigns. The noise (two standard errors) is at most 0.70 points
for the standard rule, 0.25 points for the case-history rule and 0.19 points for the random-order
rule.

Each setting on its own:

| Good and bad moments | Strength | Suite | Standard | Case history | Random order |
|---|---|---|---:|---:|---:|
| nothing moves |  | A | 0.73% / 0.70% | 1.20% / 1.23% | 0.50% / 0.93% |
| nothing moves |  | B | 0.50% / 1.10% | 1.13% / 1.37% | 0.60% / 0.90% |
| nothing moves |  | C | 0.83% / 0.60% | 1.33% / 1.10% | 0.63% / 0.43% |
| nothing moves |  | D | 0.83% / 0.67% | 1.10% / 0.73% | 0.57% / 0.43% |
| nothing moves |  | E | 0.93% / 0.97% | 1.03% / 1.50% | 1.00% / 0.93% |
| nothing moves |  | F | 1.00% / 0.87% | 1.07% / 1.33% | 0.70% / 0.60% |
| the second launch of each round is harder | mild | A | 4.17% / 5.03% | 2.80% / 2.47% | 0.77% / 0.57% |
| the second launch of each round is harder | mild | B | 6.10% / 7.10% | 2.27% / 1.83% | 1.27% / 0.87% |
| the second launch of each round is harder | mild | C | 1.93% / 2.33% | 2.30% / 2.17% | 0.77% / 0.83% |
| the second launch of each round is harder | mild | D | 7.97% / 8.57% | 1.93% / 1.67% | 0.63% / 1.03% |
| the second launch of each round is harder | mild | E | 1.33% / 1.47% | 1.77% / 1.87% | 1.33% / 0.97% |
| the second launch of each round is harder | mild | F | 4.67% / 5.03% | 2.33% / 2.23% | 0.70% / 0.70% |
| good and bad stretches that last | mild | A | 1.67% / 2.07% | 2.00% / 2.00% | 0.67% / 0.73% |
| good and bad stretches that last | mild | B | 2.63% / 3.60% | 2.33% / 2.47% | 0.90% / 1.00% |
| good and bad stretches that last | mild | C | 0.63% / 0.80% | 1.47% / 1.67% | 0.60% / 0.60% |
| good and bad stretches that last | mild | D | 3.43% / 4.43% | 2.10% / 2.50% | 0.97% / 0.83% |
| good and bad stretches that last | mild | E | 0.70% / 1.17% | 1.07% / 1.53% | 0.60% / 0.93% |
| good and bad stretches that last | mild | F | 1.83% / 2.23% | 2.03% / 2.00% | 0.67% / 0.53% |
| a new moment for each launch | mild | A | 8.67% / 9.87% | 1.73% / 1.80% | 1.10% / 1.00% |
| a new moment for each launch | mild | B | 13.33% / 15.83% | 1.30% / 0.97% | 1.63% / 1.27% |
| a new moment for each launch | mild | C | 2.63% / 3.43% | 2.47% / 2.50% | 1.00% / 1.17% |
| a new moment for each launch | mild | D | 18.10% / 19.67% | 1.13% / 1.50% | 1.23% / 1.63% |
| a new moment for each launch | mild | E | 2.27% / 2.37% | 2.00% / 2.60% | 1.47% / 1.17% |
| a new moment for each launch | mild | F | 8.73% / 10.20% | 1.67% / 1.90% | 1.20% / 1.17% |
| the second launch of each round is harder | strong | A | 41.33% / 43.03% | 3.37% / 2.80% | 1.20% / 0.70% |
| the second launch of each round is harder | strong | B | 42.93% / 45.37% | 3.30% / 2.67% | 0.73% / 0.80% |
| the second launch of each round is harder | strong | C | 27.50% / 32.47% | 3.30% / 3.23% | 1.13% / 0.80% |
| the second launch of each round is harder | strong | D | 45.43% / 47.00% | 2.80% / 2.93% | 0.63% / 0.90% |
| the second launch of each round is harder | strong | E | 5.17% / 5.90% | 1.90% / 2.03% | 1.63% / 1.37% |
| the second launch of each round is harder | strong | F | 44.13% / 43.13% | 3.27% / 3.37% | 0.87% / 0.77% |
| good and bad stretches that last | strong | A | 18.80% / 22.27% | 2.83% / 2.50% | 0.87% / 0.83% |
| good and bad stretches that last | strong | B | 24.73% / 25.57% | 1.03% / 1.00% | 0.90% / 0.87% |
| good and bad stretches that last | strong | C | 6.80% / 7.37% | 4.03% / 3.27% | 0.87% / 0.63% |
| good and bad stretches that last | strong | D | 31.30% / 31.93% | 1.33% / 1.40% | 0.63% / 0.97% |
| good and bad stretches that last | strong | E | 2.37% / 2.67% | 3.67% / 3.93% | 1.00% / 0.93% |
| good and bad stretches that last | strong | F | 20.43% / 22.53% | 2.80% / 2.87% | 0.93% / 0.73% |
| a new moment for each launch | strong | A | 45.57% / 48.23% | 1.43% / 1.57% | 1.50% / 1.60% |
| a new moment for each launch | strong | B | 49.87% / 48.53% | 1.03% / 1.13% | 1.50% / 1.50% |
| a new moment for each launch | strong | C | 29.83% / 35.13% | 1.47% / 1.50% | 1.47% / 1.70% |
| a new moment for each launch | strong | D | 49.33% / 49.93% | 1.30% / 1.30% | 1.57% / 1.77% |
| a new moment for each launch | strong | E | 10.77% / 11.47% | 1.43% / 1.73% | 1.40% / 1.57% |
| a new moment for each launch | strong | F | 45.53% / 48.73% | 1.30% / 1.00% | 1.53% / 1.83% |

Here the noise is at most 1.83 points for the standard rule, 0.72 points for the case-history rule
and 0.49 points for the random-order rule. It is larger where a verdict comes more often. Near 2.5%
it is about 0.6 points, so a setting can be a little over the limit by chance.

The highest of these numbers, and how many are over 2.5%:

| Rule | Highest | Over 2.5% | Of |
|---|---:|---:|---:|
| Standard | 49.93% | 57 | 84 |
| Case history | 4.03% | 19 | 84 |
| Random order | 1.83% | 0 | 84 |

## Table 5: an outage hides a real loss

The new version loses twice the margin, so BLOCK is right. But for some rounds in a row, right
answers turn into fails. The outage begins in a random round. If both launches of a round fail
completely, this round shows no loss at all. So the limit of 2.5% does not cover this, whichever of
the three rules is used. If only one launch fails completely, the round shows half of the loss, on
average over both orders. Here this half is exactly the margin, so the random-order rule keeps its
limit with such an outage too. With a loss between one and two margins it does not.

| What happens | Verdict | Standard | Case history | Random order |
|---|---|---:|---:|---:|
| no outage | PASS, wrong | 0.0% | 0.0% | 0.0% |
| no outage | BLOCK, right | 83.2% | 90.4% | 88.3% |
| no outage | none | 16.7% | 9.6% | 11.7% |
| 5 rounds in a row, both launches fail | PASS, wrong | 3.7% | 0.1% | 0.0% |
| 5 rounds in a row, both launches fail | BLOCK, right | 70.8% | 81.2% | 69.1% |
| 5 rounds in a row, both launches fail | none | 25.5% | 18.7% | 30.9% |
| 10 rounds in a row, both launches fail | PASS, wrong | 9.7% | 8.4% | 3.4% |
| 10 rounds in a row, both launches fail | BLOCK, right | 53.6% | 55.4% | 38.5% |
| 10 rounds in a row, both launches fail | none | 36.6% | 36.1% | 58.1% |
| 20 rounds in a row, both launches fail | PASS, wrong | 34.3% | 55.5% | 24.9% |
| 20 rounds in a row, both launches fail | BLOCK, right | 34.5% | 26.0% | 17.4% |
| 20 rounds in a row, both launches fail | none | 31.2% | 18.4% | 57.7% |
| 10 rounds in a row, both launches lose three quarters of their right answers | PASS, wrong | 0.2% | 0.1% | 0.0% |
| 10 rounds in a row, both launches lose three quarters of their right answers | BLOCK, right | 52.5% | 68.0% | 43.3% |
| 10 rounds in a row, both launches lose three quarters of their right answers | none | 47.3% | 31.9% | 56.7% |
| 10 rounds in a row, only one launch of each round fails | PASS, wrong | 20.1% | 0.5% | 0.2% |
| 10 rounds in a row, only one launch of each round fails | BLOCK, right | 76.3% | 38.5% | 40.6% |
| 10 rounds in a row, only one launch of each round fails | none | 3.6% | 61.0% | 59.2% |

These are means over the 6 suites. Each setting was played 1,000 times, which makes 36,000
campaigns. The noise (two standard errors) is at most 1.24 points.

How often each suite got the wrong PASS:

| What happens | Suite | Standard | Case history | Random order |
|---|---|---:|---:|---:|
| no outage | A | 0.0% | 0.0% | 0.0% |
| no outage | B | 0.0% | 0.0% | 0.0% |
| no outage | C | 0.0% | 0.0% | 0.0% |
| no outage | D | 0.1% | 0.0% | 0.0% |
| no outage | E | 0.0% | 0.0% | 0.0% |
| no outage | F | 0.0% | 0.0% | 0.0% |
| 5 rounds in a row, both launches fail | A | 4.5% | 0.1% | 0.0% |
| 5 rounds in a row, both launches fail | B | 4.7% | 0.1% | 0.0% |
| 5 rounds in a row, both launches fail | C | 5.5% | 0.0% | 0.0% |
| 5 rounds in a row, both launches fail | D | 4.2% | 0.3% | 0.0% |
| 5 rounds in a row, both launches fail | E | 0.1% | 0.0% | 0.0% |
| 5 rounds in a row, both launches fail | F | 3.2% | 0.1% | 0.0% |
| 10 rounds in a row, both launches fail | A | 11.7% | 10.2% | 4.7% |
| 10 rounds in a row, both launches fail | B | 12.4% | 10.6% | 4.5% |
| 10 rounds in a row, both launches fail | C | 13.4% | 11.2% | 4.1% |
| 10 rounds in a row, both launches fail | D | 8.7% | 7.4% | 3.5% |
| 10 rounds in a row, both launches fail | E | 1.0% | 1.0% | 0.3% |
| 10 rounds in a row, both launches fail | F | 11.3% | 10.2% | 3.5% |
| 20 rounds in a row, both launches fail | A | 39.1% | 65.4% | 26.1% |
| 20 rounds in a row, both launches fail | B | 39.4% | 69.4% | 27.4% |
| 20 rounds in a row, both launches fail | C | 37.3% | 42.5% | 26.9% |
| 20 rounds in a row, both launches fail | D | 32.8% | 51.5% | 25.7% |
| 20 rounds in a row, both launches fail | E | 19.3% | 36.2% | 15.7% |
| 20 rounds in a row, both launches fail | F | 37.8% | 68.3% | 27.6% |
| 10 rounds in a row, both launches lose three quarters of their right answers | A | 0.4% | 0.1% | 0.0% |
| 10 rounds in a row, both launches lose three quarters of their right answers | B | 0.2% | 0.0% | 0.0% |
| 10 rounds in a row, both launches lose three quarters of their right answers | C | 0.3% | 0.1% | 0.0% |
| 10 rounds in a row, both launches lose three quarters of their right answers | D | 0.1% | 0.0% | 0.0% |
| 10 rounds in a row, both launches lose three quarters of their right answers | E | 0.4% | 0.1% | 0.0% |
| 10 rounds in a row, both launches lose three quarters of their right answers | F | 0.1% | 0.0% | 0.0% |
| 10 rounds in a row, only one launch of each round fails | A | 17.2% | 0.2% | 0.2% |
| 10 rounds in a row, only one launch of each round fails | B | 16.1% | 0.6% | 0.2% |
| 10 rounds in a row, only one launch of each round fails | C | 17.2% | 0.2% | 0.1% |
| 10 rounds in a row, only one launch of each round fails | D | 32.2% | 1.0% | 0.2% |
| 10 rounds in a row, only one launch of each round fails | E | 17.4% | 0.5% | 0.3% |
| 10 rounds in a row, only one launch of each round fails | F | 20.6% | 0.3% | 0.1% |

Here the noise is at most 3.16 points.

Next, each round has a chance of 15% that both launches fail completely. The new version loses more
than the margin in all other rounds. With the outages counted in, the mean loss is exactly the
margin. So PASS is wrong here, and so is BLOCK. This is wrong PASS / wrong BLOCK:

| Suite | Standard | Case history | Random order |
|---|---:|---:|---:|
| A | 2.13% / 1.00% | 2.50% / 1.57% | 0.70% / 0.33% |
| B | 2.27% / 1.10% | 2.77% / 1.77% | 0.67% / 0.60% |
| C | 3.00% / 2.20% | 3.53% / 3.00% | 0.90% / 0.93% |
| D | 1.20% / 0.90% | 1.57% / 1.47% | 0.37% / 0.60% |
| E | 1.00% / 1.30% | 1.23% / 1.53% | 0.77% / 0.73% |
| F | 1.67% / 0.93% | 1.83% / 1.57% | 0.43% / 0.57% |
| mean | 1.88% / 1.24% | 2.24% / 1.82% | 0.64% / 0.63% |

Each setting was played 3,000 times, which makes 18,000 campaigns. The noise (two standard errors)
is at most 0.62 points for the standard rule, 0.67 points for the case-history rule and 0.35 points
for the random-order rule, and for the means at most 0.20 points for the standard rule, 0.22 points
for the case-history rule and 0.12 points for the random-order rule.
