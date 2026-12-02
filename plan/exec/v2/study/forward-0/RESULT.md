# Forward 0, result: a trade-off in all nine head-to-heads by the rule. ARCI used fewer rounds in eight and gave fewer right verdicts in all nine

2 Dec 2026. Exploratory simulation with a rule fixed in advance ([spec](SPEC.md), pushed as `34b64a2`
before any number was computed). Full tables: [output/results.md](output/results.md),
[output/results.json](output/results.json). Rerun: `sh run.sh` (10 seconds, needs numpy). A second
program written from the spec alone matched all 6,085 compared values
([recount](recount/comparison.md)); the results were read only after it matched. No agent or model was
run, and no ARCI code was changed.

## Read this first

- **Overall: trade-off.** By the rule fixed in the spec, ARCI won none of the nine head-to-heads and lost
  none.
- **ARCI never won** because it gave the right verdict less often in every head-to-head: 4.3 to 10.8
  points fewer, where the rule allows 2.
- **ARCI never lost** because no rival used 10% fewer rounds than ARCI. ARCI used 16% to 36% fewer rounds
  than the fixed test, 4% to 13% fewer than the four-look test with strict early looks (O4), and about
  the same as the four-look test with flat boundaries (P4: from 2% more to 6% fewer).
- **Where the right verdicts were lost.** With no real change, ARCI said PASS in 53% to 76% of streams
  where the rivals said it in 64% to 94%. With a 20-point loss, ARCI said BLOCK in 33% to 76% where the
  rivals said it in 52% to 89%. Each rival was sized for 80% at exactly those two cases, and ARCI was
  given the rival's size as its cap, not a size of its own.
- **It depends on how often pairs tie (descriptive, not part of the rule).** When untied pairs are as few
  as the true change allows (s = 0), and the plan assumed a noisier agent (guess 0.2 or 0.5), ARCI was
  within 0.9 to 1.8 points of every rival with 1% to 47% fewer rounds; the smallest saving is against a
  plan that missed the audit. When the plan assumed few untied pairs (guess 0.05), ARCI was 2.8 to 6.0
  points behind even there. When no pair ties, ARCI was 9 to 21 points behind.
- **Error rates.** ARCI's largest wrong-decision rate at the margin was 1.50% against the 2.5% limit. The
  rivals were tuned by simulation to sit near 2.3% on ten margin cases; seven of the nine plans passed the
  audit and two missed it narrowly. ARCI's limit is proved for every case; the rivals' holds only where
  they were tuned.

## The nine head-to-heads

Each rival plan was sized from a guess of how noisy the agent is (s) to give the right verdict in at least
80% of streams both with no change and with a 20-point loss. ARCI faced it with the same number of rounds
as its cap. Means over 70 truths (rounds) and over the 60 truths away from the margin (right verdicts),
20,000 streams per truth.

| Rival plan | Size R | Passed audit | ARCI rounds | Rival rounds | ARCI saving | ARCI right | Rival right | Gap (points) | Outcome |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| Fixed, guess 0.05 | 13 | yes | 10.9 | 13.0 | 16.3% | 41.2% | 52.0% | −10.8 | trade-off |
| Fixed, guess 0.2 | 23 | yes | 16.9 | 23.0 | 26.7% | 51.4% | 58.6% | −7.2 | trade-off |
| Fixed, guess 0.5 | 41 | yes | 26.3 | 41.0 | 35.8% | 57.7% | 65.1% | −7.4 | trade-off |
| P4 (four looks, flat), guess 0.05 | 16 | yes | 12.8 | 12.5 | −2.4% | 45.4% | 51.0% | −5.5 | trade-off |
| P4, guess 0.2 | 28 | no (2.55%) | 19.6 | 19.7 | 0.5% | 53.9% | 58.2% | −4.3 | trade-off |
| P4, guess 0.5 | 51 | yes | 31.3 | 33.2 | 5.7% | 59.2% | 64.9% | −5.7 | trade-off |
| O4 (four looks, strict early), guess 0.05 | 14 | yes | 11.5 | 12.0 | 3.8% | 42.7% | 52.9% | −10.2 | trade-off |
| O4, guess 0.2 | 23 | yes | 16.9 | 18.6 | 9.3% | 51.4% | 58.7% | −7.3 | trade-off |
| O4, guess 0.5 | 41 | no (2.51%) | 26.3 | 30.3 | 13.1% | 57.7% | 65.3% | −7.6 | trade-off |

"Passed audit" is the spec's test: all twenty upper bounds at most 2.5%; the figure in brackets is the
plan's worst bound. The right-verdict rates look low because 20 of the 60 truths sit one point from the
margin (−11 and −9 points), where every method is right in under 5% of streams on average (up to 10% in
single cases) and runs to at least 98% of its full size.

No outcome was decided narrowly: every interval for the gap lies entirely below −4 points, and in every
head-to-head the rival's mean rounds stayed above 90% of ARCI's.

## By true change (fixed test planned for guess 0.5, size 41, as an example)

| True change | ARCI rounds | Rival rounds | ARCI right | Rival right |
|---|---:|---:|---:|---:|
| −30 points | 9.8 | 41 | 99.0% | 99.9% |
| −20 | 23.7 | 41 | 71.6% | 88.6% |
| −11 | 40.5 | 41 | 1.9% | 4.4% |
| −10 (the margin) | 40.6 | 41 | none is right | none is right |
| −9 | 40.5 | 41 | 2.1% | 4.3% |
| 0 | 19.9 | 41 | 73.6% | 93.6% |
| +10 | 9.3 | 41 | 98.1% | 99.9% |

