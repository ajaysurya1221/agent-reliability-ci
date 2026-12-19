## Verdict

The first agent's work holds. No statistical-validity defect and no code bug that changes a number. The stored receipt reproduces, and its main figures replicate on my own generator, my own K10 arithmetic and fresh seeds. Two things need correcting: the matched-K10 gaps at 100 tasks are overstated by about 0.3 to 0.5 points, and the headline "the no-swap deficit is mostly an error-rate difference" depends on fitting one critical value to the worst panel.

All my scripts are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-review-numbers/` (domain `apex-review/1/verify-review-numbers/...`). Nothing in the repository was edited.

## What holds

- **Reproducibility.** `--only resim` and `--only curve` reproduce the stored sections exactly. The `--quick` fingerprint matches, `--join` works and refuses to overwrite, 19 tests pass, and ruff and basedpyright are clean. The 99 frozen hashes are OK.
- **Generator.** My taskwise generator samples each task's exact four-outcome law directly, a different mechanism from the study's and the first agent's. Swap count, thinning and exact mean loss match the registration in 192 of 192 distinct (panel, design, shape) laws. On 11 cells every rate, gap and launch mean is within 2.9 standard errors of the scored pack.
- **Historical miss cell.** It is real: the fresh gap is about −0.82 points.

| Sample of the miss cell | Campaigns | Gap (points) | Mean launches |
|---|---|---|---|
| Scored pack | 300k | −0.909 ± 0.065 | 19.286 |
| My bootstrap, stream 1 | 1.5M | −0.831 ± 0.029 | 19.330 |
| My bootstrap, stream 2 | 1.5M | −0.864 ± 0.029 | 19.325 |
| Study's bootstrap, fresh stream | 1.5M | −0.818 ± 0.029 | 19.313 |
| First agent, pooled | 4.8M | −0.807 ± 0.016 | 19.331 |

  Pooling all 9.3M fresh campaigns gives −0.82 ± 0.012, so a 300k study clears the −1 guard about 0.5 to 1% of the time.
- **The one flag is chance.** I re-ran the study's own harness with the registered seed: the stored miss-cell row reproduces exactly (draw hash, counts, joint table). The scored draw is simply 2.4 to 3σ low in mean launches.
- **K10 leg.** Zero mismatches between the study's leg and the installed gate on 648 random campaigns through my own bridge. My own float implementation agrees with the leg on all 3.9M non-special campaigns in the cell re-simulations, and on all but 37 of 1.44M in the matched runs, where it ignores six-decimal rounding.
- **Constant arms.** Every stated detail reproduces: the 18 pass counts at n=100 and 34 at n=200, the zero-width Welch interval, the 80 → INCONCLUSIVE and 83 → PASS example, and the enumeration (66/13, 87/11, 179/36, 245/55 shocks/flips).
- **Swap-share curve.** Recomputed from the pack with my own code, all 11 points and the splits match; break-even is 23.13% ± 0.06%.
- **Plain K10 no-swap gaps and the 200-task level comparators** replicate (table below).

## What needs correcting

**Matched comparators (gap slack − comparator, points; Monte Carlo SE 0.04–0.07).** My critical values come from 400k campaigns per margin cell (the first agent used 60k); alternatives are 20k per cell on my draws.

| Design | Plain K10 | Matched, first agent | Matched, mine (z) | Sides, first agent | Sides, mine | Per-panel calibration |
|---|---|---|---|---|---|---|
| 100/2 | −2.07 | +0.99 | +0.45 (2.081) | +0.29 | −0.13 | −1.43 |
| 100/3 | −1.80 | +1.43 | +1.19 (2.074) | +0.57 | +0.42 | −1.05 |
| 200/2 | −5.65 | −3.47 | −3.94 (2.023) | −4.05 | −4.40 | −5.17 |
| 200/3 | −3.95 | −2.45 | −2.04 (2.027) | −2.99 | −2.70 | −3.53 |
| 100 tasks | −1.94 | +1.21 | +0.82 | +0.43 | +0.15 | −1.24 |
| 200 tasks | −4.80 | −2.96 | −2.99 | −3.52 | −3.55 | −4.35 |
| All 72 | −3.13 | −0.53 | −0.77 | −1.22 | −1.39 | −2.54 |

- **The first agent's critical values are too high in three of four designs** (2.105, 2.088, 2.037 against my 2.081, 2.074, 2.023; 2.011 against 2.027 in the fourth). At 100/2 its value gives an out-of-sample false PASS of 2.37% on the binding cell, not 2.5%. This is in-sample calibration noise of 1 to 2 of its stated standard errors, not a bug.
- **"Removes the deficit at 100 tasks" stands; "slack leads by about 1 point" does not.** The honest reading is roughly level: +0.8 for the matched variant, +0.15 for the sides variant.
- **The residual at 0.75m and 100 tasks is about −1.0** (−1.16 and −0.80), not "about −0.7".
- **Plain K10's worst false PASS is 2.85–3.15%**, not 2.8–3.3%. It is above 2.5% on about 17 of 24 taskwise margin cells and at or below it on the rest (oa-tool, oa-tool-from401).

**200-task level comparators** replicate: K10 at the nominal 1/72 and 1/50 quantiles gives −0.41 and +1.52 (first agent −0.26 and +1.51). Raised until every margin cell keeps 1/72, it gives +1.23 and +3.14 (first agent +1.48 and +3.11).

## Residual caveats

- The policy leg is the study's own `slack_stop.score` in both reviews. My only independent check of it is 440 scalar-state replays, all equal to the fast path.
- The `bootstrap`, `k10` and `matched` sections of the stored receipt were not re-executed bit for bit; I checked them with independent code instead.
- Per-panel calibration is not a deployable procedure; it brackets the matched result from the K10-favourable side.
- The mixture50 layout, the 364 synthetic cells and 143 of 144 historical cells remain un-resimulated by either of us.

## Findings

- **Claim:** The previous study's numbers reproduce; the one comparison of 638 beyond 3.5 standard errors was chance, not a generator difference.
  **Verdict:** confirmed
  My generator samples each task's exact four-outcome law (taskwise) or uses my own index route (whole_round, bootstrap). Law match with the registration: 192 of 192 distinct (panel, design, shape). Eleven cells at 100k to 1.5M campaigns: every rate, gap and launch mean within 2.9 SE of the scored pack. Mine against the study's generators on fresh streams: all |z| at most 2.35, and that one did not replicate on a second 1.5M stream. Decisive check the first agent did not make: the study's own harness with the registered seed reproduces the stored miss-cell row exactly, so the low scored launch mean (19.286 against about 19.32 to 19.33 fresh) is the registered draw.

- **Claim:** The historical miss is real: true gap about -0.81 points (-0.807 +/- 0.016), so a 300,000-draw study clears the -1 guard about 1% of the time.
  **Verdict:** confirmed
  My bootstrap: -0.831 +/- 0.029 and -0.864 +/- 0.029 on two 1.5M streams. The study's bootstrap on a fresh stream: -0.818 +/- 0.029. Pooled with the first agent's 4.8M: about -0.82 +/- 0.012. The estimate has to exceed -0.652 at SE 0.065, which is 2.4 to 2.6 sigma, so the chance is about 0.5 to 1%. The 0.348 offset matches SLACK_RESULTS (-1.256 against -0.909).

- **Claim:** oa-tool 100/3 near_below (largest |z| 3.47, slack PASS 9.42% on 80k against 9.93% scored) could not be settled with a second generator.
  **Verdict:** corrected
  I settled it. My generator at 400k: slack PASS 9.648%, gap -1.629 +/- 0.044. The study's night_stress.draw on a fresh 400k stream: 9.596%, gap -1.613 +/- 0.045. The two agree (z 0.79 and -0.25). The stored 60k row reproduces exactly from the registered seed. So the scored cell is a chance-high draw of about 2.6 sigma: scored gap -1.287 against a true value of about -1.62, which is 0.33 points too favourable to slack in that one cell.

- **Claim:** K10 leg is exact: zero mismatches against the installed agentstats gate on 4,768 audited campaigns and zero between the copy and the study's leg on 10.0M campaigns.
  **Verdict:** confirmed
  The receipt counts add up (2,560 random plus 2,208 constant; 5.2M plus 4.8M). Independently, through my own bridge to agentstats.gate.evaluate: 0 of 648 random campaigns mismatch the study's leg (601 fixed_cases, 47 Welch), and 0 of 430 checks at other confidence levels. My float implementation written from the agentstats source agrees with the leg on all 3.9M non-special campaigns in the cell re-simulations (constant-arm and rare campaigns excluded). In the matched runs it ignores six-decimal rounding and differs on 37 of 1.44M.

- **Claim:** Constant arms: rounding in sum(xs)/len(xs) makes the overdispersion pretest fire for 18 of 101 pass counts at n=100 and 34 of 201 at n=200, giving a zero-width Welch interval; enumerated flips are 13, 11, 36 and 55; no effect on the benchmark.
  **Verdict:** confirmed
  With agentstats.intervals.mean and sd directly I get the same 18 counts (11, 21-23, 42, 44, 46, 47, 49, 81, 83, 84, 87, 88, 91, 92, 94, 98) and 34 at n=200. Package calls: baseline 80 with 2 losses at 100/2 gives INCONCLUSIVE (fixed_cases, CI [-0.026359, -0.013641]); baseline 83 gives PASS (Welch, CI [-0.02, -0.02], p = 0.0). My enumeration gives shocks/flips of 66/13, 87/11, 179/36 and 245/55 with the same directions. I extended the 'no effect' check beyond the first agent's cells: an-tool at 100 tasks under the historical bootstrap and whole_round layouts has constant arms in 0.17 to 0.33% of campaigns and 0 rounding shocks in 300k.

- **Claim:** Plain K10's worst false PASS on taskwise margin cells is 2.8-3.3% against a nominal 2.5%; the binding cell is the an-tool margin cell on the PASS side in all four designs.
  **Verdict:** corrected
  The binding cell and direction are confirmed. With 400k campaigns per cell the worst rates are 3.15%, 3.15%, 2.85% and 2.86%, so the range is 2.85 to 3.15%. The first agent's 3.27% at 100/2 is a draw about 2 sigma high (scored 3.06%, mine 3.08 to 3.15%). The excess is not universal: K10 is at or below 2.5% on oa-tool and oa-tool-from401, and above it on about 17 of 24 taskwise margin cells in the scored pack.

- **Claim:** Matched critical values 2.105 / 2.088 / 2.037 / 2.011 (SE 0.011-0.014); matched gaps +0.99 / +1.43 / -3.47 / -2.45; sides +0.29 / +0.57 / -4.05 / -2.99; all 72 cells -0.53 and -1.22.
  **Verdict:** corrected
  The first agent's values applied to my fresh draws reproduce its gaps (+0.93, +1.53, -3.56, -2.49; sides +0.25, +0.68, -4.12, -3.00), so the pipeline is right. But the values are in-sample quantiles from 60k draws. Calibrating on 400k per margin cell gives 2.081 / 2.074 / 2.023 / 2.027, and gaps of +0.45 / +1.19 / -3.94 / -2.04 (sides -0.13 / +0.42 / -4.40 / -2.70). All 72: -0.77 matched, -1.39 sides. The first agent's z is 1 to 2 of its own SEs high in three designs; at 100/2 it yields 2.37% out-of-sample false PASS on the binding cell rather than 2.5%.

- **Claim:** The no-swap deficit is mostly an error-rate difference; holding K10 to 2.5% removes the deficit at 100 tasks, leaving about -0.7 points at 0.75m.
  **Verdict:** corrected
  True only for one critical value fitted to the worst panel and applied to all. At 100 tasks that gives about +0.8 (matched) or +0.15 (sides), so roughly level, not a 1.2-point lead. The 0.75m residual is about -1.0 (-1.16 and -0.80). If each panel's K10 is calibrated to exactly 2.5% on its own margin cell, the gaps are -1.43, -1.05, -5.17 and -3.53 (all 72: -2.54 against -3.13 plain). So the excess error itself accounts for about 0.6 of 3.1 points; the rest comes from making K10 conservative on the panels where it was already valid. The first agent noted this qualitatively in its limitations but did not quantify it, and its verdict line overstates.

- **Claim:** At 200 tasks, K10 at the nominal 1/72 and 1/50 levels is level with slack_stop (+0.6: -0.26 at 200/2, +1.51 at 200/3); calibrated to those levels slack leads by 2.3 (+1.48, +3.11), PASS z 2.299 and 2.287.
  **Verdict:** confirmed
  The quantiles 2.2004 (PASS, 1/72) and 2.0537 (BLOCK, 1/50) are the right sides and levels. On my draws the nominal-level gaps are -0.41 +/- 0.06 and +1.52 +/- 0.07 (pooled +0.55). My 400k calibration gives PASS z of 2.292 and 2.291 and gaps of +1.23 and +3.14 (pooled +2.19). K10 at the nominal 1/72 quantile realises 1.66 to 1.73% false PASS on an-tool, above 1.39%, as stated.

- **Claim:** Swap-share curve: pooled gap from -2.99 (0% swaps) to +9.95 (100%), +3.48 at 50%; break-even 23.13% +/- 0.06%; per-design and per-layout break-evens as tabulated.
  **Verdict:** confirmed
  Recomputed from bench/slack_scored.json.gz with my own code: no-swap 26.04 against 29.04 (-2.994), swap 22.13 against 12.18 (+9.948), all eleven curve points equal, break-even 23.13% +/- 0.06. Splits match: 23.65, 14.06, 38.59 and 21.69% by design; 23.87, 23.32 and 22.18% by layout. Design-level taskwise no-swap gaps of -2.066, -1.888, -5.635, -3.895 and -3.139 overall also match.

- **Claim:** The stated commands run; the receipt was produced by the per-section route and is tied to the code by quick_integers_sha256; 19 tests pass; lint and types are clean.
  **Verdict:** confirmed
  I ran --only resim (4.9 CPU-min), --only curve, --quick (10 s) and --join. The resim and curve sections equal the stored receipt exactly, the quick fingerprint matches, and --join refuses to overwrite. pytest: 19 passed in 13.5 s. ruff format, ruff check and basedpyright strict are clean. Working tree clean; 99 frozen hashes OK. I did not re-execute the bootstrap, k10 or matched sections or the one-process --out route (the first agent also says the latter was exercised only with --quick).

- **Claim:** Unfavourable results were reported (no-swap deficits, the real historical miss, break-even near one swap cell in four, the 200/2 weak spot at 0.75m, limitations).
  **Verdict:** confirmed
  The tables carry the unfavourable figures and they match the receipt. Two framings lean favourable: the verdict line on the error-rate explanation (see above), and the summary 'mean-square z 0.974', which includes degenerate z = 0 comparisons (the slack_BLOCK metric has mean square 0.53). On non-degenerate metrics the values are 0.99 (slack PASS), 1.01 (gap) and 1.18 (launches), all unremarkable. Four of 638 comparisons exceed |z| = 3 against 1.7 expected, clustered in the oa-tool 100/3 near_below cell.

- **Claim:** The whole simulation chain is independent of the study.
  **Verdict:** unverified
  The first agent states that the policy leg is the study's own bench.slack_stop.score and that panels share a loader; that is accurate. My check of the fast path is limited to 440 scalar-state replays, all equal. Neither review re-implements the policy, and neither re-simulated the mixture50 layout, the 364 synthetic cells or 143 of 144 historical cells.


## Other fields

```json
{
 "defects": "No defect changes a reported number beyond its stated uncertainty. Weaknesses found in `/home/user/agent-reliability-ci/bench/apex_review_resim.py`:\n\n1. **`calibrate()` (about lines 1028-1123): in-sample critical values.** The matched values are empirical quantiles of the same 60k margin draws, taken as a maximum over panels, and `binding_se` covers only the binding cell. Against a 400k calibration the values are high by 0.024 (100/2), 0.014 (100/3) and 0.014 (200/2), and low by 0.016 (200/3). The sensitivity is about 21 gap points per unit of z at 100 tasks, so the 100/2 matched gap moves from +0.99 to +0.45. The report's \"\u00b10.3 points\" caveat is the right order but the realised error at 100/2 exceeds it.\n\n2. **`recheck()` (about lines 727-752): the `stands` criterion is diluted.** It pools the flagged first sample into \"mine\" and pools the scored row with fresh draws of the study's generator into \"study\". A persistent difference between the pack and fresh draws would be diluted this way. Here the pooled gap z was still 2.69. The separate `bootstrap` section (fresh against fresh) and my exact reproduction of the stored row close the question, but the criterion alone would not.\n\n3. **`digest()` (about lines 615-624): `mean_square_z` is deflated.** It averages in comparisons with zero standard error (z = 0) and discrete exact-test z values, for example slack_BLOCK at 0.53. It should be computed over non-degenerate comparisons or reported per metric.\n\n4. **Report wording, not code.** \"K10's false PASS rate on the taskwise margin cells is 2.8-3.3%\" is the worst cell per design, not all cells; the 3.27% figure is a draw about 2 sigma high. \"The no-swap deficit is mostly an error-rate difference\" holds only under worst-panel calibration.\n\n5. **Independence is narrower than \"own K10 copy\" suggests.** `parts()` and `decide()` follow the formulas of `bench/night_k10.py` (same integer quantities). The real independent evidence is the audit against the package, which is sound.\n\n6. **Detection power is limited by the scored pack.** With 60k scored draws per stress cell and a 3.5 SE flag, a generator difference under about 0.6 points at a 10% rate would not flag. That is inherent to the design and is reported through z statistics, but the phrase \"numbers reproduce\" should be read with it.\n\nChecked and found correct:\n- No tuning on the scored pack; calibration and evaluation streams are disjoint.\n- The 200-task sides and levels are right (PASS 1/72 gives z 2.2004, BLOCK 1/50 gives z 2.0537; allowances 833 and 1,200 of 60k).\n- The Welch branch uses the t quantile at the same level, exactly as the package's `conf` argument does.\n- The generator implements the stated law: per-task chi-square against the exact law gives z of -0.44, +1.44, -0.29 and +0.69 for its `generate`.",
 "missed": "1. **Exact replay of stored rows.** The first agent argued the flagged miss cell was chance from fresh-against-fresh comparisons. It did not replay the scored rows from the registered seed. I did, with `bench.slack_eval_paths.cell` and the pack's seed: the miss cell (300k) and oa-tool 100/3 near_below (60k) reproduce exactly (draw hash, method counts, joint table, scalar checks). That rules out a code or platform difference.\n\n2. **Two-generator test of the near-threshold stress cell.** The first agent left oa-tool 100/3 near_below open (|z| 3.47). At 400k each, my generator and the study's `night_stress.draw` on a fresh stream agree: slack PASS 9.65% and 9.60%, gap -1.63 and -1.61. The scored value (9.93%, gap -1.29) is a chance-high draw that flatters slack by about 0.33 points in that cell.\n\n3. **Per-panel calibration.** If each panel's K10 is held to exactly 2.5% on its own margin cell, the no-swap gaps are -1.43, -1.05, -5.17 and -3.53 (all 72 cells: -2.54 against -3.13 plain). K10's excess error therefore explains only about 0.6 of the 3.1-point deficit. The rest of the \"matched\" effect is the cost of applying the an-tool critical value to panels where K10 was already at or under 2.5%. The fair statement is a bracket: between -2.5 (per-panel) and -0.8 (worst-panel) over all 72 cells, and between -1.2 and +0.8 at 100 tasks.\n\n4. **Out-of-sample error of the matched values.** The first agent's z gives 2.37%, 2.44%, 2.43% and 2.58% false PASS on the binding cell at 400k, not 2.5%. It never checked its calibration on fresh draws.\n\n5. **Constant arms outside taskwise cells.** The \"no effect on the benchmark\" claim was only checked on taskwise cells and a few others. I checked the an-tool family under the historical bootstrap and whole_round layouts: 0.17 to 0.33% constant-arm campaigns and 0 rounding shocks in 300k.\n\n6. **Shared-round boundary errors at 200 tasks, not remarked on.** In the first agent's own table, slack_stop at oa-tool 200/2 uniform_m whole_round shows false PASS 1.52% and false BLOCK 2.20%. My 100k draws from each generator give 1.49 to 1.50% and 2.22 to 2.23%. These exceed 1/72 (1.39%) and 1/50 (2.00%). The previous study discloses the shared layouts as sensitivity analyses where conditional independence fails, so this is not a guarantee violation, but the report should have said so beside the numbers.\n\n7. **No comparator matched to slack_stop's realised error.** Slack's realised rates on taskwise margin cells are at most 1.59% and 1.44% at 100 tasks, and 0.90% and 1.30% at 200. The first agent lists this as not done; I did not do it either. It would move the comparison in slack's favour, so nothing unfavourable is hidden.\n\n8. **Still not re-simulated by either review:** the mixture50 layout, the 364 independent synthetic cells and 143 of 144 historical cells. The policy leg itself is not independently re-implemented.\n\nReproduce (validator environment, one thread, from the repository root), with V = `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-review-numbers`:\n- `python -B $V/v1_law.py` (law checks)\n- `python -B $V/v2_sim.py '<jobs json>' out.json` (cells; log in `$V/sim_main.log`)\n- `python -B $V/v3_exact.py <cell label> ...` (exact replay)\n- `python -B $V/v4_k10.py` (package audit; `$V/k10.log`)\n- `python -B $V/v5_matched.py 400000 20000 out.json` (matched comparators; `$V/matched_big.log`, and `$V/matched_full.log` for the 60k calibration)\n- `python -B $V/v6_curve.py` (curve)\n- `python -B $V/v7_const.py` (constant arms)\n\nTotal CPU used was about 25 minutes, one job at a time."
}
```
