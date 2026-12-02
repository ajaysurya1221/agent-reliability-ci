# Stakes 1: wider spreads and stakes learned between rounds, against the default. A simulation

Written 2 Dec 2026 and pushed to `v3/stakes-1` **before any of the numbers below were computed**.

## Status: exploratory simulation, not a registered study

[Stakes 0](../stakes-0/RESULT.md) compared nine fixed stake sets and found that larger stakes pass tied
pairs sooner and noisy pairs less often. This page asks whether a rule that does not commit to one stake
does better: a wide spread over stakes, or a stake learned before each round from earlier rounds only.
No agent or model is run and no ARCI code is changed. Notation and evidence formulas are those of
stakes 0 and `docs/STATISTICS_SUITE.md`.

## Rules compared (fixed now)

With margin δ, a stake q and a pair's result (minus, tie, plus), the PASS factors are
f−(q) = 1 − q, f0(q) = 1 + qδ/(1 − δ), f+(q) = 1 + q(1 + δ)/(1 − δ), and the BLOCK factors are
g−(q) = 1 + q(1 − δ)/(1 + δ), g0(q) = 1 − qδ/(1 + δ), g+(q) = 1 − q.

| Label | Rule | Standing today |
|---|---|---|
| A | stakes 1/4, 1/2, equal weights (the default) | released |
| G | stakes 1/4, 1/2, 3/4 | allowed by the rule file of `arci verdict` |
| I | stakes 1/8, 1/4, 3/8, 1/2, 5/8, 3/4, 7/8, 19/20 | allowed |
| J | stakes 1/100, 1/12, 2/9, 2/5, 3/5, 7/9, 11/12, 99/100 | allowed |
| M1 | 200 stakes q = (g − 1/2)/200, g = 1..200, with weights proportional to q^(−1/2)(1 − q)^(−1/2) | needs a small extension of the written proof (unequal fixed weights, more than eight stakes) |
| M2 | the same 200 stakes with weights proportional to (1 − q)^(−1/2) | as M1 |
| L1 | one stake per direction per round, learned from earlier rounds (below), pseudo-counts 1/2, 1/2, 1/2, cap 9/10 | a change to the statistics: needs a new written proof |
| L2 | as L1 with pseudo-counts 1, 1, 1 | as L1 |
| H | half of A's evidence plus half of L1's, in each direction | as L1 |

**Learned stake (L1, L2).** Let (m, z, p) be the cumulative counts of minus, tie and plus over all
*earlier* rounds (all zero before round 1) and (k1, k2, k3) the pseudo-counts. The PASS stake for the
round is the q in [0, 9/10] that maximises (m + k1) ln f−(q) + (z + k2) ln f0(q) + (p + k3) ln f+(q); the
BLOCK stake is the q in [0, 9/10] that maximises (m + k3) ln g−(q) + (z + k2) ln g0(q) + (p + k1) ln g+(q).
Each is rounded to the nearest 1/1000 (halves up). Every pair of the round is multiplied in with that
round's stake, and the evidence is the running product over rounds. The stake never uses the round it
is applied to. (Hand check of the formula only: L1's first-round stake is 0.136, and 0.692 after one
round of twelve ties.)

**Decision at a round end, every rule:** if both PASS and BLOCK evidence are at least 40, ERROR (ARCI's
own rule; the proof that both cannot cross does not cover learned stakes, so this is counted); else PASS
if PASS evidence is at least 40; else BLOCK if BLOCK evidence is at least 40; else continue;
INCONCLUSIVE at the cap. Rules A, G, I and J decide with exact fractions when the logarithm of the
evidence is within 1e-9 of ln 40; the other rules use floating point, and looks that close to the
threshold are counted and reported.

## Part 1: arithmetic

For each rule and each shape (tasks × margin: 12 × 1/10, 16 × 1/10, 16 × 1/20, 6 × 1/10, 1 × 1/10): the
first round at which all-tied pairs give PASS. For 12 × 1/10 also: the PASS round when round 1 has
exactly one loss and every other pair ever ties, and the BLOCK round when every pair is a loss.

## Part 2: simulation

Twelve tasks, margin 1/10, alpha 1/20, cap 30 rounds, no errored pairs. In round order and task order,
each pair draws `u = randrange(1000)`: minus if u < 1000 × P(minus) for that task, plus if
u ≥ 1000 − 1000 × P(plus), else tie. Stream i of scenario S is seeded with the SHA-256 of
`stakes-1|S|i` (32 bytes, big-endian) in CPython's `random.Random`. All rules see the same streams.
20,000 streams per scenario; 100,000 for the five boundary scenarios.

Scenarios with identical tasks, as in stakes 0 (new streams):

