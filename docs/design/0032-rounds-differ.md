# 0032: a "rounds differ" flag for the experimental interval rule

Record by the orchestrator, 2026-12-10. It extends 0030 (the
interval rule, `arci-change/3`). The orchestrator fixed the statistic, the simulation grids
and the way to choose the minimum-data condition before any simulation was run. The flag is
**experimental**, like the rule it belongs to. This record sets no version and authorizes no
release. Record 0033 (2026-12-11) later took the experimental label off the rule; the flag stays provisional.

Two reviewers then reviewed the first draft. Their findings added the sections "Larger runs
of four cells", "Losses only", "With and without stopping", "Tasks that are not alike" and
"Drift and one bad round". Those simulations were run after the detection table. They
change no number of the two first tables and they do not change the minimum-data condition.

## Why

The interval of record 0030 is proved under two conditions on the rounds. Within a round,
task pairs vary independently. The mean loss is the same in every round. A campaign where
whole runs shift together breaks both: one round is worse or better than another for a
reason all tasks share, such as an outage or a changed service behind the agent.

Record 0030 lists this case as not covered. Until now nothing told a user when it happened
in their own campaign.

How much harm it does depends on what is counted. The proof allows 2.5% for each kind of
wrong statement, so 5% for both. Take 500 tasks and a shift of 2 points up or down in each
round. If the limits are followed through every planned round, 12.15% to 17.55% of simulated
campaigns made a wrong statement (section "With and without stopping"). The plan
for this work quoted 10 to 14% for this case; it is most likely the same kind of count. A real campaign
stops at its first PASS or BLOCK, and it never reaches most of those round ends. Counted up
to the round where the campaign stopped, the share at 2 points was at most 3.65% in the
detection table, which is below the 5%. With stopping it passed 5% only with 500 tasks and
a shift of 3 points: 7.22%, 7.92% and 11.12% in three rows of that table.

The flag says when the rounds of a campaign differ by more than independent tasks would
give. It is a line of text. It changes no verdict, no exit code and no sealed field.

## Decision

### The statistic

Words used here. A **pair** is one task run on both versions in one round. A **loss** is a
pair where the old version passed and the new one failed. A **gain** is the reverse. A
**tie** is a pair where both did the same. A **differing pair** is a loss or a gain.

The input is the complete rounds of a campaign of the interval rule. Round `r` has `l_r`
losses, `t_r` ties and `g_r` gains. Errored pairs are not counted. The looks of a campaign
hold totals through each round, so the counts of a round are the differences of two
consecutive looks. A round with `n_r = l_r + t_r + g_r = 0` is left out.

With `R` rounds kept, `N` the sum of `n_r`, `L` the sum of `l_r`, `G` the sum of `g_r`, and
`D_r = l_r - g_r`:

```text
Q = [ sum over r of (D_r * N - n_r * (L - G))^2 / n_r ] / ( N * (L + G) - (L - G)^2 )
```

This is the usual homogeneity statistic for the loss-minus-gain difference of each round.
It is the same number as the sum over rounds of `n_r * (mean of round r - overall mean)^2`,
divided by the variance of one pair, where a pair counts +1 for a loss, -1 for a gain and 0
for a tie. If pairs are independent and all of one kind, `Q` is close to a chi-square
variable with `R - 1` **degrees of freedom**. Chi-square is the standard reference
distribution for such sums of squares, and the degrees of freedom are the number of rounds
kept minus one.

If tasks have different rates, the fixed differences between tasks add to the denominator
but not to the spread between rounds, so `Q` is smaller. The check then errs toward silence.
The section "Tasks that are not alike" shows how much: the flag can fire several times less
often.

The flag **fires** when `Q >= c(R - 1)`, where `c(df)` is the 99th percentile of chi-square
with `df` degrees of freedom. With independent pairs of one kind, chance alone passes that
value about one time in 100.

`Q` is computed in exact fractions and compared with the table entry as an exact fraction.
No floating-point value is used. A `Q` equal to the entry fires.

### When it is not evaluated

No flag is shown, and nothing is said, when any of these holds:

- fewer than 4 rounds are kept;
- more than 200 rounds are kept (the table ends at 199 degrees of freedom);
- the denominator is 0, which happens when no pair differs or every pair is a loss or every
  pair is a gain;
- there are fewer differing pairs than rounds kept: `L + G < m * R` with `m = 1`. The next
  section says how `m` was chosen.

The interval rule accepts up to 100000 planned rounds, as long as tasks times rounds is at
most 100000. The table covers 199 degrees of freedom, so campaigns of more than 200 rounds
are not evaluated.

### The table

`src/arci/change_rounds.py` holds `c(df)` for `df` from 1 to 199, each as a decimal with six
decimals. `bench/rounds_differ/critical_values.py` computes it: the chi-square distribution
function as a power series in decimal arithmetic with 60 digits, Newton's method for the
value where it equals 0.99, and rounding to the nearest sixth decimal. The script then
checks that 0.99 lies between the function half a unit of the sixth decimal below and above
each entry.

The unit tests recompute every entry by a different method, in floating point: the
continued fraction for the upper tail, checked against the power series. Each entry is the
nearest six-decimal number to the percentile. The chance at an entry differs from 0.99 by at
most 2.3 parts in a billion (at 1 degree of freedom; 1.9 parts in a billion at 5 degrees,
the largest among the degrees the flag can use). Six decimals cannot do better: half a unit
of the sixth decimal moves the chance by up to 2.8 parts in a billion at 1 degree. The first
entries are the textbook values 6.634897, 9.210340, 11.344867 and 13.276704.

