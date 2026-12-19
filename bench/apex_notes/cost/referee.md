# Referee report: universal expected-cost control (teams A and B)

**Verdict.** The core impossibility and coin results of both teams are correct. Five claims fail or need correction: A's Corollary 2.4, A's Proposition 2.9, A's Azuma numeric, one remark in A's Proposition 2.7, and B's corollary to Theorem 8. B's power numbers are right; A's e-process rows carry a grid error of up to 0.45 points. The largest gap is in both reports: neither modelled the predictable shifts u_i, and that changes what is forfeited on L1.

Scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/cost/referee/`: `kern.py`/`kern.out`, `power.py`/`power.out`, `power3.py`/`power3.out`, `chk3.py`. Seeds are my own (numpy 987654321, 424242, 555001); no repository stream was used and nothing in the repository was touched. I did not reproduce regime (iv), the adaptive coin optimum, B's Table C or the σ-stress tables.

## 1. Where the teams disagree, and who is right

| Item | A | B | Ruling |
|---|---|---|---|
| E-process ≥ 40, hard cap 9 | 8.1 / 16.8 / 30.3 | 7.9 / 16.5 / 29.9 | **B.** My grid (step 0.025): 7.85 / 16.46 / 29.84 at λ = 1.0. My Monte Carlo (10⁶ paths): 7.83 / 16.44 / 29.86. |
| Hard cap 10 | implied 9.1 / 19.2 / 34.3 | 8.9 / 18.7 / 33.8 | **B.** Mine: 8.87 / 18.71 / 33.76. |
| Naive coin (9 rounds + ½ of round 10) | 8.6 / 18.0 / 32.3 | 8.4 / 17.6 / 31.8 | **B.** Mine: 8.36 / 17.59 / 31.77. |
| No retirement, cap 20 | 19.1 / 41.4 / 67.5 | 19.2 / 41.6 / 67.7 | **B.** Mine: 19.16 / 41.57 / 67.65. |
| Clairvoyant bound E[min(1, 9.5/τ)] | 14.6 / 32.1 / 54.4 | 14.8 / 32.2 / 54.5 | **B.** Mine: 14.82 / 32.21 / 54.48 at λ = 0.8. |
| Regime (iii) | 16.1 / 33.1 / 55.0 | 16.8 / 34.0 / 56.0 | **Both, in different models.** One-sided: 16.82 / 34.10 / 56.02 (matches B). Two-sided, both wealths live: 16.22 / 33.27 / 55.19 (A is 0.1 to 0.2 low). |
| (t, wealth)-state rules on L1 | Prop 2.9: may continue at round 9 if W₉ ≥ 40^0.9 | Cannot continue past round 9 on any ray | **B.** See 2.9 below. |
| Order of rounds as a "natural coin" | Carries no power | Budget is transferable within an orbit | **B on substance.** A's remark holds only for the specific rule of Theorem 2.5. |
| Constant slow laws are forfeited | Cor 2.4, "proved" | Same example, "wealth grows slowly" | **Both wrong for the real kernel.** See section 2. |

## 2. Main new finding: the shifts u_i overturn Corollary 2.4

Both teams computed constant-path growth with u ≡ 0. The kernel allows predictable shifts with Σu = 0, and `bench/SLACK_PROTOCOL.md` says the repository projects them with a positivity floor of 3/64.

On a constant path every D_i is known after one round. Shifting towards the observed pattern equalizes the per-task terms and removes most of the quadratic penalty.

Best one-round log-growth, optimized over integer stake a ≤ 64 and a two-level shift (`kern.out`, rows K4). Thresholds are ln 40 at n = 100 and ln 72 (PASS) or ln 50 (BLOCK) at n = 200.

| n, m | Tasks lost every round | Direction | u = 0: growth, rounds to cross | Shifts, floor 3/64: growth, rounds |
|---|---|---|---|---|
| 100, 0.02 | 1 | PASS | 0.312, 12 | 0.952, 4 |
| 100, 0.02 | 3 | BLOCK | 0.2215 (a = 33), 17 | 0.523, 8 |
| 100, 0.03 | 2 | PASS | 0.194, 20 | 0.946, 4 |
| 100, 0.03 | 4 | BLOCK | 0.156, 24 | 0.511, 8 |
| 200, 0.02 | 3 | PASS | 0.140, 31 | 0.954, 5 |
| 200, 0.02 | 5 | BLOCK | 0.118, 34 | 0.503, 8 |
| 200, 0.03 | 5 | PASS | 0.091, 48 | 0.948, 5 |
| 200, 0.03 | 7 | BLOCK | 0.082, 48 | 0.495, 8 |

- The u = 0 column reproduces A's C2 table exactly (0.2215 at a = 33, 17 rounds).
- These are the slowest non-null constant paths: with nm an integer, the edge |k − nm| is at least one task per round.
- With one learning round and zero gain in round 1, the BLOCK cases cross at round 9 exactly; the PASS cases cross at round 5 or 6.
- **Proved by computation, for the kernel as stated with floor 3/64:** every non-null constant path can be decided within 9 rounds. Theorem 2.3 therefore forfeits nothing by itself.
- The BLOCK side has no slack: 8 × 0.495 = 3.96 against ln 50 = 3.91. It also needs a predictor that commits fully after one round, which may cost power on noisy laws. I did not test that.
- The Gaussian σ-stress tables (A 4.3, B Table D) hold a fixed stake while the noise falls. In the real kernel, low noise means predictable data, which means fast growth if stakes and shifts adapt. Those tables diagnose the current stake rule; they are not an obstruction on L1.

What remains hard on L1 is a different family: bounded-multiplier laws with real noise. Example at n = 100, m = 0.02: two tasks always lose and a third loses with probability ½ (true loss 2.5 points, i.e. 1.25m). Each event multiplies wealth by at most about 2, so six or more events are needed, and P(Bin(9, ½) ≥ 6) = 25%. This is an argument, not a simulation.

## 3. Consolidated theorems

Notation: T is the number of rounds, N = 1 + 2T, S_t is the coin survival function, L1 ⊂ Lx (exchangeable rounds) ⊂ L3, and L1 ⊂ L2 ⊂ L3.

### Hard cap

| # | Statement | Status |
|---|---|---|
| H1 (A 2.1, B Thm 1) | If the class contains every path point mass and T is deterministic: sup E[N] ≤ 20 ⇔ T ≤ 9 everywhere ⇔ sup E[N] ≤ 19. | PROVED |
| H2 (A 2.2, B Thm 2) | Every path point mass is in L2 (a product of Dirac masses is a product law). So H1 holds over L2, and for any policy sup over L2 of E[N] = sup over L3 = 1 + 2 max_ω Σ_t S_t. | PROVED |
| H3 (A 2.3, B Lemma 3) | Point masses in L1 are exactly the constant paths; hence T ≤ 9 on every constant path. A cylinder event has sup-probability 1 over L1 iff it contains a constant prefix. sup P(first t rounds not all equal) = 1 − 4^(−n(t−1)). | PROVED |
| H4 (A Cor 2.4) | "Any deterministic L1-universal policy is INCONCLUSIVE with certainty on 3-of-100-always-regress." | **FALSE as stated.** True only for policies with u ≡ 0 (section 2). |
| H5 (A 2.5, B Thm 4) | T = 9 + 1{s₂ > s₁} has sup over L1 (and Lx) of E[N] ≤ 20 and exceeds the cap with positive probability. The variant 9 + 11·1{s₁<s₂<s₃<s₄} has E[T] ≤ 9.458. | PROVED. My simulation: P(s₂ > s₁) ≤ 0.473, four-chain ≤ 0.029. |
| H6 (A 2.6, B Thm 5) | sup over Lx of E[T] = max over multisets of the mean of T over orderings. Sufficient for L1, exact for Lx. | PROVED |
| H7 (A 2.7, B consequence 4) | L1 allows strictly more than Lx. | PROVED WITH CORRECTION. A's bound 9·(7/8)⁷/8 = 0.442 is right. A's remark that the orbit average "is 10" is wrong: on the multiset with 18 copies of x and 2 of y it is 9 + 198/380 = 9.521, which still exceeds 9.5. B's example (9.526) is correct. |
| H8 (A 2.9) | Wealth-state rules: "continue at round 9 only if W₉ ≥ 40^0.9". | **FALSE.** A ray with ln 40/10 ≤ g < ln 40/9 is uncrossed at round 9, runs round 10 and crosses there, giving T = 10 and N = 21 under a point mass. Correct statement: every uncrossed round-9 state reachable by a constant path must stop. B's version is right, conditional on reachability. |
| H9 (A's sufficiency remark) | "Order-based policies can be replicated by multiset policies with an external coin." | PROVED WITH CORRECTION. True via transitive sufficiency of the prefix multiset. It does not make H6 powerless: the orbit condition permits evidence-dependent continuation. |

**Central question, answered.** Over L1 a deterministic policy can exceed the cap with a proved universal mean bound (H5). No policy with competitive power has a proved L1 bound. The characterization of L1-feasible rules is OPEN.

### Coin

| # | Statement | Status |
|---|---|---|
| C1 (A 3.1, B Thm 6) | sup over L2 or L3 of E[N] ≤ 20 ⇔ Σ_t S_t(ω) ≤ 9.5 on every path. Any predictable non-increasing S in [0,1] is realized by one uniform U. | PROVED |
| C2 (A 3.2, B 7c) | S_τ ≤ min(1, 9.5/τ), tight. | PROVED |
| C3 (A's V, B) | Validity is unchanged by the coin (Ville in the enlarged filtration). | PROVED |
| C4 (information) | The cost bound survives a nature that sees which rounds are launched. It fails only if nature sees U itself. | PROVED WITH CORRECTION. B assumed full independence, which is stronger than needed. Given {T ≥ t}, P(T ≥ t+1) = S_{t+1}/S_t however round t was chosen. |
| C5 (B 7a) | Non-adaptive optimum is two-level, S = (1^k, c^(H−k), 0…). | PROVED. My value: 9.10 / 19.75 / 33.18. |
| C6 (A's Azuma) | P(ΣN ≥ 20K + λ) ≤ exp(−λ²/(800K)). | Formula PROVED; **numeric FALSE.** At K = 100, λ = 240 the bound is 0.49, not 5%. The 5% level needs λ ≈ 490. |

### Supermartingales and budgets (exact kernel)

With y = D + m − u, κ₊ = a₊/(64(1−m)), κ₋ = a₋/(64(1+m)): f₊ = 1 + κ₊y, f₋ = 1 − κ₋y.

| # | Statement | Status |
|---|---|---|
| S1 | f₊f₋ = 1 + (κ₊ − κ₋)y − κ₊κ₋y² ≤ 1 + (κ₊ − κ₋)²/(4κ₊κ₋). | PROVED. Numeric error 6e−16. |
| S2 | Balanced stakes (κ₊ = κ₋; only (49, 51) at m = 0.02, none at m = 0.03): W₊W₋ is non-increasing on every path. | PROVED. No violation in 18,000 random laws. |
| S3 | Equal stakes a₊ = a₋: per-task cap is exactly 1/(1 − m²), independent of the stake. Over 20 rounds W₊W₋ ≤ (1 − m²)^(−20n) = 2.23, 4.95, 6.05, 36.7 for (n, m) = (100, .02), (200, .02), (100, .03), (200, .03). | PROVED WITH CORRECTION. A's "1.82 to 4.96" is not a range over designs: 1.82 is the a = 32 value at n = 100, and the envelope there is 2.23 (attained at a = 64). |
| S4 | The geometric mean √(W₊W₋) is a universal supermartingale only when balanced (and then it is pathwise decreasing, so useless for cost). Unbalanced, its expectation exceeds 1 under some product laws. (W₊ + W₋)/2 is not a supermartingale under any alternative. | PROVED. Random laws: geometric mean > 1 in 414 of about 6,000 draws at n = 100; mixture > 1 in 2,292. |
| S5 (A 5.2) | If the sign of Σ_i E[D_i + m | past] is constant (includes L1), at least one wealth is a supermartingale. So P(both ever ≥ c) ≤ W₀/c. | PROVED. Each wealth respected its null in every draw; both sub-martingale at once never occurred. |
| S6 (B Thm 8) | A process that is a supermartingale under every law of L2, or of L1 (even full-support laws only), is non-increasing on every path. | PROVED |
| S7 (B's corollary) | "No Ville or Markov argument can make any event universally rare." | **FALSE as worded.** S5 is a Ville argument with a law-dependent choice of process. Correct version: no single process works; correct-side slow growth is not rare; and by S6 no conditional-drift (Lyapunov) proof of an L1 cost bound exists beyond the hard cap. Any L1 proof must be unconditional. |
| S8 (A 5.3) | Wald band: E[T] ≤ (ln 40 + overshoot)/g for i.i.d. increments. | PROVED (standard). The overshoot constant for the real kernel is not computed. |
| S9 (A 5.4) | Over L2, a data-measurable replenishment with non-positive conditional mean under every law is ≤ 0 surely. | PROVED |
| S10 (A 5.6) | Ledger: N_k ≤ 19 + A_{k−1}, A_k = A_{k−1} + 20 − N_k gives ΣN ≤ 20K + B₀ on every sequence, with validity intact. | PROVED (the bound is in fact 20K + B₀ − 1). |
| S10′ (mine) | With a capped bank, A_k = min(C, A_{k−1} + 20 − N_k), every window of K consecutive campaigns satisfies ΣN ≤ 20K + C. | PROVED: N_k ≤ 20 + A_{k−1} − A_k, then telescope. |
| S10″ (mine) | Uncapped ledger on an i.i.d. stream whose untruncated mean is below 20: credit drifts to infinity, so truncation binds only finitely often almost surely. | PROVED (law of large numbers). If the mean is above 20, truncation binds a positive fraction of the time. |

## 4. Corrected power-price table

Gaussian model, X_t ~ N(ν/√10, 1), wealth exp(λx − λ²t/2), threshold 40, best λ on a 0.1 grid. Power in %, for ν = 1.1 / 1.6 / 2.1. Rows marked "mine" were recomputed; the fixed-sample and e-process cap rows are certified by my Monte Carlo to about ±0.05.

| Regime | Cost guarantee | Power | Source |
|---|---|---|---|
| K10-like z-test, 10 rounds, 1.96 | 20 fixed (Gaussian level only) | 19.5 / 35.9 / 55.6 | mine |
| z-test, hard cap 9 | 19, all laws (Gaussian level only) | 18.0 / 32.9 / 51.3 | mine |
| z-test, coin half 9 / half 10 | 20 per path | 18.7 / 34.4 / 53.4 | mine |
| E-process, hard cap 9 (λ = 1.0) | 19, L3 | 7.9 / 16.5 / 29.8 | mine |
| E-process, cap 10 (infeasible, 21) | 21 | 8.9 / 18.7 / 33.8 | mine |
| Naive coin (1⁹, ½) | 20 per path, L3 | 8.4 / 17.6 / 31.8 | mine |
| Best non-adaptive two-level coin | 20 per path, L3 | 9.1 / 19.8 / 33.2 | mine |
| Adaptive coin optimum | 20 per path, L3 | 10.1 to 10.2 / 21.7 to 21.9 / 38.1 to 38.4 | A and B; not reproduced; both are lower bounds |
| Clairvoyant ceiling, any coin rule with this wealth | not attainable | ≤ 14.8 / 32.2 / 54.5 | mine |
| (iv) every Gaussian drift, one-sided | 20, unit-noise drifts only | 15.3 / 33.2 / 55.9 | B; not reproduced |
| (iv) every Gaussian drift, two-sided | same | 14.9 / 32.4 / 54.7 | A; not reproduced; likely 0.2 to 0.5 low |
| (iii) design law only, one-sided | 20 at one law | 16.8 / 34.1 / 56.0 | mine |
| (iii) design law only, two-sided | 20 at one law | 16.2 / 33.3 / 55.2 | mine |
| E-process, no retirement | 41 | 19.2 / 41.6 / 67.7 | mine |

Worst-drift mean rounds of my (iii) rules: one-sided 10.97 / 9.83 / 9.50, two-sided 10.51 / 9.74 / 9.51, all at drift 0.60 to 0.64 per round. That confirms both teams' location of the binding drift. B's text quotes 10.8 for ν = 1.1, which is the λ = 0.9 rule; the best-stake rule (λ = 0.7) reaches 10.97 rounds, about 22.9 launches.

**Price of universality, in points against one-sided (iii):**

| Definition | ν = 1.1 | ν = 1.6 | ν = 2.1 |
|---|---|---|---|
| (iv), unit-noise drifts only (B) | −1.5 | −0.9 | −0.1 |
| Adaptive coin, L2/L3 (B's values) | −6.7 | −12.4 | −17.9 |
| Deterministic hard cap, L2/L3 | −9.0 | −17.6 | −26.2 |

In this model the clairvoyant ceiling (14.8 / 32.2 / 54.5) is below the K10-like z-test (19.5 / 35.9 / 55.6). So with a single-stake wealth, no coin rule that is universal over L2 or L3 matches the z-test in this model. The model gives K10 a validity it does not have and omits the shifts, so use differences between rows, not levels.

## 5. Strongest remaining ideas

### 5.1 Single-campaign, deterministic, L1: an orbit-budget rule with a finite certificate

This is the only route to "mean ≤ 20 under every law of a named class, deterministic, with depth" that is not already closed.

- H6 gives an exact, checkable condition: orbit-mean of T ≤ 9.5 on every multiset of rounds. It is sufficient for L1.
- Section 2 removes the constant-path forfeiture once shifts adapt.
- S7 says the proof cannot be a drift argument; an orbit (permutation) argument is unconditional and is allowed.

What would have to be proved:

1. **Reduction to scalars.** Freeze stake and shifts over epochs (for example rounds 1–3 learn, 4–9, 10–20). Within an epoch the log-wealth increments are i.i.d. under L1, hence exchangeable given the past, and H6 applies to a multiset of at most 20 real numbers.
2. **Extremal lemma (conjecture).** For retirement boundaries monotone in the increments, the multisets that maximize the orbit-mean of T are two-valued, {a^j, b^(20−j)}. If true, feasibility is a three-parameter search. This is the Bernoulli-noise family of section 2.
3. **A dispersion-aware boundary.** A t-statistic gate fails: a near-constant multiset with slow growth makes every ordering look promising, so its orbit-mean is about 20. The rule must stop such multisets at round 9 and allow depth only when the projected crossing time, given observed spread, fits the remaining orbit budget.
4. **Power.** Solve the optimal orbit-feasible rule in the Gaussian model, then on the real kernel. Expected to land between the coin row and row (iv); not computed by anyone.
5. **Predictor check.** Confirm on the real kernel that learn-then-commit shifts put every low-noise L1 law either at the null boundary or across 40 by round 9, without hurting diffuse-law power.

### 5.2 Stream of campaigns: capped-bank ledger (already proved)

- S10′ gives a deterministic window bound under every law and every adversary, with no coin and validity intact.
- S10″ says it costs nothing asymptotically when the realized mix averages below 20.
- It is the only construction that is proved over L3 and plausibly keeps the full advantage. It is a statement about averages over campaigns, not about one campaign's mean.
- To do: simulate truncation frequency and power loss on the benchmark mix and the out-of-family suite for a bank cap C between 20 and 100.

### 5.3 Fallback: two-number contract

Keep "mean ≤ 20 on the declared family (measured)" and add "≤ B launches in coin-expectation on every campaign under every law (proved by C1)". B's Table C puts B between 25 and 31 for parity with (iv); I did not verify that table.

## 6. Limits of this review

- Everything in section 4 is the one-dimensional Gaussian model with a constant stake.
- The section 2 table uses an oracle two-level shift from round 2 and my reading of the 3/64 floor as a lower bound on every per-task factor. I did not run the repository's predictor.
- Regime (iv), the adaptive coin optimum, Table C and the σ-stress tables are taken from the teams.
- An earlier version of my (iii) check evaluated power at the nearest grid drift instead of the design drift and read 0.6 points low; `power3.out` is the corrected run and `power.out` should be ignored for the (iii) rows only.