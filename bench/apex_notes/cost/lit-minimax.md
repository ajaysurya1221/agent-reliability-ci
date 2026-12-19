# lit-minimax: minimax expected sample size, lower bounds, group-sequential futility — what the literature gives ARCI

## 0. Bottom line and verification status

- **Universal control is possible only pointwise in the coin.** Fauß, Poor & Zoubir (2026) prove that "expected sample size ≤ c under every law on the sequence space" is equivalent to "coin-expectation of the stopping time ≤ c on every path". A deterministic rule therefore needs a hard cap; a randomized one does not.
- **For ARCI the hard cap is 9 rounds (19 launches).** The only way past it under universal control is a committed coin, and then at most 47.5% of campaigns can reach round 20 on any path (derived in §3).
- **The gain over a fixed-sample test is small under any minimax criterion.** Exact parametric Kiefer–Weiss optima save a factor 1.3–1.5 in worst-case expected sample size; the nonparametric optimum cuts the error sum by 12–15% at budgets 10 and 20.
- **The asymptotic theory (2-SPRT, Huffman, Lai 1988) does not apply at α = 1/40 and 20 rounds.** Only exact dynamic programming is informative at this scale.

Verification tiers:
- **[V]** I opened the full text and read the statement. Extracted PDFs are in `/tmp/claude-0/s/647859284058/scratchpad/cost/lit-minimax/pdf/`.
- **[V2]** The statement is confirmed in an opened secondary source or an opened abstract/review page; the primary paper was not opened (Project Euclid returned a bot wall, Bath portal a 403).
- **[U]** Search snippet only; listed separately in §4.

No simulation was run. Items marked "derived here" are my own short derivations, not literature claims.

## 1. Table of results

