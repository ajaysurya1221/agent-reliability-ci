# Forward 0: clarifications given to both programmers

- Python with numpy: a Python 3.14 with numpy 2.5.1 (numpy 2.5.1). Use
  float64 throughout. Round Z with `numpy.round(Z, 9)` before any comparison or ranking.
- A truth's task thresholds: minus if u < round(100000·P−(k)); plus if u >= 100000 − round(100000·P+(k)).
  Tasks 1 to 6 are array columns 0 to 5. Blocks are numbered from 0; a phase with n streams uses blocks
  0..n/10000 − 1 in order; streams keep block order.
- Cumulative pooled counts at the end of each round feed both methods. A "look" at round r uses the counts
  through round r (n = 12·r pairs).
- Calibration is done separately for every design and every size R in 1..100 (cutoffs depend on R). The "2,301st
  largest" value is the element at 0-based index 2300 after sorting the 100,000 values in descending order.
  c+ and c− are the maxima of those values over the ten truths with mu = -100 (five s values, two layouts).
- Looks for P4 and O4 at size R: sorted unique values of ceil(j·R/4) for j = 1, 2, 3, 4 (integer arithmetic).
  For O4, h = 1/sqrt(look/R).
- Planning truths: `mu=0|s=<100·s_g>|same` and `mu=-200|s=<100·s_g>|same` in phase `plan`, 20,000 streams each
  (blocks 0 and 1). Right verdict PASS at mu = 0 and BLOCK at mu = -200. R = the smallest size whose
  right-verdict rate is at least 0.80 at both, using that size's cutoffs; none: R = 100 and `marked: true`.
- ARCI: log-evidence per stake from cumulative counts (factors in `plan/exec/v2/study/stakes-1/SPEC.md`, margin
  1/10, stakes 1/4 and 1/2, evidence = the average of the two products, threshold 40, PASS checked before
  BLOCK). Its stopping round is the first round r <= cap with a verdict, else the cap, verdict INCONCLUSIVE.
  When |ln(evidence) − ln 40| <= 1e-9 decide that look exactly with `fractions.Fraction`; count such looks.
- A rival's stopping round is the look that decided, else R, verdict INCONCLUSIVE.
- Audit: for each method and each mu = -100 truth, x = streams with verdict PASS (and separately BLOCK) out of
  200,000; the one-sided upper bound is the p solving P(Binomial(200000, p) <= x) = 0.05/360 (p = 1 if
  x = 200000). A rival plan qualifies iff all 20 bounds <= 0.025.
- Overall measures weight truths equally. For a head-to-head let A and V be ARCI's and the rival's stopping
  rounds per stream. X1 = A − 0.9·V and X2 = V − 0.9·A over all 70 truths; G = [ARCI right] − [rival right] over
  the 60 truths with mu != -100. The estimate is the mean over truths of the per-truth stream means; its
  variance is the sum over truths of (per-truth sample variance with n − 1)/n, divided by the number of truths
  squared. z = NormalDist().inv_cdf(1 − 0.05/36). "Upper bound" = estimate + z·se, "lower bound" = estimate − z·se.
  ARCI wins iff upper(X1) <= 0 and lower(G) >= −0.02. ARCI loses iff upper(X2) <= 0 and upper(G) <= 0.02.
- Report for comparison (integers and exact fields): for each design and guess, R and its two cutoffs; per
  method and audit truth, the PASS and BLOCK counts; per head-to-head and evaluate truth, for each of the two
  methods the counts of PASS, BLOCK, INCONCLUSIVE and the integer sum of stopping rounds, and the number of
  near-threshold looks for ARCI.
- If no rival plan qualifies, the overall outcome is `trade_off` (in the code and its tests; added to this
  list after the fact check noticed it was missing here).
