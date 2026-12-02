# Forward 2, result: eight of nine textbook plans break the 2.5% limit; the largest observed excess is 1.3 points

2 Dec 2026. Exploratory simulation with a rule fixed in advance ([spec](SPEC.md), pushed as `4514527`
before any number was computed). Tables: [output/results.md](output/results.md),
[output/results.json](output/results.json). Rerun: `sh run.sh` (needs numpy). A second program written
from the specs alone matched all 225 compared values ([recount](recount/comparison.md)); the results were
read only after it matched.

## Read this first

- **The question:** the rival tests of [Forward 0](../forward-0/RESULT.md) and
  [Forward 1](../forward-1/RESULT.md) were tuned by simulation to sit under the limit. What happens with
  the textbook cutoffs?
- **Eight of the nine textbook plans break the limit** by the rule fixed in the spec (a lower bound above
  2.5% on at least one of ten cases at the margin). The ninth is unclear (its worst rate was 2.58%). No
  plan was shown to keep the limit.
- **How far over.** The worst wrong-BLOCK rate was 3.84% and the worst wrong-PASS rate 2.94%, against a
  limit of 2.5% each. Most plans' worst rate is between 2.6% and 3.5%.
- **Where.** Almost all of it is where every task behaves the same: 44 of 90 rates there are above 2.5%.
  In the `split` layout, 2 of 90 are.
- **What it means for the comparison.** The few-look tests that beat ARCI on rounds in Forward 1 were the
  tuned ones. Untuned, the same designs overshoot the error limit modestly on these cases. ARCI's largest
  rate on the same kind of case was 1.61%, with a proof behind its limit.

## The nine textbook plans

Sizes planned by the same rule as before (80% right verdicts at both planning cases); 200,000 streams for
each of ten cases with a true change of exactly −10 points.

| Design | Guess | Size | Cutoff | Worst wrong-PASS rate | Worst wrong-BLOCK rate | Reading |
|---|---:|---:|---:|---:|---:|---|
| Fixed | 0.05 | 12 | 1.960 | 2.57% | 2.93% | breaks the limit |
| Fixed | 0.2 | 22 | 1.960 | 2.66% | 3.47% | breaks the limit |
| Fixed | 0.5 | 38 | 1.960 | 2.57% | 2.58% | unclear |
| P4 (Pocock constants) | 0.05 | 15 | 2.361 | 2.89% | 3.21% | breaks the limit |
| P4 | 0.2 | 26 | 2.361 | 2.54% | 3.84% | breaks the limit |
| P4 | 0.5 | 46 | 2.361 | 2.79% | 3.42% | breaks the limit |
| O4 (O'Brien-Fleming constants) | 0.05 | 12 | 2.024 | 2.94% | 3.12% | breaks the limit |
| O4 | 0.2 | 22 | 2.024 | 2.58% | 2.74% | breaks the limit |
| O4 | 0.5 | 39 | 2.024 | 2.58% | 3.11% | breaks the limit |

The worst wrong-BLOCK cases are those with few untied pairs and identical tasks (s = 0 or 0.05); the worst
wrong-PASS cases are mostly those with no ties at all.

## Predictions (the orchestrator's, written in the spec)

- "Every textbook plan has at least one case above 2.5%": held as a point estimate for all nine.
- "Worst rates between 2.7% and 3.5%": the plans' worst rates ran from 2.58% to 3.84%, so slightly wider
  at both ends.
- "At least six of nine break the limit; the rest unclear; none keeps it": eight break it, one is unclear,
  none keeps it.

The consultant, asked for a prediction while checking Forward 1, expected overshoot in some directions on
some cases, mostly with identical tasks, and that some split-layout cases would stay under the limit:
that is what happened.

## What weakens this

- The overshoot is modest in absolute terms: at worst 3.84% observed where the target is 2.5%, about half
  as much again. Whether that matters to a team was not studied.
- The textbook cutoffs come from the normal curve and are applied to a score that moves in steps at these
  sizes; that mismatch, more than the uneven look times, is the likely cause (the fixed test, with one
  look, also went over).
- Ten cases at the margin; independent pairs with fixed rates; whole-round look times that the textbook
  constants do not assume; one statistic, without a continuity correction or an exact variant.
- This page does not measure what the textbook plans cost in rounds or how often they are right.

## What is not claimed

Not that textbook sequential tests are unusable. Not that ARCI is better than they are: Forward 1 shows
tuned versions of the same designs need fewer rounds. The claim is narrow: on these ten cases the textbook
cutoffs do not hold the stated limit, and ARCI's does.
