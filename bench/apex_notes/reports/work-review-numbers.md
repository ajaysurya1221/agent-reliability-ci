# Independent re-simulation and supplementary K10 comparators (apex-review/1/resim)

## Verdict

- **The previous study's numbers reproduce.** One comparison of 638 crossed 3.5 standard errors; three further checks showed it was chance, not a generator difference.
- **The historical miss is real.** The true gap in that cell is about −0.81 points, so a 300,000-draw study clears the −1 guard about 1% of the time.
- **The no-swap deficit is mostly an error-rate difference.** K10's false PASS rate on the taskwise margin cells is 2.8–3.3% against a nominal 2.5%. Holding K10 to 2.5% removes the deficit at 100 tasks. At 200 tasks the deficit is the price of the 1/72 and 1/50 levels.
- **K10 leg is exact.** Zero mismatches against the installed agentstats gate on 4,768 audited campaigns, and zero between my independent K10 copy and the study's leg on 10.0M campaigns.

## Files (all new; nothing else edited, no git state changed)

- `/home/user/agent-reliability-ci/bench/apex_review_resim.py` — 1,379 lines; ruff format, ruff check and basedpyright strict are clean.
- `/home/user/agent-reliability-ci/bench/apex_review_resim.json` — receipt, 0.5 MB; integers, booleans, strings and 6-decimal numbers only. `quick_integers_sha256 = 9f7a2a95…3219`.
- `/home/user/agent-reliability-ci/tests/unit/apex_review/test_resim.py` — 19 tests.

Partial receipts and logs are in `/tmp/claude-0/s/647859284058/scratchpad/resim/` (`full_*.json`, `full_*.log`).

## Reproduce

```
cd /home/user/agent-reliability-ci && export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
for s in resim bootstrap k10 matched curve; do .venv/validator/bin/python -B -m bench.apex_review_resim --only $s --out /tmp/rs_$s.json; done
.venv/validator/bin/python -B -m bench.apex_review_resim --join /tmp/rs_resim.json /tmp/rs_bootstrap.json /tmp/rs_k10.json /tmp/rs_matched.json /tmp/rs_curve.json --out NEW.json
# one process, about 22 CPU-min:  .venv/validator/bin/python -B -m bench.apex_review_resim --out NEW.json     (--quick: about 8 s)
.venv/validator/bin/python -B -m pytest tests/unit/apex_review/test_resim.py -q -p no:cacheprovider
```

- **Tests, validator environment:** `...................  [100%]` (19 passed, 14 s).
- **Tests, main `.venv` (no NumPy):** `sssssssssss.s.ss..s` (4 passed, 15 skipped, no failures).
- **CPU per section:** resim 4.2 min, bootstrap 5.4, k10 5.1, matched 6.7, curve under 1 s.
- **Total CPU spent:** about 32 minutes, including two superseded resim runs. All three resim runs gave identical cells.
- **Stored receipt:** produced by the per-section route and `--join`; the one-process `--out` route was exercised only with `--quick`.

## What I built

- **Own generator** (`pairs`, `law`, `task_laws`, `generate`), written from the description; `night_stress.draw` is never called. It covers taskwise and whole-round resampling of oriented historical pairs, deterministic swaps on the first 2mn stable tasks, exact-rational thinning, and the whole-round bootstrap.
- **Specification check.** My derived swap count, thinning fraction and target equal the registered ones in 384 of 384 taskwise and whole-round stress cells. The exact mean loss equals the nominal one in 384 of 384.
- **Own bridge to the installed gate** (`installed`, `at_levels`), calling `agentstats.gate.evaluate` directly, with an optional `conf`.
- **Own K10 copy** (`parts`, `decide`, `scores`) in integer arithmetic. It models the package's six-decimal endpoint rounding explicitly, which is a different route from `night_k10`'s band delegation. It delegates only rare-event, tie and constant-arm campaigns.
- **Five sections** (`resim`, `bootstrap`, `k10`, `matched`, `curve`), with `--quick`, `--only` and `--join`.
- **Streams.** Every seed is SHA-256 of `apex-review/1/resim/<role>/<cell label>`.

