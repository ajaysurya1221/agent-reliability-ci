# Registration, study Bench-1: ARCI's check-change rule against other comparison methods, at the same error budget, with and without correlated failures

Registered on 30 Nov 2026 before any simulation of this study ran. Decision D-44. Code:
`bench/compare_gates.py` on branch `v3/next-3.5`; its commit hash is added to this file in a
second commit before the first run, and nothing in this registration changes after that.

## Question

How often does each method give a wrong verdict, an INCONCLUSIVE, or a decision, and at what
cost in launches, when old and new versions of an agent are compared on the same tasks, under
independent outcomes and under realistic correlated failures?

## Setting (every cell)

- 20 tasks; per-task old pass probability drawn once per campaign from Beta(9, 1) (mean 0.9);
  new pass probability = old + Δ, clipped to [0, 1]; within-pair agreement as the B1 regime I
  (independent arms given the task law).
- Margin δ = 1/10, α = 1/20, budget 100 rounds (2000 pairs, 4001 launches with discovery) for
  every method.
- True loss Δ in {0, -0.03, -0.05, -0.10 (the margin), -0.20}.
- 2000 campaigns per (method, regime, Δ) cell; seeds fixed and printed; Clopper-Pearson 95%
  intervals on every rate.

## Regimes

- **R1 independent.**
- **R2a both-arms round shock.** Each round, with probability 0.05, every task fails on both
  arms (an outage during the round).
- **R2b one-arm round shock.** Each round, with probability 0.05, every task fails on one arm
  chosen at random (an outage during one arm's launch).
- **R3 within-round correlation.** Task outcomes inside a round share a Gaussian-copula
  correlation ρ in {0.25, 0.6}; rounds independent.
- **R4 incident burst.** With probability 0.05 per round an incident starts and lasts 3
  rounds, as R2b (one arm per incident). Crosses rounds: no method is claimed valid here.

## Methods (same α, same margin, same budget)

1. **ARCI default**: version 1 rule (pairs, stakes {1/4, 1/2}, threshold 2/α, looks at round
   ends), float implementation checked against the exact implementation on R1.
2. **ARCI round**: record 0025's `cluster: round` (round means as units).
3. **Fixed-n Tango**: Tango score interval for the paired difference at the full budget;
   PASS if the lower bound > −δ, BLOCK if the upper bound < −δ, else INCONCLUSIVE (one look).
4. **Fixed-n exact McNemar**: exact binomial test on discordant pairs for the no-difference
   null at the full budget, one-sided at α/2 each way; reported as a superiority/inferiority
   test (a different question, labelled as such).
5. **Paired bootstrap**: percentile interval (2000 resamples of tasks within the full data) at
   the full budget, same PASS/BLOCK rule as Tango.
6. **Bayesian sequential**: independent Beta(1, 1) priors on each arm's pass rate, looks at
   every round end, PASS if P(Δ > −δ | data) > 1 − α/2, BLOCK if < α/2. No error guarantee
   claimed; included because practitioners use it.
7. **Group-sequential O'Brien-Fleming**: 5 equally spaced looks, normal approximation to the
   paired difference, two one-sided tests at α/2 each with O'Brien-Fleming boundaries.

## Reported

For every cell: wrong PASS rate (at Δ ≤ −δ), wrong BLOCK rate (at Δ > −δ), INCONCLUSIVE rate,
decisive rate, mean and 90th-percentile launches, mean decision round. Tables per regime, and
one figure of wrong-verdict rates by regime.

## Registered expectations (checked, published whichever way they go)

- E1. In R1, ARCI default and ARCI round each keep wrong PASS at Δ = −δ and wrong BLOCK at
  Δ = 0 at or below α/2 (the 95% interval reaches α/2 or lower).
- E2. In R2a, R2b and R3, ARCI round keeps the same bounds; ARCI default exceeds α/2 in at
  least one of R2a and R2b (this is what the mode is for).
- E3. In R4 no expectation is registered for any method; results are reported.
- E4. Cost: ARCI round uses more launches than ARCI default at Δ = 0 in R1; how many more is
  reported, not predicted.

## What voids a reading

A bug found after the run that changes any number voids that table; the corrected run is
published next to the voided one with the fix. Nothing is rerun to change a seed.
