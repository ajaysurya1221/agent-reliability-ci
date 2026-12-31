# The rule that draws single cases, next to the older rules

`python -m bench.random_cases.replay show` prints this page from the counts in
[results](results) and in [the folder of the older page](../random_order/results).

- **Standard, Case history, Random order:** the older rules of `arci check-change`. They run the
  whole list in every round. Their numbers are those of [the older page](../random_order/TABLES.md),
  and only those in the first part of table 4 are new.
- **Random cases:** the rule `random-cases`, also called Random Case Draw. It draws single cases. A
  **pair** is one case, run once with each version. The rule has one old result for each case, from
  the first launch.
- **with 10 old results:** the same rule, but the user already had 9 results for each case from
  before, and the first launch adds one. The runs behind these 9 results are not counted here.
- **8 pairs at a time:** the same rule with one old result. It looks at its balances only after each
  group of 8 pairs.
- **Launches:** the cost, counted in runs of the whole list. An older rule needs one launch to find
  the cases and two for each round. The new rule needs the same first launch, and then two single
  runs for each pair. With `N` cases, `N` single runs count as one launch.
- **The same cap for all rules:** at most 40 runs of each case with each version, on average. That
  is 40 rounds, or `40 N` pairs. A campaign without a verdict costs all of them, which is 81
  launches.
- **Not the same draws:** the older rules all saw the same launches. The new rule has draws of its
  own. So a difference between an older rule and the new one has more noise than each number.

## Table 1: recorded launches, and one verdict is right

The launches were recorded in two real projects. We know the real loss of each setting exactly. The
settings are those of tables 1 and 2 of [the older page](../random_order/TABLES.md). For the new
rule, each pair takes the results that its case had in a recorded launch, drawn anew for each pair.

### miro-mcp-server

Eight versions with 106 cases, and 40 recorded rounds. Both results of a pair come from the same
recorded round. The numbers are averaged over the settings of a pair of versions and then over these
pairs of versions.

| The margin is | Pairs of versions | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 23 | 36.4% (65.8) | 85.3% (55.7) | 73.1% (62.9) | 64.1% (52.7) | 60.7% (55.0) | 62.9% (53.6) |
| 2 points above it, so PASS is right | 22 | 27.5% (68.9) | 86.5% (55.0) | 74.2% (62.2) | 57.0% (57.7) | 56.0% (59.4) | 55.0% (57.5) |
| 2 points below it, so BLOCK is right | 17 | 40.1% (64.7) | 81.4% (57.8) | 67.1% (66.6) | 64.1% (51.9) | 57.9% (53.8) | 63.5% (54.3) |
| 3 points away from the loss | 23 | 75.4% (42.5) | 98.9% (37.1) | 96.6% (43.9) | 93.9% (32.1) | 92.4% (33.6) | 94.5% (33.0) |
| 3 points above it, so PASS is right | 22 | 61.8% (48.4) | 98.9% (36.6) | 96.0% (43.6) | 91.8% (37.6) | 91.8% (37.7) | 91.4% (39.2) |
| 3 points below it, so BLOCK is right | 17 | 85.1% (39.8) | 98.5% (39.1) | 96.2% (47.0) | 95.3% (29.4) | 91.5% (32.2) | 96.8% (29.0) |
| 4 points away from the loss | 23 | 93.4% (24.9) | 100.0% (25.6) | 99.8% (32.9) | 99.9% (19.9) | 99.6% (19.2) | 99.8% (19.6) |
| 4 points above it, so PASS is right | 21 | 85.8% (30.2) | 100.0% (25.6) | 99.5% (33.3) | 99.8% (22.9) | 99.8% (23.1) | 99.5% (23.1) |
| 4 points below it, so BLOCK is right | 17 | 99.7% (21.6) | 99.9% (26.9) | 100.0% (34.1) | 100.0% (18.6) | 99.1% (16.9) | 100.0% (17.3) |
| 10 points away from the loss | 27 | 100.0% (5.2) | 100.0% (13.1) | 100.0% (16.9) | 100.0% (3.9) | 100.0% (3.9) | 100.0% (4.2) |
| 10 points above it, so PASS is right | 16 | 100.0% (5.0) | 100.0% (13.1) | 100.0% (17.1) | 100.0% (4.1) | 100.0% (3.9) | 100.0% (4.4) |
| 10 points below it, so BLOCK is right | 16 | 100.0% (5.5) | 100.0% (13.1) | 100.0% (17.1) | 100.0% (4.0) | 100.0% (3.9) | 100.0% (4.2) |

This is the share of the right verdict, and in brackets the launches on average. The older rules
played each setting 100 times, and the new rule 20 times in each of its three ways. The noise (two
standard errors) is at most 2.26 points and 1.1 launches for the older rules, and at most 4.79
points and 2.9 launches for the new one. No service was down, and the new rule said ERROR in none of
10,260 campaigns.

| The margin is | Pairs of versions | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 23 | 0.02% | 0.02% | 0.00% | 0.11% | 0.33% | 0.43% |
| 3 points away from the loss | 23 | 0.00% | 0.00% | 0.02% | 0.00% | 0.65% | 0.00% |
| 4 points away from the loss | 23 | 0.00% | 0.00% | 0.00% | 0.00% | 0.22% | 0.00% |
| 10 points away from the loss | 27 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

This is the share of the wrong verdict in the same campaigns. The noise (two standard errors) is at
most 0.04 points for the older rules and 0.52 points for the new one.

### decafclaw

The samples of [the study of 21 changes](../decafclaw_history/README.md): 51 comparisons in both
directions, with 30 launches of each version. The two results of a pair are drawn on their own. The
case-history rule was tuned with these answers, so its numbers may look too good here.

| The margin is | Settings | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 86 | 47.2% (62.5) | 74.1% (56.6) | 62.0% (65.6) | 59.5% (60.0) | 69.4% (46.6) | 58.9% (60.7) |
| 2 points above it, so PASS is right | 68 | 53.2% (59.5) | 76.1% (55.2) | 65.8% (64.0) | 57.9% (60.8) | 71.9% (44.1) | 58.0% (61.1) |
| 2 points below it, so BLOCK is right | 18 | 24.7% (73.7) | 66.5% (61.7) | 47.4% (71.9) | 65.6% (57.0) | 60.0% (55.8) | 62.2% (59.5) |
| 3 points away from the loss | 92 | 81.7% (43.7) | 94.5% (39.2) | 89.7% (48.9) | 81.5% (43.2) | 89.3% (30.7) | 82.3% (43.2) |
| 3 points above it, so PASS is right | 77 | 83.6% (41.3) | 94.7% (38.3) | 90.4% (47.5) | 78.8% (44.0) | 89.7% (29.6) | 79.8% (43.9) |
| 3 points below it, so BLOCK is right | 15 | 72.0% (56.0) | 93.7% (43.5) | 85.9% (56.4) | 95.3% (39.1) | 87.3% (36.0) | 95.3% (39.4) |
| 4 points away from the loss | 97 | 95.9% (29.8) | 99.4% (28.4) | 97.6% (37.5) | 97.0% (30.6) | 97.3% (20.8) | 96.9% (31.4) |
| 4 points above it, so PASS is right | 84 | 95.9% (28.3) | 99.4% (27.6) | 97.6% (36.4) | 96.6% (30.5) | 97.3% (20.3) | 96.4% (31.2) |
| 4 points below it, so BLOCK is right | 13 | 95.6% (39.3) | 99.3% (33.3) | 97.7% (44.7) | 99.6% (31.3) | 96.9% (24.0) | 99.6% (32.5) |
| 10 points away from the loss | 96 | 100.0% (8.3) | 100.0% (13.6) | 100.0% (17.5) | 100.0% (7.1) | 100.0% (5.8) | 100.0% (7.5) |
| 10 points above it, so PASS is right | 95 | 100.0% (8.3) | 100.0% (13.6) | 100.0% (17.5) | 100.0% (7.0) | 100.0% (5.8) | 100.0% (7.4) |
| 10 points below it, so BLOCK is right | 1 | 100.0% (10.8) | 100.0% (14.7) | 100.0% (23.3) | 100.0% (20.4) | 100.0% (8.0) | 100.0% (21.2) |
| 5 points, nothing changed, so PASS is right | 102 | 99.8% (17.3) | 99.9% (21.7) | 99.5% (28.0) | 100.0% (18.5) | 100.0% (10.0) | 100.0% (18.8) |