## 1. Re-simulation against the scored pack

Across 27 cells and 1.6M campaigns there are 158 comparisons, with mean-square z of 0.974 and one flag. Rates are in %, gaps in points; each pair is mine/scored.

| cell (taskwise unless noted) | slack correct | K10 correct | gap (z) | mean launches (z) |
|---|---|---|---|---|
| oa-tool 100/2 near_below | 5.88/6.06 | 7.06/7.08 | −1.18/−1.01 (−1.2) | 15.805/15.704 (+2.0) |
| oa-tool 100/2 half_m | 18.73/18.51 | 19.07/18.79 | −0.34/−0.28 (−0.3) | 17.460/17.486 (−0.5) |
| oa-tool 100/3 near_below | 9.51/9.93 | 11.18/11.21 | −1.67/−1.29 (−2.3) | 14.973/15.039 (−1.2) |
| oa-tool 100/3 half_m | 35.43/35.56 | 35.89/35.84 | −0.46/−0.28 (−0.7) | 17.794/17.803 (−0.1) |
| oa-tool 200/2 near_below | 7.72/7.78 | 12.51/12.31 | −4.79/−4.54 (−1.5) | 15.588/15.586 (0.0) |
| oa-tool 200/2 half_m | 34.84/34.27 | 40.84/40.27 | −5.99/−5.99 (0.0) | 18.554/18.638 (−1.5) |
| oa-tool 200/3 near_below | 16.74/16.75 | 21.38/21.48 | −4.64/−4.73 (+0.4) | 18.012/18.056 (−0.7) |
| oa-tool 200/3 half_m | 67.10/67.41 | 70.48/70.83 | −3.38/−3.43 (+0.2) | 19.126/19.175 (−0.9) |
| an-tool 100/2 near_below | 12.71/12.82 | 19.23/19.29 | −6.52/−6.47 (−0.3) | 16.189/16.134 (+1.2) |
| an-tool 100/2 half_m | 53.05/53.24 | 60.73/60.88 | −7.68/−7.63 (−0.2) | 18.737/18.702 (+0.8) |
| an-tool 100/3 near_below | 21.97/21.96 | 27.99/28.26 | −6.02/−6.30 (+1.3) | 16.842/16.903 (−1.1) |
| an-tool 100/3 half_m | 76.36/76.42 | 82.57/82.59 | −6.21/−6.18 (−0.1) | 18.552/18.564 (−0.3) |
| an-tool 200/2 near_below | 17.70/17.41 | 29.73/29.23 | −12.03/−11.81 (−1.0) | 16.390/16.296 (+1.8) |
| an-tool 200/2 half_m | 74.72/74.31 | 85.34/85.30 | −10.61/−10.99 (+1.6) | 18.203/18.122 (+1.9) |
| an-tool 200/3 near_below | 33.94/33.78 | 45.75/45.38 | −11.81/−11.61 (−0.8) | 18.508/18.512 (−0.1) |
| an-tool 200/3 half_m | 96.07/95.99 | 97.53/97.42 | −1.46/−1.43 (−0.3) | 16.480/16.479 (0.0) |
| an-tool 100/2 near_above | 11.50/11.35 | 10.04/9.66 | +1.47/+1.69 (−1.4) | 17.963/17.857 (+1.9) |
| an-tool 100/3 near_above | 18.31/18.37 | 15.57/15.46 | +2.74/+2.91 (−0.9) | 17.770/17.767 (0.0) |
| an-tool 200/2 near_above | 19.71/19.74 | 18.98/18.94 | +0.73/+0.80 (−0.3) | 18.129/18.209 (−1.4) |
| an-tool 200/3 near_above | 31.44/31.50 | 31.26/31.05 | +0.18/+0.44 (−1.1) | 18.271/18.256 (+0.2) |
| oa-tool 100/2 swap_half_m | 15.41/15.21 | 9.25/9.10 | +6.16/+6.11 (+0.3) | 17.941/17.835 (+1.6) |
| oa-tool 200/3 swap_half_m | 58.09/57.88 | 44.84/44.93 | +13.25/+12.95 (+1.1) | 18.722/18.720 (0.0) |
| oa-tool 100/2 uniform_m | P 1.43/1.36, B 1.34/1.37 | P 2.21/2.12, B 1.83/1.88 | – | 14.848/14.880 (−0.7) |
| oa-tool 100/2 uniform_m, whole_round | P 0.95/1.04, B 0.97/0.92 | P 1.78/1.84, B 1.59/1.52 | – | 14.446/14.470 (−0.5) |
| oa-tool 200/2 uniform_m | P 0.81/0.89, B 1.28/1.29 | P 2.18/2.20, B 1.94/1.88 | – | 14.922/14.882 (+1.0) |
| oa-tool 200/2 uniform_m, whole_round | P 1.52/1.41, B 2.20/2.10 | P 2.72/2.57, B 2.42/2.36 | – | 15.274/15.262 (+0.3) |
| **oa-tool-from201 100/2 identical, bootstrap (300k)** | 72.93/72.73 | 73.64/73.63 | −0.71/−0.91 (+2.1) | **19.361/19.286 (+3.66, flagged)** |

