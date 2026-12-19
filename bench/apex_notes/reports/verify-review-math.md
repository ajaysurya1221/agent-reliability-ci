## Verdict

**The first agent's work holds.** I could not refute any statistical claim. Two statements need correcting; neither changes a conclusion.

- **Validity mathematics: confirmed by my own code.** My Fraction recomputation (no import of `bench.apex_review_math`) found 0 mismatches in 3,600 campaigns and 18,542 rounds. The least per-task factor is exactly 1/64 in all four designs. The 200-task capitals are 5/9 and 4/5, so the bounds 1/72 and 1/50 are the right ones.
- **Predictability: confirmed.** 0 mismatches on the exact state (501 prefixes, 10 different next rounds each) and on the released fast path (82,080 shared-prefix comparisons).
- **Error rates at mean loss exactly m: confirmed.** On 72 law-by-design rows of 100,000 campaigns each, scored with the released fast path on my seeds, no rate exceeds its bound. Every Clopper-Pearson upper limit, per rate and jointly over 144 rates, is inside the bound.
- **Allowance split: confirmed.** My exact-state split (no walker) agrees on two margin cells, and re-running `--only allowance` reproduces the stored section with 0 differences.
- **Coin bound: confirmed** on two cells below the margin. The K10 figures quoted from the scored pack are correct.
- **Unfavourable results were reported** (cost above 20 launches outside the benchmark, the +4.9 SE residual, the exact-state limit at 0.98 of its bound).
- **Commands run as stated.** The quick digest equals the stored `quick_integers_sha256`.

## Corrections

1. **"Strongest adversary reached 0.69 of a bound" is a sampling fluctuation.** It comes from 86 events in 5,000 campaigns. The same adversary on the receipt's 100,000-campaign walker row gives 0.50, and my exact-state replica gives 0.50. The largest well-estimated share is about 0.65 to 0.68.
2. **"Fresh draws agree with the scored pack within Monte Carlo error" is too strong for the 16 cells below the margin.** Chi-square is 34.9 on 16 df (p = 0.004), with per-cell gaps up to 0.63 points and no systematic sign. My third estimate agrees with the first agent's (p = 0.73). The three most deviant pack rows reproduce exactly from the pack's seed, so this is chance, not a defect.

## Key numbers, mine against theirs

| Check | Mine | Theirs |
|---|---|---|
| Exact recomputation | 3,600 campaigns, 37,084 wealth identities, 5.54M factor floors, 23,534 null-side expected products all ≤ 1; 0 mismatches | 12,000 campaigns; 0 mismatches |
| Largest share of a bound, 100k rows | 0.675 (mid, 200:2 BLOCK, 1.351% against 2.0%) | 0.65 |
| stalk adversary, 100:2, exact state | 1.64% / 1.25% in 8,000 | 1.60% / 1.72% in 5,000; walker 1.54% / 1.26% |
| Mean-matched adversaries (mine only) | shares 0.57 / 0.625, 0.39 / 0.55 and 0.43 / 0.24 | not tried |
| Cost above 20 launches | 25.51, 25.01, 21.33, 20.28, 25.58 | 25.54, 24.99, 21.34, 20.26, 25.56 |
| an-tool 100:2 margin, PASS shares (crossing / overshoot / retired / compensator) | 0.547 / 0.157 / 0.200 / 0.114 | 0.531 / 0.144 / 0.201 / 0.112 |
| an-tool 100:2 margin, BLOCK shares | 0.385 / 0.119 / 0.325 / 0.139 | 0.387 / 0.123 / 0.327 / 0.140 |
| oa-tool 200:3 margin, PASS shares | 0.667 / 0.171 / 0.112 / 0.062 | 0.636 / 0.152 / 0.112 / 0.061 |
| Coin, most added, an-tool 100:2 at 0.75m | +0.784 points | +0.783 |
| Coin, most added, oa-tool 200:3 at 0.75m | +1.368 points | +1.378 |
| `wild` 200:2 residual, 1M campaigns | −0.9 / +0.9 SE | −0.6 / +0.6 SE |

## Not verified

- The exact, predictability, laws and adversaries sections of the receipt were not re-executed. Laws and the stalk adversary were replicated statistically instead.
- The bait adversary's cost (24.8) was not replicated.
- The claim of 8 screened adversaries with 6 kept has no record to check.
- Section timings other than allowance and quick, and the single 30-minute full run.

## Reproduce

Scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-review-math/`. Seeds are SHA-256 of names under `apex-review/1/verify-math/`. Nothing in the repository was edited. The orchestrator committed the three files while I worked; their hashes did not change (receipt sha256 `dcce07c6…`).

```
cd /home/user/agent-reliability-ci && export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
V=/tmp/claude-0/s/647859284058/scratchpad/apex/verify-review-math
.venv/validator/bin/python -B $V/vexact.py 300 8 OUT.json                 # exact check and fuzz, 2.5 min
.venv/validator/bin/python -B $V/vprefix.py 120 OUT.json                  # fast-path look-ahead
.venv/validator/bin/python -B $V/vlaws.py 100000 OUT.json                 # 72 law rows, 7.5 min
.venv/validator/bin/python -B $V/vadv.py 100 2 8000 OUT.json plain_stalk  # or stalk, ladder
.venv/validator/bin/python -B $V/vallow.py an-tool 100 2 uniform_m 30000 OUT.json   # exact-state split, 6 min
.venv/validator/bin/python -B $V/vcells.py 100000 OUT.json                # 24 cells, third estimate
.venv/validator/bin/python -B $V/vpack.py                                 # three pack rows, exact
.venv/validator/bin/python -B $V/vwild.py 200 2 1000000 OUT.json
```

## Findings

- **Claim:** Exact check: 0 mismatches. Every round of slack_stop recomputed in Fraction arithmetic from the protocol formula agrees with the state (wealth, zero-sum shifts, one stake in 1..63, floor 1/64, adverse completion of hidden arms, first crossing at 40, terminal rule).
  **Verdict:** confirmed
  My own script vexact.py (no import of the first agent's module; own worlds with complete, informatively hidden and persistent inputs) ran 3,600 campaigns and 18,542 rounds. It checked 37,084 wealth identities, 5,537,400 per-task factors against the floor (least exactly 1/64 in all four designs), 64,522 hidden pairs, 7,272 adverse-against-latent products, 23,534 null-side expected round products in exact rationals (all at most 1) and 18,542 verdict replays. 0 mismatches. Initial wealth equals (1, 1) and (5/9, 4/5). The counts in the report match the stored receipt. The receipt's own exact section was not re-executed.

- **Claim:** Predictability: bets for a round are fixed before the round, and a stop after round t depends only on rounds up to t, on the exact state and on the released fast path.
  **Verdict:** confirmed
  My fuzz: 501 prefixes, 10 different next rounds each (all losses, all gains, all pass, all fail, random, hidden, all hidden, baseline flipped, candidate flipped, half losses). 5,010 copies and 10,020 wealth identities against bets read before the round, plus 501 prefix replays: 0 mismatches. My fast-path test vprefix.py: 480 base campaigns, 19 cuts, 9 replaced futures, 82,080 comparisons (58,158 with a stop inside the shared prefix): 0 mismatches. Fast path against exact state on 480 campaigns: 0 mismatches. About 2,900 further exact replays inside score(checks=2) raised nothing.

- **Claim:** No false PASS or false BLOCK rate exceeds 1/40 (100 tasks), 1/72 or 1/50 (200 tasks) under any fixed law or adaptive adversary at mean loss exactly m; all 192 rates and all per-rate and joint Clopper-Pearson upper limits are inside the bounds.
  **Verdict:** confirmed
  The receipt holds 96 rows and 192 rates with 0 above bound, 0 per-rate uppers and 0 joint uppers above bound. The closest joint upper is 0.98 of the bound (stalk, exact state, 100:2 BLOCK), as reported. The Clopper-Pearson formula and the 200-task bounds are correct. Independently, with the released fast path on my seeds: 72 law-by-design rows of 100,000 campaigns (12 laws of mine with a different baseline composition, including time-varying, rotating-loser and decoy laws, plus 6 replicas of theirs). No rate is above its bound; the largest share is 0.675. All uppers at 0.025 and jointly at 0.05/144 are inside. The 48 replica rates agree with theirs (z between -2.1 and +2.7) and mean launches agree within 0.07.

- **Claim:** The strongest adversary reached 0.69 of a bound (stalk, exact state, 100:2 BLOCK, 86/5,000).
  **Verdict:** corrected
  The 0.69 is a sampling fluctuation, not adversary strength. The same adversary on the receipt's 100,000-campaign walker row gives 1.26% (share 0.50), which is 2.8 SE below the exact-state figure. My exact-state replica of stalk at 100:2 (8,000 campaigns) gives 1.25% BLOCK (0.50) and 1.64% PASS (0.655). Exact-state and walker rows are otherwise consistent (chi-square 37.4 on 42 comparisons). The best-supported maximum share is about 0.65 to 0.68. The report does also quote 0.65 for the 100,000-campaign rows.

- **Claim:** The adversaries are allowed by the contract: independent tasks, conditional mean loss exactly m at every round, law chosen from the past only.
  **Verdict:** confirmed
  Code reading: blend() asserts the net of every mode equals n*m*GRAIN/100; chances() picks the mode from the distances before the round; sample() draws tasks independently; rolling preserves the sum. I also built a stronger adversary they did not try (vadv.py, exact state): each round it sets E[D_i] = -m + u_i from the declared shifts of the leading direction, which removes the AM-GM slack (largest log expected product 5e-16), and steps variance down near 40. Results: 100:2 stalk-type 1.43% / 1.56% (shares 0.57 / 0.625, 8,000 campaigns); 100:2 ladder-type 0.97% / 1.38% (6,000); 200:3 0.60% / 0.475% (shares 0.43 / 0.24, 4,000). None exceeds a bound or their best. In 29% of rounds the shifts were too large to match fully and were scaled down.

- **Claim:** Unfavourable, outside the benchmark: mean cost exceeds 20 launches on exact-margin laws with persistent or concentrated loss (swap_noise 25.5 / 21.3 / 20.3, few_half 25.0, losers_noise 25.6, bait 24.8 and 20.7 to 21.0).
  **Verdict:** confirmed
  My replicas, written from the description and scored with the released fast path on my seeds (100,000 each): swap_noise 25.51 (100:2), 21.33 (100:3), 20.28 (200:2); few_half 25.01 (100:2); losers_noise 25.58 (200:2). The receipt's list of rows above 20 equals the report's list. The bait adversary was not replicated. The link to out-of-family family 4 in APEX_PROTOCOL.md is accurate (2mn losers, mn gainers, theta = m).

- **Claim:** Allowance split on the 8 taskwise uniform_m cells: crossing 39 to 64%, overshoot 9 to 16%, retirement 9 to 39%, round 20 0.5 to 6%, compensator 5 to 14% of W0/40; parts plus compensator close on W0/40 within 2.0 SE in all 16 rows.
  **Verdict:** confirmed
  Ranges and means match the receipt. Independent exact-state split (vallow.py, no walker, my own E[D_i] derivation, checked empirically to 0.0004 to 0.002): an-tool 100:2 (30,000 campaigns) PASS crossing / overshoot / retired / round 20 / compensator = 0.547 / 0.157 / 0.200 / 0.003 / 0.114 against 0.531 / 0.144 / 0.201 / 0.005 / 0.112; BLOCK 0.385 / 0.119 / 0.325 / 0.033 / 0.139 against 0.387 / 0.123 / 0.327 / 0.038 / 0.140. oa-tool 200:3 (15,000) PASS 0.667 / 0.171 / 0.112 / 0.079 / 0.062 against 0.636 / 0.152 / 0.112 / 0.064 / 0.061; BLOCK 0.593 / 0.128 / 0.201 / 0.036 / 0.050 against 0.581 / 0.140 / 0.189 / 0.045 / 0.050. My residuals are -0.6, -0.04, -1.2 and -0.1 SE. Retirement by look agrees look by look. Re-running --only allowance gave 0 differences from the stored section. The other six margin cells were checked only through that rerun.

- **Claim:** Almost none of the compensator comes from unequal task means (0.3 to 1.3% of the allowance); the rest is the price of the declared shifts.
  **Verdict:** confirmed
  My exact-state zero-shift compensator: 0.0063 and 0.0062 of the allowance at an-tool 100:2 (theirs 0.0062, 0.0062); 0.0103 and 0.0091 at oa-tool 200:3 (theirs 0.0101, 0.0091). As the report says, this is a per-round counterfactual at the realized stakes, not a re-run without shifts.

- **Claim:** A committed coin or any final fair bet can add at most 0.04 to 1.39 points (mean 0.70) on the 16 no-swap cells below the margin; K10 leads there by 5.2 points on average; the coin closes the gap in 2 of 16 cells.
  **Verdict:** confirmed
  Receipt: most added 0.0365 to 1.394 points, mean 0.70. Exact state, my seeds: an-tool 100:2 at 0.75m (20,000 campaigns) correct 12.62%, most added +0.784 (theirs 12.59, +0.783); oa-tool 200:3 at 0.75m (12,000) correct 17.52%, most added +1.368 (theirs 16.91, +1.378). From the scored pack: K10 mean 41.64%, ARCI 36.46%, gap 5.18; the coin overtakes K10 only at oa-tool 100:2 and 100:3 at 0.5m. Qualification: E[min(1, W/40)] is the limit for the frozen stopping rule only. It says nothing about the value of continuing instead of retiring, and it ignores the small hold when both coin verdicts fire.

- **Claim:** The first agent's fresh draws agree with the scored pack on these 24 cells within Monte Carlo error.
  **Verdict:** corrected
  True for the 8 margin cells (chi-square 7.5 on 16 df) and for mean launches (within 0.08). On the 16 cells below the margin the agreement is poorer than Monte Carlo error predicts: chi-square 34.9 on 16 df, p = 0.004, with gaps up to 0.63 points (z = -2.9, +2.4, +2.5) and no systematic sign (means 36.46 against 36.39). A third estimate (released fast path, my seeds, 100,000 per cell) agrees with the first agent's (chi-square 12.2, p = 0.73) and less well with the pack (24.9, p = 0.07). I reproduced the three most deviant pack rows exactly from the pack's own seed (draw hash and counts identical). Generator and law are therefore the same and the gap is chance in the pack's 60,000 draws. No conclusion changes.

- **Claim:** K10 spends more error at the margin: false PASS 2.1 to 3.2% and false BLOCK 1.2 to 1.9% on the eight margin cells; at 200 tasks K10's false PASS is 1.6 to 2.1 times ARCI's bound and 2.5 to 4 times ARCI's realized rate.
  **Verdict:** confirmed
  Read from bench/slack_scored.json.gz (60,000 draws per cell). K10 false PASS: 3.06, 3.24, 2.86, 2.97% (an-tool) and 2.12, 2.23, 2.20, 2.26% (oa-tool). False BLOCK 1.17 to 1.89%. ARCI realized 0.74 to 1.43% PASS and 0.86 to 1.42% BLOCK. Ratios at 200 tasks: 1.58 to 2.14 against 1/72, and 2.5 to 4.0 against the realized rate.

- **Claim:** The residual of +4.9 SE under the wild law (200:2 PASS) is a heavy-tail shortfall of sampled wealth, not a violation; 1,000,000 campaigns on another stream give -0.6 and +0.6 SE.
  **Verdict:** confirmed
  Their walker on my stream with 1,000,000 campaigns: residuals -0.88 SE (PASS) and +0.91 SE (BLOCK). The top 20 campaigns carry 16% and 7.5% of all sampled wealth; the largest W/40 is 345. The receipt's residuals range from -2.3 to +4.85 SE, and the three above +3.5 are all under wild, as stated. The sign pattern (BLOCK at 100 tasks, PASS at 200:2) rules out a mean bias.

- **Claim:** The walker matched the released scorer on 960,000 campaigns (verdict and launches identical) and 7,680 exact replays.
  **Verdict:** confirmed
  The receipt counts are 480,000 + 240,000 + 240,000 and 3,840 + 1,920 + 1,920. I re-executed the allowance third (240,000 campaigns identical, 1,920 exact replays, 0 mismatches, receipt section identical). The laws and adversaries thirds were not re-executed. They are supported indirectly: my released-fast-path replicas of 24 law rows and my exact-state replica of stalk match the walker's rates.

- **Claim:** The stated commands run: --quick in about 14 s, 20 tests pass (12 passed and 8 skipped without NumPy), ruff and basedpyright clean with no pyright ignore, receipt sha256 dcce07c6..., and the quick digest ties the receipt to the code.
  **Verdict:** confirmed
  Quick run: 17 s; its integer digest fa1c2156... equals the stored quick_integers_sha256. pytest in the validator environment: 20 passed in 20 s. With .venv and PYTHONPATH=src:.: 12 passed, 8 skipped. ruff format --check and ruff check clean; basedpyright 0 errors; no ignore comments. --join works and overwriting is refused. Running .venv/bin/pytest on the file alone fails to import bench, as they disclosed; sibling directories without __init__.py (for example slack_eval) fail the same way and work in a combined run. Not verified: the single 30-minute full run and the section timings other than allowance (about 4.5 min).

- **Claim:** No tuning on evaluation draws; the module reads no scored pack; every seed is SHA-256 of a name under apex-review/1/math.
  **Verdict:** confirmed
  grep finds no read of slack_scored or slack_summary and no use of apex/1/development or apex/1/scored. All generators come from seed(). One exception without effect: Random(0) at bench/apex_review_math.py:663 only enumerates the variant names.

- **Claim:** 8 candidate adversaries were screened on scratch seeds and 6 kept; three full-size rows re-ran bit-identical under the final code; joining parts written before the summary change equals a fresh run on the quick plan.
  **Verdict:** unverified
  No record of the screening exists to check. For provenance I verified something stronger for one section (the whole allowance section re-ran identical) and nothing for the exact, predictability, laws and adversaries sections beyond the quick-count digest.


## Other fields

```json
{
 "defects": "No defect invalidates a statistical claim. Minor items:\n\n1. **Report, adversary strength.** \"0.69 of a bound\" comes from 86 events in 5,000 campaigns and sits 2.8 SE above the 100,000-campaign estimate of the same adversary (0.50). My exact-state replica gives 0.50. It should not be read as how close an adversary can get; about 0.65 to 0.68 is the supported figure.\n\n2. **Report, agreement with the scored pack.** \"Within Monte Carlo error\" does not hold for the 16 cells below the margin (chi-square 34.9, df 16, p = 0.004). I verified the cause is chance in the pack's draws: three pack rows reproduce exactly, and a third estimate agrees with the first agent's.\n\n3. **`bench/apex_review_math.py:715-716, 755` \u2014 one baseline composition.** Every fixed law and adversary uses ties that are joint passes on 80% of tasks (`j % 5`). Rates and cost are sensitive to this. The same thin law with 70% gives 0.51% / 0.06% and 9.1 launches at 200:3, against 0.88% / 0.53% and 14.4 with 80%. No violation either way, but coverage is narrower than \"12 laws\" suggests.\n\n4. **`bench/apex_review_math.py:1666-1682` \u2014 `join` accepts parts from older code.** It checks only the header (version, plan, policy digests). The stored receipt is such a join, and only the quick-count digest ties it to the present code. I re-ran allowance (identical); the other four sections were not re-run.\n\n5. **`tests/unit/apex_review/test_math.py:472-473, 499-500, 509` \u2014 assertions fitted to realized outcomes.** Examples: highest residual below 5 SE; a shortfall above 3.5 SE allowed only under `wild`. A regenerated receipt on other draws could fail these with correct mathematics. Brittle, not wrong.\n\n6. **`bench/apex_review_math.py:1141-1143` \u2014 edge replay under an adversary.** The replay reuses rounds the walker drew under its own mode. If the exact state chose the other mode at an ambiguous threshold, those rounds come from a different law, still at mean m. At most the 7 replayed edge rows are affected; there is no effect on validity.\n\n7. **`bench/apex_review_math.py:663` \u2014 `Random(0)`.** It is not derived from the SHA-256 domain. It only enumerates variant names and feeds no number.\n\n8. **Receipt format.** It holds strings (\"1/64\", bounds, labels) and booleans, not only integers and rounded decimals as the brief asked. Disclosed.\n\n9. **Test collection.** `.venv/bin/pytest tests/unit/apex_review/test_math.py` alone fails (`bench` not importable, no `__init__.py`). Disclosed, and the same as existing sibling directories. It passes in a full `tests/unit` run or with `PYTHONPATH`.",
 "missed": "1. **K10 exceeds its own nominal 2.5% on the an-tool margin cells, at 100 tasks too.** K10 uses a 95% two-sided interval. On the taskwise exact-margin cells of an-tool, where independence holds, its false PASS rate is 3.06%, 3.24%, 2.86% and 2.97% (60,000 draws each, 5.6 to 11.6 SE above 2.5%). On oa-tool it is 2.12 to 2.26%. The report's \"difference in test size\" is therefore not only a 200-task effect: on an-tool, K10 spends 1.2 to 1.3 times ARCI's 1/40 bound at 100 tasks. This matters for the limits study, because part of the no-swap gap there cannot be closed by any method that keeps the bound.\n\n2. **The coin figure bounds only randomization at the stop.** The receipt shows that 63 to 91% of campaigns at 0.75m and 4 to 78% at 0.5m are retired before round 20, holding almost no PASS wealth. The loss against K10 is the option value of continuing under the 20-launch mean, which E[min(1, W/40)] does not measure. \"Stranded wealth is not the source\" is correct; \"retirement is not the source\" would not follow.\n\n3. **A mean-matched adversary was not tried.** Setting E[D_i] = -m + u_i from the declared shifts removes the AM-GM slack entirely. I ran it on the exact state; it did not beat their adversaries (shares 0.57 / 0.625 at 100:2, 0.43 / 0.24 at 200:3).\n\n4. **Sensitivity to the baseline composition** (defect 3) was not explored. My laws with a 70% composition, time-varying laws, rotating losers and decoy laws showed no violation and no extra cost.\n\n5. **The pack comparison was not tested statistically.** A chi-square would have shown the p = 0.004 on the cells below the margin and prompted the exact-reproduction check I ran.\n\n6. **The split covers only taskwise uniform_m on the two primary panels** (as asked, and disclosed). There is no split for balanced-swap margin cells, where ARCI leads, and no translation of the recoverable parts (overshoot 9 to 16%, compensator 5 to 14% of the allowance) into power at alternatives."
}
```
