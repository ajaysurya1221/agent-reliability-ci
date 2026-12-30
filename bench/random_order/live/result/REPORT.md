**The answer: yes.** The rule may lose the word "experimental". It stays an option that somebody has to choose, and the default does not change.

| Mark | What is counted | Limit | Found | Answer |
|---|---|---|---:|---|
| Safe | wrong PASS, margin at the loss | at most 2.5% | 0.86% (0.07) | yes |
| Safe | wrong BLOCK, margin at the loss | at most 2.5% | 0.74% (0.06) | yes |
| Safe | wrong verdicts, other two readings | at most 0.5% | 0.08% (0.01) | yes |
| Safe | control: the standard rule is wrong | at least 10% | 35.64% (0.26) | yes |
| Helpful | right verdicts, other two readings | at least 70% | 75.92% (0.18) | yes |
| Launches | rounds on average, other two readings | at most 28 | 23.4 | yes |
| Order | not in the drawn order, or two launches at once | none | none | yes |
| Command | runs with the right verdict | all 4 | 4 | yes |
| Command | ARCI's replay and the module do not agree | none | none | yes |

This is the live test of ARCI's random-order rule. PLAN.md says what the marks and the conditions
mean. We know the loss of every track exactly. With the margin at the loss, every verdict is wrong.
In the other two readings, the margin is 10 points away from it, and one verdict is right. In
brackets is one standard error in points. It is only that of the new orders. Other launches would
give other numbers.

These numbers show how the random-order rule did on fresh answers of one model, while we switched
the conditions with one API setting. Both versions made the same calls. So a wrong share above the
limit would mean a fault in the program or in the proof. The numbers do not show what happens if
tasks influence each other while two different versions run, if the loss changes from round to
round, or if answers get lost.

## All three rules on the same new orders

Each rule promises at most 2.5% for each of the two wrong verdicts, but only the one with the random
order promises it also if the conditions change. If a rule is wrong more often than it promises,
its right verdicts are no merit, however many and early they are.

| Rule | wrong PASS, margin at the loss | wrong BLOCK, margin at the loss | wrong verdicts, other two readings | right verdicts, other two readings | rounds on average, other two readings |
|---|---:|---:|---:|---:|---:|
| Random order | 0.86% (0.07) | 0.74% (0.06) | 0.08% (0.01) | 75.92% (0.18) | 23.4 |
| Case history | 1.82% (0.09) | 1.88% (0.10) | 0.55% (0.04) | 59.00% (0.17) | 24.5 |
| Standard | 16.80% (0.24) | 18.84% (0.25) | 2.17% (0.07) | 91.72% (0.13) | 12.8 |

| Conditions | Random order, wrong | Case history, wrong | Standard, wrong | Random order, right | Case history, right | Standard, right |
|---|---:|---:|---:|---:|---:|---:|
| same | 0.4% / 0.2% | 0.4% / 0.4% | 0.0% / 0.0% | 100.0% (12.2) | 100.0% (10.5) | 100.0% (11.5) |
| second | 0.8% / 0.5% | 3.3% / 3.0% | 24.1% / 27.5% | 86.3% (26.1) | 31.6% (34.5) | 84.4% (15.7) |
| turns | 1.5% / 1.5% | 3.2% / 2.8% | 37.4% / 38.5% | 44.9% (31.4) | 16.7% (36.9) | 79.6% (15.5) |
| stretches | 0.1% / 0.1% | 1.7% / 2.5% | 0.0% / 0.1% | 93.6% (13.8) | 100.0% (7.0) | 100.0% (7.5) |
| by chance | 1.6% / 1.3% | 0.5% / 0.6% | 22.6% / 28.1% | 54.7% (33.4) | 46.6% (33.7) | 94.7% (13.5) |
| all | 0.9% / 0.7% | 1.8% / 1.9% | 16.8% / 18.8% | 75.9% (23.4) | 59.0% (24.5) | 91.7% (12.8) |

## The order in which the launches ran

The verdict of the random-order rule and its round, for each track. These are single campaigns, and
no mark uses their verdicts. With the margin at the loss, every verdict is wrong, and the proof
allows each of the two in 2.5% of all campaigns.

| Track | Conditions | margin at the loss | PASS is right | BLOCK is right |
|---|---|---|---|---|
| T01 | same | none | PASS, 15 | BLOCK, 9 |
| T02 | second | none | PASS, 39 | BLOCK, 15 |
| T03 | turns | none | none | BLOCK, 20 |
| T04 | stretches | none | PASS, 9 | BLOCK, 28 |
| T05 | by chance | none | none | BLOCK, 36 |
| T06 | same | none | PASS, 16 | BLOCK, 10 |
| T07 | second | none | PASS, 30 | BLOCK, 40 |
| T08 | turns | none | none | BLOCK, 11 |
| T09 | stretches | none | PASS, 8 | BLOCK, 8 |
| T10 | by chance | none | none | BLOCK, 31 |

| Run of the command | Right verdict | Verdict | Rounds |
|---|---|---|---:|
| better.1 | PASS | PASS | 8 |
| worse.1 | BLOCK | BLOCK | 7 |
| no-change.1 | PASS | PASS | 21 |
| with-fails.1 | BLOCK | BLOCK | 18 |

In the tracks, 91.5% of the cases passed in easy launches and 57.8% in hard
ones. The old version ran first in 204 of 400 rounds.
ARCI's draw, checked without a call: with 1,000 fixed seeds, the old version ran first in 50.3% of the rounds, and in 46.6% for the round that is furthest from one half. A round had the same order as the one before in 49.9%. Fair coins give 50% for each of these, give or take a few points for the single round.

## The calls

| Calls | Answers | New input | Kept for later calls | Kept input | Output |
|---|---:|---:|---:|---:|---:|
| easy | 5,715 | 1,723,134 | 0 | 114,814,350 | 179,148 |
| hard | 9,165 | 1,661,530 | 80,968 | 177,764,682 | 2,301,498 |

The answers came from https://api.anthropic.com, and the first call was at 2026-12-30T14:13:44+00:00. All calls together cost at most $4.51. With all pauses, they took 13 minutes. Answers that never came: none.

The sha256 of plan.json is `8adfbcac496ebc439631b40deb1afde46c18277bd592896d93fbbd570aa51bf9`.
Nothing changed since the plan.