### The one flag: mean launches in the historical miss cell

The module rechecks a flagged cell automatically, and I added a separate, larger two-generator comparison before seeing its result.

| sample of the miss cell | campaigns | mean launches | gap (points) |
|---|---|---|---|
| scored pack | 300k | 19.286 | −0.909 |
| mine, first stream | 300k | 19.361 | −0.712 |
| mine, second stream (recheck) | 600k | 19.319 | −0.781 |
| study's bootstrap (`centered_worlds.draw`), fresh stream (recheck) | 600k | 19.335 | −0.898 |
| mine, `bootstrap` section | 2.4M | 19.325 | −0.797 |
| study's bootstrap, `bootstrap` section | 2.4M | 19.337 | −0.817 |

- **Recheck, pooled 900k against 900k:** launches z = 1.23, gap z = 2.69. No flag, but the gap is elevated; this comparison shares the two samples that triggered the flag.
- **Independent 2.4M against 2.4M:** launches z = −1.73, gap z = +0.59, slack PASS z = +0.79, K10 PASS z = +0.31. The generators agree.
- **Structural check in the tests:** `pairs()` equals `panel_array()` for every panel, and both bootstraps draw the 64 oriented rounds uniformly and independently.
- **Reading:** the scored draw of this cell is about 3.0σ low in mean launches and 1.5σ low in the gap, relative to the pooled 4.8M fresh campaigns.

**Consequence for the guard.** Pooled over the 4.8M fresh campaigns the cell reads:

| quantity | value |
|---|---|
| gap | −0.807 ± 0.016 points |
| mean launches | 19.331 |
| slack PASS | 72.80% |
| K10 PASS | 73.60% |

The scored lower bound sat 0.348 below its estimate. A 300k study therefore needs an estimate above −0.652, which is +2.4σ from the truth. The cell needs about +0.16 points to be a coin flip and about +0.27 for a 95% chance.

### Further cells re-simulated in the `matched` section

- 72 taskwise no-swap alternatives at 30k and 24 taskwise margin cells at 60k (K10 only) give 480 more comparisons, with no flags and mean-square z of 0.86 and 1.06.
- **Largest |z| is 3.47**, just under the threshold: the gap in oa-tool 100/3 near_below. My two independent draws of that cell total 80k campaigns and give slack PASS of 9.42% against 9.93% scored, a combined z of about −3.2. One such cell among roughly 100 is unremarkable, but I could not test it with a second generator (see limitations).
- **Design-level no-swap taskwise gaps:**