| # | Result (source, tier) | Hypotheses | Statement | Implication for ARCI |
|---|---|---|---|---|
| 1 | Kiefer–Weiss problem; modified version (Kiefer & Weiss 1957 via Novikov et al. 2021 [V]; Bartroff & Tartakovsky 2024 [V]) | i.i.d., known parametric family, two simple hypotheses with errors ≤ α, β | KW: minimize sup_θ E_θτ. Modified: minimize E_θ*τ at a fixed θ*. If θ* is least favourable for the optimal τ (sup_θ E_θτ = E_θ*τ), the modified solution solves KW. | The class is one-parameter i.i.d. It contains no path point masses, which is why KW optima can be sequential. It is not "every law". |
| 2 | Weiss 1962 [V2 via both reviews] | i.i.d. normal (known σ) or Bernoulli, symmetric case α = β | KW reduces to the modified problem; a Bayes test under a particular prior is minimax; "requires heavy computing". | The template is a least-favourable prior plus backward induction. ARCI's exact state machine can run it over a declared class. |
| 3 | Lorden 1976 2-SPRT (Thm 4 in Bartroff & Tartakovsky [V]) | i.i.d. under P0, P1 and intermediate P2; KL numbers I0, I1 > 0; finite second moments of the log-likelihood ratios | T* = min(T0, T1), two parallel one-sided SPRTs of P2 against each Pi with thresholds log(1/αi). inf E2[T] = E2[T*] + o(1) as min(a0, a1) → ∞. Normal symmetric case: efficiency above 99%. Continuation region is a triangle. | Structurally this is ARCI's two one-sided wealth processes. The optimality is for α → 0, not α = 1/40. It also needs an indifference zone, and ARCI's two nulls touch at the margin. |
| 4 | Huffman 1983; Dragalin & Novikov 1987 ([V2] via Bartroff & Tartakovsky and Lorden's discussion in Lai 2001 [V]) | i.i.d., one-parameter exponential family | An explicit θ* makes the 2-SPRT minimax to within o(√log α⁻¹) (Huffman), refined to O(1) (Dragalin–Novikov). | Same caveat: asymptotic and parametric. |
| 5 | Lorden 1980 ([V2] via Novikov et al.) | Koopman–Darmois family, θ* strictly between θ0 and θ1 | Optimal modified-KW tests have almost surely bounded stopping times, with an explicit bound. | Parametric minimax optima are truncated. Truncation is a feature of optimality, not a loss. |
| 6 | Exact Bernoulli KW (Novikov, Novikov & Farkhshatov 2021 [V], Tables 1–5) | i.i.d. Bernoulli, α = β from 0.1 to 0.0005 | FSS / sup-ESS of the optimal KW test is about 1.3–1.5. Under H0 and H1 it is 1.8–2.4. For θ0 = 0.05, θ1 = 0.15, α = β = 0.025: optimal 93.8 vs fixed 136 (ratio 1.45), with hard maximum H = 237 (1.74 × fixed). The SPRT's 0.99-quantile at θ* reaches 3–5 × fixed. | Even in the easiest class, minimax-mean cost 20 buys power equivalent to a fixed design of roughly 26–30 launches. Some paths must run about 1.7 × the fixed size. |
| 7 | Hoeffding 1960 ([V2]; asymptotic form in Bartroff 2011, eq. A1 [V], and Bartroff 1105.4667, eq. 4.5 [V]) | i.i.d.; errors α, β at θ+, θ−; any third θ | E_θT ≥ (1+o(1)) · abs(log α) / max{I(θ,θ+), I(θ,θ−)} as log α ~ log β. With sample-size limits m ≤ T ≤ M: E_θT ≥ m ∨ (M ∧ that ratio). | See §3, L3: the leading term is uninformative at α = 0.025. Use exact DP bounds. |
| 8 | Lai 1988 ([V2]: Lai 2001 eq. 2.4 [V]; zbMATH review via MaRDI [V]) | i.i.d. exponential family; Bayes 0–1 loss, cost c → 0 | Stop when the GLR against θ0 or θ1 exceeds a time-varying g(cn). Nearly optimal over a broad range of θ, including no indifference zone (θ1 = θ0). | A "self-tuning" test minimizes ESS at each θ but does not bound the supremum: local alternatives have ESS / abs(log c) → ∞. Lorden's discussion [V] says this, not KW, is why KW solutions are little used. |
| 9 | Lai & Shih 2004, Thm 2(i) ([V2] via Bartroff 2011, Thm 1 [V]) | i.i.d. exponential family; ρN ≤ sample ≤ N; α, β → 0 | The modified Haybittle–Peto test (GLR efficacy plus GLR futility against the alternative implied by the maximum sample size) attains inf E_θT for all θ, asymptotically. | Best classical template for futility under a hard cap. The futility alternative is derived from the cap, not from a fitted table. |
| 10 | Wald lower bound; Farrell regime (Agrawal, Ram & Ramdas, arXiv 2504.19952v3 [V], abstract and Thm 3.1) | i.i.d.; composite nonparametric null and alternative; level-α power-one tests | E_Q[τ] ≥ log(1/α) / d(Q,P), where d ≤ KL_inf. For fixed α as KL_inf → 0, the required expected sample size is at least of order KL_inf⁻¹ · log log KL_inf⁻¹. | With α = 1/40, a verdict needs about ln 40 ≈ 3.69 nats of evidence. Near the margin the required rounds diverge, so INCONCLUSIVE must dominate there for any valid test. |
| 11 | Fauß & Poor 2020 (arXiv 2010.12094 [V]); Fauß, Poor & Zoubir 2026 (arXiv 2605.31465 [V]) | H0, H1 i.i.d. simple; the maximum of E[T] is over all laws on the sequence space | Thm 3.1: {ψ: E_{P,ψ}T ≤ c for all P} = {ψ: E_ψ[τ(x)] ≤ c for all x}. Thm 4.9: the optimal rule tracks (likelihood ratio z_t, budget c_t). It continues with probability c_t / max{c_t, m*(z_t)} and sets c_{t+1} = max{c_t, m*(z_t)} − 1. Equalization E_ψ[τ(x)] = c holds for every x and for every map m, not only m*. Deterministic case is the fixed-sample test. Error-sum reduction against the fixed-sample test: about 15.4% (Bernoulli, c = 20) and 12.3% (Gaussian, c = 10). | This is the owner's stretch goal, solved for simple hypotheses. It gives the exact escape route (committed coin) and the exact price. |
| 12 | Eales & Jennison 1992 [U abstract; V2 via He et al. 2610.39104 [V]]; Barber & Jennison 2002 (abstract opened via RePEc [V]) | Normal responses, K groups, binding futility | Optimal one-sided group-sequential tests by Bayes DP, minimizing ESS at one θ or averaged over a normal prior. Asymmetric designs cut ESS under one hypothesis only at "substantially larger" ESS under the other. Error-spending designs are close to optimal. | There is no free lunch between regimes: launches saved in one region are paid for in another. Supports DP-certified retirement rather than fitted tables. |
| 13 | Binding vs non-binding futility (Lewis 2023, arXiv 2303.01040 §2.4 [V]; He et al. 2026 [V]) | Group-sequential z-tests | Under a binding rule, futility paths cannot contribute to type I error, so the efficacy boundary can be lowered. Under a non-binding rule, α is computed ignoring futility; continuing past a binding boundary inflates α. | ARCI's retirement is non-binding by construction (wealth freezes). It costs zero α and recovers zero α. |
| 14 | Finite-horizon e-value designs (Baas, ter Schure & van Rosmalen 2026, arXiv 2605.28653 [V]) | Single-arm binary; maximum sample size; exact DP | Betting e-values that maximize power or minimize ESS under power constraints, by constrained DP on (e-value, stage). Futility decisions on e-values "need not be adhered to" without loss of type I control. Outperforms growth-rate-optimal e-values in finite samples. | Closest published analogue to ARCI's exact state machine. Confirms that DP-optimal stakes and retirement beat growth-optimal betting at short horizons. |
| 15 | Randomized Ville (Ramdas & Manole 2023, arXiv 2304.02611, Thm 4.1, Cor. 4.1.1 [V]) | Nonnegative supermartingale, E[M0] ≤ 1; stopping time τ; U uniform and independent | P(∃t<τ: M_t ≥ 1/a, or M_τ ≥ U/a) ≤ a. | At retirement or cap, a verdict may be declared if wealth ≥ 40·U at exactly the same α. This is a free power refund. |
| 16 | Sequential savings (Doerks, Ekström & Wang 2026, arXiv 2603.00216 [V], abstract) | Brownian drift, SPRT vs fixed, symmetric errors | The SPRT's average sample size under the hypotheses is 36%–75% below fixed. | Upper limit on what stopping can save, and only away from the margin. |

## 2. Ideas most likely to give a provable universal bound

**A. Budget-martingale randomized retirement (the Fauß–Poor–Zoubir mechanism).**
- Carry a predictable budget B_t of expected remaining rounds, with B_0 = 9.5 (1 + 2·9.5 = 20 launches).
- At each look choose m_t ∈ [B_t, 20 − t] from the current state (wealths, look). Continue with probability B_t/m_t using a committed coin. On continuing set B_{t+1} = m_t − 1.
- Proof of the cost bound (derived here; one line): P(continue) · (1 + B_{t+1}) = B_t, so expected remaining rounds equal B_t exactly. Hence E_coin[rounds | path] = 9.5 for every path, and mean cost = 20 under every law. This includes dependent tasks, drifting laws and adversarial paths.
- The equalization holds for any map m (FPZ §5). Fitted tables may therefore choose m freely without ever threatening the cost bound; only power depends on the fit.
- Validity is untouched: the coin is independent of the data, so retirement remains a stopping time in the enlarged filtration and wealth remains a supermartingale.
- Typical shape: everyone runs r0 rounds (m = B), then promising states are "promoted" to m = 20 − r0 with probability (9.5 − r0)/(20 − r0).

**B. Randomized Ville at every retirement.**
- Declare the direction's verdict if frozen wealth ≥ 40·U (row 15), with U committed before the campaign.
- This partly repays the power lost by A's coin retirements at zero α cost.
- Open question for the lead: use one U per direction or a shared U. Either way each direction keeps ≤ 1/40. The joint behaviour should be checked on the state machine.

**C. Kiefer–Weiss by DP over a declared class.**
- Following rows 2, 6, 12 and 14: solve for the retirement rule minimizing a Lagrangian of error rates and the worst mean cost over a declared class, using a least-favourable mixture and backward induction on the exact state machine.
- Example class: i.i.d. rounds, independent tasks, per-task laws in a stated envelope.
- Output is a certified supremum of mean cost over that class, replacing the benchmark-fitted table.
- This is not universal: see L2 for why independence alone does not suffice.

**D. Lai–Shih futility under the hard cap.**
- Retire when the evidence rejects the alternative implied by the cap, that is, the most favourable law under which reaching 40 by round 20 is still plausible.
- Provable power cost (derived here): if retirement happens only when the conditional probability of a verdict under reference law Q is ≤ γ, then power under Q falls by at most γ · P_Q(retired). The reason is that conditional power is a Q-martingale.
- This gives no universal cost bound by itself. It is the principled choice of m_t in A.

**E. Mixture of committed designs.**
- Since the nonparametric optimum for non-integer c mixes ⌊c⌋ and ⌈c⌉ (FPZ §5), the simplest auditable version of A is a start-of-campaign coin choosing among deterministic schedules whose worst-path costs average to 20.
- Example: cap 5 rounds with probability 0.7 and cap 20 with probability 0.3, or state-dependent versions.
- It is weaker than A because the coin ignores the data, but it is trivially provable.

## 3. Impossibility results and lower bounds

**L1 (proved; FPZ Thm 3.1 plus their §5 remark).** Over all laws, a deterministic rule with mean ≤ c must have τ(x) ≤ c on every path. For ARCI this is a 9-round cap. The earlier claim is correct for that class and false once a coin is allowed.

**L2 (derived here).** Restricting to "tasks independent given the past" does not help. A path point mass is a product measure, and the concentrated-deterministic-loss cell is exactly one. With i.i.d. rounds added, the degenerate laws are the constant-across-rounds paths. A deterministic rule must still stop by round 9 on every such path that never crosses 40. Escaping requires a non-degeneracy assumption (for example a variance floor), which the out-of-family suite is designed to violate.

**L3 (derived here from row 7).** For symmetric normal testing, the Hoeffding leading term divided by the fixed sample size is 2·ln(1/(2α))/z_α². This equals 1.56 at α = 0.025, exceeding the fixed-sample size, so the first-order bound is uninformative here. The ratio tends to 1 as α → 0. To first order, the minimax expected sample size equals the fixed sample size. This is consistent with Novikov's ratio falling from 1.55 to 1.30 as α shrinks, and with their remark that it "can not drop below 1".

**L4 (derived here, Markov per path).** Under universal control, P_coin(rounds ≥ r | path) ≤ 9.5/r.
- At most 47.5% of campaigns reach round 20 on any path.
- After a mandatory r0 rounds, the promotion probability to round 20 is at most (9.5 − r0)/(20 − r0): 38% at r0 = 3, 30% at r0 = 5, 19% at r0 = 7.
- The present policy's cross-subsidy (hopeless campaigns pay for promising ones) is a between-path transfer. Universal control permits only between-coin transfers. Any law concentrated on "promising-looking but never crossing" paths defeats a path-based subsidy; this is the 31-launch cell.

**L5 (measured in the literature, rows 6 and 11).** The gain of the minimax optimum over fixed-sample is modest: a factor 1.3–1.5 in the parametric case, and a 12–15% error-sum reduction in the nonparametric case at c = 10 and 20. Whether the nonparametric gain is bounded by a constant shift in c is an open question stated by the authors.

**L6 (row 10).** With no indifference zone, required expected rounds diverge at the margin. At losses of 0.5m–1.25m and 20 rounds, low power is intrinsic. K10's 20–30% correctness reflects the same limit, obtained without an error guarantee.

**L7 (row 12).** Lowering mean cost under one family of laws raises it substantially elsewhere (Barber–Jennison). A table fitted to 1,084 settings is expected to break out of family.

**Conjecture (not from a source).** ARCI can keep most of its near-margin edge under A plus B, because near-margin campaigns are those where the coin promotion is spent, and B refunds part of the retirements. The 4.31-point edge will shrink, because promotion is capped by L4 regardless of how many campaigns are hopeless. Only the exact state machine can quantify this.

## 4. Unverified or partially verified items

- **Primary texts not opened** (Project Euclid bot wall): Kiefer & Weiss 1957; Weiss 1962; Hoeffding 1960 (exact non-asymptotic formulas 1.3 and 1.4); Lorden 1976 and 1980; Huffman 1983; Dragalin & Novikov 1987; Lai 1973 and 1988; Lai & Shih 2004. All attributions above come from the opened secondary sources named in the table.
- **Second author of arXiv 1105.4667** (cited as Bartroff): my extract shows only Bartroff; I believe it is Bartroff & Lai but did not confirm.
- **[U] Anderson 1960** (Ann. Math. Statist. 31:165–197). Confirmed only via Lai 2001 [V], which says the 2-SPRT in the normal case reduces to Anderson's triangular boundary.
- **[U] Simons 1967** (Ann. Math. Statist. 38:1343–1364): bibliographic record only.
- **[U] Whitehead & Stratton 1983** (Biometrics 39:227–236). I found no opened source stating that the triangular test minimizes maximum expected sample size. Do not cite that claim.
- **[U] Lan, Simon & Halperin 1982** (Sequential Analysis 1:207–219). The classical bounds (type I ≤ α/γ, type II ≤ β/γ′) were not found in any opened page. The power-loss bound in idea D is my own derivation.
- **[U] Jennison & Turnbull 2000 book and 2006 Biometrika 93:1–21.** Only the characterization in arXiv 1105.4667 [V] was opened ("non-adaptive group sequential tests with the first stage chosen optimally are nearly as efficient as their optimal adaptive tests").
- **[U] Eales & Jennison 1992 abstract** (Biometrika 79:13–24): search snippet only.
- **Not found:** truncated-SPRT error formulas, and any published universal cost bound for betting e-processes on composite nulls. FPZ 2026 treat simple hypotheses only; extending their Thm 4.9 optimality to ARCI's composite nulls is open, although the cost-equalization half transfers verbatim.

## Sources (opened)

- Novikov, Novikov & Farkhshatov 2021: https://arxiv.org/abs/2110.04802
- Bartroff & Tartakovsky 2024: https://arxiv.org/abs/2403.18782
- Fauß & Poor 2020: https://arxiv.org/abs/2010.12094
- Fauß, Poor & Zoubir 2026: https://arxiv.org/abs/2605.31465
- Lai 2001, Statistica Sinica 11:303–408 (with discussion): https://www3.stat.sinica.edu.tw/statistica/oldpdf/A11n21.pdf
- Bartroff 2011: https://arxiv.org/abs/1106.2559
- Bartroff, GLR statistics and adaptive design: https://arxiv.org/abs/1105.4667
- Bartroff, three-stage t-tests: https://arxiv.org/abs/math/0611683
- Agrawal, Ram & Ramdas: https://arxiv.org/abs/2504.19952
- Baas, ter Schure & van Rosmalen 2026: https://arxiv.org/abs/2605.28653
- Ramdas & Manole 2023: https://arxiv.org/abs/2304.02611
- Doerks, Ekström & Wang 2026: https://arxiv.org/abs/2603.00216
- Lewis 2023: https://arxiv.org/abs/2303.01040
- He, Yu, Cro & Billot 2026: https://arxiv.org/abs/2610.39104
- Barber & Jennison 2002 abstract: https://ideas.repec.org/a/oup/biomet/v89y2002i1p49-60.html
- Lai 1988 zbMATH review: https://portal.mardi4nfdi.de/wiki/Publication:1110963