This is the share of the right verdict, and in brackets the launches on average. The older rules
played each setting 150 times, and the new rule 20 times in each of its three ways. The noise (two
standard errors) is at most 1.73 points and 0.8 launches for the older rules, and at most 4.52
points and 2.5 launches for the new one. No service was down, and the new rule said ERROR in none of
28,380 campaigns.

| The margin is | Settings | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 points away from the loss | 86 | 0.00% | 0.00% | 0.00% | 0.00% | 0.12% | 0.06% |
| 3 points away from the loss | 92 | 0.00% | 0.00% | 0.00% | 0.00% | 0.16% | 0.00% |
| 4 points away from the loss | 97 | 0.00% | 0.00% | 0.00% | 0.00% | 0.05% | 0.00% |
| 10 points away from the loss | 96 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| 5 points, nothing changed, so PASS is right | 102 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

This is the share of the wrong verdict in the same campaigns. The noise (two standard errors) is at
most 0.00 points for the older rules and 0.18 points for the new one.

## Table 2: the margin exactly at the loss, and both verdicts are wrong

This is the hardest place for the limit. A PASS and a BLOCK are both wrong here, and each of them
may come in at most 2.5% of the campaigns.

### Recorded launches of miro-mcp-server

| Rule | Campaigns for each setting | Wrong PASS | Highest | Pairs of versions over 2.5% | Wrong BLOCK | Highest | Pairs of versions over 2.5% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard | 400 | 0.29% | 1.2% | 0 | 0.58% | 2.8% | 1 |
| Case history | 400 | 1.34% | 2.2% | 0 | 1.41% | 2.5% | 0 |
| Random order | 400 | 0.46% | 1.5% | 0 | 0.53% | 1.2% | 0 |
| Random cases | 60 | 1.58% | 5.0% | 5 | 1.67% | 5.0% | 5 |
| with 10 old results | 60 | 2.46% | 5.0% | 9 | 2.28% | 8.3% | 8 |
| 8 pairs at a time | 60 | 1.23% | 5.0% | 3 | 2.02% | 5.0% | 6 |
| Random cases, all three ways together | 180 | 1.75% | 4.4% | 5 | 1.99% | 4.4% | 6 |

These are 19 pairs of versions. The limit is 2.5% for each of the two verdicts. The noise (two
standard errors) is at most 0.27 points for the older rules and 0.91 points for the new one. With
only 60 campaigns, a single setting says little: if its true share is exactly 2.5%, it shows more
than that in 44% of all tries, and if its true share is 1%, still in 12%. So look at the means. The
highest number was picked because it is the highest, so it looks too high, and more so with fewer
campaigns.

### Recorded launches of decafclaw

| Rule | Campaigns for each setting | Wrong PASS | Highest | Settings over 2.5% | Wrong BLOCK | Highest | Settings over 2.5% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard | 750 | 0.38% | 4.9% | 2 | 0.40% | 3.6% | 1 |
| Case history | 750 | 0.86% | 1.9% | 0 | 1.16% | 2.9% | 3 |
| Random order | 750 | 0.31% | 0.9% | 0 | 0.29% | 0.9% | 0 |
| Random cases | 60 | 1.08% | 6.7% | 5 | 0.54% | 5.0% | 3 |
| with 10 old results | 60 | 1.72% | 6.7% | 8 | 1.81% | 8.3% | 10 |
| 8 pairs at a time | 60 | 0.98% | 5.0% | 7 | 0.59% | 3.3% | 4 |
| Random cases, all three ways together | 180 | 1.26% | 4.4% | 4 | 0.98% | 3.3% | 3 |

These are 34 settings. The limit is 2.5% for each of the two verdicts. The noise (two standard
errors) is at most 0.13 points for the older rules and 0.59 points for the new one. With only 60
campaigns, a single setting says little: if its true share is exactly 2.5%, it shows more than that
in 44% of all tries, and if its true share is 1%, still in 12%. So look at the means. The highest
number was picked because it is the highest, so it looks too high, and more so with fewer campaigns.

### Made-up suites

The six suites of table 3. A few cases have the whole loss, and no moment moves them. The open cases
are equal with both versions. So the loss is the margin in every moment, over both orders. A mild
moment is 0.6 in log odds, and a strong one is 2.0: then a case with a chance of 70% has 24% or 95%.

**A moment is not the same thing for all rules here.** For the older rules, a moment moves all cases
of a whole launch. For the new rule, it moves a single run, or the runs that start at the same time.
A stretch that lasts is about ten launches long for the older rules, and for the new one it lasts
for as many case runs. But with a new moment for each launch, the new rule gets a new moment for
each single run, and so the moments even out much faster. This line is easier for the new rule than
for the others.

| Good and bad moments | Strength | Settings | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| nothing moves |  | 6 | 0.81% / 0.82% | 1.14% / 1.21% | 0.67% / 0.71% | 1.50% / 2.17% | 2.00% / 3.00% | 1.33% / 1.33% |
| the second launch of each round is harder | mild | 6 | 4.36% / 4.92% | 2.23% / 2.04% | 0.91% / 0.83% | 2.83% / 1.17% | 2.33% / 2.00% | 1.50% / 1.67% |
| good and bad stretches that last | mild | 6 | 1.82% / 2.38% | 1.83% / 2.03% | 0.73% / 0.77% | 1.17% / 1.67% | 1.50% / 1.83% | 0.83% / 1.83% |
| a new moment for each launch | mild | 6 | 8.96% / 10.23% | 1.72% / 1.88% | 1.27% / 1.23% | 1.83% / 1.33% | 2.67% / 1.00% | 2.83% / 1.50% |
| the second launch of each round is harder | strong | 6 | 34.42% / 36.15% | 2.99% / 2.84% | 1.03% / 0.89% | 3.33% / 1.33% | 2.83% / 2.50% | 1.33% / 1.33% |
| good and bad stretches that last | strong | 6 | 17.41% / 18.72% | 2.62% / 2.49% | 0.87% / 0.83% | 1.33% / 1.33% | 2.17% / 1.00% | 1.50% / 0.83% |
| a new moment for each launch | strong | 6 | 38.48% / 40.34% | 1.33% / 1.37% | 1.49% / 1.66% | 2.17% / 2.67% | 2.50% / 2.50% | 1.00% / 1.83% |