| | 100/2 | 100/3 | 200/2 | 200/3 | all 72 cells |
|---|---|---|---|---|---|
| mine | −2.08 | −1.87 | −5.58 | −3.97 | −3.141 |
| scored | −2.07 | −1.89 | −5.63 | −3.89 | −3.139 |

## 2. K10 against the installed package

| check | campaigns or checks | mismatches |
|---|---|---|
| study's vectorized leg vs installed gate, random (4 designs × 2 primary panels × 8 shapes × 2 layouts × 20) | 2,560 | 0 |
| my copy vs installed gate, same campaigns | 2,560 | 0 |
| study's bridge (`reference`) vs my bridge | 640 | 0 |
| my copy vs gate at other levels (`conf` for z = 2.1, and z = 2.2 / 2.05 per side) | 5,120 | 0 |
| endpoints placed 0.5, 0.9, 1.1 and 1.5 half-units either side of the six-decimal rounding, normal and Welch branches | 732 | 0 |
| constant arms, leg and copy vs gate | 2,208 | 0 |
| unpatched gate including the 4000-resample table | 4 (one per design) | 0 |
| my copy vs the study's leg in all simulations | 10.0M | 0 |

In the random sample the gate used fixed_cases 2,386 times and Welch 174 times.

### What happens with constant arms

- **Mechanism.** When every case of an arm gives the same result in all ten runs, the predicted variance is exactly zero. The package takes the standard deviation of ten identical run rates s/n with `mean = sum(xs)/len(xs)`.
- **Which pass counts trigger it.** For 18 of the 101 pass counts at n = 100 and 34 of 201 at n = 200, ten copies summed and divided by ten do not give the copy back, so sd is about 1e-17. At n = 100 these are 11, 21–23, 42, 44, 46, 47, 49, 81, 83, 84, 87, 88, 91, 92, 94 and 98.
- **Effect.** `overdispersion` then returns p = 0.0 and the gate reports a run-wide shock. It replaces the fixed-cases interval by Welch's on run rates, with a standard error near 1e-17. That interval has zero width: PASS if the observed loss is at or below the margin (including exactly at it), BLOCK otherwise, never inconclusive.
- **Without the rounding error**, p = 1.0 and the fixed-cases interval of the j changed cases stands.

Enumerated for nested constant arms (baseline passes 60–95% of tasks, candidate loses j of them):

| design | campaigns | shock fired | verdict differs from exact arithmetic | where |
|---|---|---|---|---|
| 100/2 | 216 | 66 | 13 | j = 2 (the margin): INC becomes PASS |
| 100/3 | 288 | 87 | 11 | j = 3: INC becomes PASS |
| 200/2 | 710 | 179 | 36 | j = 4: INC becomes PASS; j = 5: INC becomes BLOCK |
| 200/3 | 994 | 245 | 55 | j = 5, 6: INC becomes PASS; j = 7: INC becomes BLOCK |

- **Example.** With 100 tasks, a 2-point margin and two certain losses, a baseline of 80 passes gives INCONCLUSIVE and a baseline of 83 gives PASS.
- **The study's leg handles it correctly:** it delegates every zero-predicted-variance campaign to the package.
- **No effect on the benchmark.** Constant arms occur only in the an-tool panel at 100 tasks, in 0.14–0.22% of campaigns. The constant baseline there passes 85 of 100, which sums exactly. I saw 0 rounding shocks in 1,070 constant-arm campaigns out of 10.0M.

## 3. Supplementary comparators

Taskwise no-swap alternatives, 30,000 campaigns per cell, same draws for every method; margin cells at 60,000.

**Calibration.** The binding cell is the an-tool margin cell on the PASS side in all four designs.

