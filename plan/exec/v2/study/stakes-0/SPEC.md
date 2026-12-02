# Stakes 0: would a different stake set make ARCI decide sooner? A simulation

Written 2 Dec 2026 and pushed to `v3/adojo-2` **before any of the numbers below were computed**.

## Status: exploratory simulation, not a registered study

[Side-by-side 0](../sidebyside-0/RESULT.md) found that ARCI needs round 7 to PASS twelve tasks that all
tie, where the floor for any deterministic rule is round 3. This page asks how much of that gap a
different stake set closes, and what it costs elsewhere. Nothing here changes ARCI's code or its frozen
statistics, and no agent or model is run.

## What a stake is, and what is already allowed

ARCI's PASS evidence multiplies, for every pair, by `1 + q/(1 − margin) × (d + margin)`, where d is −1
(the old side alone passed), 0 (tie) or +1, and q is a stake between 0 and 1. A larger stake gains more
from every tie and win and loses more from every loss. ARCI averages the evidence of several stakes; the
default set is {1/4, 1/2}. The BLOCK evidence mirrors this with `1 − q/(1 + margin) × (d + margin)`.
A verdict needs evidence of at least 40 (2/alpha, alpha 1/20) at the end of a complete round.

The rule file of `arci verdict` already takes `stakes`: one to eight increasing fractions in (0, 1).
`docs/STATISTICS_SUITE.md` proves the error bound for every allowed stake set fixed before the run. So a
different stake set is a different registered rule, not a new method. `arci check-change` does not expose
the setting (it fixes {1/4, 1/2}).

## Stake sets compared (fixed now)

| Label | Stakes |
|---|---|
| A (default) | 1/4, 1/2 |
| B | 1/2 |
| C | 3/4 |
| D | 9/10 |
| E | 1/2, 3/4 |
| F | 1/2, 9/10 |
| G | 1/4, 1/2, 3/4 |
| H | 1/4, 1/2, 3/4, 9/10 |
| I | 1/8, 1/4, 3/8, 1/2, 5/8, 3/4, 7/8, 19/20 |

Reference only, not a candidate: for each scenario, the best single stake on the grid 1/20, 2/20, …,
19/20 by mean stopping round, chosen knowing the scenario's true rates (an oracle no user has).

## Part 1: arithmetic

For each stake set and each suite shape seen so far (tasks × margin: 12 × 1/10, 16 × 1/10, 16 × 1/20,
6 × 1/10, 1 × 1/10): the first round at which all-tied pairs reach PASS, beside the floor from
side-by-side 0. Also, for 12 × 1/10: the PASS round when exactly one pair in round 1 is a loss and every
other pair ties, and the BLOCK round when every pair is a loss.

## Part 2: simulation

Twelve tasks, margin 1/10, alpha 1/20, cap 30 rounds, no errored pairs. Every pair is drawn independently
with fixed probabilities of minus, tie and plus (the model `arci plan change` uses). All stake sets see
the same streams. Decisions use exact rational arithmetic at round ends, with ARCI's own priority (PASS
crossing, else BLOCK crossing, else continue; INCONCLUSIVE at the cap).

| Scenario | P(minus) | P(plus) | True change | Right answer | Modelled on |
|---|---:|---:|---:|---|---|
| T1 | 0 | 0 | 0 | PASS | all ties |
| T2 | 0.02 | 0.01 | −1 point | PASS | B-CONTROL (2 and 1 of 108) |
| T3 | 0.07 | 0.07 | 0 | PASS | A-CONTROL (8 untied of 60) |
| T4 | 0.10 | 0.18 | +8 points | PASS | B-REAL (7 and 13 of 72) |
| T5 | 0.15 | 0.15 | 0 | PASS | a noisy identical copy |
| T6 | 0.08 | 0.03 | −5 points | PASS | a real loss inside the margin |
| N1 | 0.10 | 0 | −10 points | neither | exactly at the margin, few untied |
| N2 | 0.20 | 0.10 | −10 points | neither | exactly at the margin |
| N3 | 0.30 | 0.20 | −10 points | neither | exactly at the margin, noisy |
| K1 | 0.125 | 0 | −12.5 points | BLOCK | Live-1 G-MIXED |
| K2 | 0.25 | 0.05 | −20 points | BLOCK | a moderate loss |
| K3 | 0.625 | 0 | −62.5 points | BLOCK | B-BREAK |

Streams: 20,000 per scenario; 100,000 for N1 to N3. The seed of stream i of scenario S is the SHA-256 of
`stakes-0|S|i` (32 bytes, big-endian) in CPython's `random.Random`.

Measures per stake set and scenario: the rates of PASS, BLOCK and INCONCLUSIVE at the cap, with 95%
Clopper-Pearson intervals; mean and median stopping round (capped runs count as 30). For N1 to N3 every
PASS and every BLOCK is a wrong decision, and the bound is 2.5% each.

## Part 3: replay on the 14 real campaigns

For each stake set, ARCI's evidence is recomputed from the per-round counts in
[side-by-side 0's results](../sidebyside-0/output/results.json) (minus, zero, plus, errored; an errored
pair counts as a loss for PASS and as a win for BLOCK, as ARCI does). Reported: the first round with a
verdict, or undecided through R, the round where the data end. Check first: with set A the replay must
give ARCI's recorded verdict at every one of the 205 rounds, or the script stops.

## Caveats, fixed now

- Part 3 is hindsight on data collected under set A's stopping rule: where another set would have
  continued past R, nothing is known. A stake set chosen from this page needs fresh runs to count.
- Part 2 draws identical, independent pairs. Real tasks differ from each other, and ARCI's bound itself
  rests on independence it cannot check.
- The error bound holds for each stake set by proof. The simulation only checks that the code agrees with
  the proof at three boundary cases; it cannot show the bound.
- Choosing the stake set after seeing outcomes is not allowed by the proof. It has to be in the rule
  before the first run.

## Predictions, written before running (the orchestrator's)

- T1: every set with a stake of 3/4 or more passes all-tied pairs sooner than A; D and F at round 4
  (hand arithmetic: 1.1^48 is about 97, above 80), A at round 7. No allowed set reaches round 3.
- Sets with only large stakes (C, D) lose more than they gain once losses appear: lower PASS rates than A
  in T4 to T6.
- Mixtures that keep 1/2 and add a large stake (F, H) are sooner than A in T1 and T2 and within one round
  of A elsewhere.
- N1 to N3: no set above 2.5% in either direction.
- K3: every set blocks by round 2 or 3. K1: every set is mostly undecided at 30 rounds.

## Files

`stakes.py` and `tests/` (added after this page), `output/results.json`, `output/results.md`.