This is the share of wrong PASS / wrong BLOCK. The limit is 2.5% for each. The older rules played
each setting 3,000 times, and the new rule 100 times in each of its three ways. The noise (two
standard errors) is at most 0.70 points for the older rules and 1.46 points for the new one. No
service was down here, but the new rule said ERROR in 994 of 12,600 campaigns (7.89%), and in 91 of
100 in the worst setting. Such a campaign has no right verdict. Of these, 934 came in the good and
bad stretches that last: a long and strong bad time looks like an outage to ARCI.

The highest number of a single setting, and how many are over 2.5%:

| Rule | Campaigns for each setting | Highest | Over 2.5% | Of |
|---|---:|---:|---:|---:|
| Standard | 3000 | 49.93% | 57 | 84 |
| Case history | 3000 | 4.03% | 19 | 84 |
| Random order | 3000 | 1.83% | 0 | 84 |
| Random cases | 100 | 6.00% | 24 | 84 |
| with 10 old results | 100 | 9.00% | 29 | 84 |
| 8 pairs at a time | 100 | 5.00% | 17 | 84 |

With only 100 campaigns, a single setting says little: if its true share is exactly 2.5%, it shows
more than that in 46% of all tries, and if its true share is 1%, still in 8%. So look at the means.
The highest number was picked because it is the highest, so it looks too high, and more so with
fewer campaigns.

Each setting on its own:

| Good and bad moments | Strength | Suite | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---|---|---:|---:|---:|---:|---:|---:|
| nothing moves |  | A | 0.73% / 0.70% | 1.20% / 1.23% | 0.50% / 0.93% | 1.00% / 3.00% | 2.00% / 5.00% | 0.00% / 2.00% |
| nothing moves |  | B | 0.50% / 1.10% | 1.13% / 1.37% | 0.60% / 0.90% | 1.00% / 2.00% | 1.00% / 3.00% | 3.00% / 1.00% |
| nothing moves |  | C | 0.83% / 0.60% | 1.33% / 1.10% | 0.63% / 0.43% | 1.00% / 2.00% | 3.00% / 6.00% | 0.00% / 2.00% |
| nothing moves |  | D | 0.83% / 0.67% | 1.10% / 0.73% | 0.57% / 0.43% | 1.00% / 0.00% | 3.00% / 2.00% | 2.00% / 1.00% |
| nothing moves |  | E | 0.93% / 0.97% | 1.03% / 1.50% | 1.00% / 0.93% | 2.00% / 2.00% | 0.00% / 0.00% | 0.00% / 0.00% |
| nothing moves |  | F | 1.00% / 0.87% | 1.07% / 1.33% | 0.70% / 0.60% | 3.00% / 4.00% | 3.00% / 2.00% | 3.00% / 2.00% |
| the second launch of each round is harder | mild | A | 4.17% / 5.03% | 2.80% / 2.47% | 0.77% / 0.57% | 4.00% / 0.00% | 1.00% / 1.00% | 3.00% / 1.00% |
| the second launch of each round is harder | mild | B | 6.10% / 7.10% | 2.27% / 1.83% | 1.27% / 0.87% | 5.00% / 1.00% | 1.00% / 2.00% | 1.00% / 0.00% |
| the second launch of each round is harder | mild | C | 1.93% / 2.33% | 2.30% / 2.17% | 0.77% / 0.83% | 2.00% / 1.00% | 1.00% / 1.00% | 3.00% / 3.00% |
| the second launch of each round is harder | mild | D | 7.97% / 8.57% | 1.93% / 1.67% | 0.63% / 1.03% | 2.00% / 0.00% | 5.00% / 4.00% | 1.00% / 3.00% |
| the second launch of each round is harder | mild | E | 1.33% / 1.47% | 1.77% / 1.87% | 1.33% / 0.97% | 1.00% / 1.00% | 1.00% / 1.00% | 1.00% / 0.00% |
| the second launch of each round is harder | mild | F | 4.67% / 5.03% | 2.33% / 2.23% | 0.70% / 0.70% | 3.00% / 4.00% | 5.00% / 3.00% | 0.00% / 3.00% |
| good and bad stretches that last | mild | A | 1.67% / 2.07% | 2.00% / 2.00% | 0.67% / 0.73% | 1.00% / 1.00% | 1.00% / 2.00% | 1.00% / 3.00% |
| good and bad stretches that last | mild | B | 2.63% / 3.60% | 2.33% / 2.47% | 0.90% / 1.00% | 0.00% / 3.00% | 2.00% / 4.00% | 0.00% / 0.00% |
| good and bad stretches that last | mild | C | 0.63% / 0.80% | 1.47% / 1.67% | 0.60% / 0.60% | 1.00% / 2.00% | 1.00% / 3.00% | 2.00% / 3.00% |
| good and bad stretches that last | mild | D | 3.43% / 4.43% | 2.10% / 2.50% | 0.97% / 0.83% | 2.00% / 1.00% | 3.00% / 1.00% | 1.00% / 2.00% |
| good and bad stretches that last | mild | E | 0.70% / 1.17% | 1.07% / 1.53% | 0.60% / 0.93% | 3.00% / 1.00% | 1.00% / 1.00% | 1.00% / 0.00% |
| good and bad stretches that last | mild | F | 1.83% / 2.23% | 2.03% / 2.00% | 0.67% / 0.53% | 0.00% / 2.00% | 1.00% / 0.00% | 0.00% / 3.00% |
| a new moment for each launch | mild | A | 8.67% / 9.87% | 1.73% / 1.80% | 1.10% / 1.00% | 5.00% / 2.00% | 2.00% / 3.00% | 4.00% / 1.00% |
| a new moment for each launch | mild | B | 13.33% / 15.83% | 1.30% / 0.97% | 1.63% / 1.27% | 0.00% / 1.00% | 4.00% / 0.00% | 3.00% / 3.00% |
| a new moment for each launch | mild | C | 2.63% / 3.43% | 2.47% / 2.50% | 1.00% / 1.17% | 1.00% / 1.00% | 4.00% / 0.00% | 1.00% / 2.00% |
| a new moment for each launch | mild | D | 18.10% / 19.67% | 1.13% / 1.50% | 1.23% / 1.63% | 3.00% / 1.00% | 1.00% / 2.00% | 2.00% / 1.00% |
| a new moment for each launch | mild | E | 2.27% / 2.37% | 2.00% / 2.60% | 1.47% / 1.17% | 1.00% / 1.00% | 2.00% / 0.00% | 2.00% / 0.00% |
| a new moment for each launch | mild | F | 8.73% / 10.20% | 1.67% / 1.90% | 1.20% / 1.17% | 1.00% / 2.00% | 3.00% / 1.00% | 5.00% / 2.00% |
| the second launch of each round is harder | strong | A | 41.33% / 43.03% | 3.37% / 2.80% | 1.20% / 0.70% | 6.00% / 3.00% | 2.00% / 6.00% | 1.00% / 1.00% |
| the second launch of each round is harder | strong | B | 42.93% / 45.37% | 3.30% / 2.67% | 0.73% / 0.80% | 5.00% / 1.00% | 2.00% / 1.00% | 2.00% / 0.00% |
| the second launch of each round is harder | strong | C | 27.50% / 32.47% | 3.30% / 3.23% | 1.13% / 0.80% | 4.00% / 1.00% | 5.00% / 2.00% | 2.00% / 2.00% |
| the second launch of each round is harder | strong | D | 45.43% / 47.00% | 2.80% / 2.93% | 0.63% / 0.90% | 1.00% / 1.00% | 2.00% / 3.00% | 2.00% / 4.00% |
| the second launch of each round is harder | strong | E | 5.17% / 5.90% | 1.90% / 2.03% | 1.63% / 1.37% | 4.00% / 0.00% | 3.00% / 1.00% | 0.00% / 0.00% |
| the second launch of each round is harder | strong | F | 44.13% / 43.13% | 3.27% / 3.37% | 0.87% / 0.77% | 0.00% / 2.00% | 3.00% / 2.00% | 1.00% / 1.00% |
| good and bad stretches that last | strong | A | 18.80% / 22.27% | 2.83% / 2.50% | 0.87% / 0.83% | 4.00% / 1.00% | 3.00% / 0.00% | 2.00% / 2.00% |
| good and bad stretches that last | strong | B | 24.73% / 25.57% | 1.03% / 1.00% | 0.90% / 0.87% | 0.00% / 1.00% | 0.00% / 2.00% | 1.00% / 2.00% |
| good and bad stretches that last | strong | C | 6.80% / 7.37% | 4.03% / 3.27% | 0.87% / 0.63% | 0.00% / 2.00% | 9.00% / 2.00% | 1.00% / 0.00% |
| good and bad stretches that last | strong | D | 31.30% / 31.93% | 1.33% / 1.40% | 0.63% / 0.97% | 2.00% / 1.00% | 0.00% / 1.00% | 1.00% / 0.00% |
| good and bad stretches that last | strong | E | 2.37% / 2.67% | 3.67% / 3.93% | 1.00% / 0.93% | 0.00% / 0.00% | 0.00% / 0.00% | 1.00% / 1.00% |
| good and bad stretches that last | strong | F | 20.43% / 22.53% | 2.80% / 2.87% | 0.93% / 0.73% | 2.00% / 3.00% | 1.00% / 1.00% | 3.00% / 0.00% |
| a new moment for each launch | strong | A | 45.57% / 48.23% | 1.43% / 1.57% | 1.50% / 1.60% | 0.00% / 0.00% | 1.00% / 5.00% | 2.00% / 2.00% |
| a new moment for each launch | strong | B | 49.87% / 48.53% | 1.03% / 1.13% | 1.50% / 1.50% | 3.00% / 6.00% | 5.00% / 3.00% | 0.00% / 1.00% |
| a new moment for each launch | strong | C | 29.83% / 35.13% | 1.47% / 1.50% | 1.47% / 1.70% | 3.00% / 4.00% | 2.00% / 2.00% | 2.00% / 2.00% |
| a new moment for each launch | strong | D | 49.33% / 49.93% | 1.30% / 1.30% | 1.57% / 1.77% | 3.00% / 2.00% | 3.00% / 1.00% | 1.00% / 3.00% |
| a new moment for each launch | strong | E | 10.77% / 11.47% | 1.43% / 1.73% | 1.40% / 1.57% | 2.00% / 1.00% | 2.00% / 1.00% | 0.00% / 1.00% |
| a new moment for each launch | strong | F | 45.53% / 48.73% | 1.30% / 1.00% | 1.53% / 1.83% | 2.00% / 3.00% | 2.00% / 3.00% | 1.00% / 2.00% |

