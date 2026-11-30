# Registration, study Bench-1: ARCI's check-change rule against other comparison methods, at the same error budget, with and without correlated failures

Registered on 30 Nov 2026 before any simulation of this study ran; revised the same day,
still before any simulation ran, after the consultant's review (the first version is in this
file's history). Decision D-44. Code: `bench/compare_gates.py` on branch `v3/next-3.5`; its
commit hash is added to this file in one commit before the first run, and nothing else in
this registration changes after that. Base seed 20261130; each cell's seed is derived from
the base seed and the cell's name by SHA-256, printed in the output.

## Question

How often does each method give a wrong verdict, an INCONCLUSIVE or a decision, and at what
cost in launches, when old and new versions of an agent are compared on the same tasks, under
independent outcomes and under correlated failures?

## Setting

- 20 tasks; per campaign, each task's old pass probability `p_i` is drawn from Beta(9, 1);
  the new one is `p_i + Δ_0`, clipped to [0, 1].
- Margin δ = 1/10, α = 1/20. Budget: 100 rounds, i.e. **201 launches** (1 discovery + 2 per
  round), 4000 evaluated arm-task outcomes, the same for every method.
- **Ground truth per campaign.** The truth is the registered-suite mean difference **after**
  the regime's shocks and any clipping, `θ = (1/20) Σ_i E[d_i]`, computed exactly from the
  campaign's `p_i`, `Δ_0` and the shock law. A PASS is wrong when `θ <= -δ`; a BLOCK is wrong
  when `θ >= -δ` (both are wrong at equality).
- **Cells by target θ**: 0, −0.03, −0.05, −0.10 (the margin), −0.20. For each campaign `Δ_0`
  is solved exactly (it is linear in the shock laws below; clipping is checked and the
  campaign redrawn if any `p_i + Δ_0 < 0`, with the redraw count reported) so that `θ` equals
  the target.
- **Outages are scored failures**, not infrastructure errors, so no method's error tolerance
  is triggered (the harder case for validity).

## Regimes

- **R1 independent**: all arm-task outcomes independent given the `p_i`.
- **R2a both-arms round shock**: each round independently, with probability 0.05, every task
  fails on both arms.
- **R2b one-arm round shock**: each round independently, with probability 0.05, every task
  fails on one arm, old or new with probability 1/2 each.
- **R3 within-round correlation**: in each round, the 40 arm-task outcomes are thresholded
  from a Gaussian vector with all pairwise correlations ρ in {0.25, 0.6} (equicorrelated,
  across tasks and arms), rounds independent; each margin keeps its `p`.
- **R4 incident burst**: incidents as R2b (one arm, chosen at the start), each lasting 3
  rounds; when no incident is active, one starts with probability 0.05 at the start of a
  round; incidents do not overlap; campaigns start with none. Crosses rounds: no method is
  claimed valid here.

## Methods (same α, margin, budget; all methods see the same simulated outcomes per campaign)

1. **ARCI default**: version-1 rule (pairs, stakes {1/4, 1/2}, threshold 2/α, looks at round
   ends). The float implementation is checked against the exact implementation
   (`arci.suite_stats`) on 200 campaigns per R1 cell, including equality at the threshold.
2. **ARCI round**: record 0025's `cluster: round`, checked the same way against
   `arci.change_rule` once that exists; until then against an exact reference in the bench
   code.
3. **Tango**: Tango's (1998) score interval for the paired difference of proportions, 95%
   two-sided, no continuity correction, computed once at the full budget on the 2000 pairs;
   PASS if the lower bound > −δ, BLOCK if the upper bound < −δ, else INCONCLUSIVE. A table
   where the interval is undefined gives INCONCLUSIVE.
4. **Exact McNemar** (a different question, reported separately and excluded from margin
   rankings): exact binomial test on discordant pairs of the no-difference null, one-sided at
   α/2 each way, at the full budget; "worse" or "better" or "no difference shown".
5. **Paired round bootstrap**: resample the 100 rounds with replacement (each keeps its 20
   pairs), 2000 resamples, percentile 95% interval of the mean difference, rule as Tango.
6. **Bayesian sequential (working model)**: independent Beta(1, 1) priors on each arm's pooled
   pass rate, ignoring pairing and heterogeneity (labelled so); at every round end
   P(p_new − p_old > −δ | data) by 4000 posterior draws (seeded); PASS above 1 − α/2, BLOCK
   below α/2.
7. **O'Brien-Fleming group-sequential**: looks after rounds 20, 40, 60, 80, 100 (information
   fractions 0.2 to 1.0); statistic `z = (mean round difference + δ) / se`, se from the sample
   variance of round-mean differences (rounds as units); one-sided boundaries
   `2.040 / sqrt(t)` for each direction (PASS on `z >= b_k`, BLOCK on `-(mean + δ)/se >= b_k`);
   first crossing stops; zero sample variance is replaced by `1/(2·rounds)²`.

## Reported

For every cell: wrong PASS, wrong BLOCK, INCONCLUSIVE and decisive rates; mean and
90th-percentile launches, with INCONCLUSIVE charged the full 201; mean decision round. Tables
per regime and one figure of wrong-verdict rates by regime.

## Campaign counts

2000 per cell, except **10000** for the validity cells: ARCI default and ARCI round at
θ = 0 (wrong BLOCK) and θ = −δ (wrong PASS) in R1, R2a, R2b and R3 (both ρ).

## Reading rule (fixed now)

For a wrong-verdict rate with bound α/2 = 0.025, using the one-sided 97.5% Clopper-Pearson
bounds of the cell:

- **controlled** if the upper bound is ≤ 0.035 (bound plus a tolerance of 0.01);
- **violated** if the lower bound is > 0.025;
- **indeterminate** otherwise.

## Registered expectations (checked and published whichever way they go)

- **E1.** In R1, ARCI default and ARCI round read **controlled** for both wrong-verdict rates.
- **E2.** In R2a, R2b and both R3 cells, ARCI round reads **controlled** for both rates; ARCI
  default reads **violated** in at least one of R2a and R2b (Holm over those two at 0.05).
- **E3.** R4: descriptive only.
- **E4.** At θ = 0 in R1, the paired difference in mean launches between ARCI round and ARCI
  default (INCONCLUSIVE charged at 201) is reported with a 95% interval.

## What voids a reading

A bug found after the run that changes any number voids that table; the corrected run is
published next to the voided one with the fix. Nothing is rerun to change a seed.

## Code fixed for the run

`bench/compare_gates.py` and `bench/count_bench.py` at commit `2b03f47e1bf75b0fce578331aa412c5be2010298` on branch
`v3/35-bench`, pushed before the first full run.
