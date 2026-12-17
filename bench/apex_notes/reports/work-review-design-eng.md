# Design and engineering audit of the near-margin handoff (`apex-review/1/design`)

**Verdict.** The scored numbers reproduce from the packs, but the policy is co-adapted to the benchmark. It was trained on exactly the 1,084 scored laws, hard-codes the benchmark swap size, and its retirement features name the panel. On laws just outside that family the 20-launch mean breaks (up to 30.1) and leads flip to deficits (down to −21.8 points). The selection rule could not protect the −1 point guard, and the branch breaks two tests that pass on main.

## What I built

| File | Content |
|---|---|
| `/home/user/agent-reliability-ci/bench/apex_review_design.py` | Seven sections: `lock`, `source`, `packs` (standard library only, about 1 s), `laws`, `panels`, `outside` (NumPy and agentstats), `recorded` (hand-copied command results). Options `--quick`, `--only`, `--join`. |
| `/home/user/agent-reliability-ci/bench/apex_review_design.json` | Full receipt, 191 KB, sha256 `2e15a473…`. Integers, strings, booleans and decimals of at most 6 places. |
| `/home/user/agent-reliability-ci/tests/unit/apex_review/test_design.py` | 15 tests. |

No other repository file was touched. All 99 frozen hashes still match.

Reproduce:
```
cd /home/user/agent-reliability-ci && export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
.venv/validator/bin/python -B -m bench.apex_review_design --out NEW.json                           # all sections, 2m25s
.venv/validator/bin/python -B -m bench.apex_review_design --out NEW.json --only lock,source,packs  # pack-only, ~1 s, no NumPy
.venv/validator/bin/python -B -m bench.apex_review_design --out NEW.json --quick                   # ~6 s
.venv/validator/bin/python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/apex_review/test_design.py
```
- The first command reproduced the stored receipt byte for byte (`cmp` identical).
- Tests: `15 passed in 10.12s` in the validator environment; `10 passed, 5 skipped` in the project environment (NumPy missing).
- `ruff format`, `ruff check` and `basedpyright`: clean on both files (0 errors).
- Streams: SHA-256 of `apex-review/1/design/outside/<panel>/<n>/<m>/<law>/<loss>`, `…/panels/<panel>/<n>/<layout>` and `…/test/…`.

## 1. Co-adaptation

### Training laws are the scored laws
- `bench/slack_stop_draw.py:36-37` builds the training roster as `cells(...) + grid(...)`, the registered grid itself.
- Measured: 1,084 of 1,084 settings shared, 432 of 432 scored alternatives in training, 0 differences in `swap_pairs`, `thinning`, `loss`, `target`. Only the seeds differ.
- The sizing survey scores only settings with a target and puts weight 1.0 on the stress alternatives (`slack_stop_search.py:39`, `:157`).
- The fit uses stage and shape labels and the truth (`slack_stop_fit.py:36`, `:45`, `:73`).
- The refit gave 11,200 draws to 8 named 100-task, 2-point settings (`slack_stop_calibrate.py:48-49`). One of them is `transfer/oa-tool-from201/100/2/identical`, the setting that later missed the guard.

Campaigns drawn per fitting stage:

| Design | Settings (hist / indep / stress) | Survey | Fit | Check | Refit |
|---|---|---:|---:|---:|---:|
| 100:2 | 299 (40 / 91 / 168) | 14,480, no recorded command | 189,020 | 195,120 | 350,250 |
| 100:3 | 299 | 14,480 | 352,350 | 395,200 | none |
| 200:2 | 243 (32 / 91 / 120) | 10,720 | 277,150 | 312,000 | none |
| 200:3 | 243 | 10,720 | 277,150 | 312,000 | 216,650 |

### Fitted integers in `bench/slack_stop_lock.json`
Each design stores 6,224 integers: 20 stake integers (17 searched), 2,304 cutoffs (8 looks × 288 strata) and 3,900 corrections. Total 24,896, with 5,795 nonzero corrections. That is 30 to 57 fit campaigns per stored integer.

| Design | Nonzero corrections | Cutoffs closed (−1) | Nonzero in the 5 pass-rate blocks (of 500) | Nonzero in the 14 swap-regime blocks |
|---|---:|---:|---:|---:|
| 100:2 | 1,546 | 456 | 232 | 515 |
| 100:3 | 1,529 | 544 | 232 | 485 |
| 200:2 | 1,367 | 718 | 224 | 438 |
| 200:3 | 1,353 | 891 | 222 | 424 |

