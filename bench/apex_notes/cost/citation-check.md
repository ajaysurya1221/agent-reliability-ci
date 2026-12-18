# citation-check: verification of the three literature reviews

**Result.** Of the 25 most load-bearing citations, 20 are confirmed as stated, 5 need a correction, and none is fabricated. All the "future-looking" arXiv IDs (2605.31465, 2610.39104, 2611.11874, 2606.00878, 2605.12720, 2605.28653, 2603.19551, 2603.00216) exist with the stated titles and authors. Two findings matter for the report:
- **FPZ's gain is small.** In their Gaussian example, the fixed-sample test with one extra sample beats the randomized optimum. So the coin is worth less than one extra observation there (more than one in the Bernoulli example).
- **The Kiefer-Weiss numbers are measured at a point where the test is a coin flip.** Novikov et al. say so themselves, which weakens Review 1's reading of the 1.3-1.5 factor as "power bought".

Method: I downloaded the PDFs myself and read the passages with `pdftotext`; abstract pages and publisher pages were opened by web fetch. I did not reuse the reviewers' extracts. Line references are to my extracts in `/tmp/claude-0/s/647859284058/scratchpad/cost/citation-check/txt/`. No simulation was run and no repository file was touched.

## 1. The 25 checked items

Status key: CONFIRMED = passage read in the source; CONFIRMED (abs) = abstract or publisher page only; CORRECTED = the review's statement needs the fix given.