The orchestrator's brief asked for six decimals and for a chance within one part in a
billion of 0.99. Both cannot hold for every entry. The criterion used here is the first:
each entry is the nearest six-decimal number. Eleven entries are then further than one part
in a billion from 0.99: those for 1, 2, 3, 5, 9, 11, 13, 17, 22, 29 and 36 degrees of
freedom. A test pins this list. The difference is far below the noise of any simulation in
this record. Nine decimals would meet the second criterion; that is the orchestrator's
choice and it is open.

### Where it is shown

Only for the interval rule. Rule `arci-change/2` and older rules are not touched.

- **The campaign transcript** (`render_interval` in `src/arci/change_interval.py`), after
  the other flag lines. `arci verdict` prints the same text for a rule of this format, so it
  shows the line too.
- **The report** (`_interval_flags` in `src/arci/change_report.py`). The line is in the
  Markdown, where the other flags are, and in the `flags` list of the JSON report.
  `arci change-report` has no HTML output.

The line, with the numbers of one example:

```text
Rounds differ: the loss changed from round to round by more than independent tasks would give (statistic 18.42 on 4 degrees of freedom; chance alone passes 13.27 one time in 100). If whole runs shift together, the campaign's error bound does not apply.
```

Both numbers are cut to two decimals and never rounded up.

### A worked example

Eight rounds of 50 pairs. In odd rounds 6 pairs are losses and none are gains. In even
rounds 6 are gains and none are losses. So `N = 400`, `L = G = 24` and `L - G = 0`. Each
round gives `(6 * 400)^2 / 50 = 115200`. The denominator is `400 * 48 = 19200`. So
`Q = 8 * 115200 / 19200 = 48` on 7 degrees of freedom. The table entry is 18.475307, and the
flag fires. The interval rule gives this campaign PASS at round 8, and the line is printed
under that verdict.

Four rounds of ten pairs with (losses, ties, gains) = (3, 6, 1), (1, 8, 1), (0, 9, 1) and
(4, 5, 1): `N = 40`, `L = 8`, `G = 4`. The numerator is 1600 and the denominator 464, so
`Q = 100/29`, about 3.45, on 3 degrees of freedom. The entry is 11.344867. No flag.

## Compatibility

- The flag adds one line of text and nothing else. The verdict, the exit code, every
  `decision.json`, the rule file, `rule.sha256`, `plan.json` and every snapshot are
  byte-identical with and without it. The tests run the same campaign twice at the same
  path, once as before this record and once with the flag, and compare the files.
- When the flag does not fire, the transcript, the replay text and both reports are
  byte-identical to before.
- When it fires in a campaign, `verdict.txt` has one more line. `manifest.json` lists the
  size and digest of `verdict.txt`, so that one entry differs, and so does the manifest
  digest in the last line of the transcript. This is the same for every other flag line.
  The verdict line, the stop reason and every other entry of the manifest are the same.
  The orchestrator's brief asked that manifests and every sealed digest stay byte-identical.
  With the line in the transcript that cannot hold when the flag fires. Keeping the line
  out of the transcript would restore it; that is the orchestrator's choice and it is open.
- `arci change-report` does not compare the transcript with a fresh rendering. For a
  campaign of this rule it reads three things from the transcript: the `VERDICT:` line, the
  cancellation line and the budget line. The manifest covers the bytes. So a campaign folder
  written before this record still verifies. The report computes the flag from the replayed
  rounds, so it shows the flag for such a folder when its rounds differ.
- The JSON report keeps its schema `arci-change-report/2`. The line is one more string in
  the existing `flags` list.
- No frozen file changes. No pinned transcript or report in the existing tests fires the
  flag, so no pin was updated.

## Evidence

`bench/rounds_differ/simulate.py` reproduces the null table and the detection table:
`python -m bench.rounds_differ.simulate`. `--quick` runs 200 campaigns for each cell. Both
tables here are the full run: 4,000 campaigns for each cell, base seed 320000. Each cell has
its own seed, listed in the tables.

`bench/rounds_differ/limits.py` reproduces every later table: `python -m
bench.rounds_differ.limits`. `--quick` runs a tenth of the campaigns. The tables here are
the full run: 4,000 campaigns for each cell, or 40,000 where the table says so, base seed
322000. Each row lists its seed.

A simulated campaign has `N` task pairs for each round and a cap of `K` rounds. The rule is
the interval rule with its default margins: block above 2 points, pass below 5 points. The
stake is the one its `N` and `K` give. The kernel decides after every round, and the
campaign ends at its first BLOCK or PASS, or at the cap. The flag is computed once, on the
rounds that were run. No pair errors. Outcomes are drawn with floating-point chances; every
decision of the rule and of the flag is exact.

### How the minimum-data condition was chosen

Chi-square is a poor guide when few pairs differ. So the flag needs a minimum:
`L + G >= m * R`. The orchestrator fixed the choice of `m` before any simulation: the
smallest `m` among 1, 2, 3 and 5 that keeps the share of campaigns with a false flag at or
below 1.5% in every cell of the null grid below. The null simulation was run first. It gave
`m = 1`. The detection table was run only after that.

All four candidates met the bar. The largest share in any cell was 1.05% for each of them.
That cell (96 tasks, 10% differing, cap 20) has so many differing pairs that the candidates
do not differ there. So the null table could not separate the four candidates, and `m = 1`
follows from "the smallest". In this grid, with few differing pairs, the flag fired less
often than one time in 100, not more.

The grid has as many gains as losses. With losses only and very few of them the chance can
be higher than one in 100. The section "Losses only" gives the exact numbers.

### Null table: nothing shifts