### The benchmark swap size k = 2mn/100 inside the policy
All in `bench/slack_stop_model.py`:
- `:67` `k = 2 * m * n // 100`
- `:72` round-1 detector `(gain >= k - 1) & (loss >= k - 1) & (c >= 2 * k)`
- `:74` `c >= 2 * k`
- `:82` `balanced = (gminus >= k - 1) & (2 * gplus >= k - 1)`
- `:126` `k = 2 * n * m // 100`
- `:128` `100 * (loss + gain) >= 4 * n * m + 3 * n`, which is 2k plus 3 per 100 tasks
- `:129` `strength * k // maximum(amount, 1)`

The regime flag then drives:
- forecasts (`:85`), stakes (`:152`, `:159`, `:166`) and the retirement mode (`:83`);
- the retirement stratum and 14 of 39 correction blocks;
- both the scalar state (`slack_stop_state.py:149`, `:217`) and the fast path (`slack_stop_paths.py:98`, `:179`).

The benchmark uses the same size in all three generators: `night_stress.py:69`, `v21_worlds.py:37`, `centered_worlds.py:86`.

### Pass-rate bins name the panel
- The feature is `successes // (f * t)` (`slack_stop_model.py:211`).
- It is binned at (72, 76, 77, 78, 79, 80, 82, 85) (`edge_stop_features.py:106`) and splits the cutoff strata at 79 (`:95`).
- It enters five correction blocks (2, 16, 21, 27, 36; lines `:122`, `:136`, `:141`, `:147`, `:156`). Block 27 is pass-rate bin × volatility bin.

| Panel | Tasks | Pooled pass rate | Feature value | Bin | Side of 79 |
|---|---:|---:|---:|---:|---|
| oa-tool | 100 | 78.78 | 78 | 3 | below (65% of campaigns at look 16) |
| an-tool | 100 | 84.73 | 84 | 7 | above |
| clinc | 100 | 77.28 | 77 | 2 | below |
| oa-tool-from201 | 100 | 80.05 | 80 | 5 (the only panel in bins 4–5) | above |
| oa-tool-from401 | 100 | 77.66 | 77 | 2 | below |
| an-tool-from201 | 100 | 84.91 | 84 | 7 | above |
| an-tool-from401 | 100 | 78.00 | 78 | 3 | below |
| oa-tool | 200 | 77.48 | 77 | 2 | below |
| an-tool | 200 | 83.29 | 83 | 7 | above |
| clinc | 200 | 78.34 | 78 | 3 | below |
| oa-tool-from201 | 200 | 82.58 | 82 | 6 | above |
| an-tool-from201 | 200 | 87.22 | 87 | 8 | above |

Bayes accuracy of naming the panel from the bins (20,000 baseline campaigns per panel, taskwise; whole-round bootstrap is within 2 points):

| Tasks | Chance | Pass-rate bin, looks 2 / 5 / 16 | With volatility bin, looks 2 / 5 / 16 |
|---|---:|---|---|
| 200 (5 panels, 5 distinct bins) | 20.0% | 78.4 / 86.1 / 95.7% | 91.2 / 97.0 / 99.4% |
| 100 (7 panels, 4 distinct bins) | 14.3% | 44.5 / 47.5 / 51.0% | 58.6 / 74.2 / 85.3% |

"No source identity is a scoring input" is literally true. At 200 tasks it is empty in practice.

### K10 outputs in fitting
- Only `bench/slack_stop_calibrate.py` uses them; the draw, search, train and fit modules do not name K10.
- `:14` imports the K10 scorer and `:76` scores every historical training batch with it.
- `:109`, `:118` set the reference `min(0.998, k10 + 0.003)` per historical setting.
- `:146`, `:151`, `:153` add a quadratic shortage penalty, with risk 450 (`:120`) or 1,200 (`:124`).
- It applies to 100:2 and 200:3 (`REFIT`, `:26`) and to 11 blocks (`FIELDS`, `:25`), three of them pass-rate blocks (2, 16, 21).
- Selection also uses K10 (`slack_select.py:33`), which is legitimate.

### Generalization test
20,000 fresh campaigns per setting, taskwise, 56 settings, 1.12M campaigns. Cells show ARCI % / K10 % (gap), then L = ARCI mean launches. Largest standard errors: 0.36 points on a gap, 0.08 on a mean.