Here the noise is at most 1.83 points for the older rules and 5.72 points for the new one.

## Table 3: made-up suites with a known loss

An open case can go either way. All others always give the same result:

| Suite | Cases | Open cases | Chance of an open case | Margin |
|---|---:|---:|---:|---:|
| A | 48 | 20 | 0.70 | 5.0 points |
| B | 106 | 36 | 0.03 to 0.97 | 3.0 points |
| C | 100 | 14 | 0.80 | 3.0 points |
| D | 106 | 30 | 0.50 | 2.0 points |
| E | 12 | 4 | 0.50 | 5.0 points |
| F | 48 | 20 | 0.70 | 4.2 points |

PASS is right if nothing changed. BLOCK is right if the new version loses twice the margin. The
moments are the mild ones of table 2, and what stands there about them counts here too.

| Good and bad moments | Settings | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---:|---:|---:|---:|---:|---:|---:|
| nothing moves | 12 | 82.8% / 0.0% (37.4) | 90.2% / 0.0% (42.0) | 88.5% / 0.0% (46.3) | 96.0% / 0.1% (25.5) | 98.6% / 0.0% (19.7) | 95.3% / 0.0% (26.8) |
| the second launch of each round is harder | 12 | 82.9% / 0.4% (34.8) | 71.1% / 0.0% (51.6) | 84.3% / 0.0% (49.7) | 95.2% / 0.1% (26.2) | 98.0% / 0.0% (20.5) | 96.0% / 0.0% (26.4) |
| good and bad stretches that last | 12 | 80.9% / 0.2% (37.3) | 82.2% / 0.0% (49.0) | 79.3% / 0.0% (53.2) | 94.9% / 0.0% (27.0) | 97.8% / 0.0% (21.6) | 93.8% / 0.0% (28.0) |
| a new moment for each launch | 12 | 80.9% / 1.6% (33.8) | 55.0% / 0.0% (59.8) | 61.7% / 0.0% (61.7) | 93.1% / 0.0% (28.2) | 96.7% / 0.0% (22.1) | 94.2% / 0.0% (28.4) |

This is the share of the right verdict / of the wrong one, and in brackets the launches on average.
The older rules played each setting 1,000 times, and the new rule 100 times in each of its three
ways. The noise (two standard errors) is at most 0.78 points and 0.4 launches for the older rules,
and at most 1.26 points and 0.9 launches for the new one. For the wrong verdict it is at most 0.23
and 0.17 points. No service was down here, but the new rule said ERROR in 4 of 14,400 campaigns
(0.03%), and in 2 of 100 in the worst setting. Such a campaign has no right verdict.

Each setting on its own:

| Good and bad moments | Suite | Right verdict | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time |
|---|---|---|---:|---:|---:|---:|---:|---:|
| nothing moves | A | PASS | 98.3% / 0.0% (27.4) | 99.5% / 0.0% (33.6) | 98.6% / 0.0% (39.2) | 100.0% / 0.0% (19.9) | 100.0% / 0.0% (13.8) | 100.0% / 0.0% (22.6) |
| nothing moves | A | BLOCK | 99.0% / 0.0% (27.3) | 99.6% / 0.0% (34.0) | 98.8% / 0.0% (39.4) | 100.0% / 0.0% (24.0) | 100.0% / 0.0% (14.8) | 99.0% / 0.0% (25.3) |
| nothing moves | B | PASS | 99.0% / 0.0% (24.2) | 99.7% / 0.0% (34.6) | 99.4% / 0.0% (35.9) | 100.0% / 0.0% (15.2) | 100.0% / 0.0% (11.6) | 100.0% / 0.0% (16.6) |
| nothing moves | B | BLOCK | 99.7% / 0.0% (23.9) | 99.8% / 0.0% (34.2) | 99.8% / 0.0% (36.1) | 100.0% / 0.0% (15.8) | 100.0% / 0.0% (12.5) | 100.0% / 0.0% (16.1) |
| nothing moves | C | PASS | 100.0% / 0.0% (12.2) | 100.0% / 0.0% (18.5) | 100.0% / 0.0% (24.0) | 100.0% / 0.0% (8.7) | 100.0% / 0.0% (6.4) | 100.0% / 0.0% (9.1) |
| nothing moves | C | BLOCK | 100.0% / 0.0% (20.0) | 100.0% / 0.0% (19.7) | 100.0% / 0.0% (24.3) | 100.0% / 0.0% (9.4) | 100.0% / 0.0% (7.9) | 100.0% / 0.0% (9.9) |
| nothing moves | D | PASS | 54.8% / 0.0% (56.7) | 83.8% / 0.0% (57.9) | 79.1% / 0.0% (61.4) | 100.0% / 0.0% (25.5) | 100.0% / 0.0% (21.9) | 99.0% / 0.0% (27.9) |
| nothing moves | D | BLOCK | 56.0% / 0.1% (55.5) | 83.9% / 0.0% (57.2) | 80.1% / 0.0% (60.9) | 97.0% / 1.0% (27.9) | 100.0% / 0.0% (22.2) | 99.0% / 0.0% (28.8) |
| nothing moves | E | PASS | 49.4% / 0.0% (63.9) | 61.7% / 0.0% (65.4) | 60.0% / 0.0% (68.6) | 85.0% / 0.0% (48.4) | 88.0% / 0.0% (40.5) | 76.0% / 0.0% (57.9) |
| nothing moves | E | BLOCK | 52.8% / 0.0% (63.3) | 61.2% / 0.0% (63.7) | 56.9% / 0.0% (68.5) | 77.0% / 0.0% (52.3) | 95.0% / 0.0% (42.5) | 75.0% / 0.0% (53.0) |
| nothing moves | F | PASS | 90.5% / 0.0% (38.0) | 96.2% / 0.0% (43.6) | 94.1% / 0.0% (48.7) | 98.0% / 0.0% (28.4) | 100.0% / 0.0% (20.4) | 100.0% / 0.0% (24.7) |
| nothing moves | F | BLOCK | 93.7% / 0.0% (36.8) | 96.9% / 0.0% (41.7) | 94.6% / 0.0% (48.1) | 95.0% / 0.0% (30.4) | 100.0% / 0.0% (21.3) | 96.0% / 0.0% (29.6) |
| the second launch of each round is harder | A | PASS | 93.9% / 0.0% (29.4) | 80.0% / 0.0% (50.4) | 96.7% / 0.0% (45.8) | 100.0% / 0.0% (22.8) | 100.0% / 0.0% (15.8) | 99.0% / 0.0% (22.5) |
| the second launch of each round is harder | A | BLOCK | 98.9% / 0.1% (21.9) | 93.2% / 0.0% (39.6) | 99.3% / 0.0% (38.3) | 100.0% / 0.0% (18.5) | 100.0% / 0.0% (14.3) | 99.0% / 0.0% (17.4) |
| the second launch of each round is harder | B | PASS | 96.3% / 0.3% (24.1) | 83.9% / 0.0% (48.4) | 98.1% / 0.0% (40.6) | 100.0% / 0.0% (15.5) | 100.0% / 0.0% (13.5) | 100.0% / 0.0% (15.5) |
| the second launch of each round is harder | B | BLOCK | 97.1% / 0.2% (24.3) | 82.2% / 0.0% (49.0) | 98.5% / 0.0% (41.6) | 100.0% / 0.0% (16.8) | 100.0% / 0.0% (12.5) | 100.0% / 0.0% (15.8) |
| the second launch of each round is harder | C | PASS | 100.0% / 0.0% (14.3) | 100.0% / 0.0% (24.1) | 100.0% / 0.0% (27.4) | 100.0% / 0.0% (9.1) | 100.0% / 0.0% (7.1) | 100.0% / 0.0% (10.2) |
| the second launch of each round is harder | C | BLOCK | 100.0% / 0.0% (22.6) | 100.0% / 0.0% (25.0) | 100.0% / 0.0% (27.8) | 100.0% / 0.0% (10.7) | 100.0% / 0.0% (8.2) | 100.0% / 0.0% (11.6) |
| the second launch of each round is harder | D | PASS | 68.8% / 1.7% (42.5) | 34.9% / 0.0% (69.2) | 74.1% / 0.0% (64.1) | 99.0% / 0.0% (26.4) | 100.0% / 0.0% (19.3) | 100.0% / 0.0% (27.6) |
| the second launch of each round is harder | D | BLOCK | 63.6% / 1.9% (44.4) | 29.2% / 0.0% (70.8) | 65.1% / 0.0% (66.7) | 97.0% / 0.0% (31.6) | 100.0% / 0.0% (21.8) | 100.0% / 0.0% (30.6) |
| the second launch of each round is harder | E | PASS | 49.6% / 0.1% (62.9) | 57.0% / 0.0% (66.5) | 52.0% / 0.0% (70.2) | 78.0% / 0.0% (56.5) | 94.0% / 0.0% (44.4) | 76.0% / 0.0% (55.1) |
| the second launch of each round is harder | E | BLOCK | 48.9% / 0.0% (64.3) | 52.4% / 0.0% (65.9) | 45.8% / 0.0% (70.8) | 71.0% / 1.0% (55.4) | 83.0% / 0.0% (49.2) | 80.0% / 0.0% (57.2) |
| the second launch of each round is harder | F | PASS | 84.1% / 0.2% (37.8) | 60.8% / 0.0% (59.7) | 86.1% / 0.0% (55.7) | 99.0% / 0.0% (27.8) | 99.0% / 0.0% (23.0) | 98.0% / 0.0% (29.0) |
| the second launch of each round is harder | F | BLOCK | 94.1% / 0.2% (29.6) | 79.5% / 0.0% (50.3) | 95.6% / 0.0% (47.4) | 99.0% / 0.0% (23.2) | 100.0% / 0.0% (17.1) | 100.0% / 0.0% (24.3) |
| good and bad stretches that last | A | PASS | 97.6% / 0.1% (26.5) | 98.0% / 0.0% (42.5) | 95.1% / 0.0% (46.6) | 100.0% / 0.0% (19.5) | 100.0% / 0.0% (16.1) | 99.0% / 0.0% (21.5) |
| good and bad stretches that last | A | BLOCK | 94.4% / 0.1% (30.3) | 91.5% / 0.0% (45.7) | 88.9% / 0.0% (51.6) | 98.0% / 0.0% (26.8) | 99.0% / 0.0% (19.4) | 97.0% / 0.0% (26.5) |
| good and bad stretches that last | B | PASS | 97.9% / 0.0% (24.6) | 96.9% / 0.0% (43.6) | 97.3% / 0.0% (45.0) | 100.0% / 0.0% (15.1) | 100.0% / 0.0% (12.8) | 100.0% / 0.0% (15.3) |
| good and bad stretches that last | B | BLOCK | 97.0% / 0.4% (25.8) | 94.2% / 0.0% (45.8) | 95.0% / 0.0% (46.8) | 100.0% / 0.0% (17.0) | 100.0% / 0.0% (13.1) | 100.0% / 0.0% (17.3) |
| good and bad stretches that last | C | PASS | 100.0% / 0.0% (12.6) | 100.0% / 0.0% (21.9) | 99.9% / 0.0% (25.8) | 100.0% / 0.0% (8.0) | 100.0% / 0.0% (6.6) | 100.0% / 0.0% (8.2) |
| good and bad stretches that last | C | BLOCK | 99.9% / 0.0% (20.0) | 100.0% / 0.0% (22.6) | 99.8% / 0.0% (26.3) | 100.0% / 0.0% (9.4) | 100.0% / 0.0% (8.1) | 100.0% / 0.0% (10.4) |
| good and bad stretches that last | D | PASS | 63.4% / 0.9% (49.1) | 64.7% / 0.0% (64.0) | 61.9% / 0.0% (68.6) | 100.0% / 0.0% (27.2) | 98.0% / 0.0% (20.0) | 99.0% / 0.0% (27.6) |
| good and bad stretches that last | D | BLOCK | 51.8% / 0.7% (54.5) | 53.1% / 0.0% (67.2) | 47.6% / 0.0% (72.2) | 99.0% / 0.0% (33.6) | 100.0% / 0.0% (24.8) | 98.0% / 0.0% (30.6) |
| good and bad stretches that last | E | PASS | 52.4% / 0.0% (61.8) | 64.5% / 0.0% (63.8) | 58.1% / 0.0% (68.6) | 83.0% / 0.0% (52.3) | 93.0% / 0.0% (41.5) | 84.0% / 0.0% (55.2) |
| good and bad stretches that last | E | BLOCK | 40.4% / 0.0% (67.1) | 51.1% / 0.0% (67.1) | 44.4% / 0.0% (72.1) | 67.0% / 0.0% (58.9) | 84.0% / 0.0% (49.7) | 58.0% / 0.0% (63.9) |
| good and bad stretches that last | F | PASS | 90.5% / 0.0% (35.5) | 89.5% / 0.0% (50.4) | 85.7% / 0.0% (55.7) | 99.0% / 0.0% (24.9) | 100.0% / 0.0% (21.0) | 98.0% / 0.0% (28.4) |
| good and bad stretches that last | F | BLOCK | 85.7% / 0.1% (40.3) | 82.6% / 0.0% (53.5) | 77.8% / 0.0% (59.2) | 93.0% / 0.0% (31.1) | 100.0% / 0.0% (26.1) | 92.0% / 0.0% (31.0) |
| a new moment for each launch | A | PASS | 94.3% / 0.4% (26.2) | 64.4% / 0.0% (60.2) | 74.4% / 0.0% (61.1) | 100.0% / 0.0% (19.5) | 100.0% / 0.0% (16.1) | 99.0% / 0.0% (18.8) |
| a new moment for each launch | A | BLOCK | 90.7% / 0.6% (29.1) | 59.1% / 0.0% (61.0) | 69.0% / 0.0% (61.9) | 94.0% / 0.0% (28.0) | 100.0% / 0.0% (18.8) | 98.0% / 0.0% (27.3) |
| a new moment for each launch | B | PASS | 94.1% / 1.1% (22.5) | 61.4% / 0.0% (61.5) | 73.9% / 0.0% (62.1) | 100.0% / 0.0% (16.1) | 100.0% / 0.0% (12.0) | 100.0% / 0.0% (15.3) |
| a new moment for each launch | B | BLOCK | 92.7% / 1.8% (25.4) | 53.0% / 0.0% (64.0) | 68.8% / 0.0% (64.2) | 100.0% / 0.0% (17.9) | 100.0% / 0.0% (12.8) | 100.0% / 0.0% (18.4) |
| a new moment for each launch | C | PASS | 100.0% / 0.0% (12.7) | 100.0% / 0.0% (25.4) | 100.0% / 0.0% (29.7) | 100.0% / 0.0% (8.6) | 100.0% / 0.0% (6.1) | 100.0% / 0.0% (9.4) |
| a new moment for each launch | C | BLOCK | 99.9% / 0.0% (20.3) | 100.0% / 0.0% (25.6) | 99.8% / 0.0% (30.2) | 100.0% / 0.0% (9.9) | 100.0% / 0.0% (7.6) | 100.0% / 0.0% (10.5) |
| a new moment for each launch | D | PASS | 68.8% / 6.1% (34.6) | 19.5% / 0.1% (75.0) | 30.7% / 0.0% (75.3) | 100.0% / 0.0% (28.7) | 100.0% / 0.0% (18.0) | 99.0% / 0.0% (25.7) |
| a new moment for each launch | D | BLOCK | 63.5% / 7.2% (39.0) | 13.1% / 0.1% (77.4) | 21.3% / 0.0% (77.7) | 100.0% / 0.0% (29.2) | 98.0% / 0.0% (31.2) | 96.0% / 0.0% (35.5) |
| a new moment for each launch | E | PASS | 53.0% / 0.0% (60.9) | 53.8% / 0.0% (66.1) | 48.8% / 0.0% (69.8) | 75.0% / 0.0% (55.8) | 88.0% / 0.0% (44.8) | 83.0% / 0.0% (56.1) |
| a new moment for each launch | E | BLOCK | 45.1% / 0.0% (64.9) | 47.8% / 0.0% (67.5) | 40.1% / 0.0% (72.6) | 57.0% / 0.0% (64.2) | 75.0% / 0.0% (54.2) | 65.0% / 0.0% (60.5) |
| a new moment for each launch | F | PASS | 86.0% / 0.8% (33.4) | 48.3% / 0.0% (65.6) | 61.1% / 0.0% (66.6) | 98.0% / 0.0% (26.8) | 100.0% / 0.0% (18.9) | 95.0% / 0.0% (31.2) |
| a new moment for each launch | F | BLOCK | 82.2% / 1.2% (36.6) | 39.6% / 0.0% (67.8) | 52.7% / 0.0% (69.4) | 93.0% / 0.0% (33.2) | 99.0% / 0.0% (24.4) | 95.0% / 0.0% (32.5) |

