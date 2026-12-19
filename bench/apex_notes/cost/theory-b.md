# Universal expected-cost control for ARCI: theory (theory-b)

**Bottom line.** A deterministic policy with mean cost at most 20 launches under every law must stop every campaign by launch 19, over any class that contains the path point masses, and that includes L2, the validity class. A committed coin replaces this with a per-campaign budget of 9.5 expected rounds, proved over all laws, with validity intact. In a Gaussian model, a deterministic 19-launch cap costs 9 to 26 points of power against the current regime and the optimal coin rule costs 7 to 18 points. Universality over i.i.d. drifts alone costs at most 1.6 points, but that rule is not universal over L1: it breaks under under-dispersed laws.

All scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/cost/theory-b/`. Nothing in the repository was modified. Simulations use my own numpy seeds (20261217, 20261218) and no repository stream. I read only the header of `bench/slack_stop_state.py`; the kernel is taken from the brief.

Status tags: **[P]** proved here, **[M]** measured in a stated model, **[C]** conjectured or open.

---

## 1. Formal setup

**Data.** There are n tasks and rounds t = 1..20. Round t yields ω_t ∈ Ω₁ = ({0,1}²)ⁿ, the (old, new) outcome per task, with D_{t,i} = new − old. The discovery launch is ω_0 and F_0 = σ(ω_0). F_t = σ(ω_0..ω_t). A path is ω = (ω_0,…,ω_20).

**Deterministic policy.** A stopping rule is a map T: paths → {0..20} with {T ≥ t} ∈ F_{t−1}: round t is launched on the basis of rounds < t. A verdict (wealth ≥ 40) also stops, and is included in T. Cost N = 1 + 2T ∈ {1,3,…,41}. "Mean ≤ 20 launches" means E[T] ≤ 9.5.

**Randomized policy (committed coin).** U ~ Unif[0,1] is drawn and committed before ω_0 and is independent of the data under every law. T = T(ω,U) with {T ≥ t} ∈ F_{t−1} ∨ σ(U). The survival function is S_t(ω) := P_U(T ≥ t | ω). It is F_{t−1}-measurable, lies in [0,1], and is nonincreasing in t.

**Validity is untouched by the coin [P].** Under a null law in L2, each wealth is a nonnegative supermartingale for (F_t). Since U is independent of the data it stays one for G_t = F_t ∨ σ(U), and T is a G-stopping time. Ville gives P(∃t: W_t ≥ 40) ≤ W_0/40 irrespective of T. No statement below interacts with validity.

**Classes of laws.**
- L0: the 1,084 benchmark laws.
- L1: ω_1..ω_20 i.i.d. with law q = ⊗_i q_i, each q_i a law on {0,1}². ω_0 is arbitrary or an extra old-arm draw; nothing below depends on which.
- Lx (auxiliary): rounds 1..20 exchangeable. L1 ⊂ Lx.
- L2: given F_{t−1}, the law of ω_t is a product over tasks; the factors may depend on the past in any way.
- L3: all laws on paths.

L0 ⊂ L1 ⊂ L2 ⊂ L3, and L1 ⊂ Lx ⊂ L3.

---

## 2. Hard-cap theorems

### 2(a) Classes containing all point masses

**Theorem 1 [P].** Let 𝓛 contain δ_ω for every path ω, and let T be deterministic. Then sup_𝓛 E[N] ≤ 20 ⇔ N ≤ 19 surely ⇔ T ≤ 9 surely.

*Proof.* (⇒) Under δ_ω, E[N] = N(ω) ≤ 20; N is odd, so N(ω) ≤ 19. (⇐) Trivial. ∎

So "mean ≤ 20" in fact delivers sup E[N] ≤ 19. One launch (half a round) of the budget is unusable by any deterministic rule. A bound "mean ≤ 21" would permit T ≤ 10.

### 2(b) L2 forces the same

**Theorem 2 [P].** L2 contains every path point mass. Hence Theorem 1 holds over L2: a deterministic policy with sup_{L2} E[N] ≤ 20 has T ≤ 9 surely.

*Proof.* Fix ω. Let the conditional law of round t given any past be ⊗_i δ_{ω_{t,i}}. A product of Dirac masses is a product law, so within-round independence holds. This law is δ_ω. ∎

Consequences:
1. No adaptive adversary is needed. A non-adaptive, independent, non-identically distributed deterministic sequence forces any path.
2. For every nonempty A ∈ F_t, sup_{L2} P(A) = 1. No event is "universally rare" over L2.
3. L2 is exactly the class under which the wealth is proved a supermartingale. So "cost control over the validity class" is equivalent to the 19-launch hard cap for deterministic rules. This is a theorem, not an artefact of an exotic adversary.

### 2(c) L1: the hard cap fails

**Lemma 3 (support of L1) [P].**
(i) Point masses in L1 are exactly the constant paths ω_1 = … = ω_20 = x (every task deterministic and constant).
(ii) Every path has positive probability under any full-support q.
(iii) For A ∈ F_t, sup_{L1} P(A) = 1 iff A contains a constant prefix (x,…,x). Otherwise the sup is attained and < 1.
(iv) Yet for A = "rounds 1..t are not all equal", sup_{L1} P(A) = 1 − 4^{−n(t−1)}.

*Proof.* (i) q^{⊗20} is Dirac iff q is Dirac. (ii) Immediate. (iii) If q^{⊗t}(A) = 1 then supp(q)^t ⊂ A, and supp(q)^t contains (x,…,x) for x ∈ supp q. P_q(A) is a polynomial in the parameters of q on a compact set, so the sup is attained. (iv) P(all equal) = Σ_x q(x)^t ≥ |Ω₁|^{1−t} with equality at the uniform law, which is a product law. ∎

**Necessary condition [P].** On every constant path, T ≤ 9. On such a path D_i is fixed, so with a deterministic stake rule both wealths evolve deterministically. Any constant campaign whose wealth has not crossed 40 by round 9 must be retired at round 9, however promising. Example: n = 100, m = 0.02, exactly one task lost every round. This is a true PASS with edge Σ(D_i + m) = 1 per round, and its wealth grows slowly but deterministically.

**Theorem 4 (central question: the hard cap is not forced on L1) [P].** Let Y_t = g(ω_t) be any real statistic of round t (for example the new-arm pass count). Define T = 9 + 1{Y_1 < Y_2}, ignoring verdict stops, which only reduce T. Then sup_{L1} E[T] ≤ 9.5, so sup E[N] ≤ 20. Moreover P(T = 10) > 0 under every law for which Y_1 is non-degenerate. The same holds over Lx.

*Proof.* (Y_1,Y_2) is exchangeable, so P(Y_1<Y_2) = P(Y_2<Y_1) = (1 − P(Y_1=Y_2))/2 ≤ 1/2. ∎

Numerical check (`run3.py`, `run3.json`, key `toy`): over 20,000 random product laws, max P(Y_1<Y_2) = 0.402 ≤ 0.5.

**Which events are universally rare over L1?**
- *Variation events are not.* By Lemma 3(iv) "not all equal" has sup = 1 − 4^{−n(t−1)}. For the scalar pass count with fair tasks, P(Y_1 ≠ Y_2) = 0.944 (n = 100) and 0.960 (n = 200) [M, exact convolution, `run3.json`]. It tends to 1 like 1 − c/√n.
- *Order (antisymmetric) events are.* If σ_1..σ_k are round permutations with σ_j A pairwise disjoint, then P(A) ≤ 1/k under every exchangeable law. Example: "Y_9 is the strict maximum of Y_1..Y_9" has probability ≤ 1/9.

**Theorem 5 (natural coin; exact characterization over Lx) [P].** Let ρ_t(ω) be the fraction of the orderings of the multiset {ω_1..ω_20} on which T ≥ t. Then

sup_{Lx} E[T] = max over multisets μ of T̄(μ), where T̄(μ) = mean of T over the orderings of μ = Σ_t ρ_t.

So sup_{Lx} E[N] ≤ 20 iff T̄(μ) ≤ 9.5 for every multiset. This condition is sufficient for L1.

*Proof.* Every exchangeable law is a mixture of uniform laws on orbits (condition on the multiset), and each orbit-uniform law is exchangeable. ∎

Consequences:
1. On a constant multiset the orbit is a singleton, which recovers T ≤ 9.
2. Under L1 or Lx the order of the rounds is a coin supplied by nature, uniform given the multiset. A deterministic, RNG-free policy can use it. The amount of coin equals the amount of observed variation: none on constant paths, and at most (1 − P(tie))/2 for one bit.
3. Unlike a committed coin, different orderings of the same multiset have different prefix sums. A rule may therefore retire orderings that start badly and fund orderings that start well. Budget is transferable within an orbit.
4. The Lx condition is not necessary for L1. T = 9 + 1{Y_1 ≠ Y_2} with binary Y has sup_{L1} E[T] = 9 + max_p 2p(1−p) = 9.5. On the multiset with ten 0s and ten 1s, T̄ = 9 + 2·(10/20)(10/19) = 9.526 > 9.5. L1 allows strictly more than Lx.

**What is still open on L1 [C].** There is no closed characterization of {T : sup_{L1} E[T] ≤ 9.5}. The sup is a polynomial optimization over 3n parameters. Section 4(iv) solves the sub-problem "i.i.d. Gaussian drift". Section 4, table D, shows that this solution is not L1-universal: it breaks under under-dispersed laws, which are in L1.

---

## 3. Randomization over L3

**Theorem 6 (per-path budget) [P].** For a randomized policy with survival function S:

sup_{L3} E[N] ≤ 20 ⇔ sup_{L2} E[N] ≤ 20 ⇔ Σ_{t=1}^{20} S_t(ω) ≤ 9.5 for every path ω.

Conversely, every predictable nonincreasing [0,1]-valued S is realized by one committed uniform U through T = max{t : U < S_t(ω)}.

*Proof.* E[T | ω] = Σ_t P_U(T ≥ t | ω) = Σ_t S_t(ω). Under δ_ω ∈ L2 this must be ≤ 9.5. Conversely E_P[T] = E_P[Σ_t S_t] ≤ 9.5 for every P. For the realization: {U < S_t} is decreasing in t and lies in F_{t−1} ∨ σ(U), with P_U(T ≥ t | ω) = S_t. ∎

**Interpretation.** Each campaign owns a budget of 9.5 expected rounds. Round t debits S_t. S may depend on the past, but only downwards. The deterministic hard cap is the feasible point S = (1,…,1,0,…), nine ones, which wastes 0.5. S = (1⁹, 0.5, 0,…) uses it.

**Optimal-allocation problem.** With τ the first crossing time of 40:

maximize E_P[S_τ ; τ ≤ 20] over predictable S with 1 ≥ S_1 ≥ … ≥ S_20 ≥ 0 and Σ_{t≤20} S_t ≤ 9.5 on every path.

The constraint counts all 20 rounds because any non-crossed prefix extends to a non-crossing path whenever the stake is below all-in.

**Proposition 7 (structure) [P].**
(a) Non-adaptive S: the feasible set is a polytope whose vertices are two-level, S = (1^k, c^{H−k}, 0…) with k + c(H−k) = 9.5. So "run k rounds surely, then one flip with probability c to run to H" is optimal among non-adaptive rules.
(b) Adaptive S: the value is positively homogeneous in the level. With β = remaining budget / current level, the Bellman equation is
V(k,x,β) = max{ 1[β ≥ 1]·E[1{cross at k+1} + V(k+1,x′,β−1)], max_{β′>β} (β/β′)·V_cont(k,x,β′) }.
Lowering the level by r = β/β′ ("thinning") buys depth β′.
(c) Upper bound: every feasible S has S_τ ≤ min(1, 9.5/τ), because Σ_{t≤τ} S_t ≤ 9.5 and S is nonincreasing. So power ≤ P(τ ≤ 9) + Σ_{t=10}^{20} (9.5/t) P(τ = t).

**Finding [M].** In the Gaussian model the optimum of (b) is linear in the budget from 9 to 10 (`run4.json`). So the optimal rule thins at time 0: with some probability the campaign is retired immediately at cost 1, and otherwise a deeper campaign runs. The gain of the coin is the depth-for-probability trade, not the recovered half round. With an integer budget of 9 the adaptive coin already beats the deterministic 9-round cap (0.363 against 0.299 at ν = 2.1).

**What "expected cost" means with a coin.**
- A law-mean bound (the current regime) promises "averaged over campaigns drawn from a law in my class, cost ≤ 20". It is a statement about a population the user does not control and cannot verify. It failed in 29 of 236 out-of-family cells.
- The per-path budget promises: for this campaign, whatever the agent does, the expected number of launches over ARCI's own committed coin is ≤ 20. By the law of large numbers over independent coins, the average over any sequence of campaigns, even adversarially chosen, is ≤ 20 + o(1). That is strictly stronger and is auditable: commit a hash of the seed before discovery.
- Its price is a user-visible lottery. Two identical campaigns may get different depths. Some campaigns are retired because of the coin rather than because of evidence, and the report must say so ("retired by budget lottery").
- A hard maximum N ≤ 41 still holds.

---

## 4. The power price (Gaussian model) [M]

**Model.** Per-round evidence X_t ~ N(δ,1) i.i.d. for one direction, S_t = ΣX. Wealth W_t = exp(λS_t − λ²t/2) with constant stake λ, a supermartingale for δ ≤ 0. Verdict at W ≥ 40. ν = δ√10 is the 10-round noncentrality. ν ∈ {1.1, 1.6, 2.1} gives the 10-round z-test at 1.96 a power of 0.195, 0.359, 0.556, matching the stated 0.20 to 0.55 range.

**Method.** A grid on S (step 0.04) with likelihood ratios against δ = 0. Lagrangian dynamic programs are solved by column generation: a linear program over mixtures of deterministic rules, with duality gap < 2·10⁻⁵. Grid crossing probabilities agree with Monte Carlo (400,000 paths) to within 0.001 (`run2.json`, key `mc_check`). In `power_price.json`/`power_price.log` only the regime (iii)/(iv) and ceiling entries are valid: its hard-cap and coin entries (`by_wealth_fast`) and its own `mc_check` come from a boundary routine that over-counted by about 0.01 and are superseded by `run2.json`. Files: `power_price.py`, `run2.py`, `run3.py`, `run4.py`, `run5.py` and their `.json`/`.log` outputs.

Each wealth entry is the best constant stake on the grid 0.4 to 1.4; the maximizing λ is shown.

### Table A. Power of one direction

| Regime | Cost guarantee | ν=1.1 | ν=1.6 | ν=2.1 |
|---|---|---|---|---|
| K10-like z-test, 10 rounds, 1.96 (Gaussian level only) | 20 launches fixed | 0.195 | 0.359 | 0.556 |
| (i) z-test, hard cap 9 rounds (Neyman-Pearson, Gaussian only) | 19, all laws | 0.180 | 0.329 | 0.513 |
| (i′) wealth ≥ 40, deterministic hard cap 9 | 19, all laws (L3) | 0.079 (λ1.1) | 0.165 (λ1.0) | 0.299 (λ1.0) |
| wealth ≥ 40, hard cap 10 (infeasible: 21 launches) | 21 | 0.089 | 0.187 | 0.338 |
| (ii) coin, S = (1⁹, 0.5) | 20 per path (L3) | 0.084 | 0.176 | 0.318 |
| (ii′) coin, one adaptive flip | 20 per path (L3) | 0.097 | 0.209 | 0.368 |
| (ii″) coin, adaptive optimum (Prop. 7b, β-grid 0.25) | 20 per path (L3) | 0.101 (λ0.9) | 0.217 (λ0.8) | 0.381 (λ0.9) |
| Prop. 7c proved upper bound for any coin rule | n/a | 0.148 | 0.322 | 0.545 |
| (iv) mean ≤ 9.5 rounds for every drift δ ∈ [−0.4, 1.8]; LP value / best deterministic rule | 20 over i.i.d. Gaussian drifts only | 0.1526 / 0.1525 (λ0.8) | 0.3319 / 0.3317 (λ0.8) | 0.5593 / 0.5593 (λ0.8) |
| (iii) mean ≤ 9.5 rounds under the design alternative only, up to 20 rounds | 20 at one law (current regime) | 0.168 (λ0.7) | 0.340 (λ0.8) | 0.560 (λ0.8) |
| wealth ≥ 40, always up to 20 rounds | 41 | 0.192 | 0.416 | 0.677 |
| Ceiling: exact-level-1/40 sequential Gaussian test, (iii) / (iv) | Gaussian only | 0.287 / 0.271 | 0.485 / 0.482 | 0.698 / 0.691 |

Notes on Table A:
- In (iv) the cost-maximizing drift is δ* ≈ 0.64 to 0.65 per round (ν ≈ 2.05) for every design ν. It is the only binding constraint. The deterministic rule was checked on a drift grid of step 0.01 over [−0.6, 2.4]: max E[T] ≤ 9.4996.
- The regime-(iii) rule is not universal even within the Gaussian family. Designed at ν = 1.1 it has max_δ E[T] = 10.8 rounds (22.6 launches) at δ ≈ 0.59. Designed at 1.6 it reaches 9.9 (λ = 0.9). Designed at 2.1 it reaches 9.54 (`run2.json`, `iii_rule_max_ET`).
- The mixture-over-stakes wealth (λ ∈ {0.3,…,1.25}, equal weights) is uniformly worse than the best constant stake: (iii) 0.133 / 0.290 / 0.500 and (iv) 0.119 / 0.278 / 0.500 (`power_price.log`).

### Table B. Price of universality (points of power, best stake)

| Definition of "universal" | vs (iii), ν=1.1 / 1.6 / 2.1 | vs K10-like z, ν=1.1 / 1.6 / 2.1 |
|---|---|---|
| (iii) none (per-law fitted) | 0 | −2.7 / −1.9 / +0.4 |
| (iv) every i.i.d. Gaussian drift | −1.6 / −0.8 / −0.0 | −4.2 / −2.7 / +0.4 |
| (ii″) every law (L2/L3), per-path coin budget | −6.7 / −12.3 / −17.9 | −9.4 / −14.2 / −17.5 |
| (i′) every law, deterministic (19-launch cap) | −8.9 / −17.5 / −26.1 | −11.6 / −19.4 / −25.7 |

### Table C. Per-path coin budget needed to buy the power back (λ = 0.8, `run5.json`)

| Budget (rounds / launches) | 9.5 / 20 | 11 / 23 | 12 / 25 | 13 / 27 | 14 / 29 | 15 / 31 | 17 / 35 | 20 / 41 |
|---|---|---|---|---|---|---|---|---|
| ν=1.1 | 0.100 | 0.115 | 0.125 | 0.135 | 0.144 | 0.152 | 0.168 | 0.186 |
| ν=1.6 | 0.217 | 0.252 | 0.273 | 0.294 | 0.314 | 0.332 | 0.364 | 0.403 |
| ν=2.1 | 0.380 | 0.437 | 0.472 | 0.505 | 0.535 | 0.562 | 0.609 | 0.662 |

A universally proved per-campaign budget of about 31 launches reproduces the power of the i.i.d.-drift-universal 20-launch regime (iv); regime (iii) needs about 31 launches at ν = 2.1 and about 35 at ν = 1.1. Each extra round of universal budget is worth about 1.0, 2.2 and 3.6 points at ν = 1.1, 1.6, 2.1.

### Table D. The (iv) rule is not L1-universal: under-dispersion

X_t ~ N(δ, σ²) with σ ≤ 1, wealth unchanged. Under L1 the per-round statistic is under-dispersed relative to the wealth's own quadratic term whenever task means differ from the shifts u_i, because Var(Σx_i) = Σ var_i ≤ Σ E[x_i²]. A deterministic concentrated loss has σ = 0. The rule is the (iv) deterministic rule for ν = 1.6, λ = 0.8; 40,000 Monte Carlo paths per drift (`run3.json`).

| σ | 1.0 | 0.75 | 0.5 | 0.25 | 0 |
|---|---|---|---|---|---|
| max_δ E[T] (rounds) | 9.48 | 12.4 | 16.2 | 19.2 | 20 |
| launches | 20.0 | 25.9 | 33.4 | 39.4 | 41 |
| argmax δ | 0.62 | 0.62 | 0.58 | 0.58 | 0.54 |

This is the mechanism behind the 31-launch out-of-family cells. A low-noise law travels along a ray that sits inside the continuation region for all 20 rounds. Any rule whose state is (t, wealth) and which continues past round 9 anywhere has such a ray. So over L1 it violates the constant-path condition of 2(c). Continuation past round 9 must be gated on observed dispersion, which is exactly the natural coin of Theorem 5.

### Reading and caveats

1. Under exact anytime validity (threshold 40 by Ville) a hard 9-round cap is far below K10. The fixed-horizon e-value threshold is z ≥ √(2 ln 40) = 2.72, against 1.96. The current policy's competitiveness comes entirely from depth (up to 20 rounds) funded by early retirement. Universality over L2/L3 removes cross-path funding by Theorem 6.
2. The Kiefer-Weiss-type universality (iv) is nearly free (at most 1.6 points), but only inside the i.i.d. family with nominal dispersion.
3. This model is one-sided, Gaussian, constant-stake. It gives K10 a validity it does not have. It does not reproduce the measured +4.31 points, which involves the three-way correct-decision rate, both directions, the adaptive predictable stake, balanced swaps and K10's real miscalibration. Use the differences between regimes, not the absolute levels.
4. The ceiling rows show that the cost of the Ville threshold itself is about 12 to 15 points, larger than the cost of drift-universality.

---

## 5. Cost as a provable quantity

### (A) Evidence-funded continuation and Ville

**Theorem 8 (no universal supermartingale) [P].**
(a) If 𝓛 contains all path point masses (L2, L3), a process that is a supermartingale under every law of 𝓛 is nonincreasing along every path.
(b) The same holds over L1, even restricted to full-support laws.

*Proof.* (a) Under δ_ω, E[M_{t+1} | F_t] = M_{t+1}(ω) ≤ M_t(ω).
(b) Write M_t − M_{t−1} = h_t(π, ω_t) with π the prefix. For any y ∈ Ω₁ and η > 0 take a full-support product law q with q(y) ≥ 1 − η. Every π has positive probability, so 0 ≥ E_q h_t(π,X) ≥ (1−η) h_t(π,y) − η‖h‖. Let η → 0 to get h_t(π,y) ≤ 0. ∎

**Corollary [P].** No Ville or Markov argument can make "continue past round 9" universally rare, over L2 or over L1. Under alternatives the wealth is not a supermartingale, and no other statistic is one either, except trivially. Evidence-funded continuation cannot be proved by Ville.

**The two wealths together (exact kernel) [P].** Write x_i = D_i + m − u_i, α = a₊/(64(1−m)), β = a₋/(64(1+m)). The one-round factors are f₊ = Π(1 + αx_i) and f₋ = Π(1 − βx_i). Then

f₊f₋ = Π_i (1 + (α−β)x_i − αβx_i²) ≤ (1 + (α−β)²/(4αβ))ⁿ pathwise.

- If α = β, that is a₊(1+m) = a₋(1−m) (for example a₊ = 49, a₋ = 51 at m = 0.02), then f₊f₋ = Π(1 − α²x_i²) ≤ 1 on every path. W₊W₋ is pathwise nonincreasing, so W₊ ≥ c implies W₋ ≤ W₊(0)W₋(0)/c. Both directions are never promising together. This is deterministic and holds over L3.
- If α ≠ β the product can exceed 1. Enumeration at n = 3 gives a maximum of 1.0010 for a₊ = a₋ = 40 at m = 0.02 (bound 1.0012) and 4.63 for (60, 10) (bound 9.28) (`run3.json`, key `product`).
- The mixture (W₊+W₋)/2 is not a universal supermartingale: under μ = E[x] > 0, E f₊ > 1. By Theorem 8 nothing non-monotone can be.

This is useless for cost. One promising direction is enough to continue, and "W₊ large" has sup-probability 1 over L2 and over L1 (constant favourable paths). What it does give is a free structural simplification under matched stakes: the continuation state is effectively one-dimensional.

### (B) Budget processes

**B1. Non-replenished budget.** This is Theorem 6: B_0 = 9.5, B_t = B_{t−1} − S_t ≥ 0. Proved over L3. Its price is Table A, row (ii″).

**B2. Replenishment by conditional supermartingale differences.** Impossible over L1 and L2 by Theorem 8: every such replenishment is ≤ 0 pathwise.

**B3. Replenishment by unconditional exchangeability credits (L1 and Lx only) [P].** If T ≤ 9 + Σ_k c_k 1{A_k} pathwise, with fixed events A_k satisfying sup P(A_k) ≤ p_k by orbit-disjointness and Σ c_k p_k ≤ 0.5, then sup_{Lx} E[T] ≤ 9.5. More generally, Theorem 5's condition T̄(μ) ≤ 9.5 on every multiset is exact for Lx. Statistics of the form f(round t) − f(round t′) have mean zero under L1, but only unconditionally; they cannot enter a stopped sum (B2). Under L2 nothing is exchangeable and B3 is void. Arm-label symmetry fails under alternatives and is unusable.

**B4. Fitted or Kiefer-Weiss tables (current approach, and regime (iv)).** The bound holds only on the family used for the fit. Table D shows failure inside L1.

**Summary of section 5.** Two proved constructions exist:
- the committed coin (L3; price 7 to 18 points in the model);
- the orbit or natural-coin budget (Lx ⊃ L1; deterministic; reduces to the hard cap as dispersion vanishes; power not yet computed [C]).

Everything based on Ville is provably empty for cost.

---

## 6. Summary

| Class | Deterministic: possible to exceed 19 launches on some paths with sup E[N] ≤ 20? | With committed coin | Status | Power price (model, vs (iii); ν = 1.1 / 1.6 / 2.1) |
|---|---|---|---|---|
| L0 (1,084 laws) | Yes: fitted tables, as now | Yes | Measured on L0; fails outside it (29 of 236 cells; Table D mechanism) | 0 (this is regime (iii)) |
| i.i.d. Gaussian drift, nominal dispersion (sub-family of L1) | Yes: Kiefer-Weiss rule, binding drift δ ≈ 0.65 | Coin adds ≤ 0.001 | [M] LP with duality gap < 2·10⁻⁵ | −1.6 / −0.8 / −0.0 |
| L1 (independent tasks, i.i.d. rounds) | Yes (Thm 4). Necessary: T ≤ 9 on constant paths. Sufficient: orbit budget (Thm 5). A (t, wealth)-state rule cannot do it (Table D) | Yes | Existence [P]; exact characterization and optimal power [C] | Between coin row and (iv) row; not computed |
| Lx (exchangeable rounds) | Yes, iff orbit-mean T̄ ≤ 9.5 on every multiset (Thm 5) | Yes | [P] exact | Not computed [C] |
| L2 (validity class) | No: T ≤ 9 surely (Thm 2) | Yes, iff Σ S_t ≤ 9.5 on every path (Thm 6) | [P] | Deterministic −8.9 / −17.5 / −26.1; coin −6.7 / −12.3 / −17.9 |
| L3 (all laws) | No (Thm 1) | Same as L2 | [P] | Same as L2 |

### Implications for the roadmap

1. **Mean ≤ 20 over every law, deterministic, with the K10 advantage kept: impossible [P] over L2, combined with [M].** Deterministic forces the 19-launch cap (Thm 2), which in the model loses 12 to 26 points to K10.
2. **Same with a coin: possible as a guarantee, not competitive at 20 launches.** A universal per-campaign coin budget of about 31 launches would match the power of the i.i.d.-drift-universal 20-launch regime (Table C). A two-number contract is therefore coherent and fully proved on its universal half: "mean ≤ 20 on the declared family (measured); ≤ B launches in coin-expectation on every campaign under every law (proved)", with B between 25 and 31.
3. **The only regime where universality might be nearly free is L1/Lx.** There a dispersion-gated, order-randomized rule (Theorem 5 budget) can be proved. The research task is to compute the optimal orbit-budget rule and its power under realistic dispersion. The expectation is that it interpolates between row (iv) for nominal dispersion and the hard cap as σ → 0 [C].
4. **Cheap immediate fix for the out-of-family breaks.** Add a dispersion gate. The concentrated-deterministic 31-launch cells are σ ≈ 0 rays. Retiring at round 9 whenever the observed round-to-round variation is below a threshold removes them. That is necessary by 2(c). It is not sufficient for a proof.
5. **Matched stakes a₊(1+m) = a₋(1−m)** give W₊W₋ ≤ 1 pathwise. This is a free invariant that simplifies the state machine.

### Limits of this report

- All power numbers are for a one-sided Gaussian model with a constant stake. The real kernel (bounded increments, adaptive predictable stake, shifts u_i, both directions, balanced swaps) was not simulated.
- The adaptive-coin optimum uses a β-grid of 0.25. It is a lower bound on the true optimum and an upper bound on nothing. The proved upper bound (Prop. 7c) is loose.
- Regime (iv) constrains drifts in [−0.4, 1.8] on a 0.05 grid, verified on a 0.01 grid over [−0.6, 2.4].
- I did no literature search, by instruction.
- No repository file was read in full except the header and grep lines of `bench/slack_stop_state.py`. The kernel algebra in section 5 uses the formula as stated in the brief.