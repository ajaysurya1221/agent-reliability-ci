# Result, study Bench-1: ARCI's check-change rule against six other comparison methods, with and without correlated failures

## Read this first

- **Independent outcomes (R1).** ARCI's default rule kept both wrong-verdict rates within its
  bound at the margin: 1.42% wrong PASS and 1.64% wrong BLOCK in 10,000 campaigns each (bound
  2.5%). With no real change it decided in 17.9 launches on average, against 55.3 for
  O'Brien-Fleming and the full 201 for the fixed-size methods (Tango, paired bootstrap). The
  Bayesian working model decided fast but gave 17.6% wrong PASS and 15.8% wrong BLOCK at the
  margin.
- **One arm's launch hit by an outage (R2b).** The default rule broke. With no real change it
  gave a wrong BLOCK in 5.75% of campaigns; at the margin, 22.9% wrong PASS and 26.8% wrong
  BLOCK. Tango also broke (14.7% and 14.4%), as did the Bayesian working model; the paired
  bootstrap and O'Brien-Fleming broke in the BLOCK direction. Round mode (record 0025) stayed
  within its bound in every shock and correlation regime.
- **Correlation inside a round (R3).** The default rule broke at the margin (ρ 0.25: 4.94%
  wrong PASS, 4.15% wrong BLOCK; ρ 0.6: 17.6% and 10.8%). Tango broke too (5.15% and 3.85%;
  9.3% and 8.1%); the paired bootstrap and O'Brien-Fleming broke in one direction each. Round
  mode stayed within its bound.
- **The price of round mode.** With no real change and independent outcomes it needed 145.7
  more launches than the default on average (95% interval 145.4 to 146.1), and near the margin
  it almost always ended INCONCLUSIVE. It suits campaigns where a shared failure is a real risk
  and launches are cheap.
- **Incidents spanning several rounds (R4).** No method was claimed valid here, and none was:
  at the margin even round mode gave 5.6% wrong PASS; the default gave 44%.
- Both registered expectations held: **E1** (both ARCI modes controlled in R1) and **E2**
  (round mode controlled in R2a, R2b and both R3 cells; the default violated in R2b after Holm).
  E4 is reported above; E3 is descriptive.
- These are simulations of a 20-task suite with the registered laws, not measurements of real
  agents. They show what each method guarantees under each kind of dependence, not how often
  real suites have that dependence.

## Registration and run

- Registered 30 Nov 2026 before any simulation (`PREREGISTRATION-bench-1.md`, commits
  `ec101aa` and `44b25a1`); the code commit `2b03f47` was fixed in the registration
  (`d6650eb`) before the full run.
- Full run: 140,000 campaigns, 2,616 seconds on four processes. An independent recount
  (`bench/count_bench.py`, which does not import the simulator) reproduced every table number
  and the figure.
- Both fast ARCI implementations matched the exact implementations on verdict and stopping
  round for 200 campaigns per R1 cell, including equality at the threshold.
- How the builder read three points the registration left open (stated before the run's
  numbers were seen): in the validity cells all seven methods share the first 2,000 campaigns
  and the two ARCI methods continue to 10,000; R4's truth averages incident occupancy over the
  100-round horizon from an inactive start; for E2, the two directions within a regime are
  Bonferroni-combined, then Holm runs across the two shock regimes.

## Why R2a (both arms hit) did not break the default rule

When an outage fails every task on both arms, each pair in that round is a tie. The study
defines the truth after the shocks, so those ties are part of the true mean difference the
campaign is asked about, and the default rule stayed within its bound (1.89% and 1.98% at the
margin). The contract's common-mode example (`docs/STATISTICS_SUITE.md`) uses a different
construction and should not be compared number for number.

## Evidence

- `bench-1/RESULT-tables.md`: every cell (wrong PASS, wrong BLOCK, INCONCLUSIVE, decisive
  rate, mean and 90th-percentile launches, mean decision round), with Clopper-Pearson bounds
  and the reading (controlled, violated, indeterminate).
- `bench-1/wrong-verdicts.svg`: wrong-verdict rates by regime.
- `bench-1/results.json.gz` (SHA-256 of the uncompressed file in `results.json.sha256`): every
  campaign's record, for recounting.
- Code: `bench/compare_gates.py` and `bench/count_bench.py` at `2b03f47`.