| Law at loss 0.5m | oa-tool 100:2 | an-tool 100:2 | oa-tool 200:3 | an-tool 200:3 |
|---|---|---|---|---|
| no swap (in family) | 18.9 / 19.1 (−0.2), L 17.48 | 52.9 / 60.6 (−7.8), L 18.59 | 67.4 / 70.8 (−3.4), L 19.05 | 96.2 / 97.5 (−1.3), L 16.41 |
| swap k, fixed (in family) | 15.3 / 8.8 (+6.5), L 17.92 | 44.8 / 12.9 (+31.9), L 18.65 | 57.8 / 44.6 (+13.2), L 18.74 | 94.3 / 73.8 (+20.5), L 17.39 |
| swap k/2 | 14.2 / 13.0 (+1.1), L 15.05 | 58.2 / 30.6 (+27.6), **L 25.34** | 68.2 / 56.6 (+11.6), **L 24.09** | 80.6 / 89.6 (**−9.0**), L 17.34 |
| swap 2k | 11.8 / 4.5 (+7.3), L 16.21 | 32.8 / 2.4 (+30.4), L 16.20 | 52.1 / 25.0 (+27.1), L 18.43 | 90.7 / 35.0 (+55.6), L 17.64 |
| swap k, random tasks per campaign | 15.5 / 8.7 (+6.8), L 18.01 | 45.3 / 13.2 (+32.0), L 18.58 | 58.0 / 45.3 (+12.7), L 18.68 | 94.2 / 73.5 (+20.6), L 17.43 |
| swap k, each task flips w.p. 0.75 per round | 11.8 / 11.5 (+0.3), L 14.66 | 35.7 / 20.5 (+15.2), **L 24.12** | 62.2 / 46.5 (+15.7), **L 30.03** | 47.6 / 69.4 (**−21.8**), L 17.87 |
| random tasks and flips | 11.3 / 11.6 (−0.2), L 14.66 | 35.6 / 20.4 (+15.1), **L 24.17** | 61.6 / 45.6 (+16.0), **L 30.10** | 47.3 / 68.7 (**−21.4**), L 17.84 |

- **Harness check.** The 8 in-family alternatives agree with the scored pack: z between −0.35 and +1.66, mean launches within 0.13.
- **Cost.** 6 of 40 outside settings have a mean above 20 by more than 3 standard errors: 24.1 to 30.1 launches, with 57 to 83% of campaigns above 20. No in-family setting does. The 20-launch mean is a property of the policy on the benchmark, not of the policy.
- **Power.** ARCI is ahead in 15 of 20 outside alternatives and behind in 3. On an-tool 200:3 a half-size swap turns a +20.5 lead into −9.0, and intermittent flips give −21.8.
- **Placement.** Random placement changes nothing (+18.04 against +18.03 averaged), so the detector counts tasks and does not memorize positions.
- **Validity holds.** On the same 7 laws at loss exactly m, no ARCI directional error exceeds 68% of its allowance (largest rate 1.415%). Largest outside-family mean launches there is 19.5.
- **Comparator error.** K10's false PASS at the margin reaches 3.21% (642 of 20,000; the scored pack shows 3.24% taskwise), above its nominal 2.5%. ARCI is at most 1.6% and is held to 1.39% at 200 tasks. The head-to-head is not at matched error.
- **Caveat.** I built these laws after reading the policy, so they target k and are diagnostic, not representative. Randomly placed 0.75 flips do occur in training as `challenge/swap75`, but only at zero loss under whole-round bootstrap.

## 2. Selection and guard arithmetic

### Reproduction
- All 288 stored historical contrasts (144 development, 144 scored) rebuild from the 3×3 decision tables: same wins and losses, lower bounds within 1e-12.
- The selector re-run reproduces the registered choice exactly (256 maps, slack_stop at all four designs).
- Pooled gaps on the 432 alternatives:

| Group | Development | Scored |
|---|---:|---:|
| All 432 | +3.4551 | +3.4774 (net 901,347 of 25,920,000) |
| With swaps | +9.9153 | +9.9484 |
| Without swaps | −3.0052 | −2.9936 |

- The lead vanishes when swap settings are 23.13% of the mix.
- No selection optimism: across the 144 historical settings, scored minus development has mean −0.011 and SD 0.177 against 0.182 predicted from the standard errors. 5 of 104 informative settings shifted by more than 2 SE.
- Per-setting gaps and standard errors are in `sections.packs.cells`. Development SE averages 0.136 points (largest 0.344); the largest scored half-width is 0.465.