| design | plain K10 worst false PASS / BLOCK | matched z (both sides) | SE of z | PASS z for 1/72 on every margin cell |
|---|---|---|---|---|
| 100/2 | 3.27% / 2.45% | 2.105 | 0.013 | – |
| 100/3 | 3.19% / 2.23% | 2.088 | 0.014 | – |
| 200/2 | 2.94% / 2.29% | 2.037 | 0.011 | 2.299 |
| 200/3 | 2.84% / 2.26% | 2.011 | 0.011 | 2.287 |

- For comparison, slack_stop's worst realized rates in the scored pack are at most 1.59% PASS and 1.44% BLOCK at 100 tasks, and 0.90% and 1.30% at 200.
- K10 at the nominal 1/72 quantile (z = 2.2004) still realizes 1.77% and 1.66% false PASS, above 1.39%. The BLOCK side at z = 2.0537 is within 2%.
- The critical values were verified in one pass by re-deciding the same campaigns as the package would.

**Variants.**
- `matched`: one z for both sides at 2.5%.
- `sides`: z per direction at 2.5%. The BLOCK side stays at 1.96, so this is the most K10-favourable error-matched variant.
- `levels`: normal quantiles for 1/72 and 1/50.
- `levels_matched`: PASS z raised until every margin cell keeps 1/72.

**Mean correct rate (%) and gap slack − comparator (points).** Monte Carlo SE of each gap is 0.03–0.05.

| design (cells) | slack | K10 | matched | sides | levels | levels_matched |
|---|---|---|---|---|---|---|
| 100/2 (21) | 15.68 | 17.75 (−2.08) | 14.69 (+0.99) | 15.39 (+0.29) | – | – |
| 100/3 (21) | 26.39 | 28.27 (−1.87) | 24.97 (+1.43) | 25.83 (+0.57) | – | – |
| 200/2 (15) | 24.63 | 30.21 (−5.58) | 28.11 (−3.47) | 28.68 (−4.05) | 24.89 (−0.26) | 23.16 (+1.48) |
| 200/3 (15) | 41.34 | 45.30 (−3.97) | 43.78 (−2.45) | 44.33 (−2.99) | 39.82 (+1.51) | 38.23 (+3.11) |
| 100 tasks (42) | 21.03 | 23.01 (−1.97) | 19.83 (+1.21) | 20.61 (+0.43) | – | – |
| 200 tasks (30) | 32.98 | 37.76 (−4.77) | 35.94 (−2.96) | 36.51 (−3.52) | 32.36 (+0.63) | 30.69 (+2.29) |
| all 72 | 26.01 | 29.15 (−3.14) | 26.54 (−0.53) | 27.23 (−1.22) | – | – |

**By effect, gap slack − comparator (points).**

| design | effect | vs K10 | vs matched | vs sides | vs levels | vs levels_matched |
|---|---|---|---|---|---|---|
| 100/2 | 0.5m | −3.07 | +1.62 | +1.62 | | |
| 100/2 | 0.75m | −3.14 | −0.74 | −0.74 | | |
| 100/2 | 1.25m | −0.01 | +2.10 | −0.01 | | |
| 100/3 | 0.5m | −3.41 | +0.99 | +0.99 | | |
| 100/3 | 0.75m | −3.56 | −0.65 | −0.65 | | |
| 100/3 | 1.25m | +1.35 | +3.93 | +1.35 | | |
| 200/2 | 0.5m | −8.62 | −5.91 | −5.91 | −0.14 | +3.22 |
| 200/2 | 0.75m | −7.51 | −5.63 | −5.63 | −2.11 | −0.27 |
| 200/2 | 1.25m | −0.61 | +1.13 | −0.61 | +1.48 | +1.48 |
| 200/3 | 0.5m | −4.23 | −3.00 | −3.00 | +1.88 | +4.30 |
| 200/3 | 0.75m | −7.82 | −6.13 | −6.13 | −0.38 | +1.98 |
| 200/3 | 1.25m | +0.14 | +1.79 | +0.14 | +3.04 | +3.04 |

