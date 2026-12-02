# Forward 0: ARCI against fixed and few-look tests that plan before they see anything. A simulation

Written 2 Dec 2026 and pushed to `v3/forward-0` **before any of the numbers below were computed**.

## Status: exploratory simulation with a rule fixed in advance

[Side-by-side 0](../sidebyside-0/RESULT.md) compared ARCI with a fixed test whose size was chosen after
seeing the data. This page is the fair version: every method fixes its plan from the same guess before
any outcome exists, rivals must meet ARCI's error limit before they count, and every run is charged. No
agent or model is run, and no ARCI code is changed.

Two designs were written independently before this page: the orchestrator's
([own design](pilot/my-design-before-consult.md)) and the consultant's, asked blind
([Codex Astra's design](pilot/astra-design.md)). This page merges them; the differences are listed at
the end.

## Setting

Twelve tasks per round, margin δ = 1/10, so b = −1/10. Each pair gives d = −1 (old side alone passed), 0
or +1. Right verdict: PASS when the true mean μ of d is above b, BLOCK when it is below; at μ = b neither.
The limit is 1/40 for a wrong PASS and 1/40 for a wrong BLOCK. At most R_max = 100 rounds.

**Truths.** μ in {−0.30, −0.20, −0.11, −0.10, −0.09, 0, +0.10} × s in {0, 0.05, 0.2, 0.5, 1} × two task
layouts: 70 truths. The share of untied pairs is q = |μ| + (1 − |μ|)s, so s = 0 is the fewest untied pairs
that μ allows and s = 1 is no ties at all. p− = (q − μ)/2, p+ = (q + μ)/2, p0 = 1 − q.
Layout `same`: every task has (p−, p0, p+). Layout `split`: order the mass as minus, tie, plus; tasks 1 to
6 get the lower half of it and tasks 7 to 12 the upper half, each doubled: L− = 2·min(p−, 1/2),
L0 = 2·min(p0, 1/2 − min(p−, 1/2)), L+ = 1 − L− − L0, and U = 2p − L. Both layouts have the same μ and q.

**Draws.** Streams come in blocks of 10,000. Block j of truth T in phase P uses
`numpy.random.Generator(numpy.random.PCG64(seed))` with seed = the first 16 bytes, big-endian, of the
SHA-256 of `forward-0|P|T|j`, where T is `mu=<1000μ>|s=<100s>|<layout>` with integers (for example
`mu=-110|s=5|split`), and one call `integers(0, 100000, size=(10000, 100, 12), dtype=int32)`. A pair of
task k is minus if u < 100000·P−(k), plus if u ≥ 100000·(1 − P+(k)), else a tie (thresholds are whole
numbers for every truth). Phases and sizes: `calibrate` 100,000 streams per truth with μ = b (10 truths);
`plan` 20,000 per planning truth (6); `audit` 200,000 per truth with μ = b; `evaluate` 20,000 per truth
(all 70).

## The methods

**ARCI.** The released rule: stakes 1/4 and 1/2, evidence threshold 40, a look after every round, PASS
before BLOCK, INCONCLUSIVE at its cap (formulas as in [stakes 1](../stakes-1/SPEC.md)). Floating point,
with an exact recomputation when the logarithm of the evidence is within 1e-9 of ln 40.

**Rivals: the Tango score statistic, three designs.** After n pairs with pooled counts (m, z, p):
d̄ = (p − m)/n, q̂ = (p + m)/n, B = q̂ + d̄·b, C = d̄·b − (1 − q̂)·b², q̃ = (B + √max(0, B² − 4C))/2 clipped
to [0.1, 1], and Z = √n·(d̄ − b)/√(q̃ − b²), rounded to 9 decimals.

| Design | Looks, for size R | Boundary shape h |
|---|---|---|
| F, fixed | round R only | 1 |
| P4, four looks, flat | rounds ⌈jR/4⌉, j = 1..4, duplicates removed | 1 |
| O4, four looks, strict early | the same rounds | 1/√(look/R) |

At each look in order: PASS if Z/h > c+, else BLOCK if −Z/h > c−, else continue; INCONCLUSIVE after the
last look.

**Calibration (so that rivals meet the limit).** For a design and a size R, on the `calibrate` streams
of each truth with μ = b: M+ = the largest Z/h over the looks and M− = the largest −Z/h. c+ is the largest,
over the ten truths, of the 2,301st largest M+ among the 100,000 streams (so at most 2.3% exceed it on
each); c− likewise from M−. Comparisons are strict.

**Planning (every method plans from the same guess).** A guess is a value s_g in {0.05, 0.2, 0.5} with the
`same` layout. For each design and guess, R is the smallest size in 1..100 at which, on the `plan`
streams, the design with its calibrated cutoffs gives the right verdict in at least 80% of streams both
at μ = 0 and at μ = −0.20 (each with s = s_g). If no size does, R = 100 and the plan is marked. That
gives nine rival plans. **ARCI gets, in each head-to-head, the cap R of the rival plan it faces.**

## Audit: which rivals count

On the `audit` streams, for each of the nine rival plans and the nine ARCI variants, and each truth with
μ = b: the wrong-PASS rate and the wrong-BLOCK rate with a one-sided 95% Clopper-Pearson upper bound at
level 0.05/360 (18 methods × 10 truths × 2 directions). **A rival plan qualifies only if all twenty of its
upper bounds are at most 2.5%.** This qualifies a rival on these ten truths only; ARCI's bound is proved
for every truth.

## Measures

On the `evaluate` streams, for each of the nine head-to-heads (a rival plan and ARCI at the same cap), per
truth: counts of PASS, BLOCK and INCONCLUSIVE, and the stopping round (the look that decided, else the
method's full size R; one round is 24 agent runs). Over truths with equal weight: mean rounds over all 70,
and the right-verdict rate over the 60 with μ ≠ b. The same by s, by μ and by layout, for description.

## Decision rule, fixed now

With simultaneous 95% normal intervals from the paired per-stream differences (level 0.05/36 per bound):

- **ARCI wins a head-to-head** if the mean of (ARCI rounds − 0.9 × rival rounds) has an upper bound at most
  0 and the right-verdict gap (ARCI − rival) has a lower bound of at least −2 points.
- **ARCI loses a head-to-head** if the mean of (rival rounds − 0.9 × ARCI rounds) has an upper bound at
  most 0 and the gap has an upper bound of at most +2 points.
- Otherwise it is a **trade-off**.
- **Overall:** ARCI wins only if it wins against every qualified rival plan. ARCI loses if it loses to any
  qualified rival plan. Otherwise the result is a trade-off, reported as such.

## Caveats, fixed now

- Independent pairs with fixed rates; the bound of every method rests on that.
- The rivals are calibrated on ten truths at the margin and are not proved valid elsewhere. A user could
  not calibrate this way without knowing how their tasks behave.
- Only one statistic is entered. The consultant also proposed a likelihood-ratio statistic that fits each
  task separately; it is left out because it needs numerical optimisation that a second programmer could
  not be asked to reproduce exactly tonight. On the `split` layout a rival of that kind could do better
  than the ones here, so an ARCI win there would not be conclusive.
- Equal weights over a grid that is mostly noisy (three of five s values have at least 20% untied pairs
  at μ = 0). The by-s tables are there for a reader who cares about one regime.
- The planning guesses assume the same rates for every task.

## Predictions, written before running

- **The orchestrator:** against the fixed test ARCI saves rounds on clear truths and gives the right
  verdict less often near the margin: a trade-off. Against the four-look tests ARCI does not win, and
  loses at least one head-to-head to a qualified four-look plan. Overall: not a win.
- **Codex Astra (blind):** with half the pairs untied and no real change, the fixed test needs about 390
  to 450 pairs for 80% PASS, and ARCI reaches about 50 to 60% PASS at that cap; four looks recover much of
  ARCI's saving over a fixed size; unsure of the overall ranking.

## Where the two designs differed, and what this page took

- From the consultant: calibration and an audit before a rival counts; planning for two alternatives at
  80%; ARCI capped at the rival's size; the μ grid and the `split` layout; charging full size to undecided
  streams.
- From the orchestrator: a near-tie guess and near-tie truths (s = 0.05), because real temperature-0
  campaigns sit there; three designs on one statistic.
- Scaled down from the consultant: 200,000 audit streams per truth, not one million; a normal interval,
  not a bootstrap; the task-wise likelihood-ratio statistic left out.

## Files

`forward0.py`, `tests/`, `run.sh` (added after this page; needs Python with numpy), `output/`, then
`recount/` (a second program written from this page alone) and `RESULT.md`.