| # | Claim (review) | Status | Evidence |
|---|---|---|---|
| 1 | Fauß, Poor & Zoubir 2026, Thm 3.1: mean ≤ c under every law is equivalent to E_ψ[τ(x)] ≤ c on every sequence x (R1 row 11) | CONFIRMED | https://arxiv.org/abs/2605.31465, "The Nonparametric Kiefer-Weiss Problem", 29 May 2026. Thm 3.1: "I_c^∞ = {ψ ∈ I^∞ : E_ψ τ(x) ≤ c ∀ x ∈ X^∞}". Hypotheses: two simple i.i.d. hypotheses, P1 ≪ P0, KL(P0‖P1) finite and non-zero. |
| 2 | FPZ Thm 4.9: statistic (z_t, c_t), c_{t+1} = max{c_t, m*(z_t)} − 1, continue with probability c_t / max{c_t, m*(z_t)} (R1 row 11, idea A) | CONFIRMED | Thm 4.9 gives the stop probability ψ*_t = 1 − c_t / max{c_t, m*(z_t)}, "the main result of the paper". §5: "the test stops with certainty if and only if c_t = 0, and it continues with certainty if and only if c_t ≥ m*(z_t)". |
| 3 | FPZ: equalization E_ψ[τ(x)] = c on every x, for every map m; deterministic case is the fixed-sample test; non-integer c mixes ⌊c⌋ and ⌈c⌉ (R1 row 11, ideas A and E, L1) | CONFIRMED | §5: "the equalization property not only holds for m*, but for all functions R≥0 → N≥1. Suboptimal choices will increase the error probabilities, but will not violate the sample size constraint." §4: "for deterministic stopping rules the nonparametric Kiefer–Weiss test reduces to a fixed-sample size test". §5: "can be implemented by mixing the optimal policies for ⌊c⌋ and ⌈c⌉". |
| 4 | FPZ: error-sum reduction about 15.4% (Bernoulli, c = 20) and 12.3% (Gaussian, c = 10); open question whether the gain is bounded (R1 row 11, L5) | CONFIRMED, with a caveat the review omits | §7.3: Bernoulli 0.13 → 0.11 ("approximately 15.4 %"), Gaussian 0.114 → 0.106 ("approximately 12.3 %"), comparing k = 0 with k = 10 allowed randomizations. Caveat, same paragraph: "the FSST with a sample size of c + 1 achieves a lower sum error probability than the NPKWT in the Gaussian example, this is not the case in the Bernoulli example". Open question quoted: "is there a constant ∆ ... such that ρ(z, c) ≤ ρ0(z, c + ∆)?" |
| 5 | Fauß & Poor 2020: nonparametric Kiefer-Weiss variant, maximum over all laws, optimal test may be non-truncated and depends on randomized stopping (R1 row 11) | CONFIRMED (abs) | https://arxiv.org/abs/2010.12094, "Fading Boundaries: On a Nonparametric Variant of the Kiefer–Weiss Problem", 22 Oct 2020. The abstract gives one necessary and one sufficient optimality condition, not a full solution. |
| 6 | Novikov, Novikov & Farkhshatov 2021: θ0 = 0.05, θ1 = 0.15, α = β = 0.025 gives optimal 93.8 vs fixed 136, ratio 1.45, H = 237; ratio 1.3-1.5; SPRT 0.99-quantile 3-5 × fixed; "can not drop below 1" (R1 row 6, L3) | CONFIRMED, with two caveats | https://arxiv.org/abs/2110.04802, Table 1: N(θ*;ψ*) = 93.79, FSS = 136, R = 1.45, H = 237. Caveat 1: the range in Table 1 is 1.55 (α = 0.1) down to 1.30 (α = 0.0005). Caveat 2, §4.1: "the operating characteristic function evaluated at θ* is always about 0.5, thus ... the optimal test is as useful as flipping a coin". The "1.8-2.4 under H0 and H1" figure was not checked. |
| 7 | Bartroff & Tartakovsky 2024: "No strictly optimal test has been found so far"; Thm 4 (Lorden's 2-SPRT, i.i.d. under P0, P1, P2, positive KL numbers, second moments, ESS = E2[T*] + o(1)); efficiency above 99% (R1 rows 1, 3; R2 row 16) | CONFIRMED | https://arxiv.org/abs/2403.18782 §2.3. Thm 4: "ESS(a0, a1) = E2[T*(a0, a1)] + o(1) as min(a0, a1) → ∞"; "third-order asymptotically optimal"; "over 99% in all his performed experiments". Authors are Jay Bartroff and Alexander G. Tartakovsky, which settles R2's open point. |
| 8 | Huffman 1983 residual o(√log α⁻¹); Dragalin & Novikov 1987 O(1); Weiss 1962 reduction; Lai & Shih 2004 group-sequential extension (R1 rows 2, 4, 9) | CONFIRMED via the survey only | Same source: "Huffman (1983) ... residual term of order o(abs(log α)^1/2) ... Dragalin and Novikov (1987), who demonstrated the second-order optimality"; "Lai and Shih (2004) extended the 2-SPRT ... to the group sequential setting". "Requires heavy computing" (Weiss 1962, p. 565) is confirmed as quoted in Novikov et al. Lai-Shih "Thm 2(i)" as worded in R1 was not checked. |
| 9 | Lorden 1976, Ann. Statist. 4(2):281-291: 2-SPRT, modified Kiefer-Weiss, symmetric normal and binomial (R3 row 13) | CONFIRMED (abs) | DOI 10.1214/aos/1176343407; abstract found by search: applies "to the Kiefer-Weiss problem for the symmetric normal and binomial testing problems". |
| 10 | Agrawal, Ram & Ramdas: E_Q[τ] ≥ log(1/α)/d(Q,P); Farrell regime of order KL_inf⁻¹ log log KL_inf⁻¹ (R1 row 10, R2 row 13, R3 row 15) | CORRECTED (R2 only) | https://arxiv.org/abs/2504.19952, v3 of 6 Dec 2026. Authors are Agrawal, Ram and Ramdas, not "Agrawal and Ramdas". Thm 3.1 is non-asymptotic: "For any P, Q ∈ Q, and α ∈ (0,1), every τ_α ∈ T_α satisfies E_Q[τ_α] ≥ log(1/α)/d(Q,P)". R2's liminf form is weaker than the current statement. Farrell regime: Thm 3.2 (every direct sequence) and Cor. 3.3 (a limsup statement), generalizing Farrell 1964. Upper bound: Thm 4.1. Appendix theorems in v3 are numbered A.x; I found no "Thm C.1". |
| 11 | Ramdas & Manole 2023: Thm 1.2, Thm 4.1, Cor. 4.1.1; the sup form cannot be improved by randomization (R1 row 15, R2 row 4, R3 row 17) | CONFIRMED | https://arxiv.org/abs/2304.02611. Thm 4.1: "P(M_τ ≥ U/a) ≤ a for every F-stopping time τ, where U is (stochastically larger than) uniform on [0,1] and is independent of F (and thus independent of M and τ)". Cor. 4.1.1: "P(∃t < τ : M_t ≥ 1/a or M_τ ≥ U/a) ≤ a". The non-improvability is stated in continuous time, with equality for exp(λB_t − λ²t/2). |
| 12 | Barber & Jennison 2002, Biometrika 89(1):49-60 (R1 row 12, R2 row 17) | CORRECTED (R1 wording) | https://ideas.repec.org/a/oup/biomet/v89y2002i1p49-60.html. The wording is "but only at the expense of a significantly larger expected sample size under the other hypothesis" (R2 is right; R1's "substantially larger" is not the text). Also: "error spending designs are highly efficient". The RePEc pages list only Stuart Barber; the OUP page returned 403, so the co-author Jennison was not confirmed on an opened page. |
| 13 | Baas, ter Schure & van Rosmalen 2026: DP design-optimal e-values; futility "need not be adhered to"; hopeless zone M_t < θ0^(n−t)/α; beats growth-rate-optimal e-values (R1 row 14, R2 row 8) | CONFIRMED | https://arxiv.org/abs/2605.28653. "the futility stopping decisions need not be adhered to, without loss"; "M_t < θ0^(n−t)/α, then it is no longer possible for the e-process to hit the boundary 1/α"; abstract: "outperform growth-rate-optimal e-values in finite". R2's "without the power constraint the optimal action is to stop everywhere" was not located. |
| 14 | Koning & van Meer: Thm 1 (simple), Thm 2 (composite); 91% vs 79% at N = 100 (R2 row 5) | CONFIRMED | https://arxiv.org/abs/2501.03982, "Anytime Validity is Free: Inducing Sequential Tests". "91% while this sequential test rejects at any time n ≤ N with probability just 79%". |
| 15 | Grünwald, de Heide & Koolen, Safe Testing: 6.18/δ², about 2.2 ×, 8.59 and 4.97, heuristic (R2 row 2, C4) | CONFIRMED | https://arxiv.org/abs/1906.07801. "C_np ≈ 6.180"; "c_0.05 ≈ 2.2"; "heuristically derive ... C_β,0 = 8.5936 and ... = 4.971"; Prop. 2 on optional continuation. The eq. 16 and eq. 20 labels were not checked. |
| 16 | Taga, Oymak & Shekhar 2026, Thm 3.1 and Props 3.4, 3.6 (R2 row 7) | CONFIRMED | https://arxiv.org/abs/2603.19551 (v2 of 2 Jun 2026; R2 read v1). "∆ ≥ B√(8T log T) ⟹ P(τ ≤ N) ≥ 1 − 1/T"; "∆ ≤ ρεT − B√(8T log 2) ⟹ P(τ ≤ N) ≤ 1/2", with ∆ = T·L_max − (b − y). The abstract supports the behind/ahead-of-schedule reading. |
| 17 | Voráček & Orabona, STaR-Bets, NeurIPS 2025; optimality proved only for the non-recalculating variant (R2 row 6) | CONFIRMED | https://arxiv.org/abs/2505.22422. Header: "39th Conference on Neural Information Processing Systems (NeurIPS 2025)"; "we were not able to prove these optimality properties"; Thm 8 and Cor. 9 exist. The exact bet formula was not re-derived. |
| 18 | Shekhar & Ramdas, Prop. 2: lower bound Ω(σ² log(1/α)/Δ² + log(1/α)/Δ) (R2 row 11) | CONFIRMED | https://arxiv.org/abs/2112.09162, Prop. 2 as stated, for level-α power-one tests with E[τ′] finite under H1. |
| 19 | Chugg, Cortes-Gomez, Wilder & Ramdas: E[τ] ≲ (1/Δ²) log(1/(Δ²α)); constants 81 and 162 (R2 row 12) | CONFIRMED | https://arxiv.org/abs/2305.17570, Prop. 1 eq. (4); appendix: "t ≥ (81/∆²) log(162/(∆²α))". The π²/2 term was not located. |
| 20 | Kaufmann, Cappé & Garivier 2016, Lemma 1; Garivier & Kaufmann 2016, Thm 1 (R2 row 14, R3 rows 9, 10) | CONFIRMED | https://arxiv.org/abs/1407.4443: Lemma 1 for arms "mutually absolutely continuous" and "any almost-surely finite stopping time σ"; abstract: fixed-budget complexity "may be smaller than the complexity of the fixed-confidence setting". https://arxiv.org/abs/1602.04589, Thm 1: "E_µ[τ_δ] ≥ T*(µ) kl(δ, 1 − δ)". |
| 21 | Bartroff, arXiv 1105.4667, eq. 4.5 (Hoeffding-type bound m ∨ (M ∧ ...)); Bartroff 2011, arXiv 1106.2559 (R1 rows 7, 9) | CORRECTED (authorship) | 1105.4667 is Jay Bartroff and Tze Leung Lai; eq. (4.5) "E_θ(T) ≥ m ∨ M ∧ ..." and the Jennison-Turnbull sentence ("nearly as efficient as their optimal adaptive tests") are confirmed. 1106.2559 is Bartroff, Finkelman and Lai, "Modern Sequential Analysis and its Applications to Computerized Adaptive Testing", Psychometrika 73 (2008) 473-486, not "Bartroff 2011". Its eq. A1 and Thm 1 were not re-read. |
| 22 | Kennedy 1982, J. Appl. Probab. 19(3):631-641 (R3 row 1) | CONFIRMED (abs) | https://doi.org/10.2307/3213520. Abstract: stopping times "constrained so that ET ≦ α"; a Lagrangian reduction; dual value equals primal value once "randomised stopping times" are allowed. |
| 23 | Bayraktar & Yao, arXiv 1708.02192; Ankirchner, Kazi-Tani, Klein & Kruse 2019, "3 points suffice" (R3 rows 3, 5) | CONFIRMED (abs) | https://arxiv.org/abs/1708.02192: "the conditional expected cost acts as an additional state process"; supermartingale controls; viscosity solution of an HJB equation. Electron. J. Probab. 24 (2019), paper 66, DOI 10.1214/19-EJP309: terminal law "a weighted sum of 3 Dirac measures". |
| 24 | Miller, arXiv 1510.05766: expectation constraints as a motivating case (R3 row 6) | CORRECTED | https://arxiv.org/abs/1510.05766 (Christopher W. Miller). The abstract concerns a "non-linear function of the expected stopping time in the objective", handled with an auxiliary state variable. It does not mention expectation constraints. Cite it for time-inconsistency only. |
| 25 | Lengler, Drift Analysis, Thm 1 (additive drift, He and Yao); Jennison & Turnbull 2015; Lewis 2023 on binding vs non-binding (R3 rows 24, 25; R1 row 13) | CONFIRMED | https://arxiv.org/abs/1712.00964: "The Additive Drift Theorem 1 ... dates back to He and Yao". Jennison & Turnbull, Stat. Med. 34(29):3793-3810: "high increases in sample size for a small range of interim outcomes, whereas we have found it more efficient to make moderate increases in sample size over a wider range" (abstract, by search). https://arxiv.org/abs/2303.01040 (Fraser I. Lewis) §2.4: with a binding rule ignored "type I error will be inflated. Non-binding futility is arguably the more usual assumption". |

### Further items confirmed at abstract level

- **Doerks, Ekström & Wang 2026**, https://arxiv.org/abs/2603.00216: Brownian drift, SPRT vs fixed sample, symmetric errors, reduction at least 36% and at most 75%.
- **Corenflos 2026**, https://arxiv.org/abs/2611.11874: "the minimax regret in the worst case over the location grows like the iterated logarithm of the final horizon"; bounded if and only if the alternative variance is at least the null variance.
- **Ram & Ramdas 2026**, https://arxiv.org/abs/2605.12720: asymptotically optimal sequential tests aggregate into asymptotically log-optimal e-processes.
- **Brannath & Fischer 2026**, https://arxiv.org/abs/2606.00878: conditional error functions and combination tests are "formally equivalent" to e-value sequential tests. R2's detail "E_1E_2 ∈ {0, 1/α}, Appendix A" was not checked.
- **Fischer & Ramdas**, https://arxiv.org/abs/2410.16076: sequential boosting; uniform improvement for power-one SPRTs with simple nulls and one-sided exponential families.
- **Novikov & Farkhshatov 2022**, https://arxiv.org/abs/2203.13957: discrete exponential families, including optimal finite-horizon tests.
- **Waudby-Smith, Sandoval & Jordan**, https://arxiv.org/abs/2504.02818: sublinear regret gives instance-log-optimality; matching bounds on expected rejection time "in the high-confidence regime".
- **Degenne, COLT 2023**, https://arxiv.org/abs/2303.09468: "there is no single algorithm that attains everywhere the best possible rate" for two-arm Bernoulli.
- **Carpentier & Locatelli, COLT 2016**, https://arxiv.org/abs/1605.09004: error at least exp(−T/(log(K)·H)) on some problem.
- **Xu & Ramdas**, https://arxiv.org/abs/2311.06412: e-LOND controls FDR under "arbitrary, possibly unknown, dependence". The arXiv page shows no venue, so "AISTATS 2024" is unconfirmed.
- **He, Yu, Cro & Billot 2026**, https://arxiv.org/abs/2610.39104: the paper exists ("Joint optimisation of interim timing and stopping boundaries in group sequential trials"). I did not check that it supports R1's use of it for Eales-Jennison and binding futility.
- **Waudby-Smith & Ramdas** (arXiv 2010.09686) and **Ramdas, Grünwald, Vovk & Shafer** (arXiv 2210.01948): the capital-process Prop. 2 exists, and the sentence "the logarithm asymptotically (as α → 0) min[imizes]" expected hitting time, credited to Breiman 1961, is confirmed.

### Not checked or not confirmed (keep out of the confirmed list)

- **Primary texts not opened:** Kiefer & Weiss 1957, Weiss 1962, Hoeffding 1960, Lorden 1980, Huffman 1983, Dragalin & Novikov 1987, Lai 1988, Lai & Shih 2004, Farrell 1964, Eales & Jennison 1992. They are attested only through the secondary sources above.
- **Not attempted:** Foster & Stine 2008, Javanmard & Montanari 2018, Ramdas et al. 1710.00499, Ramdas, Ruf, Larsson & Koolen 2009.03167, Cui, Hung & Wang 1999, Mehta & Pocock 2011, Altman 1999, Pontier & Szpirglas 1983, Ankirchner, Klein & Kruse 2019 (Appl. Math. Optim.), the prophet-inequality items, Lai 2001 (Statistica Sinica).
- **R1's own exclusions stand:** do not cite Whitehead & Stratton or Lan, Simon & Halperin for the claims R1 flagged.

## 2. Consequences of the corrections

1. **The universal coin buys less than one round in FPZ's Gaussian example.** There the fixed-sample test with c + 1 samples beats the randomized optimum at budget c. R1's L5 ("12-15% error-sum reduction") is accurate but reads more favourably than the source. Whether the gain is bounded by a constant shift in c is FPZ's first open question.
2. **Cost equalization for every map m is verbatim in FPZ §5.** This is the property that lets fitted tables choose m without threatening the cost bound, and it is the strongest literature support for a committed-coin budget. The optimality half (Thm 4.9) is for simple i.i.d. hypotheses only.
3. **The Kiefer-Weiss factor of 1.3-1.5 is at θ\*, where the operating characteristic is about 0.5.** R1 row 6's translation into "power equivalent to a fixed design of 26-30 launches" is R1's inference, not the paper's.
4. **The Agrawal-Ram-Ramdas bound is non-asymptotic in the current version.** It can be used directly at α = 1/40, with d(Q,P) ≤ KL_inf.
5. **Barber-Jennison supports the "waterbed" claim with the word "significantly".** Use R2's quotation.

## 3. Work the reviews missed

I found no paper giving an expected-sample-size bound uniform over all laws for an anytime-valid test on composite nulls. FPZ 2026 remains the only direct treatment, and only for simple hypotheses. Two searches turned up the following.

Opened:
- **Christensen, Klein & Schultz**, "On the time consistent solution to optimal stopping problems with expectation constraint", https://arxiv.org/abs/2311.05378. It treats randomized stopping times that depend only on the current state, under a constraint on expected stopping time, as an equilibrium problem. It bears on whether a budget rule can be time-consistent without carrying the budget as a state.

Seen in search results only:
- **Ankirchner & Klein**, "Bayesian sequential testing with expectation constraints", ESAIM: COCV, DOI 10.1051/cocv/2019045. A sequential testing problem under an expected-time constraint, where three-point terminal laws suffice. It is the closest "testing under a mean budget" paper in the stopping literature, but for a single model.
- **"A Dynamic Programming Principle for Distribution-Constrained Optimal Stopping"**, arXiv 1703.08534. It constrains the whole law of the stopping time; a pathwise coin budget is a special case of that idea.
- **Zampieri**, "Sequential Randomization Tests Using e-values" (arXiv 2512.04366), and "E-values for Adaptive Clinical Trials: Anytime-Valid Monitoring in Practice" (arXiv 2602.06379). Both report expected sample size by simulation only; they are tangential.
- **Freeman & Weiss 1964 (JASA)** and **Hawix & Schmitz 1998**, cited by Novikov et al. as the earlier exact Bernoulli Kiefer-Weiss computations and for bounded stopping of the modified problem.

From memory, not verified this session: Robbins & Siegmund 1974 on expected sample size of power-one tests; Anderson 1960 and Pampallona & Tsiatis 1994 on truncated and triangular boundaries.

## 4. Consolidated reference list (confirmed items only)

Opened and read (full text):
1. Fauß, M., Poor, H. V., Zoubir, A. M. (2026). The Nonparametric Kiefer-Weiss Problem. arXiv:2605.31465.
2. Novikov, A., Novikov, A., Farkhshatov, F. (2021). A computational approach to the Kiefer-Weiss problem for sampling from a Bernoulli population. arXiv:2110.04802.
3. Bartroff, J., Tartakovsky, A. G. (2024). Beyond boundaries: Gary Lorden's groundbreaking contributions to sequential analysis. arXiv:2403.18782.
4. Agrawal, S., Ram, A., Ramdas, A. (2025; v3 2026). On Stopping Times of Power-one Sequential Tests: Tight Lower and Upper Bounds. arXiv:2504.19952.
5. Ramdas, A., Manole, T. (2023). Randomized and exchangeable improvements of Markov's, Chebyshev's and Chernoff's inequalities. arXiv:2304.02611.
6. Baas, S., ter Schure, J., van Rosmalen, J. (2026). Adaptive clinical trials based on design-optimal e-values with automatic curtailment: an application to single-arm trials with binary data. arXiv:2605.28653.
7. Koning, N. W., van Meer, S. (2025). Anytime Validity is Free: Inducing Sequential Tests. arXiv:2501.03982.
8. Grünwald, P., de Heide, R., Koolen, W. (2019-2024). Safe Testing. arXiv:1906.07801.
9. Taga, E. O., Oymak, S., Shekhar, S. (2026). Learning to Bet for Horizon-Aware Anytime-Valid Testing. arXiv:2603.19551.
10. Voráček, V., Orabona, F. (2025). STaR-Bets. NeurIPS 2025. arXiv:2505.22422.
11. Shekhar, S., Ramdas, A. (2021). Nonparametric two-sample testing by betting. arXiv:2112.09162.
12. Chugg, B., Cortes-Gomez, S., Wilder, B., Ramdas, A. (2023). Auditing fairness by betting. arXiv:2305.17570.
13. Kaufmann, E., Cappé, O., Garivier, A. (2016). On the Complexity of Best-Arm Identification in Multi-Armed Bandit Models. JMLR 17. arXiv:1407.4443.
14. Garivier, A., Kaufmann, E. (2016). Optimal Best Arm Identification with Fixed Confidence. arXiv:1602.04589.
15. Bartroff, J., Lai, T. L. Generalized likelihood ratio statistics and adaptive design (cited by the reviews as "Bartroff"). arXiv:1105.4667.
16. Lengler, J. (2017). Drift Analysis. arXiv:1712.00964.
17. Lewis, F. I. (2023). An introduction to group sequential methods: planning and multi-aspect optimization. arXiv:2303.01040.
18. Ramdas, A., Grünwald, P., Vovk, V., Shafer, G. (2022). Game-theoretic statistics and safe anytime-valid inference. arXiv:2210.01948.
19. Waudby-Smith, I., Ramdas, A. (2020). Estimating means of bounded random variables by betting. arXiv:2010.09686.

Abstract or publisher page opened:
20. Fauß, M., Poor, H. V. (2020). Fading Boundaries: On a Nonparametric Variant of the Kiefer-Weiss Problem. arXiv:2010.12094.
21. Doerks, H., Ekström, E., Wang, Y. (2026). The relative efficiency of sequential tests. arXiv:2603.00216.
22. Corenflos, A. (2026). An iterated-logarithm price of anytime validity for log-optimal e-processes. arXiv:2611.11874.
23. Ram, A., Ramdas, A. (2026). Optimal sequential tests yield log-optimal e-processes. arXiv:2605.12720.
24. Brannath, W., Fischer, L. (2026). Anytime-valid testing with e-values and confirmatory adaptive designs. arXiv:2606.00878.
25. Fischer, L., Ramdas, A. (2024). Improving Wald's (approximate) sequential probability ratio test by avoiding overshoot. arXiv:2410.16076.
26. Novikov, A., Farkhshatov, F. (2022). Design and performance evaluation in Kiefer-Weiss problems when sampling from discrete exponential families. arXiv:2203.13957.
27. Waudby-Smith, I., Sandoval, R. J., Jordan, M. I. (2025). Instance-Log-Optimality of Portfolio-Based E-Processes and their Sequential Hypothesis Tests. arXiv:2504.02818.
28. Degenne, R. (2023). On the Existence of a Complexity in Fixed Budget Bandit Identification. COLT 2023. arXiv:2303.09468.
29. Carpentier, A., Locatelli, A. (2016). Tight (Lower) Bounds for the Fixed Budget Best Arm Identification Bandit Problem. COLT 2016. arXiv:1605.09004.
30. Xu, Z., Ramdas, A. (2023). Online multiple testing with e-values. arXiv:2311.06412.
31. Bayraktar, E., Yao, S. (2017). Dynamic Programming Principles for Optimal Stopping with Expectation Constraint. arXiv:1708.02192.
32. Miller, C. W. (2015). Non-linear PDE Approach to Time-Inconsistent Optimal Stopping. arXiv:1510.05766. (Time-inconsistency only.)
33. Christensen, S., Klein, M., Schultz, B. (2023). On the time consistent solution to optimal stopping problems with expectation constraint. arXiv:2311.05378.
34. Kennedy, D. P. (1982). On a constrained optimal stopping problem. J. Appl. Probab. 19(3):631-641. DOI 10.2307/3213520.
35. Barber, S., Jennison, C. (2002). Optimal asymmetric one-sided group sequential tests. Biometrika 89(1):49-60. (Abstract via RePEc; co-author not shown there.)
36. Bartroff, J., Finkelman, M., Lai, T. L. (2008). Modern Sequential Analysis and its Applications to Computerized Adaptive Testing. Psychometrika 73:473-486. arXiv:1106.2559.
37. He, Z., Yu, F., Cro, S., Billot, L. (2026). Joint optimisation of interim timing and stopping boundaries in group sequential trials. arXiv:2610.39104. (Existence and abstract only.)

Abstract confirmed through search results:
38. Lorden, G. (1976). 2-SPRT's and the modified Kiefer-Weiss problem of minimizing an expected sample size. Ann. Statist. 4(2):281-291. DOI 10.1214/aos/1176343407.
39. Ankirchner, S., Kazi-Tani, N., Klein, M., Kruse, T. (2019). Stopping with expectation constraints: 3 points suffice. Electron. J. Probab. 24, paper 66. DOI 10.1214/19-EJP309.
40. Jennison, C., Turnbull, B. W. (2015). Adaptive sample size modification in clinical trials: start small then ask for more? Stat. Med. 34(29):3793-3810.