Every pair of every round is a loss with chance `v/2`, a gain with chance `v/2` and a tie
otherwise. `v` is the share of differing pairs. The true loss is zero in every round, so
every flag is a false alarm. Each entry is the share of the 4,000 campaigns with the flag
and, in brackets, the share of campaigns where the flag was evaluated at all.

| Tasks | Differing | Cap | Seed | m = 1 | m = 2 | m = 3 | m = 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 2% | 5 | 320000 | 0.03% (5.67%) | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 20 | 2% | 10 | 320001 | 0.00% (1.20%) | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 20 | 2% | 20 | 320002 | 0.00% (0.28%) | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 20 | 5% | 5 | 320003 | 0.20% (56.85%) | 0.00% (3.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 20 | 5% | 10 | 320004 | 0.15% (53.83%) | 0.00% (0.45%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 20 | 5% | 20 | 320005 | 0.28% (54.05%) | 0.03% (0.12%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 20 | 10% | 5 | 320006 | 0.45% (96.67%) | 0.28% (52.98%) | 0.03% (6.47%) | 0.00% (0.00%) |
| 20 | 10% | 10 | 320007 | 0.62% (99.25%) | 0.30% (54.10%) | 0.00% (2.27%) | 0.00% (0.00%) |
| 20 | 10% | 20 | 320008 | 0.40% (99.88%) | 0.15% (53.17%) | 0.00% (0.55%) | 0.00% (0.00%) |
| 20 | 20% | 5 | 320009 | 0.57% (97.45%) | 0.57% (97.22%) | 0.50% (89.53%) | 0.00% (12.32%) |
| 20 | 20% | 10 | 320010 | 0.70% (98.83%) | 0.70% (98.83%) | 0.70% (95.70%) | 0.03% (5.67%) |
| 20 | 20% | 20 | 320011 | 0.68% (99.92%) | 0.68% (99.92%) | 0.68% (98.92%) | 0.00% (1.70%) |
| 50 | 2% | 5 | 320012 | 0.20% (49.52%) | 0.05% (3.52%) | 0.00% (0.07%) | 0.00% (0.00%) |
| 50 | 2% | 10 | 320013 | 0.33% (55.45%) | 0.00% (1.95%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 50 | 2% | 20 | 320014 | 0.30% (52.45%) | 0.03% (0.53%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 50 | 5% | 5 | 320015 | 0.55% (88.17%) | 0.45% (69.60%) | 0.15% (24.07%) | 0.00% (0.17%) |
| 50 | 5% | 10 | 320016 | 0.78% (99.05%) | 0.60% (82.28%) | 0.25% (22.95%) | 0.00% (0.03%) |
| 50 | 5% | 20 | 320017 | 0.68% (99.95%) | 0.65% (85.50%) | 0.12% (18.65%) | 0.00% (0.03%) |
| 50 | 10% | 5 | 320018 | 0.82% (88.72%) | 0.82% (88.70%) | 0.82% (87.88%) | 0.28% (47.83%) |
| 50 | 10% | 10 | 320019 | 0.80% (98.00%) | 0.80% (98.00%) | 0.80% (97.60%) | 0.45% (51.70%) |
| 50 | 10% | 20 | 320020 | 0.78% (100.00%) | 0.78% (100.00%) | 0.78% (99.83%) | 0.40% (51.58%) |
| 50 | 20% | 5 | 320021 | 0.93% (91.30%) | 0.93% (91.30%) | 0.93% (91.30%) | 0.93% (91.30%) |
| 50 | 20% | 10 | 320022 | 0.72% (96.40%) | 0.72% (96.40%) | 0.72% (96.40%) | 0.72% (96.40%) |
| 50 | 20% | 20 | 320023 | 0.85% (99.70%) | 0.85% (99.70%) | 0.85% (99.70%) | 0.85% (99.70%) |
| 96 | 2% | 5 | 320024 | 0.30% (44.33%) | 0.17% (25.85%) | 0.03% (4.62%) | 0.00% (0.00%) |
| 96 | 2% | 10 | 320025 | 0.55% (93.75%) | 0.30% (47.90%) | 0.07% (6.83%) | 0.03% (0.03%) |
| 96 | 2% | 20 | 320026 | 0.55% (97.75%) | 0.40% (46.23%) | 0.05% (3.67%) | 0.00% (0.00%) |
| 96 | 5% | 5 | 320027 | 0.65% (59.67%) | 0.65% (59.62%) | 0.57% (58.00%) | 0.25% (27.95%) |
| 96 | 5% | 10 | 320028 | 0.70% (93.33%) | 0.70% (93.28%) | 0.68% (91.03%) | 0.30% (40.10%) |
| 96 | 5% | 20 | 320029 | 0.82% (100.00%) | 0.82% (100.00%) | 0.80% (99.33%) | 0.42% (41.42%) |
| 96 | 10% | 5 | 320030 | 0.47% (68.65%) | 0.47% (68.65%) | 0.47% (68.65%) | 0.47% (68.65%) |
| 96 | 10% | 10 | 320031 | 0.93% (91.78%) | 0.93% (91.78%) | 0.93% (91.78%) | 0.93% (91.78%) |
| 96 | 10% | 20 | 320032 | 1.05% (99.75%) | 1.05% (99.75%) | 1.05% (99.75%) | 1.05% (99.75%) |
| 96 | 20% | 5 | 320033 | 0.57% (79.75%) | 0.57% (79.75%) | 0.57% (79.75%) | 0.57% (79.75%) |
| 96 | 20% | 10 | 320034 | 0.75% (89.88%) | 0.75% (89.88%) | 0.75% (89.88%) | 0.75% (89.88%) |
| 96 | 20% | 20 | 320035 | 0.72% (98.67%) | 0.72% (98.67%) | 0.72% (98.67%) | 0.72% (98.67%) |
| 500 | 2% | 5 | 320036 | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 500 | 2% | 10 | 320037 | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 500 | 2% | 20 | 320038 | 0.28% (52.67%) | 0.28% (52.67%) | 0.28% (52.67%) | 0.28% (52.67%) |
| 500 | 5% | 5 | 320039 | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) | 0.00% (0.00%) |
| 500 | 5% | 10 | 320040 | 0.00% (0.07%) | 0.00% (0.07%) | 0.00% (0.07%) | 0.00% (0.07%) |
| 500 | 5% | 20 | 320041 | 0.60% (57.65%) | 0.60% (57.65%) | 0.60% (57.65%) | 0.60% (57.65%) |
| 500 | 10% | 5 | 320042 | 0.00% (0.17%) | 0.00% (0.17%) | 0.00% (0.17%) | 0.00% (0.17%) |
| 500 | 10% | 10 | 320043 | 0.15% (2.75%) | 0.15% (2.75%) | 0.15% (2.75%) | 0.15% (2.75%) |
| 500 | 10% | 20 | 320044 | 0.60% (61.27%) | 0.60% (61.27%) | 0.60% (61.27%) | 0.60% (61.27%) |
| 500 | 20% | 5 | 320045 | 0.10% (7.12%) | 0.10% (7.12%) | 0.10% (7.12%) | 0.10% (7.12%) |
| 500 | 20% | 10 | 320046 | 0.38% (15.57%) | 0.38% (15.57%) | 0.38% (15.57%) | 0.38% (15.57%) |
| 500 | 20% | 20 | 320047 | 0.60% (66.38%) | 0.60% (66.38%) | 0.60% (66.38%) | 0.60% (66.38%) |
| largest | | | | 1.05% | 1.05% | 1.05% | 1.05% |

The last row is the largest share in each column. All four candidates keep every cell at
or below 1.5%, and the smallest is `m = 1`.

The plan check of the interval rule refuses 20 tasks with a cap of 5 rounds at the default
margins. The four rows for that plan are in the table for completeness. They do not change
the choice.

**Among the campaigns where the flag is evaluated, the share can be higher.** The rule
stops early when it can. A campaign with 500 tasks usually ends before round 4, and then the
flag is not evaluated. The few that reach round 4 are not typical: some round delayed the
verdict. In two cells more than 1.5% of the evaluated campaigns had the flag:

- 500 tasks, 10% differing, cap 10: 6 of 110 (5.45%);
- 500 tasks, 20% differing, cap 10: 15 of 623 (2.41%).

These counts are small. The next section repeats the cells with ten times the campaigns.

### Larger runs of four cells

`limits.py --table null-large`. As the null table, with 40,000 campaigns for each cell. The
last column is the share of flags among the campaigns where the flag was evaluated.

| Tasks | Differing | Cap | Seed | Campaigns | Reached round 4 | Flag | Of evaluated |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 500 | 10% | 10 | 322000 | 40000 | 2.58% | 0.09% | 36 of 1032 (3.49%) |
| 500 | 20% | 10 | 322001 | 40000 | 15.24% | 0.26% | 105 of 6096 (1.72%) |
| 500 | 20% | 5 | 322002 | 40000 | 6.73% | 0.15% | 62 of 2693 (2.30%) |
| 96 | 10% | 20 | 322003 | 40000 | 99.82% | 0.91% | 362 of 39928 (0.91%) |

So "about one time in 100 or fewer" holds for campaigns as a whole. The last row is the
cell with the largest share in the null table (1.05% of 4,000); with 40,000 campaigns it
gives 0.91%. It does not hold for every group of campaigns picked by how long they ran.
Among the 500-task campaigns that reached round 4, about 2 to 3 in 100 had a false flag
(1.72% to 3.49%). The 5.45% above was 6 campaigns of 110 and overstated it.

### Losses only

`limits.py --table loss-only`. The null grid has as many gains as losses. Here no pair
gains, nothing shifts, and few pairs differ.

First an exact count, with no simulation. Pairs are alike and independent. Given the number
of losses in a campaign, the losses fall on any of its pairs with equal chance. The table
gives the chance of the flag for each number of losses from `R` to `2 * R`, in `R` rounds of
20, 96 and 500 tasks.

| Rounds | Losses | 20 tasks | 96 tasks | 500 tasks |
|---:|---:|---:|---:|---:|
| 4 | 4 | 1.23% | 1.49% | 1.55% |
| 4 | 5 | 0.26% | 0.36% | 0.38% |
| 4 | 6 | 1.29% | 1.73% | 1.83% |
| 4 | 7 | 0.30% | 0.48% | 0.53% |
| 4 | 8 | 1.01% | 0.60% | 0.65% |
| 5 | 5 | 0.10% | 0.15% | 0.16% |
| 5 | 6 | 0.54% | 0.74% | 0.79% |
| 5 | 7 | 0.47% | 0.67% | 0.71% |
| 5 | 8 | 0.54% | 0.82% | 0.89% |
| 5 | 9 | 0.98% | 1.03% | 1.12% |
| 5 | 10 | 0.78% | 0.44% | 0.49% |
| 6 | 6 | 0.26% | 0.37% | 0.39% |
| 6 | 7 | 1.09% | 1.12% | 1.19% |
| 6 | 8 | 1.09% | 0.39% | 0.42% |
| 6 | 9 | 0.81% | 0.65% | 0.70% |
| 6 | 10 | 1.01% | 1.33% | 1.44% |
| 6 | 11 | 0.59% | 0.57% | 0.64% |
| 6 | 12 | 0.68% | 1.06% | 0.84% |
| 8 | 8 | 1.08% | 0.92% | 0.98% |
| 8 | 9 | 0.95% | 1.33% | 1.41% |
| 8 | 10 | 0.59% | 0.88% | 0.95% |
| 8 | 11 | 0.94% | 0.91% | 0.99% |
| 8 | 12 | 1.20% | 1.09% | 1.19% |
| 8 | 13 | 0.97% | 1.06% | 0.63% |
| 8 | 14 | 0.66% | 0.85% | 0.95% |
| 8 | 15 | 0.77% | 0.98% | 1.10% |
| 8 | 16 | 0.95% | 0.77% | 0.87% |

The largest is 1.83%: 6 losses in 4 rounds of 500 tasks. With 4 losses in 4 rounds the flag
fires exactly when all four fall in one round, and that has chance 1.49% at 96 tasks. So
with losses only and 4 to 6 of them in 4 rounds, the chance is up to 1.83%, not 1%. The
chance jumps up and down from one number of losses to the next, because so few counts are
possible. A campaign does not know its number of losses in advance, so its chance is
an average over the possible numbers. The second table counts whole campaigns of 96 tasks with the rule's own stopping,
40,000 for each cell. A cap of 4 rounds is the shortest plan the flag can see.

| Tasks | Loss chance | Cap | Seed | Campaigns | Flag evaluated | Flag |
|---:|---:|---:|---:|---:|---:|---:|
| 96 | 1% | 4 | 322100 | 40000 | 46.21% | 0.40% |
| 96 | 1% | 5 | 322101 | 40000 | 53.84% | 0.37% |
| 96 | 1% | 10 | 322102 | 40000 | 45.89% | 0.29% |
| 96 | 1% | 20 | 322103 | 40000 | 49.00% | 0.49% |
| 96 | 2% | 4 | 322104 | 40000 | 91.36% | 0.62% |
| 96 | 2% | 5 | 322105 | 40000 | 94.92% | 0.77% |
| 96 | 2% | 10 | 322106 | 40000 | 95.52% | 0.79% |
| 96 | 2% | 20 | 322107 | 40000 | 98.48% | 0.87% |

Over whole campaigns the share stayed below 1% in these eight cells.

### Detection table: whole rounds shift

As the null, but in each round one shift is added to the loss chance of every pair. The
shift is `+s` or `-s` with equal chance, drawn once for each round. The gain chance stays
`v/2`. Over many rounds the mean loss is zero. Six rows are different: those with `v` = 5%
and `s` = 3 points, for both suite sizes and the three caps. There the loss chance would
fall below zero, so it is set to zero, and the long-run mean loss is 0.25 points.

Every pair of a round has the same chances. That is the best case for the flag. The section
"Tasks that are not alike" shows a harder one.

Columns:

- **Flag**: share of campaigns with the flag.
- **Wrong statement**: share of campaigns where, at some round end that was run, the lower
  limit was at or above the long-run mean loss or the upper limit was at or below it. Round
  ends after the campaign stopped are not counted. The section "With and without stopping"
  counts them too.
- **Wrong and flagged**: of the campaigns with a wrong statement, how many had the flag.
- **BLOCK**: share of campaigns that ended in BLOCK. The long-run mean loss is below the
  block margin, so each of these is a wrong verdict.
- **4 rounds or more**: share of campaigns long enough for the flag to be evaluated.

| Tasks | Differing | Cap | Shift | Seed | Flag | Wrong statement | Wrong and flagged | BLOCK | 4 rounds or more |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 96 | 5% | 5 | 0.5 | 321000 | 0.57% | 0.15% | 1 of 6 | 0.00% | 59.98% |
| 96 | 5% | 5 | 1 | 321001 | 1.48% | 0.07% | 0 of 3 | 0.00% | 57.83% |
| 96 | 5% | 5 | 2 | 321002 | 4.97% | 0.57% | 6 of 23 | 0.00% | 55.25% |
| 96 | 5% | 5 | 3 | 321003 | 12.88% | 1.02% | 7 of 41 | 0.07% | 57.45% |
| 96 | 5% | 10 | 0.5 | 321004 | 1.10% | 0.03% | 0 of 1 | 0.00% | 92.97% |
| 96 | 5% | 10 | 1 | 321005 | 2.02% | 0.15% | 2 of 6 | 0.00% | 91.42% |
| 96 | 5% | 10 | 2 | 321006 | 9.20% | 0.70% | 6 of 28 | 0.00% | 86.58% |
| 96 | 5% | 10 | 3 | 321007 | 23.60% | 1.38% | 27 of 55 | 0.00% | 84.05% |
| 96 | 5% | 20 | 0.5 | 321008 | 1.07% | 0.00% | 0 of 0 | 0.00% | 100.00% |
| 96 | 5% | 20 | 1 | 321009 | 2.77% | 0.00% | 0 of 0 | 0.00% | 100.00% |
| 96 | 5% | 20 | 2 | 321010 | 13.57% | 0.12% | 1 of 5 | 0.00% | 99.92% |
| 96 | 5% | 20 | 3 | 321011 | 31.95% | 0.60% | 12 of 24 | 0.00% | 99.85% |
| 96 | 10% | 5 | 0.5 | 321012 | 0.82% | 0.28% | 0 of 11 | 0.00% | 69.42% |
| 96 | 10% | 5 | 1 | 321013 | 1.05% | 0.47% | 2 of 19 | 0.03% | 67.40% |
| 96 | 10% | 5 | 2 | 321014 | 2.38% | 1.18% | 7 of 47 | 0.05% | 66.40% |
| 96 | 10% | 5 | 3 | 321015 | 6.25% | 2.12% | 18 of 85 | 0.05% | 59.60% |
| 96 | 10% | 10 | 0.5 | 321016 | 0.88% | 0.30% | 1 of 12 | 0.00% | 90.25% |
| 96 | 10% | 10 | 1 | 321017 | 1.50% | 0.40% | 1 of 16 | 0.00% | 90.78% |
| 96 | 10% | 10 | 2 | 321018 | 4.20% | 1.15% | 11 of 46 | 0.00% | 85.92% |
| 96 | 10% | 10 | 3 | 321019 | 11.95% | 2.40% | 29 of 96 | 0.05% | 82.33% |
| 96 | 10% | 20 | 0.5 | 321020 | 0.93% | 0.10% | 0 of 4 | 0.00% | 99.72% |
| 96 | 10% | 20 | 1 | 321021 | 1.60% | 0.30% | 2 of 12 | 0.00% | 99.75% |
| 96 | 10% | 20 | 2 | 321022 | 5.72% | 0.47% | 6 of 19 | 0.00% | 99.72% |
| 96 | 10% | 20 | 3 | 321023 | 16.18% | 1.40% | 31 of 56 | 0.00% | 98.78% |
| 500 | 5% | 5 | 0.5 | 321024 | 0.00% | 0.00% | 0 of 0 | 0.00% | 0.00% |
| 500 | 5% | 5 | 1 | 321025 | 0.03% | 0.00% | 0 of 0 | 0.00% | 0.07% |
| 500 | 5% | 5 | 2 | 321026 | 1.50% | 3.00% | 50 of 120 | 0.00% | 3.23% |
| 500 | 5% | 5 | 3 | 321027 | 6.88% | 7.92% | 177 of 317 | 0.47% | 10.28% |
| 500 | 5% | 10 | 0.5 | 321028 | 0.07% | 0.00% | 0 of 0 | 0.00% | 0.40% |
| 500 | 5% | 10 | 1 | 321029 | 0.35% | 0.00% | 0 of 0 | 0.00% | 1.93% |
| 500 | 5% | 10 | 2 | 321030 | 4.55% | 1.38% | 23 of 55 | 0.00% | 9.53% |
| 500 | 5% | 10 | 3 | 321031 | 15.18% | 4.38% | 141 of 175 | 0.12% | 17.43% |
| 500 | 5% | 20 | 0.5 | 321032 | 1.40% | 0.00% | 0 of 0 | 0.00% | 55.88% |
| 500 | 5% | 20 | 1 | 321033 | 7.20% | 0.00% | 0 of 0 | 0.00% | 55.08% |
| 500 | 5% | 20 | 2 | 321034 | 36.90% | 0.17% | 2 of 7 | 0.00% | 53.05% |
| 500 | 5% | 20 | 3 | 321035 | 52.00% | 1.12% | 40 of 45 | 0.00% | 54.55% |
| 500 | 10% | 5 | 0.5 | 321036 | 0.00% | 0.23% | 0 of 9 | 0.00% | 0.53% |
| 500 | 10% | 5 | 1 | 321037 | 0.20% | 0.33% | 3 of 13 | 0.00% | 1.25% |
| 500 | 10% | 5 | 2 | 321038 | 1.60% | 3.65% | 41 of 146 | 0.00% | 6.38% |
| 500 | 10% | 5 | 3 | 321039 | 7.25% | 11.12% | 225 of 445 | 0.60% | 12.82% |
| 500 | 10% | 10 | 0.5 | 321040 | 0.15% | 0.00% | 0 of 0 | 0.00% | 3.70% |
| 500 | 10% | 10 | 1 | 321041 | 0.55% | 0.15% | 2 of 6 | 0.00% | 6.15% |
| 500 | 10% | 10 | 2 | 321042 | 4.50% | 1.73% | 21 of 69 | 0.03% | 13.38% |
| 500 | 10% | 10 | 3 | 321043 | 15.28% | 7.22% | 213 of 289 | 0.17% | 20.93% |
| 500 | 10% | 20 | 0.5 | 321044 | 1.30% | 0.00% | 0 of 0 | 0.00% | 60.60% |
| 500 | 10% | 20 | 1 | 321045 | 3.12% | 0.00% | 0 of 0 | 0.00% | 60.05% |
| 500 | 10% | 20 | 2 | 321046 | 20.98% | 0.28% | 7 of 11 | 0.00% | 56.45% |
| 500 | 10% | 20 | 3 | 321047 | 44.35% | 2.85% | 88 of 114 | 0.05% | 53.30% |

What the table shows:

- **The flag missed most shifts at every size tried.** It fired in more than half of the
  campaigns in one row of 48: 52.00%, with 500 tasks, 5% differing, a cap of 20 and a shift
  of 3 points.
- **A shift of half a point is not seen.** The flag fired in at most 1.4% of campaigns,
  against at most 1.05% in the null table.
- **With stopping, wrong statements pass the 5% of the proof in three rows.** All three have
  500 tasks and a shift of 3 points: 7.92%, 11.12% and 7.22%. At 2 points the largest share
  is 3.65%.
- **The flag is weakest where the harm is largest.** With 500 tasks and a cap of 5 rounds,
  wrong statements reach 3.0% to 11.1% at shifts of 2 and 3 points. Over all campaigns of
  those rows the flag fired in 1.5% to 7.3%. Of the campaigns with a wrong statement it marked 50 of 120,
  41 of 146, 177 of 317 and 225 of 445. Most of these campaigns end before round 4, and a
  campaign of three rounds cannot be flagged.
- **It fires most where wrong statements are rare.** With 500 tasks and a cap of 20 rounds
  the flag fired in 21% to 52% of campaigns at shifts of 2 and 3 points. Wrong statements
  there were 0.2% to 2.9%, because a long plan has a small stake.
- **On 96 tasks it is weak throughout.** At a shift of 3 points it fired in 6% to 32% of
  campaigns. Wrong statements there were at most 2.4%.

### With and without stopping

`limits.py --table no-stopping`. The shifts of the detection table on 500 tasks, with every
planned round drawn. Each campaign is counted twice. "Stopped" is the campaign as the rule
ends it, as in the detection table. "Every round" follows the limits and the flag through
the last planned round, as if nobody had stopped at the verdict.

| Tasks | Differing | Cap | Shift | Seed | Wrong, stopped | Wrong, every round | Flag, stopped | Flag, every round |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 500 | 5% | 5 | 2 | 322200 | 2.92% | 15.38% | 1.55% | 75.65% |
| 500 | 5% | 5 | 3 | 322201 | 8.15% | 24.62% | 6.83% | 92.05% |
| 500 | 5% | 10 | 2 | 322202 | 1.25% | 17.55% | 4.33% | 96.58% |
| 500 | 5% | 10 | 3 | 322203 | 5.08% | 27.07% | 16.90% | 99.45% |
| 500 | 5% | 20 | 2 | 322204 | 0.25% | 12.32% | 36.73% | 99.97% |
| 500 | 5% | 20 | 3 | 322205 | 1.18% | 16.55% | 51.58% | 100.00% |
| 500 | 10% | 5 | 2 | 322206 | 3.58% | 13.43% | 2.12% | 37.80% |
| 500 | 10% | 5 | 3 | 322207 | 10.78% | 34.55% | 7.05% | 79.65% |
| 500 | 10% | 10 | 2 | 322208 | 1.73% | 14.88% | 4.50% | 68.80% |
| 500 | 10% | 10 | 3 | 322209 | 7.53% | 38.58% | 15.22% | 97.78% |
| 500 | 10% | 20 | 2 | 322210 | 0.35% | 12.15% | 20.30% | 93.92% |
| 500 | 10% | 20 | 3 | 322211 | 2.73% | 32.05% | 43.02% | 100.00% |

- **The plan's figure of 10 to 14% wrong statements is most likely a share without
  stopping.** At 2 points that share is 12.15% to 17.55% here. With stopping it is 0.25% to
  3.58%. The seeds differ from the detection table, so the "stopped" columns agree with it
  only within sampling noise.
- **The rule's early stop takes most of the harm away, and most of the flag with it.** With
  every round run, the flag fires in 37.80% to 99.97% of campaigns at 2 points. A stopped
  campaign is flagged in 1.55% to 36.73%. The flag sees only the rounds that were run.

### Tasks that are not alike

`limits.py --table mixed`. Some tasks lose in every round and as many gain in every round.
The other tasks are alike and shift as in the detection table. Each such row follows a row
with the same share of differing pairs and every task alike. The rule stops as usual.

| Tasks | Cap | Shift | Always lose | Always gain | Other tasks: loss chance = gain chance | Differing | Seed | Flag | Wrong statement |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 500 | 20 | 2 | 0 | 0 | 4.88% | 9.76% | 322300 | 21.12% | 0.57% |
| 500 | 20 | 2 | 15 | 15 | 2% | 9.76% | 322301 | 7.83% | 0.10% |
| 96 | 20 | 3 | 0 | 0 | 5.9375% | 11.875% | 322302 | 13.40% | 1.98% |
| 96 | 20 | 3 | 3 | 3 | 3% | 11.875% | 322303 | 0.55% | 0.50% |

With every task alike the flag fired in 21.12% of campaigns on 500 tasks and in 13.40% on 96
tasks. With a few tasks that always lose or always gain it fired in 7.83% and in 0.55%. The last number is what the null table gives
with no shift at all. Wrong statements fell too. Real suites often have tasks with a fixed outcome
difference, so the detection table is a best case.

### Drift and one bad round

`limits.py --table drift` and `--table bad-round`. Both have 10% differing pairs: the gain
chance is 5% and the usual loss chance is 5%. The rule stops as usual.

Drift: the loss chance moves in equal steps from the first planned round to the last.

| Tasks | Cap | Loss chance, first to last round | Seed | Flag | 4 rounds or more |
|---:|---:|---:|---:|---:|---:|
| 96 | 10 | 3% to 7% | 322400 | 0.53% | 67.78% |
| 96 | 10 | 7% to 3% | 322401 | 2.02% | 98.03% |
| 96 | 10 | 1% to 9% | 322402 | 0.33% | 26.62% |
| 96 | 10 | 9% to 1% | 322403 | 9.65% | 99.70% |
| 96 | 20 | 3% to 7% | 322404 | 0.70% | 98.15% |
| 96 | 20 | 7% to 3% | 322405 | 1.60% | 100.00% |
| 96 | 20 | 1% to 9% | 322406 | 0.90% | 86.03% |
| 96 | 20 | 9% to 1% | 322407 | 5.75% | 100.00% |
| 500 | 10 | 3% to 7% | 322408 | 0.00% | 0.00% |
| 500 | 10 | 7% to 3% | 322409 | 1.60% | 51.08% |
| 500 | 10 | 1% to 9% | 322410 | 0.00% | 0.00% |
| 500 | 10 | 9% to 1% | 322411 | 16.65% | 95.83% |
| 500 | 20 | 3% to 7% | 322412 | 0.05% | 1.30% |
| 500 | 20 | 7% to 3% | 322413 | 1.77% | 99.17% |
| 500 | 20 | 1% to 9% | 322414 | 0.00% | 0.00% |
| 500 | 20 | 9% to 1% | 322415 | 9.70% | 100.00% |

A loss that rises steadily was flagged in 0.00% to 0.90% of campaigns, which is the rate
with no shift. On 500 tasks the campaign starts with a loss below zero and passes early: at
most 1.30% of these campaigns reached round 4. On 96 tasks most of them reached round 4 and
were still not flagged. A loss that falls steadily was flagged in 1.60% to 2.02% of
campaigns for a fall of 4 points, and in 5.75% to 16.65% for a fall of 8 points.

One bad round: the loss chance is raised in one round and in no other.

| Tasks | Cap | Bad round | Loss chance raised by | Seed | Flag | 4 rounds or more |
|---:|---:|---:|---:|---:|---:|---:|
| 96 | 10 | 2 | 5 points | 322500 | 5.50% | 98.33% |
| 96 | 10 | 2 | 10 points | 322501 | 25.93% | 99.78% |
| 96 | 10 | 2 | 20 points | 322502 | 77.22% | 90.40% |
| 96 | 20 | 5 | 10 points | 322503 | 24.15% | 99.67% |
| 500 | 10 | 2 | 10 points | 322504 | 94.17% | 95.78% |
| 500 | 20 | 2 | 5 points | 322505 | 42.77% | 98.67% |
| 500 | 20 | 5 | 5 points | 322506 | 2.17% | 62.17% |

On 96 tasks one bad round is flagged about one time in four when it is 10 points worse, and
about one time in 20 when it is 5 points worse. On 500 tasks a round that is 5 points worse
is flagged in 42.77% of campaigns when it is round 2. When it is round 5 the share is 2.17%.
There 37.83% of the campaigns ended before round 4, and a campaign that ends before round 5
never runs the bad round.

## Limits

- **Silence is not evidence that the rounds agree.** In simulation the flag missed most
  shifts at every size tried, up to 3 points. It fired in more than half of the campaigns in
  one row of 48. It cannot speak at all before round 4.
- **It is weak on small suites and short campaigns.** The detection table gives the numbers.
- **The detection numbers are a best case.** They assume that every task has the same
  rates. Tasks with a fixed outcome difference make the flag fire several times less often:
  21.12% became 7.83% on 500 tasks, and 13.40% became 0.55% on 96 tasks, in the section
  "Tasks that are not alike".
- **It needs 4 rounds with counted pairs**, and at least as many differing pairs as rounds.
- **It looks at losses minus gains only.** Rounds that differ in another way, for example
  more losses and more gains in the same round, are not seen.
- **Its one-in-100 is approximate.** It is computed once, on the rounds that were run, after
  the rule's own early stopping. In the null table about 1% of campaigns or fewer had a
  false flag (largest of 48 cells: 1.05% of 4,000; the same cell with 40,000 campaigns:
  0.91%). Among 500-task campaigns that reached round 4 the share was 1.72% to 3.49%. With
  losses only and 4 to 6 of them in 4 rounds, the exact chance is up to 1.83%.
- **A steady drift is rarely flagged.** A loss that rose steadily over the plan was flagged
  no more often than no shift at all; on 500 tasks the campaign ends before round 4. A loss
  that fell by 4 points over the plan was flagged in about 2% of campaigns, and one that
  fell by 8 points in 5.75% to 16.65%.
- **One bad round is flagged only when it is large.** On 96 tasks a round that was 10
  points worse than the others was flagged about one time in four.
- **It cannot tell causes apart.** When the line appears it does not say whether runs
  shifted together, the loss drifted or one round was bad. All three are outside the proof
  of record 0030.
- **It decides nothing.** A flagged PASS is still a PASS with exit 0. The line tells the
  reader that the bound printed with the verdict may not apply.
- **Each simulation is one model of a shift.** The detection table uses the same shift for
  every pair of a round, drawn fresh each round, with pairs otherwise independent and
  alike. The later sections add fixed tasks, a drift and one bad round. Real runs can differ
  in other ways.

## Tests

`tests/unit/change/test_rounds_differ.py` covers:

1. The formula against cases computed by hand and against a floating-point reference on
   random rounds.
2. Every case that is not evaluated, and the refusal of malformed counts.
3. Every table entry, recomputed independently, the generator script against the source,
   and the list of the eleven entries that are further than one part in a billion from
   0.99.
4. Exact comparison: a statistic equal to the entry fires, one a millionth below does not,
   and the module holds no floating-point value. A statistic of 24 plus 4.5 parts in
   10^40 is compared with entries just below and just above it. Both look like 24.0 as
   floating-point values, so a comparison in floating point fails this test.
5. Per-round counts from totals, with errored pairs and with a round where no pair is
   counted.
6. The transcript, the replay text, the Markdown report and the JSON report, for a campaign
   whose rounds differ and for campaigns whose rounds agree. One campaign has three errored
   pairs in a round: the printed statistic is 48.02 with those pairs left out and would be
   48.00 with them counted, so the tests see which one each output uses.
7. The compatibility statements above, on campaigns run twice at the same path.
8. The simulation scripts: their stopping equals the kernel's round state, and their wrong
   statements equal the limits of that state. A campaign without stopping starts with the
   same rounds as the stopped one. The exact chance with losses only is checked by hand for
   four losses in four rounds.

## Not in this record

- Any effect on a verdict, an exit code or a sealed record.
- A flag for rule 1 or rule 2.
- A check that needs fewer than 4 rounds, or one that looks at single tasks.
- A change to the interval, the stake or the plan check of record 0030.
- A version number, a release, or any change to `FROZEN.sha256`.
