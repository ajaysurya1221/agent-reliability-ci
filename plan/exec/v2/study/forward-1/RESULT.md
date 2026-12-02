# Forward 1, result: sized for the same target, ARCI loses six of nine head-to-heads

2 Dec 2026. Exploratory simulation with a rule fixed in advance ([spec](SPEC.md), pushed as `b5bf299`
before any number was computed). Full tables: [output/results.md](output/results.md),
[output/results.json](output/results.json). Rerun: `sh run.sh` (needs numpy). A second program written
from the specs alone matched all 5,974 compared values ([recount](recount/comparison.md)); the results
were read only after it matched. Read with [Forward 0](../forward-0/RESULT.md): same grid, same rule, new
streams, and one change, that ARCI plans its own cap.

## Read this first

- **Overall: ARCI loses**, by the rule fixed in the spec. It lost six head-to-heads and the other three
  were trade-offs. All nine rival plans passed the audit.
- **What a loss means here.** The rival used at least 10% fewer rounds than ARCI and gave the right
  verdict at least as often, within 2 points. Both four-look designs did that in five of their six
  head-to-heads, and the fixed test did it once.
- **Rounds.** To reach 80% right verdicts at the two planning cases ARCI needed caps of 20, 34 and 74
  rounds where the fixed test needed 13, 23 and 40. Over the whole grid ARCI then used from 1% fewer to
  17% more rounds than the fixed test, 11% to 28% more than the four-look test with flat boundaries, and
  23% to 33% more than the one with strict early looks.
- **Right verdicts.** Still 1.7 to 4.4 points fewer than each rival.
- **Where the rounds go.** Within a point of the margin every method runs to at least 98% of its full
  size, and ARCI's is the largest (74 against 40 to 51 in the noisiest plan). On a clear change in that
  plan ARCI is the quickest: about 10 rounds at a 30-point loss, where the four-look tests take 15 to 19
  and the fixed test 40. In the smallest plan a four-look test is slightly quicker even there (8.2 rounds
  against 9.0).
- **Error rates, per direction.** ARCI's largest wrong-PASS or wrong-BLOCK rate at the margin was 1.61%
  against the 2.5% limit; the rivals', tuned by simulation on these cases, 2.29%.
- **Taken with Forward 0:** ARCI won no head-to-head by the rule under either way of sizing it. Capped
  at the rival's size it used fewer rounds than most rivals and gave fewer right verdicts; sized for the
  same target it used more rounds and still gave fewer. What it has that the rivals do not is an error
  limit per direction that needs no tuning under the proof's assumptions; the rivals' evidence covers
  ten audited cases.

## The nine head-to-heads

Means over 70 truths (rounds) and the 60 away from the margin (right verdicts), 20,000 streams per truth.
A negative saving means ARCI used more rounds.

| Rival plan | Rival size | ARCI cap | ARCI rounds | Rival rounds | ARCI saving | ARCI right | Rival right | Gap (points) | Outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Fixed, guess 0.05 | 13 | 20 | 15.2 | 13.0 | −16.6% | 49.3% | 52.0% | −2.8 | ARCI loses |
| Fixed, guess 0.2 | 23 | 34 | 22.8 | 23.0 | 1.0% | 56.1% | 58.6% | −2.5 | trade-off |
| Fixed, guess 0.5 | 40 | 74 | 42.3 | 40.0 | −5.9% | 61.0% | 65.2% | −4.2 | trade-off |
| P4 (four looks, flat), guess 0.05 | 16 | 20 | 15.2 | 12.5 | −21.4% | 49.3% | 51.0% | −1.7 | ARCI loses |
| P4, guess 0.2 | 29 | 34 | 22.8 | 20.5 | −11.1% | 56.1% | 58.5% | −2.4 | trade-off |
| P4, guess 0.5 | 51 | 74 | 42.3 | 33.2 | −27.6% | 61.0% | 64.9% | −3.9 | ARCI loses |
| O4 (four looks, strict early), guess 0.05 | 14 | 20 | 15.2 | 12.0 | −26.6% | 49.3% | 52.9% | −3.6 | ARCI loses |
| O4, guess 0.2 | 23 | 34 | 22.8 | 18.6 | −22.5% | 56.1% | 58.7% | −2.6 | ARCI loses |
| O4, guess 0.5 | 43 | 74 | 42.3 | 31.9 | −32.9% | 61.0% | 65.4% | −4.4 | ARCI loses |

The one narrow outcome is P4 at guess 0.2: it used 9.99% fewer rounds than ARCI, a hair under the 10% the
rule needs, and the bound that decides a loss was 0.01 rounds above zero. By the rule it is a trade-off.