### The missed setting, `transfer/oa-tool-from201/100/2/identical`

| | Draws | Gap | SE | Simultaneous lower |
|---|---:|---:|---:|---:|
| Development | 20,000 | −0.530 (1,266 vs 1,372) | 0.257 | −2.317 |
| Scored | 300,000 | −0.909 (17,770 vs 20,496) | 0.065 | −1.256 |

- The scored half-width is 0.348, so the scored estimate had to reach **−0.652** to clear −1.
- The −0.60 tolerance sat 0.052 points above that, 0.20 of a development SE. The development estimate sat 0.27 SE inside the tolerance.
- From the development draws alone, the chance of this miss was **33%**. An estimate exactly at the tolerance has 42%. The scored result is −1.43 SE from development, unremarkable.
- Operating curve for this setting's variance:

| True gap | Development accepts (estimate ≥ −0.60) | Scored clears −1 |
|---:|---:|---:|
| −0.45 | 72% | 99.9% |
| −0.60 | 50% | 79% |
| −0.65 | 42% | 51% |
| −0.70 | 35% | 23% |
| −0.80 | 22% | 1% |
| −0.90 | 12% | 0% |

- In 16 of 144 settings the clearing estimate is above −0.60 (range −0.980 to −0.533). There, an estimate at the tolerance is expected to fail.
- The tolerance was not a constraint. In `slack_select.py:49-50` it is a soft penalty in the fourth lexicographic position: one point of worst-setting shortfall costs 1.3 points of pooled lead.
- No candidate was safe on this setting in development: combined_policy −0.495 ± 0.266, slack_predict −3.28, slack_stake −7.60.
- The deficit is structural. The same setting was negative in all five scored packs, always near the budget:

| Study | Draws | Gap | Stored lower | Mean launches |
|---|---:|---:|---:|---:|
| night_best | 100,000 | −3.400 | −4.115 | 18.97 |
| next_best | 100,000 | −1.102 | −1.813 | 18.80 |
| edge_predict | 300,000 | −0.410 | −0.780 | 19.27 |
| combined | 150,000 | −0.479 | −0.998 | 19.26 |
| slack | 300,000 | −0.909 | −1.256 | 19.29 |

### Development sample needed

| Target | Missed setting (variance 0.132) | Most variable setting, `challenge/oa-tool/100/2/mixed2` (variance 0.237, clearing −0.535) |
|---|---:|---:|
| Point estimate at −0.60 is 95% sure to clear | 1,307,389 | impossible, the tolerance is below the clearing estimate |
| Separate clearing estimate from −0.45, one setting, 5% / 80% | 199,345 | 2,043,475 |
| Same, Bonferroni over 144, 80% power | 577,845 | 5,923,474 |
| Same, 90% power | 704,183 | 7,218,569 |

The 700,000 cap in the new protocol fits the missed setting. It does not fit the high-variance settings; those currently have gaps of several points, so this matters only if a candidate is near −0.5 there.

### Rule "development lower bound above −0.45" applied to slack_stop at 20,000 draws
The protocol does not say which bound, so I tried three:

| Bound | Settings at or below −0.45 | Within 0.60 of the limit |
|---|---:|---:|
| One-sided 95% per setting | 3 | 55 |
| Bonferroni over 144 (z = 3.39) | 6 | 58 |
| The registered simultaneous bound | 22 (its floor with zero variance is −0.360) | not computed |

The three settings under the one-sided bound (first three rows) and the three more under Bonferroni:

| Setting | Dev gap ± SE | Lower (one-sided / Bonferroni) | Draws needed if the estimate holds (Bonferroni z) | Scored gap |
|---|---|---|---:|---:|
| transfer/oa-tool-from201/100/2/identical | −0.530 ± 0.257 | −0.952 / −1.401 | none, estimate below limit | −0.909 |
| primary/oa-tool/200/3/identical | −0.550 ± 0.055 | −0.641 / −0.737 | none, estimate below limit | −0.521 |
| transfer/oa-tool-from201/200/3/identical | −0.415 ± 0.046 | −0.490 / −0.569 | 388,132 (91,282 at one-sided z) | −0.455 |
| transfer/an-tool-from401/100/3/identical | −0.365 ± 0.043 | pass / −0.510 | 57,909 | −0.380 |
| challenge/oa-tool/100/2/swap50 | +0.260 ± 0.297 | pass / −0.746 | 40,120 | +0.384 |
| transfer/oa-tool-from201/100/2/uniform_2m | +0.275 ± 0.292 | pass / −0.715 | 37,262 | +0.457 |

