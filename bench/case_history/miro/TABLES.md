# Whole launches of another project

`python -m bench.case_history.miro.report` prints this page.

8 versions of miro-mcp-server with 106 cases and 40 rounds. [The plan](PLAN.md) says what was run,
what is counted and how we read it.

In 37% of the answers the model used no tool, and these are 82% of all fails. When it used one, it
was the right one in 87%. The caller that we copied forces the model to pick a tool, and we did not.
In the first trial run it had to, and 91% of its answers were right. So the losses here mostly show
how often it used a tool at all. They are not a grade for the project: the model gets the tools
without their parameters, and only its first answer counts. We did not keep the texts of the
answers, so we do not know why it used no tool.

## How we read it

1. **Is it safe?** Yes, for launches like these, which hardly went up or down as a whole. The
highest mean of a wrong verdict of the case-history rule is 1.47%, drawn as rounds and drawn apart.
In blocks it is 0.72%. We could not see good and bad times that last. In these launches, 5 rounds in
a row vary 28% less than 5 single ones. So a low number in blocks does not show that the rule is
safe if such times last.
2. **Does it help?** Yes. 2 points away from the loss, drawn as rounds, the right verdict came in
85.3% of the campaigns, and with the standard rule in 36.4%. The lead is smallest without `813af75`,
with 46.1 points. The highest mean of a wrong verdict is 1.41%, and 0.58% with the standard rule.
For the real changes that can be played here (B, C, D), the lead is 33.7 points, and 5.2 points if
the margin is 3 points away. The lead is there only if the loss is close to the margin. 10 points
away, the case-history rule needed 13.1 launches on average and the standard rule 5.2.
3. **Did we test what we wanted?** No. We could not see that launches go up and down as a whole
here. So it is still open what the rule does if they do. The shares of the shuffles that are at
least as extreme as the real launches: 0.1467 (as a whole), 0.0490 (shared), 0.7948 (lasting),
0.0546 (shared, with more shuffles). With the planned 10,000 shuffles, the shared test is on the
other side of its limit of 5%. 1,000,000 shuffles are more exact, so they count. We added them after
we had seen the first number.

## 1. Right verdicts