## By true change (noisiest plan, guess 0.5)

| True change | ARCI rounds | Fixed | O4 | ARCI right | Fixed right | O4 right |
|---|---:|---:|---:|---:|---:|---:|
| −30 points | 9.9 | 40 | 18.9 | 99.9% | 99.9% | 99.9% |
| −20 | 31.3 | 40 | 29.8 | 80.9% | 88.4% | 89.2% |
| −11 | 72.5 | 40 | 42.7 | 3.3% | 5.1% | 4.8% |
| −10 (the margin) | 73.1 | 40 | 42.9 | none is right | none is right | none is right |
| −9 | 72.5 | 40 | 42.8 | 3.3% | 4.5% | 4.5% |
| 0 | 27.6 | 40 | 28.6 | 79.2% | 93.6% | 94.1% |
| +10 | 9.6 | 40 | 17.3 | 99.6% | 99.9% | 99.9% |

Three of the seven true changes on the grid sit at or beside the margin, and they carry most of ARCI's
extra rounds. A grid with fewer such cases would be kinder to ARCI; this grid was fixed before either
study ran.

## By how often pairs tie (descriptive)

Each cell: ARCI / rival. s = 0 is the fewest untied pairs the true change allows; s = 1 is no ties.

| Rival plan | Measure | s = 0 | s = 0.05 | s = 0.2 | s = 0.5 | s = 1 |
|---|---|---:|---:|---:|---:|---:|
| Fixed, guess 0.2 | rounds | 18.6 / 23 | 19.2 / 23 | 21.5 / 23 | 25.5 / 23 | 29.0 / 23 |
| | right | 67.6 / 68.4 | 67.2 / 67.8 | 63.4 / 64.1 | 48.9 / 53.8 | 33.3 / 38.8 |
| Fixed, guess 0.5 | rounds | 35.1 / 40 | 35.8 / 40 | 38.6 / 40 | 46.0 / 40 | 56.2 / 40 |
| | right | 68.9 / 69.5 | 68.3 / 69.0 | 67.4 / 67.7 | 61.5 / 63.5 | 39.0 / 56.3 |
| O4, guess 0.2 | rounds | 18.6 / 16.3 | 19.2 / 17.1 | 21.5 / 18.4 | 25.5 / 19.9 | 29.0 / 21.2 |
| | right | 67.6 / 68.7 | 67.2 / 67.8 | 63.4 / 64.1 | 48.9 / 53.6 | 33.3 / 39.3 |
| O4, guess 0.5 | rounds | 35.1 / 27.7 | 35.8 / 28.6 | 38.6 / 31.3 | 46.0 / 34.5 | 56.2 / 37.2 |
| | right | 68.9 / 69.5 | 68.3 / 68.9 | 67.4 / 67.7 | 61.5 / 63.7 | 39.0 / 57.3 |

At the three lowest noise levels (s up to 0.2, the three left columns; the share of untied pairs there
runs from 0% to 44% depending on the true change) ARCI is within about one point of the fixed test on
right verdicts with 3% to 19% fewer rounds, and within about one point of the four-look test with 13% to
27% more rounds. When no pair ties it is far behind both.

## Predictions (the orchestrator's, written in the spec)

- "ARCI's own caps come out at about 1.6 to 2 times the fixed test's sizes": 1.5, 1.5 and 1.9 times; two
  of the three fell just below the predicted range.
- "With its own cap ARCI's right-verdict rate is within 2 points of each rival's, or above it": **not
  held** in eight of nine (1.7 to 4.4 points below).
- "Against the fixed test the saving falls below 10%: a trade-off": the saving was below 10% in all three;
  two were trade-offs and at guess 0.05 ARCI lost to the fixed test.
- That ARCI would lose to at least one qualified four-look plan, and so lose overall: held.

## What weakens this

- The rivals are tuned by simulation on ten cases at the margin, with the true behaviour of the tasks
  known, and audited on the same ten. A user cannot tune them that way. What an untuned textbook version of
  each rival does to the error limit is not measured here.
- One statistic for the rivals; equal weights over a grid where three of seven true changes are at or
  beside the margin and three of five noise levels are high; independent pairs with fixed rates.
- Designed after Forward 0 was read. Same grid and rule, new streams.

## What is not claimed

Not that a team should switch to a four-look test: the ones here exist only because they were tuned
against known truths. Not that ARCI's guarantee is worth its extra rounds, or that it is not; that is a
judgment this page does not make. Not that these rates describe a real agent.