Clear changes are where ARCI saves rounds: about a quarter of the fixed size at −30 and at +10 points. Near
the margin every method runs to its full size and is almost never right.

## By how often pairs tie (descriptive)

s = 0 means the fewest untied pairs the true change allows; s = 1 means no ties. Each cell: ARCI / rival.

| Rival plan | Measure | s = 0 | s = 0.05 | s = 0.2 | s = 0.5 | s = 1 |
|---|---|---:|---:|---:|---:|---:|
| Fixed, guess 0.05 | rounds | 9.5 / 13 | 9.9 / 13 | 10.7 / 13 | 11.8 / 13 | 12.5 / 13 |
| | right | 61.1 / 67.1 | 58.4 / 65.0 | 45.5 / 56.1 | 27.9 / 43.3 | 13.1 / 28.7 |
| Fixed, guess 0.2 | rounds | 14.0 / 23 | 14.5 / 23 | 16.3 / 23 | 18.8 / 23 | 20.8 / 23 |
| | right | 66.8 / 68.4 | 65.5 / 67.8 | 57.2 / 64.1 | 41.6 / 53.8 | 25.7 / 38.9 |
| Fixed, guess 0.5 | rounds | 21.5 / 41 | 22.1 / 41 | 24.7 / 41 | 29.4 / 41 | 33.9 / 41 |
| | right | 67.8 / 69.3 | 67.5 / 68.7 | 65.4 / 67.6 | 52.4 / 63.4 | 35.5 / 56.5 |
| P4, guess 0.5 | rounds | 25.7 / 29.0 | 26.3 / 29.6 | 29.0 / 31.6 | 34.7 / 35.4 | 40.8 / 40.3 |
| | right | 68.2 / 69.2 | 67.8 / 68.5 | 66.7 / 67.5 | 56.2 / 63.5 | 37.2 / 55.9 |
| O4, guess 0.2 | rounds | 14.0 / 16.3 | 14.5 / 17.0 | 16.3 / 18.4 | 18.8 / 19.9 | 20.8 / 21.3 |
| | right | 66.8 / 68.6 | 65.5 / 67.8 | 57.2 / 64.1 | 41.6 / 53.6 | 25.7 / 39.3 |

In the two left columns, for the four plans shown that were made with guess 0.2 or 0.5, ARCI's rounds are
11% to 47% below the rival's and its right-verdict rate is 0.7 to 2.3 points lower. The real identical-copy
and real-commit campaigns so far had 3% to 28% of pairs untied; the planted break had 62.5%. It is one slice of a grid, read after the fact; the rule
above is the result. (Reapplying the rule's two thresholds to single slices, which the spec does not do,
five of the nine comparisons would meet the win conditions at s = 0 and none at s = 1.) When the plan itself assumed few untied pairs (guess 0.05), the sizes are small and
ARCI is 6 points behind even at s = 0.

The two task layouts gave nearly the same picture (ARCI's right-verdict rate 2 to 3 points lower in the
`split` layout; the rivals' within 2 points in both).

## Audit at the margin

200,000 streams for each of ten cases with a true change of exactly −10 points.

| Method | Largest wrong-PASS rate | Largest wrong-BLOCK rate |
|---|---:|---:|
| ARCI, over all nine caps | 1.45% | 1.50% |
| The nine rival plans | 2.25% | 2.42% |

No look of ARCI's fell within the floating-point tolerance of its threshold.

## Predictions

- **The orchestrator.** "Against the fixed test, a trade-off": held. "Against the four-look tests ARCI does
  not win": held. "ARCI loses at least one head-to-head to a qualified four-look plan": **not held**; no
  rival saved 10% of ARCI's rounds. "Overall not a win": held.
- **Codex Astra (asked blind).** "The fixed test needs about 390 to 450 pairs with half the pairs untied
  and no real change" and "ARCI reaches about 50 to 60% PASS at that cap": both held for that case taken
  alone (the fixed test first reached 80% PASS at 396 pairs, where ARCI gave 52.7%). The plan used here,
  sized for both planning cases, is 492 pairs, where ARCI gave 62.5% PASS and the fixed test 86.4%. "Four looks recover much of ARCI's saving over a
  fixed size": held (16% to 36% against the fixed test, −2% to 13% against the four-look tests).

## What weakens this

- **ARCI was given the rival's size as its cap.** The rivals were sized to reach 80% at the two planning
  cases; ARCI was not sized at all. A comparison where each method chooses its own size for the same
  target is the natural next step; it was run next, as [Forward 1](../forward-1/RESULT.md), and ARCI lost
  six of nine there.
- The rivals are tuned on ten cases and audited on the same ten. Their error limit is not shown anywhere
  else, and a user could not tune them this way without knowing how their tasks behave.
- One statistic for the rivals. A statistic that fits each task separately could do better where tasks
  differ.
- Equal weights over a grid in which three of five noise levels have at least 20% untied pairs with no
  real change; the real identical-copy campaigns were well below that. A different mix would move the overall
  figures, though no slice shown here changes the outcome under the rule.
- Simulated pairs are independent with fixed rates.

## Changes after the spec

A list of clarifications was given to both programmers (rounding of the statistic, the order of blocks,
how looks and cutoffs are indexed, how intervals are formed, what to do if no rival qualifies); it is
kept as [CLARIFICATIONS.md](CLARIFICATIONS.md). No number was computed before the spec was
pushed. Who read what, and when, is the orchestrator's account.

## What is not claimed

Not that ARCI needs fewer runs than a planned fixed or few-look test for the same right-verdict rate: at
equal size it had fewer right verdicts. Not that the rivals are better: they needed tuning that ARCI does
not, and none of them used 10% fewer rounds. Not that these rates describe a real agent.