Here the noise is at most 3.16 points and 2.0 launches for the older rules, and at most 9.90 points
and 4.6 launches for the new one.

## Table 4: where the new rule saves runs, and where it does not

**Case runs** are single runs of one case. An older rule needs `N (1 + 2 rounds)` of them, and the
new rule `N + 2 pairs`. Nothing moves in these campaigns.

### Six kinds of suites with 50 cases and a margin of 10 points

If the new version loses 20 points, 10 cases that always passed always fail now. In the last three
kinds, no case always passes, and each case loses 20 points.

| Suite with 50 cases | Loss | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time | Random cases / cheapest older rule |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| all 50 always pass | 0 points | 250 (100%) | 650 (100%) | 750 (100%) | 125 (100%) | 126 (100%) | 132 (100%) | 0.50 |
| all 50 always pass | 20 points | 350 (100%) | 650 (100%) | 750 (100%) | 183 (100%) | 182 (100%) | 190 (100%) | 0.52 |
| 40 always pass, 10 can go either way (70%) | 0 points | 320 (100%) | 664 (100%) | 810 (100%) | 212 (100%) | 173 (100%) | 232 (100%) | 0.66 |
| 40 always pass, 10 can go either way (70%) | 20 points | 512 (100%) | 671 (100%) | 845 (100%) | 285 (100%) | 252 (100%) | 301 (100%) | 0.56 |
| 25 always pass, 5 always fail, 20 can go either way (70%) | 0 points | 441 (100%) | 756 (100%) | 954 (100%) | 324 (100%) | 262 (100%) | 319 (100%) | 0.74 |
| 25 always pass, 5 always fail, 20 can go either way (70%) | 20 points | 686 (100%) | 800 (100%) | 969 (100%) | 397 (100%) | 325 (100%) | 417 (100%) | 0.58 |
| all 50 can go either way, mostly right (90%) | 0 points | 453 (100%) | 775 (100%) | 980 (100%) | 459 (100%) | 345 (100%) | 474 (100%) | 1.01 |
| all 50 can go either way, mostly right (90%) | 20 points | 635 (100%) | 1,002 (100%) | 1,222 (100%) | 666 (100%) | 536 (100%) | 774 (100%) | 1.05 |
| all 50 can go either way (70%) | 0 points | 956 (99%) | 1,280 (100%) | 1,407 (100%) | 998 (100%) | 666 (100%) | 1,037 (100%) | 1.04 |
| all 50 can go either way (70%) | 20 points | 962 (100%) | 1,338 (100%) | 1,464 (100%) | 1,149 (100%) | 739 (100%) | 1,153 (100%) | 1.19 |
| all 50 can go either way (50%) | 0 points | 1,202 (97%) | 1,414 (100%) | 1,521 (100%) | 1,142 (99%) | 810 (100%) | 1,208 (99%) | 0.95 |
| all 50 can go either way (50%) | 20 points | 1,010 (100%) | 1,377 (100%) | 1,511 (100%) | 998 (100%) | 782 (100%) | 1,068 (99%) | 0.99 |