- By the scored pack, three settings have a true gap at or below −0.45. The incumbent therefore fails Apex criterion 3 at 100:2 and at 200:3 whatever the sample, and maps containing it will be ranked by violation size.
- A second stage for about 55 settings at the cap is up to 37M extra draws per candidate map.

## 3. Engineering, by running (Linux x86_64, Python 3.12.16)

**(a) Full suite**, `.venv/bin/python -B -m pytest -q -o addopts= -p no:cacheprovider -rs`: **8,835 passed, 4 failed, 175 skipped in 2,603 s**.
- Two failures are regressions of tracked tests: `tests/unit/planning/test_plan_change.py::test_fx3_late_signal[final-return]` and `[last-index-written]` ("DID NOT RAISE KeyboardInterrupt").
  - The test file is identical to main.
  - Run against `origin/main` extracted to scratch, all 4 variants pass.
  - Cause: the tests raise a signal at the line `return code` of `arci.change.check_change` (`src/arci/change.py:1375` on main). This branch moved that line into `_launch_campaign` (`:1588`).
  - Linux CI would be red on this branch.
- The other two failures are in another reviewer's unfinished `tests/unit/apex_review/test_resim.py`, not the handoff.
- Skips: 130 for missing NumPy, SciPy, agentstats or the validator; 45 for other reasons (LangChain 15, Python 3.14, filesystem, root).
- Of the 130, 75 are tracked tests in 25 files and 55 are in the new review files. By directory: centered_bench 6, combined 5, edge_predict 1, logs 1, next_choice 4, next_predict 4, night_selection 5, night_shrink 4, night_stake 5, night_stress 2, paired_change 2, slack_eval 1, slack_predict 5, slack_selection 1, slack_stake 4, slack_stop 4, tuned_bench 10, v8_bench 9, v8_committed 1, v8_incidents 1.
- The per-file list is in `sections.recorded.suite.tracked_files_with_numeric_skips`.
- CI has no validator job, so these 75 never run there.

**Validator selection** (the "Local checks" list of `bench/SLACK_RESULTS.md`, an extra beyond the brief): **301 passed, 1 failed in 51 s**. `tests/unit/slack_selection/test_slack_evidence.py::test_reconstruct_both_phases` fails with "use the registered isolated validator" (the zlib string). The handoff reported 299 passed on Windows.

**(b) Native receipt.** `.venv/bin/python -m bench.v8_native --out /tmp/claude-0/s/647859284058/scratchpad/apex/native.json`: exit 0, 166 passed, 0 skipped, 179 s, platform `linux`, receipt `35cea8af…`. It works on this host.

**(c) Small-suite archive.**
- `runs/` is gitignored and absent, and no digest of the archive is in the repository.
- The command in `bench/TUNED.md:153-156` regenerated it in 61 s: `.venv/bin/python -B -m bench.tuned run --out /tmp/claude-0/s/647859284058/scratchpad/apex/tuned-guard --grid reference --family core --family margin5 --reps 500 --policies v1,v3,A,B,C`. That is 44 scenarios, 22,000 paired draws, manifest `d43e9f34…`.
- `python -B -m bench.registration_check --small-guard <that dir>` (validator): exit 0, "20000 legacy decisions and stops matched", 7 s.
- The check on a regenerated archive is circular: the same `bench.tuned.policies.evaluate` writes and re-reads the answers. It shows determinism, not absence of regression.
- What does protect small suites: `src/arci/suite_gate.py` and `src/arci/suite_stats.py` are byte-identical to main.

**(d) Research code in the wheel.**
- The wheel ships all of `src/arci`. This branch adds 11 modules, 3,889 lines: `_change_history`, `_v8_tables`, `bellman`, `centered`, `centered_v2`, `change_tuned`, `paired_change_journal`, `paired_change_launch`, `paired_change_records`, `plan_change_tuned`, `sparse`.
- It also changes 5 released modules: `change.py`, `change_report.py`, `cli.py`, `outcomes.py`, `plan_change.py`.
- `arci check-change --rule X` for X in tuned, bellman, sparse, centered, centered-v2, slack, apex: **exit 3** each ("invalid choice … choose from interval").
- The public function `arci.change.check_change(rule=X)`: exit 3 ("--rule must be interval").
- The rules are reachable only through the private `arci.change._launch_campaign` and `bench.research`, which is not shipped.
- The near-margin policies live only in `bench/`.