| Scenario | P(minus) | P(plus) | True change | Right answer |
|---|---:|---:|---:|---|
| T1 | 0 | 0 | 0 | PASS |
| T2 | 0.02 | 0.01 | −1 point | PASS |
| T3 | 0.07 | 0.07 | 0 | PASS |
| T4 | 0.10 | 0.18 | +8 points | PASS |
| T5 | 0.15 | 0.15 | 0 | PASS |
| T6 | 0.08 | 0.03 | −5 points | PASS |
| N1 | 0.10 | 0 | −10 points | neither |
| N2 | 0.20 | 0.10 | −10 points | neither |
| N3 | 0.30 | 0.20 | −10 points | neither |
| K1 | 0.125 | 0 | −12.5 points | BLOCK |
| K2 | 0.25 | 0.05 | −20 points | BLOCK |
| K3 | 0.625 | 0 | −62.5 points | BLOCK |

Scenarios where most tasks always tie and a few flip (what the real campaigns looked like):

| Scenario | Tasks that always tie | The other tasks: P(minus), P(plus) each | True change | Right answer |
|---|---:|---|---:|---|
| H1 | 10 | one task 0.15, 0.05; one task 0.20, 0.25 | −0.4 points | PASS |
| H2 | 8 | four tasks 0.30, 0.30 | 0 | PASS |
| H3 | 11 | one task 0.60, 0 | −5 points | PASS |
| HN1 | 10 | two tasks 0.60, 0 | −10 points | neither |
| HN2 | 10 | one task 1, 0; one task 0.20, 0 | −10 points | neither |
| HK | 10 | two tasks 1, 0 | −16.7 points | BLOCK |

Measures per rule and scenario: counts and rates of PASS, BLOCK, INCONCLUSIVE and ERROR with 95%
Clopper-Pearson intervals; mean and median stopping round (INCONCLUSIVE and ERROR count as 30 and as the
round reached); the paired difference in mean stopping round against A with a 95% normal interval.
In N1 to N3, HN1 and HN2 every PASS and every BLOCK is a wrong decision; the bound is 2.5% each.

## Part 3: replay on the 14 real campaigns (hindsight)

From the per-round counts in [side-by-side 0's results](../sidebyside-0/output/results.json), with each
campaign's own margin and tasks: each rule's first round with a verdict, or none by R. An errored pair
counts as a loss for PASS and as a win for BLOCK, in the evidence and in the counts a learned stake
uses for that direction. Rule A must reproduce ARCI's recorded verdict at all 205 rounds, or the script
stops.

## Reading rule (the orchestrator's proposal, fixed now)

A rival **clears** only if all three hold:

1. **Safe.** In each of the five boundary scenarios its wrong-PASS rate and its wrong-BLOCK rate are each
   at most 2.5%, and it gives no ERROR in any scenario.
2. **Not weaker.** In every scenario with a right answer, its rate of that answer is at least A's minus
   2.0 points.
3. **Sooner on ties.** Its all-ties PASS round on 12 × 1/10 is 5 or less, and its mean stopping round is
   below A's in T2 and in H1 with the paired 95% interval entirely below zero.

Clearing means "worth a proof where one is needed, and a registered check on fresh runs". It is not
adoption. A blind recount (a second simulator written from this page alone) must give the same counts
before any result is read out.

## Caveats, fixed now

- Simulated pairs are independent with fixed rates. ARCI's bound itself rests on independence it
  cannot check.
- The error bound for A, G, I and J is proved. For M1 and M2 it follows from the same argument by
  linearity, not yet written down. For L1, L2 and H it is an argument by the researcher and the
  consultant (a stake fixed before a round, the same for every task, keeps the round-level step); the
  frozen document says stakes "cannot be chosen using observed outcomes", so these rules are outside it.
  The boundary scenarios can contradict a bound; they cannot establish one.
- Part 3 is hindsight on data collected under rule A's stopping rule.
- The scenario list and the reading rule are the orchestrator's choices.

## Predictions, written before running (the orchestrator's)

- All ties, 12 × 1/10: M1, M2, L1 and J pass at round 4 or 5; G and I at round 5; A at round 7.
- No rule exceeds 2.5% in a boundary scenario; no ERROR occurs.
- L1 and L2 lose more than 2 points against A in T6 or H3 (the consultant's quick run of a similar rule
  lost 7 points on T6), so they do not clear. H loses less than L1 but still does not clear.
- M1 and M2 lose more than 2 points against A in T5, so they do not clear.
- No rival clears. If that holds, the default stays and a fixed, registered stake set remains the only
  tuning on offer.

## Files

`stakes1.py`, `tests/`, `run.sh` (added after this page), `output/results.json`, `output/results.md`,
then `recount/` (the blind recount) and `RESULT.md`.