**Reading.**
- **100 tasks:** the no-swap deficit disappears once K10 is held to 2.5% on every margin cell. What remains is about −0.7 points at 0.75m.
- **200 tasks:** against K10 at the same nominal levels, slack_stop is level (+0.6). Against K10 actually calibrated to those levels it leads by 2.3. The remaining weak spot is 200/2 at 0.75m.

## 4. Swap-share curve (scored pack only)

| swap share | slack % | K10 % | gap (points) |
|---|---|---|---|
| 0% | 26.04 | 29.04 | −2.99 |
| 10% | 25.65 | 27.35 | −1.70 |
| 20% | 25.26 | 25.67 | −0.41 |
| 30% | 24.87 | 23.98 | +0.89 |
| 40% | 24.48 | 22.30 | +2.18 |
| 50% | 24.09 | 20.61 | +3.48 |
| 60% | 23.70 | 18.92 | +4.77 |
| 70% | 23.30 | 17.24 | +6.07 |
| 80% | 22.91 | 15.55 | +7.36 |
| 90% | 22.52 | 13.87 | +8.65 |
| 100% | 22.13 | 12.18 | +9.95 |

The Monte Carlo SE of each gap is at most 0.01. **Break-even swap share: 23.13% ± 0.06%.**

| split | no-swap gap | swap gap | break-even |
|---|---|---|---|
| 100/2 | −2.18 | +7.04 | 23.6% |
| 100/3 | −2.06 | +12.57 | 14.1% |
| 200/2 | −5.03 | +8.01 | 38.6% |
| 200/3 | −3.41 | +12.30 | 21.7% |
| taskwise | −3.14 | +10.01 | 23.9% |
| mixture50 | −3.02 | +9.95 | 23.3% |
| whole_round | −2.82 | +9.89 | 22.2% |

The pooled lead exists only because half the alternatives carry balanced swaps. Below roughly one swap cell in four, the pooled gap is negative.

## Limitations

- **Policy leg is not independent.** It is the study's own `bench.slack_stop.score`. Independence here covers the generator, the K10 copy and the agentstats bridge.
- **Panels share a loader.** They come through `bench.v21_compare.sources()`, so a loader fault would affect both sides.
- **Coverage is 101 distinct cells of 1,084.** Not re-simulated: the mixture50 layout, the 364 independent synthetic cells, 143 of 144 historical cells, and all but two swap cells.
- **Stress cells have no two-generator test.** I did not call `night_stress.draw`, so equivalence there rests on the 384 of 384 law match and the z-scores. The near-threshold oa-tool 100/3 near_below cell could not be settled the way the historical cell was.
- **One deviation to flag:** for the flagged historical cell I did call the study's historical bootstrap (`bench.centered_worlds.draw`) on fresh streams, as a labelled diagnostic.
- **Flag arithmetic.** With 638 comparisons, about 0.3 exceedances of 3.5 are expected by chance. Rare counts use an exact conditional test mapped to z.
- **Matched comparators are calibrated in-sample.** They use 60k draws per margin cell, taskwise `uniform_m` cells only. The z has an SE of 0.011–0.014, which moves a matched gap by about ±0.3 points on top of the Monte Carlo SE.
- **Matched comparators are not valid procedures.** They are not constrained on `swap_plus_m`, mixture50 or whole_round margins. One global z fitted to the worst panel makes K10 conservative on the others; a better-calibrated fixed-sample test could recover some of that.
- **Interpretation of "replace the normal critical value".** The Welch branch uses the t quantile at the same two-sided level. This is exactly the installed gate's `conf` argument and was audited against it.
- **No comparator was matched to slack_stop's realized error rates**, which sit well below its bounds.
- **Receipt floats** are deterministic on this platform. The tests bind integer counts only (`quick_integers_sha256`).
- **Test prerequisites.** The simulation tests need the Git objects of the study branch and skip when the panels cannot be loaded.
- **The full gate with the reliability table** was run once per design, not per campaign.
- **No frozen file looked wrong.**