| Drawn | The margin is | Pairs | Standard, 40 rounds | Case history, 40 rounds | Case history, 40 rounds, no waiting |
|---|---|---:|---:|---:|---:|
| rounds | 2 points from the loss | 23 | 36.4% (65.8) | 85.3% (55.7) | 90.8% (52.7) |
| rounds | 2 points above it, so PASS is right | 22 | 27.5% (68.9) | 86.5% (55.0) | 91.2% (52.7) |
| rounds | 2 points below it, so BLOCK is right | 17 | 40.1% (64.7) | 81.4% (57.8) | 89.2% (53.2) |
| rounds | 3 points from the loss | 23 | 75.4% (42.5) | 98.9% (37.1) | 99.7% (34.0) |
| rounds | 3 points above it, so PASS is right | 22 | 61.8% (48.4) | 98.9% (36.6) | 99.7% (34.0) |
| rounds | 3 points below it, so BLOCK is right | 17 | 85.1% (39.8) | 98.5% (39.1) | 99.6% (34.6) |
| rounds | 4 points from the loss | 23 | 93.4% (24.9) | 100.0% (25.6) | 100.0% (22.3) |
| rounds | 4 points above it, so PASS is right | 21 | 85.8% (30.2) | 100.0% (25.6) | 100.0% (22.9) |
| rounds | 4 points below it, so BLOCK is right | 17 | 99.7% (21.6) | 99.9% (26.9) | 100.0% (22.6) |
| rounds | 10 points from the loss | 27 | 100.0% (5.2) | 100.0% (13.1) | 100.0% (5.9) |
| rounds | 10 points above it, so PASS is right | 16 | 100.0% (5.0) | 100.0% (13.1) | 100.0% (5.5) |
| rounds | 10 points below it, so BLOCK is right | 16 | 100.0% (5.5) | 100.0% (13.1) | 100.0% (6.2) |
| apart | 2 points from the loss | 23 | 35.9% (65.5) | 83.0% (56.3) | 89.4% (52.3) |
| apart | 2 points above it, so PASS is right | 22 | 27.9% (68.4) | 84.3% (55.9) | 90.0% (52.2) |
| apart | 2 points below it, so BLOCK is right | 17 | 39.6% (64.3) | 78.8% (57.9) | 87.1% (52.8) |
| apart | 3 points from the loss | 23 | 75.9% (42.0) | 98.5% (37.3) | 99.7% (33.5) |
| apart | 3 points above it, so PASS is right | 22 | 60.7% (48.9) | 98.8% (37.3) | 99.7% (34.1) |
| apart | 3 points below it, so BLOCK is right | 17 | 87.5% (37.9) | 97.9% (38.5) | 99.5% (33.5) |
| apart | 4 points from the loss | 23 | 93.4% (24.7) | 100.0% (26.0) | 100.0% (22.4) |
| apart | 4 points above it, so PASS is right | 21 | 86.0% (29.8) | 100.0% (25.9) | 100.0% (22.8) |
| apart | 4 points below it, so BLOCK is right | 17 | 99.5% (21.6) | 99.9% (27.0) | 100.0% (22.7) |
| apart | 10 points from the loss | 27 | 100.0% (5.2) | 100.0% (13.1) | 100.0% (5.8) |
| apart | 10 points above it, so PASS is right | 16 | 100.0% (4.9) | 100.0% (13.1) | 100.0% (5.6) |
| apart | 10 points below it, so BLOCK is right | 16 | 100.0% (5.5) | 100.0% (13.2) | 100.0% (6.2) |

The launches on average are in brackets. Each setting was played 100 times. The noise (two standard
errors) is at most 2.3 points and 1.1 launches.

## 2. Wrong verdicts, with the margin at the recorded loss

| Drawn | Rule | Pairs | Wrong PASS | Highest | Wrong BLOCK | Highest |
|---|---|---:|---:|---:|---:|---:|
| rounds | Standard, 40 rounds | 19 | 0.29% | 1.2% (7f5dc25 and 1aa8b05) | 0.58% | 2.8% (7f5dc25 and 7fccc56) |
| rounds | Case history, 40 rounds | 19 | 1.34% | 2.2% (d806f12 and 1aa8b05) | 1.41% | 2.5% (d806f12 and 813af75) |
| rounds | Case history, 40 rounds, no waiting | 19 | 1.78% | 4.2% (7f5dc25 and 7fccc56) | 2.00% | 6.2% (7f5dc25 and 7fccc56) |
| apart | Standard, 40 rounds | 19 | 0.47% | 3.0% (813af75 and 7fccc56) | 0.50% | 1.5% (813af75 and 7fccc56) |
| apart | Case history, 40 rounds | 19 | 1.25% | 3.0% (d806f12 and 1aa8b05) | 1.47% | 2.5% (9cabead and 813af75) |
| apart | Case history, 40 rounds, no waiting | 19 | 1.96% | 5.2% (d806f12 and 1aa8b05) | 2.21% | 4.2% (813af75 and 7fccc56) |
| blocks | Standard, 40 rounds | 19 | 0.00% | 0.0% | 0.04% | 0.2% (9cabead and 813af75) |
| blocks | Case history, 40 rounds | 19 | 0.43% | 2.5% (1aa8b05 and 813af75) | 0.72% | 3.8% (1aa8b05 and 813af75) |
| blocks | Case history, 40 rounds, no waiting | 19 | 0.54% | 3.0% (1aa8b05 and 813af75) | 0.80% | 4.2% (9cabead and 813af75) |

Each row was played 400 times. The noise (two standard errors) of a mean is at most 0.34 points. A
single row at the limit of 2.5% has about 1.6 points, so with other draws another pair can be the
highest one.