These are the case runs on average, and in brackets the share of the right verdict. The last column
divides the runs of the new rule by those of the older rule that needs the fewest. Below 1, the new
rule needs fewer. The older rules played each setting 1,000 times, and the new rule 400 times in
each of its three ways. The noise (two standard errors) is at most 4.9% of a number of runs for the
older rules and 7.5% for the new one. Of the 12 lines, the new rule needs fewer runs than the
standard rule in 8, than the case-history rule in 12 and than the random-order rule in 12. It is the
cheapest of all in 8, and in the other 4 it is not. The wrong verdict came in 0 of 36,000 campaigns
of the older rules, and in 4 of 14,400 campaigns of the new one. No service was down here, but the
new rule said ERROR in 2 of 14,400 campaigns (0.01%), and in 1 of 400 in the worst setting. Such a
campaign has no right verdict.

### The suites of table 3, by their number of cases

The older rules run all cases in every round, so their cost grows with the list. The cost of the new
rule depends mostly on the margin and on how many cases can go either way. Look at both numbers of a
rule: a campaign without a verdict has spent its runs for nothing.

| Suite | Cases | Margin | Right verdict | Standard | Case history | Random order | Random cases | with 10 old results | 8 pairs at a time | Random cases / cheapest older rule |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| E | 12 | 5.0 points | PASS | 766 (49%) | 785 (62%) | 824 (60%) | 580 (85%) | 486 (88%) | 695 (76%) | 0.76 |
| E | 12 | 5.0 points | BLOCK | 759 (53%) | 764 (61%) | 823 (57%) | 628 (77%) | 510 (95%) | 637 (75%) | 0.83 |
| A | 48 | 5.0 points | PASS | 1,313 (98%) | 1,612 (100%) | 1,882 (99%) | 953 (100%) | 664 (100%) | 1,083 (100%) | 0.73 |
| A | 48 | 5.0 points | BLOCK | 1,310 (99%) | 1,632 (100%) | 1,889 (99%) | 1,151 (100%) | 710 (100%) | 1,212 (99%) | 0.88 |
| F | 48 | 4.2 points | PASS | 1,824 (90%) | 2,091 (96%) | 2,340 (94%) | 1,365 (98%) | 979 (100%) | 1,187 (100%) | 0.75 |
| F | 48 | 4.2 points | BLOCK | 1,766 (94%) | 2,003 (97%) | 2,310 (95%) | 1,458 (95%) | 1,025 (100%) | 1,420 (96%) | 0.83 |
| C | 100 | 3.0 points | PASS | 1,223 (100%) | 1,849 (100%) | 2,397 (100%) | 868 (100%) | 643 (100%) | 909 (100%) | 0.71 |
| C | 100 | 3.0 points | BLOCK | 1,999 (100%) | 1,970 (100%) | 2,433 (100%) | 939 (100%) | 790 (100%) | 991 (100%) | 0.48 |
| B | 106 | 3.0 points | PASS | 2,561 (99%) | 3,672 (100%) | 3,809 (99%) | 1,606 (100%) | 1,230 (100%) | 1,757 (100%) | 0.63 |
| B | 106 | 3.0 points | BLOCK | 2,539 (100%) | 3,626 (100%) | 3,829 (100%) | 1,677 (100%) | 1,324 (100%) | 1,711 (100%) | 0.66 |
| D | 106 | 2.0 points | PASS | 6,007 (55%) | 6,133 (84%) | 6,507 (79%) | 2,706 (100%) | 2,326 (100%) | 2,955 (99%) | 0.45 |
| D | 106 | 2.0 points | BLOCK | 5,887 (56%) | 6,066 (84%) | 6,458 (80%) | 2,961 (97%) | 2,352 (100%) | 3,051 (99%) | 0.50 |

These are the case runs on average, and in brackets the share of the right verdict. The last column
divides the runs of the new rule by those of the older rule that needs the fewest. Below 1, the new
rule needs fewer. The older rules played each setting 1,000 times, and the new rule 100 times in
each of its three ways. The noise (two standard errors) is at most 4.2% of a number of runs for the
older rules and 14.6% for the new one. Of the 12 lines, the new rule needs fewer runs than the
standard rule in 12, than the case-history rule in 12 and than the random-order rule in 12. It is
the cheapest of all in each of them. The wrong verdict came in 1 of 36,000 campaigns of the older
rules, and in 1 of 3,600 campaigns of the new one. No service was down, and the new rule said ERROR
in none of 3,600 campaigns.

## Table 5: a service goes down and stays down

Now a service that both versions use goes down. This happens before one of the first 100 pairs, each
with the same chance, and it lasts until the end. From then on, only a part of the right answers
still comes, with both versions. If the campaign is over before that, it does not see the outage.
ERROR is the answer that we want here. It says that something else is wrong.

