# theory-a: universal expected-cost control, first-principles theory

All scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/cost/theory-a/`. Nothing in the repository was touched. The one Monte Carlo check uses my own seed (numpy `default_rng(20261217)`); everything else is deterministic grid numerics. I took the kernel from the brief and did not re-derive it from `bench/slack_stop_state.py`.

**Headline results**

- **L2 and L3, deterministic:** universal mean ≤ 20 forces a hard stop after 9 rounds (N ≤ 19). Proved.
- **L1, deterministic:** the hard cap is not forced; a policy that runs past round 9 with sup E[N] ≤ 20 exists. But every constant path must still stop by round 9, so slow deterministic laws (e.g. 3 of 100 tasks always regress, m=2) can never be decided. Proved.
- **Committed coin:** the constraint becomes a per-path budget of 9.5 expected rounds, and P(reach round τ) ≤ 9.5/τ. Proved.
- **Power price in a Gaussian model:** the per-law universal bound (Kiefer–Weiss type) costs only 0.3 to 1.2 points against the current regime, but it holds only for unit-noise laws and breaks to 31–41 launches under low noise. The optimal coin costs 6 to 17 points; the hard cap costs 8 to 25.
- **Evidence-funded continuation:** nothing in the wealth processes bounds slow correct-side growth under any class. With balanced stakes W⁺·W⁻ is non-increasing on every path, but that only rules out both sides being high.
- **Best route to a proved bound without the power loss:** a deterministic cross-campaign launch ledger (ΣN ≤ 20K + B₀ on every sequence). It needs pooling across campaigns, and its power is not yet simulated.

---

## 1. Formal setup

**Data.** Ω = ({0,1}²)ⁿ is one round (old and new outcome for each of n tasks). A path is ω = (ω₁,…,ω₂₀) ∈ Ω²⁰, with F_t = σ(ω₁..ω_t). The discovery launch is in F₀.

**Deterministic policy.** A stopping time T: Ω²⁰ → {0,…,20}, with {T ≥ t} ∈ F_{t−1} (round t is launched on the strength of rounds < t), plus F_T-measurable verdicts and predictable stakes. Cost is N = 1 + 2T ∈ {1,3,…,41}.

**Randomized policy (committed coin).** U ~ Unif[0,1] is drawn before the campaign, with each round's conditional law given (F_{t−1}, U) equal to that given F_{t−1}. T is a stopping time of G_t = F_t ∨ σ(U). Its survival function is S_t(ω_{<t}) = P_U(T ≥ t | ω_{<t}); it is F_{t−1}-measurable, lies in [0,1], and is non-increasing in t along every path.

Conversely, any such S is realized by T = max{t : U ≤ S_t}. A deterministic policy is the case S ∈ {0,1}.

**Classes of laws on Ω²⁰** (L1 ⊂ L2 ⊂ L3):

- **L0:** the 1,084 benchmark laws.
- **L1:** task i has a fixed law p_i on {0,1}²; tasks are independent and rounds i.i.d.
- **L2:** conditional on F_{t−1}, round t is a product law over tasks, chosen as an arbitrary measurable function of the past. This is the class under which the wealths are supermartingales under the nulls.
- **L3:** all laws on Ω²⁰; an adaptive adversary is a kernel sequence, i.e. an element of L3.
- **E (auxiliary):** laws invariant under permutations of the 20 rounds. L1 ⊂ E ⊂ L3.

**Basic identity (I).** For any policy and any law P under which U is independent of ω:

E[T] = Σ_{t=1}^{20} P(T ≥ t) = E_P[ Σ_t S_t(ω_{<t}) ].

Proof: P(T ≥ t | F₂₀) = S_t(ω_{<t}) by independence of U; sum over t. ∎

**Validity with a coin (V).** If each round's conditional law given (F_{t−1}, U) is a null product law, then W_t is a G-supermartingale and T is a G-stopping time, so Ville's inequality applies unchanged. Validity survives even if nature learns U. Cost bounds do not: they need U hidden from nature until used.

---

## 2. Hard-cap theorems

**Theorem 2.1 (L3, deterministic).** Let C be any class containing every point mass δ_ω. For deterministic T, the following are equivalent:

- sup_C E[N] ≤ 20
- T ≤ 9 everywhere
- N ≤ 19 surely
- sup_C E[N] ≤ 19

Proof. E_{δ_ω}[N] = 1 + 2T(ω) is an odd integer, and it is ≤ 20 iff T(ω) ≤ 9. Conversely, if T ≤ 9 everywhere then E_P[N] ≤ 19 for all P. ∎

So "mean ≤ 20" permits exactly "at most 9 rounds, always". The last launch of slack cannot be used deterministically, and sup E[N] can never fall in (19, 20].

**Theorem 2.2 (L2 equals L3 for cost).** Every δ_ω is in L2. Hence for every policy, deterministic or randomized:

sup_{L2} E[N] = sup_{L3} E[N] = 1 + 2 max_ω Σ_t S_t(ω_{<t}).

Proof. The kernel "round t equals ω_t with probability 1" is a product of point masses over tasks, hence a product law, so δ_ω ∈ L2. By (I), E_P[T] ≤ max_ω Σ S_t for every P ∈ L3, with equality at δ_{ω*}. ∎

Consequences:

- Every path has positive probability under some L2 law. A non-constant deterministic path is in L2 but not in L1.
- Within-round independence gives no protection, because degenerate task laws are product laws.
- L2 ≠ L3 as sets (two perfectly correlated fair tasks is not in L2), but the two are indistinguishable for worst-case cost.
- **Over L2, a deterministic policy must stop after round 9.** The class that validity is stated for is exactly as hard as "all laws".

**Theorem 2.3 (L1: necessary condition).** δ_ω ∈ L1 iff ω is constant (ω₁ = … = ω₂₀). Hence sup_{L1} E[N] ≤ 20 implies T(x,x,…,x) ≤ 9 for each of the 4ⁿ round values x.

Proof. Under i.i.d. rounds, a.s.-determinism of the path forces every round's marginal to be the same point mass. The converse is clear; then apply 2.1 to these point masses. ∎

On a constant path the wealth evolves deterministically, at a growth rate bounded by the kernel. `checks.py` section C2 computes the best fixed integer stake when k of n tasks have D = −1 every round and the rest D = 0:

| n | m | k | Best log-growth per round | First round with wealth ≥ 40 | Launches |
|---|---|---|---|---|---|
| 100 | 0.02 | 2 | 0 | never | — |
| 100 | 0.02 | 3 | 0.2215 (a=33) | 17 | 35 |
| 100 | 0.02 | 4 | 0.79 | 5 | 11 |
| 100 | 0.03 | 4 | 0.156 | 24 | never within 20 rounds |
| 200 | 0.02 | 6 | 0.443 | 9 | 19 |
| 200 | 0.03 | 8 | 0.312 | 12 | 25 |

On constant data the per-round factor is the same function of the stake every round, so no predictable stake sequence beats the best fixed stake.

**Corollary 2.4 (unavoidable loss, proved).** Any deterministic policy with sup_{L1} E[N] ≤ 20 returns INCONCLUSIVE with certainty on "3 of 100 tasks always regress, m = 2" (true loss 3 points > m). The same holds for every constant law whose crossing round is ≥ 10. This is the family behind the repository's 31-launch out-of-family cell.

**Theorem 2.5 (the hard cap fails on L1; explicit construction).** Let s_t be any real statistic of round t (say Σ_i D_i), and A = {s₂ > s₁} ∈ F₂. The deterministic policy T = 9 + 1_A satisfies sup_{L1} E[N] ≤ 20 and P(T = 10) > 0 under every L1 law for which s is non-degenerate.

Proof. Under L1, (ω₁,ω₂) is exchangeable, so P(s₂ > s₁) = P(s₁ > s₂) ≤ ½. Then E[T] = 9 + P(A) ≤ 9.5. ∎

Variants:

- T = 9 + 11·1{s₁<s₂<s₃<s₄} reaches round 20, with E[T] ≤ 9 + 11/24 < 9.5.
- Verified in `checks.out` C3 on six L1 laws: E[T] between 9.000 (degenerate) and 9.482.

**Theorem 2.6 (exact characterization over exchangeable laws).** For deterministic T:

sup_{P∈E} E_P[T] = max_ω (1/20!) Σ_π T(πω).

So "orbit-average of T ≤ 9.5 for every path" is sufficient for L1, and necessary and sufficient for E.

Proof. (≤) By invariance, E_P[T] = E_P[avg_π T(πω)] ≤ the maximum. (≥) The uniform law on the orbit of a maximizer is in E. ∎

The orbit of a constant path is a singleton, which recovers 2.3.

**Proposition 2.7 (L1 is strictly more permissive than E).** Let A = {among rounds 1..9, eight are equal and one differs}. Then sup_{L1} P(A) ≤ 9·max_p p⁷(1−p) = 9·(7/8)⁷/8 = 0.442. So T = 9 + 1_A is L1-feasible, although its orbit average is 10 on the orbits inside A.

Proof. With q the round-level law, P(A) = 9 Σ_x q(x)⁸(1−q(x)) ≤ 9 max_p p⁷(1−p). ∎

I.i.d. laws cannot concentrate on an atypical composition; that is a second universal source of rarity besides order symmetry.

**Proposition 2.8 (variation alone does not help).** For A_t = {first t rounds not all equal}:

sup_{L1} P(A_t) = 1 − 4^{−n(t−1)}.

Proof. P(all equal) = Π_i Σ_x p_i(x)^t ≥ Π_i 4^{1−t} by convexity, with equality at the uniform law. ∎

For n = 100, t = 9 the complement is 10^{−482}. Also, any event containing a constant path has sup_{L1} = 1. Probabilities are bounded away from 1 by asymmetry (order, 2.5) or atypical composition (2.7), not by variation.

**What the L1 escape is worth.**

- *The order of rounds is a data-borne coin.* Under L1 the multiset of observed rounds is sufficient for the law, and given the multiset the order is uniform (ancillary). So order-based continuation events are independent of everything informative about the law. By sufficiency, any policy using them can be replicated in law by a multiset-based policy with an external coin.
- That coin has quality ≤ ½ per comparison and quality zero on degenerate laws (ties).
- Theorem 2.5 is therefore a definitive counter-example to "hard cap is forced on L1", but not a source of power.
- *The real L1 freedom is per-law averaging* (Kiefer–Weiss). Under a fixed law, launches saved on early-retired paths can fund long paths under the same law. The constraint is E_θ Σ S_t ≤ 9.5 for each θ, not for each path. This is quantified in section 4(iv).
- *The limit is low-noise laws.* Near a constant law nothing is saved early and the path can be aimed into the continuation region. 2.4 and the measurements in 4.3 show that a region tuned for diffuse laws fails there.

**Proposition 2.9 (wealth-state policies, idealized).** Suppose the continuation decision depends only on (t, log-wealth), and the class contains, for each g in an interval, a law with log W_t = g·t surely. Then no ray {(t, gt)} may stay in the continuation region through round 10. In particular the retirement boundary must satisfy r(9) ≥ 9g for every g < log 40 / 10, i.e. continue at round 9 only if W₉ ≥ 40^{0.9} ≈ 27.7.

Proof: 2.3 applied to those laws. ∎

In the real kernel the attainable g values are discrete (C2 table); the statement holds at those values. Path-dependent policies that require an observed-variation certificate before continuing escape this proposition, but they remain bound by 2.3 and by near-constant laws.

**Answer to the central question.** Over L1 the hard cap is not forced (proved by construction). But every L1-universal deterministic policy must stop constant paths by round 9 and forfeit their decisions. Whether an L1-universal deterministic policy can keep near-(iii) power on diffuse laws is open: Gaussian evidence in section 4 says yes for unit-noise laws and no for low-noise laws.

---

## 3. Randomization

**Theorem 3.1 (coin over L3 or L2).** For a randomized policy, sup_{L3} E[N] ≤ 20 iff, for every path ω,

Σ_{t=1}^{20} S_t(ω_{<t}) ≤ 9.5.

Proof: Theorem 2.2. ∎

The feasible set is all predictable, non-increasing S ∈ [0,1] with a pathwise sum ≤ 9.5. This is a launch budget of 9.5 expected rounds per path, spent adaptively. Unused budget on one path cannot be moved to another.

**Corollary 3.2 (reach bound).** For every path and τ: P_U(T ≥ τ | ω) = S_τ ≤ min(1, 9.5/τ).

Proof: τ·S_τ ≤ Σ_{t≤τ} S_t ≤ 9.5. ∎

It is tight (S_t = 9.5/τ for t ≤ τ). So a verdict that needs τ rounds on a path is obtained with probability at most 9.5/τ:

- 56% for the 17-round constant law of 2.4;
- 47.5% for round 20.

**Feasible points.**

- Hard cap: S = 1 for t ≤ 9, then 0. Uses 9 of 9.5.
- Naive coin: the same, plus S₁₀ = ½. Uses all 9.5.
- Thin at round k, then run free: S = 1 to k, then q_k = (9.5−k)/(20−k). That is 0.475 at k=0, 0.344 at k=4, and 0.045 at k=9.

**Optimal allocation.** Maximize P_θ(verdict) (or a prior mixture) over predictable S, subject to 3.1 and the cap of 20.

- Recursive form: let β_t = (9.5 − Σ_{s≤t} S_s)/S_t be the remaining budget conditional on survival, and h the conditional continuation probability. Then β' = β/h − 1 with h ≤ min(1, β).
- Bellman equation: V_t(x, β) = max_h h·E[1{cross} + 1{no cross}·V_{t+1}(x', β/h − 1)].
- Solved in `coin.py`. The optimum thins early: S₁ ≈ 0.74 to 0.88. It keeps survival flat on strong paths, decays it to about 0.4 on flat paths, and keeps a 20-round horizon alive.
- It beats the hard cap by 2 to 8 points (section 4).

**What the guarantee means to a user.**

- The coin bound is: for this campaign, whatever its data (even adversarial), the expected launches over the policy's own coin are ≤ 20.
- It is stronger than a mean over an unknown law, because no modelling assumption is needed.
- By Azuma–Hoeffding on the centred costs (range 40), for K campaigns with independent coins: P(ΣN ≥ 20K + λ) ≤ exp(−λ²/(800K)), for any data sequence. For K = 100, exceeding 2,000 by 240 launches has probability ≤ 5%.
- It is weaker in one respect: a single campaign can still cost 41, and identical data can end differently.
- For auditability, commit to a hash of the coin with a salt before the discovery launch and reveal it at the end.

---

## 4. The power price (Gaussian model; measured, deterministic numerics)

**Model.**

- Round evidence X_t ~ N(μ, 1), x = ΣX_t, μ = ν/√10, where ν is the 10-round noncentrality in {1.1, 1.6, 2.1}.
- A K10-like z-test then has power 19.5%, 35.9% and 55.6%.
- Both directions share the boundary: PASS tests μ ≤ 0, BLOCK tests μ ≥ 0, so the problem is symmetric two-sided.
- Wealth: W⁺ = exp(λx − λ²t/2) with one stake λ per policy, verdict at W ≥ 40. The stake is a design variable over {0.5,…,1.2}. A three-stake mixture {0.5, 0.7, 0.9} is also reported.
- Budget: 9.5 rounds.

**Method.**

- Regimes (iii) and (iv) maximize ½[P_μ(PASS) + P_{−μ}(BLOCK)] by backward induction in the drift-0 reference measure with likelihood weights.
- (iii) uses one multiplier, found by bisection.
- (iv) puts multipliers on a drift grid over [−1.6, 1.6] (step 0.05), updated by multiplicative weights. Feasibility is checked on [−2, 2] at step 0.02. The Lagrangian dual gives a certified upper bound.
- Files: `power.py`, `power2.py`, `power2.out`, `coin.py`, `coin.out`, `coin_hi.out`, `sigma.py`, `sigma.out`.

A first run with the growth-optimal stake λ = μ (`power_v1_oracle_stake.out`) gave far lower power (7% at ν = 1.1 over 20 rounds). Over a 20-round horizon the stake must be about √(2·ln40/20) ≈ 0.6 to 0.8, so I made the stake a design variable.

### 4.1 Table (power in %, best single stake per regime)

| Regime | ν=1.1 | ν=1.6 | ν=2.1 | Max mean rounds over drift (launches); maximizing drift |
|---|---|---|---|---|
| K10-like: fixed 10 rounds, z ≥ 1.96 (no anytime validity) | 19.5 | 35.9 | 55.6 | 10 (21), constant |
| (i) Best level-1/40 test, hard cap 9 (z-test) | 18.0 | 32.9 | 51.3 | 9 (19) |
| (i′) Same with coin, half 9 / half 10 rounds | 18.7 | 34.4 | 53.4 | 9.5 (20) per path |
| (i″) Best level-1/40 test, hard cap 10 | 19.5 | 35.9 | 55.6 | 10 (21) |
| E-process ≥ 40, hard cap 9 (λ = 1.0) | 8.1 | 16.8 | 30.3 | 9 (19); μ = 0 |
| (ii) naive coin: 9 rounds + ½ of round 10 (λ = 1.0) | 8.6 | 18.0 | 32.3 | 9.5 (20) per path |
| (ii) **optimal per-path budget** (λ = 0.9) | 10.2 | 21.9 | 38.4 | 9.5 (20) per path |
| (ii) clairvoyant bound E[min(1, 9.5/τ)], not attainable | ≤ 14.6 | ≤ 32.1 | ≤ 54.4 | — |
| (iii) mean ≤ 9.5 at the design alternative only, cap 20 (λ = 0.8) | 16.1 | 33.1 | 55.0 | 10.50 (22.0) / 9.74 (20.5) / 9.51 (20.0); μ ≈ +0.60 to +0.64, ν₁₀ ≈ 2.0 |
| (iv) **mean ≤ 9.5 under every drift**, cap 20 (λ = 0.8) | 14.9 | 32.4 | 54.7 | 9.50 (20.0); μ ≈ ±0.64, ν₁₀ ≈ 2.0 |
| (iv) certified dual upper bound, same stake | 14.9 | 32.5 | 55.0 | — |
| (iv) one policy for all three ν (λ = 0.7) | 14.5 | 32.0 | 54.2 | 9.49; μ ≈ ±0.66 |
| (iv), three-stake mixture wealth | 13.5 | 30.4 | 52.4 | 9.50 |
| E-process, no retirement, cap 20 (λ = 0.7), not cost-feasible | 19.1 | 41.4 | 67.5 | 19.8 (40.6); μ = 0 |

All e-process rows have P₀(PASS) ≤ 0.013 < 1/40 (`power2.out`).

### 4.2 Price of universality (points of power)

| Definition of "universal" | vs regime (iii) | vs K10-like z-test |
|---|---|---|
| (iv) per-law mean, every drift, unit noise | −1.2 / −0.7 / −0.3 | −4.6 / −3.5 / −0.9 |
| (ii) optimal per-path coin (L2 and L3) | −5.9 / −11.2 / −16.6 | −9.3 / −14.0 / −17.2 |
| Hard cap 9 (L2 and L3 deterministic) | −8.0 / −16.3 / −24.7 | −11.4 / −19.1 / −25.3 |
| For reference, (iii) itself | 0 | −3.4 / −2.8 / −0.6 |

Reading:

- **The Kiefer–Weiss price is small.** A policy optimized for one alternative already has an almost flat cost profile in drift (maximum 10.5 rounds at ν₁₀ ≈ 2). Flattening it costs 0.3 to 1.2 points, and the duality gap is ≤ 0.3 points.
- **The worst-case drift is not the margin.** At μ = 0 the mean is about 6.2 to 6.6 rounds, because both sides retire. The worst case is a moderately strong alternative (ν₁₀ ≈ 2.0 to 2.2), where campaigns stay promising for a long time.
- **Per-path universality is expensive.** The hard cap loses half to two-thirds of the power of (iii); the optimal coin recovers roughly a third of that loss.
- **The Ville cost is larger than any of these.** At the same hard cap the threshold-40 e-process has about half the power of the z-test (16.8 vs 32.9). The 20-round horizon is what makes the e-process competitive, and that is exactly what per-path universality removes.
- **This model does not reproduce ARCI's +4.31 over K10.** In it, (iii) trails the z-test by 0.6 to 3.4 points, the same order as the measured −2.10 without balanced swaps. The lead comes from variance reduction, which is outside the model. Use the differences between regimes, not the levels.

### 4.3 Low-noise stress (the real L1 obstruction)

Increments N(μ, σ²) with σ < 1 model concentrated or near-deterministic laws: the wealth still moves by the same bounded rule, but with less noise. Maximum over μ of mean rounds for the ν = 1.6, λ = 0.6 policies (`sigma.out`):

| σ | (iii) policy: mean rounds (launches) | (iv) policy: mean rounds (launches) |
|---|---|---|
| 1.0 | 9.95 (20.9) | 9.45 (19.9) |
| 0.75 | 12.19 (25.4) | 11.63 (24.3) |
| 0.5 | 15.60 (32.2) | 15.08 (31.2) |
| 0.25 | 19.27 (39.5) | 19.21 (39.4) |
| 0 | 20 (41) | 20 (41) |

- This reproduces the repository's out-of-family breakage (up to 31.0) from first principles.
- The drift-universal policy (iv) is no more robust to low noise than (iii).
- Universality over drift is cheap; universality over (drift, noise shape) is not, and at σ → 0 it collapses to Theorem 2.3.
- I did not solve the (μ, σ)-minimax problem. By 2.9 its wealth-state version is close to a hard cap from round 9. A variation-certified, path-dependent version is the open design question.

---

## 5. Cost as a provable quantity

### 5.1 Evidence-funded continuation: what Ville can and cannot bound

Per-task factors, with y = D + m − u, α = a⁺/64, β = a⁻/64:

f⁺ = 1 + αy/(1−m), f⁻ = 1 − βy/(1+m).

**Proposition 5.1 (exact product identity).**

f⁺f⁻ = 1 + c·y − αβ·y²/(1−m²), with c = α/(1−m) − β/(1+m).

- With balanced stakes (c = 0, i.e. a⁺/a⁻ = (1−m)/(1+m)): f⁺f⁻ = 1 − κ²y² ≤ 1 surely, where κ = α/(1−m). So W⁺W⁻ is non-increasing on every path, under every law in L3. No probability is involved.
- In general: f⁺f⁻ ≤ 1 + c²(1−m²)/(4αβ) surely.

Proof: expand; complete the square. ∎

Numerics (`checks.out` C1, C1b):

- The identity holds to 6e−16.
- For m = 0.02 the only integer balanced pair is (49, 51). For m = 0.03 the ratio 97/103 does not fit under 64.
- Equal stakes a⁺ = a⁻ give a sure cap on W⁺W⁻ of 1.82 to 4.96 after 20 rounds at m = 0.02, and up to 36.7 at m = 0.03 with n = 200.
- Strongly unequal stakes give no useful cap, and E[f⁺f⁻] > 1 is attainable, so the product is not a universal supermartingale in general.
- (W⁺ + W⁻)/2 is not a universal supermartingale for any stakes: E[f⁺] > 1 under PASS alternatives.

**Proposition 5.2 (wrong-side rarity).** Let L2s ⊃ L1 be the L2 laws under which the sign of Σ_i E[D_i + m | past] never changes. Under every law in L2s at least one of W⁺, W⁻ is a supermartingale, so:

P(sup_t W⁺ ≥ c and sup_t W⁻ ≥ c) ≤ P(sup_t W^{wrong side} ≥ c) ≤ 1/c.

Under unrestricted L2 neither wealth needs to be a supermartingale.

**Verdict on construction (A).**

- Universally rare or impossible: the wrong side is promising; both sides are promising.
- Not rare, and what drives cost: the correct side grows slowly without crossing.
- Under an alternative the correct-side wealth is a submartingale-like process with growth g(θ) > 0. Any pathwise gate "continue while W_t ≥ γ(t)" that permits round 20 is followed surely by a deterministic law with matching growth (L2 always; L1 at the discrete g values of C2).
- So evidence-funded continuation yields a universal cost bound only if γ reaches 40 by round 9, which is a hard cap.
- 5.1 and 5.2 do support one modest proved statement. With balanced or equal stakes, a campaign is never promising on both sides, so the two-sided continuation cost is at most the larger one-sided cost, not their sum.

**Proposition 5.3 (Wald band; L1, fixed stake).** If the per-round log-wealth increments are i.i.d. with mean g and overshoot ≤ c̄, then for "stop at W ≥ 40 or log W ≤ −b":

- E[T] ≤ (ln 40 + c̄)/g for g > 0;
- E[T] ≤ (b + c̄)/|g| for g < 0.

So cost is provably ≤ 9.5 rounds outside the band −(b+c̄)/9.5 < g < (ln40+c̄)/9.5 ≈ 0.39 + c̄/9.5. Inside the band (slow growers, including the deterministic g = 0.22 law) only a cap, a coin or a ledger controls cost. This isolates the obstruction exactly; c̄ for the real kernel is not computed.

### 5.2 Budget process with replenishment

Let B_t = 9.5 − Σ_{s≤t} S_s + Σ_{s≤t} R_s, and require B ≥ 0. If E ΣR ≤ 0 then E ΣS ≤ 9.5.

**Proposition 5.4.** Over L2 or L3, a data-measurable replenishment with E[R_t | F_{t−1}] ≤ 0 under every law satisfies R_t ≤ 0 surely.

Proof: evaluate at point-mass kernels. ∎

So no free replenishment exists there. The only non-trivial universal replenishment is exogenous, and that is the committed coin: section 3 is the general solution, not a special case.

**Proposition 5.5.** Over L1, non-trivial data-measurable replenishments are:

- antisymmetric functions of rounds, such as f(ω_t) − f(ω_{t′}) (exactly mean zero), or any R with non-positive orbit average (Theorem 2.6);
- composition events (2.7).

They carry no information beyond the sufficient multiset, and they vanish on degenerate laws. Old-arm-only statistics are not mean-zero under any useful hypothesis, and arm-label symmetry fails under alternatives.

### 5.3 Construction (C): cross-campaign launch ledger (deterministic, pathwise, L3)

Keep a balance A_k across campaigns, with A₀ = B₀ ≥ 0. Run the usual policy for campaign k, hard-truncated at min(41, 19 + A_{k−1}) launches (rounded down to an odd number). Then set A_k = A_{k−1} + 20 − N_k.

**Theorem 5.6.** For every sequence of campaign data (any law, any adversary) and every K:

Σ_{k≤K} N_k ≤ 20K + B₀, and A_k ≥ 0.

Each campaign remains exactly anytime-valid.

Proof. Induction: N_k ≤ 19 + A_{k−1} gives A_k ≥ 1 ≥ 0, and telescoping gives the sum. For validity, the truncation level is a function of earlier campaigns, hence F₀-measurable for campaign k, and stopping only freezes wealth. ∎

- This turns the bound into a deterministic long-run average with no coin.
- It keeps regime-(iii)/(iv) behaviour whenever credit is available. Most campaigns retire early, so credit should accrue.
- It degrades to the hard cap (N ≤ 19 to 21) only when the stream is persistently made of slow growers. By 2.2 that loss is unavoidable for any universal rule.
- It can be combined with the coin to spend fractional credit.
- Caveat: it is a guarantee about a stream, not about one isolated campaign. With B₀ = 0 the first campaign is hard-capped.
- Its power under a realistic campaign mix is not yet simulated.

---

## 6. Summary

| Class | Deterministic: beyond 9 rounds with sup E[N] ≤ 20? | With committed coin | Status | Power price (Gaussian model, points vs (iii), ν = 1.1 / 1.6 / 2.1) |
|---|---|---|---|---|
| L0 (1,084 laws) | Yes; this is the current policy (maximum 19.76) | Yes | Measured in the repo; not a proof | 0 |
| L1, unit-noise diffuse laws | Yes: Kiefer–Weiss retirement boundary, cap 20 | Yes | Measured in the Gaussian model with certified dual bound; not proved for the real kernel | −1.2 / −0.7 / −0.3 |
| L1, all laws | Yes in principle (2.5, 2.7), but constant paths must stop by round 9 (2.3) and slow deterministic laws are forfeited (2.4). The diffuse-tuned boundary fails at low noise (4.3) | Per-law budget 9.5; a constant law needing τ rounds is decided with probability ≤ 9.5/τ | Counter-example and necessary condition proved; the optimal L1 policy and its power are open | Between −1 and the hard-cap row |
| E (exchangeable rounds) | Iff orbit-average T ≤ 9.5 (2.6) | Same plus coin | Proved | Not computed |
| L2 | No: T ≤ 9, N ≤ 19 (2.2) | Iff Σ_t S_t ≤ 9.5 on every path (3.1); reach(τ) ≤ 9.5/τ | Proved | Hard cap −8.0 / −16.3 / −24.7; optimal coin −5.9 / −11.2 / −16.6 |
| L3 (incl. adaptive adversary) | No (2.1) | Same as L2; the coin must be hidden from nature for cost, not for validity | Proved | Same as L2 |
| Any class, stream of campaigns | Ledger: ΣN ≤ 20K + B₀ pathwise (5.6) | Coin: ΣN ≤ 20K + O(√K) with high probability | Proved | Not yet measured |

**Not done, and caveats.**

- No (μ, σ)-minimax policy and no simulation on the real n-task kernel. Section 4 is a one-dimensional Gaussian abstraction; its levels are not ARCI's levels.
- Proposition 5.3's overshoot constant is not computed for the real kernel.
- The ledger's power on a realistic campaign mix is not simulated.
- The C2 crossing rounds use the best fixed stake. The repository's stake rule may cross at a different round (it measured 31.0 launches where C2 gives 35 for the closest constant law).

**Roadmap.**

1. Reword the goal. "Mean ≤ 20 under every law" is, for deterministic rules, equivalent to N ≤ 19 over the validity class L2. State the stretch goal as one of: a per-path coin budget, a per-law bound over L1, or a stream ledger.
2. Prototype the ledger (5.6) on the real kernel and the out-of-family suite. It is the only construction here that is proved over L3 and can plausibly keep the lead.
3. Re-fit the retirement tables with a max-over-law multiplier scheme (the multiplicative-weights loop in `power2.py`) over a family that includes low-noise and concentrated laws. Expect about a 1-point price on diffuse laws and a real loss on slow concentrated laws.
4. For a single-campaign universal mode, ship the optimal coin of section 3 with a hash commitment, and state its price (6 to 17 points in the model).
5. Record 2.4 as a documented impossibility: slow deterministic regressions cannot be both universally cheap and decided.

**Files** (all under `/tmp/claude-0/s/647859284058/scratchpad/cost/theory-a/`):

- `checks.py`, `checks.out`
- `power.py`, `power_v1_oracle_stake.out`
- `power2.py`, `power2.out`
- `coin.py`, `coin.out`, `coin_hi.py`, `coin_hi.out`
- `sigma.py`, `sigma.out`, `sigma_first_line_fine_grid.out`
- `cont3_*.npy`, `cont4_*.npy` (continuation regions)