## 3. The real changes

| Change | Old | New | Right with the old one | With the new one | Loss | 95% interval |
|---|---|---|---:|---:|---:|---:|
| A | `3d33e09` | `d806f12` | 25.3% | 64.9% | -39.6 points | -40.4 to -38.7 |
| B | `731acbb` | `9cabead` | 62.6% | 62.6% | 0.0 points | -1.0 to 1.0 |
| C | `7f5dc25` | `1aa8b05` | 63.0% | 70.2% | -7.2 points | -8.4 to -6.0 |
| D | `813af75` | `7fccc56` | 48.1% | 38.5% | 9.6 points | 8.2 to 11.0 |

## 4. In their real order

| Margin | Rule | Rows | PASS | BLOCK | No verdict | Launches on average |
|---:|---|---:|---:|---:|---:|---:|
| 5 points | Standard, 40 rounds | 56 | 34 | 21 | 1 | 9.6 |
| 5 points | Case history, 40 rounds | 56 | 34 | 21 | 1 | 18.0 |
| 10 points | Standard, 40 rounds | 56 | 37 | 17 | 2 | 8.9 |
| 10 points | Case history, 40 rounds | 56 | 38 | 17 | 1 | 16.6 |

| Margin | Rule | Campaigns | The other half agrees | It does not | No verdict |
|---:|---|---:|---:|---:|---:|
| 5 points | Standard, 20 rounds | 112 | 106 | 0 | 6 |
| 5 points | Case history, 20 rounds | 112 | 110 | 0 | 2 |
| 10 points | Standard, 20 rounds | 112 | 105 | 0 | 7 |
| 10 points | Case history, 20 rounds | 112 | 110 | 0 | 2 |

## 5. Do launches go up and down as a whole?

| Version | Right on average | Lowest launch | Highest | Always right | Never | Changing | Spread | Never came | Without a tool |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `3d33e09` | 25.3% | 21.7% | 31.1% | 12 | 51 | 43 | 0.84 | 0 | 2816 |
| `d806f12` | 64.9% | 60.4% | 67.9% | 55 | 21 | 30 | 1.04 | 0 | 1118 |
| `731acbb` | 62.6% | 56.6% | 67.0% | 40 | 16 | 50 | 0.95 | 0 | 1233 |
| `9cabead` | 62.6% | 58.5% | 67.9% | 43 | 18 | 45 | 0.85 | 0 | 1166 |
| `7f5dc25` | 63.0% | 57.5% | 67.9% | 42 | 14 | 50 | 1.03 | 0 | 1176 |
| `1aa8b05` | 70.2% | 64.2% | 75.5% | 51 | 13 | 42 | 1.24 | 0 | 862 |
| `813af75` | 48.1% | 38.7% | 55.7% | 25 | 24 | 57 | 1.11 | 0 | 1908 |
| `7fccc56` | 38.5% | 31.1% | 44.3% | 13 | 32 | 61 | 1.15 | 0 | 2380 |

Always right, never right and changing are numbers of cases. The last two columns are numbers of
answers, and both count as fails.
A spread of 1 is what cases on their own would give. A higher number means that cases of a launch go
right or wrong together.

## The two trial runs

| Version | Right on average | Lowest launch | Highest | Always right | Never | Changing | Spread |
|---|---:|---:|---:|---:|---:|---:|---:|
| `first trial run` | 91.1% | 90.7% | 91.6% | 96 | 9 | 2 | 0.87 |
| `second trial run` | 60.1% | 55.1% | 65.4% | 41 | 21 | 45 | 0.99 |

A spread of 1 is what cases on their own would give. A higher number means that cases of a launch go
right or wrong together.

In the first trial run the model had to pick a tool, and its answers hardly ever changed. In the
second one and in the main run it could also answer without one. Most of the noise here comes from
that.