In the last kind of outage, only one run of each pair fails, and a coin decides which one. The rule
does not look for that. Such pairs show half of a real loss. Here this half is exactly the margin,
so the limit still holds for a PASS. With a loss between one and two margins it would not.

A PASS with `loses twice the margin` is what an outage can do to you: a real loss gets a PASS. If
both versions are hit, the limit of 2.5% does not cover this, because the loss during the outage is
really smaller, or zero.

These are means over the six suites of table 3. In all of them, most cases always pass. That makes
an outage easy to see. If most of your cases fail anyway, the rule needs longer to see it. The older
rules are not in this table: they do not look for outages at all, and [table 5 of the older
page](../random_order/TABLES.md) has outages of another kind, which end after some rounds.

### Random cases

| What happens | The new version | ERROR | PASS | BLOCK | none | Pairs |
|---|---|---:|---:|---:|---:|---:|
| no outage | nothing changed | 0.0% | 96.7% | 0.0% | 3.3% | 669 |
| no outage | loses twice the margin | 0.0% | 0.0% | 95.3% | 4.7% | 673 |
| nothing works any more | nothing changed | 99.5% | 0.5% | 0.0% | 0.0% | 58 |
| nothing works any more | loses twice the margin | 99.5% | 0.0% | 0.5% | 0.0% | 58 |
| 20% of the right answers still come | nothing changed | 98.3% | 1.5% | 0.0% | 0.2% | 72 |
| 20% of the right answers still come | loses twice the margin | 98.0% | 0.0% | 1.5% | 0.5% | 73 |
| 40% of the right answers still come | nothing changed | 35.7% | 20.2% | 0.0% | 44.2% | 1525 |
| 40% of the right answers still come | loses twice the margin | 36.8% | 0.7% | 1.8% | 60.7% | 1711 |
| 60% of the right answers still come | nothing changed | 0.2% | 25.7% | 0.0% | 74.2% | 2407 |
| 60% of the right answers still come | loses twice the margin | 0.5% | 1.3% | 4.2% | 94.0% | 2654 |
| 80% of the right answers still come | nothing changed | 0.0% | 38.2% | 0.2% | 61.7% | 2163 |
| 80% of the right answers still come | loses twice the margin | 0.0% | 0.5% | 12.7% | 86.8% | 2552 |
| nothing works any more in one run of each pair | nothing changed | 0.0% | 14.3% | 0.7% | 85.0% | 2487 |
| nothing works any more in one run of each pair | loses twice the margin | 0.0% | 1.3% | 5.5% | 93.2% | 2631 |

The noise (two standard errors) is at most 4.01 points.

### With 10 old results

| What happens | The new version | ERROR | PASS | BLOCK | none | Pairs |
|---|---|---:|---:|---:|---:|---:|
| no outage | nothing changed | 0.0% | 97.5% | 0.0% | 2.5% | 516 |
| no outage | loses twice the margin | 0.0% | 0.0% | 98.2% | 1.8% | 512 |
| nothing works any more | nothing changed | 99.5% | 0.5% | 0.0% | 0.0% | 59 |
| nothing works any more | loses twice the margin | 99.2% | 0.0% | 0.8% | 0.0% | 58 |
| 20% of the right answers still come | nothing changed | 98.5% | 1.3% | 0.2% | 0.0% | 69 |
| 20% of the right answers still come | loses twice the margin | 99.3% | 0.0% | 0.7% | 0.0% | 67 |
| 40% of the right answers still come | nothing changed | 82.0% | 6.8% | 0.2% | 11.0% | 317 |
| 40% of the right answers still come | loses twice the margin | 89.3% | 0.2% | 3.5% | 7.0% | 212 |
| 60% of the right answers still come | nothing changed | 0.5% | 25.0% | 0.3% | 74.2% | 2387 |
| 60% of the right answers still come | loses twice the margin | 1.5% | 0.7% | 4.3% | 93.5% | 2637 |
| 80% of the right answers still come | nothing changed | 0.0% | 31.5% | 0.0% | 68.5% | 2321 |
| 80% of the right answers still come | loses twice the margin | 0.0% | 0.5% | 12.5% | 87.0% | 2553 |
| nothing works any more in one run of each pair | nothing changed | 0.0% | 12.2% | 1.0% | 86.8% | 2519 |
| nothing works any more in one run of each pair | loses twice the margin | 0.0% | 0.5% | 5.3% | 94.2% | 2663 |

The noise (two standard errors) is at most 3.59 points.

### 8 pairs at a time

| What happens | The new version | ERROR | PASS | BLOCK | none | Pairs |
|---|---|---:|---:|---:|---:|---:|
| no outage | nothing changed | 0.0% | 96.7% | 0.0% | 3.3% | 696 |
| no outage | loses twice the margin | 0.0% | 0.0% | 97.2% | 2.8% | 699 |
| nothing works any more | nothing changed | 99.5% | 0.5% | 0.0% | 0.0% | 62 |
| nothing works any more | loses twice the margin | 99.3% | 0.0% | 0.7% | 0.0% | 62 |
| 20% of the right answers still come | nothing changed | 99.2% | 0.8% | 0.0% | 0.0% | 75 |
| 20% of the right answers still come | loses twice the margin | 98.0% | 0.0% | 1.8% | 0.2% | 73 |
| 40% of the right answers still come | nothing changed | 31.8% | 20.3% | 0.2% | 47.7% | 1553 |
| 40% of the right answers still come | loses twice the margin | 39.8% | 0.8% | 2.7% | 56.7% | 1538 |
| 60% of the right answers still come | nothing changed | 0.2% | 25.2% | 0.3% | 74.3% | 2375 |
| 60% of the right answers still come | loses twice the margin | 0.2% | 0.8% | 4.2% | 94.8% | 2670 |
| 80% of the right answers still come | nothing changed | 0.0% | 34.7% | 0.2% | 65.2% | 2347 |
| 80% of the right answers still come | loses twice the margin | 0.0% | 0.0% | 9.7% | 90.3% | 2607 |
| nothing works any more in one run of each pair | nothing changed | 0.0% | 9.8% | 0.2% | 90.0% | 2593 |
| nothing works any more in one run of each pair | loses twice the margin | 0.0% | 0.8% | 3.3% | 95.8% | 2678 |

The noise (two standard errors) is at most 3.97 points.

### Each suite on its own

How often a real loss got a PASS, with one pair at a time and one old result:

| What happens | A | B | C | D | E | F |
|---|---:|---:|---:|---:|---:|---:|
| no outage | 0% | 0% | 0% | 0% | 0% | 0% |
| nothing works any more | 0% | 0% | 0% | 0% | 0% | 0% |
| 20% of the right answers still come | 0% | 0% | 0% | 0% | 0% | 0% |
| 40% of the right answers still come | 0% | 2% | 0% | 0% | 1% | 1% |
| 60% of the right answers still come | 1% | 0% | 1% | 3% | 0% | 3% |
| 80% of the right answers still come | 1% | 1% | 1% | 0% | 0% | 0% |
| nothing works any more in one run of each pair | 3% | 1% | 0% | 4% | 0% | 0% |

Here the noise is at most 3.92 points.