**(e) Frozen files.** 99 listed, 0 hash mismatches, and `git diff --stat origin/main...HEAD -- <frozen files>` is empty.

## 4. Reproducibility gaps

1. **Fit artifacts.** `runs/slack_stop/` (surveys, candidates, refits, assembled lock) is not in the repository. `slack_stop_train.screen` reads `runs/slack_stop/screen-{n}-{m}.json`. The 100:2 stake profile is a hard-coded literal with no command (`slack_stop_train.py:152`). The fit uses SciPy L-BFGS-B floats, so only the lock fingerprint is pinned. I did not refit, so whether the fingerprint regenerates is untested.
2. **Report digests are platform-dependent.**
   - On Linux, stock `python -B -m bench.slack_summary` exits 1: the registration pins the zlib runtime string `1.3.2` and this host reports `1.4`.
   - With that string patched, the re-analysis still fails ("report differs from reanalysis").
   - 1,349 float fields differ (466 of 20,636 scored, 883 of 126,505 development), by at most 6.0e-14.
   - All are SciPy Clopper–Pearson quantities: `wrong_upper` 830, `exact_binomial_tails` 346, cost bounds derived from them 173.
   - Zero integer fields and zero paired-gap fields differ.
3. **Small-suite archive.** Not stored and not hashed (see 3c).
4. **Panels.** Read with `git cat-file` from commit `9b4f9a02…`, which is only on `origin/study/gate-2`. It is not an ancestor of HEAD and has 0 files in the HEAD tree. A single-branch or shallow clone, zip or sdist cannot run any of the 720 panel settings. CI's `check` job checks out depth 1.
5. **Validator environment.** No hash-pinned requirements file exists (`constraints/oracle.txt` pins NumPy 2.5.4 for another job). agentstats 0.14.0 must come from PyPI.
6. **Chronology.** Seeds and registrations sit in local files only, as `slack_eval.py` itself says.
7. **Commands.** The documented verification commands are PowerShell with Windows paths. The package's user-facing strings point to `python -m bench.research`, which the wheel does not ship.
8. **Scale.** The full 99.6M re-simulation takes hours. Only the 540,000-campaign spot check and my 8 in-family settings were re-run.

**Recommendation for the new study.**
- Hash integers only: registration, seed, and per setting the verdict counts, the 3×3 joint table, the launch histogram, the draw hash and the check counts.
- Recompute every bound at verification. Keep decimals outside the digest, rounded outward to a fixed number of places, and compare with a stated tolerance. For Clopper–Pearson, use an integer or rational bisection, or store it rounded up.
- Split the environment record into must-match (Python, NumPy, SciPy and agentstats versions, agentstats source digest) and informational (zlib and BLAS build strings, OS).
- Commit the fit artifacts and the small-guard archive, or at least their digests. Put the panel data in the tree.
- Add a hash-pinned validator requirements file and a Linux CI job that runs the numeric tests.
- Fix the two `fx3_late_signal` tests.

## Limitations and what I could not do

- Section `recorded` is transcribed by hand from logs in `/tmp/claude-0/s/647859284058/scratchpad/apex/design/` (`full_suite.log`, `validator_focus.log`, `native.log`). The module does not recompute it.
- The outside test covers 4 panel-designs, taskwise only, losses 0.5m and m, 20,000 draws per setting, no simultaneous inference.
- Probabilities in section 2 use a normal approximation and, for the 33%, a flat prior.
- The panel-naming accuracy uses the pass-rate and volatility bins only. The probe behind the block counts is exact for the pass rate and the mode, and a lower bound for other features.
- I did not refit the lock, re-simulate the 99.6M draws, compare against the original `runs/tuned-guard`, run on Windows, or run CI.
- The suite ran once, on Python 3.12.16 only (CI uses 3.11 and 3.14), with other reviewers' untracked tests present.
- `edge_stop_features.py` arrives in one squashed commit, so history cannot show when the bins were chosen.
- Risk: `test_one_stored_outside_setting_reproduces` depends on the NumPy PCG64 stream and on agentstats 0.14.0 being stable.
- No frozen file looked wrong.
